"""Every rāwī's reading of all 114 sūrahs before and after an engine change, per slot: text and rules (cat, table, case,
wajh, wujūh, at), compared and grouped by what changed.

    python3 tools/thaw_diff.py snap OUT.json.gz [--root DIR] [--jobs 8]      # a snapshot (MUSHAF_NO_CACHE=1 recommended)
    python3 tools/thaw_diff.py diff BEFORE.json.gz AFTER.json.gz --tables imala_listed 'ya_idafa*' [--slots 4:34:21 …] [--out F]
    python3 tools/thaw_diff.py list BEFORE.json.gz AFTER.json.gz --rawi warsh qalun [--tables …] [--out F]

Each changed slot is labelled by what changed, e.g. `munfasil removed (tawassut); text same` or `imala_listed added (imala);
text changed`, and counted per rāwī. A thaw says what it may touch: `--tables` (the rule categories, shell-style patterns) and
`--slots` (places whose text alone may change; `@FILE` reads one slot per line). A changed slot is expected when it is one of
`--slots`, or when every category that changed on it matches `--tables`; any other changed slot is `other`, listed in full,
and the exit code is 1. Without `--tables` and `--slots` the changes are only reported. A thaw's proof is `other: 0`
(docs/extraction.md §3). The engine is render.engine's (the model by default since stage 4; MUSHAF_ENGINE=old).
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fnmatch import fnmatchcase
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("cat", "table", "case", "wajh", "wujuh", "at")  # a rule as a snapshot stores it
_M = None


def _init(root: str) -> None:
    """The engine of the tree at `root`, as render.engine picks it (MUSHAF_ENGINE; the model by default since stage 4):
    take both snapshots with the same engine. Public calls only."""
    global _M
    sys.path.insert(0, root)
    os.chdir(root)
    from render import engine
    _M = engine.Mushaf()


def _job(pair):
    rawi, s = pair
    out = {}
    for w in _M.read(rawi, str(s), stop=False, marks=True):
        out[w.slot] = {"text": w.text, "rules": sorted([[r.cat, r.table, r.case, r.chosen, sorted(r.wujuh), r.at] for r in w.rules],
                                                      key=json.dumps)}
    return rawi, s, out


def snap(out: str, root: str, jobs: int) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from render import engine
    engine.use(engine.name())   # (this tree's choice, set for `root`'s workers, whatever `root`'s factory's default)
    sys.path.insert(0, root)
    from mushaf_data.ruwat import RUWAT
    res: dict = {}
    with ProcessPoolExecutor(jobs, initializer=_init, initargs=(root,)) as ex:
        for rawi, s, o in ex.map(_job, [(r, s) for r in RUWAT for s in range(1, 115)], chunksize=4):
            res.setdefault(rawi, {}).update(o)
    with gzip.open(out, "wt") as f:
        json.dump(res, f, ensure_ascii=False)


def changed_cats(x: dict | None, y: dict | None) -> list[str]:
    """The rule categories that differ between two records of one slot."""
    cb = {r[0]: r for r in x["rules"]} if x else {}
    ca = {r[0]: r for r in y["rules"]} if y else {}
    return sorted(c for c in set(cb) | set(ca) if cb.get(c) != ca.get(c))


def label(x: dict | None, y: dict | None) -> str:
    """What changed on a slot: each changed rule (added, removed, wajh before → after, or the fields that moved) and the text."""
    if not x or not y:
        return "slot added" if y else "slot removed"
    cb = {r[0]: r for r in x["rules"]}
    ca = {r[0]: r for r in y["rules"]}
    parts = []
    for c in changed_cats(x, y):
        if c not in cb:
            parts.append(f"{c} added ({ca[c][3]})")
        elif c not in ca:
            parts.append(f"{c} removed ({cb[c][3]})")
        elif cb[c][3] != ca[c][3]:
            parts.append(f"{c} {cb[c][3]} → {ca[c][3]}")
        else:
            parts.append(f"{c} " + ", ".join(f for f, p, q in zip(FIELDS, cb[c], ca[c]) if p != q))
    parts.append("text changed" if x["text"] != y["text"] else "text same")
    return "; ".join(parts)


def expected(x: dict | None, y: dict | None, slot: str, tables: list[str], slots: set[str]) -> bool:
    """Whether a thaw that may touch `tables` (patterns) and the text of `slots` accounts for this change."""
    if slot in slots:
        return True
    cats = changed_cats(x, y)
    return bool(x and y and cats) and all(any(fnmatchcase(c, t) for t in tables) for c in cats)


def _changes(before: str, after: str, ruwat=None):
    b = json.load(gzip.open(before, "rt"))
    a = json.load(gzip.open(after, "rt"))
    for rawi in ruwat or sorted(set(b) | set(a)):
        bb, aa = b.get(rawi, {}), a.get(rawi, {})
        for slot in sorted(set(bb) | set(aa), key=_key):
            x, y = bb.get(slot), aa.get(slot)
            if x != y:
                yield rawi, slot, x, y
    yield None, sum(len(v) for v in b.values()), sum(len(v) for v in a.values()), None


def _key(slot: str):
    return tuple((int(re.match(r"\d+", x).group()), x.lstrip("0123456789")) for x in slot.split(":"))  # (an added slot: 2:17:5a)


def _write(text: str, out: str | None) -> None:
    print(text)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text, encoding="utf-8")


def diff(before: str, after: str, tables: list[str], slots: set[str], out: str | None = None) -> int:
    judged = bool(tables or slots)
    count: Counter = Counter()
    per: dict = defaultdict(Counter)
    other: list = []
    for rawi, slot, x, y in _changes(before, after):
        if rawi is None:
            n_before, n_after = slot, x
            break
        k = label(x, y)
        count[k] += 1
        per[k][rawi] += 1
        if judged and not expected(x, y, slot, tables, slots):
            other.append((rawi, slot, x, y))
    lines = [f"# {before} → {after}: every rāwī, sūrahs 1-114", "",
             f"slots compared: {n_before} before, {n_after} after; changed: {sum(count.values())}", ""]
    if judged:
        lines += [f"may change: tables {' '.join(tables) or '-'}; slots {' '.join(sorted(slots, key=_key)) or '-'}", ""]
    lines += ["| change | slots | per rāwī |", "|---|---|---|"]
    for k in sorted(count):
        lines.append(f"| {k} | {count[k]} | " + ", ".join(f"{r} {n}" for r, n in sorted(per[k].items())) + " |")
    if judged:
        lines += ["", f"other: {len(other)}"]
        for rawi, slot, x, y in other[:200]:
            lines.append(f"- {rawi} {slot}: {json.dumps(x, ensure_ascii=False)} → {json.dumps(y, ensure_ascii=False)}")
    _write("\n".join(lines) + "\n", out)
    return 1 if other else 0


def listing(before: str, after: str, ruwat: list[str], tables: list[str], slots: set[str], out: str | None = None) -> int:
    """Every changed slot of the named ruwāt, grouped by label: the rules that changed (wajh before → after) and the text."""
    judged = bool(tables or slots)
    rows: dict = defaultdict(lambda: defaultdict(list))
    bad = 0
    for rawi, slot, x, y in _changes(before, after, ruwat):
        if rawi is None:
            break
        k = label(x, y)
        if judged and not expected(x, y, slot, tables, slots):
            k, bad = "other: " + k, bad + 1
        txt = f"{x['text']} → {y['text']}" if x and y and x["text"] != y["text"] else ""
        rows[rawi][k].append(f"  - {slot}" + (f": {txt}" if txt else ""))
    lines = [f"# Every changed slot of {', '.join(ruwat)}, sūrahs 1-114", ""]
    for rawi in ruwat:
        lines.append(f"## {rawi}: {sum(len(v) for v in rows[rawi].values())} slots")
        for k in sorted(rows[rawi]):
            lines += ["", f"- **{k}**: {len(rows[rawi][k])}"] + rows[rawi][k]
        lines.append("")
    _write("\n".join(lines) + (f"\nother: {bad}\n" if judged else ""), out)
    return 1 if bad else 0


def _slots(values: list[str]) -> set[str]:
    out: set[str] = set()
    for v in values:
        out |= {s.strip() for s in Path(v[1:]).read_text(encoding="utf-8").split()} if v.startswith("@") else {v}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snap", help="read every rāwī's 114 sūrahs into OUT")
    s.add_argument("out")
    s.add_argument("--root", default=str(ROOT), help="the checkout to read (a copy of the base, for the before)")
    s.add_argument("--jobs", type=int, default=8)
    for name in ("diff", "list"):
        p = sub.add_parser(name, help="every change, counted" if name == "diff" else "every changed slot of some ruwāt")
        p.add_argument("before")
        p.add_argument("after")
        if name == "list":
            p.add_argument("--rawi", nargs="+", required=True)
        p.add_argument("--tables", nargs="+", default=[], help="the rule categories the change may touch (shell patterns)")
        p.add_argument("--slots", nargs="+", default=[], help="slots whose text alone may change; @FILE for a list")
        p.add_argument("--out")
    x = ap.parse_args(argv)
    if x.cmd == "snap":
        snap(x.out, x.root, x.jobs)
        return 0
    if x.cmd == "list":
        return listing(x.before, x.after, x.rawi, x.tables, _slots(x.slots), x.out)
    return diff(x.before, x.after, x.tables, _slots(x.slots), x.out)


if __name__ == "__main__":
    sys.exit(main())
