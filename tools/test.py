"""Run the test modules in parallel, a process each (standard library only).

    python3 tools/test.py                        # every tests/test_*.py
    python3 tools/test.py -j 4                   # at most 4 at once (default: the CPUs this process may use)
    python3 tools/test.py test_model test_sakt   # only these modules
    python3 tools/test.py -k idgham              # only the modules whose name contains it (repeatable)
    python3 tools/test.py --strict               # CI: also fail on any skipped test tests/ci_skips.txt does not list

Each module runs in a child forked from the runner, which has read the Ḥafṣ spine and KFGQPC's words once, so a module
sees no other module's state and no module reads those again. The runner builds the engine's library but never loads it:
the library's threads do not survive a fork. The modules that took longest last time
(build/test_times.json) start first.

Prints a line per module as it finishes (tests run, `(S skipped, X expected failures)` when either is not zero, seconds,
CPU seconds, status), the output of any module that failed, and a total. After the total: the skipped tests by reason,
and the expected failures by name. Exit status 1 if a module failed, and also if:

* a module ran nothing (no test, or every test skipped: `NOTHING RAN`);
* an @expectedFailure test passes (unexpected success);
* a `-k` or a module name matches no module;
* with --strict, a test skipped that tests/ci_skips.txt does not list (the tests that cannot run where the private
  inputs are absent: GitHub's runner). A listed test that did not skip is only a note. With --strict a module whose
  every skip is listed is `NOTHING RAN` but does not fail.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import textwrap
import time
import traceback
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMES = ROOT / "build" / "test_times.json"    # module → its seconds last time (gitignored): the order of the run
CI_SKIPS = ROOT / "tests" / "ci_skips.txt"    # --strict: the tests allowed to skip (one id per line, # comments)


def cpus() -> int:
    return len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1


def read_skip_list(text: str) -> set[str]:
    """The ids in tests/ci_skips.txt: one per line, blank lines and `#` comments (whole-line or trailing) ignored."""
    return {line.split("#")[0].strip() for line in text.splitlines() if line.split("#")[0].strip()}


def warm() -> None:
    """Read once, in the runner, what most modules read first: the Ḥafṣ spine and KFGQPC's eight prints (their words by
    sūrah and their verses). Build the engine's library, so that no two modules build it at once; do not load it."""
    sys.path.insert(0, str(ROOT))
    try:
        from mushaf_core import spine
        spine.words()
        from checks.kfgqpc import FILES
        from checks.spine import kwords
        from render.numbering import kfgqpc_verses
        for rawi in FILES:
            kwords(rawi)
            kfgqpc_verses(rawi)
        from mushaf_model import api
        api.build()
    except (ImportError, OSError, ValueError, KeyError, RuntimeError):
        return   # not set up here: each module finds out for itself


def engine_loaded() -> bool:
    """Whether this process has loaded the engine's library (after which it must not fork a test module)."""
    api = sys.modules.get("mushaf_model.api")
    return bool(api and api._library.cache_info().currsize)


def load_times() -> dict[str, float]:
    try:
        return {k: float(v) for k, v in json.loads(TIMES.read_text(encoding="utf-8")).items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def save_times(new: dict[str, float]) -> None:
    if new:
        TIMES.parent.mkdir(exist_ok=True)
        TIMES.write_text(json.dumps(load_times() | new, indent=0, sort_keys=True), encoding="utf-8")


def _tid(test) -> str:
    """A test as `module.Class.test` (no package; a subTest as its test; a skipped fixture as `module.Class.setUpClass`)."""
    s = test.id()
    kind, _, of = s.partition(" (")
    if kind in ("setUpClass", "tearDownClass", "setUpModule", "tearDownModule"):
        s = f"{of.rstrip(')')}.{kind}"
    return s.split(" (")[0].split(".", 1)[-1]


def run_module(name: str, f) -> int:
    """In the child: what `python3 -m unittest NAME` runs, and what it found written to `f`: the tests run, the skipped
    ones with their reasons (`[id, reason, counted]`: a skipped setUpClass or setUpModule is not a counted test), the
    expected failures and the unexpected successes."""
    result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromName(name))
    json.dump({"count": result.testsRun,
               "skipped": [[_tid(t), r, type(t).__name__ != "_ErrorHolder"] for t, r in result.skipped],
               "xfail": [_tid(t) for t, _ in result.expectedFailures],
               "unexpected": [_tid(t) for t in result.unexpectedSuccesses]}, f)
    return 0 if result.wasSuccessful() else 1


