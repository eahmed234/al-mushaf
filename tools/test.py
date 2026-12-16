"""Run the test modules in parallel, one process each (standard library only).

    python3 tools/test.py                    # every tests/test_*.py, one process per module (run this before finishing)
    python3 tools/test.py -j 4               # at most 4 at once (default: the CPU count)
    python3 tools/test.py test_api test_farsh   # only these modules
    python3 tools/test.py -k engine_gaps     # only the modules whose name contains it (repeatable)
    python3 tools/test.py --changed          # only the modules that import what `git status` shows changed
    python3 tools/test.py --changed --dry    # say what --changed would run, and why, without running it
    python3 tools/test.py --before-push      # what holds back a push (select_before_push); CI runs every test at the push
    python3 tools/test.py --isolated         # each module in a fresh interpreter instead of forked from the runner
    python3 tools/test.py --strict           # CI: fail on any skipped test not listed in tests/ci_skips.txt

--changed reads the changed and untracked files from git (against HEAD) and maps each to the test
modules that exercise it: a test module itself; a Python module of the project, to every test module
whose imports reach it (read from the source with ast, local imports included); a file with no effect
on any test (docs, build/ outputs, the README, STATUS.md), to none. Anything else (data/, sources/,
a test helper, a Python file no test imports, a file the map can't place) runs everything, since a
test may read it. The full run stays the default and is what a session runs before finishing.

Each module runs in its own process, forked from the runner once it has read the Ḥafṣ spine (the one
load nearly every module starts with); the child runs what `python3 -m unittest tests.NAME` would, so
a module still sees no other module's state. --isolated starts a fresh interpreter per module instead.

Three things keep one slow module from holding the pool (build/fast_tests.md, 2026-12-08):

* Sharding. A module that took SHARD_OVER seconds or more last time (`build/test_times.json`, written by every
  run; until there is one, the modules named in HEAVY and every `test_model_*`) is split into jobs of whole tests, which run in
  parallel in forked children, longest first. A test is the smallest piece (its subTests stay together); a class
  that has a `setUpClass` stays in one job, so the fixture is built once. The module's line is printed once,
  with the shards' tests added up, and the run fails if they do not add up to the tests the module has. A module
  with `setUpModule` or `load_tests` is not split. Nothing is listed by hand: a new slow module is sharded from
  its second run.
* Warming. Modules named `test_model_*` all read the whole spine through the new model (`mushaf_model`: every
  base word, the sign set and the farsh variants; a module's own `warm()` adds what only it reads). The runner builds that once, while the
  first modules already run, and forks the model modules from the result. WARM_MODEL says which modules.
* Shared checks. `tests/shared.py`'s `kfgqpc_check` (checks.api.check of a rāwī and a sūrah) is read by several modules.
  Each test's run records which checks it asked for (build/test_checks.json, with how long each took; gitignored, no result
  is kept). The next run computes each once, in a few forked children that run several checks one after the other, and
  forks the modules that read them afterwards, so they inherit the results (held in memory: `shared._pre`). A planted run
  (a mock.patch active) and a Mushaf that is not the default one recompute, as does a module run alone or `--isolated`.
  The runner also parses KFGQPC's eight prints once before it forks (`warm`).

The same file orders the jobs: the slowest first, from last run's times, else HEAVY.

Prints one line per module as it finishes (tests run, `(S skipped, X expected failures)` when either is not zero,
seconds, OK/FAILED), the output of any module that failed, and a total (ran, skipped, expected failures). After the
total: the skipped tests by reason, and the expected failures by name. Exit status 1 if anything failed, and also if:

* a module ran nothing (no test selected, or every test skipped: `NOTHING RAN`);
* an @expectedFailure test passes (unexpected success);
* a `-k` or a module name matches no module (`--changed` selecting none still exits 0);
* with --strict, a test skipped that tests/ci_skips.txt does not list (the tests that cannot run where the private
  inputs are absent: GitHub's runner). A listed test that did not skip is only a note. With --strict a module whose
  every skip is listed is `NOTHING RAN` but does not fail.

Plain `python3 -m unittest` runs the same tests in one process and still works; this is the same suite, spread over the cores.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import pickle
import re
import subprocess
import sys
import tempfile
import textwrap
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = ("mushaf_core", "mushaf_model", "checks", "pipeline", "render", "tests")
# changed files that no test reads (an edit there runs no test module)
NO_TESTS = re.compile(r"^(docs/|build/|spike/REPORT\.md$|README\.md$|STATUS\.md$|\.gitignore$|\.claude/)")
# last run's seconds per test (gitignored): orders the jobs and says which modules to split. A test not in it counts 1 s.
TIMES = ROOT / "build" / "test_times.json"
# which checks.api checks each test asked for last time, and what each took (gitignored, like TIMES): the runner computes each
# once, in parallel, before it forks the modules that read it (tests/shared.py `kfgqpc_check`). Schedule only; no result is kept.
CHECKS = ROOT / "build" / "test_checks.json"
SHARD_OVER = 25.0     # seconds: a module that took this long last time is split into parallel jobs
# the slowest first, by CPU seconds of the 2026-12-14 run: the order, and the modules to split, until TIMES says better
HEAVY = ("test_engine_gaps_ya", "test_engine_gaps_iltiqa", "test_api", "test_engine_gaps_susi", "test_farsh_edits", "test_recorded",
         "test_engine_gaps_tanwin", "test_pipeline", "test_pack", "test_farsh_kfgqpc", "test_page", "test_check",
         "test_model_statements", "test_validate", "test_farsh_rebuild", "test_futuh_farsh_text", "test_spine", "test_engine_gaps",
         "test_sakt", "test_marks")
WARM_MODEL = "test_model_"   # modules with this prefix are forked after the model's whole-spine caches are built
CI_SKIPS = ROOT / "tests" / "ci_skips.txt"   # --strict: the tests allowed to skip (one id per line, # comments)


def run(name: str, pkg: str = "tests") -> tuple[dict, int, str]:
    """One module in a fresh interpreter (--isolated): this file's --child mode, which runs what
    `python3 -m unittest tests.NAME` runs and writes the same result record as a forked job."""
    t = time.time()
    with tempfile.NamedTemporaryFile("w+", encoding="utf-8") as secs:
        r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--child", f"{pkg}.{name}", secs.name],
                           cwd=ROOT, capture_output=True, text=True)
        secs.seek(0)
        info = _read_info(secs, t, r.stderr + r.stdout)
    return info, r.returncode, r.stderr + r.stdout


def _ran(err: str) -> int:
    m = re.search(r"^Ran (\d+) tests?", err, re.M)
    return int(m.group(1)) if m else 0


def _read_info(secs, t0: float, err: str) -> dict:
    """The child's result record; when it left none (it died), what the output says."""
    try:
        info = json.load(secs)
        info.setdefault("tests", {})
        return info
    except ValueError:
        return {"wall": time.time() - t0, "tests": {}, "count": _ran(err), "skipped": [], "xfail": [], "unexpected": []}


