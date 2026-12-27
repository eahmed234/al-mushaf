"""The margins of the printed muṣḥafs against the engine: where a second rāwī's notes stand, and where he differs.

In eight of the series' books, of seven qāriʾs, a second rāwī stands in the outer margin (key, muṣḥaf p614-615): al-Bazzī's book gives
Qunbul, al-Sūsī's gives al-Dūrī ʿan Abī ʿAmr, Hishām's gives Ibn Dhakwān, Khalaf's gives Khallād, al-Layth's (two books) gives
al-Dūrī ʿan al-Kisāʾī, Ibn Wardān's gives Ibn Jammāz, Ruways's gives Rawḥ. A word of the main text that has a note in the
margin carries a thin line under it; the note stands at the height of the line, with the word written again.
This tool reads, per page, the underlined words of the text and the notes of the margin, pairs them by place, and sets the
pairs against the engine: the words where the two ruwāt's default readings differ (the text, or a rule that shows).

    .venv/bin/python tools/print_margin.py check BOOK PAGES [--out DIR] [--sheets CLASS ...] [--debug]
    .venv/bin/python tools/print_margin.py run BOOK [BOOK ...] --pages 3-604 --jobs 2 [--out DIR]
    .venv/bin/python tools/print_margin.py report [--out DIR]
        BOOK: a book of tools/print_books.json with a margin rāwī (ibn_kathir, abu_amr, ibn_amir, hamzah, kisai, kisai_2,
        abu_jafar, yaqub); PAGES: 3,5,100-110 → DIR/BOOK/{summary,findings,skipped}.tsv; `report` writes DIR/report.md.

How a page is read (docs/checks.md §6, "The margins"):

1. The page renders at 150 dpi (print_colour's frame and bands; where a page has an underline or a note to place, print_colour's
   alignment lays the main rāwī's view on the text; a page with neither is not laid, and every differing word on it is
   `engine differs, no note`).
2. **Underlines.** Flat strokes 22 px or longer, in the lower part of a line's band, with the word right above, clear of ink
   above and below (a letter's tail, a kashida and a vowel are not clear), found over all ink (black: 1-3 px) and over each colour
   alone (red: up to 7 px, the thick red line of the Abū ʿAmr text; purple; green), so that the red line that touches its
   letters in the Kisāʾī and Abū ʿAmr books is found too. Strokes of the same line with a small gap are one group.
   Colour: black, red, purple (arrowheads or dots at the ends, see below), green (two green lines under a word are another sign).
3. **Notes.** The strip right of the outer border, cut into clusters of ink rows (a gap over 16 px starts a new one). A note has
   a height, rules (long flat strokes, with colour and thickness: a thick dark-red rule is "wine", Khallād's in the Ḥamzah book),
   colours and a kind: `plain` (the word again, a rule under it), `boxed` (a green frame, with a label: whose it is, which
   wajh), `purple` (a purple line), `trace` (too little ink to be a note).
4. **Pairing.** A group of underlines belongs to the note whose height, widened by 0.6 of a line, holds the group's line; a note
   with no group of its own that stands within 0.8 line of one that has is a second note of that place (`extra_of`).
5. **The engine.** The two ruwāt's views of the page (build/page/madinah15) are compared slot by slot: the text, or a rule
   that shows (a rule whose wajh differs and which is drawn). A black or red group whose words differ is `agree`; else
   `note, engine same`. A purple line with arrowheads expects no difference (`arrow, engine differs` is a finding), one with
   dots expects a difference (`dots, engine same`). A differing word under no underline is `engine differs, no note`
   (`not placed` when the alignment gave it no box: the print was not read there, which is never agreement). A note with no
   underline is `note, not placed`; an underline with no note `underline, no note`.
6. **What is written.** For an `agree` note the cheap signal: the note's word is coloured as the engine's `hafs` mark would
   colour it, and the blue letter stands where the engine's first differing letter stands (`written` = ok / colour / place).

A page whose alignment cost per word is above print_colour's ALIGN_FLAG is flagged `align?`; its findings are listed and
marked, and the report gives its figures with and without those pages. Pages with no print page or no view are counted as skipped.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from tools import print_colour as pc  # noqa: E402

MAP = pc.MAP
OUT = ROOT / "build/print_margin"
VIEWS = pc.VIEWS
DPI = pc.DPI

BORDER = (0.80, 0.86)      # where the outer border of the page stands, as a share of the width (the margin lies beyond)
EDGE_ROWS = 8              # the gold edge at the top and the foot of the sheet: not a note
CLUSTER_GAP = 16           # px of empty rows that start another note (a label's lines are 12-15 px apart)
UL_MIN, UL_THICK = 22, 3   # an underline: at least this long, at most this thick (px at 150 dpi)
UL_POS = 0.60              # ... and in the lower part of the band (share of the band's height)
UL_CLEAR = 0.26            # ... with at most this share of the columns inked in the 3 rows above and the 3 below
UL_THICK_RED = 5           # a red underline may be this thick (the Abū ʿAmr text marks imālah with a thick red line)
UL_MAX = 0.6               # ... and shorter than this share of the frame's width (the border is no underline)
UL_WORD = 0.5              # ... and with ink above it, in the 4-30 rows over it, in at least this share of its columns (the word)
GROUP_GAP = 14             # px between two strokes of one line that make one group
PAIR_PAD = 0.6             # a note takes the groups whose line lies within its height widened by this many lines
EXTRA_NEAR = 0.8           # a note with no group within this many lines of one with a group is a second note of that place
RULE_MIN = 90              # a long flat stroke of the margin: a rule
WINE_R = 200               # a red rule whose red channel averages below this is the dark wine-red
BOX_GREEN = 120            # green pixels that make a note boxed


# A difference the engine has that the print says it does not write in the margin (`engine differs, no note` is then the book's
# own rule, not a finding): (book, category of the engine difference) -> the page that says so.
KNOWN_CAUSES = {
    ("hamzah", "idgham_ghunna"): "muṣḥaf p615: Khallād reads an incomplete idghām, and the margin does not note it, for its frequency "
                                 "(وأما خلاد فقرأها بإدغام ناقص ولم أشر لذلك بالحاشية لكثرة وروده); the text is Khalaf's complete idghām",
}


def cats_of(entry: str) -> list[str]:
    """The categories of one `slot=reason` entry: `text[a,b]` → a, b; `rule:c` → c; `text` → text."""
    reason = reason_of(entry)
    if "[" in reason:
        return reason.split("[", 1)[1].rstrip("]").split(",")
    if reason.startswith("rule:"):
        return [reason[5:]]
    return [reason]


def known_cause(book: str, entry: str) -> str:
    for c in cats_of(entry):
        if (book, c) in KNOWN_CAUSES:
            return KNOWN_CAUSES[(book, c)]
    return ""


class Missing(pc.Missing):
    """An input is absent: one line on stderr, no traceback."""


# ---------------------------------------------------------------- books

def load_map(path: Path = MAP) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def margin_books(books: dict | None = None, with_shuba: bool = False) -> dict[str, tuple[str, str]]:
    """{book id: (main rāwī, margin rāwī)} for the books that give a second rāwī in the margin. Shuʿbah's book (asim) is
    left out unless `with_shuba`: Ḥafṣ's own print colours Shuʿbah inline (print_colour --book asim)."""
    books = books or load_map()["books"]
    out = {}
    for bid, b in books.items():
        if b.get("main") and b.get("margin") and (bid != "asim" or with_shuba):
            out[bid] = (b["main"], b["margin"][0])
    return out


