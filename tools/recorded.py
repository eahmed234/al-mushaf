"""The model's own output, recorded as hashes and checked against them.

    python3 tools/recorded.py check [--quick] [--surah 1-114] [--rawi warsh ...] [--jobs N] [--show N]
    python3 tools/recorded.py take  [--surah 1-114] [--rawi warsh ...] [--jobs N] [--accept]

For every (rāwī, sūrah) the capture is `tools/golden.py`'s (`golden.capture` with `Mushaf.read` as it is: each choice
read from the default reading's walk, the words it may change, with its engine-against-engine verification off; the record was taken the slow
way, one whole-sūrah read per choice, so a clean check is also the proof that both read the same): the default reading with marks (every word's text, farsh, rules,
waqf, taḥrīr), the reading at the sūrah's end, `choices()`, and every non-default reading `checks.candidates.candidates`
asks for (each single switch, the pairs, the taḥrīr fallbacks) with the words that differ from the default. Two hashes
are kept per row, so a failure says which part moved: `default` (the default reading, its end, `choices()`) and `options`
(every other reading). The record is `tests/recorded/model.json`: hashes only, no text of any book or of the Qurʾān.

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
import gc
import gzip
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

RECORD = Path(os.environ.get("RECORDED_FILE") or ROOT / "tests" / "recorded" / "model.json")
LOCAL = Path(os.environ.get("RECORDED_DIR") or ROOT / "build" / "recorded")
FORMAT = 2
# each choice read from the default reading's walk (Mushaf.fast); RECORDED_SLOW=1 reads each whole, the slow way, as the
# record was taken
FAST = not os.environ.get("RECORDED_SLOW")
PARTS = ("default", "options", "stops")

# The fixed subset `check --quick` and tests/test_recorded.py read (about 75 s of CPU): every key of data/statements/keys.yaml
# but those of UNRECORDED is a rule of some row of it (`uncovered`; the test asserts it). The first eighteen are a cover of
# the keys by cheap rows (chosen again 2026-12-12 for the keys of the idghām ṣaghīr across two words); the next three are
# small sūrahs where the rāwī has non-default readings, so that the `options` hash is read too.
QUICK: list[tuple[str, int]] = [
    ("bazzi", 44), ("susi", 36), ("bazzi", 54), ("bazzi", 91), ("bazzi", 17), ("susi", 83), ("hisham", 21), ("susi", 67),
    ("bazzi", 20), ("hisham", 33), ("shuba", 19), ("susi", 48), ("susi", 51), ("susi", 28), ("bazzi", 22), ("bazzi", 29),
    ("shuba", 27), ("bazzi", 23),
    ("qalun", 108), ("warsh", 103), ("warsh", 114),
    ("khalaf_an_hamzah", 105), ("khallad", 108), ("hisham", 14),   # the stop forms: hamz_waqf_mid, _zaid, _final
]
# Keys of keys.yaml that no row of the whole record (2,280 captures, 2026-12-12) holds as a rule, so no subset can cover
# them; a change to what reads them is not caught by this record.
UNRECORDED: dict[str, str] = {
    "count": "no table and no values: the verse count is read by code, not drawn as a rule",
    "dabt": "no table: the idghām rule's site key, not a recorded rule",
    "waqf_hamz": "no values in keys.yaml: the waqf stratum's parameter, read at a stop form",
    "madd_lazim": "no values in keys.yaml: a record case of the madd table, not a choice",
    "madd_lazim_harfi": "no values in keys.yaml: a record case of the madd table, not a choice",
    "taghliz_lam": "engine gap: a table and statements but no rule (docs/usul-model.md §9)",
    "tarqiq_ra": "engine gap: a table and statements but no rule (docs/usul-model.md §9)",
    "hamzatayn_waqf": "no row holds it as a rule (2,280 captures, every āyah's stop included, 2026-12-12); hamz.py asks it "
                      "only at a stop (docs/checks.md)",
    "imala_listed_stop": "asked only at a stop on 26:61:2, inside its āyah, where no row stops (each āyah is read to its "
                         "end): tests/test_taraa_stop.py holds it",
}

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
    """[default, options, stops]: the default reading with marks, its end and `choices()`; every other reading `candidates`
    asks for (golden.capture's `candidates` and `switches`); every āyah read as its own passage (`capture_stops`)."""
    return [digest({k: out[k] for k in ("marked", "plain_sha", "at_end", "choices")}),
            digest({k: out[k] for k in ("candidates", "switches")}),
            digest(out["stops"])]


def capture_stops(m, rawi: str, marked: list[dict]) -> list[dict]:
    """Each āyah of the sūrah read as its own passage, stopping on its last word (the default choice, with marks), and once
    per label of the `waqf` choice where `choices()` offers one (the words that differ from the default stop). The capture
    of the sūrah reads a stop only at its last word; this is what reads the stop of every other āyah (madd ʿāriḍ, hāʾ
    al-taʾnīth, tanwīn, the stop forms of the hamzah)."""
    from tools import golden
    sura = marked[0]["slot"].split(":")[0]
    out = []
    for a in dict.fromkeys(w["slot"].split(":")[1] for w in marked):
        ref = f"{sura}:{a}"
        base = [golden._w(w) for w in m.read(rawi, ref, marks=True)]
        plain = {w["slot"]: w for w in base}
        waqf = {}
        for label in sorted(m.choices(rawi, ref).get("waqf", {})):
            try:
                ws = [golden._w(w) for w in m.read(rawi, ref, choice={"waqf": label}, marks=True)]
            except ValueError as e:
                waqf[label] = {"error": str(e)}
                continue
            waqf[label] = {w["slot"]: w for w in ws if w != plain.get(w["slot"])}
        out.append({"ayah": int(a), "words": base, "waqf": waqf, "keys": stop_keys(m.choices_of(rawi, ref).forms)})
    return out


def stop_keys(forms) -> list[str]:
    """The stop-form keys of keys.yaml a stop's forms are of. The waqf stratum records no rule (`Rule.cat`) for a stop form
    (it writes the word's `waqf` label), so the key is read from the class of each hamzah a form changes (`waqf.Hamzah`):
    a final one is `hamz_waqf_final`, one made medial by a zāʾid letter `hamz_waqf_zaid`, a medial one `hamz_waqf_mid`
    (keys.yaml's cases 0, 2, 1 of the table hamz_waqf). `hamzatayn_waqf` is a rule (hamz.py) and is in the words' rules.
    A vowelled hamzah after a zāʾid letter also reads `waqf_zaid_order`, the order of its forms (waqf.ORDERS)."""
    hs = [hz for _, combo in forms for hz, _ in combo]
    return sorted({"hamz_waqf_final" if hz.position == "final" else "hamz_waqf_zaid" if hz.zaid else "hamz_waqf_mid"
                   for hz in hs if hz.position in ("final", "mid")}
                  | {"waqf_zaid_order" for hz in hs if hz.zaid and hz.vowel is not None})


def rule_keys(out: dict) -> list[str]:
    """The keys of keys.yaml the default reading, the reading at the sūrah's end and each āyah's stop record as a rule somewhere (Rule.cat)."""
    return sorted({r["cat"] for ws in (out["marked"], out["at_end"], *(a["words"] for a in out["stops"])) for w in ws
                   for r in w["rules"]} | {k for a in out["stops"] for k in a["keys"]})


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


_T = None


def _init(trace: bool = False) -> None:
    """What a job reads with, made before the processes are forked. `trace`:
    each job also notes the lines of the engine it runs and the files it opens (mushaf_core/reach.py)."""
    global _M, _T
    first = trace and _T is None
    if first:
        from mushaf_core import reach
        _T = reach.Tracer()
    from mushaf_model.api import Mushaf
    _M = Mushaf()
    _M.fast = FAST
    if first:
        reach.hafs_aside(_T)


def warm(m) -> None:
    """What every unit reads loaded once, before the processes are forked: the spine, the farsh, the statements."""
    from mushaf_model import sources, span, statements
    sources.words(), sources.farsh_texts(), statements.load()
    for r in sources.RUWAT:
        span.span(r, "1")
    m.read("hafs", "112")
    gc.collect()
    gc.freeze()


def _path(root: Path, rawi: str, sura: int) -> Path:
    return root / rawi / f"{sura}.json.gz"


def _read_local(p: Path):
    try:
        with gzip.open(p, "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _capture(m, rawi: str, sura: int) -> dict:
    from tools import golden
    out = golden.capture(m, rawi, sura, verify=False)
    out["stops"] = capture_stops(m, rawi, out["marked"])
    return out


def _job(job: tuple) -> dict:
    """One (rāwī, sūrah): its hashes and rule keys; `store` (a folder) keeps the full capture; `want` (the recorded
    hashes) makes it list the words that differ from the local capture of the recorded state, when there is one."""
    rawi, sura, want, store = job
    t, c = time.time(), time.process_time()
    r = {"rawi": rawi, "sura": sura}
    if _T is None:
        out = _capture(_M, rawi, sura)
    else:
        from mushaf_core import reach
        from mushaf_model import records
        reach.fresh_unit(_M)
        if rawi == "hafs":   # (his unit answers for his run of these words in every other: `reach.hafs_aside`)
            records._HAFS.clear()
        with _T as ran:
            out = _capture(_M, rawi, sura)
        r["ran"], r["used"] = ran, _T.opened | reach.loaded()
    h = hashes(out)
    r.update({"hashes": h, "keys": rule_keys(out), "lines": [], "local": None})
    if store:
        p = _path(Path(store), rawi, sura)
        p.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(p, "wt", encoding="utf-8", compresslevel=2) as f:
            json.dump({"hashes": h, "out": out}, f, ensure_ascii=False, sort_keys=True)
    if want and want != h:
        old = _read_local(_path(LOCAL, rawi, sura))
        r["local"] = bool(old and old["hashes"] == want)
        if r["local"]:
            r["lines"] = diff(old["out"], out)
    r["secs"], r["cpu"] = time.time() - t, time.process_time() - c
    return r


def run(pairs: list[tuple[str, int]], jobs: int = 1, record: dict | None = None, store: Path | None = None,
        progress: bool = False, trace: bool = False) -> list[dict]:
    """The jobs for `pairs` (the long sūrahs first), in the order of `pairs`; `trace`: `_init`'s."""
    from mushaf_model import span as SP
    rows = (record or {}).get("rows", {})
    size = {p: len(SP.span(*(p[0], str(p[1])))) for p in pairs}
    todo = sorted(pairs, key=lambda p: -size[p])
    work = [(r, s, rows.get(f"{r}:{s}"), str(store) if store else None) for r, s in todo]
    got: dict[tuple, dict] = {}
    t0 = time.time()
    if jobs <= 1 and not trace:
        _init()
        for i, j in enumerate(work, 1):
            got[j[:2]] = _job(j)
            _tick(progress, i, len(work), t0)
    else:
        # the rows of one sūrah go to a process together, GROUP at a time: Ḥafṣ's runs of the sūrah and of each of its
        # āyāt (records.HAFS_MEMO), its base words and its spans are read once for them
        by: dict[int, list] = {}
        for j in work:
            by.setdefault(j[1], []).append(j)
        groups = [g[k:k + GROUP] for g in by.values() for k in range(0, len(g), GROUP)]
        groups.sort(key=lambda g: -size[g[0][:2]])
        i = 0
        _init(trace)
        warm(_M)
        with ProcessPoolExecutor(min(max(jobs, 1), len(groups)), mp_context=get_context("fork")) as ex:
            for rs in ex.map(_group, groups, chunksize=1):
                for r in rs:
                    i += 1
                    got[(r["rawi"], r["sura"])] = r
                    _tick(progress, i, len(work), t0)
    return [got[p] for p in pairs]


GROUP = 4


def _group(jobs: list) -> list[dict]:
    """The jobs with the garbage collector run once, after them: its passes over the engine's tables cost a fifth."""
    gc.disable()
    out = [_job(j) for j in jobs]
    gc.collect()
    return out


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
    out += diff_stops(old.get("stops"), new.get("stops"))
    return out


def diff_stops(old: list | None, new: list | None) -> list[str]:
    """What differs between two captures' `stops`, by āyah: the default stop, then each `waqf` label."""
    if old is None or new is None:
        return []
    A, B = {a["ayah"]: a for a in old}, {a["ayah"]: a for a in new}
    out = []
    for n in sorted(set(A) | set(B)):
        if n not in A or n not in B:
            out.append(f"stop āyah {n}: read only {'after' if n not in A else 'before'}")
            continue
        out += _word_lines(f"stop {n}", A[n]["words"], B[n]["words"])
        for lab in sorted(set(A[n]["waqf"]) | set(B[n]["waqf"])):
            a, b = A[n]["waqf"].get(lab), B[n]["waqf"].get(lab)
            if a is None or b is None:
                out.append(f"stop {n} waqf {lab}: offered only {'after' if a is None else 'before'}")
            elif "error" in a or "error" in b:
                if a != b:
                    out.append(f"stop {n} waqf {lab}: {_short(a.get('error') or 'read')} → {_short(b.get('error') or 'read')}")
            else:
                out += _word_lines(f"stop {n} waqf {lab}", [{"slot": k, **v} for k, v in sorted(a.items())],
                                   [{"slot": k, **v} for k, v in sorted(b.items())])
    return out


# --- the record ---------------------------------------------------------------------------------------------------------

def sort_key(row: str) -> tuple:
    rawi, _, sura = row.partition(":")
    return rawi, int(sura)


def load_record(path: Path | None = None, old_format: int | None = None) -> dict:
    """The record; `old_format` (take's migration) also accepts a record of that format, whose rows have fewer hashes."""
    path = path or RECORD
    if not path.exists():
        return {"format": FORMAT, "rows": {}}
    r = json.loads(path.read_text(encoding="utf-8"))
    if r.get("format") not in (FORMAT, old_format):
        raise SystemExit(f"{path}: format {r.get('format')!r}, this tool reads {FORMAT}")
    return r


def save_record(rows: dict, path: Path | None = None) -> None:
    """One line per row, sorted: a diff of the file shows which (rāwī, sūrah) moved."""
    path = path or RECORD
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["{", f'"format": {FORMAT},',
             '"about": "tools/recorded.py: per rawi:surah, sha256[:16] of [default, options, stops] of the model\'s own capture (hashes only)",',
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


# --- what is kept between runs (mushaf_core/reach.py) ---------------------------------------------------------------------

def _extra() -> str:
    """This reader's own code: a change to it makes every kept row stale."""
    from checks import candidates
    from mushaf_core import reach
    from tools import golden
    return reach.source_of(golden.capture, golden._w, golden._plain, golden._sorted, candidates.candidates, _capture,
                           capture_stops, stop_keys, hashes, digest, canon, rule_keys, FAST, FORMAT)


def _holds():
    """Whether a row reads any of some slots: its sūrah's, or the first word of the next (read as context)."""
    suras: dict[int, tuple] = {}   # id of a set of slots → (the set, kept alive so that no other takes its id; its sūrahs)

    def holds(unit: str, slots, ruwat) -> bool:
        rawi, _, sura = unit.partition(":")
        if ruwat is not None and rawi not in ruwat:
            return False
        if slots is None:
            return True
        if id(slots) not in suras:
            at = [(int(a), int(b), c) for a, b, c in (s.split(":") for s in slots)]
            suras[id(slots)] = slots, {a for a, _, _ in at} | {a - 1 for a, b, c in at if b == 1 and c.rstrip("abcdefgh") == "1"}
        return int(sura) in suras[id(slots)][1]
    return holds


def _beside(unit: str) -> tuple:
    """Ḥafṣ's row of the same sūrah, whose run of the words every other rāwī's row shares (reach.hafs_aside)."""
    rawi, _, sura = unit.partition(":")
    return () if rawi == "hafs" else (f"hafs:{sura}",)


def kept() -> dict[str, list[str]]:
    """row → its hashes, for the rows read already that no edit since reaches (nothing is read here; {} with no state)."""
    from mushaf_core import reach
    st = reach.State.load(LOCAL / "state.json.gz")
    return {k: u["got"]["hashes"] for k, u in st.reached(_holds(), _beside, _extra())[2].units.items()} if st else {}


def moved(pairs: list[tuple[str, int]], jobs: int, rec: dict) -> dict[tuple[str, int], list[str]]:
    """The pairs whose reading today is not the one `rec` (the record of another commit) has → their hashes today."""
    return {p: r["hashes"] for p, r in zip(pairs, update(pairs, jobs, rec)[0]) if rec["rows"].get(f"{p[0]}:{p[1]}") != r["hashes"]}


def captures(rawi: str, sura: int, want: list[str], have: list[str]) -> tuple[dict, dict] | None:
    """A moved row's two captures, as recorded (hashes `want`) and as read now (`have`); None where either is not kept
    here (`take` puts the new one in the recorded one's place)."""
    a, b = (_read_local(_path(d, rawi, sura)) for d in (LOCAL, LOCAL / ".now"))
    return (a["out"], b["out"]) if a and b and a["hashes"] == want and b["hashes"] == have else None


def update(pairs: list[tuple[str, int]], jobs: int, rec: dict, everything: bool = False) -> tuple[list[dict], list[str]]:
    """The rows for `pairs` as today's engine and data give them, in order, and the rows `everything` found moved though
    the edits did not reach them (a fault of reach.py). Reads those the edits since the last run reach, and those never
    read; the others are kept. Every row read leaves its capture beside the record's where its hashes are the record's,
    else in `.now` (what `take` records)."""
    from mushaf_core import reach
    path, now = LOCAL / "state.json.gz", LOCAL / ".now"
    extra = _extra()
    st, why = reach.State.load(path), ["nothing kept from an earlier run"]
    if st is None:
        new = reach.State(extra=extra)
    else:
        _, why, new = st.reached(_holds(), _beside, extra)
    names = [f"{r}:{s}" for r, s in pairs]
    todo = [p for p, k in zip(pairs, names) if everything or k not in new.units]
    if todo:
        print(f"reading {len(todo)} of {len(pairs)} rows" + (f" ({'; '.join(why)[:300]})" if why and not everything else ""), flush=True)
    res = {f"{r['rawi']}:{r['sura']}": r for r in run(todo, jobs, rec, store=now, progress=len(todo) > 20, trace=True)} if todo else {}
    missed = [k for k, r in res.items() if k in new.units and new.units[k]["got"]["hashes"] != r["hashes"]]
    if res:
        reach.add_inputs(new, set().union(*(r["used"] for r in res.values())))
    for k, r in res.items():
        new.add(k, r.pop("ran"), {"hashes": r["hashes"], "keys": r["keys"]})
        r.pop("used")
        if rec["rows"].get(k) == r["hashes"]:
            dest = _path(LOCAL, r["rawi"], r["sura"])
            dest.parent.mkdir(parents=True, exist_ok=True)
            os.replace(_path(now, r["rawi"], r["sura"]), dest)
    if res:
        new.save(path)
    out = []
    for (rawi, sura), k in zip(pairs, names):
        if k in res:
            out.append(res[k])
            continue
        r = {"rawi": rawi, "sura": sura, **new.units[k]["got"], "lines": [], "local": None, "cpu": 0.0}
        want = rec["rows"].get(k)
        if want and want != r["hashes"]:   # (read by an earlier run, not yet recorded: its words from the two captures)
            two = captures(rawi, sura, want, r["hashes"])
            if two:
                r["lines"] = diff(*two)
        out.append(r)
    return out, missed


# --- the commands -------------------------------------------------------------------------------------------------------

def pairs_for(args) -> list[tuple[str, int]]:
    from mushaf_model import sources
    ruwat = args.rawi or ([] if args.quick else list(sources.RUWAT))
    suras = _range(args.surah) if args.surah else None
    if args.quick:
        return [(r, s) for r, s in QUICK if (not args.rawi or r in args.rawi) and (suras is None or s in suras)]
    return [(r, s) for r in ruwat for s in (suras or range(1, 115))]


def part_of(pairs: list[tuple[str, int]], part: str, size) -> list[tuple[str, int]]:
    """Part N of M (`N/M`) of the pairs, the parts of about the same work: groups of GROUP ruwāt of a sūrah (what one process
    reads together), the longest first, each to the part with the least so far. `size(pair)`: its words."""
    n, m = (int(x) for x in part.split("/"))
    if not 1 <= n <= m:
        raise SystemExit(f"--part {part}: N/M with N from 1 to M")
    by: dict[int, list] = {}
    for p in pairs:
        by.setdefault(p[1], []).append(p)
    groups = [g[k:k + GROUP] for _, g in sorted(by.items()) for k in range(0, len(g), GROUP)]
    bins: list[list] = [[0, []] for _ in range(m)]
    for g in sorted(groups, key=lambda g: -sum(map(size, g))):
        b = min(bins, key=lambda b: b[0])
        b[0] += sum(map(size, g))
        b[1] += g
    return bins[n - 1][1]


def cmd_check(args) -> int:
    rec = load_record()
    pairs = pairs_for(args)
    if args.part:
        from mushaf_model import span as SP
        pairs = part_of(pairs, args.part, lambda p: len(SP.span("hafs", str(p[1]))))
    if not pairs:
        raise SystemExit("nothing to read: QUICK and the filters leave no (rāwī, sūrah)")
    t0, c0 = time.time(), time.process_time()
    missed = []
    if args.quick or args.part:
        res = run(pairs, args.jobs, rec, progress=len(pairs) > 20)
    else:
        res, missed = update(pairs, args.jobs, rec, args.all)
    bad = compare(res, rec, full=not args.quick and not args.part and not args.rawi and not args.surah)
    report(bad, rec, args.show)
    cpu = sum(r["cpu"] for r in res)
    print(f"{len(res)} rows read, {len(bad)} differ from {_rel(RECORD)} "
          f"({sum(r['cpu'] > 0 for r in res)} now, the rest earlier and not reached by an edit since; "
          f"{time.time() - t0:.0f} s wall, {cpu:.0f} s CPU in the jobs, {time.process_time() - c0:.0f} s here)")
    if missed:
        print(f"REACH MISSED {len(missed)} rows that moved though no edit was said to reach them (mushaf_core/reach.py): "
              f"{', '.join(missed[:20])}")
    return 1 if bad or missed else 0


def cmd_take(args) -> int:
    rec = load_record(old_format=FORMAT - 1)
    pairs = pairs_for(args)
    t0 = time.time()
    res, _ = update(pairs, args.jobs, rec)
    rows = dict(rec["rows"])
    now = {f"{r['rawi']}:{r['sura']}": r["hashes"] for r in res}
    if rec.get("format") != FORMAT and set(rows) - set(now):
        raise SystemExit(f"the record is of format {rec.get('format')}: take all of its rows at once to move to {FORMAT}")
    new = sum(k not in rows for k in now)
    # (a row with fewer hashes than PARTS, from an older format, gains the parts it lacks: they are `added`, not changed)
    changed = [(k, [p for p, a, b in zip(PARTS, rows[k], h) if a != b]) for k, h in now.items() if k in rows]
    changed = [(k, parts) for k, parts in changed if parts]
    added = sum(k in rows and len(rows[k]) < len(PARTS) for k in now)
    for k, parts in changed:
        print(f"CHANGED {k}: {', '.join(parts)}  {rows[k]} → {now[k]}")
    if changed and not args.accept:
        print(f"{len(changed)} rows changed; nothing written. `check` names the words; `take --accept` records them.")
        return 1
    for r in res:
        rows[f"{r['rawi']}:{r['sura']}"] = r["hashes"]
        src, dest = (_path(d, r["rawi"], r["sura"]) for d in (LOCAL / ".now", LOCAL))
        if src.exists():   # (the capture of the row as it is now; a row as recorded has its own in place)
            dest.parent.mkdir(parents=True, exist_ok=True)
            os.replace(src, dest)
    save_record(rows)
    cpu = sum(r["cpu"] for r in res)
    print(f"recorded {len(res)} rows ({new} new, {len(changed)} changed, {added} with a part added) in {_rel(RECORD)}: {len(rows)} rows; "
          f"{time.time() - t0:.0f} s wall, {cpu:.0f} s CPU in the jobs")
    return 0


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
            p.add_argument("--part", metavar="N/M", help="the Nth of M parts of the record, read whole (CI's jobs)")
            p.add_argument("--all", action="store_true", help="read every row asked for, whatever the edits reach "
                                                              "(also proves what reach.py said was not reached)")
            p.add_argument("--show", type=int, default=15, help="lines of differing words per row (default 15)")
        else:
            p.set_defaults(quick=False)
            p.add_argument("--accept", action="store_true", help="record rows whose hash changed")
    a = ap.parse_args(argv)
    return cmd_check(a) if a.cmd == "check" else cmd_take(a)


if __name__ == "__main__":
    sys.exit(main())