_HOLDER = re.compile(r"^(setUpClass|tearDownClass|setUpModule|tearDownModule) \((.+)\)$")


def _tid(test) -> str:
    """A test as `module.Class.test` (no package; a subTest as its test; a skipped fixture as `module.Class.setUpClass`)."""
    s = test.id()
    if m := _HOLDER.match(s):
        s = f"{m[2]}.{m[1]}"
    s = s.split(" (")[0]
    return s.split(".", 1)[1] if "." in s else s


def read_skip_list(text: str) -> set[str]:
    """The ids in tests/ci_skips.txt: one per line, blank lines and `#` comments (whole-line or trailing) ignored."""
    return {line.split("#")[0].strip() for line in text.splitlines() if line.split("#")[0].strip()}


def warm() -> None:
    """Load once, in the runner, what nearly every module reads first: the Ḥafṣ spine (sources/spine/hafs.jsonl,
    about 1.3 s per process), KFGQPC's prints (`checks.spine.kwords`, `render.numbering.kfgqpc_verses`: plain parses of
    the sources, read-only for the tests) and the model's tables every first reading loads (the spine words, the
    statements, the relations, the farsh files, the sign set: one reading of al-Fātiḥah, about 3 s per process). The
    modules' processes are forked from here and get it already parsed, from the files as they are now; it lives only as
    long as this run (build/fast_tests.md)."""
    sys.path.insert(0, str(ROOT))
    try:
        from mushaf_core import spine
        spine.words()
        # KFGQPC's eight prints, parsed once (about 1.5 s each for the words by sūrah and for the verses; a dozen modules read them)
        from checks.kfgqpc import FILES
        from checks.spine import kwords
        from render.numbering import kfgqpc_verses
        for rawi in FILES:
            kwords(rawi)
            kfgqpc_verses(rawi)
    except (ImportError, OSError, ValueError, KeyError):
        return  # not set up here: each module finds out for itself, as with --isolated
    try:   # (the jobs forked before warm_model, the shared checks first, start with these loaded)
        from mushaf_model.api import Mushaf
        Mushaf().prepare("hafs", "1")
    except (ImportError, OSError, ValueError, KeyError):
        pass