# ---------------------------------------------------------------- colours

def hue_class(rgb: np.ndarray) -> np.ndarray:
    """A class per pixel of an (…, 3) array: 0 paper, 1 black, 2 red, 3 purple, 4 green, 5 blue, 6 gold. Antialiased pixels
    keep their hue, so the class is taken from the hue and the strongest channels, not from a distance. Only the pixels that
    are not near white are looked at (the page is mostly paper)."""
    out = np.zeros(rgb.shape[:-1], dtype=np.uint8)
    sel = rgb.sum(axis=-1) < 700
    a = rgb[sel].astype(np.int16)
    if len(a) == 0:
        return out
    mx, mn = a.max(axis=-1), a.min(axis=-1)
    sat = mx - mn
    c = np.zeros(len(a), dtype=np.uint8)
    c[(a.sum(axis=-1) < 330) & (sat < 70)] = 1
    r, g, b = a[:, 0], a[:, 1], a[:, 2]
    col = (sat >= 90) & (mx >= 120)
    c[col & (r >= g + 90) & (r >= b + 90) & (np.abs(g - b) < 90)] = 2                       # red (and wine: darker)
    c[col & (b >= g + 70) & (r >= g + 50) & (b >= r - 10) & (c == 0)] = 3                   # purple: blue and red over green
    c[col & (g >= r + 60) & (g >= b + 60)] = 4
    c[(sat >= 60) & (g >= r + 50) & (g >= b + 25) & (c == 0)] = 4                           # the frames' dark teal (32,112,80)
    c[col & (b >= r + 90) & (b >= g + 60) & (c == 0)] = 5
    c[col & (r >= b + 120) & (g >= b + 60) & (g < r) & (c == 0)] = 6
    out[sel] = c
    return out


HUE_NAMES = {1: "black", 2: "red", 3: "purple", 4: "green", 5: "blue", 6: "gold"}


def stroke_colour(cls: np.ndarray) -> str:
    """The name of the commonest non-paper class among a stroke's pixels."""
    cnt = np.bincount(cls[cls > 0].ravel(), minlength=8)
    if cnt.sum() == 0:
        return "none"
    return HUE_NAMES.get(int(cnt.argmax()), "other")


def purple_ends(cls: np.ndarray, y0: int, y1: int, xs: int, xe: int) -> str:
    """`arrow` or `dots` for a purple line over the rows y0..y1 and columns xs..xe (the key, p611: an arrowhead at each end is
    what the qirāʾah has in both its ruwāt, a dot at each end is what one rāwī has alone). Read off the height of the purple
    over the first 16 columns of an end: an arrowhead grows from its tip to 12-15 rows by the 10th-12th column, a dot rises to
    10 within 4 columns and is back to the line's own 2-3 rows by the 10th."""
    sub = cls[max(y0 - 9, 0):y1 + 10, max(xs - 2, 0):xe + 3] == 3
    ext = sub.sum(axis=0)
    cols = np.nonzero(ext)[0]
    if len(cols) < 20:
        return "none"
    for e in (ext[cols[0]:cols[0] + 16], ext[cols[-1] - 15:cols[-1] + 1][::-1]):
        if e[9:13].max() > e[3:6].max() + 2:
            return "arrow"
    return "dots"


# ---------------------------------------------------------------- the text's underlines

def _runs(row: np.ndarray, minlen: int) -> list[tuple[int, int]]:
    d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
    return [(int(s), int(e)) for s, e in zip(np.where(d == 1)[0], np.where(d == -1)[0]) if e - s >= minlen]


def text_strokes(ink: np.ndarray, cls: np.ndarray, frame: tuple, minlen: int = UL_MIN, maxthick: int = UL_THICK,
                 pos_min: float = UL_POS) -> list[dict]:
    """The underlines of the text: flat strokes at most `maxthick` rows thick and `minlen` px long, in the lower part of a
    band, with the word right above them. Found twice: over all ink, where the pixels above and below the stroke must be
    mostly clear (a letter's tail, a kashida and a vowel are thicker or have ink beside them: the black lines of the
    Yaʿqūb and Abū Jaʿfar books stand a few px under the letters); and over each colour alone (red, purple, green), where
    only the pixels below must be clear (the thin red line of the Kisāʾī and Abū ʿAmr books touches the letters it underlines).
    Returns [{line, y, y0, y1, xs, xe, thick, colour, pos}]."""
    out = _strokes(ink, ink, cls, frame, True, minlen, maxthick, pos_min)
    for code in (2, 3, 4):
        # the Abū ʿAmr text underlines the words of al-Dūrī's imālah in a thick red line (about 5 px)
        for s in _strokes(cls == code, ink, cls, frame, False, minlen, UL_THICK_RED if code == 2 else maxthick, pos_min):
            if not any(t["line"] == s["line"] and abs(t["y"] - s["y"]) <= 3 and
                       min(t["xe"], s["xe"]) - max(t["xs"], s["xs"]) >= 0.5 * (s["xe"] - s["xs"]) for t in out):
                out.append(s)
    return out


