"""The printed muṣḥaf's coloured words against the engine's page view: an independent check of which words differ from Ḥafṣ.

The twelve printed muṣḥafs (books/*-ED-6.pdf, gitignored, image-only) colour a word red, with the letter that differs
in blue, wherever the main rāwī differs from Ḥafṣ (the key is muṣḥaf p612). The engine's page view
(build/page/madinah15/{rawi}_pNNN.json) carries `hafs` on the same words. This tool finds both and compares them. No model
reads anything: pymupdf and numpy only.

    python3 tools/print_colour.py check RAWI PAGES [--out DIR] [--no-sheets] [--book ID]
        PAGES: 3,5,100-110 (muṣḥaf pages)           → DIR/RAWI/summary.tsv, mismatches.tsv, sheets/RAWI_pNNN.png
    python3 tools/print_colour.py run RAWI... --pages 293-604 --jobs 7   (several rāwīs; one summary per rāwī)
    python3 tools/print_colour.py green RAWI PAGES [--out DIR] [--jobs N]  (the green rāʾ and lām: DIR/RAWI/green.tsv)
    python3 tools/print_colour.py places RAWI SLOT [SLOT...]              (the verdict at named words: 29:31:4 ...)

How a page is read (docs/checks.md §6, "The print's colours against the engine"):

1. The page is rendered (150 dpi); the text frame is found from its border lines and cut into 15 equal bands, the
   Madinah lines. Bands the view calls surah_header or basmalah are skipped.
2. In the middle of each band the ink's column profile gives *pieces* (runs of ink); a long thin horizontal stroke (the
   underline the notes use) is removed first. A word is one piece or several: the gaps decide.
3. The engine's items of the page (word, ayah marker, hizb sign), in reading order, are laid onto the pieces by one
   dynamic programme over the whole page: a word boundary at a wide gap costs little, one inside a narrow gap costs
   much, and the width of the pieces' span is held against an estimate from the word's letters. A line break is a
   forced boundary, but the items of a line are not fixed: the prints break some lines differently from the app, so
   the alignment follows word order across lines.
4. Red, blue and green pixels are counted per word box (a coloured pixel belongs to the line its connected component
   is centred on, so a mark above a word does not go to the line above).
5. A word box is *coloured* when it holds at least MINPX coloured pixels. The engine marks a word when its view item
   has `hafs`. The two sets give: print-only (the print colours it, the engine does not mark it) and engine-only.

Each mismatch is labelled with the known cause where one applies: the way between two sūrahs (surah_edge), a wajh the
print uses and the engine's default does not (wajh:cat=value, found by reading the āyah under the switch), imālah on
warsh and qalun (imala), the word a naql gives its vowel to (naql_from), another word red with no blue (red_only: the
key's second wajh or notice), a stop sign of the print (ring_sign: all the
word's blue is the mark inside a red ring, key p610-611), colour that is not the word's own (stray_colour: what
colours it is a neighbour's letter or another line's mark), a small coloured mark on a word that stays black with
neither of these (small_mark, kept in the headline; small_blue: one small blue sign on a word where no rule differs),
the stop form at an āyah's end (ayah_end_stop, only where the engine's own stop reading of that word differs from its
waṣl reading; ayah_end where it does not), and an engine-only word whose letters are Ḥafṣ's (marks_only: only a madd sign, shaddah or
ṣilah sign differs; vowel_differs: a vowel, sukūn or dagger alif differs; sign_differs: another sign). The specific
causes are tried first and the weak ones last. A label is a reading aid; nothing is filtered out of the tsv. Some
labels leave the headline figure ("causes left out"; DROP_NOT below names the ones that stay in), and every mismatch
left out is written to hidden.tsv by `report`. A mismatch with no label, or one of the labels that stay in, is a
finding. The sheet shows the print's crop beside the engine's word. A page whose alignment cost is high is flagged
`align?`: its mismatches are suspect, and its findings are written too, marked as from a flagged page.

The prints' colour classes (p612): red-with-blue = differs from Ḥafṣ; pure red = agrees with Ḥafṣ but has another
wajh, or notice is drawn to it (the word before Warsh's naql); black with a red mark = a stop or sign form; a green
letter in a black word = in Warsh's print the rāʾ with tarqīq, the lām with taghlīẓ, the badal and the līn before a
hamzah. `green` holds the first two against the engine's rules, word by word (GREEN_RULES). The Ḥafṣ book also colours Shuʿbah's differences, so Shuʿbah is
compared against it (--book asim). The margin ruwāt (Qunbul, al-Dūrī ʿan Abī ʿAmr, ...) have no inline colour.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

MAP = ROOT / "tools/print_books.json"
BOOKS = ROOT / "books"
VIEWS = ROOT / "build/page/madinah15"
OUT = ROOT / "build/print_colour"
FONT_DIR = ROOT / "web/public"
FONT = "hb-madina.otf"

DPI = 150
MINPX = 60          # coloured pixels a word box needs to count as coloured (calibrated: docs/checks.md §6)
MID = (0.30, 0.70)  # the rows of a band whose ink gives the pieces
GAP_MID = 4.0       # px at 150 dpi: the gap where a word boundary and an inner gap are equally likely
GAP_SOFT = 1.5
WIDTH_W = 3.5
WIDTH_CLIP = 1.0
PIECE_LESS, PIECE_MORE = 1.5, 0.5
ALIGN_FLAG = 2.5    # alignment cost per word above which a page's mismatches are suspect (calibrated on the five)
LINE_PEN = 1.5      # an item laid on a line other than the view's: the prints break few lines differently
HLINE_MIN, HLINE_THICK = 36, 4   # a horizontal stroke this long and this thin is an underline, not a letter
CELL = 3            # px: the grid the colour components are labelled on

RED, BLUE, GREEN = 0, 1, 2

PARTIAL_FRAC, PARTIAL_BLUE = 0.4, 30
RING_R = (4, 11)    # px from the centre of a mark: where the red of its ring is looked for (the print's ring has radius 6-8)
RING_MAX_BLUE = 60  # blue pixels of the mark a ring holds (a letter, a digit or a dot: 8-45)
RING_SHARE = 0.8    # the share of a word's blue pixels that must be ring contents for the word to be a ring_sign
EDGE = (0.08, 0.90)  # the rows of a band (as a share of its height) a coloured mark of the word's own sits in: the print's coloured
#                     marks of agreeing words have their centre outside it for 1.1% of their pixels (docs/checks.md §6); another
#                     line's marks poking in, and a neighbour's letters, have it there
SMALL_BLUE = 40     # blue pixels of one small sign (the print's tāʾ marbūṭah and hamzah marks measure 26-39)
# Labels that name no cause the tool can show: a mismatch carrying one is not left out of the headline (and is listed in
# findings.tsv). vowel_differs / sign_differs: a vowel, sukūn, dagger alif or other sign differs, which the print not
# colouring is no explanation of; ayah_end: a word before an āyah marker whose stop reading the engine gives no
# difference for; not_placed: the word got no box, so the print was not read there; small_mark: a small coloured mark on a
# word that stays black, which is neither a ring sign nor another word's colour.
DROP_NOT = ("vowel_differs", "sign_differs", "ayah_end", "not_placed", "small_mark")
# The rules the print shows by a green letter in a black word (read off its pages: 2:20, 2:231, 26:63; the key, p612, says
# only that green is used in places, each named where it occurs): Warsh's rāʾ with tarqīq and lām with taghlīẓ. The hamzah's
# badal and the līn before one are green too.
GREEN_RULES = ("tarqiq_ra", "taghliz_lam")
GREEN_OTHER = ("badal", "lin_hamz")
# The signs a `marks_only` word may differ in: the madd signs (maddah above, small high madda), the shaddah and the
# ṣilah's own signs (small waw, small yā'). A word whose letters are Ḥafṣ's and which differs in one of the VOWELS
# is `vowel_differs`, in any other sign `sign_differs`.
MADD_SIGNS, SHADDAH, SILAH_SIGNS = frozenset("\u0653\u06e4"), frozenset("\u0651"), frozenset("\u06e5\u06e6")
MARKS_ONLY_SIGNS = MADD_SIGNS | SHADDAH | SILAH_SIGNS
VOWELS = frozenset("\u064b\u064c\u064d\u064e\u064f\u0650\u0652\u06e1\u0670\u065c")   # tanwīn, fatḥ, ḍamm, kasr, sukūn, jazm, dagger alif, vowel dot below
TAQLIL_RAWIS = ("warsh", "qalun")   # the default is fatḥ and the print has taqlīl: a yāʾ-class word coloured is expected there

# books of a rāwī whose print follows him as the main text; the margin rāwīs (Qunbul, Shuʿbah, …) are not coloured inline
CALIBRATION = ["hafs", "warsh", "qalun", "bazzi", "susi"]       # KFGQPC checks these, and their books colour them inline
MARGIN_OF_THE_EIGHT = ["shuba", "qunbul", "duri_abuamr"]        # KFGQPC checks these; their print gives them in the margin
UNCHECKED = ["hisham", "khalaf_an_hamzah", "abul_harith", "ibn_wardan", "ruways", "ishaq", "idris"]


class Missing(Exception):
    """An input is absent: one line on stderr, no traceback."""


class MissingPage(Missing):
    """One page is absent (no view, or the PDF has no such page): the page is skipped and counted, the run goes on."""


# ---------------------------------------------------------------- books

def load_map(path: Path = MAP) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def book_for(rawi: str, books: dict, book: str | None = None) -> str:
    """The book whose main text follows `rawi` (the first, unless `book` names another)."""
    if book:
        if book not in books:
            raise Missing(f"no book {book!r} in {MAP.name}")
        return book
    for bid, b in books.items():
        if b.get("main") == rawi or rawi in b.get("ruwat", []):
            return bid
    raise Missing(f"{rawi!r} is no book's main text (a margin rāwī is not coloured inline); books: "
                  + ", ".join(f"{b['main']}" for b in books.values() if b.get("main")))


def render_page(bid: str, page: int, books: dict | None = None, dpi: int = DPI) -> np.ndarray:
    """The print's muṣḥaf page as an H×W×3 int array."""
    import pymupdf
    books = books or load_map()["books"]
    bk = books[bid]
    path = BOOKS / bk["file"]
    if not path.exists():
        raise Missing(f"missing {path.relative_to(ROOT)} (books/ is gitignored)")
    doc = pymupdf.open(path)
    idx = page + bk["offset"] - 1
    if not 0 <= idx < len(doc):
        raise MissingPage(f"{path.name} has no page {page} (its PDF page {idx + 1} of {len(doc)})")
    pix = doc[idx].get_pixmap(dpi=dpi)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3].astype(int)


