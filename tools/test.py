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

Prints one line per module as it finishes (tests run, seconds, OK/FAILED), the output of any
module that failed, and a total. Exit status 1 if anything failed. Plain `python3 -m unittest`
runs the same tests in one process and still works; this is the same suite, spread over the cores.
"""
from __future__ import annotations

import argparse
import ast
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
# the slowest first (measured, build/fast_tests.md), so the pool is not left waiting on one at the end
HEAVY = ("test_futuh", "test_engine_gaps_iltiqa", "test_futuh_editions", "test_kfgqpc", "test_api", "test_engine_gaps_ya",
         "test_pipeline", "test_farsh_kfgqpc", "test_engine_gaps_susi", "test_futuh_fill", "test_engine_gaps_tanwin",
         "test_mudgham", "test_spine", "test_futuh_waqf", "test_footnote_pilot")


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


def run_forked(names: list[str], jobs: int, done) -> None:
    """Each module in a child forked from this (warm) process, at most `jobs` at once; `done` gets each result
    as it finishes. The child runs exactly what `python3 -m unittest tests.NAME` runs."""
    import tempfile
    import unittest
    todo, live = list(names), {}
    while todo or live:
        while todo and len(live) < jobs:
            name = todo.pop(0)
            out = tempfile.TemporaryFile(mode="w+", encoding="utf-8")
            sys.stdout.flush(), sys.stderr.flush()
            pid = os.fork()
            if pid == 0:  # the child: its output to the file, the module's tests, its status
                code = 1
                try:
                    os.dup2(out.fileno(), 1), os.dup2(out.fileno(), 2)
                    os.chdir(ROOT)
                    prog = unittest.main(module=None, argv=["python3 -m unittest", f"tests.{name}"], exit=False)
                    code = 0 if prog.result.wasSuccessful() else 1
                except BaseException:
                    import traceback
                    traceback.print_exc()
                finally:
                    sys.stdout.flush(), sys.stderr.flush()
                    os._exit(code)
            live[pid] = (name, time.time(), out)
        pid, status = os.wait()
        name, t, out = live.pop(pid)
        out.seek(0)
        err = out.read()
        out.close()
        done((name, _ran(err), time.time() - t, os.waitstatus_to_exitcode(status), err))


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
    names.sort(key=lambda n: (HEAVY.index(n) if n in HEAVY else len(HEAVY), n))
    t0, total, failed, bad = time.time(), 0, [], []

    def done(res):
        nonlocal total
        name, n, secs, code, err = res
        total += n
        print(f"{name:28} {n:4} tests {secs:6.1f}s  {'OK' if code == 0 else 'FAILED'}", flush=True)
        if code:
            failed.append(name)
            bad.append(f"===== {name} =====\n{err}")
    if a.isolated or not hasattr(os, "fork"):
        with ThreadPoolExecutor(a.jobs) as ex:
            for f in as_completed([ex.submit(run, n) for n in names]):
                done(f.result())
    else:
        warm()
        run_forked(names, a.jobs, done)
    for b in bad:
        print(b)
    print(f"total: {total} tests in {time.time() - t0:.1f}s, {len(names)} modules, "
          + (f"FAILED: {', '.join(failed)}" if failed else "all OK"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
