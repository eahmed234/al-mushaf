"""The model's own output, recorded as hashes and checked against them with the old engine refused.

    python3 tools/recorded.py check [--quick] [--surah 1-114] [--rawi warsh ...] [--jobs N] [--show N]
    python3 tools/recorded.py take  [--surah 1-114] [--rawi warsh ...] [--jobs N] [--accept]

For every (rāwī, sūrah) the capture is `tools/golden.py`'s (`golden.capture`, read the slow way, one whole-sūrah read per
choice, with its engine-against-engine verification off): the default reading with marks (every word's text, farsh, rules,
waqf, taḥrīr), the reading at the sūrah's end, `choices()`, and every non-default reading `checks.candidates.candidates`
asks for (each single switch, the pairs, the taḥrīr fallbacks) with the words that differ from the default. Two hashes
are kept per row, so a failure says which part moved: `default` (the default reading, its end, `choices()`) and `options`
(every other reading). The record is `tests/recorded/model.json`: hashes only, no text of any book or of the Qurʾān.

The capture runs with `mushaf_data` refused (`tests/model_no_old_engine.py`'s finder is put on `sys.meta_path` before
anything is imported, and each job ends by checking that nothing of it was loaded): the record is the model's, not a
comparison with the old engine.

`check` reads the sūrahs asked for (`--quick`: QUICK, the fixed subset `tests/test_recorded.py` runs; default all) and
compares each hash with the record: a row that differs, or has no row, fails (exit 1). Where the full capture of the
recorded state is kept locally (`build/recorded/<rāwī>/<sūrah>.json.gz`, written by `take`, gitignored; used only while
its own hashes are the recorded ones) the words that differ are printed: rāwī, sūrah, slot, field, before → after.

`take` records the sūrahs asked for. It does not overwrite a row whose hash changed unless `--accept` is given: it
prints the rows that would change (and writes nothing) otherwise. After an intended change to a rule or a statement run
`check` to see the words, then `take --accept` (with `--rawi`/`--surah` for what it touched, or all).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

RECORD = Path(os.environ.get("RECORDED_FILE") or ROOT / "tests" / "recorded" / "model.json")
LOCAL = Path(os.environ.get("RECORDED_DIR") or ROOT / "build" / "recorded")
FORMAT = 1
PARTS = ("default", "options")

# The fixed subset `check --quick` and tests/test_recorded.py read (about 45 s of CPU): every key of data/statements/keys.yaml
# but those of UNRECORDED is a rule of some row of it (`uncovered`; the test asserts it). The first sixteen are a greedy cover
# of the keys by the cheapest rows; the last three are small sūrahs where the rāwī has non-default readings, so that the
# `options` hash is read too.
QUICK: list[tuple[str, int]] = [
    ("bazzi", 44), ("susi", 36), ("bazzi", 53), ("bazzi", 14), ("susi", 90), ("hisham", 33), ("bazzi", 61), ("shuba", 19),
    ("bazzi", 20), ("bazzi", 91), ("bazzi", 17), ("bazzi", 54), ("susi", 28), ("bazzi", 29), ("bazzi", 23), ("shuba", 27),
    ("qalun", 108), ("warsh", 103), ("warsh", 114),
]
# Keys of keys.yaml that no row of the whole record (2,280 captures, 2026-12-11) holds as a rule, so no subset can cover
# them; a change to what reads them is not caught by this record.
UNRECORDED: dict[str, str] = {
    "count": "no table and no values: the verse count is read by code, not drawn as a rule",
    "dabt": "no table: the idghām rule's site key, not a recorded rule",
    "waqf_hamz": "no values in keys.yaml: the waqf stratum's parameter, read at a stop form",
    "madd_lazim": "no values in keys.yaml: a record case of the madd table, not a choice",
    "madd_lazim_harfi": "no values in keys.yaml: a record case of the madd table, not a choice",
    "taghliz_lam": "engine gap: a table and statements but no rule (docs/usul-model.md §9)",
    "tarqiq_ra": "engine gap: a table and statements but no rule (docs/usul-model.md §9)",
    "hamz_waqf_final": "read only at a stop form chosen mid-text, which the capture does not read (`choices(stop=False)`)",
    "hamz_waqf_mid": "read only at a stop form chosen mid-text, which the capture does not read (`choices(stop=False)`)",
    "hamz_waqf_zaid": "read only at a stop form chosen mid-text, which the capture does not read (`choices(stop=False)`)",
    "hamzatayn_waqf": "read only at a stop form chosen mid-text, which the capture does not read (`choices(stop=False)`)",
}

GUARD = False   # set by main(): the old engine is refused and each job checks it


def _rel(p: Path) -> str:
    return str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)


def _range(s: str) -> list[int]:
    out = []
    for x in s.split(","):
        a, _, b = x.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


# --- the capture and its hashes -----------------------------------------------------------------------------------------

def canon(x) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(x) -> str:
    return hashlib.sha256(canon(x).encode("utf-8")).hexdigest()[:16]


def hashes(out: dict) -> list[str]:
    """[default, options]: the default reading with marks, its end and `choices()`; every other reading `candidates` asks
    for (golden.capture's `candidates` and `switches`)."""
    return [digest({k: out[k] for k in ("marked", "plain_sha", "at_end", "choices")}),
            digest({k: out[k] for k in ("candidates", "switches")})]


def rule_keys(out: dict) -> list[str]:
    """The keys of keys.yaml the default reading and the reading at the sūrah's end record as a rule somewhere (Rule.cat)."""
    return sorted({r["cat"] for k in ("marked", "at_end") for w in out[k] for r in w["rules"]})


def all_keys() -> list[str]:
    import yaml
    return sorted(yaml.safe_load((ROOT / "data" / "statements" / "keys.yaml").read_text(encoding="utf-8")))


def uncovered(covered, keys=None, unrecorded=None) -> list[str]:
    """The keys of keys.yaml (less those `UNRECORDED` says no reading records) that none of `covered` (the rule keys of
    each capture of a subset) holds."""
    seen = set().union(*map(set, covered)) if covered else set()
    skip = set(UNRECORDED if unrecorded is None else unrecorded)
    return [k for k in (all_keys() if keys is None else keys) if k not in seen and k not in skip]


# --- one job ------------------------------------------------------------------------------------------------------------

_M = None


def _init(guard: bool = False) -> None:
    """A job process's start (a pool's `initializer`: a worker is a fresh interpreter, not a fork of main()): with `guard`
    it refuses the old engine as main() does, and its jobs check that nothing of it loaded."""
    global _M
    if guard:
        refuse_old_engine()
    from render import engine
    engine.use("model")   # (MUSHAF_ENGINE=old in the environment would read the old engine)
    _M = engine.Mushaf()
    assert engine.of(_M) == "model"


def _old_engine_loaded() -> list[str]:
    return sorted(m for m in sys.modules if m == "mushaf_data" or m.startswith("mushaf_data."))


def _path(root: Path, rawi: str, sura: int) -> Path:
    return root / rawi / f"{sura}.json.gz"


def _read_local(p: Path):
    try:
        with gzip.open(p, "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _job(job: tuple) -> dict:
    """One (rāwī, sūrah): its hashes and rule keys; `store` (a folder) keeps the full capture; `want` (the recorded
    hashes) makes it list the words that differ from the local capture of the recorded state, when there is one."""
    from tools import golden
    rawi, sura, want, store = job
    t, c = time.time(), time.process_time()
    out = golden.capture(_M, rawi, sura, verify=False)
    if GUARD and _old_engine_loaded():
        raise AssertionError(f"the old engine was loaded by the capture of {rawi} {sura}: {_old_engine_loaded()}")
    h = hashes(out)
    r = {"rawi": rawi, "sura": sura, "hashes": h, "keys": rule_keys(out), "lines": [], "local": None, "guard": GUARD}
    if store:
        p = _path(Path(store), rawi, sura)
        p.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(p, "wt", encoding="utf-8", compresslevel=6) as f:
            json.dump({"hashes": h, "out": out}, f, ensure_ascii=False, sort_keys=True)
    if want and want != h:
        old = _read_local(_path(LOCAL, rawi, sura))
        r["local"] = bool(old and old["hashes"] == want)
        if r["local"]:
            r["lines"] = diff(old["out"], out)
    r["secs"], r["cpu"] = time.time() - t, time.process_time() - c
    return r


def run(pairs: list[tuple[str, int]], jobs: int = 1, record: dict | None = None, store: Path | None = None,
        progress: bool = False) -> list[dict]:
    """The jobs for `pairs` (the long sūrahs first), in the order of `pairs`."""
    from mushaf_model import span as SP
    rows = (record or {}).get("rows", {})
    size = {p: len(SP.span(*(p[0], str(p[1])))) for p in pairs}
    todo = sorted(pairs, key=lambda p: -size[p])
    work = [(r, s, rows.get(f"{r}:{s}"), str(store) if store else None) for r, s in todo]
    got: dict[tuple, dict] = {}
    t0 = time.time()
    if jobs <= 1:
        _init(GUARD)
        for i, j in enumerate(work, 1):
            got[j[:2]] = _job(j)
            _tick(progress, i, len(work), t0)
    else:
        with ProcessPoolExecutor(jobs, initializer=_init, initargs=(GUARD,)) as ex:
            for i, r in enumerate(ex.map(_job, work, chunksize=1), 1):
                got[(r["rawi"], r["sura"])] = r
                _tick(progress, i, len(work), t0)
    return [got[p] for p in pairs]


def _tick(progress: bool, i: int, n: int, t0: float) -> None:
    if progress and (i % 50 == 0 or i == n):
        print(f"  {i}/{n} jobs, {time.time() - t0:.0f} s", flush=True)


# --- the words that differ -----------------------------------------------------------------------------------------------

def _short(v, n: int = 300) -> str:
    t = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return t if len(t) <= n else t[:n] + "…"


def _word_lines(tag: str, a: dict, b: dict) -> list[str]:
    """The fields of two lists of word dicts (by slot) that differ, as `tag slot field: before → after`."""
    A, B = {w["slot"]: w for w in a}, {w["slot"]: w for w in b}
    out = []
    for s in [*B, *(x for x in A if x not in B)]:
        if s not in A or s not in B:
            out.append(f"{tag} {s}: word only {'after' if s not in A else 'before'}")
            continue
        for f in sorted(set(A[s]) | set(B[s])):
            if A[s].get(f) != B[s].get(f):
                out.append(f"{tag} {s} {f}: {_short(A[s].get(f))} → {_short(B[s].get(f))}")
    return out


def diff(old: dict, new: dict) -> list[str]:
    """What differs between two captures, word by word."""
    out = _word_lines("read", old["marked"], new["marked"]) + _word_lines("end", old["at_end"], new["at_end"])
    if old["plain_sha"] != new["plain_sha"] and not out:
        out.append("read (no marks): differs where the marked read does not")
    for k in sorted(set(old["choices"]) | set(new["choices"])):
        if old["choices"].get(k) != new["choices"].get(k):
            out.append(f"choices {k}: {_short(old['choices'].get(k))} → {_short(new['choices'].get(k))}")
    A = {canon(c["choice"]): c for c in old["switches"]}
    B = {canon(c["choice"]): c for c in new["switches"]}
    for k in sorted(set(A) | set(B)):
        if k not in A or k not in B:
            out.append(f"option {k}: read only {'after' if k not in A else 'before'}")
        elif A[k] != B[k]:
            if "error" in A[k] or "error" in B[k]:
                out.append(f"option {k}: {_short(A[k].get('error') or 'read')} → {_short(B[k].get('error') or 'read')}")
            else:
                wa = [{"slot": s, **w} for s, w in sorted(A[k]["words"].items())]
                wb = [{"slot": s, **w} for s, w in sorted(B[k]["words"].items())]
                out += _word_lines(f"option {k}", wa, wb)
    if not out and old["candidates"] != new["candidates"]:
        out.append("candidates differ")
    return out


# --- the record ---------------------------------------------------------------------------------------------------------

def sort_key(row: str) -> tuple:
    rawi, _, sura = row.partition(":")
    return rawi, int(sura)


def load_record(path: Path | None = None) -> dict:
    path = path or RECORD
    if not path.exists():
        return {"format": FORMAT, "rows": {}}
    r = json.loads(path.read_text(encoding="utf-8"))
    if r.get("format") != FORMAT:
        raise SystemExit(f"{path}: format {r.get('format')!r}, this tool reads {FORMAT}")
    return r


def save_record(rows: dict, path: Path | None = None) -> None:
    """One line per row, sorted: a diff of the file shows which (rāwī, sūrah) moved."""
    path = path or RECORD
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["{", f'"format": {FORMAT},',
             '"about": "tools/recorded.py: per rawi:surah, sha256[:16] of [default, options] of the model\'s own capture (hashes only)",',
             '"rows": {']
    ks = sorted(rows, key=sort_key)
    for i, k in enumerate(ks):
        lines.append(f'"{k}": {json.dumps(rows[k])}' + ("," if i < len(ks) - 1 else ""))
    lines += ["}", "}", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def compare(results: list[dict], record: dict, full: bool = False) -> list[dict]:
    """The rows that fail: a part whose hash is not the record's, a row with none (`missing`); with `full`, a recorded row
    nothing was read for (`gone`)."""
    rows = record.get("rows", {})
    bad = []
    for r in results:
        k = f"{r['rawi']}:{r['sura']}"
        if k not in rows:
            bad.append({"row": k, "rawi": r["rawi"], "sura": r["sura"], "parts": ["missing"], "result": r})
            continue
        parts = [p for p, a, b in zip(PARTS, rows[k], r["hashes"]) if a != b]
        if parts:
            bad.append({"row": k, "rawi": r["rawi"], "sura": r["sura"], "parts": parts, "result": r})
    if full:
        have = {f"{r['rawi']}:{r['sura']}" for r in results}
        bad += [{"row": k, "rawi": k.split(":")[0], "sura": int(k.split(":")[1]), "parts": ["gone"], "result": None}
                for k in sorted(set(rows) - have, key=sort_key)]
    return bad


def report(bad: list[dict], record: dict, show: int = 15) -> None:
    for b in bad:
        r = b["result"]
        print(f"DIFFERS {b['rawi']} {b['sura']}: {', '.join(b['parts'])}"
              + (f" (record {record['rows'][b['row']]}, now {r['hashes']})" if r and b["row"] in record["rows"] else ""))
        if r and r["lines"]:
            for line in r["lines"][:show]:
                print("    " + line)
            if len(r["lines"]) > show:
                print(f"    … {len(r['lines']) - show} more (--show N)")
        elif r and b["parts"] != ["missing"]:
            print("    (no local capture of the recorded state to name the words: build/recorded is made by `take`)")


# --- the commands -------------------------------------------------------------------------------------------------------

def pairs_for(args) -> list[tuple[str, int]]:
    from mushaf_model import sources
    ruwat = args.rawi or ([] if args.quick else list(sources.RUWAT))
    suras = _range(args.surah) if args.surah else None
    if args.quick:
        return [(r, s) for r, s in QUICK if (not args.rawi or r in args.rawi) and (suras is None or s in suras)]
    return [(r, s) for r in ruwat for s in (suras or range(1, 115))]


def cmd_check(args) -> int:
    rec = load_record()
    pairs = pairs_for(args)
    if not pairs:
        raise SystemExit("nothing to read: QUICK and the filters leave no (rāwī, sūrah)")
    t0, c0 = time.time(), time.process_time()
    res = run(pairs, args.jobs, rec, progress=len(pairs) > 20)
    bad = compare(res, rec, full=not args.quick and not args.rawi and not args.surah)
    report(bad, rec, args.show)
    cpu = sum(r["cpu"] for r in res)
    print(f"{len(res)} rows read, {len(bad)} differ from {_rel(RECORD)} "
          f"({time.time() - t0:.0f} s wall, {cpu:.0f} s CPU in the jobs, {time.process_time() - c0:.0f} s here)")
    print("old engine loaded: " + (", ".join(_old_engine_loaded()) or "none"))
    return 1 if bad else 0


def cmd_take(args) -> int:
    rec = load_record()
    pairs = pairs_for(args)
    stage = LOCAL / ".take"
    shutil.rmtree(stage, ignore_errors=True)
    t0 = time.time()
    res = run(pairs, args.jobs, None, store=stage, progress=True)
    rows = dict(rec["rows"])
    now = {f"{r['rawi']}:{r['sura']}": r["hashes"] for r in res}
    new = sum(k not in rows for k in now)
    changed = [(k, [p for p, a, b in zip(PARTS, rows[k], h) if a != b]) for k, h in now.items() if k in rows and rows[k] != h]
    for k, parts in changed:
        print(f"CHANGED {k}: {', '.join(parts)}  {rows[k]} → {now[k]}")
    if changed and not args.accept:
        shutil.rmtree(stage, ignore_errors=True)
        print(f"{len(changed)} rows changed; nothing written. `check` names the words; `take --accept` records them.")
        return 1
    for r in res:
        rows[f"{r['rawi']}:{r['sura']}"] = r["hashes"]
        dest = _path(LOCAL, r["rawi"], r["sura"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.replace(_path(stage, r["rawi"], r["sura"]), dest)
    shutil.rmtree(stage, ignore_errors=True)
    save_record(rows)
    cpu = sum(r["cpu"] for r in res)
    print(f"recorded {len(res)} rows ({new} new, {len(changed)} changed) in {_rel(RECORD)}: {len(rows)} rows; "
          f"{time.time() - t0:.0f} s wall, {cpu:.0f} s CPU in the jobs")
    print("old engine loaded: " + (", ".join(_old_engine_loaded()) or "none"))
    return 0


def refuse_old_engine() -> None:
    """Put the finder of tests/model_no_old_engine.py on sys.meta_path (before anything imports `mushaf_data`), and make
    each job check that nothing of it was loaded."""
    global GUARD
    from tests.model_no_old_engine import NoOldEngine
    if not any(isinstance(f, NoOldEngine) for f in sys.meta_path):
        sys.meta_path.insert(0, NoOldEngine())
    GUARD = True
    if _old_engine_loaded():
        raise SystemExit(f"the old engine is already loaded: {_old_engine_loaded()}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "take"):
        p = sub.add_parser(name)
        p.add_argument("--surah", help="sūrahs, as 1-114 or 2,18-19 (default all)")
        p.add_argument("--rawi", nargs="+", help="rāwī ids (default all)")
        p.add_argument("--jobs", type=int, default=min(7, os.cpu_count() or 1), help="processes (default 7 or fewer)")
        if name == "check":
            p.add_argument("--quick", action="store_true", help="the fixed subset QUICK (between edits)")
            p.add_argument("--show", type=int, default=15, help="lines of differing words per row (default 15)")
        else:
            p.set_defaults(quick=False)
            p.add_argument("--accept", action="store_true", help="record rows whose hash changed")
    a = ap.parse_args(argv)
    refuse_old_engine()
    return cmd_check(a) if a.cmd == "check" else cmd_take(a)


if __name__ == "__main__":
    sys.exit(main())
