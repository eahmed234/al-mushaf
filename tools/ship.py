"""Everything between an edit and a push, in one command: the record, the report, the checks, the packs, the tests.

    python3 tools/ship.py            # after an edit. A reading that moved is shown, and the run ends asking for `--accept`
    python3 tools/ship.py --accept   # the moved readings are right (the maintainer's word): retake the record, run the tests
    python3 tools/ship.py --all      # trust nothing kept: read every row, build and prove every page, run every test
    python3 tools/ship.py --no-web   # leave out web/'s tests

The steps run side by side, each once those it needs are done; one that fails stops the run. Each command's whole output is
build/ship/NAME.log:

- `record`   tools/recorded.py check: what moved, word by word (only the rows the edit reaches are read)
- `report`   tools/check.py: the files well formed, KFGQPC's and al-Futūḥ's verdict on each word that changed
- `kfgqpc`   checks.usul_debt: every sūrah against KFGQPC's eight riwāyāt; no word may differ unexplained
- `packs`    render.pack build; then the page views of the pages that changed, the vectors, and the proof
- `stops`    render.stops build (the stop on any word, for the word card; docs/packs.md "Stop data"); where it built a
             page, `render.stops check` reads one built page per rāwī again from whole passages and
             `render.stops nextword` finds no rule on a stopped word that rests on the next word; every offered stop
             form and every rule on a stopped word must have a label (`render.stops labels`), and no stop form may
             contradict the rules listed with it (`render.stops forms`)
- `madd`     render.madd_data build (where each madd rule puts its sign, for the ruwāt of `MADD_RUWAT`; docs/packs.md "Madd
             data"), then `render.madd_data check`: the files against the pack bundles beside them (every page there, each
             `base` the pack page's view, the index's bytes and sha256) and a sample of pages placed again
- `web`      the packs published to web/public, web's typecheck and tests
- `tests`    mushaf_model.validate and `tools/test.py --before-push`. CI runs every test, and reads the whole record, at each push

Where a reading moved, all but `tests` run before the maintainer is asked; `--accept` on the same files then has only the
record to retake and `tests` to run. It commits and deploys nothing: the commands for that are printed at the end.
"""
from __future__ import annotations

import argparse
import hashlib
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
ASKED = LOGS / "asked.json"   # the files as they were when a run ended asking for `--accept`
VENV = ROOT / ".venv" / "bin" / "python"
FIRST = {"record", "packs", "views", "vectors", "validity", "stops", "madd", "assets", "web", "take"}   # (the longest chain goes first)


class Failed(Exception):
    """A step failed (its reason is in Steps.failed)."""


class Steps:
    """Steps run side by side, each once those it needs are done. The first failure stops the rest."""

    def __init__(self, first=()):
        """`first`: the commands that go before the others where they share the cores, beside FIRST."""
        self.first = FIRST | set(first)
        self.t0, self.lock, self.procs, self.failed = time.time(), threading.Lock(), set(), None
        self.cpu: dict[str, float] = {}   # command → its CPU seconds

    def sh(self, name: str, cmd: list, cwd: Path | None = None, ok=(0,)) -> tuple[int, str]:
        """Runs one command, its output in NAME.log. An exit status not in `ok` stops the run."""
        LOGS.mkdir(parents=True, exist_ok=True)
        f = LOGS / f"{name}.log"
        with f.open("w") as log:
            with self.lock:
                if self.failed:
                    raise Failed
                p = subprocess.Popen(["nice", "-n", "2" if name.split(".")[0] in self.first else "12", *map(str, cmd)], cwd=cwd or ROOT, stdout=log, stderr=subprocess.STDOUT,
                                     start_new_session=True)
                self.procs.add(p)
            _, status, used = os.wait4(p.pid, 0)   # (its CPU time, its pool's included)
            p.returncode = os.waitstatus_to_exitcode(status)
        text = f.read_text(encoding="utf-8", errors="replace")
        with self.lock:
            self.procs.discard(p)
            self.cpu[name.split(".")[0]] = self.cpu.get(name.split(".")[0], 0.0) + used.ru_utime + used.ru_stime
        if p.returncode not in ok:
            self.fail(f"{name}: {' '.join(map(str, cmd))}  ({f})\n" + "\n".join(text.strip().splitlines()[-25:]))
        return p.returncode, text

    def fail(self, why: str):
        with self.lock:
            if self.failed is None:
                self.failed = why
                for q in self.procs:
                    try:
                        os.killpg(q.pid, signal.SIGTERM)   # (with the processes it started)
                    except ProcessLookupError:
                        pass
        raise Failed

    def run(self, steps: dict) -> dict:
        """`steps`: name → (the names it needs, a function of their results giving (its result, the line to print))."""
        def one(name, fn):
            t = time.time()
            try:
                res, line = fn(done)
            except Failed:
                raise
            except Exception as e:   # noqa: BLE001 - a fault of the step's own stops the run as a command's does
                self.fail(f"{name}: {type(e).__name__}: {e}")
            print(f"{name:9} {time.time() - t:4.0f} s, at {time.time() - self.t0:3.0f} s  {line}", flush=True)
            return res

        done: dict = {}
        todo, live = dict(steps), {}
        with ThreadPoolExecutor(len(steps)) as ex:
            while True:
                for n in [] if self.failed else [n for n, (needs, _) in todo.items() if all(x in done for x in needs)]:
                    live[ex.submit(one, n, todo.pop(n)[1])] = n
                if not live:
                    break
                for f in wait(live, return_when=FIRST_COMPLETED).done:
                    n = live.pop(f)
                    if f.exception() is None:
                        done[n] = f.result()
        if todo and not self.failed:
            self.failed = f"never ran: {', '.join(todo)}"
        return done


