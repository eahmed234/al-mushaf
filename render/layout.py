"""The old cross-check, kept for render.slice: the page view and the renderer take their breaks from
data/layout/madinah15.json (render.lines), which matches this module's result on pages 3 and 19.

Ḥafṣ's 15-line page breaks, recovered from KFGQPC's official PDF (sources/kfgqpc/official,
UthmanicHafs_v2-0 font/uthmanic_hafs_v2-0.pdf: the whole muṣḥaf typeset in its 604 pages).

KFGQPC's JSON has only `line_start`/`line_end` per āyah. The PDF's extracted text is out of order inside
a line and maps some shaddas to stray rows, but each line's count of letters (category Lo) is close
to the spine's. So: group the PDF's characters into rows by baseline, keep the 15 text rows, and
put each line end at the spine word boundary nearest its running letter count; the āyah numbers
printed in a row check the result (every āyah that ends on a line must end on that line).

    PYTHONPATH=. ../mushaf/.venv/bin/python -m render.layout 19
"""
from __future__ import annotations

import collections
import json
import re
import sys
import unicodedata
import zipfile
from functools import lru_cache

from mushaf_data.paths import BUILD, SOURCES
from mushaf_data.spine import wid, words

ZIP = SOURCES / "kfgqpc/official/UthmanicHafs_v2-0.zip"
PDF = "UthmanicHafs_v2-0 font/uthmanic_hafs_v2-0.pdf"
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _letters(s: str) -> int:
    return sum(1 for c in s if unicodedata.category(c) == "Lo")


@lru_cache(maxsize=1)
def _doc():
    import pymupdf
    with zipfile.ZipFile(ZIP) as z:
        return pymupdf.open(stream=z.read(PDF), filetype="pdf")


def pdf_rows(page: int) -> list[dict]:
    """The page's text rows, top to bottom: letter count and the āyah numbers printed in it."""
    rows = collections.defaultdict(list)
    for b in _doc()[page - 1].get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            for s in ln["spans"]:
                for c in s["chars"]:
                    rows[round(c["origin"][1] / 4)].append(c["c"])
    out = []
    for y in sorted(rows):
        t = "".join(rows[y])
        n = _letters(t)
        if n < 8 or "جممع" in t:  # stray mark rows; the running header
            continue
        nums = [int(x[::-1].translate(DIGITS)) for x in re.findall("[٠-٩]+", t)]  # printed digits come out reversed
        out.append({"letters": n, "ayahs": nums, "text": t})
    return out


def breaks(page: int, first: str) -> list[list[str]]:
    """The page's lines as lists of spine word ids, the first line starting at word `first`."""
    order = list(words())
    i = order.index(first)
    lines = []
    for row in pdf_rows(page):
        if row["text"].strip().startswith("سُورَة") or "سُورَةُ" in row["text"]:
            raise ValueError(f"page {page} has a sūrah header: not handled by this slice")
        target, acc, best = row["letters"], 0, None
        for j in range(i, min(i + 40, len(order))):
            acc += _letters(words()[order[j]])
            d = abs(acc - target)
            if best is None or d < best[0]:
                best = (d, j)
            if acc > target + 12:
                break
        j = best[1]
        line = order[i:j + 1]
        # check: each āyah printed in the row ends inside the line, at or before its last word
        nxt = order[j + 1] if j + 1 < len(order) else None
        ends = {wid(w)[1] for w, n in zip(line, line[1:] + [nxt]) if n is None or wid(n)[:2] != wid(w)[:2]}
        for a in row["ayahs"]:
            if a not in ends:
                raise ValueError(f"page {page}: āyah {a} printed in a row whose words are {line[0]}..{line[-1]}")
        lines.append(line)
        i = j + 1
    return lines


def first_word(page: int) -> str:
    """The page's first word: an āyah KFGQPC's Ḥafṣ data starts on line 1 of the page."""
    d = json.loads((SOURCES / "kfgqpc/mirror/hafs/hafsData_v18.json").read_text(encoding="utf-8"))
    for x in d:
        if int(x["page"]) == page and x["line_start"] == 1:
            return f"{x['sora']}:{x['aya_no']}:1"
    raise ValueError(f"page {page} starts mid-āyah: pass its first word")


def save(page: int, first: str | None = None):
    first = first or first_word(page)
    ls = breaks(page, first)
    out = BUILD / "render_slice" / f"hafs15_p{page:03}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"page": page, "source": f"{ZIP.name}:{PDF}", "lines": ls}, ensure_ascii=False, indent=1))
    return ls


if __name__ == "__main__":
    p = int(sys.argv[1])
    first = sys.argv[2] if len(sys.argv) > 2 else None
    for k, ln in enumerate(save(p, first), 1):
        print(k, ln[0], ln[-1], " ".join(words()[w] for w in ln))
