"""Everything between an edit and a push, in one command.

    python3 tools/ship.py            # after an edit. Where a reading moved, it is shown and the run asks for --accept
    python3 tools/ship.py --accept   # the moved readings are right (the maintainer's word): retake the record
    python3 tools/ship.py --site     # the packs and the site too: for a change to how a page is built or drawn
    python3 tools/ship.py --site --pages   # and draw every page here, not only what the pass cache answers

First the engine is built; then, side by side, `report` (tools/check.py --ship: ./mushaf record check --audit, which
reads every row once for the record and for the audit, what the engine says of a word against itself; the farsh files
well formed; and each changed word with KFGQPC's verdict) and `ledger` (checks.ledger: every ruling read off a page that held still
holds). Where a reading moved and --accept was not given, the report and any lost ruling are shown and the run ends with
status 2; a contradiction the audit found is then among the report's problems, and stops the run once the readings are
accepted or where none moved (the audit does not read the record, so it is the same after a retake). Otherwise the rest runs side by side, each step once those it needs are done, and the first that fails stops
the run: the record retaken (once ./mushaf check has passed), the engine's tests, ./mushaf check (the statements and relations), KFGQPC over every sūrah (checks.api), no book's words in
a tracked file (checks.book_quotes), and the Python tests. With --site also the packs with their stops, madd data and
proofs, the verses that give the rulings, the shaping of every page's text, and web's checks: CI makes and checks these
on every push, and publishes nothing where one fails. The Python test modules that read the packs or the page views
(BUILD_TESTS) then run after the build, the others at once.

Web's pass over every page is the slow one where its cache is cold (web/test/corpus.ts), and CI draws every page anyway:
so web's tests run with WEB_PAGES=cached. A unit of pages with few that the cache does not answer has those drawn; one
with many is left to CI, its tests skipped, and the `web` line names it. `--pages` (with --site) draws them all.

A run without --site that touched what the packs or the site are made of (SITE_PATHS: a cite of a statement is in the
packs, and the verses are held to the pages the packs cite) ends by saying which checks it left out, so that the CI run
is looked at after the push.

Each step's whole output is build/ship/NAME.log. At most CORES cores in all. It commits and deploys nothing: CI checks
and builds again on the push, and publishes from main.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "build" / "ship"
REPORT = ROOT / "build" / "check" / "report.json"
VENV = ROOT / ".venv" / "bin" / "python"
CORES = 7   # (the machine is somebody's desktop)
PAGES_ENV = "WEB_PAGES"   # `cached`: web's tests leave to CI a unit of many uncached pages (web/scripts/test.ts); CI never
LAYOUTS = ("madinah15", "indopak13", "indopak16", "indopak15")   # the page layouts `./mushaf build` builds (engine/src/layout.rs LAYOUTS)
# what `./mushaf build` says of each layout: the line's name, and its end where nothing is wrong
FOUND = {"proof": ", 0 wrong", "stops": ", 0 faults", "madd": ", 0 problems"}
# the Python test modules that read what `./mushaf build` makes (build/pack, build/stop, build/page)
BUILD_TESTS = ("test_madd_data",)
# what the packs and the site are made of: the checks of a change here are whole with --site alone, and on CI
SITE_PATHS = ("data", "engine", "render", "web")


class Failed(Exception):
    """A step failed (its reason is in Steps.failed)."""


class Steps:
    """Steps run side by side, each once those it needs are done. The first failure stops the rest."""

    def __init__(self):
        self.t0, self.lock, self.procs, self.failed = time.time(), threading.Lock(), set(), None

    def sh(self, name: str, cmd: list, cwd: Path | None = None, ok=(0,), env: dict | None = None) -> tuple[int, str]:
        """Runs one command, its output in NAME.log. An exit status not in `ok` stops the run."""
        LOGS.mkdir(parents=True, exist_ok=True)
        f = LOGS / f"{name}.log"
        with f.open("w") as log:
            with self.lock:
                if self.failed:
                    raise Failed
                p = subprocess.Popen(["nice", *map(str, cmd)], cwd=cwd or ROOT, stdout=log, stderr=subprocess.STDOUT,
                                     start_new_session=True, env=env)
                self.procs.add(p)
            p.wait()
        with self.lock:
            self.procs.discard(p)
        text = f.read_text(encoding="utf-8", errors="replace")
        if p.returncode not in ok:
            self.fail(f"{name}: {' '.join(map(str, cmd))}  ({f})\n" + "\n".join(text.strip().splitlines()[-25:]))
        return p.returncode, text

    def stop(self, why: str) -> None:
        with self.lock:
            if self.failed is None:
                self.failed = why
                for p in self.procs:
                    try:
                        os.killpg(p.pid, signal.SIGTERM)   # (with the processes it started)
                    except ProcessLookupError:
                        pass

    def fail(self, why: str):
        self.stop(why)
        raise Failed

    def _one(self, name: str, fn) -> None:
        t = time.time()
        try:
            line = fn()
        except Failed:
            raise
        except Exception as e:   # noqa: BLE001 - a fault of the step's own stops the run as a command's does
            self.fail(f"{name}: {type(e).__name__}: {e}")
        print(f"{name:11} {time.time() - t:4.0f} s, at {time.time() - self.t0:3.0f} s  {line or ''}", flush=True)

    def run(self, steps: dict) -> bool:
        """`steps`: name → (the names it needs, a function giving the line to print). Whether every step was done."""
        done, todo, live = set(), dict(steps), {}
        with ThreadPoolExecutor(len(steps)) as ex:
            try:
                while True:
                    for n in [] if self.failed else [n for n, (needs, _) in todo.items() if done >= set(needs)]:
                        live[ex.submit(self._one, n, todo.pop(n)[1])] = n
                    if not live:
                        break
                    for f in wait(live, return_when=FIRST_COMPLETED).done:
                        n = live.pop(f)
                        if f.exception() is None:
                            done.add(n)
            except BaseException:   # (Ctrl-C: the commands are in sessions of their own)
                self.stop("interrupted")
                raise
        if todo and not self.failed:
            self.failed = f"never ran: {', '.join(todo)}"
        return not self.failed


def unbuilt() -> list[str] | None:
    """The files of SITE_PATHS that are not as origin's main has them (as last fetched): committed, not committed or new.
    None where git cannot say."""
    def names(*cmd: str) -> list[str] | None:
        p = subprocess.run(["git", *cmd, "--", *SITE_PATHS], cwd=ROOT, capture_output=True, text=True)
        return p.stdout.splitlines() if p.returncode == 0 else None
    changed, new = names("diff", "--name-only", "origin/main"), names("ls-files", "--others", "--exclude-standard")
    return None if changed is None or new is None else sorted({*changed, *new})


def site_notice(files: list[str] | None) -> str:
    """What a run without --site says at its end of the checks it left out: nothing where no file they read changed
    (`files`, of `unbuilt`)."""
    if files is not None and not files:
        return ""
    left = "Not run (no --site): the packs and their proofs, the verses against the pages the packs cite, the web checks."
    if files is None:
        return f"{left} Look at the CI run after the push."
    named = ", ".join(files[:3]) + (f" and {len(files) - 3} more" if len(files) > 3 else "")
    return f"{left}\nThis change touches what they read ({named}): run with --site, or look at the CI run after the push."


def last(text: str, pattern: str) -> str:
    return next((x.strip() for x in reversed(text.splitlines()) if re.search(pattern, x)), "")


def ledger_verdict(code: int, out: str, asking: bool) -> tuple[str | None, str]:
    """(why the run stops or None, the line to print) of `checks.ledger`. `asking`: readings moved and are not accepted
    yet, so a ruling they lost is shown with them and stops nothing. Any other failure of the command stops the run."""
    end = last(out, r"^checks\.ledger: ")
    if code == 0:
        return None, end
    lost = [x.strip() for x in out.splitlines() if x.lstrip().startswith("LOST")]
    if asking and lost and end.startswith("checks.ledger: FAILED"):
        return None, "\n".join([end, *("    " + x for x in lost[:40])])
    return "ledger: " + "\n".join([end or "no verdict", *lost[:40]]) + f"  ({LOGS / 'ledger.log'})", ""


def build_verdict(code: int, out: str) -> tuple[str | None, str]:
    """(why the run stops or None, the lines to print) of `./mushaf build`: the `proof:`, `stops:` and `madd:` lines of every
    layout. It stops where the command failed, a layout lacks one of them, or one does not end as FOUND has it."""
    got: dict[tuple[str, str], str] = {}
    details, layout = [], None
    for x in out.splitlines():
        if m := re.match(r"(\w+): \d+ ruwāt, ", x):
            layout = m[1]
        elif layout and (m := re.match(rf"({'|'.join(FOUND)}): ", x)):
            got[layout, m[1]] = x
        elif layout and x.startswith("  "):
            details.append(x)
    lines = [f"{name}: {got[name, k]}" for name in LAYOUTS for k in FOUND if (name, k) in got]
    wrong = [f"{name}: no {k}: line" for name in LAYOUTS for k in FOUND if (name, k) not in got]
    wrong += [f"{name}: {x}" for (name, k), x in got.items() if not x.endswith(FOUND[k])]
    if code and not wrong:
        wrong = [f"./mushaf build ended with status {code}", *out.strip().splitlines()[-25:]]
    if wrong:
        return "\n".join([*wrong, *lines, *details]), ""
    return None, "\n    ".join(lines)


def web_env(env: dict, pages: bool) -> dict:
    """The environment of web's tests. `pages`: every page is drawn; else a unit with many the pass cache lacks is left to CI."""
    out = {k: v for k, v in env.items() if k != PAGES_ENV}
    return out if pages else {**out, PAGES_ENV: "cached"}


