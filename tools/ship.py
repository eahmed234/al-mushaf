"""Everything between an edit and a deploy, in one command: the record, the report, the checks, the packs, the tests.

    python3 tools/ship.py            # after an edit. A reading that moved is shown, and the run ends asking for `--accept`
    python3 tools/ship.py --accept   # the moved readings are right (the maintainer's word): retake the record, go on
    python3 tools/ship.py --all      # trust nothing kept: read every row, build and prove every page (about 20 minutes)
    python3 tools/ship.py --no-web   # leave out web/'s tests

The steps, in order; each stops the run when it fails, and its whole output is build/ship/STEP.log:

1. `record`   tools/recorded.py check: what moved, word by word (only the rows the edit reaches are read)
2. `report`   tools/check.py: the files well formed, KFGQPC's and al-Futūḥ's verdict on each word that changed
3. `kfgqpc`   checks.usul_debt: every sūrah against KFGQPC's eight riwāyāt; no word may differ unexplained
4. `packs`    render.pack build, vectors, validity, prove, and the page views of build/page of the pages that changed
5. `take`     with --accept (or when only new rows): tools/recorded.py take
6. `tests`    mushaf_model.validate, tools/test.py, web's typecheck and tests

Steps 1-4 run before the maintainer is asked, so that `--accept` has only 5 and 6 left. It commits and deploys nothing: the
commands for that are printed at the end.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "build" / "ship"
VENV = ROOT / ".venv" / "bin" / "python"
NICE = ["nice", "-n", "5"]


class Stop(SystemExit):
    pass


def step(name: str, *cmds: list, cwd: Path = ROOT, ok=(0,)) -> tuple[int, str]:
    """Runs the commands side by side; their output goes to build/ship/NAME.log. Any other exit status stops the run."""
    LOGS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    print(f"{name:8} …", end="", flush=True)
    ps = []
    for i, c in enumerate(cmds):
        f = LOGS / (f"{name}.log" if len(cmds) == 1 else f"{name}.{i + 1}.log")
        c, d = (c["cmd"], c["cwd"]) if isinstance(c, dict) else (c, cwd)
        with f.open("w") as log:
            ps.append((c, f, subprocess.Popen(NICE + [str(x) for x in c], cwd=d, stdout=log, stderr=subprocess.STDOUT)))
    code, texts = 0, []
    for c, f, p in ps:
        p.wait()
        texts.append(f.read_text(encoding="utf-8", errors="replace"))
        if p.returncode not in ok:
            print(f"\r{name:8} FAILED after {time.time() - t0:.0f} s: {' '.join(map(str, c))}  ({f.relative_to(ROOT)})")
            print("\n".join(texts[-1].strip().splitlines()[-25:]))
            code = code or p.returncode
        elif p.returncode:
            code = code or p.returncode
    if any(p.returncode not in ok for _, _, p in ps):
        raise Stop(1)
    print(f"\r{name:8} {time.time() - t0:4.0f} s  ", end="", flush=True)
    return code, "\n".join(texts)


def last(text: str, pattern: str) -> str:
    return next((x.strip() for x in reversed(text.splitlines()) if re.search(pattern, x)), "")


def page_views(changed: list) -> list[list]:
    """The commands that write again the views of build/page whose pages changed (those that are there)."""
    by: dict[int, list] = {}
    for rawi, page in changed:
        if (ROOT / f"build/page/madinah15/{rawi}_p{page}.json").exists():
            by.setdefault(page, []).append(rawi)
    return [[VENV, "-m", "render.page", "--page", p, "--ruwat", *rs, "--shape-dump"] for p, rs in sorted(by.items())]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--accept", action="store_true", help="the maintainer accepts the moved readings: retake the record")
    ap.add_argument("--all", action="store_true", help="read every row, build and prove every page, whatever the edit reaches")
    ap.add_argument("--no-web", action="store_true")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args(argv)
    t0, j = time.time(), ["--jobs", a.jobs]
    py = sys.executable
    every = ["--all"] if a.all else []

    moved, out = step("record", [py, "tools/recorded.py", "check", *every, *j], ok=(0, 1))
    if "REACH MISSED" in out:
        print("\n" + last(out, "REACH MISSED"))
        return 1
    print(last(out, r"rows read"))
    if moved and not a.accept:
        print("\n".join(x for x in out.splitlines() if x.startswith(("DIFFERS", "    ")))[:6000])
    _, out = step("report", [py, "tools/check.py", *j])
    print(last(out, r"^- readings") or "no reading reached")
    _, out = step("kfgqpc", [py, "-m", "checks.usul_debt", *j])
    n = sum(1 for r in json.loads((ROOT / "build/usul_debt.json").read_text()) if not r["explained"])
    print(f"{n} open words")
    if n:
        print("words differ from KFGQPC with no explanation in data/kfgqpc_explained.yaml: build/usul_debt.md")
        return 1
    step("packs", [VENV, "-m", "render.pack", "build", *(["--force"] if a.all else []), *j])
    built = json.loads((ROOT / "build/pack/build.json").read_text())
    print(f"{built['pages_built']} pages built, {len(built['changed'])} changed"
          + (": " + ", ".join(f"{r} {p}" for r, p in built["changed"][:12]) + (" …" if len(built["changed"]) > 12 else "")
             if built["changed"] else ""))
    if built["errors"]:
        print(built["errors"][:5])
        return 1
    cs = page_views(built["changed"])
    for i in range(0, len(cs), a.jobs):
        step("views", *cs[i:i + a.jobs])
        print("pages " + ", ".join(str(c[4]) for c in cs[i:i + a.jobs]))
    step("vectors", [VENV, "-m", "render.pack", "vectors", *j])
    print()
    step("validity", [VENV, "-m", "render.pack", "validity", *j])
    print()
    step("prove", [VENV, "-m", "render.pack", "prove", *every, *j])
    total = json.loads((ROOT / "build/pack/proof.json").read_text())["total"]
    print(", ".join(f"{v} {k.replace('_', ' ')}" for k, v in total.items()))
    if total["failures"] or total["constraint_mismatches"]:
        return 1
    if moved and not a.accept:
        print(f"\n{time.time() - t0:.0f} s. Readings moved: the words are above and in build/check/report.md. Where the maintainer "
              "accepts them: python3 tools/ship.py --accept")
        return 2
    if moved:
        _, out = step("take", [py, "tools/recorded.py", "take", "--accept", *j])
        print(last(out, r"row"))
    _, out = step("tests", [py, "-m", "mushaf_model.validate"], [py, "tools/test.py", "-j", a.jobs])
    print(last(out, r"^total"))
    if not a.no_web:
        web = ROOT / "web"
        step("assets", ["npm", "run", "assets"], cwd=web)   # (the tests read the packs as published)
        print()
        _, out = step("web", {"cmd": ["npm", "run", "typecheck"], "cwd": web}, {"cmd": ["npm", "test"], "cwd": web})
        print(" ".join(re.findall(r"^ℹ ((?:tests|pass|fail) \d+)", out, re.M)))
    print(f"\nAll done in {time.time() - t0:.0f} s. Commit, then: cd web && npm run deploy")
    return 0


if __name__ == "__main__":
    sys.exit(main())