def warm_model(modules: list[str] = ()) -> None:
    """What the test_model_* modules would each build for themselves, built once: the new model's base word of every
    spine slot, the spine's sign set and the farsh variants (`mushaf_model/base.py`, `signs.py`, `variants.py`;
    `lru_cache`d pure functions of the sources, about a minute of CPU), and the data files each rāwī's first reading
    loads. Then each of `modules` that has a `warm()` function runs it: what its tests all look up first.
    Only the modules forked after this get it."""
    try:
        from mushaf_core.spine import words
        from mushaf_model import base, signs, variants
        signs.spine()
        for slot in words():
            base.base(slot)
        variants.variants()
        from mushaf_core.ruwat import RUWAT
        from mushaf_model.api import Mushaf
        for rawi in RUWAT:   # the first reading of each rāwī loads his data files (a few seconds of YAML in all)
            Mushaf().prepare(rawi, "1")
    except (ImportError, OSError):
        return  # as in warm()
    import importlib
    from mushaf_core.paths import SPINE
    for name in modules if SPINE.exists() else ():
        try:
            getattr(importlib.import_module(f"tests.{name}"), "warm", lambda: None)()
        except Exception:
            pass   # the module's own tests meet it again, and report it


class Job:
    """One child process: a whole module (`ids` None), or some of its tests (by id), and what it should weigh."""

    def __init__(self, module: str, ids: list[str] | None, weight: float, pkg: str = "tests", check: tuple | None = None):
        self.module, self.ids, self.weight, self.pkg = module, ids, weight, pkg
        self.model = module.startswith(WARM_MODEL)
        self.check = check               # ((rāwī, sūrah), ...): a job that only computes these checks (tests/shared.py), for the jobs that need them
        self.needs: frozenset = frozenset()   # the checks this job's tests read: it is forked once they are all computed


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


def load_checks() -> tuple[dict[str, list], dict[str, float]]:
    """(test id → the (rāwī, sūrah) checks it asked for last time, "rāwī:sūrah" → seconds the check took)."""
    try:
        d = json.loads(CHECKS.read_text(encoding="utf-8"))
        return {k: [tuple(x) for x in v] for k, v in d["asks"].items()}, {k: float(v) for k, v in d["seconds"].items()}
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return {}, {}


def save_checks(asks: dict[str, list], secs: dict[str, float], ran: set[str]) -> None:
    """Merge this run's asks into CHECKS: a test that ran (its id in `ran`) has its entry replaced (dropped when it asked for
    none); the seconds of a check are the last measured."""
    old, old_secs = load_checks()
    old = {k: v for k, v in old.items() if k not in ran}
    old.update({k: [list(x) for x in v] for k, v in asks.items() if v})
    old_secs.update({k: round(v, 1) for k, v in secs.items()})
    if not old and not old_secs:
        return
    CHECKS.parent.mkdir(exist_ok=True)
    tmp = CHECKS.with_suffix(".tmp")
    tmp.write_text(json.dumps({"asks": {k: [list(x) for x in v] for k, v in old.items()}, "seconds": old_secs},
                              indent=0, sort_keys=True), encoding="utf-8")
    tmp.replace(CHECKS)