def tree_state() -> str:
    """The files as they are: the commit, and every file git sees changed or new."""
    def git(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, check=True).stdout
    h = hashlib.sha256(git("rev-parse", "HEAD") + git("diff", "HEAD", "--binary"))
    for f in sorted(git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0")):
        if f:
            h.update(f + b"\0" + (ROOT / os.fsdecode(f)).read_bytes())
    return h.hexdigest()


def last(text: str, pattern: str) -> str:
    return next((x.strip() for x in reversed(text.splitlines()) if re.search(pattern, x)), "")


def page_views(changed: list, commands: int = 5) -> list[list]:
    """At most `commands` commands that write again the views of build/page whose pages changed (those that are there):
    each loads the engine once for its share of the pages, and writes them for every rāwī one of them changed for."""
    by: dict[int, list] = {}
    for rawi, page in changed:
        if (ROOT / f"build/page/madinah15/{rawi}_p{page:03}.json").exists():
            by.setdefault(page, []).append(rawi)
    pages = sorted(by)
    n = -(-len(pages) // commands)
    return [[VENV, "-m", "render.page", "--page", *ps, "--ruwat", *sorted({r for p in ps for r in by[p]}), "--shape-dump"]
            for ps in (pages[i:i + n] for i in range(0, len(pages), n or 1))]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--accept", action="store_true", help="the maintainer accepts the moved readings: retake the record")
    ap.add_argument("--all", action="store_true", help="read every row, build and prove every page, run every test")
    ap.add_argument("--no-web", action="store_true")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args(argv)
    if hasattr(os, "sched_setaffinity"):   # (steps side by side, each with its own processes: `jobs` cores in all)
        os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:a.jobs])
    S, j, py, web = Steps(["report", "kfgqpc"] if a.accept else ()), ["--jobs", a.jobs], sys.executable, ROOT / "web"
    every = ["--all"] if a.all else []
    now = tree_state()
    asked = json.loads(ASKED.read_text()) if ASKED.exists() else {}
    resume = a.accept and not a.all and asked.get("tree") == now and (a.no_web or asked.get("web"))

    def record(_):
        moved, out = S.sh("record", [py, "tools/recorded.py", "check", *every, *j], ok=(0, 1))
        if "REACH MISSED" in out:
            S.fail(last(out, "REACH MISSED"))
        words = "" if a.accept else "\n".join(x for x in out.splitlines() if x.startswith(("DIFFERS", "    ")))[:6000]
        return moved, last(out, r"rows read") + ("\n" + words if moved and words else "")

    def report(_):
        _, out = S.sh("report", [py, "tools/check.py", *j])
        return None, last(out, r"^- readings") or "no reading reached"

    def kfgqpc(_):
        S.sh("kfgqpc", [py, "-m", "checks.usul_debt", *j])
        n = sum(1 for r in json.loads((ROOT / "build/usul_debt.json").read_text()) if not r["explained"])
        if n:
            S.fail(f"kfgqpc: {n} words differ from KFGQPC with no explanation in data/kfgqpc_explained.yaml: build/usul_debt.md")
        return None, "0 open words"

    def packs(_):
        S.sh("packs", [VENV, "-m", "render.pack", "build", *(["--force"] if a.all else []), *j])
        built = json.loads((ROOT / "build/pack/build.json").read_text())
        if built["errors"]:
            S.fail(f"packs: {built['errors'][:5]}")
        ch = built["changed"]
        return ch, f"{built['pages_built']} pages built, {len(ch)} changed" + \
            (": " + ", ".join(f"{r} {p}" for r, p in ch[:12]) + (" …" if len(ch) > 12 else "") if ch else "")

    def views(done):
        cs = page_views(done["packs"])
        with ThreadPoolExecutor(a.jobs) as ex:
            list(ex.map(lambda c: S.sh(f"views.{c[4]}", c), cs))
        return None, f"{len({p for _, p in done['packs']})} pages written again"

    def vectors(_):
        S.sh("vectors", [VENV, "-m", "render.pack", "vectors", *j])
        S.sh("validity", [VENV, "-m", "render.pack", "validity", *j])
        return None, ""

    def prove(_):
        S.sh("prove", [VENV, "-m", "render.pack", "prove", *every, *j])
        total = json.loads((ROOT / "build/pack/proof.json").read_text())["total"]
        line = ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in total.items())
        if total["failures"] or total["constraint_mismatches"]:
            S.fail(f"prove: {line}")
        return None, line

    def stops(_):
        S.sh("stops", [VENV, "-m", "render.stops", "build", *(["--force"] if a.all else []), *j])
        built = json.loads((ROOT / "build/stop/build.json").read_text())
        if built["errors"]:
            S.fail(f"stops: {built['errors'][:5]}")
        code, out = S.sh("stops.labels", [VENV, "-m", "render.stops", "labels"], ok=(0, 1))
        if code:
            S.fail(f"stops: {last(out, r'^stops labels')} (data/labels.yaml)")
        code, out = S.sh("stops.forms", [VENV, "-m", "render.stops", "forms"], ok=(0, 1))
        if code:
            S.fail(f"stops: {last(out, r'^stops forms')}")
        line = f"{built['pages_built']} pages built, {built['changed']} changed"
        if built["pages_built"]:
            _, out = S.sh("stops.check", [VENV, "-m", "render.stops", "check", "--sample", "1"], ok=(0, 1))
            got = last(out, r"^stops check")
            if not got.endswith(" 0 problems"):
                S.fail(f"stops: {got}")
            code, out = S.sh("stops.nextword", [VENV, "-m", "render.stops", "nextword", "--sample", "1"], ok=(0, 1))
            nw = last(out, r"^stops nextword")
            if code:
                S.fail(f"stops: {nw}")
            line += f"; {got}; {nw}"
        return None, line

    def madd(_):
        S.sh("madd", [VENV, "-m", "render.madd_data", "build", *(["--force"] if a.all else [])])
        built = json.loads((ROOT / "build/madd_data/build.json").read_text())
        _, out = S.sh("madd.check", [VENV, "-m", "render.madd_data", "check", "--sample", "3" if not a.all else "0"], ok=(0, 1))
        got = last(out, r"^madd data check")
        if not got.endswith(" 0 problems"):
            S.fail(f"madd: {got}\n" + "\n".join(out.strip().splitlines()[:10]))
        return None, f"{built['bundles']} bundles, {built['bundles_built']} built; {got}"

    def typecheck(_):
        S.sh("typecheck", ["npm", "run", "typecheck"], cwd=web)
        return None, ""

    def assets(_):   # (the web tests read the packs as published)
        S.sh("assets", ["npm", "run", "assets"], cwd=web)
        return None, ""

    def web_tests(_):
        _, out = S.sh("web", ["npm", "test"], cwd=web)
        return None, " ".join(re.findall(r"^ℹ ((?:tests|pass|fail) \d+)", out, re.M))

    def tests(done):
        head = ""
        if done["record"]:
            if not a.accept:   # (they hold the record)
                return None, "wait for the moved readings to be accepted"
            _, out = S.sh("take", [py, "tools/recorded.py", "take", "--accept", *j])
            head = last(out, r"row") + "\n"
        S.sh("validate", [py, "-m", "mushaf_model.validate"])
        _, out = S.sh("tests", [py, "tools/test.py", *([] if a.all else ["--before-push"]), "-j", a.jobs])
        return None, head + last(out, r"^total") + ("" if a.all else "\n" + last(out, r"^left to CI"))

    steps = {"record": ((), record), "tests": (("record",), tests)}
    if not resume:
        steps |= {"report": (("record",), report), "kfgqpc": (("record",), kfgqpc), "packs": (("record",), packs),
                  "views": (("packs",), views), "vectors": (("packs",), vectors), "prove": (("vectors",), prove),
                  "stops": (("packs",), stops), "madd": (("packs",), madd)}
        if not a.no_web:
            steps |= {"typecheck": (("record",), typecheck), "assets": (("views", "stops", "madd"), assets),
                      "web": (("assets", "vectors"), web_tests)}
        if a.accept:   # (`take` changes the record `report` and `kfgqpc` read)
            steps["tests"] = (("record", "report", "kfgqpc"), tests)
    done = S.run(steps)
    secs = f"{time.time() - S.t0:.0f} s"
    print("CPU seconds: " + ", ".join(f"{k} {v:.0f}" for k, v in sorted(S.cpu.items(), key=lambda x: -x[1])))
    if S.failed:
        print(f"\nFAILED after {secs}. {S.failed}")
        return 1
    if done["record"] and not a.accept:
        ASKED.write_text(json.dumps({"tree": now, "web": not a.no_web}) + "\n")
        print(f"\n{secs}. Readings moved: the words are above and in build/check/report.md. Where the maintainer accepts them: "
              "python3 tools/ship.py --accept")
        return 2
    print(f"\nAll done in {secs}. Commit and push; CI builds and proves the site, and publishes it from main (docs/deploy.md)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
