"""The 15-line Indo-Pak muṣḥaf's line breaks, as spine word ids: data/layout/indopak15.json.

    python3 -m render.lines15 check    # the checks on the data file (needs only the spine)

The pages have the print's own numbers, 2 to 611: page 1 is its title. Every page ends an āyah. The print divides one word
between two rows (page 235, rows 3 and 4); it stands whole here, on the first.

Checks (`problems`): those of render/breaks.py, with 15 rows (8 on the ornate pages 2-3, 10 on the last); and every page
ends an āyah.
"""
from __future__ import annotations

import argparse
import json
import sys

from mushaf_core.paths import DATA
from mushaf_core.spine import wid, words
from render.breaks import laid

OUT = DATA / "layout" / "indopak15.json"
FIRST, LAST = 2, 611
ORNATE = {2, 3}


def rows_of(page: int) -> int:
    return 8 if page in ORNATE else 10 if page == LAST else 15


def problems(d: dict) -> list[str]:
    out, _, _ = laid(d, FIRST, LAST, rows_of, lambda page, n: n, ORNATE)
    order = list(words())
    ends = {w for w, n in zip(order, order[1:] + [None]) if n is None or wid(n)[:2] != wid(w)[:2]}
    for p in d["pages"]:
        last = next((r["last"] for r in reversed(p["lines"]) if r["type"] == "text"), None)
        if last not in ends:
            out.append(f"p{p['page']}: ends on {last}, which ends no āyah")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["check"])
    ap.parse_args()
    d = json.loads(OUT.read_text(encoding="utf-8"))
    bad = problems(d)
    for x in bad[:40]:
        print(x)
    print(f"{OUT.name}: {len(d['pages'])} pages, {sum(len(p['lines']) for p in d['pages'])} lines; {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
