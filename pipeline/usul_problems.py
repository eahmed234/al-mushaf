"""The documented uṣūl problems (data/usul_problems.yaml; Eisa, 2026-12-02: the uṣūl are frozen during a farsh batch).

    python3 -m pipeline.usul_problems                    # validate and list (id, status, slots, ruwāt)
    python3 -m pipeline.usul_problems --slot 12:90:2     # the entries that name a slot
    python3 -m pipeline.usul_problems --status open

One entry per uṣūl problem a batch meets (or that STATUS already knew and left): what the engine reads, what the page or
KFGQPC says, with cites, how it was found, and where it stands. An open or ruled entry covers its (rāwī, slot) pairs: an
uṣūl-only difference there no longer stops `pipeline.batch` (`pipeline.usul_freeze`); one without an entry does. A fixed
entry covers nothing (the fix should have closed it) and names its commit.

Fields: `id` (unique, snake_case), `status` (open | ruled | fixed), `category` (a data/usul table, or `engine`), `slots`
(spine word ids; [] where the problem has no place yet), `ruwat` (ids, or [all]), `engine` (what the engine reads),
`page` (what the page or KFGQPC says), `cite` (pages: "wafi 94", "idah 56", "KFGQPC", "STATUS 2026-12-02 …"), `found`
(how and when), `ruling` (status ruled: Eisa's ruling and date), `commit` (status fixed), `note` (optional).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "data" / "usul_problems.yaml"
STATUSES = ("open", "ruled", "fixed")
REQUIRED = ("id", "status", "category", "slots", "ruwat", "engine", "page", "cite", "found")
CITE = re.compile(r"^(wafi|idah|budur|futuh|faraid|bayan|murshid|ghayth-1|KFGQPC|STATUS|build/)")


def load(path: Path = PATH) -> list[dict]:
    import yaml
    if not Path(path).exists():
        return []
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or []


def validate(entries: list[dict]) -> list[str]:
    """Problems with the file itself (empty when it is well formed)."""
    from mushaf_data.ruwat import RUWAT
    from mushaf_data.spine import words
    W = words()
    out, seen = [], set()
    for i, e in enumerate(entries):
        name = e.get("id") or f"#{i}"
        for k in REQUIRED:
            if k not in e or e[k] in (None, ""):
                out.append(f"{name}: no `{k}`")
        if name in seen:
            out.append(f"{name}: id used twice")
        seen.add(name)
        if e.get("status") not in STATUSES:
            out.append(f"{name}: status {e.get('status')!r} is not one of {', '.join(STATUSES)}")
        if e.get("status") == "ruled" and not e.get("ruling"):
            out.append(f"{name}: ruled without `ruling`")
        if e.get("status") == "fixed" and not e.get("commit"):
            out.append(f"{name}: fixed without `commit`")
        for r in e.get("ruwat") or []:
            if r != "all" and r not in RUWAT:
                out.append(f"{name}: unknown rāwī {r!r}")
        for s in e.get("slots") or []:
            if str(s) not in W:
                out.append(f"{name}: slot {s} is not a word of the spine")
        cites = e.get("cite") or []
        if not isinstance(cites, list) or not cites:
            out.append(f"{name}: `cite` must be a non-empty list")
        else:
            out += [f"{name}: cite {c!r} names no page or source" for c in cites if not CITE.match(str(c))]
    return out


def covers(entries: list[dict]) -> dict[tuple[str, str], str]:
    """(rāwī, slot) → the id of the open or ruled entry that documents it."""
    from mushaf_data.ruwat import RUWAT
    out = {}
    for e in entries:
        if e.get("status") not in ("open", "ruled"):
            continue
        ruwat = RUWAT if "all" in (e.get("ruwat") or []) else e.get("ruwat") or []
        for s in e.get("slots") or []:
            for r in ruwat:
                out.setdefault((r, str(s)), e["id"])
    return out


def line(e: dict) -> str:
    sl = e.get("slots") or []
    return (f"{e['id']} [{e['status']}] {e.get('category')}: {', '.join(map(str, sl[:6]))}{' …' if len(sl) > 6 else ''}"
            f" ({len(sl)} slots); {', '.join(e.get('ruwat') or [])}; {', '.join(map(str, e.get('cite') or []))}")


def section(entries: list[dict], ids: set[str] | None = None) -> str:
    """The batch report's section: the entries (all, or those the batch met)."""
    es = [e for e in entries if ids is None or e["id"] in ids]
    L = [f"### Documented uṣūl problems (data/usul_problems.yaml): {len(es)}"
         + (f" met by this batch, {len(entries)} in the file" if ids is not None else ""), ""]
    for e in es:
        L.append(f"- **{e['id']}** [{e['status']}] {e.get('category')}, {', '.join(e.get('ruwat') or [])} at "
                 f"{', '.join(map(str, (e.get('slots') or [])[:8]))}{' …' if len(e.get('slots') or []) > 8 else ''}: "
                 f"engine: {e['engine']} — page: {e['page']} ({', '.join(map(str, e['cite']))}); found: {e['found']}"
                 + (f"; ruling: {e['ruling']}" if e.get("ruling") else "") + (f"; fixed in {e['commit']}" if e.get("commit") else ""))
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--slot", default="")
    ap.add_argument("--status", choices=STATUSES)
    a = ap.parse_args()
    es = load()
    bad = validate(es)
    for e in es:
        if (not a.slot or a.slot in map(str, e.get("slots") or [])) and (not a.status or e["status"] == a.status):
            print(line(e))
    print(f"{len(es)} entries: " + ", ".join(f"{s} {sum(1 for e in es if e['status'] == s)}" for s in STATUSES))
    if bad:
        print("PROBLEMS in data/usul_problems.yaml:\n  " + "\n  ".join(bad))
        sys.exit(1)


if __name__ == "__main__":
    main()