def _strokes(mask: np.ndarray, ink: np.ndarray, cls: np.ndarray, frame: tuple, strict: bool, minlen: int, maxthick: int,
             pos_min: float) -> list[dict]:       # `strict` is kept for the callers: both passes now test above and below
    x0, x1, y0, y1 = frame
    bh = (y1 - y0) / 15
    out: list[dict] = []
    H = ink.shape[0]
    for n in range(1, 16):
        t0 = y0 + (n - 1) * bh
        rows = range(max(int(t0 + pos_min * bh), 3), min(int(t0 + bh) + 6, H - 5))
        runs_by_y = {y: _runs(mask[y, x0 + 3:x1 - 3], minlen) for y in rows}
        used: set[tuple[int, int, int]] = set()
        for y in rows:
            for s, e in runs_by_y[y]:
                if (y, s, e) in used:
                    continue
                used.add((y, s, e))
                ys = [y]
                lo, hi = s, e
                yy = y
                while True:      # grow downward through rows whose run covers most of the same columns (a dotted end is wider)
                    nxt = [r for r in runs_by_y.get(yy + 1, [])
                           if min(hi, r[1]) - max(lo, r[0]) >= 0.7 * min(hi - lo, r[1] - r[0])]
                    if not nxt:
                        break
                    yy += 1
                    used.add((yy, nxt[0][0], nxt[0][1]))
                    ys.append(yy)
                    lo, hi = min(lo, nxt[0][0]), max(hi, nxt[0][1])
                if len(ys) > maxthick:
                    continue
                xs, xe = lo + x0 + 3, hi + x0 + 3
                if xe - xs > UL_MAX * (x1 - x0):      # the frame's own border, not an underline
                    continue
                colour = stroke_colour(cls[ys[0]:ys[-1] + 1, xs:xe])
                # the pixels above and below must be clear along the whole stroke; a purple line has an arrowhead or a dot at
                # each end that is taller than the line, so only its middle half is looked at
                q = (xe - xs) // 4 if colour == "purple" else 0
                below = ink[ys[-1] + 1:ys[-1] + 4, xs + q:xe - q].any(axis=0).mean()
                above = ink[max(ys[0] - 3, 0):ys[0], xs + q:xe - q].any(axis=0).mean()
                # a purple line (the key's arrowed or dotted line) is no letter's stroke whatever stands beside it: it may run
                # close under a word or above the next line's marks
                if colour != "purple" and (below > UL_CLEAR or above > UL_CLEAR):
                    continue
                # an underline has its word right above it; a kashida (a flat stroke at the baseline) has only marks above
                if ink[max(ys[0] - 30, 0):max(ys[0] - 4, 0), xs:xe].any(axis=0).mean() < UL_WORD:
                    continue
                out.append({"line": n, "y": float(np.mean(ys)), "y0": int(ys[0]), "y1": int(ys[-1]), "xs": int(xs), "xe": int(xe - 1),
                            "thick": len(ys), "colour": colour,
                            "pos": round((float(np.mean(ys)) - t0) / bh, 2)})
    return out


def group_strokes(strokes: list[dict], gap: int = GROUP_GAP) -> list[dict]:
    """Strokes of one line (of one colour) whose gap is under `gap` px are one group: {line, xs, xe, colour, strokes}."""
    groups: list[dict] = []
    for s in sorted(strokes, key=lambda s: (s["line"], s["xs"])):
        g = groups[-1] if groups else None
        if g and g["line"] == s["line"] and s["xs"] - g["xe"] <= gap and g["colour"] == s["colour"]:
            g["xe"] = max(g["xe"], s["xe"])
            g["strokes"] += 1
        else:
            groups.append({"line": s["line"], "xs": s["xs"], "xe": s["xe"], "colour": s["colour"], "strokes": 1,
                           "y": s["y"], "y0": s["y0"], "y1": s["y1"]})
    return groups


# ---------------------------------------------------------------- the margin's notes

def margin_span(ink_all: np.ndarray) -> tuple[int, int]:
    """(x0, x1): the strip right of the outer border and left of the sheet's edge."""
    H, W = ink_all.shape
    cols = ink_all[int(H * 0.1):int(H * 0.9)].mean(axis=0)
    idx = [i for i in np.where(cols > 0.9)[0] if BORDER[0] * W <= i <= BORDER[1] * W]
    border = int(max(idx)) if idx else int(W * 890 / 1068)
    return border + 6, W - 8


def split_plain(strip: np.ndarray, sc: np.ndarray, s0: int, s1: int) -> list[tuple[int, int]]:
    """Plain notes stand so close that their ink rows run together (the five notes of one sūrah's opening lines: a word and
    the red rule under it, the next word 6 px below). A cluster with no green frame is cut after each long thin red rule;
    a boxed note has its own red rule inside, between the word and its label, and is left whole."""
    if int((sc[s0:s1 + 1] == 4).sum()) >= BOX_GREEN:
        return [(s0, s1)]
    cuts = []
    y = s0
    while y <= s1:
        if strip[y].sum() >= RULE_MIN and int((sc[y] == 2).sum()) >= 0.8 * int(strip[y].sum()):
            e = y
            while e + 1 <= s1 and strip[e + 1].sum() >= RULE_MIN:
                e += 1
            if e - y + 1 <= UL_THICK and e < s1 - 2:
                cuts.append(e)
            y = e
        y += 1
    out, a = [], s0
    for c in cuts:
        out.append((a, c))
        a = c + 1
    out.append((a, s1))
    return out


def notes_of(cls: np.ndarray, ink: np.ndarray, frame: tuple, span: tuple[int, int], rgb: np.ndarray | None = None) -> list[dict]:
    """The notes of the margin strip, top to bottom: {y0, y1, line0, line1, rules [...], colours {...}, kind, ink}."""
    mx0, mx1 = span
    x0, x1, y0, y1 = frame
    bh = (y1 - y0) / 15
    H = ink.shape[0]
    strip = ink[:, mx0:mx1]
    sc = cls[:, mx0:mx1]
    rows = strip.any(axis=1)
    rows[:EDGE_ROWS] = False
    rows[H - EDGE_ROWS:] = False
    spans: list[list[int]] = []
    for i in np.where(rows)[0]:
        if spans and i - spans[-1][1] <= CLUSTER_GAP:
            spans[-1][1] = int(i)
        else:
            spans.append([int(i), int(i)])
    spans = [t for s0, s1 in spans for t in split_plain(strip, sc, s0, s1)]
    notes = []
    for s0, s1 in spans:
        seg = strip[s0:s1 + 1]
        cs = sc[s0:s1 + 1]
        counts = {HUE_NAMES[k]: int((cs == k).sum()) for k in range(1, 7)}
        rules: list[dict] = []
        for y in range(s0, s1 + 1):
            if strip[y].sum() >= RULE_MIN:
                if rules and y - rules[-1]["y1"] <= 1:
                    rules[-1]["y1"] = y
                else:
                    rules.append({"y0": y, "y1": y})
        for r in rules:
            part = strip[r["y0"]:r["y1"] + 1]
            r["thick"] = r["y1"] - r["y0"] + 1
            r["len"] = int(part.sum(axis=1).max())
            r["colour"] = stroke_colour(sc[r["y0"]:r["y1"] + 1][part])
            if r["colour"] == "red" and rgb is not None:
                px = rgb[r["y0"]:r["y1"] + 1, mx0:mx1][part]
                if px[:, 0].mean() < WINE_R:       # the dark wine-red of Khallād's thick line (about 140), not the series' red (255)
                    r["colour"] = "wine"
        n = {"y0": s0, "y1": s1, "line0": round((s0 - y0) / bh + 1, 2), "line1": round((s1 - y0) / bh + 1, 2),
             "rules": rules, "colours": counts, "ink": int(seg.sum()), "height": s1 - s0 + 1}
        n["kind"] = note_kind(n)
        notes.append(n)
    return notes


def note_kind(n: dict) -> str:
    """`boxed` (a green frame: a label under the word), else `purple` when a purple line is in it, else `plain`. A cluster
    that is only a few px of ink is `trace`."""
    if n["ink"] < 60:
        return "trace"
    if n["colours"].get("green", 0) >= BOX_GREEN:
        return "boxed"
    if any(r["colour"] == "purple" for r in n["rules"]):
        return "purple"
    return "plain"


