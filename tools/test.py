"""Run the test modules in parallel, one process each (standard library only).

    python3 tools/test.py                    # every tests/test_*.py, one process per module
    python3 tools/test.py -j 4               # at most 4 at once (default: the CPU count)
    python3 tools/test.py test_api test_farsh   # only these modules

Prints one line per module as it finishes (tests run, seconds, OK/FAILED), the output of any
module that failed, and a total. Exit status 1 if anything failed. Plain `python3 -m unittest`
runs the same tests in one process and still works; this is the same suite, spread over the cores.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(name: str) -> tuple[str, int, float, int, str]:
    t = time.time()
    r = subprocess.run([sys.executable, "-m", "unittest", f"tests.{name}"], cwd=ROOT, capture_output=True, text=True)
    m = re.search(r"^Ran (\d+) tests?", r.stderr, re.M)
    return name, int(m.group(1)) if m else 0, time.time() - t, r.returncode, r.stderr


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("modules", nargs="*", help="test module names (default: all of tests/test_*.py)")
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 1)
    a = ap.parse_args()
    names = [n.removeprefix("tests.").removesuffix(".py") for n in a.modules] or sorted(p.stem for p in (ROOT / "tests").glob("test_*.py"))
    # the slowest first (by name: the known long ones), so the pool is not left waiting on one at the end
    heavy = ("test_futuh", "test_farsh", "test_engine_gaps", "test_api", "test_kfgqpc", "test_pipeline", "test_occurrences")
    names.sort(key=lambda n: (heavy.index(n) if n in heavy else len(heavy), n))
    t0, total, failed, bad = time.time(), 0, [], []
    with ThreadPoolExecutor(a.jobs) as ex:
        for f in as_completed([ex.submit(run, n) for n in names]):
            name, n, secs, code, err = f.result()
            total += n
            print(f"{name:28} {n:4} tests {secs:6.1f}s  {'OK' if code == 0 else 'FAILED'}", flush=True)
            if code:
                failed.append(name)
                bad.append(f"===== {name} =====\n{err}")
    for b in bad:
        print(b)
    print(f"total: {total} tests in {time.time() - t0:.1f}s, {len(names)} modules, "
          + (f"FAILED: {', '.join(failed)}" if failed else "all OK"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