def module_seconds(name: str, times: dict[str, float], pkg: str = "tests") -> float:
    return sum(v for k, v in times.items() if k.startswith(f"{pkg}.{name}."))


def plan(name: str, times: dict[str, float], jobs: int, shard: bool, pkg: str = "tests") -> tuple[list[Job], int | None]:
    """The jobs for one module, and the number of tests it has when it was split (None: run whole).

    A split module is cut into units: a test, or a whole class that has a `setUpClass` (its fixture is built once,
    in one job). The units are dealt, longest first, into at most about `jobs` shards of equal weight, a unit never
    cut. A module with `setUpModule`, `load_tests` or an import error is not split."""
    import importlib
    import unittest
    whole = [Job(name, None, module_seconds(name, times, pkg) or 1.0, pkg)]
    if not shard:
        return whole, None
    try:
        mod = importlib.import_module(f"{pkg}.{name}")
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
    return [Job(name, sorted(ids, key=order.get), w, pkg) for w, ids in bins], len(tests)


def _flatten(suite):
    import unittest
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from _flatten(t)
        else:
            yield t


def _run_job(job: Job, seconds_file, stream=None) -> int:
    """In the child: what `python3 -m unittest tests.NAME` runs (or just the tests in `job.ids`), with the seconds
    each test took (the time since the one before ended, so a class's fixture is counted in its first test), and
    what the run found: tests run, the skipped ones with their reasons (`[id, reason, counted]`: a skipped
    setUpClass/setUpModule is not a counted test), the expected failures and the unexpected successes."""
    import unittest

    class Timed(unittest.TextTestResult):
        def startTestRun(self):
            super().startTestRun()
            self.seconds, self.mark, self.asked = {}, time.time(), {}

        def stopTest(self, test):
            super().stopTest(test)
            now = time.time()
            self.seconds[test.id()], self.mark = now - self.mark, now
            if shared := sys.modules.get("tests.shared"):   # the checks the test read through it (a fixture's go to the first test)
                self.asked[test.id()] = shared.take_asked()

    t0, loader = time.time(), unittest.defaultTestLoader
    suite = loader.loadTestsFromNames([f"{job.pkg}.{job.module}"] if job.ids is None else job.ids)
    result = unittest.TextTestRunner(stream=stream, resultclass=Timed).run(suite)
    shared = sys.modules.get("tests.shared")
    json.dump({"wall": time.time() - t0, "tests": result.seconds, "count": result.testsRun,
               "skipped": [[_tid(t), r, type(t).__name__ != "_ErrorHolder"] for t, r in result.skipped],
               "xfail": [_tid(t) for t, _ in result.expectedFailures],
               "unexpected": [_tid(t) for t in result.unexpectedSuccesses],
               "asked": result.asked, "check_secs": {f"{r}:{s}": v for (r, s), v in shared._secs.items()} if shared else {}},
              seconds_file)   # (the runner may reap late)
    seconds_file.flush()
    return 0 if result.wasSuccessful() else 1


def _run_check(job: Job, f) -> int:
    """In the child: its (rāwī, sūrah) checks one after the other (tests/shared.py `compute_check`; the later ones run on what the
    first warmed), each pickled to `f` as it is done, with the seconds it took."""
    from tests import shared
    for key in job.check:
        t = time.time()
        r = shared.compute_check(*key)
        pickle.dump((key, r, time.time() - t), f)
        f.flush()
    return 0