def web_verdict(out: str, pages: bool) -> tuple[str | None, str]:
    """(why the run stops or None, the lines to print) of web's tests that passed. The line says which units of pages were
    left to CI, so that a run that did not draw them is not read as one that checked them."""
    end = last(out, r"^ℹ fail")
    if pages:
        return None, f"{end}; no page left to CI"
    said = last(out, r"^web pages: ")
    if not said:
        return f"web: no `web pages:` line says what was left to CI  ({LOGS / 'web.log'})", ""
    return None, f"{end}\n    {said}"


def first_steps(S: Steps, py, found: dict) -> dict:
    """What says whether a reading moved. `found` is filled with the report and the ledger's (status, output)."""
    def engine():
        S.sh("engine", ["cargo", "build", "--release"], cwd=ROOT / "engine")

    def report():
        REPORT.unlink(missing_ok=True)   # (a report of an earlier run must not stand for this one)
        code, out = S.sh("report", [py, "tools/check.py", "--ship"], ok=(0, 1))
        if not REPORT.exists():
            S.fail(f"report: tools/check.py wrote none (status {code})\n" + "\n".join(out.strip().splitlines()[-25:]))
        rep = found["report"] = json.loads(REPORT.read_text(encoding="utf-8"))
        return f"{len(rep['record']['moved'])} rows not as recorded, {len(rep['problems'])} problems\n    {rep['audit']}"

    def ledger():
        found["ledger"] = S.sh("ledger", [py, "-m", "checks.ledger"], ok=(0, 1))
        return last(found["ledger"][1], r"^checks\.ledger: ")

    return {"engine": ((), engine), "report": (("engine",), report), "ledger": (("engine",), ledger)}