# ---------------------------------------------------------------- what a note writes

def note_word(cls: np.ndarray, note: dict, span: tuple[int, int]) -> dict:
    """What the word a plain or boxed note writes again shows, read over the rows above its first long rule: the red and
    blue pixels it holds (the print colours what differs from Ḥafṣ: red with a blue letter) and, from the right edge of its
    ink, where the blue stands (0 right, 1 left; None when there is no blue)."""
    mx0, mx1 = span
    rules = [r for r in note["rules"] if r["colour"] in ("red", "black", "wine") and r["len"] >= 120]
    y1 = rules[0]["y0"] - 1 if rules else note["y1"]
    sub = cls[note["y0"]:y1 + 1, mx0:mx1]
    ink = (sub > 0) & (sub != 3) & (sub != 4)
    red, blue = int((sub == 2).sum()), int((sub == 5).sum())
    cols = np.nonzero(ink.any(axis=0))[0]
    pos = None
    if blue and len(cols) > 1:
        bx = np.nonzero((sub == 5).any(axis=0))[0]
        pos = round(float((cols[-1] - bx.mean()) / max(cols[-1] - cols[0], 1)), 2)
    return {"red": red, "blue": blue, "pos": pos, "width": int(cols[-1] - cols[0] + 1) if len(cols) else 0}


def engine_pos(text: str, hafs: str | None) -> float | None:
    """Where the letter the margin rāwī's word differs from Ḥafṣ's stands in his word, from the right (0) to the left (1): the
    first place the two texts differ, counted in base letters (a sign belongs to the letter before it). None when the engine
    does not mark the word or the texts do not differ."""
    if not hafs or hafs == text:
        return None
    import difflib
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, text, hafs, autojunk=False).get_opcodes():
        if tag != "equal":
            n = len(pc.base_letters(text))
            before = len(pc.base_letters(text[:i1]))
            k = max(before - (0 if (i1 < len(text) and pc.base_letters(text[i1:i1 + 1])) else 1), 0)
            return round((k + 0.5) / max(n, 1), 2)
    return None


# ---------------------------------------------------------------- pairing

def pair(groups: list[dict], notes: list[dict], y0: float, bh: float, pad: float = PAIR_PAD, near: float = EXTRA_NEAR) -> None:
    """Give each group the index of the note it belongs to (`note`, or None) and each note the list of its groups (`groups`).
    A group's place is the middle of its line; a note's the rows it spans, widened by `pad` lines. The nearest note by the
    distance of the line's middle to the note's middle wins when several hold it. A note no group holds that stands within
    `near` lines of one that has a group is a second note of the same place (`extra_of`: a second entry under the same
    underline, or the rest of a label)."""
    for n in notes:
        n["groups"] = []
        n["extra_of"] = None
    for gi, g in enumerate(groups):
        gy = y0 + (g["line"] - 0.5) * bh
        best, bd = None, None
        for ni, n in enumerate(notes):
            if n["kind"] == "trace":
                continue
            if n["y0"] - pad * bh <= gy <= n["y1"] + pad * bh:
                d = abs(gy - (n["y0"] + n["y1"]) / 2)
                if bd is None or d < bd:
                    best, bd = ni, d
        g["note"] = best
        if best is not None:
            notes[best]["groups"].append(gi)
    for ni, n in enumerate(notes):
        if n["kind"] == "trace" or n["groups"]:
            continue
        gaps = [(max(n["y0"] - m["y1"], m["y0"] - n["y1"], 0), mi) for mi, m in enumerate(notes) if m["groups"]]
        gaps = [x for x in gaps if x[0] <= near * bh]
        if gaps:
            n["extra_of"] = min(gaps)[1]


# ---------------------------------------------------------------- the engine

def view_words(view: dict) -> dict[str, dict]:
    return {it["slot"]: it for ln in view["lines"] if ln["type"] == "text" for it in ln.get("items", []) if it["t"] == "word"}


def view_rules(view: dict) -> dict[str, dict[str, tuple]]:
    out: dict[str, dict[str, tuple]] = {}
    for r in view.get("rules", []):
        out.setdefault(r["slot"], {})[r["cat"]] = (r["wajh"], bool(r.get("differs")), bool(r.get("text_visible")),
                                                    bool(r.get("placed")))
    return out


def engine_diffs(main: dict, margin: dict, before: tuple[dict, dict] | None = None) -> dict[str, str]:
    """{slot: reason} of the words where the two ruwāt's default readings differ on this page: `text` (the written word
    differs, or the slot is in one view only; the rules whose wajh differs at the slot or the word before follow in
    brackets: `text[idgham_ghunna]`) or `rule:CAT` (the written word is the same, a rule's wajh differs and the rule shows:
    it is drawn, or it changes the visible text, on one side). `before`: the same two views of the page before: the first word of
    a page can take its shaddah from the last word of the page before (an idghām across the page), and its rules are read there."""
    wm, wg = view_words(main), view_words(margin)
    rm, rg = view_rules(main), view_rules(margin)
    order = list(wm) + sorted(set(wg) - set(wm))      # reading order of the main rāwī's page, then the slots only the margin's view has

    def cats(slot: str, visible: bool = False) -> list[str]:
        out = []
        for cat in sorted(set(rm.get(slot, {})) | set(rg.get(slot, {}))):
            x, y = rm.get(slot, {}).get(cat), rg.get(slot, {}).get(cat)
            if (x and x[0]) == (y and y[0]):
                continue
            if not visible or any(z and z[1] and (z[2] or z[3]) for z in (x, y)):
                out.append(cat)
        return out
    prev_cats: list[str] = []
    if before:
        bm, bg = view_words(before[0]), view_words(before[1])
        if bm:
            last = list(bm)[-1]
            brm, brg = view_rules(before[0]), view_rules(before[1])
            for cat in sorted(set(brm.get(last, {})) | set(brg.get(last, {}))):
                x, y = brm.get(last, {}).get(cat), brg.get(last, {}).get(cat)
                if (x and x[0]) != (y and y[0]):
                    prev_cats.append(cat)
    out: dict[str, str] = {}
    for i, slot in enumerate(order):
        if slot not in wm or slot not in wg or wm[slot].get("text") != wg[slot].get("text"):
            c = cats(slot) + (cats(order[i - 1]) if i else prev_cats)
            out[slot] = "text" + (f"[{','.join(dict.fromkeys(c))}]" if c else "")
            continue
        c = cats(slot, visible=True)
        if c:
            out[slot] = "rule:" + ",".join(c)
    return out


# ---------------------------------------------------------------- one page