def run_forked(todo: list[Job], jobs: int, done, warm_hook=None, on_check=None) -> None:
    """Each job in a child forked from this (warm) process, at most `jobs` at once, the heaviest first; `done` gets
    (job, the child's result record, cpu seconds, exit status, output) as each finishes.
    Jobs of a test_model_* module wait for `warm_hook` (warm_model), which runs here once the pool is full of the
    others (one process fewer meanwhile: this one is busy), so it overlaps their work.
    A job with `check` set only computes those checks in its child; `on_check(results, cpu seconds)` gets them here and
    hands it to `tests.shared` (so the jobs forked afterwards inherit it); a job with `needs` is forked once its checks
    are in (or failed: it then computes them itself)."""
    import tempfile
    todo, live, warmed, ready = sorted(todo, key=lambda j: -j.weight), {}, warm_hook is None, set()
    while todo or live:
        limit = jobs if warmed else max(jobs - 1, 1)
        while len(live) < limit:
            job = next((j for j in todo if (warmed or not j.model) and j.needs <= ready), None)
            if job is None:
                break
            todo.remove(job)
            out = tempfile.TemporaryFile(mode="w+", encoding="utf-8")
            secs = tempfile.TemporaryFile(mode="w+b" if job.check else "w+")
            sys.stdout.flush(), sys.stderr.flush()
            pid = os.fork()
            if pid == 0:  # the child: its output to the file, the job's tests, its status
                code = 1
                try:
                    os.dup2(out.fileno(), 1), os.dup2(out.fileno(), 2)
                    os.chdir(ROOT)
                    code = _run_check(job, secs) if job.check else _run_job(job, secs)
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
        if job.check:   # its results (those it finished, if the child died), then the jobs that read them may start
            got = []
            try:
                while True:
                    got.append(pickle.load(secs))
            except Exception:   # EOFError: all read
                pass
            out.close(), secs.close()
            ready.update(job.check)
            if on_check:
                on_check(got, usage.ru_utime + usage.ru_stime)
            continue
        info = _read_info(secs, t, err)
        out.close(), secs.close()
        done(job, info, usage.ru_utime + usage.ru_stime, os.waitstatus_to_exitcode(status), err)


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
            # a module named in a string: mock.patch("pipeline.farsh_books.anchor"), __import__("pipeline.farsh_text");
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


FROZEN_SECONDS = 25.0   # --before-push: the frozen modules run here, shortest first, up to this much work


def select_before_push(all_names: list[str], secs: dict[str, float], changed: list[str], frozen: set[str],
                       private: set[str], closure, source=lambda n: "") -> list[str]:
    """The modules to run before a push. CI runs every module at each push, so only these hold it back: the frozen ones,
    shortest first, within FROZEN_SECONDS; a changed test; the modules that import a changed file outside the engine (an edit
    to the engine or its data is held to the record, read before this); and, where an edit touches the farsh or pipeline/,
    those with tests CI skips (`private`: tests/ci_skips.txt). `closure(n)`: the modules n's imports reach; `source(n)`: its
    text (tools/ is no package: a test that uses one of its files names it)."""
    picked, spent = set(), 0.0
    for n in sorted(frozen & set(all_names), key=lambda n: (secs.get(n, 0.0), n)):
        if spent + secs.get(n, 0.0) <= FROZEN_SECONDS:
            picked.add(n)
            spent += secs.get(n, 0.0)
    for f in changed:
        mod = _module_of(ROOT / f) if f.endswith(".py") else None
        if mod and not mod.startswith(("mushaf_model", "mushaf_core")):
            picked |= {n for n in all_names if mod == f"tests.{n}" or mod in closure(n)}
        if f.startswith("tools/"):
            name = re.compile(rf"tools\b.*\b{re.escape(Path(f).stem)}\b")
            picked |= {n for n in all_names if name.search(source(n))}
        if f.startswith(("data/farsh", "pipeline/")):
            picked |= private
    return [n for n in all_names if n in picked]


def before_push(all_names: list[str]) -> list[str]:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tools import frozen
    graph = import_graph()
    lock, problems = frozen.read_lock(ROOT)
    if problems:   # (nothing to choose by)
        return list(all_names)
    secs: dict[str, float] = {}
    for k, v in load_times().items():
        n = k.split(".")[1] if k.count(".") >= 2 else k
        secs[n] = secs.get(n, 0.0) + v
    return select_before_push(all_names, secs, changed_files(), {Path(f).stem for f in lock if f.startswith("tests/test_")},
                              {i.split(".")[0] for i in read_skip_list(CI_SKIPS.read_text(encoding="utf-8"))},
                              lambda n: reaches(graph, f"tests.{n}"), lambda n: (ROOT / "tests" / f"{n}.py").read_text(encoding="utf-8"))