def other_steps(S: Steps, py, take: bool, site: bool, pages: bool = False) -> dict:
    """Everything else. `take`: moved readings were accepted. `site`: the packs and the web app too. `pages`: every page is
    drawn by web's tests, and none left to CI."""
    mushaf, npm = ROOT / "mushaf", ["npm", "run"]

    def one(name: str, cmd: list, line: str = "", cwd: Path | None = None):
        def step():
            out = S.sh(name, cmd, cwd=cwd)[1]
            return line and last(out, line)
        return step

    def kfgqpc():
        code, out = S.sh("kfgqpc", [py, "-m", "checks.api", "--all", "--jobs", CORES], ok=(0, 1))
        if code:
            S.fail("kfgqpc: checks.api failed. `python -m checks.usul_debt` writes the differences sorted for reading "
                   f"(build/usul_debt.md)  ({LOGS / 'kfgqpc.log'})\n" + "\n".join(out.strip().splitlines()[-25:]))
        return last(out, r"^of the \d+ that differ")

    def build():
        why, line = build_verdict(*S.sh("build", [mushaf, "build"], ok=(0, 1)))
        if why:
            S.fail(f"build: {why}\n  ({LOGS / 'build.log'})")
        return line

    def shawahid():
        out = S.sh("shawahid", [py, "-m", "render.shawahid_data", "build"])[1]
        pages = S.sh("shawahid-pages", [py, "-m", "checks.shawahid_pages"])[1]   # each verse on the page its ruling cites
        return f'{last(out, r"^shawahid:")}\n    {last(pages, r"^shawahid pages:")}'

    def reconciled():
        out = S.sh("reconciled", [py, "-m", "render.reconciled_data", "build"])[1]
        return last(out, r"^reconciled:")

    def web():
        out = S.sh("web", ["npm", "test"], cwd=ROOT / "web", env=web_env(dict(os.environ), pages))[1]
        why, line = web_verdict(out, pages)
        if why:
            S.fail(why)
        return line

    steps = {"engine tests": ((), one("engine-tests", ["cargo", "test", "--release"], cwd=ROOT / "engine")),
             "data": ((), one("data", [mushaf, "check"], r".")),
             "kfgqpc": ((), kfgqpc),
             "quotes": ((), one("quotes", [py, "-m", "checks.book_quotes"], r"^book quotes")),
             "tests": ((), one("tests", [py, "tools/test.py"], r"^total"))}
    if site:
        early = sorted(p.stem for p in (ROOT / "tests").glob("test_*.py") if p.stem not in BUILD_TESTS)
        steps["tests"] = ((), one("tests", [py, "tools/test.py", *early], r"^total"))
        steps |= {"built tests": (("build",), one("tests-built", [py, "tools/test.py", *BUILD_TESTS], r"^total")),
                  "build": ((), build),
                  "shawahid": (("build",), shawahid),
                  "reconciled": ((), reconciled),
                  "shapes": (("build",), one("shapes", [py, "-m", "render.shapes"], r"texts shaped")),
                  "typecheck": ((), one("typecheck", [*npm, "typecheck"], cwd=ROOT / "web")),
                  "assets": (("build", "shawahid"), one("assets", [*npm, "assets"], cwd=ROOT / "web")),
                  # (web/test/decisions.test.ts makes the page /decisions/ of what `reconciled` wrote; the parity and corpus
                  # tests read what `shapes` wrote)
                  "web": (("assets", "reconciled", "shapes"), web)}
    if take:
        # (not before the data is checked: the report, run with --ship, leaves that to `data`)
        steps["take"] = (("data",), one("take", [mushaf, "record", "take", "--accept"], r"^recorded"))
        for n in ("tests", "built tests"):
            if n in steps:
                steps[n] = ((*steps[n][0], "take"), steps[n][1])   # (the tests read the record)
    return steps


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--accept", action="store_true", help="the maintainer accepts the moved readings: retake the record")
    ap.add_argument("--site", action="store_true", help="build and check the packs and the web app too, as CI does; "
                    "a unit with many pages that web's pass cache does not answer is left to CI")
    ap.add_argument("--pages", action="store_true", help="with --site: draw every page here, and leave none to CI")
    a = ap.parse_args(argv)
    if a.pages and not a.site:
        ap.error("--pages goes with --site")
    if hasattr(os, "sched_setaffinity"):   # (every process the steps start is held to these)
        os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:CORES])
    S, py, found = Steps(), VENV if VENV.exists() else sys.executable, {}

    def failed(why: str) -> int:
        print(f"\nFAILED after {time.time() - S.t0:.0f} s. {why}")
        return 1

    if not S.run(first_steps(S, py, found)):
        return failed(S.failed)
    rep = found["report"]
    moved = bool(rep["record"]["moved"])
    why, line = ledger_verdict(*found["ledger"], asking=moved and not a.accept)
    shown = (LOGS / "report.log").read_text(encoding="utf-8")
    if moved and not a.accept:
        print(f"\n{shown}\n{line}")
        print(f"\n{time.time() - S.t0:.0f} s. Readings moved: the words are above and in build/check/report.md. "
              "Where the maintainer accepts them: python3 tools/ship.py --accept")
        return 2
    if rep["problems"] or why:
        print(f"\n{shown}")
        return failed(why or f"report: {len(rep['problems'])} problems ({LOGS / 'report.log'})")
    if not S.run(other_steps(S, py, moved, a.site, a.pages)):
        return failed(S.failed)
    print(f"\nAll done in {time.time() - S.t0:.0f} s. Commit and push; CI checks it again, "
          "builds the site and publishes from main (docs/deploy.md)")
    if not a.site and (note := site_notice(unbuilt())):
        print(note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
