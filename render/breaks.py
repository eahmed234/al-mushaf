"""The checks every page layout answers to (data/layout/): the pages and their rows, the words once and in order, the sūrah
openings, the narrow lines. A layout's own checks are in its module (render/lines13.py, render/lines15.py, render/lines16.py)."""
from __future__ import annotations

from mushaf_core.spine import wid, words


def laid(d: dict, first: int, last_page: int, rows_of, printed_row, ornate: set[int]) -> tuple[list[str], dict, dict]:
    """What is wrong with a layout's pages; word → its page and row; a line's first word → its page and row. `rows_of(page)`:
    how many rows the page has; `printed_row(page, n)`: the print's row of its line `n`."""
    out: list[str] = []
    order = list(words())
    pos = {w: k for k, w in enumerate(order)}
    last = {w for w, n in zip(order, order[1:] + [None]) if n is None or wid(n)[0] != wid(w)[0]}
    ends = {w for w, n in zip(order, order[1:] + [None]) if n is None or wid(n)[:2] != wid(w)[:2]}
    if [p["page"] for p in d["pages"]] != list(range(first, last_page + 1)):
        out.append(f"the pages are not {first} to {last_page}")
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
            if w is not None and page not in ornate and not (r["last"] in last or (n == len(lines) and r["last"] in ends)):
                out.append(f"{where}: narrower than the page, but {r['last']} ends no sūrah and no page's last āyah")
    if k != len(order):
        out.append(f"{len(order) - k} words left over")

    heads = [i for i, (_, r) in enumerate(seq) if r["type"] == "surah_header"]
    if [seq[i][1]["surah"] for i in heads] != list(range(1, 115)):
        out.append("the sūrah headers are not 1 to 114 in order")
    for i in heads:
        where, r = seq[i]
        s, after = r["surah"], [x for _, x in seq[i + 1:i + 3]]
        if r.get("basmalah"):     # (the print has it in the header)
            if s in (1, 9):
                out.append(f"{where}: a basmalah in the header of sūrah {s}")
        elif s not in (1, 9):     # (the basmalah is al-Fātiḥah's first āyah, and al-Tawbah has none)
            if after[0]["type"] != "basmalah" or after[0]["surah"] != s:
                out.append(f"{where}: no basmalah under the header of sūrah {s}")
            after = after[1:]
        if after[0].get("first") != f"{s}:1:1":
            out.append(f"{where}: sūrah {s} does not begin under its header")
    if sum(r["type"] == "basmalah" or bool(r.get("basmalah")) for _, r in seq) != 112:
        out.append("not 112 basmalahs")
    return out, at, opens