# -- what a module's jobs found, and the run's report -----------------------------------------------

def summarise(infos: list[dict], want: int | None, allowed: set[str] | None = None) -> dict:
    """One module's result record from its jobs' (a shard each, else one). `ran` is the tests that were not skipped
    (an expected failure ran); `problems` is why the module fails even if its processes exited 0: shards that do not
    add up to the module's tests, an unexpected success, nothing ran, and (when `allowed` is a set: --strict) a skip
    it does not list. A module in which nothing ran but every skip is listed is `nothing` and does not fail."""
    count = sum(i["count"] for i in infos)
    skipped = [(sid, reason) for i in infos for sid, reason, _ in i["skipped"]]
    ran = count - sum(1 for i in infos for *_, counted in i["skipped"] if counted)
    xfail = sorted(x for i in infos for x in i["xfail"])
    unexpected = sorted(x for i in infos for x in i["unexpected"])
    unlisted = sorted(sid for sid, _ in skipped if allowed is not None and sid not in allowed)
    problems = []
    if want is not None and count != want:
        problems.append(f"SHARDS RAN {count} TESTS, THE MODULE HAS {want}")
    if unexpected:
        problems.append("UNEXPECTED SUCCESS (an @expectedFailure test passes; take the decorator off): " + ", ".join(unexpected))
    nothing = ran <= 0
    if nothing and not (allowed is not None and skipped and not unlisted):
        problems.append(f"NOTHING RAN: {count} tests selected, {len(skipped)} skipped, none ran" if skipped or count
                        else "NOTHING RAN: the module selects no test")
    if unlisted:
        problems.append("UNLISTED SKIP (not in tests/ci_skips.txt): " + ", ".join(unlisted))
    return {"count": count, "ran": ran, "skipped": skipped, "xfail": xfail, "unexpected": unexpected,
            "nothing": nothing, "problems": problems}


def _wrap(text: str, indent: str = "    ") -> str:
    return textwrap.fill(text, width=118, initial_indent=indent, subsequent_indent=indent + "  ", break_on_hyphens=False)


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
            print(_wrap("; ".join(f"{c}: {' '.join(ts)}" for c, ts in by_class.items())))
    if xfail:
        print(f"expected failures ({len(xfail)}), known and open (a pass would fail the run):")
        for x in sorted(xfail):
            print(f"  {x}")
    for line in note:
        print(line)


def ahead_checks(todo: list[Job], pkg: str, jobs: int, count: list, secs: dict[str, float]):
    """Add to `todo` the jobs that compute, in parallel, the checks.api checks (rāwī, sūrah) the jobs' tests asked for last time
    (CHECKS), and set each job's `needs`: a module's job is forked once the checks it reads are in, with the results in
    tests/shared.py's memory (nothing is written to disk). The checks are dealt, longest first, into about half as many jobs
    as 3/5 of the processes (a job warms the engine for its later checks). Returns run_forked's `on_check`, or None when there is
    nothing to compute (no record yet, another package: each module then computes them itself, as `python3 -m unittest` does)."""
    if pkg != "tests":
        return None
    asks, took = load_checks()
    if not asks:
        return None
    for j in todo:
        ids = [i for i in asks if i.startswith(f"{pkg}.{j.module}.")] if j.ids is None else j.ids
        j.needs = frozenset(k for i in ids for k in asks.get(i, ()))
    keys = sorted(set().union(*(j.needs for j in todo)), key=lambda k: -took.get(f"{k[0]}:{k[1]}", 30.0))
    if not keys:
        return None
    bins: list[list] = [[0.0, []] for _ in range(max(1, min(round(jobs * 0.6), len(keys))))]
    for k in keys:
        b = min(bins, key=lambda b: b[0])
        b[0] += took.get(f"{k[0]}:{k[1]}", 30.0)
        b[1].append(k)
    todo += [Job("", None, 1000.0 + w, pkg, check=tuple(ks)) for w, ks in bins]   # first: the jobs that read them wait

    def on_check(got, cpu):
        from tests import shared
        for key, result, seconds in got:
            shared.preload(key, result)
            count[0] += 1
            count[1] += seconds
            secs[f"{key[0]}:{key[1]}"] = seconds
        count[2] += cpu
    return on_check