def read_margin_page(a: np.ndarray, main_view: dict, margin_view: dict, before: tuple[dict, dict] | None = None) -> dict:
    """Everything one print page says about its margin against the two views: groups, notes, diffs, flag, cost. The words are
    laid on the print (print_colour's alignment, the costly step) only when the page has an underline or a note to place; a
    page with neither has no word that could carry a note, so every differing word on it is `engine differs, no note` and
    nothing was left unread (`aligned` is False, `placed` equals `words`)."""
    items = pc.view_items(main_view)
    line_ns = sorted({it["line"] for it in items})
    a = pc.straighten(a, line_ns)                  # the lines under a sūrah's title stand closer: put them on equal bands
    ink_all = a.sum(axis=2) < 600
    frame = pc.frame(ink_all)
    y0 = frame[2]
    bh = (frame[3] - frame[2]) / 15
    cls = hue_class(a)
    ink = cls > 0
    # the title and the basmalah are drawn in strokes too (the basmalah's red line): only a line that has words can be underlined
    groups = [g for g in group_strokes(text_strokes(ink, cls, frame)) if g["line"] in line_ns]
    for g in groups:
        g["ends"] = purple_ends(cls, g["y0"], g["y1"], g["xs"], g["xe"]) if g["colour"] == "purple" else ""
    span = margin_span(ink_all)
    notes = notes_of(cls, ink, frame, span, a)
    pair(groups, notes, y0, bh)
    diffs = engine_diffs(main_view, margin_view, before)
    aligned = bool(groups) or any(n["kind"] != "trace" for n in notes)
    if aligned:
        pr = pc.read_print(a, line_ns)
        al = pc.align({n: pr["pieces"][n] for n in line_ns}, items)
    else:
        al = {"boxes": [None] * len(items), "cost": 0.0, "skipped_pieces": 0, "skipped_items": 0}
    words = [(it, box) for it, box in zip(items, al["boxes"]) if it["kind"] == "word"]
    for g in groups:
        g["slots"] = []
        for it, box in words:
            if box is None or box[0] != g["line"]:
                continue
            ov = min(box[2], g["xe"]) - max(box[1], g["xs"]) + 1
            if ov > 0.4 * (box[2] - box[1] + 1):
                g["slots"].append(it["slot"])
    n = len(words)
    flag = "align?" if (al["cost"] / max(n, 1) > pc.ALIGN_FLAG or al["skipped_items"] > 1 or al["skipped_pieces"] > 10) else ""
    return {"frame": frame, "span": span, "bh": bh, "groups": groups, "notes": notes, "diffs": diffs, "words": n,
            "placed": sum(1 for _, b in words if b is not None) if aligned else n, "cost": al["cost"], "flag": flag,
            "aligned": aligned, "img": a, "slots": [it["slot"] for it, _ in words],
            "unplaced": [it["slot"] for it, b in words if b is None] if aligned else [],
            "boxes": {it["slot"]: b for it, b in words}, "mwords": view_words(margin_view), "cls": cls}


# ---------------------------------------------------------------- verdicts

CLASSES = ("agree", "note, engine same", "engine differs, no note", "not placed", "underline, no note", "note, not placed",
           "arrow, engine differs", "dots, engine same")
AGREE_SIGNS = ("arrow, engine same", "dots, engine differs", "green lines")     # not findings: the print and the engine are as the key says


def written_signal(res: dict, note: dict, slot: str) -> dict:
    """The cheap comparison of what a paired note writes with what the engine gives the margin rāwī at the slot: whether the
    note's word is coloured (differs from Ḥafṣ) as the engine's `hafs` says, and where its blue letter stands against the
    engine's first differing letter. `written`: `ok`, `colour` (one coloured, the other not), `place` (the blue stands
    elsewhere: over 0.34 of the word) or `` when the note holds no word to read."""
    nw = note_word(res["cls"], note, res["span"])
    it = res["mwords"].get(slot, {})
    marked = "hafs" in it
    coloured = nw["red"] + nw["blue"] >= pc.MINPX
    ep = engine_pos(it.get("text", ""), it.get("hafs")) if marked else None
    if marked != coloured:
        w = "colour"
    elif ep is not None and nw["pos"] is not None and abs(ep - nw["pos"]) > 0.34:
        w = "place"
    else:
        w = "ok"
    return {"written": w, "note_red": nw["red"], "note_blue": nw["blue"], "note_pos": nw["pos"], "eng_marked": marked,
            "eng_pos": ep}


def verdicts(res: dict) -> list[dict]:
    """The records of a page, per group of underlines (black or red: a note is there; purple: the key's line for what the
    qirāʾah has in both its ruwāt, `arrow`, or one rāwī has alone, `dots`; green: two lines for the imālah before a hamzah):
    - black or red: `agree` when a word of the group (or the word beside it) differs in the engine, else `note, engine same`;
      with no note under it, `underline, no note`;
    - purple arrow: the two ruwāt read alike, so the engine must not differ there (`arrow, engine same`; else
      `arrow, engine differs`); purple dots: one rāwī alone, so the engine must differ (`dots, engine differs`; else
      `dots, engine same`);
    - green: `green lines`, not tested;
    and per page: a note (not a trace) that no group is paired with and that is no second note of a place is `note, not
    placed`; a differing word under no group is `engine differs, no note`, or `not placed` when the alignment gave it no box."""
    slots = res["slots"]
    pos = {s: i for i, s in enumerate(slots)}
    diffs = res["diffs"]
    covered: set[str] = set()
    rows: list[dict] = []
    for gi, g in enumerate(res["groups"]):
        near: set[str] = set()
        for s in g["slots"]:
            i = pos[s]
            near |= set(slots[max(i - 1, 0):i + 2])
        hit = [s for s in g["slots"] if s in diffs]
        hit_near = [s for s in sorted(near, key=pos.get) if s in diffs and s not in g["slots"]]
        covered |= set(g["slots"])
        note = res["notes"][g["note"]] if g["note"] is not None else None
        col = g["colour"]
        if col == "purple":
            if g["ends"] == "arrow":
                cls = "arrow, engine differs" if hit else "arrow, engine same"
            else:
                cls = "dots, engine differs" if (hit or hit_near) else "dots, engine same"
        elif col == "green":
            cls = "green lines"
        elif note is None:
            cls = "underline, no note"
        else:
            cls = "agree" if (hit or hit_near) else "note, engine same"
        if col in ("black", "red") and note is not None or (col == "purple" and g["ends"] == "dots"):
            covered |= set(hit_near)
        sig = {}
        if cls == "agree" and note["kind"] in ("plain", "boxed"):
            sig = written_signal(res, note, (hit or hit_near)[0])
        rows.append({"class": cls, "line": g["line"], "slots": ",".join(g["slots"]), "colour": col + (":" + g["ends"] if g["ends"] else ""),
                     "note": g["note"] if g["note"] is not None else "", "note_kind": note["kind"] if note else "",
                     "engine": ";".join(f"{s}={diffs[s]}" for s in hit + hit_near), "near_only": bool(hit_near and not hit), **sig})
    for ni, n in enumerate(res["notes"]):
        if n["kind"] != "trace" and not n["groups"] and n["extra_of"] is None:
            rows.append({"class": "note, not placed", "line": round((n["line0"] + n["line1"]) / 2, 1), "slots": "",
                         "colour": "", "note": ni, "note_kind": n["kind"], "engine": "", "near_only": False})
    unplaced = set(res["unplaced"])
    for s, why in diffs.items():
        if s in covered:
            continue
        rows.append({"class": "not placed" if s in unplaced else "engine differs, no note", "line": "", "slots": s,
                     "colour": "", "note": "", "note_kind": "", "engine": f"{s}={why}", "near_only": False})
    return rows