def _fork(name: str):
    """A child running the module `name`: its pid, the file of its output, the file of its result."""
    out, result = tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace"), tempfile.TemporaryFile("w+")
    sys.stdout.flush(), sys.stderr.flush()
    pid = os.fork()
    if pid:
        return pid, out, result
    code = 1
    try:
        os.dup2(out.fileno(), 1), os.dup2(out.fileno(), 2)
        os.chdir(ROOT)
        code = run_module(name, result)
    except BaseException:
        traceback.print_exc()
    finally:
        sys.stdout.flush(), sys.stderr.flush(), result.flush()
        os._exit(code)


def summarise(info: dict | None, code: int, allowed: set[str] | None = None) -> dict:
    """One module's run from its result record (None: it left none) and exit status. `ran` is the tests that were not
    skipped (an expected failure ran); `problems` is why the module fails beside its own failing tests: it died, an
    unexpected success, nothing ran, and (when `allowed` is a set: --strict) a skip it does not list. A module in which
    nothing ran but every skip is listed is `nothing` and does not fail."""
    died = info is None
    info = info or {"count": 0, "skipped": [], "xfail": [], "unexpected": []}
    skipped = [(sid, reason) for sid, reason, _ in info["skipped"]]
    ran = info["count"] - sum(1 for *_, counted in info["skipped"] if counted)
    unlisted = sorted(sid for sid, _ in skipped if allowed is not None and sid not in allowed)
    problems = []
    if died:
        problems.append(f"DIED with no result (exit status {code})")
    if info["unexpected"]:
        problems.append("UNEXPECTED SUCCESS (an @expectedFailure test passes; take the decorator off): "
                        + ", ".join(sorted(info["unexpected"])))
    nothing = ran <= 0
    if nothing and not (allowed is not None and skipped and not unlisted):
        problems.append(f"NOTHING RAN: {info['count']} tests selected, {len(skipped)} skipped, none ran"
                        if skipped or info["count"] else "NOTHING RAN: the module selects no test")
    if unlisted:
        problems.append("UNLISTED SKIP (not in tests/ci_skips.txt): " + ", ".join(unlisted))
    return {"ran": ran, "skipped": skipped, "xfail": sorted(info["xfail"]), "nothing": nothing, "problems": problems,
            "failed": bool(code or problems)}


def report(skipped: list[tuple[str, str]], xfail: list[str], note: list[str] = ()) -> None:
    """After the total: the skipped tests grouped by reason (reason, count, then the tests by class), the expected
    failures by name, and any note."""
    if skipped:
        print(f"skipped ({len(skipped)}):")
        by_reason: dict[str, list[str]] = {}
        for sid, reason in skipped:
            by_reason.setdefault(reason, []).append(sid)
        for reason, ids in sorted(by_reason.items(), key=lambda kv: -len(kv[1])):
            print(f"  {reason} ({len(ids)})")
            by_class: dict[str, list[str]] = {}
            for sid in sorted(ids):
                head, _, leaf = sid.rpartition(".")
                by_class.setdefault(head, []).append(leaf)
            print(textwrap.fill("; ".join(f"{c}: {' '.join(ts)}" for c, ts in by_class.items()), width=118,
                                initial_indent="    ", subsequent_indent="      ", break_on_hyphens=False))
    if xfail:
        print(f"expected failures ({len(xfail)}), known and open (a pass would fail the run):")
        for x in sorted(xfail):
            print(f"  {x}")
    for line in note:
        print(line)