def execute(names: list[str], jobs: int, *, isolated: bool = False, allowed: set[str] | None = None,
            pkg: str = "tests", times: dict[str, float] | None = None, save: bool = True) -> int:
    """Run the modules `names` of package `pkg`, print the lines and the report, return the exit status.
    `allowed` (a set of test ids, or None) is --strict; `save` writes build/test_times.json."""
    times = load_times() if times is None else times
    last = {n: module_seconds(n, times, pkg) for n in names}
    names = sorted(names, key=lambda n: (-last[n], HEAVY.index(n) if n in HEAVY else len(HEAVY), n))
    t0, ran, failed, bad = time.time(), 0, [], []
    skipped: list[tuple[str, str]] = []
    xfail: list[str] = []
    mine: dict[str, dict] = {}   # a module's results, until its last job is in
    new_times: dict[str, float] = {}   # seconds per test of the modules that passed, for TIMES
    asked: dict[str, list] = {}        # test id → the checks it read, for CHECKS
    check_secs: dict[str, float] = {}  # "rāwī:sūrah" → seconds a check took
    shared_checks = [0, 0.0, 0.0]      # computed ahead for the modules that read them: how many, their wall seconds, their cpu

    def say(name, st):
        nonlocal ran
        sm = summarise([r[0] for r in st["got"]], st["want"], allowed)
        code = max(r[2] for r in st["got"])
        err = "".join(r[3] for r in st["got"])
        problems = sm["problems"] + ([f"EXIT STATUS {code}"] if code and not sm["problems"] and not err.strip() else [])
        ran += sm["ran"]
        skipped.extend(sm["skipped"])
        xfail.extend(sm["xfail"])
        secs = max(r[0]["wall"] for r in st["got"])   # the longest shard: what the module held the pool for
        shards = f" in {len(st['got'])} shards" if len(st["got"]) > 1 else ""
        cpu = sum(r[1] for r in st["got"])
        extra = f" ({len(sm['skipped'])} skipped, {len(sm['xfail'])} expected failures)" if sm["skipped"] or sm["xfail"] else ""
        bad_run = bool(code or sm["problems"])
        status = ("NOTHING RAN" if sm["nothing"] else "FAILED") if bad_run else "OK"
        if sm["nothing"] and not bad_run:
            status = "NOTHING RAN (skips listed)"
        print(f"{name:28} {sm['ran']:4} tests{extra} {secs:6.1f}s  cpu {cpu:6.1f}s  {status}{shards}", flush=True)
        if bad_run:
            failed.append(name)
            bad.append(f"===== {name} =====\n{err}" + "".join(f"\n{p}" for p in problems) + "\n")
        new_times.update(st["seconds"])   # a failed module's tests took their time too
        for r in st["got"]:
            asked.update(r[0].get("asked") or {})
            check_secs.update(r[0].get("check_secs") or {})

    def done(job, info, cpu, code, err):
        st = mine[job.module]
        st["got"].append((info, cpu, code, err))
        st["seconds"].update(info["tests"])
        if len(st["got"]) == st["jobs"]:
            say(job.module, st)

    if isolated or not hasattr(os, "fork"):
        def one(n):
            info, code, err = run(n, pkg)
            mine[n] = {"got": [(info, 0.0, code, err)], "want": None, "jobs": 1, "seconds": {}}
            say(n, mine[n])
        with ThreadPoolExecutor(jobs) as ex:
            for f in as_completed([ex.submit(one, n) for n in names]):
                f.result()
    else:
        warm()
        todo = []
        for n in names:
            js, want = plan(n, times, jobs, shard=last[n] >= SHARD_OVER or (not last[n] and (n in HEAVY or n.startswith(WARM_MODEL))), pkg=pkg)
            mine[n] = {"got": [], "want": want, "jobs": len(js), "seconds": {}}
            todo += js
        model = sorted({j.module for j in todo if j.model})
        on_check = ahead_checks(todo, pkg, jobs, shared_checks, check_secs)
        run_forked(todo, jobs, done, (lambda: warm_model(model)) if model else None, on_check)
        if save:
            save_times(new_times)
            save_checks(asked, check_secs, set(new_times))
    if shared_checks[0]:
        print(f"{'(checks read by several)':28} {shared_checks[0]:4} checks, computed once for the modules above"
              f" {shared_checks[1]:6.1f}s  cpu {shared_checks[2]:6.1f}s", flush=True)
    for b in bad:
        print(b)
    print(f"total: {ran} tests ran, {len(skipped)} skipped, {len(xfail)} expected failures in {time.time() - t0:.1f}s, "
          f"{len(names)} modules, " + (f"FAILED: {', '.join(failed)}" if failed else "all OK"))
    note = []
    if allowed is not None:
        did = {sid for sid, _ in skipped}
        free = sorted(i for i in allowed - did if i.split(".")[0] in names)
        if free:
            note = [f"note: {len(free)} tests listed in tests/ci_skips.txt did not skip here (right when the inputs are present): "
                    + ", ".join(f"{m}: {sum(1 for i in free if i.split('.')[0] == m)}" for m in sorted({i.split('.')[0] for i in free}))]
    report(skipped, xfail, note)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--child"]:   # --isolated's interpreter: one module, its result record to the file named
        sys.path[0:1] = [str(ROOT)]
        with open(argv[2], "w", encoding="utf-8") as f:
            return _run_job(Job(argv[1].partition(".")[2], None, 0.0, argv[1].partition(".")[0]), f)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("modules", nargs="*", help="test module names (default: all of tests/test_*.py)")
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("-k", action="append", default=[], metavar="NAME", help="only modules whose name contains NAME")
    ap.add_argument("--changed", action="store_true", help="only the modules the changed files reach (else everything)")
    ap.add_argument("--before-push", action="store_true", help="short frozen modules and those the edit touches (CI runs all)")
    ap.add_argument("--isolated", action="store_true",
                    help="each module in a fresh interpreter (python3 -m unittest), not forked from a warm runner")
    ap.add_argument("--strict", action="store_true",
                    help="CI: fail on any skipped test that tests/ci_skips.txt does not list")
    ap.add_argument("--dry", action="store_true", help="print the modules that would run, and why, and stop")
    a = ap.parse_args(argv)
    all_names = sorted(p.stem for p in (ROOT / "tests").glob("test_*.py"))
    names = [n.removeprefix("tests.").removesuffix(".py") for n in a.modules] or list(all_names)
    unknown = [n for n in names if n not in all_names]
    if unknown:
        print(f"no such test module: {', '.join(unknown)} (tests/test_*.py)")
        return 1
    if a.k:
        names = [n for n in names if any(k in n for k in a.k)]
    if a.changed:
        sel, why = select_changed(all_names)
        print("--changed:", *why, sep="\n  ")
        names = [n for n in names if n in sel]
    if a.before_push:
        names = before_push(all_names)
        left = [n for n in all_names if n not in names]
        print(f"left to CI: {len(left)} of {len(all_names)} modules: {' '.join(n.removeprefix('test_') for n in left)}")
    if not names and not a.changed:
        print(f"0 modules: {' '.join(a.modules + [f'-k {k}' for k in a.k])} matches no test module")
        return 1
    if a.dry or not names:
        print(f"{len(names)} modules: {' '.join(names) if names else '(none)'}")
        return 0
    allowed = read_skip_list(CI_SKIPS.read_text(encoding="utf-8")) if a.strict else None
    return execute(names, a.jobs, isolated=a.isolated, allowed=allowed)


if __name__ == "__main__":
    sys.exit(main())