# ---------------------------------------------------------------- the sheet

def _pix(arr: np.ndarray):
    import pymupdf
    arr = np.ascontiguousarray(arr.astype(np.uint8))
    return pymupdf.Pixmap(pymupdf.csRGB, arr.shape[1], arr.shape[0], arr.tobytes(), False)


def sheet(res: dict, a: np.ndarray, recs: list[dict], mv: dict, gv: dict, path: Path, label: str,
          kinds: tuple = CLASSES + AGREE_SIGNS, limit: int = 30) -> bool:
    """One PNG: a row per record of the page whose class is in `kinds`: the text line's crop with its underline (left), the
    margin's note (middle), the engine's two words (right: the main rāwī's, the margin rāwī's), under a caption. False
    (nothing written) when the page has no such record."""
    import pymupdf
    rows = [r for r in recs if r["class"] in kinds][:limit]
    if not rows:
        return False
    bh, (x0, x1, y0, y1), (mx0, mx1) = res["bh"], res["frame"], res["span"]
    wm, wg = view_words(mv), view_words(gv)
    arch = pymupdf.Archive(str(pc.FONT_DIR)) if (pc.FONT_DIR / pc.FONT).exists() else None
    W, RH = 1000, 124
    doc = pymupdf.open()
    pg = doc.new_page(width=W, height=RH * len(rows) + 22)
    pg.insert_text((6, 14), f"{label}   left: the text line, the underline; middle: the margin's note; right: the engine, "
                            f"main rāwī above, margin rāwī below", fontsize=8)
    for k, r in enumerate(rows):
        top = 22 + k * RH
        slots = [s for s in r["slots"].split(",") if s]
        line = r["line"] if isinstance(r["line"], int) else (int(r["line"]) if str(r["line"]).isdigit() else None)
        boxes = [res["boxes"].get(s) for s in slots if res["boxes"].get(s)]
        if boxes:
            line = boxes[0][0]
            xs, xe = min(b[1] for b in boxes), max(b[2] for b in boxes)
        elif line:
            xs, xe = x0, x1
        else:
            xs = xe = None
        cap = f"{r['class']}\n{r['slots']}  line {r['line']}  {r['colour']}\nnote {r['note']} ({r['note_kind']})  {r['engine']}"
        if r["class"] == "note, not placed":
            cap += "\n(no underline paired)"
        pg.insert_textbox(pymupdf.Rect(4, top, 250, top + 50), cap, fontsize=7)
        x = 252
        if xs is not None and line:
            yy0, yy1 = int(y0 + (line - 1) * bh - 0.05 * bh), int(y0 + line * bh + 0.2 * bh)
            crop = a[yy0:yy1, max(0, int(xs) - 20):min(a.shape[1], int(xe) + 20)]
            sc = (RH - 8) / crop.shape[0]
            w = min(crop.shape[1] * sc, 330)
            pg.insert_image(pymupdf.Rect(x, top + 2, x + w, top + 2 + (RH - 8) * (w / (crop.shape[1] * sc))), pixmap=_pix(crop))
            x += w + 6
        if r["note"] != "" and r["note"] is not None:
            n = res["notes"][int(r["note"])]
            crop = a[max(n["y0"] - 4, 0):n["y1"] + 5, mx0:mx1]
            sc = min((RH - 8) / crop.shape[0], 1.0 * 1.6)
            pg.insert_image(pymupdf.Rect(x, top + 2, x + crop.shape[1] * sc, top + 2 + crop.shape[0] * sc), pixmap=_pix(crop))
            x += crop.shape[1] * sc + 6
        elif line:
            yy0, yy1 = int(y0 + (line - 1) * bh), int(y0 + line * bh)
            crop = a[yy0:yy1, mx0:mx1]
            pg.insert_image(pymupdf.Rect(x, top + 2, x + crop.shape[1] * 0.9, top + 2 + crop.shape[0] * 0.9), pixmap=_pix(crop))
            x += crop.shape[1] * 0.9 + 6
        ex = max(x, 640)
        css = f"@font-face{{font-family:q;src:url({pc.FONT})}}"
        ws = r["engine"].split(";")[0].split("=")[0] if r["engine"] else (slots[0] if slots else "")
        if ws and arch is not None:
            t1 = wm.get(ws, {}).get("text", "")
            t2 = wg.get(ws, {}).get("text", "")
            pg.insert_htmlbox(pymupdf.Rect(ex, top + 2, W - 4, top + RH - 2),
                              f'<div dir="rtl" style="font-family:q;font-size:24px">{t1}</div>'
                              f'<div dir="rtl" style="font-family:q;font-size:24px;color:#a00">{t2}</div>', css=css, archive=arch)
        pg.draw_line((0, top + RH - 1), (W, top + RH - 1), color=(0.8, 0.8, 0.8), width=0.5)
    path.parent.mkdir(parents=True, exist_ok=True)
    pg.get_pixmap(dpi=110).save(str(path))
    return True


