"""A golden snapshot of everything the engine reads and the checks print, to prove an engine refactor changes no output.

    python3 tools/golden.py take  [--label before] [--surah 1-114] [--jobs N] [--only engine|checks] [--no-cache]
    python3 tools/golden.py compare before after     # byte for byte; exit 1 on any difference, listing what differs

`take` writes build/golden/<label>/:

- `engine/<rāwī>.json.gz`: for every sūrah and every rāwī, through the engine render.engine picks (the model by default
  since stage 4; MUSHAF_ENGINE=old for the old one: take both labels with the same engine) (books farsh, the sughrā):
  the whole sūrah read with marks (`read(stop=False, marks=True)`: every word's text, farsh, rules with table, case, wujūh,
  chosen wajh and `at`, waqf, taḥrīr), the sūrah read at its end (`read()`), `choices()`, `checks.api.candidates` per slot,
  and every reading `candidates` asks for (each single switch, the pairs, the taḥrīr fallbacks): its choice and, per word
  whose result differs from the default, the whole word (or the taḥrīr refusal). Read the slow way, one whole-sūrah `read`
  per choice (`Mushaf.read` itself, never a shortcut), so later fast paths are checked against it.
- `checks/*.txt|md|json`: the checks as the batch and the freeze run them (`checks.api` 1-13 and 14-114 with every row,
  `checks.usul_debt` on all 114, `checks.usul_listed`, `checks.counts`, `checks.farsh --books` 12-13, guard 1 over 1-13,
  guard 3 on 12-13, `pipeline.gate.footnote_lists` 12-13). A line holding a run time is normalised (`(N s)` → `(… s)`).
- `timings.json`: wall time per step.

`compare` is byte for byte, after two normalisations that `take` also applies: a check's output loses the paths of the tree
and folder it ran in, and the recorded readings are sorted (`candidates` walks a set of category pairs, whose order follows
Python's hash seed). Take `before` from a clean checkout of the base (a copy of the tree, so later edits don't reach its
worker processes) and `after` with the cache off: `MUSHAF_NO_CACHE=1 python3 tools/golden.py take --label after` (about 20 min,
most of it the deliberately slow whole reads of the engine part; `--only checks` about 3 min). The footnote list needs
../mushaf (al-Futūḥ's rows) beside the tree.
"""
from __future__ import annotations

import argparse
import dataclasses
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = Path(os.environ.get("GOLDEN_DIR") or ROOT / "build" / "golden")
sys.path.insert(0, str(ROOT))


def _range(s: str) -> list[int]:
    out = []
    for x in s.split(","):
        a, _, b = x.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


# --- the engine ---------------------------------------------------------------------------------------------------------

_M = None


def _init() -> None:
    global _M
    from render import engine   # (public calls only: either engine)
    _M = engine.Mushaf()


def _w(w) -> dict:
    return dataclasses.asdict(w)


def _engine_job(pair: tuple[str, int]) -> tuple[str, int, dict, float]:
    rawi, sura = pair
    t = time.time()
    return rawi, sura, capture(_M, rawi, sura), time.time() - t