# ---------------------------------------------------------------- the image

def masks(a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(colour, ink): colour is H×W of 0 none, 1 red, 2 blue, 3 green; ink is every dark or coloured pixel."""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    col = np.zeros(r.shape, dtype=np.uint8)
    col[(r > 150) & (g < 100) & (b < 110)] = 1
    col[(b > 120) & (r < 100) & (g < 150)] = 2
    col[(g > 140) & (r < 90) & (b < 90)] = 3
    ink = (a.sum(axis=2) < 600) | (col > 0)
    return col, ink


def thin_hlines(mask: np.ndarray, minrun: int = HLINE_MIN, maxthick: int = HLINE_THICK) -> np.ndarray:
    """`mask` without its long thin horizontal strokes: the underlines of the margin notes. A letter's stroke is
    thicker than `maxthick`; a long run that is thin is an underline."""
    m = mask.copy()
    H, W = m.shape
    for y in range(H):
        row = mask[y]
        if row.sum() < minrun:
            continue
        d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
        for s, e in zip(np.where(d == 1)[0], np.where(d == -1)[0]):
            if e - s < minrun:
                continue
            x = (s + e) // 2
            up = y
            while up > 0 and mask[up - 1, x]:
                up -= 1
            dn = y
            while dn < H - 1 and mask[dn + 1, x]:
                dn += 1
            if dn - up + 1 <= maxthick:
                m[y, s:e] = False
    return m


def frame(ink_all: np.ndarray) -> tuple[int, int, int, int]:
    """(x0, x1, y0, y1): the inside of the text frame, from its long border lines (the constants of the series if a
    border is not found)."""
    H, W = ink_all.shape
    cols = ink_all[int(H * 0.1):int(H * 0.9)].mean(axis=0)
    rows = ink_all[:, int(W * 0.1):int(W * 0.8)].mean(axis=1)

    def group(v, lo, hi, last, one_run=False):
        idx = [int(i) for i in np.where(v > 0.85)[0] if lo <= i <= hi]
        if not idx:
            return None
        if one_run:
            # the border line itself is one run of rows; a sūrah's title frame lies just inside it and is dense too
            # (rows 56-57 under the border at 40-43 on the first page of a sūrah), so the frame's edge is the end of
            # the first run at the top and the start of the last run at the foot
            if not last:
                end = idx[0]
                for i in idx[1:]:
                    if i != end + 1:
                        break
                    end = i
                return end + 1
            start = idx[-1]
            for i in reversed(idx[:-1]):
                if i != start - 1:
                    break
                start = i
            return start
        return (max(idx) + 1) if not last else min(idx)
    x0 = group(cols, 0.02 * W, 0.12 * W, False)
    x1 = group(cols, 0.75 * W, 0.86 * W, True)
    y0 = group(rows, 0.015 * H, 0.07 * H, False, True)
    y1 = group(rows, 0.93 * H, 0.99 * H, True, True)
    return (x0 if x0 is not None else int(W * 44 / 1068), x1 if x1 is not None else int(W * 848 / 1068),
            y0 if y0 is not None else int(H * 44 / 1360), y1 if y1 is not None else int(H * 1315 / 1360))


def pieces_of(ink_band: np.ndarray, x0: int, x1: int) -> list[tuple[int, int]]:
    """The runs of ink columns of a band, as (start, end) in page x, left to right."""
    cols = ink_band[:, x0:x1].any(axis=0)
    d = np.diff(np.concatenate(([0], cols.astype(np.int8), [0])))
    return [(int(s) + x0, int(e) - 1 + x0) for s, e in zip(np.where(d == 1)[0], np.where(d == -1)[0])]


def components_line(colmask: np.ndarray, y0: float, bh: float) -> dict:
    """Label the coloured pixels in cells of CELL px (8-connected), return {pixel (y, x) index arrays → line}:
    (ys, xs, line index per pixel, and `cid`, the component each pixel is in). A pixel belongs to the line its component's centre falls in."""
    ys, xs = np.nonzero(colmask)
    if len(ys) == 0:
        return {"ys": ys, "xs": xs, "line": ys, "cid": ys}
    cy, cx = ys // CELL, xs // CELL
    key = cy.astype(np.int64) * 100000 + cx
    cells = {}
    for k in np.unique(key):
        cells[int(k)] = -1
    comp = 0
    for k0 in cells:
        if cells[k0] != -1:
            continue
        stack = [k0]
        cells[k0] = comp
        while stack:
            k = stack.pop()
            y, x = divmod(k, 100000)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    n = (y + dy) * 100000 + x + dx
                    if n in cells and cells[n] == -1:
                        cells[n] = comp
                        stack.append(n)
        comp += 1
    cid = np.fromiter((cells[int(k)] for k in key), dtype=np.int64, count=len(key))
    sums = np.bincount(cid, weights=ys.astype(float))
    cnt = np.bincount(cid)
    centre = sums / cnt
    line = np.floor((centre[cid] - y0) / bh).astype(int)
    return {"ys": ys, "xs": xs, "line": line, "cid": cid}


# ---------------------------------------------------------------- the engine's items

def load_view(rawi: str, page: int, views: Path = VIEWS) -> dict:
    p = views / f"{rawi}_p{page:03d}.json"
    if not p.exists():
        raise MissingPage(f"no view {p.relative_to(ROOT) if p.is_relative_to(ROOT) else p} "
                      f"(export it: tools/print_sheet.py)")
    return json.loads(p.read_text(encoding="utf-8"))


NONJOIN = set("ادذرزوأإآٱؤءى")     # letters that do not join the next one: a gap can follow them inside a word
NARROW = set("اأإآٱ")
WIDE = set("سشصض")


def base_letters(text: str) -> list[str]:
    """The letters of a word without its marks and the tatwīl."""
    return [c for c in text if "\u0621" <= c <= "\u064a" or c in "\u0671\u0649\u06cc"]


# px at 150 dpi per letter, fitted to the aligned boxes of Ḥafṣ's print (a robust least squares of a word's box width on
# its letters; the print's own font, so a width is a rough guess: the alignment uses it as one evidence beside the gaps)
LETTER_PX = {"ء": 20.4, "أ": 11.6, "ؤ": 17.5, "إ": 11.9, "ئ": 16.7, "ا": 6.1, "ب": 19.0, "ة": 14.7, "ت": 18.8, "ث": 17.0, "ج": 27.1, "ح": 23.7, "خ": 25.2, "د": 21.3, "ذ": 18.3, "ر": 14.1, "ز": 13.8, "س": 28.8, "ش": 23.4, "ص": 36.1, "ض": 34.5, "ط": 23.6, "ظ": 27.8, "ع": 17.6, "غ": 21.5, "ف": 15.5, "ق": 16.6, "ك": 26.8, "ل": 12.6, "م": 17.1, "ن": 15.6, "ه": 17.5, "و": 16.1, "ى": 12.0, "ي": 12.5, "ٱ": 8.8, "آ": 11.6}


def letter_width(text: str) -> float:
    """A rough width of a word in px at 150 dpi from its letters."""
    return 2.4 + sum(LETTER_PX.get(c, 15.0) for c in base_letters(text))


def max_pieces(text: str) -> int:
    """The most pieces of ink a word can fall in: one, plus one for each non-joining letter that is not its last
    (lām-alif is a single ligature, so the alif after a lām adds none)."""
    ls = base_letters(text)
    n = 1
    for i, c in enumerate(ls[:-1]):
        if c in NONJOIN and not (i + 1 < len(ls) and ls[i + 1] == "ا" and c == "ل"):
            n += 1
    return n


def view_items(view: dict) -> list[dict]:
    """The page's items in reading order, each {line (1-based), kind, slot, text, hafs, idx}: words, ayah markers and
    hizb signs of the text lines. A word is `marked` when the view gives its Ḥafṣ text."""
    out = []
    by_slot: dict[str, list] = {}
    for r in view.get("rules", []):
        by_slot.setdefault(r["slot"], []).append(r)
    for ln in view["lines"]:
        if ln["type"] != "text":
            continue
        for it in ln.get("items", []):
            t = it["t"]
            if t not in ("word", "ayah", "hizb"):
                continue
            w = letter_width(it.get("text", "")) if t == "word" else (60.0 if t == "ayah" else 35.0)
            mp = max_pieces(it.get("text", "")) if t == "word" else 2
            out.append({"line": ln["n"], "kind": t, "slot": it["slot"], "text": it.get("text", ""),
                        "hafs": it.get("hafs"), "marked": "hafs" in it, "est": max(w, 8.0), "maxp": mp,
                        "pause": bool(it.get("pause")), "marks": it.get("marks", []), "idx": len(out),
                        "rules": ",".join(f"{r['cat']}={r['wajh']}{'+' if r.get('differs') else ''}"
                                          for r in by_slot.get(it["slot"], []))})
    return out


# ---------------------------------------------------------------- the alignment

def _gap_cost(g: float, boundary: bool) -> float:
    z = (g - GAP_MID) / GAP_SOFT
    return math.log1p(math.exp(-z if boundary else z)) if abs(z) < 30 else (0.0 if (z > 0) == boundary else abs(z))


def _piece_cost(k: int, e: int, kind: str) -> float:
    """The cost of a word falling in k pieces of ink when its letters say e: fewer than e is rare (the print joins only
    what the font joins), more is common (a dot, a mark that reaches the middle of the band)."""
    if kind != "word":
        return 0.0 if k <= 3 else 0.5 * (k - 3)
    return PIECE_LESS * (e - k) if k < e else PIECE_MORE * (k - e)


def align(lines: dict[int, list[tuple[int, int]]], items: list[dict], *, wscale: float | None = None) -> dict:
    """Lay the engine's items onto the pieces of the text lines.

    `lines`: {line n (1-based): [(start, end) pieces, left to right]}. Pieces are read right to left; a line's last piece
    is followed by a forced boundary. Returns {"boxes": [ (line, xs, xe) or None per item ], "cost", "skipped_pieces",
    "skipped_items"}. One dynamic programme over the page: dp[j][m] is the least cost of items 0..j-1 laid on pieces 0..m-1."""
    seq = []          # (line, xs, xe) right to left
    for n in sorted(lines):
        for s, e in reversed(lines[n]):
            seq.append((n, s, e))
    M, N = len(seq), len(items)
    if M == 0 or N == 0:
        return {"boxes": [None] * N, "cost": 0.0, "skipped_pieces": M, "skipped_items": N}
    gap = [None] * M        # gap[m]: space between piece m and m+1 (None at a line end)
    for m in range(M - 1):
        gap[m] = (seq[m][1] - seq[m + 1][2] - 1) if seq[m][0] == seq[m + 1][0] else None
    est = np.array([it["est"] for it in items])
    maxp = [it.get("maxp", 3) for it in items]
    # px per letter unit, for the page: the ink of the pieces over the estimate of the items. The letters of a justified
    # page keep one size (the spaces stretch), and a line the print breaks differently from the view must not set its own
    ink = sum(e - s_ + 1 for _, s_, e in seq)
    page_ws = wscale or ink / max(est.sum(), 1.0)
    ws = {n: page_ws for n, _, _ in seq}
    K, SKIP = 10, 4.0
    INF = float("inf")
    cb = [0.0 if g is None else _gap_cost(g, True) for g in gap]        # cost of a word boundary at gap m
    ci = [None if g is None else _gap_cost(g, False) for g in gap]      # cost of the gap lying inside a word
    wsl = [ws[n] for n, _, _ in seq]
    pline = [n for n, _, _ in seq]
    kind = [it["kind"] for it in items]
    iline = [it["line"] for it in items]
    rs = [s_ for _, s_, _ in seq]
    re_ = [e for _, _, e in seq]
    lg = [math.log(max(x, 1)) for x in range(0, 2000)]
    dp = np.full((N + 1, M + 1), INF)
    back = {}
    dp[0, 0] = 0.0
    for j in range(N + 1):
        row = dp[j]
        lo = max(0, int(j * M / max(N, 1)) - 30)
        hi = min(M, int(j * M / max(N, 1)) + 30)
        for m in range(lo, hi + 1):
            c = row[m]
            if c == INF:
                continue
            if m < M and c + SKIP < row[m + 1]:       # a piece of noise
                row[m + 1] = c + SKIP
                back[(j, m + 1)] = (j, m, "p")
            if j < N and c + SKIP < dp[j + 1, m]:     # an item the print does not draw
                dp[j + 1, m] = c + SKIP
                back[(j + 1, m)] = (j, m, "i")
            if j >= N or m >= M:
                continue
            cost_in = 0.0
            le = math.log(est[j])
            for m2 in range(m + 1, min(M, m + K) + 1):
                if m2 - 1 > m:                  # a gap lies inside the item, between pieces m2-2 and m2-1
                    g = ci[m2 - 2]
                    if g is None:
                        break
                    cost_in += g
                # pieces run right to left: the group's span is from the right edge of piece m to the left edge of m2-1
                w = re_[m] - rs[m2 - 1] + 1
                wc = min(abs(lg[min(max(w, 1), 1999)] - math.log(wsl[m]) - le), WIDTH_CLIP) * WIDTH_W + _piece_cost(m2 - m, maxp[j], kind[j])
                tot = c + cost_in + wc + (0.0 if m2 == M else cb[m2 - 1]) + (LINE_PEN if pline[m] != iline[j] else 0.0)
                if tot < dp[j + 1, m2]:
                    dp[j + 1, m2] = tot
                    back[(j + 1, m2)] = (j, m, "g")
    boxes: list = [None] * N
    j, m = N, M
    sp = si = 0
    while (j, m) != (0, 0):
        pj, pm, how = back[(j, m)]
        if how == "g":
            group = seq[pm:m]
            xs = min(s for _, s, _ in group)
            xe = max(e for _, _, e in group)
            boxes[pj] = (group[0][0], xs, xe)
        elif how == "p":
            sp += 1
        else:
            si += 1
        j, m = pj, pm
    return {"boxes": boxes, "cost": float(dp[N, M]), "skipped_pieces": sp, "skipped_items": si}


# ---------------------------------------------------------------- one page

GRID_LINES = 5             # a run of lines is re-fitted only when it has at least this many lines
GRID_GAIN = 1.2            # ... and only when the text lies this much better on the new places than on the frame's


def line_centres(ink_all: np.ndarray, fr: tuple[int, int, int, int], line_ns: list[int]) -> dict[int, float]:
    """Where each line of the page stands (its centre row), for the lines of `line_ns`. A page's lines stand a frame's 15th
    apart (84.7 px at 150 dpi), except below a sūrah's title: the title and the basmalah take their own height, and the lines
    after them stand closer (80 px on the first page of Sūrat al-Anbiyāʾ), so by the third line the equal bands lie 50 px off
    and an underline falls in the next band. Each run of consecutive lines is searched for the pitch and the place that hold
    the most ink under its lines (a run that touches the first or the last line is tied to the frame's top or foot there);
    the frame's own places are kept unless the text lies `GRID_GAIN` times better on the others."""
    x0, x1, y0, y1 = fr
    bh0 = (y1 - y0) / 15
    prof = ink_all[:, x0 + 3:x1 - 3].sum(axis=1).astype(float)
    cum = np.concatenate(([0.0], np.cumsum(prof)))

    def span(lo, hi):
        return cum[int(min(max(hi, 0), len(prof)))] - cum[int(min(max(lo, 0), len(prof)))]

    def hold(c, pitch):
        """The ink in the line's window, less the ink in the gap before it (a fit that slides a window into the gap
        between lines, or into a title frame, loses what the gap holds)."""
        return span(c - 0.3 * pitch, c + 0.3 * pitch) - span(c - 0.62 * pitch, c - 0.38 * pitch)
    default = {n: y0 + (n - 0.5) * bh0 for n in line_ns}
    out = dict(default)
    runs: list[list[int]] = []
    for n in sorted(line_ns):
        if runs and n == runs[-1][-1] + 1:
            runs[-1].append(n)
        else:
            runs.append([n])
    for run in runs:
        if len(run) < GRID_LINES:
            continue
        n0, n1 = run[0], run[-1]
        base = sum(hold(default[n], bh0) for n in run)
        best = (base, None, None)
        if n1 == 15 and n0 != 1:
            shifts = [(default[n1] + d, True) for d in range(-8, 9)]            # tied to the foot
        elif n0 == 1:
            shifts = [(default[n0] + d, False) for d in range(-8, 9)]           # tied to the top
        else:
            shifts = [(default[n0] + d, False) for d in range(int(-0.5 * bh0), int(0.5 * bh0) + 1, 2)]
        for pitch in np.arange(76.0, 87.01, 0.25):
            for anchor, at_last in shifts:
                first = anchor - (n1 - n0) * pitch if at_last else anchor
                sc = sum(hold(first + (n - n0) * pitch, pitch) for n in run)
                if sc > best[0]:
                    best = (sc, first, float(pitch))
        if base > 0 and best[1] is not None and best[0] >= GRID_GAIN * base:
            for n in run:
                out[n] = best[1] + (n - n0) * best[2]
    return out


def straighten(a: np.ndarray, line_ns: list[int]) -> np.ndarray:
    """The page with its rows moved so that every line stands where the equal bands of the frame expect it (see
    `line_centres`); `a` itself when the lines already do. The frame's border rows stay put; between two lines the rows are
    stretched evenly. What reads the page afterwards (bands, notes, underlines) can keep to equal bands."""
    ink = a.sum(axis=2) < 600
    fr = frame(ink)
    x0, x1, y0, y1 = fr
    bh0 = (y1 - y0) / 15
    r, g, b = (a[..., i].astype(int) for i in range(3))
    text = ink & ~((g > r + 60) & (g > b + 60))        # the green of the frames and title ornaments is no text
    cen = line_centres(text, fr, line_ns)
    ns = sorted(cen)
    target = [y0 + (n - 0.5) * bh0 for n in ns]
    src = [cen[n] for n in ns]
    if not ns or max(abs(t - c) for t, c in zip(target, src)) < 2:
        return a
    ts = [float(y0)] + target + [float(y1)]
    cs = [float(y0)] + src + [float(y1)]
    if any(ts[i + 1] <= ts[i] or cs[i + 1] <= cs[i] for i in range(len(ts) - 1)):
        return a                           # the places do not keep their order: leave the page alone
    H = a.shape[0]
    rows = np.arange(H, dtype=float)
    mapped = np.interp(rows, ts, cs)
    mapped[rows < y0] = rows[rows < y0]
    mapped[rows > y1] = rows[rows > y1]
    return a[np.clip(np.rint(mapped).astype(int), 0, H - 1)]


def read_print(a: np.ndarray, line_ns: list[int]) -> dict:
    """Pieces per line and the colour pixels: {frame, bh, y0, pieces {n: [...]}, col (colour mask), comp}. `a` is read on
    equal bands: a page whose lines stand elsewhere goes through `straighten` first."""
    col, ink = masks(a)
    x0, x1, y0, y1 = frame(a.sum(axis=2) < 600)
    bh = (y1 - y0) / 15
    ink_t = thin_hlines(ink)
    pieces = {}
    for n in line_ns:
        i = n - 1
        band = ink_t[int(y0 + i * bh + MID[0] * bh): int(y0 + i * bh + MID[1] * bh)]
        pieces[n] = pieces_of(band, x0 + 3, x1 - 3)
    colmask = thin_hlines(col > 0)
    cm = np.where(colmask, col, 0)
    comp = components_line(cm > 0, y0, bh)
    return {"frame": (x0, x1, y0, y1), "bh": bh, "pieces": pieces, "col": cm, "comp": comp, "ink": ink_t}


def _box_pixels(pr: dict, boxes: list) -> list[np.ndarray]:
    """For each item box, the indices (into pr['comp']'s pixel arrays) of the coloured pixels counted for it: those on
    its line inside its x-range, and those between boxes within 12 px of the nearest one."""
    comp = pr["comp"]
    xs, line = comp["xs"], comp["line"]
    out: list[list[int]] = [[] for _ in boxes]
    if len(xs) == 0:
        return [np.array(o, dtype=np.int64) for o in out]
    by_line: dict[int, list[tuple[int, int, int]]] = {}
    for k, b in enumerate(boxes):
        if b is not None:
            by_line.setdefault(b[0] - 1, []).append((b[1], b[2], k))
    for ln, lst in by_line.items():
        sel = np.nonzero(line == ln)[0]
        if len(sel) == 0:
            continue
        order = sorted(lst)
        starts = np.array([s for s, _, _ in order])
        ends = np.array([e for _, e, _ in order])
        # the box whose x-range holds the pixel; between boxes, the nearest within 12 px
        for i, p in zip(sel, xs[sel]):
            inside = np.nonzero((starts <= p) & (p <= ends))[0]
            if len(inside):
                k = order[inside[0]][2]
            else:
                d = np.minimum(np.abs(starts - p), np.abs(ends - p))
                j = int(d.argmin())
                if d[j] > 12:
                    continue
                k = order[j][2]
            out[k].append(int(i))
    return [np.array(o, dtype=np.int64) for o in out]


def colour_counts(pr: dict, boxes: list) -> list[tuple[int, int, int]]:
    """(red, blue, green) pixel counts per item box (None boxes give zeros)."""
    comp, cm = pr["comp"], pr["col"]
    out = []
    for idx in _box_pixels(pr, boxes):
        c = cm[comp["ys"][idx], comp["xs"][idx]] if len(idx) else np.zeros(0, dtype=np.uint8)
        out.append((int((c == 1).sum()), int((c == 2).sum()), int((c == 3).sum())))
    return out


def blue_groups(ys: np.ndarray, xs: np.ndarray, gap: int = CELL) -> list[tuple[np.ndarray, np.ndarray]]:
    """The blue pixels (given as coordinates) grouped into marks: pixels within `gap` px of each other (8-connected on a
    grid of `gap`-px cells) are one mark."""
    if len(ys) == 0:
        return []
    cy, cx = ys // gap, xs // gap
    cells = {(int(y), int(x)): -1 for y, x in zip(cy, cx)}
    n = 0
    for k0 in list(cells):
        if cells[k0] != -1:
            continue
        stack = [k0]
        cells[k0] = n
        while stack:
            y, x = stack.pop()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    q = (y + dy, x + dx)
                    if cells.get(q, 0) == -1:
                        cells[q] = n
                        stack.append(q)
        n += 1
    gid = np.array([cells[(int(y), int(x))] for y, x in zip(cy, cx)])
    return [(ys[gid == g], xs[gid == g]) for g in range(n)]


def is_ringed(col: np.ndarray, gy: np.ndarray, gx: np.ndarray) -> bool:
    """A blue mark with red all round it: red pixels at RING_R from the mark's centre in every one of the 8 directions
    (45 degree sectors). The print's stop signs are a small blue letter, digit or dot inside a red ring (key, p610-611)."""
    cy, cx = (gy.min() + gy.max()) / 2, (gx.min() + gx.max()) / 2
    r1 = RING_R[1]
    y0, x0 = max(int(cy - r1), 0), max(int(cx - r1), 0)
    ys, xs = np.nonzero(col[y0: int(cy + r1) + 1, x0: int(cx + r1) + 1] == 1)
    d = np.hypot(ys + y0 - cy, xs + x0 - cx)
    ok = (d >= RING_R[0]) & (d <= r1)
    ang = (np.degrees(np.arctan2(ys[ok] + y0 - cy, xs[ok] + x0 - cx)) + 360) % 360
    return len(set((ang // 45).astype(int).tolist())) == 8


def ring_blues(pr: dict, boxes: list) -> list[int]:
    """Per item box, how many of its blue pixels are the mark inside a red ring (a mark of at most RING_MAX_BLUE px with
    red all round it): the print's stop signs, which are no letter that differs from Ḥafṣ."""
    comp, cm = pr["comp"], pr["col"]
    out = []
    for idx in _box_pixels(pr, boxes):
        n = 0
        if len(idx):
            ys, xs = comp["ys"][idx], comp["xs"][idx]
            blue = cm[ys, xs] == 2
            for gy, gx in blue_groups(ys[blue], xs[blue]):
                if len(gy) <= RING_MAX_BLUE and is_ringed(cm, gy, gx):
                    n += len(gy)
        out.append(n)
    return out


def stray_pixels(pr: dict, boxes: list) -> list[int]:
    """Per item box, how many of its red and blue pixels are not the word's own: those of a coloured mark whose centre
    lies beside the box (the pixel was taken for the nearest box within 12 px: a neighbour's letter) or on the band's
    edge rows (EDGE: the top of the line below or the foot of the line above poking in)."""
    comp, cm = pr["comp"], pr["col"]
    bh, y0 = pr["bh"], pr["frame"][2]
    out = []
    for b, idx in zip(boxes, _box_pixels(pr, boxes)):
        n = 0
        if b is not None and len(idx):
            ln, xs, xe = b
            top = y0 + (ln - 1) * bh
            ys, xx, cid = comp["ys"][idx], comp["xs"][idx], comp["cid"][idx]
            rb = np.isin(cm[ys, xx], (1, 2))
            for c in np.unique(cid):
                sel = (cid == c) & rb
                if not sel.any():
                    continue
                cy, cx = (ys[sel].mean() - top) / bh, xx[sel].mean()
                if cx < xs or cx > xe or cy < EDGE[0] or cy >= EDGE[1]:
                    n += int(sel.sum())
        out.append(n)
    return out


def compare_page(a: np.ndarray, view: dict, rawi: str | None = None, minpx: int = MINPX) -> dict:
    """The comparison of one print page (array) with one page view (dict): see the module docstring."""
    items = view_items(view)
    line_ns = sorted({it["line"] for it in items})
    pr = read_print(a, line_ns)
    al = align({n: pr["pieces"][n] for n in line_ns}, items)
    counts = colour_counts(pr, al["boxes"])
    rings = ring_blues(pr, al["boxes"])
    strays = stray_pixels(pr, al["boxes"])
    rows = []
    for it, box, cnt, rg, sy in zip(items, al["boxes"], counts, rings, strays):
        if it["kind"] != "word":
            continue
        coloured = box is not None and cnt[0] + cnt[1] >= minpx
        frac = 0.0
        if box is not None:
            n, xs, xe = box
            band = pr["ink"][int(pr["frame"][2] + (n - 1) * pr["bh"]): int(pr["frame"][2] + n * pr["bh"]), int(xs): int(xe) + 1]
            frac = (cnt[0] + cnt[1]) / max(int(band.sum()), 1)
        rows.append({**it, "box": box, "red": cnt[0], "blue": cnt[1], "green": cnt[2], "ring_blue": rg, "stray": sy, "coloured": coloured,
                     "aligned": box is not None, "frac": round(frac, 2)})
    return {"rows": rows, "bh": pr["bh"], "frame": pr["frame"], "cost": al["cost"], "skipped_pieces": al["skipped_pieces"],
            "skipped_items": al["skipped_items"], "n_items": len(items)}


# ---------------------------------------------------------------- verdicts and labels

def classify(row: dict, minpx: int = MINPX) -> str:
    """'match', 'print_only', 'engine_only', 'both_plain' or 'not_placed'. Coloured = red + blue pixels in the word's box
    reach `minpx`; green alone is another class of the key (a wajh of the same letters) and does not count. A word with
    no box that the engine does not mark is 'not_placed': the print was not read there, which is not agreement."""
    col = row["aligned"] and (row["red"] + row["blue"]) >= minpx
    if row["marked"] and col:
        return "match"
    if col:
        return "print_only"
    if row["marked"]:
        return "engine_only"
    return "both_plain" if row["aligned"] else "not_placed"


def _ya_class(text: str) -> bool:
    """A word of the yāʾ class: a final alif maqṣūrah, or a yāʾ/hamzah before a final alif, or a final yāʾ."""
    ls = base_letters(text)
    return bool(ls) and ("ى" in ls or ls[-1] in "يى" or (len(ls) > 1 and ls[-1] == "ا" and ls[-2] in "يء"))


def differing_signs(text: str, hafs: str) -> set[str]:
    """The code points that differ between the engine's word and Ḥafṣ's, on either side of the edit (an insertion,
    a deletion, or both sides of a replacement)."""
    import difflib
    out: set[str] = set()
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, text, hafs, autojunk=False).get_opcodes():
        if tag != "equal":
            out |= set(text[i1:i2]) | set(hafs[j1:j2])
    return out


def sign_label(text: str, hafs: str) -> str:
    """The label of an engine-only word whose letters are Ḥafṣ's: `marks_only` when every sign that differs is a madd
    sign, a shaddah or a ṣilah sign; `vowel_differs` when a vowel, sukūn or dagger alif is among them (a ṣilah of mīm
    al-jamʿ, which swaps a sukūn for a ḍammah, is one); `sign_differs` for any other sign; '' when nothing differs."""
    d = differing_signs(text, hafs)
    if not d:
        return ""
    if d & VOWELS:
        return "vowel_differs"
    return "marks_only" if d <= MARKS_ONLY_SIGNS else "sign_differs"


def naql_from(following: dict | None) -> bool:
    """The next word begins with an alif that carries a vowel where Ḥafṣ's begins with a hamzah: its vowel went by naql to
    the word before it, which the print colours red whole (the key's pure red "to draw notice", p612: the naql of Warsh)."""
    t, h = (following or {}).get("text") or "", (following or {}).get("hafs") or ""
    return t[:1] == "ا" and t[1:2] in VOWELS and h[:1] in tuple("أإءآ")


def green_verdict(row: dict, minpx: int = MINPX) -> str:
    """What the print's green says of the rāʾ and the lām of a word, against the engine's rules (GREEN_RULES): '' (no green
    and no rule), 'match', 'print_only' (green with no rule that explains it), 'engine_only' (a rule and no green),
    'other' (green a rule of GREEN_OTHER explains), 'shared' (green with rules of both kinds: the count does not say which
    letter), 'choice' (a rule read here with Ḥafṣ's own wajh, the other offered: the print may show either, or give the
    second in its margin) or 'not_placed'."""
    rules = {x.split("=")[0]: x.endswith("+") for x in row.get("rules", "").split(",") if x}
    own = [differs for cat, differs in rules.items() if cat in GREEN_RULES]
    other = any(cat in rules for cat in GREEN_OTHER)
    if not row["aligned"]:
        return "not_placed" if own else ""
    green = row["green"] >= minpx
    if own and not any(own):
        return "choice"
    if own:
        return "engine_only" if not green else "shared" if other else "match"
    return "" if not green else "other" if other else "print_only"


def labels(rows: list[dict], minpx: int = MINPX, rawi: str = "") -> None:
    """Add row['verdict'] and row['label'] to every row: the known cause of a mismatch, or ''. A label names a cause
    the tool has reason to expect; it does not clear the word, and a mismatch with no label is the finding. The specific
    causes are tried first; `ayah_end` (the word before an āyah marker, nothing more specific) is the last."""
    for r in rows:
        r["verdict"] = classify(r, minpx)
    for i, r in enumerate(rows):
        r["label"] = ""
        if r["verdict"] in ("match", "both_plain", "not_placed"):
            continue
        s, a, w = (int(re.match(r"\d+", x).group()) for x in r["slot"].split(":"))   # a slot the engine adds ends in a letter (9:100:17a)
        following = rows[i + 1] if i + 1 < len(rows) else None
        ends_ayah = r.get("ends_ayah", False)
        sura_end = ends_ayah and following is not None and int(following["slot"].split(":")[0]) != s
        if a == 1 and w == 1 or sura_end:
            r["label"] = "surah_edge"
        elif r["verdict"] == "print_only":
            if r["blue"] >= 8 and rawi in TAQLIL_RAWIS and _ya_class(r["text"]):
                r["label"] = "imala"        # taqlīl / imālah: red word, blue on the letter; the default is fatḥ
            elif r["blue"] < 6 and naql_from(following):
                r["label"] = "naql_from"    # the vowel the naql gives it: the blue is on the next word's alif
            elif r["blue"] < 6:
                r["label"] = "red_only"
            elif r.get("ring_blue", 0) >= RING_SHARE * r["blue"]:
                r["label"] = "ring_sign"        # all its blue is the mark inside a red ring: the print's stop sign (key p610-611)
            elif r["red"] + r["blue"] - r.get("stray", 0) < minpx:
                r["label"] = "stray_colour"     # what colours it is a neighbour's letter or another line's mark: the word's own pixels stay under minpx
            elif r.get("frac", 1.0) < PARTIAL_FRAC and r["blue"] < PARTIAL_BLUE:
                r["label"] = "small_mark"       # a small coloured mark on a word that stays black, no ring and no stray: unnamed
            elif r["blue"] < SMALL_BLUE and "+" not in r.get("rules", ""):
                r["label"] = "small_blue"       # one small blue sign and no rule of the word differs from Ḥafṣ: a sign the engine does not model as a difference
            elif ends_ayah:
                r["label"] = "ayah_end"         # the print may give the stop form here; `stop_reasons` says whether the engine does
        elif not r["aligned"]:
            r["label"] = "not_placed"       # marked, but the word got no box: the print was not read here
        elif r["hafs"] and base_letters(r["text"]) == base_letters(r["hafs"]):
            r["label"] = sign_label(r["text"], r["hafs"])
    return None


def wajh_flips(m, rawi: str, rows: list[dict], cache: dict) -> None:
    """For each mismatch row, the switches of its āyah (one, or two where the relations refuse the one alone) under
    which the engine would agree with the print: row['flips'] = ['cat=wajh', …]. A print-only word differs from Ḥafṣ under the switch; an engine-only word does
    not. This is the 'default wajh the print does not use' (or does) cause, exactly, for the words one switch decides."""
    for r in rows:
        if r["verdict"] not in ("print_only", "engine_only"):
            continue
        s, a, _ = r["slot"].split(":")
        ref = f"{s}:{a}"
        if ref not in cache:
            try:
                ch = m.choices(rawi, ref)
            except Exception:       # a ref the facade refuses
                cache[ref] = ({}, [])
                continue
            base = {w.slot: w for w in m.read(rawi, ref)}
            sw, refused = [], []
            alts = [(cat, w) for cat, wj in ch.items() for w in wj]
            for cat, w in alts:
                try:
                    sw.append((f"{cat}={w}", {x.slot: x for x in m.read(rawi, ref, choice={cat: w})}))
                except Exception:   # an allowed-combination refusal: try it with one more switch below
                    refused.append((cat, w))
            for cat, w in refused:
                for c2, w2 in alts:
                    if c2 == cat:
                        continue
                    try:
                        sw.append((f"{cat}={w}+{c2}={w2}", {x.slot: x for x in m.read(rawi, ref, choice={cat: w, c2: w2})}))
                    except Exception:
                        continue
            cache[ref] = (base, sw)
        base, sw = cache[ref]
        w0 = base.get(r["slot"])
        if w0 is None:
            r["flips"] = []
            continue
        d0 = w0.text != w0.hafs
        r["flips"] = [name for name, rd in sw if r["slot"] in rd and (rd[r["slot"]].text != rd[r["slot"]].hafs) != d0]
        if r["flips"] and r["label"] not in ("surah_edge", "marks_only", "vowel_differs", "sign_differs", "not_placed"):
            r["label"] = "wajh:" + ",".join(r["flips"])


def _rule_set(w) -> set:
    """The rules a word carries, as (category, chosen wajh): what a read of it shows of the rules that made its text."""
    return {(r.cat, r.chosen) for r in getattr(w, "rules", None) or []}


def _stop_facts(m, rawi: str, ref: str) -> tuple[dict, dict, set]:
    """The āyah read as a stop and read on (waṣl): {slot: Word} each, and the slots a choice that exists only at a stop
    touches: a site of a key the stop reading has and the waṣl reading lacks (`Mushaf.sites`), a `farsh:<slot>` key, and
    the `waqf` key (the stop word's own forms)."""
    wasl = {w.slot: w for w in m.read(rawi, ref, stop=False)}
    stop = {w.slot: w for w in m.read(rawi, ref)}
    seen = set(m.sites(rawi, ref, stop=False))
    touched = {slot for slot, key in m.sites(rawi, ref) if (slot, key) not in seen}
    for k in set(m.choices(rawi, ref)) - set(m.choices(rawi, ref, stop=False)):
        if k.startswith("farsh:"):
            touched.add(k[len("farsh:"):])
        elif k == "waqf":
            touched.add(list(stop)[-1])
    return wasl, stop, touched


def stop_reasons(m, rawi: str, rows: list[dict], cache: dict) -> None:
    """Upgrade `ayah_end` to `ayah_end_stop` where the engine gives this word itself a reason to expect the print's
    stop-form colouring: the word read at a stop (the āyah read alone) is another text than read on into the next
    āyah, or carries a rule the waṣl reading does not (madd ʿāriḍ, a hamzah at a stop; a rule that only the waṣl reading
    has, such as an idghām into the next word, is no stop form), or a choice that exists at a stop only sits on this
    word's slot. A stop-only choice on another word of the āyah is no reason for this one.
    Without a reason the label stays `ayah_end`, which is not left out of the headline. The views are waṣl, so this
    reads the engine again."""
    for r in rows:
        if r["label"] != "ayah_end":
            continue
        s, a, _ = r["slot"].split(":")
        ref = f"{s}:{a}"
        if ref not in cache:
            try:
                cache[ref] = _stop_facts(m, rawi, ref)
            except Exception:       # a ref the facade refuses: no reason
                cache[ref] = ({}, {}, set())
        wasl, stop, touched = cache[ref]
        w, v = stop.get(r["slot"]), wasl.get(r["slot"])
        if w is None:
            continue
        if v is None or w.text != v.text or _rule_set(w) - _rule_set(v) or r["slot"] in touched:
            r["label"] = "ayah_end_stop"


def mark_ayah_ends(items: list[dict], rows: list[dict]) -> None:
    """row['ends_ayah']: the word is the one just before an āyah marker."""
    by_idx = {r["idx"]: r for r in rows}
    for it in items:
        if it["kind"] == "ayah" and it["idx"] - 1 in by_idx:
            by_idx[it["idx"] - 1]["ends_ayah"] = True


def page_result(rawi: str, page: int, a: np.ndarray, view: dict, minpx: int = MINPX) -> dict:
    res = compare_page(a, view, rawi, minpx)
    mark_ayah_ends(view_items(view), res["rows"])
    labels(res["rows"], minpx, rawi)
    n = len(res["rows"])
    cnt = {k: sum(1 for r in res["rows"] if r["verdict"] == k) for k in ("match", "print_only", "engine_only", "not_placed")}
    res.update(rawi=rawi, page=page, words=n, **cnt)
    res["marked"] = sum(1 for r in res["rows"] if r["marked"])
    res["coloured"] = sum(1 for r in res["rows"] if r["verdict"] in ("match", "print_only"))
    # a page whose alignment did not settle cleanly: the mismatches on it are suspect
    res["flag"] = "align?" if (res["cost"] / max(n, 1) > ALIGN_FLAG or res["skipped_items"] > 1
                               or res["skipped_pieces"] > 10) else ""
    return res


# ---------------------------------------------------------------- the sheet

def _engine_png(arch, text: str, sub: str, w: int = 300, h: int = 70):
    import pymupdf
    doc = pymupdf.open()
    pg = doc.new_page(width=w, height=h)
    css = f"@font-face{{font-family:q;src:url({FONT})}}"
    html = (f'<div dir="rtl" style="font-family:q;font-size:26px;line-height:1.5">{text}</div>'
            f'<div dir="rtl" style="font-family:q;font-size:15px;color:#555">{sub}</div>')
    pg.insert_htmlbox(pymupdf.Rect(0, 0, w, h), html, css=css, archive=arch)
    pix = pg.get_pixmap(dpi=96)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3]


def sheet(res: dict, a: np.ndarray, path: Path, kinds=("print_only", "engine_only"), limit: int = 40) -> bool:
    """One PNG: a row per mismatch, the print's crop of the word (left) beside the engine's word (right), under its
    caption. False (nothing written) when the page has no mismatch."""
    import pymupdf
    rows = [r for r in res["rows"] if r["verdict"] in kinds][:limit]
    if not rows:
        return False
    bh = res["bh"]
    y0 = res["frame"][2]
    arch = pymupdf.Archive(str(FONT_DIR)) if (FONT_DIR / FONT).exists() else None
    W, RH = 760, 118
    doc = pymupdf.open()
    pg = doc.new_page(width=W, height=RH * len(rows) + 26)
    pg.insert_text((6, 16), f"{res['rawi']} p{res['page']}   print-only = the print colours it, the engine does not mark it; "
                            f"engine-only = marked, not coloured", fontsize=8)
    for k, r in enumerate(rows):
        top = 26 + k * RH
        n, xs, xe = r["box"] if r["box"] else (int(r["line"]), None, None)
        yy0 = int(y0 + (n - 1) * bh - 0.15 * bh)
        yy1 = int(y0 + n * bh + 0.15 * bh)
        if xs is None:
            crop = a[yy0:yy1, 40:850]
        else:
            crop = a[yy0:yy1, max(0, int(xs) - 30):int(xe) + 30]
        crop = np.ascontiguousarray(crop.astype(np.uint8))
        pix = pymupdf.Pixmap(pymupdf.csRGB, crop.shape[1], crop.shape[0], crop.tobytes(), False)
        sc = min(RH - 24, 100) / crop.shape[0] * 1.0
        rect = pymupdf.Rect(300, top + 2, 300 + crop.shape[1] * sc, top + 2 + crop.shape[0] * sc)
        if rect.x1 > W - 6:
            rect = pymupdf.Rect(300, rect.y0, W - 6, rect.y0 + (W - 306) * crop.shape[0] / crop.shape[1])
        pg.insert_image(rect, pixmap=pix)
        cap = (f"{r['slot']}  line {r['line']}   {r['verdict']}   {r['label'] or '-'}"
               f"{'   [alignment suspect]' if res['flag'] else ''}\n"
               f"red {r['red']}  blue {r['blue']}  green {r['green']}\n"
               + ("not aligned" if r["box"] is None else ""))
        pg.insert_textbox(pymupdf.Rect(6, top, 296, top + 40), cap, fontsize=8)
        txt = r["text"]
        sub = r["hafs"] or ""
        if arch is not None:
            pg.insert_htmlbox(pymupdf.Rect(6, top + 42, 296, top + RH - 2),
                              f'<div dir="rtl" style="font-family:q;font-size:24px">{txt}</div>'
                              f'<div dir="rtl" style="font-family:q;font-size:15px;color:#666">{sub}</div>',
                              css=f"@font-face{{font-family:q;src:url({FONT})}}", archive=arch)
        else:
            pg.insert_textbox(pymupdf.Rect(6, top + 42, 296, top + RH - 2), f"{txt}  /  {sub}", fontsize=10)
        pg.draw_line((0, top + RH - 1), (W, top + RH - 1), color=(0.8, 0.8, 0.8), width=0.5)
    path.parent.mkdir(parents=True, exist_ok=True)
    pg.get_pixmap(dpi=110).save(str(path))
    return True


# ---------------------------------------------------------------- tsv and the command line

ROW_COLS = ["rawi", "page", "line", "slot", "text", "hafs", "verdict", "label", "red", "blue", "green", "ring_blue", "stray", "frac", "flag", "rules"]
SUM_COLS = ["rawi", "page", "words", "marked", "coloured", "match", "print_only", "engine_only", "not_placed", "cost",
            "skipped_pieces", "skipped_items", "flag"]
SKIP_COLS = ["rawi", "page", "reason"]
FIND_COLS = ["rawi", "page", "slot", "text", "verdict", "label", "red", "blue", "frac", "rules", "page_flag", "sheet"]


def parse_pages(spec: str) -> list[int]:
    out = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return out


def _tsv(vals) -> str:
    return "\t".join(str(v).replace("\t", " ").replace("\n", " ") for v in vals)


def _write_table(path: Path, cols: list[str], rows: list[dict]) -> None:
    path.write_text("\n".join([_tsv(cols)] + [_tsv([r.get(c, "") for c in cols]) for r in rows]) + "\n", encoding="utf-8")


def write_run(d: Path, summary: list[dict], mism: list[dict], skipped: list[dict]) -> None:
    """summary.tsv, mismatches.tsv and skipped.tsv (the pages with no view or no print page; header only when none)
    under `d`."""
    d.mkdir(parents=True, exist_ok=True)
    _write_table(d / "summary.tsv", SUM_COLS, summary)
    _write_table(d / "mismatches.tsv", ROW_COLS, mism)
    _write_table(d / "skipped.tsv", SKIP_COLS, skipped)


def check_pages(rawi: str, pages: list[int], out: Path = OUT, book: str | None = None, sheets: bool = True,
                minpx: int = MINPX, views: Path = VIEWS, quiet: bool = False, wajh: bool = True) -> dict:
    """Run the comparison on `pages` of `rawi`'s print; write summary.tsv, mismatches.tsv, skipped.tsv and the sheets
    under out/rawi/; return {"summary": [...], "mismatches": [...], "skipped": [{rawi, page, reason}]}. A page with no
    view, or that the PDF does not have, is skipped and listed; the stderr line is the only thing `quiet` leaves out."""
    books = load_map()["books"]
    bid = book_for(rawi, books, book)
    summary, mism, skipped = [], [], []
    mushaf, wcache, scache = None, {}, {}
    for page in pages:
        try:
            view = load_view(rawi, page, views)
            a = render_page(bid, page, books)
        except MissingPage as e:
            skipped.append({"rawi": rawi, "page": page, "reason": str(e)})
            continue
        a = straighten(a, sorted({it["line"] for it in view_items(view)}))      # a sūrah's title squeezes the lines
        res = page_result(rawi, page, a, view, minpx)
        summary.append({**{k: res[k] for k in SUM_COLS if k in res}, "cost": round(res["cost"], 1)})
        if wajh:
            if mushaf is None:
                from mushaf_model.api import Mushaf
                mushaf = Mushaf()
            wajh_flips(mushaf, rawi, res["rows"], wcache)
            stop_reasons(mushaf, rawi, res["rows"], scache)
        for r in res["rows"]:
            if r["verdict"] in ("print_only", "engine_only"):
                mism.append({"rawi": rawi, "page": page, **{k: r[k] for k in ("line", "slot", "text", "hafs", "verdict", "label",
                             "red", "blue", "green", "ring_blue", "stray", "frac", "rules")}, "flag": res["flag"]})
        if sheets:
            sheet(res, a, out / rawi / "sheets" / f"{rawi}_p{page:03d}.png")
    write_run(out / rawi, summary, mism, skipped)
    if skipped and not quiet:
        print(f"{rawi}: skipped pages {[s['page'] for s in skipped[:5]]}{'…' if len(skipped) > 5 else ''} ({len(skipped)})",
              file=sys.stderr)
    return {"summary": summary, "mismatches": mism, "skipped": skipped}


GREEN_COLS = ["rawi", "page", "line", "slot", "text", "green_verdict", "green", "red", "blue", "rules", "flag"]


def green_pages(rawi: str, pages: list[int], book: str | None = None, minpx: int = MINPX, views: Path = VIEWS) -> dict:
    """`green_verdict` of every word of `pages`: {"rows": those with one, "words": how many words, "skipped": [page]}."""
    books = load_map()["books"]
    bid = book_for(rawi, books, book)
    rows, words, skipped = [], 0, []
    for page in pages:
        try:
            view = load_view(rawi, page, views)
            a = straighten(render_page(bid, page, books), sorted({it["line"] for it in view_items(view)}))
            res = page_result(rawi, page, a, view, minpx)
        except MissingPage:
            skipped.append(page)
            continue
        words += len(res["rows"])
        for r in res["rows"]:
            v = green_verdict(r, minpx)
            if v:
                rows.append({**{k: r[k] for k in ("line", "slot", "text", "green", "red", "blue", "rules")}, "rawi": rawi,
                             "page": page, "green_verdict": v, "flag": res["flag"]})
    return {"rows": rows, "words": words, "skipped": skipped}


def _green_job(args) -> dict:
    return green_pages(*args)


def green(rawi: str, pages: list[int], out: Path = OUT, book: str | None = None, minpx: int = MINPX, jobs: int = 1) -> str:
    """`green_pages` over the pages (in parallel), out/rawi/green.tsv written, and the counts as text."""
    if jobs > 1:
        import multiprocessing as mp
        with mp.Pool(jobs) as pool:
            parts = pool.map(_green_job, [(rawi, pages[i::jobs], book, minpx) for i in range(jobs)])
    else:
        parts = [green_pages(rawi, pages, book, minpx)]
    rows = sorted((r for p in parts for r in p["rows"]), key=lambda r: (r["page"], r["line"]))
    skipped = sorted(x for p in parts for x in p["skipped"])
    (out / rawi).mkdir(parents=True, exist_ok=True)
    _write_table(out / rawi / "green.tsv", GREEN_COLS, rows)
    lines = [f"{rawi}: {len(pages) - len(skipped)} pages, {sum(p['words'] for p in parts)} words, {len(skipped)} pages skipped"]
    for v in ("match", "shared", "other", "choice", "print_only", "engine_only", "not_placed"):
        got = [r for r in rows if r["green_verdict"] == v]
        lines.append(f"  {v:12} {sum(not r['flag'] for r in got)} on clean pages, {sum(bool(r['flag']) for r in got)} on pages flagged align?")
    return "\n".join(lines)


def label_kind(label: str) -> str:
    """`wajh:cat=value` is one kind, `wajh`."""
    return label.split(":")[0]


def droppable(label: str) -> bool:
    """A label that leaves the headline: it names a cause the tool can show. Unlabelled mismatches and DROP_NOT stay."""
    return bool(label) and label_kind(label) not in DROP_NOT


def dropped_labels(mism: list[dict]) -> set[str]:
    return {m["label"] for m in mism if droppable(m["label"])}


def precision_recall(summary: list[dict], mism: list[dict], drop=(), clean_only: bool = False) -> dict:
    """Over the pages: agreement of the print with the engine. `drop`: labels not counted as mismatches.
    `clean_only`: the pages not flagged `align?` only."""
    if clean_only:
        summary = [s for s in summary if not s.get("flag")]
        mism = [m for m in mism if not m.get("flag")]
    keep = [m for m in mism if m["label"] not in drop]
    match = sum(int(s["match"]) for s in summary)
    po = sum(1 for m in keep if m["verdict"] == "print_only")
    eo = sum(1 for m in keep if m["verdict"] == "engine_only")
    return {"pages": len(summary), "match": match, "print_only": po, "engine_only": eo,
            "precision": match / (match + po) if match + po else None,      # of the print's coloured words, the share the engine marks
            "recall": match / (match + eo) if match + eo else None}         # of the engine's marked words, the share the print colours


def figures(summary: list[dict], mism: list[dict], skipped: list | None = None) -> dict:
    """Everything a run's printed summary says: the raw figures and the figures with the causes left out, each over the
    clean pages and over all pages; the flagged pages, the skipped pages, the words not placed, and per label how many
    mismatches it names and whether the headline leaves them out."""
    drop = dropped_labels(mism)
    per: dict[str, list[int]] = {}
    for m in mism:
        k = label_kind(m["label"]) or "(none)"
        per.setdefault(k, [0, 0])[0 if not m["flag"] else 1] += 1
    return {"pages": len(summary), "flagged": sum(1 for s in summary if s.get("flag")), "skipped": len(skipped or []),
            "not_placed": sum(int(s.get("not_placed") or 0) for s in summary),
            "raw": {"clean": precision_recall(summary, mism, (), True), "all": precision_recall(summary, mism)},
            "left_out": {"clean": precision_recall(summary, mism, drop, True), "all": precision_recall(summary, mism, drop)},
            "labels": {k: {"clean": v[0], "flagged": v[1], "left_out": k != "(none)" and droppable(k)} for k, v in sorted(per.items())}}


def _f(x) -> str:
    return "-" if x is None else f"{x:.3f}"


def format_summary(rawi: str, fig: dict, skipped: list | None = None) -> str:
    """The text a run prints for one rāwī: raw figures first, then with the causes left out (a measure of how much of
    the mismatch is explained, not of agreement with the print), both over clean pages and over all pages."""
    r, o = fig["raw"], fig["left_out"]
    lines = [f"{rawi}: {fig['pages']} pages read, {fig['flagged']} flagged align?, {fig['skipped']} skipped, "
             f"{fig['not_placed']} words not placed (no box, unmarked: not counted as agreement)"]
    for name, grp in (("raw", r), ("causes left out", o)):
        c, a = grp["clean"], grp["all"]
        lines.append(f"  {name:15} precision {_f(c['precision'])} / {_f(a['precision'])}   recall {_f(c['recall'])} / {_f(a['recall'])}"
                     f"   (clean pages / all pages; match {c['match']} / {a['match']}, print-only {c['print_only']} / {a['print_only']}, "
                     f"engine-only {c['engine_only']} / {a['engine_only']})")
    if fig["labels"]:
        lines.append("  mismatches by label (clean + flagged pages; 'out' = left out of the causes-left-out figure, "
                     "also written to hidden.tsv by `report`): "
                     + ", ".join(f"{k} {v['clean'] + v['flagged']}{' out' if v['left_out'] else ''}" for k, v in fig["labels"].items()))
    if skipped:
        lines.append("  skipped pages: " + ", ".join(f"{s['page']}" for s in skipped[:12]) + ("…" if len(skipped) > 12 else "")
                     + f" ({skipped[0]['reason'][:60]})")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="one rāwī, some pages")
    c.add_argument("rawi")
    c.add_argument("pages")
    r = sub.add_parser("run", help="several rāwīs over a page range, in parallel")
    r.add_argument("rawis", nargs="+")
    r.add_argument("--pages", required=True)
    r.add_argument("--jobs", type=int, default=1)
    q = sub.add_parser("report", help="a text report over the tsv files of a run")
    q.add_argument("--out", type=Path, default=OUT)
    q.add_argument("rawis", nargs="*")
    g = sub.add_parser("green", help="the green rāʾ and lām of a print against the engine's rules")
    g.add_argument("rawi")
    g.add_argument("pages")
    g.add_argument("--jobs", type=int, default=1)
    g.add_argument("--out", type=Path, default=OUT)
    g.add_argument("--book")
    g.add_argument("--minpx", type=int, default=MINPX)
    p = sub.add_parser("places", help="the verdict at named words")
    p.add_argument("rawi")
    p.add_argument("slots", nargs="+")
    for x in (c, r):
        x.add_argument("--out", type=Path, default=OUT)
        x.add_argument("--no-sheets", action="store_true")
        x.add_argument("--book")
        x.add_argument("--minpx", type=int, default=MINPX)
        x.add_argument("--no-wajh", action="store_true", help="skip the engine lookup of the single switches that would agree "
                       "(and of the stop readings: every word before an āyah marker then stays `ayah_end`)")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "places":
            return places(args.rawi, args.slots)
        if args.cmd == "green":
            print(green(args.rawi, parse_pages(args.pages), args.out, args.book, args.minpx, args.jobs))
            return 0
        if args.cmd == "report":
            print(report(args.out, args.rawis or None))
            return 0
        kw = {"out": args.out, "book": args.book, "sheets": not args.no_sheets, "minpx": args.minpx, "wajh": not args.no_wajh}
        if args.cmd == "check":
            res = check_pages(args.rawi, parse_pages(args.pages), **kw)
            print(format_summary(args.rawi, figures(res["summary"], res["mismatches"], res["skipped"]), res["skipped"]))
            return 0
        pages = parse_pages(args.pages)
        if args.jobs > 1:
            import multiprocessing as mp
            # each job writes the same out/rawi files: run the page slices, then merge
            kw_slices = []
            with mp.Pool(args.jobs) as pool:
                for rw, r in pool.imap_unordered(_job_collect, [(rw, pages[i::args.jobs], kw) for rw in args.rawis
                                                                for i in range(args.jobs)]):
                    kw_slices.append((rw, r))
            merge_runs(kw_slices, args.out)
        else:
            for rw in args.rawis:
                r = check_pages(rw, pages, **kw)
                print(format_summary(rw, figures(r["summary"], r["mismatches"], r["skipped"]), r["skipped"]))
        return 0
    except Missing as e:
        print(f"print_colour: {e}", file=sys.stderr)
        return 2


def _job_collect(args):
    rawi, pages, kw = args
    kw = dict(kw)
    kw["out"] = Path(kw["out"]) / f".part{pages[0] if pages else 0}"
    kw["quiet"] = True      # the slices are merged and the skipped pages printed once, in the summary
    return rawi, check_pages(rawi, pages, **kw)


def merge_runs(parts: list, out: Path) -> None:
    by: dict[str, dict] = {}
    for rw, r in parts:
        d = by.setdefault(rw, {"summary": [], "mismatches": [], "skipped": []})
        d["summary"] += r["summary"]
        d["mismatches"] += r["mismatches"]
        d["skipped"] += r.get("skipped", [])
    import shutil
    for rw, d in by.items():
        d["summary"].sort(key=lambda s: int(s["page"]))
        d["mismatches"].sort(key=lambda s: (int(s["page"]), int(s["line"])))
        d["skipped"].sort(key=lambda s: int(s["page"]))
        dd = out / rw
        write_run(dd, d["summary"], d["mismatches"], d["skipped"])
        (dd / "sheets").mkdir(exist_ok=True)
        for part in out.glob(".part*"):
            for f in (part / rw / "sheets").glob("*.png") if (part / rw / "sheets").exists() else []:
                shutil.move(str(f), dd / "sheets" / f.name)
        print(format_summary(rw, figures(d["summary"], d["mismatches"], d["skipped"]), d["skipped"]))
    for part in out.glob(".part*"):
        shutil.rmtree(part, ignore_errors=True)


def read_tsv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    return [dict(zip(head, ln.split("\t"))) for ln in lines[1:] if ln]


def report(out: Path, rawis: list[str] | None = None) -> str:
    """A text report over the tsv files under out/: per rāwī the figures (raw first, then with the causes left out, over
    clean pages and all pages), the mismatches by cause, and two lists. findings.tsv: the mismatches with no known cause,
    or with a label that is no cause (DROP_NOT), on every page, those of flagged pages marked `flagged`. hidden.tsv:
    every mismatch the causes-left-out figure leaves out, with its label. Written to out/report.md."""
    rawis = rawis or sorted(d.name for d in out.iterdir() if (d / "summary.tsv").exists())
    lines = ["# print_colour report", "",
             "| rāwī | pages | skipped | words | marked | coloured | match | print-only | engine-only | not placed | flagged pages | findings clean / flagged |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    detail = []
    found = [_tsv(FIND_COLS)]
    hid = [_tsv(FIND_COLS)]
    for rw in rawis:
        summ = read_tsv(out / rw / "summary.tsv")
        mm = read_tsv(out / rw / "mismatches.tsv")
        skipped = read_tsv(out / rw / "skipped.tsv")
        flagged = {int(x["page"]) for x in summ if x["flag"]}
        tot = lambda k: sum(int(x.get(k) or 0) for x in summ)
        nf = [0, 0]
        for m in mm:
            fl = int(m["page"]) in flagged
            row = [rw, m["page"], m["slot"], m["text"], m["verdict"], m["label"], m["red"], m["blue"], m["frac"], m["rules"],
                   "flagged" if fl else "clean", f"{rw}/sheets/{rw}_p{int(m['page']):03d}.png"]
            if droppable(m["label"]):
                hid.append(_tsv(row))
            else:
                found.append(_tsv(row))
                nf[fl] += 1
        lines.append(f"| {rw} | {len(summ)} | {len(skipped)} | {tot('words')} | {tot('marked')} | {tot('coloured')} | {tot('match')} | "
                     f"{tot('print_only')} | {tot('engine_only')} | {tot('not_placed')} | {len(flagged)} | {nf[0]} / {nf[1]} |")
        fig = figures(summ, mm, skipped)
        detail += ["", f"## {rw}", "", "```", format_summary(rw, fig, skipped), "```", "",
                   "| verdict | cause | clean pages | flagged pages | in the causes-left-out figure |", "|---|---|---|---|---|"]
        cnt: dict[tuple, int] = {}
        for m in mm:
            lab = label_kind(m["label"]) or "(none)"
            k = (m["verdict"], lab, "flagged" if int(m["page"]) in flagged else "clean")
            cnt[k] = cnt.get(k, 0) + 1
        for (v, lab) in sorted({(k[0], k[1]) for k in cnt}):
            detail.append(f"| {v} | {lab} | {cnt.get((v, lab, 'clean'), 0)} | {cnt.get((v, lab, 'flagged'), 0)} | "
                          f"{'left out' if droppable(lab if lab != '(none)' else '') else 'kept'} |")
        wj: dict[str, int] = {}
        for m in mm:
            if m["label"].startswith("wajh:") and int(m["page"]) not in flagged:
                wj[m["label"][5:]] = wj.get(m["label"][5:], 0) + 1
        if wj:
            detail += ["", "switches that would make the engine agree (clean pages): " +
                       ", ".join(f"`{k}` {v}" for k, v in sorted(wj.items(), key=lambda kv: -kv[1])[:8])]
    text = "\n".join(lines + detail) + "\n"
    (out / "report.md").write_text(text, encoding="utf-8")
    (out / "findings.tsv").write_text("\n".join(found) + "\n", encoding="utf-8")     # no known cause, or no cause named
    (out / "hidden.tsv").write_text("\n".join(hid) + "\n", encoding="utf-8")         # left out of the headline, with the label
    return text


def places(rawi: str, slots: list[str]) -> int:
    """For each slot, the page of the rāwī's views that holds it and the verdict there."""
    books = load_map()["books"]
    bid = book_for(rawi, books)
    want = set(slots)
    where = {}
    for f in sorted(VIEWS.glob(f"{rawi}_p*.json")):
        v = json.loads(f.read_text(encoding="utf-8"))
        for ln in v["lines"]:
            for it in ln.get("items", []):
                if it.get("slot") in want and it["t"] == "word":
                    where[it["slot"]] = v["page"]
    for s in slots:
        if s not in where:
            print(s, "no view")
            continue
        page = where[s]
        res = page_result(rawi, page, render_page(bid, page, books), load_view(rawi, page))
        r = next(r for r in res["rows"] if r["slot"] == s)
        print(s, f"p{page}", r["verdict"], r["label"] or "-", f"red {r['red']} blue {r['blue']} green {r['green']}",
              "marked" if r["marked"] else "unmarked", res["flag"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
