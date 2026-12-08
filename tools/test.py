"""Run the test modules in parallel, one process each (standard library only).

    python3 tools/test.py                    # every tests/test_*.py, one process per module (run this before finishing)
    python3 tools/test.py -j 4               # at most 4 at once (default: the CPU count)
    python3 tools/test.py test_api test_farsh   # only these modules
    python3 tools/test.py -k engine_gaps     # only the modules whose name contains it (repeatable)
    python3 tools/test.py --changed          # only the modules that import what `git status` shows changed
    python3 tools/test.py --changed --dry    # say what --changed would run, and why, without running it
    python3 tools/test.py --isolated         # each module in a fresh interpreter instead of forked from the runner

--changed reads the changed and untracked files from git (against HEAD) and maps each to the test
modules that exercise it: a test module itself; a Python module of the project, to every test module
whose imports reach it (read from the source with ast, local imports included); a file with no effect
on any test (docs, build/ outputs, the README, STATUS.md), to none. Anything else (data/, sources/,
a test helper, a Python file no test imports, a file the map can't place) runs everything, since a
test may read it. The full run stays the default and is what a session runs before finishing.

Each module runs in its own process, forked from the runner once it has read the Ḥafṣ spine (the one
load nearly every module starts with); the child runs what `python3 -m unittest tests.NAME` would, so
a module still sees no other module's state. --isolated starts a fresh interpreter per module instead.

Two things keep one slow module from holding the pool (build/fast_tests.md, 2026-12-08):

* Sharding. A module that took SHARD_OVER seconds or more last time (`build/test_times.json`, written by every
  run; until there is one, the modules named in HEAVY and every `test_model_*`) is split into jobs of whole tests, which run in
  parallel in forked children, longest first. A test is the smallest piece (its subTests stay together); a class
  that has a `setUpClass` stays in one job, so the fixture is built once. The module's line is printed once,
  with the shards' tests added up, and the run fails if they do not add up to the tests the module has. A module
  with `setUpModule` or `load_tests` is not split. Nothing is listed by hand: a new slow module is sharded from
  its second run.
* Warming. Modules named `test_model_*` all read the whole spine through the new model (`mushaf_model`: every
  base word, the sign set and the farsh variants), and most look their places up in the old engine's occurrences
  (a module's own `warm()`: tests/test_model_hamz.py's `warm_places`). The runner builds that once, while the
  first modules already run, and forks the model modules from the result. WARM_MODEL says which modules.

The same file orders the jobs: the slowest first, from last run's times, else HEAVY.

Prints one line per module as it finishes (tests run, seconds, OK/FAILED), the output of any
module that failed, and a total. Exit status 1 if anything failed. Plain `python3 -m unittest`
runs the same tests in one process and still works; this is the same suite, spread over the cores.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = ("mushaf_data", "mushaf_model", "checks", "pipeline", "render", "tests")
# changed files that no test reads (an edit there runs no test module)
NO_TESTS = re.compile(r"^(docs/|build/|spike/REPORT\.md$|README\.md$|STATUS\.md$|\.gitignore$|\.claude/)")
# last run's seconds per test (gitignored): orders the jobs and says which modules to split. A test not in it counts 1 s.
TIMES = ROOT / "build" / "test_times.json"
SHARD_OVER = 25.0     # seconds: a module that took this long last time is split into parallel jobs
# the slowest first, measured 2026-12-08: the order, and the modules to split, until TIMES says better
HEAVY = ("test_model_hamz", "test_model_rules", "test_model_idgham", "test_model_variants", "test_page",
         "test_farsh_edits", "test_engine_gaps_susi", "test_mudgham", "test_farsh_rebuild", "test_pack", "test_switches",
         "test_kfgqpc", "test_pipeline", "test_model_segments", "test_futuh", "test_engine_gaps_iltiqa",
         "test_futuh_editions", "test_api", "test_engine_gaps_ya", "test_farsh_kfgqpc", "test_futuh_fill",
         "test_engine_gaps_tanwin", "test_spine", "test_futuh_waqf", "test_footnote_pilot")
WARM_MODEL = "test_model_"   # modules with this prefix are forked after the model's whole-spine caches are built


def run(name: str) -> tuple[str, int, float, int, str]:
    """One module in a fresh interpreter, as `python3 -m unittest tests.NAME` (--isolated)."""
    t = time.time()
    r = subprocess.run([sys.executable, "-m", "unittest", f"tests.{name}"], cwd=ROOT, capture_output=True, text=True)
    return name, _ran(r.stderr), time.time() - t, r.returncode, r.stderr


def _ran(err: str) -> int:
    m = re.search(r"^Ran (\d+) tests?", err, re.M)
    return int(m.group(1)) if m else 0


def warm() -> None:
    """Load once, in the runner, what nearly every module reads first: the Ḥafṣ spine (sources/spine/hafs.jsonl,
    about 1.3 s per process). The modules' processes are forked from here and get it already parsed, from the
    file as it is now; it lives only as long as this run (build/fast_tests.md)."""
    sys.path.insert(0, str(ROOT))
    try:
        from mushaf_data import spine
        spine.words()
    except (ImportError, OSError):
        pass  # not set up here: each module finds out for itself, as with --isolated


def warm_model(modules: list[str] = ()) -> None:
    """What the test_model_* modules would each build for themselves, built once: the new model's base word of every
    spine slot, the spine's sign set and the farsh variants (`mushaf_model/base.py`, `signs.py`, `variants.py`;
    `lru_cache`d pure functions of the sources, about a minute of CPU), and the data files each rāwī's first reading
    loads. Then each of `modules` that has a `warm()` function runs it: what its tests all look up first (the old
    engine's occurrences their places come from: test_model_hamz.warm). Only the modules forked after this get it."""
    try:
        from mushaf_data.spine import words
        from mushaf_model import base, signs, variants
        signs.spine()
        for slot in words():
            base.base(slot)
        variants.variants()
        from mushaf_data.api import Mushaf
        from mushaf_data.ruwat import RUWAT
        for rawi in RUWAT:   # the first reading of each rāwī loads his data files (a few seconds of YAML in all)
            Mushaf().prepare(rawi, "1")
    except (ImportError, OSError):
        return  # as in warm()
    import importlib
    from mushaf_data.paths import SPINE
    for name in modules if SPINE.exists() else ():
        try:
            getattr(importlib.import_module(f"tests.{name}"), "warm", lambda: None)()
        except Exception:
            pass   # the module's own tests meet it again, and report it


class Job:
    """One child process: a whole module (`ids` None), or some of its tests (by id), and what it should weigh."""

    def __init__(self, module: str, ids: list[str] | None, weight: float):
        self.module, self.ids, self.weight = module, ids, weight
        self.model = module.startswith(WARM_MODEL)


def load_times() -> dict[str, float]:
    try:
        return {k: float(v) for k, v in json.loads(TIMES.read_text(encoding="utf-8")).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def save_times(new: dict[str, float]) -> None:
    """Merge this run's seconds per test into TIMES. A test that got faster fades (to 70 % of its last time at most
    per run): the machine is often busy, and one quick run should not un-split a slow module. The tests of a module
    that ran and are no longer in it are dropped (a case list split into tests leaves the old test's name behind)."""
    if not new:
        return
    old = load_times()
    ran = {".".join(k.split(".")[:2]) for k in new}   # a test of a module that ran and is not in it was removed or renamed
    old = {k: v for k, v in old.items() if ".".join(k.split(".")[:2]) not in ran or k in new}
    old.update({k: round(max(v, 0.7 * old.get(k, 0.0)), 2) for k, v in new.items()})
    TIMES.parent.mkdir(exist_ok=True)
    tmp = TIMES.with_suffix(".tmp")
    tmp.write_text(json.dumps(old, indent=0, sort_keys=True), encoding="utf-8")
    tmp.replace(TIMES)


def module_seconds(name: str, times: dict[str, float]) -> float:
    return sum(v for k, v in times.items() if k.startswith(f"tests.{name}."))


def plan(name: str, times: dict[str, float], jobs: int, shard: bool) -> tuple[list[Job], int | None]:
    """The jobs for one module, and the number of tests it has when it was split (None: run whole).

    A split module is cut into units: a test, or a whole class that has a `setUpClass` (its fixture is built once,
    in one job). The units are dealt, longest first, into at most about `jobs` shards of equal weight, a unit never
    cut. A module with `setUpModule`, `load_tests` or an import error is not split."""
    import importlib
    import unittest
    whole = [Job(name, None, module_seconds(name, times) or 1.0)]
    if not shard:
        return whole, None
    try:
        mod = importlib.import_module(f"tests.{name}")
        if hasattr(mod, "setUpModule") or hasattr(mod, "load_tests"):
            return whole, None
        tests = list(_flatten(unittest.defaultTestLoader.loadTestsFromModule(mod)))
    except Exception:
        return whole, None
    if len(tests) < 2 or any(type(t).__name__ == "_FailedTest" for t in tests):
        return whole, None
    units: dict = {}
    for t in tests:
        cls = type(t)
        fixture = cls.setUpClass.__func__ is not unittest.TestCase.setUpClass.__func__
        units.setdefault(cls if fixture else t.id(), []).append(t.id())
    weighted = sorted(((sum(times.get(i, 1.0) for i in ids), ids) for ids in units.values()), key=lambda u: -u[0])
    cap = max(weighted[0][0], sum(w for w, _ in weighted) / max(jobs, 1))
    bins: list[list] = []   # [weight, ids]
    for w, ids in weighted:
        fit = [b for b in bins if b[0] + w <= cap]
        b = min(fit, key=lambda b: b[0]) if fit else None
        if b is None:
            bins.append(b := [0.0, []])
        b[0] += w
        b[1] += ids
    order = {t.id(): k for k, t in enumerate(tests)}
    return [Job(name, sorted(ids, key=order.get), w) for w, ids in bins], len(tests)


def _flatten(suite):
    import unittest
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from _flatten(t)
        else:
            yield t


def _run_job(job: Job, seconds_file) -> int:
    """In the child: what `python3 -m unittest tests.NAME` runs (or just the tests in `job.ids`), with the seconds
    each test took (the time since the one before ended, so a class's fixture is counted in its first test)."""
    import unittest

    class Timed(unittest.TextTestResult):
        def startTestRun(self):
            super().startTestRun()
            self.seconds, self.mark = {}, time.time()

        def stopTest(self, test):
            super().stopTest(test)
            now = time.time()
            self.seconds[test.id()], self.mark = now - self.mark, now

    t0, loader = time.time(), unittest.defaultTestLoader
    suite = loader.loadTestsFromNames([f"tests.{job.module}"] if job.ids is None else job.ids)
    result = unittest.TextTestRunner(resultclass=Timed).run(suite)
    json.dump({"wall": time.time() - t0, "tests": result.seconds}, seconds_file)   # (the runner may reap late)
    return 0 if result.wasSuccessful() else 1


def run_forked(todo: list[Job], jobs: int, done, warm_hook=None) -> None:
    """Each job in a child forked from this (warm) process, at most `jobs` at once, the heaviest first; `done` gets
    (job, tests run, wall seconds, cpu seconds, exit status, output, seconds per test) as each finishes.
    Jobs of a test_model_* module wait for `warm_hook` (warm_model), which runs here once the pool is full of the
    others (one process fewer meanwhile: this one is busy), so it overlaps their work."""
    import tempfile
    todo, live, warmed = sorted(todo, key=lambda j: -j.weight), {}, warm_hook is None
    while todo or live:
        limit = jobs if warmed else max(jobs - 1, 1)
        while len(live) < limit:
            job = next((j for j in todo if warmed or not j.model), None)
            if job is None:
                break
            todo.remove(job)
            out, secs = tempfile.TemporaryFile(mode="w+", encoding="utf-8"), tempfile.TemporaryFile(mode="w+")
            sys.stdout.flush(), sys.stderr.flush()
            pid = os.fork()
            if pid == 0:  # the child: its output to the file, the job's tests, its status
                code = 1
                try:
                    os.dup2(out.fileno(), 1), os.dup2(out.fileno(), 2)
                    os.chdir(ROOT)
                    code = _run_job(job, secs)
                except BaseException:
                    import traceback
                    traceback.print_exc()
                finally:
                    sys.stdout.flush(), sys.stderr.flush(), secs.flush()
                    os._exit(code)
            live[pid] = (job, time.time(), out, secs)
        if not warmed and (len(live) >= limit or not any(not j.model for j in todo)):
            warm_hook()
            warmed = True
            continue
        if not live:
            break
        pid, status, usage = os.wait4(-1, 0)
        job, t, out, secs = live.pop(pid)
        out.seek(0), secs.seek(0)
        err = out.read()
        try:
            seconds = json.load(secs)
        except ValueError:
            seconds = {"wall": time.time() - t, "tests": {}}
        out.close(), secs.close()
        done(job, _ran(err), seconds["wall"], usage.ru_utime + usage.ru_stime,
             os.waitstatus_to_exitcode(status), err, seconds["tests"])


# -- --changed: which test modules a change reaches -----------------------------------------------

def _module_of(path: Path) -> str | None:
    rel = path.relative_to(ROOT).with_suffix("")
    parts = rel.parts
    if not parts or parts[0] not in PACKAGES:
        return None
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _imports(mod: str, path: Path, known: set[str]) -> set[str]:
    """The project modules `mod` imports anywhere in its source (top level or inside a function)."""
    pkg = mod if path.name == "__init__.py" else mod.rpartition(".")[0]
    out = set()
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            names = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            base = n.module or ""
            if n.level:
                up = pkg.split(".")
                up = up[: len(up) - (n.level - 1)] if n.level > 1 else up
                base = ".".join(up + ([base] if base else []))
            names = [base] + [f"{base}.{a.name}" for a in n.names]
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.split(".")[0] in PACKAGES:
            # a module named in a string: mock.patch("pipeline.anchor.find"), __import__("pipeline.farsh_text");
            # a docstring that names one counts too (more modules run, never fewer)
            names = re.findall(r"\b(?:" + "|".join(PACKAGES) + r")(?:\.\w+)+", n.value)
        else:
            continue
        for x in names:
            # the module itself and each package on its way (importing a.b.c runs a/__init__ and a/b/__init__)
            parts = x.split(".")
            out.update(p for p in (".".join(parts[:i]) for i in range(1, len(parts) + 1)) if p in known)
    return out


def import_graph() -> dict[str, set[str]]:
    files = {m: p for pkg in PACKAGES for p in (ROOT / pkg).rglob("*.py") if (m := _module_of(p))}
    known = set(files)
    return {m: _imports(m, p, known) for m, p in files.items()}


def reaches(graph: dict[str, set[str]], start: str) -> set[str]:
    seen, todo = set(), [start]
    while todo:
        m = todo.pop()
        if m not in seen:
            seen.add(m)
            todo += graph.get(m, ())
    return seen


def changed_files() -> list[str]:
    """Changed, staged and untracked files against HEAD (paths from the repo root)."""
    r = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--no-renames"], cwd=ROOT,
                       capture_output=True, text=True, check=True)
    return sorted({line[3:].strip().strip('"') for line in r.stdout.splitlines() if line.strip()})


def select_changed(all_names: list[str]) -> tuple[list[str], list[str]]:
    """(test modules to run, one line per changed file saying why)."""
    graph = import_graph()
    closure = {n: reaches(graph, f"tests.{n}") for n in all_names}
    picked, why = set(), []
    for f in changed_files():
        p = ROOT / f
        if NO_TESTS.match(f):
            why.append(f"{f}: no test reads it")
            continue
        mod = _module_of(p) if f.endswith(".py") else None
        if mod and mod.startswith("tests.test_") and mod[6:] in all_names:
            picked.add(mod[6:])
            why.append(f"{f}: itself")
            continue
        if mod:  # a project module, or a test helper (tests/needs.py, tests/shared.py)
            hit = sorted(n for n, c in closure.items() if mod in c)
            if hit:
                picked.update(hit)
                why.append(f"{f}: imported by {', '.join(hit)}")
                continue
            why.append(f"{f}: no test imports it (it may be run some other way): EVERYTHING")
            return list(all_names), why
        if f.endswith(".py") and not p.exists():
            why.append(f"{f}: deleted: EVERYTHING")
        else:
            why.append(f"{f}: not mapped (data/, sources/, tools/, ...): EVERYTHING")
        return list(all_names), why
    return [n for n in all_names if n in picked], why


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("modules", nargs="*", help="test module names (default: all of tests/test_*.py)")
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("-k", action="append", default=[], metavar="NAME", help="only modules whose name contains NAME")
    ap.add_argument("--changed", action="store_true", help="only the modules the changed files reach (else everything)")
    ap.add_argument("--isolated", action="store_true",
                    help="each module in a fresh interpreter (python3 -m unittest), not forked from a warm runner")
    ap.add_argument("--dry", action="store_true", help="print the modules that would run, and why, and stop")
    a = ap.parse_args()
    all_names = sorted(p.stem for p in (ROOT / "tests").glob("test_*.py"))
    names = [n.removeprefix("tests.").removesuffix(".py") for n in a.modules] or list(all_names)
    if a.k:
        names = [n for n in names if any(k in n for k in a.k)]
    if a.changed:
        sel, why = select_changed(all_names)
        print("--changed:", *why, sep="\n  ")
        names = [n for n in names if n in sel]
    if a.dry or not names:
        print(f"{len(names)} modules: {' '.join(names) if names else '(none)'}")
        return 0
    times = load_times()
    last = {n: module_seconds(n, times) for n in names}
    names.sort(key=lambda n: (-last[n], HEAVY.index(n) if n in HEAVY else len(HEAVY), n))
    t0, total, failed, bad = time.time(), 0, [], []
    mine: dict[str, dict] = {}   # a module's results, until its last job is in
    new_times: dict[str, float] = {}   # seconds per test of the modules that passed, for TIMES

    def say(name, st):
        nonlocal total
        n, code, err = sum(r[0] for r in st["got"]), max(r[3] for r in st["got"]), "".join(r[4] for r in st["got"])
        if st["want"] is not None and n != st["want"]:   # shards that do not add up to the module's tests
            code, err = 1, err + f"\nSHARDS RAN {n} TESTS, THE MODULE HAS {st['want']}\n"
        total += n
        secs = max(r[1] for r in st["got"])   # the longest shard: what the module held the pool for
        shards = f" in {len(st['got'])} shards" if len(st["got"]) > 1 else ""
        cpu = sum(r[2] for r in st["got"])
        print(f"{name:28} {n:4} tests {secs:6.1f}s  cpu {cpu:6.1f}s  {'OK' if code == 0 else 'FAILED'}{shards}", flush=True)
        if code:
            failed.append(name)
            bad.append(f"===== {name} =====\n{err}")
        new_times.update(st["seconds"])   # a failed module's tests took their time too

    def done(job, n, secs, cpu, code, err, seconds):
        st = mine[job.module]
        st["got"].append((n, secs, cpu, code, err))
        st["seconds"].update(seconds)
        if len(st["got"]) == st["jobs"]:
            say(job.module, st)

    if a.isolated or not hasattr(os, "fork"):
        def one(r):
            name, n, secs, code, err = r
            mine[name] = {"got": [(n, secs, 0.0, code, err)], "want": None, "jobs": 1, "seconds": {}}
            say(name, mine[name])
        with ThreadPoolExecutor(a.jobs) as ex:
            for f in as_completed([ex.submit(run, n) for n in names]):
                one(f.result())
    else:
        warm()
        todo = []
        for n in names:
            js, want = plan(n, times, a.jobs, shard=last[n] >= SHARD_OVER or (not last[n] and (n in HEAVY or n.startswith(WARM_MODEL))))
            mine[n] = {"got": [], "want": want, "jobs": len(js), "seconds": {}}
            todo += js
        model = sorted({j.module for j in todo if j.model})
        run_forked(todo, a.jobs, done, (lambda: warm_model(model)) if model else None)
        if not a.isolated:
            save_times(new_times)
    for b in bad:
        print(b)
    print(f"total: {total} tests in {time.time() - t0:.1f}s, {len(names)} modules, "
          + (f"FAILED: {', '.join(failed)}" if failed else "all OK"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