def execute(names: list[str], jobs: int, allowed: set[str] | None = None, pkg: str = "tests",
            times: dict[str, float] | None = None) -> int:
    """Run the modules `names` of package `pkg`, print the lines and the report, return the exit status. `allowed` (a
    set of test ids, or None) is --strict. With `times` given, build/test_times.json is neither read nor written."""
    keep = times is None
    times = load_times() if keep else times
    todo = sorted(names, key=lambda n: (-times.get(n, 0.0), n))
    warm()
    t0, ran, failed, bad, new, live = time.time(), 0, [], [], {}, {}
    skipped: list[tuple[str, str]] = []
    xfail: list[str] = []
    while todo or live:
        while todo and len(live) < jobs:
            name = todo.pop(0)
            pid, out, result = _fork(f"{pkg}.{name}")
            live[pid] = (name, time.time(), out, result)
        pid, status, used = os.wait4(-1, 0)
        name, began, out, result = live.pop(pid)
        out.seek(0), result.seek(0)
        try:
            info = json.load(result)
        except ValueError:
            info = None
        s = summarise(info, os.waitstatus_to_exitcode(status), allowed)
        err = out.read()
        out.close(), result.close()
        ran += s["ran"]
        skipped += s["skipped"]
        xfail += s["xfail"]
        new[name] = round(time.time() - began, 2)
        counts = f" ({len(s['skipped'])} skipped, {len(s['xfail'])} expected failures)"
        extra = counts if s["skipped"] or s["xfail"] else ""
        state = ("NOTHING RAN" if s["nothing"] else "FAILED") if s["failed"] else \
            "NOTHING RAN (skips listed)" if s["nothing"] else "OK"
        cpu = used.ru_utime + used.ru_stime
        print(f"{name:28} {s['ran']:4} tests{extra} {new[name]:6.1f}s  cpu {cpu:6.1f}s  {state}", flush=True)
        if s["failed"]:
            failed.append(name)
            bad.append("\n".join([f"===== {name} =====", err, *s["problems"]]) + "\n")
    if keep:
        save_times(new)
    for b in bad:
        print(b)
    print(f"total: {ran} tests ran, {len(skipped)} skipped, {len(xfail)} expected failures in {time.time() - t0:.1f}s, "
          f"{len(names)} modules, " + (f"FAILED: {', '.join(failed)}" if failed else "all OK"))
    note = []
    if allowed is not None:
        free = [i for i in allowed - {sid for sid, _ in skipped} if i.split(".")[0] in names]
        if free:
            by = [i.split(".")[0] for i in free]
            note = [f"note: {len(free)} tests listed in tests/ci_skips.txt did not skip here (right when the inputs "
                    "are present): " + ", ".join(f"{m}: {by.count(m)}" for m in sorted(set(by)))]
    report(skipped, xfail, note)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("modules", nargs="*", help="test module names (default: all of tests/test_*.py)")
    ap.add_argument("-j", "--jobs", type=int, default=cpus())
    ap.add_argument("-k", action="append", default=[], metavar="NAME", help="only modules whose name contains NAME")
    ap.add_argument("--strict", action="store_true",
                    help="CI: fail on any skipped test that tests/ci_skips.txt does not list")
    a = ap.parse_args(argv)
    every = sorted(p.stem for p in (ROOT / "tests").glob("test_*.py"))
    names = [n.removeprefix("tests.").removesuffix(".py") for n in a.modules] or every
    unknown = [n for n in names if n not in every]
    if unknown:
        print(f"no such test module: {', '.join(unknown)} (tests/test_*.py)")
        return 1
    if a.k:
        names = [n for n in names if any(k in n for k in a.k)]
    if not names:
        print(f"0 modules: {' '.join(a.modules + [f'-k {k}' for k in a.k])} matches no test module")
        return 1
    allowed = read_skip_list(CI_SKIPS.read_text(encoding="utf-8")) if a.strict else None
    return execute(names, a.jobs, allowed=allowed)


if __name__ == "__main__":
    sys.exit(main())
