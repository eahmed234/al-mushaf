"""The 16-line Indo-Pak muṣḥaf's line breaks, as spine word ids: data/layout/indopak16.json.

The data file is the source, edited by hand. It was read off the page images of Darussalam's 16-line muṣḥaf (549 pages; the
repositories and commits are in its `source`). The first draft was QUL's layout of the Taj Company's 16 lines, whose pages
are the same; then the words were set over each printed row in a font of the same hand, together with the rows that a break
up to seven words away would make, and the breaks taken that cover the ink of a whole sūrah best. That moved 98 of the
8,474 breaks inside a sūrah, 15 of them on page 334, and by eye 3 were put back. All that moved, the 270 with the thinnest
margins, the last break of every sūrah and 60 drawn at random were compared with the print by eye, and so was every sūrah's
opening. The ornate pages 2-3 were read by eye. Later every moved break was set beside a scan of Taj's print too, and one (page 69
row 15) put back: 97 of QUL's breaks are changed, 9 of them slips against both prints.

    python3 -m render.lines16 check    # the checks on the data file (needs only the spine)

The pages have the print's own numbers, 2 to 549: page 1 is its title. No word is broken at a line's end. In 80 sūrahs the
header and the basmalah share one row (`basmalah` on the header).

Checks (`problems`): those of render/breaks.py, with 16 rows (8 on the ornate pages 2-3, 10 on the last); and every rukūʿ
(the āyāt and words of data/layout/ruku_indopak13.json) ends on a row with a tab in the margin, which were measured off the
images apart from the words (data/layout/margin_indopak16.json).
"""
from __future__ import annotations

import argparse
import json
import sys

from mushaf_core.paths import DATA
from render.breaks import laid
from render.lines13 import RUKU

OUT = DATA / "layout" / "indopak16.json"
MARGIN = DATA / "layout" / "margin_indopak16.json"
FIRST, LAST = 2, 549
ORNATE = {2, 3}


def rows_of(page: int) -> int:
    return 8 if page in ORNATE else 10 if page == LAST else 16


def problems(d: dict, ruku: dict, margin: dict) -> list[str]:
    out, at, _ = laid(d, FIRST, LAST, rows_of, lambda page, n: n, ORNATE)
    tabs = {(p["page"], row) for p in margin["pages"] for row in p["rows"]}
    for r in ruku["ruku"]:
        where = at.get(r["word"])
        if where is None or where[0] not in ORNATE and where not in tabs:
            out.append(f"rukūʿ {r['end']}: {r['word']} stands at {where}, and the margin has no tab there")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["check"])
    ap.parse_args()
    d, ruku, margin = (json.loads(f.read_text(encoding="utf-8")) for f in (OUT, RUKU, MARGIN))
    bad = problems(d, ruku, margin)
    for x in bad[:40]:
        print(x)
    print(f"{OUT.name}: {len(d['pages'])} pages, {sum(len(p['lines']) for p in d['pages'])} lines, {len(ruku['ruku'])} rukūʿ ends "
          f"compared with the margin; {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