def debug_png(a: np.ndarray, res: dict, path: Path, scale: float = 0.8) -> None:
    """The print's page with what the tool found drawn over it: the underline groups (green boxes, numbered), the notes (blue,
    numbered, `+N` for a note paired with group N), the word boxes of the alignment (thin grey)."""
    import pymupdf
    b = np.ascontiguousarray(a.astype(np.uint8)).copy()
    pix = pymupdf.Pixmap(pymupdf.csRGB, b.shape[1], b.shape[0], b.tobytes(), False)
    doc = pymupdf.open()
    pg = doc.new_page(width=b.shape[1] * scale, height=b.shape[0] * scale)
    pg.insert_image(pg.rect, pixmap=pix)
    y0, bh = res["frame"][2], res["bh"]
    for s, box in res["boxes"].items():
        if box:
            n, xs, xe = box
            yy = y0 + (n - 0.12) * bh
            pg.draw_rect(pymupdf.Rect(xs * scale, yy * scale - 2, xe * scale, yy * scale), color=(0.6, 0.6, 0.6), width=0.4)
    for i, g in enumerate(res["groups"]):
        r = pymupdf.Rect(g["xs"] * scale, (g["y0"] - 4) * scale, g["xe"] * scale, (g["y1"] + 4) * scale)
        pg.draw_rect(r, color=(0, 0.6, 0), width=1)
        pg.insert_text((g["xs"] * scale, (g["y0"] + 14) * scale), f"g{i}>{g['note']}", fontsize=7, color=(0, 0.5, 0))
    mx0, mx1 = res["span"]
    for i, n in enumerate(res["notes"]):
        pg.draw_rect(pymupdf.Rect(mx0 * scale, n["y0"] * scale, mx1 * scale, n["y1"] * scale), color=(0, 0, 1), width=1)
        pg.insert_text((mx0 * scale + 3, n["y0"] * scale + 8), f"n{i} {n['kind']} {n['groups']} {n['extra_of'] if n['extra_of'] is not None else ''}",
                       fontsize=6, color=(0, 0, 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    pg.get_pixmap(dpi=72).save(str(path))


# ---------------------------------------------------------------- runs

ROW_COLS = ["book", "page", "class", "line", "slots", "colour", "note", "note_kind", "engine", "near_only", "written", "note_red",
            "note_blue", "note_pos", "eng_marked", "eng_pos", "flag"]
SUM_COLS = ["book", "page", "words", "placed", "groups", "notes", "plain", "boxed", "purple", "differing", "cost", "flag"]
SKIP_COLS = ["book", "page", "reason"]


def check_pages(bid: str, pages: list[int], out: Path = OUT, views: Path = VIEWS, quiet: bool = False,
                sheets: tuple | None = None, debug: bool = False, write: bool = True) -> dict:
    """Read `pages` of book `bid`; return {"summary", "rows", "skipped"} (and write them under out/bid/)."""
    books = load_map()["books"]
    pairs = margin_books(books, with_shuba=True)
    if bid not in pairs:
        raise Missing(f"{bid!r} is no book with a margin rāwī; books: {', '.join(margin_books(books))}")
    main, margin = pairs[bid]
    summary, rows, skipped = [], [], []
    for page in pages:
        try:
            mv, gv = pc.load_view(main, page, views), pc.load_view(margin, page, views)
            a = pc.render_page(bid, page, books)
        except pc.MissingPage as e:
            skipped.append({"book": bid, "page": page, "reason": str(e)})
            continue
        try:
            before = (pc.load_view(main, page - 1, views), pc.load_view(margin, page - 1, views))
        except pc.MissingPage:
            before = None
        res = read_margin_page(a, mv, gv, before)
        kinds = [n["kind"] for n in res["notes"]]
        summary.append({"book": bid, "page": page, "words": res["words"], "placed": res["placed"], "groups": len(res["groups"]),
                        "notes": sum(1 for k in kinds if k != "trace"), "plain": kinds.count("plain"),
                        "boxed": kinds.count("boxed"), "purple": kinds.count("purple"), "differing": len(res["diffs"]),
                        "cost": round(res["cost"], 1), "flag": res["flag"]})
        recs = verdicts(res)
        for r in recs:
            rows.append({"book": bid, "page": page, **r, "flag": res["flag"]})
        if debug:
            debug_png(res["img"], res, out / bid / "debug" / f"{bid}_p{page:03d}.png")
        if sheets:
            sheet(res, res["img"], recs, mv, gv, out / bid / "sheets" / f"{bid}_p{page:03d}.png", f"{bid} p{page} ({main} / {margin})",
                  kinds=sheets)
    if write:
        write_run(out / bid, summary, rows, skipped)
    if skipped and not quiet:
        print(f"{bid}: skipped pages {[s['page'] for s in skipped[:5]]}{'…' if len(skipped) > 5 else ''} ({len(skipped)})",
              file=sys.stderr)
    return {"summary": summary, "rows": rows, "skipped": skipped}


def _tsv(vals) -> str:
    return "\t".join(str(v).replace("\t", " ").replace("\n", " ") for v in vals)


def write_table(path: Path, cols: list[str], rows: list[dict]) -> None:
    path.write_text("\n".join([_tsv(cols)] + [_tsv([r.get(c, "") for c in cols]) for r in rows]) + "\n", encoding="utf-8")


def write_run(d: Path, summary: list[dict], rows: list[dict], skipped: list[dict]) -> None:
    d.mkdir(parents=True, exist_ok=True)
    write_table(d / "summary.tsv", SUM_COLS, summary)
    write_table(d / "findings.tsv", ROW_COLS, rows)
    write_table(d / "skipped.tsv", SKIP_COLS, skipped)


def format_summary(bid: str, run: dict) -> str:
    rows, summ = run["rows"], run["summary"]
    cnt = {c: sum(1 for r in rows if r["class"] == c) for c in CLASSES + AGREE_SIGNS}
    flagged = sum(1 for s in summ if s["flag"])
    words = sum(s["words"] for s in summ)
    placed = sum(s["placed"] for s in summ)
    return (f"{bid}: {len(summ)} pages read, {len(run['skipped'])} skipped, {flagged} flagged align?; words {words}, not placed "
            f"{words - placed}; " + ", ".join(f"{c} {cnt[c]}" for c in CLASSES + AGREE_SIGNS))


# ---------------------------------------------------------------- several books, in parallel

def _job(args):
    bid, pages = args
    return bid, check_pages(bid, pages, quiet=True, write=False)


def run_books(bids: list[str], pages: list[int], out: Path = OUT, jobs: int = 1) -> dict[str, dict]:
    """Read `pages` of each book, `jobs` page slices at a time; write out/BOOK/{summary,findings,skipped}.tsv; return the runs."""
    runs: dict[str, dict] = {b: {"summary": [], "rows": [], "skipped": []} for b in bids}
    if jobs > 1:
        import multiprocessing as mp
        tasks = [(b, pages[i::jobs * 4]) for b in bids for i in range(jobs * 4) if pages[i::jobs * 4]]
        with mp.Pool(jobs) as pool:
            for bid, r in pool.imap_unordered(_job, tasks):
                for k in runs[bid]:
                    runs[bid][k] += r[k]
    else:
        for b in bids:
            runs[b] = check_pages(b, pages, quiet=True, write=False)
    for b, r in runs.items():
        for k in r:
            r[k].sort(key=lambda x: (x["page"], str(x.get("slots", "")), str(x.get("line", ""))))
        write_run(out / b, r["summary"], r["rows"], r["skipped"])
    return runs


# ---------------------------------------------------------------- the report

def read_tsv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        return []
    cols = lines[0].split("\t")
    return [dict(zip(cols, ln.split("\t"))) for ln in lines[1:] if ln]


def slots_of(engine: str) -> list[str]:
    return [e.split("=")[0] for e in engine.split(";") if e]


def reason_of(engine: str) -> str:
    """The cause part of one `slot=reason` entry of a record's `engine` field: `text`, `text[cat]` or `rule:cat`."""
    return engine.split("=", 1)[1] if "=" in engine else ""


def tally(rows: list[dict], summ: list[dict], skipped: list[dict], only_clean: bool = False, book: str = "") -> dict:
    """The figures of one book over `rows`: counts per class, the notes tested (plain, wine: the margin rāwī's own, and
    the labelled ones apart), precision and recall of the notes against the engine, and what was not read."""
    flagged = {int(s["page"]) for s in summ if s["flag"]}
    if only_clean:
        rows = [r for r in rows if int(r["page"]) not in flagged]
        summ = [s for s in summ if int(s["page"]) not in flagged]
    cnt = {c: 0 for c in CLASSES + AGREE_SIGNS}
    for r in rows:
        cnt[r["class"]] = cnt.get(r["class"], 0) + 1
    plain = [r for r in rows if r["class"] in ("agree", "note, engine same") and r["note_kind"] == "plain"]
    boxed = [r for r in rows if r["class"] in ("agree", "note, engine same") and r["note_kind"] == "boxed"]
    # a differing word is counted once, however many notes or neighbouring words name it
    covered_set = {(r["page"], e) for r in rows if r["class"] in ("agree", "dots, engine differs") for e in slots_of(r["engine"])}
    missed_set = {(r["page"], e) for r in rows if r["class"] in ("engine differs, no note", "not placed") for e in slots_of(r["engine"])}
    # a missed word whose cause the book itself gives (KNOWN_CAUSES) is counted apart: it is no finding
    by_cause = {(r["page"], e) for r in rows if r["class"] in ("engine differs, no note", "not placed") for e in r["engine"].split(";")
                if e and known_cause(book, e)}
    missed_slots = {(pg, e.split("=")[0]) for pg, e in by_cause}
    explained = missed_set & missed_slots
    covered, missed = len(covered_set - missed_set), len(missed_set - explained)
    pa = sum(1 for r in plain if r["class"] == "agree")
    written = {w: sum(1 for r in rows if r["class"] == "agree" and r.get("written") == w) for w in ("ok", "colour", "place")}
    return {"pages": len(summ), "skipped": len(skipped), "flagged": len(flagged), "words": sum(int(s["words"]) for s in summ),
            "unplaced": sum(int(s["words"]) - int(s["placed"]) for s in summ), "counts": cnt,
            "plain": (pa, len(plain)), "boxed": (sum(1 for r in boxed if r["class"] == "agree"), len(boxed)),
            "precision_plain": pa / len(plain) if plain else None,
            "recall": covered / (covered + missed) if covered + missed else None, "covered": covered, "missed": missed,
            "explained": len(explained),
            "written": written}


def _fmt(x) -> str:
    return "-" if x is None else f"{x:.3f}"


def report(out: Path = OUT, bids: list[str] | None = None) -> str:
    """report.md over the tsv files of a run: per book, what was read and not read, the classes, the precision of the plain
    notes (an unlabelled note stands where the engine's two ruwāt differ) and the recall of the differing words (a word
    where they differ has a note), over the clean pages and over all; the causes of `engine differs, no note`."""
    bids = bids or [b for b in margin_books() if (out / b / "summary.tsv").exists()]
    lines = ["# The margins against the engine", ""]
    for b in bids:
        d = out / b
        summ, rows, skipped = read_tsv(d / "summary.tsv"), read_tsv(d / "findings.tsv"), read_tsv(d / "skipped.tsv")
        main, margin = margin_books()[b]
        al, cl = tally(rows, summ, skipped, book=b), tally(rows, summ, skipped, only_clean=True, book=b)
        lines += [f"## {b}: {margin} in the margin of {main}", "",
                  f"Pages read {al['pages']}, skipped {al['skipped']}, flagged `align?` {al['flagged']}; words {al['words']}, "
                  f"given no box {al['unplaced']} (the print was not read there: not agreement).", "",
                  "| class | all pages | clean pages |", "|---|---|---|"]
        for c in CLASSES + AGREE_SIGNS:
            lines.append(f"| {c} | {al['counts'][c]} | {cl['counts'][c]} |")
        lines += ["", "| figure | all pages | clean pages |", "|---|---|---|",
                  f"| plain notes at a differing word (precision of the unlabelled notes) | {al['plain'][0]} / {al['plain'][1]} = "
                  f"{_fmt(al['precision_plain'])} | {cl['plain'][0]} / {cl['plain'][1]} = {_fmt(cl['precision_plain'])} |",
                  f"| labelled notes at a differing word | {al['boxed'][0]} / {al['boxed'][1]} | {cl['boxed'][0]} / {cl['boxed'][1]} |",
                  f"| differing words with a note (recall), not counting the {al['explained']} the book says it leaves out | "
                  f"{al['covered']} / {al['covered'] + al['missed']} = {_fmt(al['recall'])} | "
                  f"{cl['covered']} / {cl['covered'] + cl['missed']} = {_fmt(cl['recall'])} (not counting {cl['explained']}) |",
                  f"| what an `agree` note writes: ok / colour / place | {al['written']['ok']} / {al['written']['colour']} / "
                  f"{al['written']['place']} | {cl['written']['ok']} / {cl['written']['colour']} / {cl['written']['place']} |", ""]
        why: dict[str, int] = {}
        for r in rows:
            if r["class"] == "engine differs, no note":
                for e in r["engine"].split(";"):
                    if e:
                        k = reason_of(e) + (" (the book says it leaves these out)" if known_cause(b, e) else "")
                        why[k] = why.get(k, 0) + 1
        if why:
            lines += ["`engine differs, no note` by what differs in the engine:", ""]
            lines += [f"- {k}: {n}" for k, n in sorted(why.items(), key=lambda kv: -kv[1])[:20]]
            lines.append("")
        for (kb, cat), where in KNOWN_CAUSES.items():
            if kb == b:
                lines += [f"Known cause, {cat}: {where}.", ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="one book, some pages")
    c.add_argument("book")
    c.add_argument("pages")
    c.add_argument("--out", type=Path, default=OUT)
    c.add_argument("--debug", action="store_true", help="write DIR/BOOK/debug/BOOK_pNNN.png: the page with what was found drawn on")
    c.add_argument("--sheets", nargs="*", metavar="CLASS", help="write a sheet per page for these classes "
                   f"(default none; one of: {', '.join(CLASSES + AGREE_SIGNS)})")
    r = sub.add_parser("run", help="several books over a page range, in parallel")
    r.add_argument("books", nargs="+")
    r.add_argument("--pages", required=True)
    r.add_argument("--jobs", type=int, default=2)
    r.add_argument("--out", type=Path, default=OUT)
    q = sub.add_parser("report", help="report.md over the tsv files of a run")
    q.add_argument("--out", type=Path, default=OUT)
    q.add_argument("books", nargs="*")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "report":
            text = report(args.out, args.books or None)
            (args.out / "report.md").write_text(text + "\n", encoding="utf-8")
            print(text)
            return 0
        if args.cmd == "run":
            runs = run_books(args.books, pc.parse_pages(args.pages), out=args.out, jobs=args.jobs)
            for b, run in runs.items():
                print(format_summary(b, run))
            return 0
        run = check_pages(args.book, pc.parse_pages(args.pages), out=args.out, sheets=tuple(args.sheets) if args.sheets else None,
                          debug=args.debug)
        print(format_summary(args.book, run))
        return 0
    except pc.Missing as e:
        print(f"print_margin: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