def capture(m, rawi: str, sura: int, verify: bool = True) -> dict:
    """One (rāwī, sūrah), read the slow way: every choice `candidates` tries is a whole-sūrah `Mushaf.read`. `verify` also
    runs the engine's own fast path (`candidates` on `m`, `Mushaf.switches` against each whole read) and raises if it differs;
    tools/recorded.py leaves it off (the same capture at half the cost, with no import of the old engine)."""
    from checks.candidates import candidates
    ref = str(sura)
    calls: list = []
    marked = [_w(w) for w in m.read(rawi, ref, stop=False, marks=True)]
    plain = [_w(w) for w in m.read(rawi, ref, stop=False)]
    default = {w["slot"]: w for w in plain}
    at_end = [_w(w) for w in m.read(rawi, ref)]
    choices = m.choices(rawi, ref, stop=False)

    class Rec:
        """`candidates`' reads recorded: the choice, and the words that differ from the default (or the refusal)."""
        def __getattr__(self, k):
            return getattr(m, k)

        def read(self, rawi_, ref_, choice=None, stop=None, marks=False):
            if not choice:
                return m.read(rawi_, ref_, choice=choice, stop=stop, marks=marks)
            try:
                ws = m.read(rawi_, ref_, choice=choice, stop=stop, marks=marks)
            except ValueError as e:
                calls.append({"choice": choice, "error": str(e)})
                raise
            calls.append({"choice": choice, "words": {w.slot: _w(w) for w in ws if _w(w) != default.get(w.slot)}})
            return ws

        def switches(self, rawi_, ref_, stop=None):
            """The slow stand-in for Mushaf.switches: a whole-sūrah `read` per choice (recorded), diffed with the default."""
            base = {w.slot: w.text for w in m.read(rawi_, ref_, stop=stop)}

            def sw(choice):
                return {w.slot: w.text for w in self.read(rawi_, ref_, choice=choice, stop=stop) if w.text != base[w.slot]}
            return sw

    slow = candidates(Rec(), rawi, ref)  # every choice read whole (the record, `switches`)
    if verify and hasattr(m, "switches"):
        # the engine's own fast path: candidates as the checks get them, and each recorded choice against its whole read
        cand = candidates(m, rawi, ref)
        sw = m.switches(rawi, ref, stop=False)
        base = {w.slot: w.text for w in m.read(rawi, ref, stop=False)}
        for c in calls:
            try:
                got = sw(c["choice"])
            except ValueError as e:
                got = {"error": str(e)}
            want = {"error": c["error"]} if "error" in c else \
                {s: w["text"] for s, w in c["words"].items() if w["text"] != base[s]}
            if got != want:
                raise AssertionError(f"Mushaf.switches differs from read: {rawi} {ref} {c['choice']}: {got} != {want}")
    else:
        cand = slow
    if {s: sorted(v) for s, v in cand.items()} != {s: sorted(v) for s, v in slow.items()}:
        raise AssertionError(f"candidates differ from the whole reads: {rawi} {ref}")
    out = {"marked": marked, "plain_sha": hashlib.sha1(json.dumps(plain, ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
           "at_end": at_end, "choices": choices, "candidates": {s: sorted(v) for s, v in cand.items()}, "switches": _sorted(calls)}
    return out


def _sorted(calls: list) -> list:
    """The readings `candidates` asks for, in a fixed order: it walks a set of category pairs, whose order changes with
    Python's hash seed from one process to the next."""
    return sorted(calls, key=lambda c: json.dumps(c, ensure_ascii=False, sort_keys=True))


def take_engine(dest: Path, suras: list[int], jobs: int) -> dict:
    from mushaf_data.ruwat import RUWAT
    (dest / "engine").mkdir(parents=True, exist_ok=True)
    todo = sorted(((r, s) for r in RUWAT for s in suras), key=lambda p: (p[1] > 9, p[1]))  # the long sūrahs first
    res: dict = {r: {} for r in RUWAT}
    secs: dict = {}
    with ProcessPoolExecutor(jobs, initializer=_init) as ex:
        for rawi, sura, out, dt in ex.map(_engine_job, todo, chunksize=1):
            res[rawi][str(sura)] = out
            secs[f"{rawi}:{sura}"] = round(dt, 2)
    for r, v in res.items():
        with gzip.open(dest / "engine" / f"{r}.json.gz", "wt", encoding="utf-8", compresslevel=6) as f:
            json.dump(v, f, ensure_ascii=False, sort_keys=True)
    return secs


# --- the checks ---------------------------------------------------------------------------------------------------------

def _footnotes() -> str:
    from pipeline.gate import footnote_lists
    return json.dumps(footnote_lists([12, 13]), ensure_ascii=False, indent=1, sort_keys=True)


def _guard3() -> str:
    from pipeline.usul_guard import farsh_vs_usul
    return json.dumps(farsh_vs_usul([12, 13]), ensure_ascii=False, indent=1, sort_keys=True, default=str)


def _guard1() -> str:
    from pipeline.usul_guard import frozen
    fr = frozen(list(range(1, 14)), "HEAD")
    fr.pop("base_tree", None)  # (the base's tree id: the same tree reads the same, whatever its id)
    fr.pop("changed_files", None)  # (what differs from HEAD at the time: the refactor itself)
    return json.dumps(fr, ensure_ascii=False, indent=1, sort_keys=True, default=str)


TIME = re.compile(r"\((\d+) s\)|, (\d+) s\)")


PATH = re.compile(r"/\S*?/(build/(?:golden/[^/\s]+/tmp/)?)")


def _norm(t: str) -> str:
    """A run time and the run's own paths (the tree it ran in, the snapshot's folder) taken out of a check's output."""
    t = TIME.sub(lambda m: "(… s)" if m.group(1) else ", … s)", t)
    return PATH.sub(lambda m: "<root>/" + re.sub(r"golden/[^/]+/", "golden/<label>/", m.group(1)), t)


def take_checks(dest: Path, extra: list[str]) -> dict:
    d = dest / "checks"
    d.mkdir(parents=True, exist_ok=True)
    tmp = dest / "tmp"
    tmp.mkdir(exist_ok=True)
    s13 = [str(i) for i in range(1, 14)]
    s14 = [str(i) for i in range(14, 115)]
    cmds = [
        ("api_1-13.txt", ["checks.api", "--surah", *s13, "--show", "1000000", *extra], None),
        ("api_14-114.txt", ["checks.api", "--surah", *s14, "--show", "1000000", *extra], None),
        ("usul_debt", ["checks.usul_debt", "--out", str(tmp / "usul_debt"), *extra], tmp / "usul_debt"),
        ("usul_listed", ["checks.usul_listed", "--out", str(tmp / "usul_listed"), *extra], tmp / "usul_listed"),
        ("counts.txt", ["checks.counts"], None),
        ("farsh_books_12.txt", ["checks.farsh", "--books", "--surah", "12", "--show", "100000"], None),
        ("farsh_books_13.txt", ["checks.farsh", "--books", "--surah", "13", "--show", "100000"], None),
    ]
    secs = {}
    for name, args, files in cmds:
        t = time.time()
        r = subprocess.run([sys.executable, "-m", *args], cwd=ROOT, capture_output=True, text=True)
        secs[name] = round(time.time() - t, 1)
        if files is None:
            (d / name).write_text(_norm(r.stdout) + f"\n[exit {r.returncode}]\n" + (r.stderr if r.returncode else ""), encoding="utf-8")
        else:
            (d / f"{name}.stdout.txt").write_text(_norm(r.stdout) + f"\n[exit {r.returncode}]\n", encoding="utf-8")
            (d / f"{name}.md").write_text(_norm(files.with_suffix(".md").read_text(encoding="utf-8")), encoding="utf-8")
            (d / f"{name}.json").write_bytes(files.with_suffix(".json").read_bytes())
        print(f"  {name}: {secs[name]} s (exit {r.returncode})", flush=True)
    for name, fn in (("guard1_1-13.json", _guard1), ("guard3_12-13.json", _guard3), ("footnotes_12-13.json", _footnotes)):
        t = time.time()
        (d / name).write_text(fn(), encoding="utf-8")
        secs[name] = round(time.time() - t, 1)
        print(f"  {name}: {secs[name]} s", flush=True)
    return secs


# --- compare ------------------------------------------------------------------------------------------------------------

def compare(a: str, b: str) -> int:
    A, B = GOLDEN / a, GOLDEN / b
    bad = 0
    for sub in ("engine", "checks"):
        fa = {p.relative_to(A) for p in (A / sub).rglob("*") if p.is_file()} if (A / sub).exists() else set()
        fb = {p.relative_to(B) for p in (B / sub).rglob("*") if p.is_file()} if (B / sub).exists() else set()
        for f in sorted(fa | fb):
            if f not in fa or f not in fb:
                print(f"only in {'b' if f not in fa else 'a'}: {f}")
                bad += 1
                continue
            x, y = (A / f).read_bytes(), (B / f).read_bytes()
            if str(f).endswith(".gz"):
                x, y = gzip.decompress(x), gzip.decompress(y)
                if x != y:  # (a snapshot taken before `_sorted`: the same readings in another order)
                    ja, jb = json.loads(x), json.loads(y)
                    for j in (ja, jb):
                        for v in j.values():
                            v["switches"] = _sorted(v["switches"])
                    x, y = (json.dumps(j, ensure_ascii=False, sort_keys=True).encode() for j in (ja, jb))
            elif str(f).endswith(".txt"):
                x, y = (_norm(z.decode("utf-8")).encode() for z in (x, y))
            if x == y:
                print(f"same  {f}  ({len(x):,} bytes)")
                continue
            bad += 1
            print(f"DIFFERS {f}")
            if str(f).endswith(".json.gz"):
                ja, jb = json.loads(x), json.loads(y)
                n = 0
                for s in sorted(set(ja) | set(jb), key=int):
                    for k in ("marked", "plain_sha", "at_end", "choices", "candidates", "switches"):
                        if (ja.get(s) or {}).get(k) != (jb.get(s) or {}).get(k):
                            print(f"   sūrah {s}: {k}")
                            n += 1
                            if n > 20:
                                break
    print("IDENTICAL" if not bad else f"{bad} files differ")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("take")
    t.add_argument("--label", default="before")
    t.add_argument("--surah", default="1-114")
    t.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    t.add_argument("--only", choices=["engine", "checks"])
    t.add_argument("--extra", nargs="*", default=[], help="flags passed to the checks that take them (--no-cache)")
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    a = ap.parse_args()
    if a.cmd == "compare":
        sys.exit(compare(a.a, a.b))
    dest = GOLDEN / a.label
    dest.mkdir(parents=True, exist_ok=True)
    tf = dest / "timings.json"
    timings = json.loads(tf.read_text()) if tf.exists() else {}
    if a.only in (None, "engine"):
        t0 = time.time()
        secs = take_engine(dest, _range(a.surah), a.jobs)
        timings["engine"] = {"wall": round(time.time() - t0, 1), "jobs": secs}
        print(f"engine: {timings['engine']['wall']} s", flush=True)
        tf.write_text(json.dumps(timings, indent=1))
    if a.only in (None, "checks"):
        t0 = time.time()
        timings["checks"] = take_checks(dest, a.extra)
        timings["checks_wall"] = round(time.time() - t0, 1)
        tf.write_text(json.dumps(timings, indent=1))


if __name__ == "__main__":
    main()
