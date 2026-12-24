"""The 13-line Indo-Pak muṣḥaf's line breaks, as spine word ids: data/layout/indopak13.json.

The data file is the source, edited by hand. It was read off the scan sources/indopak13/complete_quran_13line.pdf (848 pages
of 1-bit images, no text layer): the words of each sūrah were set over its rows in a font of the same hand, and each break
put where the drawn words cover the printed ink best. Three settings of that fit agreed on all but 5 of the 10,769 text
lines; those, the 156 breaks with the thinnest margins and 30 drawn at random were compared with the scan by eye, and 6
were corrected.

    python3 -m render.lines13 check    # the checks on the data file (needs only the spine)

The pages have the print's own numbers, 2 to 848: page 1 is its title. The print breaks 138 words at a line's end (nearly
always a wāw left behind by its word); such a word is kept whole on the line after and listed in `broken`.

Checks (`problems`): every page is there with its rows (13; 8 on the ornate pages 2-3, 7 on the last); the lines hold every
spine word once, in order; each sūrah opens with its header and its basmalah; a line narrower than the page ends a sūrah, or
an āyah at the foot of a page; a broken word opens the line after the row it is broken on; and every rukūʿ ends on the page
and row that data/layout/ruku_indopak13.json has for it, which was read off the margins apart from this.
"""
from __future__ import annotations

import argparse
import json
import sys

from mushaf_core.paths import DATA
from mushaf_core.spine import wid, words

OUT = DATA / "layout" / "indopak13.json"
RUKU = DATA / "layout" / "ruku_indopak13.json"
FIRST, LAST = 2, 848
ORNATE = {2, 3}      # their text begins under an ornament, on the print's row 5


def rows_of(page: int) -> int:
    return 8 if page in ORNATE else 7 if page == LAST else 13


def printed_row(page: int, n: int) -> int:
    """The print's row (1-13) of the page's line `n`."""
    return n + 4 if page in ORNATE else n


def problems(d: dict, ruku: dict) -> list[str]:
    out: list[str] = []
    order = list(words())
    pos = {w: k for k, w in enumerate(order)}
    last = {w for w, n in zip(order, order[1:] + [None]) if n is None or wid(n)[0] != wid(w)[0]}
    ends = {w for w, n in zip(order, order[1:] + [None]) if n is None or wid(n)[:2] != wid(w)[:2]}
    if [p["page"] for p in d["pages"]] != list(range(FIRST, LAST + 1)):
        out.append(f"the pages are not {FIRST} to {LAST}")
    k, at, opens = 0, {}, {}       # the next word; word → where it stands; a line's first word → its page and row
    seq = []
    for p in d["pages"]:
        page, lines = p["page"], p["lines"]
        if len(lines) != rows_of(page):
            out.append(f"p{page}: {len(lines)} lines, not {rows_of(page)}")
        for n, r in enumerate(lines, 1):
            row = printed_row(page, n)
            where = f"p{page} row {row}"
            seq.append((where, r))
            w = r.get("width")
            if w is not None and not 0 < w < 1:
                out.append(f"{where}: width {w}")
            if r["type"] != "text":
                continue
            a, b = pos.get(r["first"]), pos.get(r["last"])
            if a is None or b is None or a > b:
                out.append(f"{where}: {r['first']} to {r['last']} is no run of words")
                continue
            if a != k:
                out.append(f"{where}: begins at {r['first']}, not at {order[k] if k < len(order) else 'nothing: the words are over'}")
            opens[r["first"]] = (page, row)
            at.update((x, (page, row)) for x in order[a:b + 1])
            k = b + 1
            if w is not None and page not in ORNATE and not (r["last"] in last or (n == len(lines) and r["last"] in ends)):
                out.append(f"{where}: narrower than the page, but {r['last']} ends no sūrah and no page's last āyah")
    if k != len(order):
        out.append(f"{len(order) - k} words left over")

    heads = [i for i, (_, r) in enumerate(seq) if r["type"] == "surah_header"]
    if [seq[i][1]["surah"] for i in heads] != list(range(1, 115)):
        out.append("the sūrah headers are not 1 to 114 in order")
    for i in heads:
        where, r = seq[i]
        s, after = r["surah"], [x for _, x in seq[i + 1:i + 3]]
        if s not in (1, 9):       # (the basmalah is al-Fātiḥah's first āyah, and al-Tawbah has none)
            if after[0]["type"] != "basmalah" or after[0]["surah"] != s:
                out.append(f"{where}: no basmalah under the header of sūrah {s}")
            after = after[1:]
        if after[0].get("first") != f"{s}:1:1":
            out.append(f"{where}: sūrah {s} does not begin under its header")
    if sum(r["type"] == "basmalah" for _, r in seq) != 112:
        out.append("not 112 basmalahs")

    row_of = [(p["page"], printed_row(p["page"], n)) for p in d["pages"] for n in range(1, len(p["lines"]) + 1)]
    follows = dict(zip(row_of, row_of[1:]))
    for b in d["broken"]:
        if opens.get(b["word"]) != follows.get((b["page"], b["row"])):
            out.append(f"broken {b['word']}: does not open the line after p{b['page']} row {b['row']}")
    for r in ruku["ruku"]:
        if at.get(r["word"]) != (r["page"], r["line"]):
            out.append(f"rukūʿ {r['end']}: {r['word']} stands at {at.get(r['word'])}, the rukūʿ at {(r['page'], r['line'])}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["check"])
    ap.parse_args()
    d, ruku = (json.loads(f.read_text(encoding="utf-8")) for f in (OUT, RUKU))
    bad = problems(d, ruku)
    for x in bad[:40]:
        print(x)
    print(f"{OUT.name}: {len(d['pages'])} pages, {sum(len(p['lines']) for p in d['pages'])} lines, {len(d['broken'])} words the "
          f"print breaks, {len(ruku['ruku'])} rukūʿ ends compared; {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
