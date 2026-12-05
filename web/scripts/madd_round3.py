"""Round 3 of the maddah's second form (src/madd_shapes.ts), the sheets for Eisa: build/print_sheets/madd/round3_*.png.

    ../mushaf/.venv/bin/python -I web/scripts/madd_round3.py [--forms lined,twin,...] [--best lined,twin,wajib] [--quick]
        (from the repo root)

  round3_candidates.png      the print's line (the Warsh book, p. 3 line 10) and its key's one madd sign; then per
                             candidate (doubled and tick first, the references): what it derives from and where that
                             is printed, its count over the Warsh corpus, the font's maddah and the shape large, and
                             line 10 at reading size
  round3_candidates_375.png  the same lines at phone width (375 CSS px at 2x), each with a close-up at 2x
  round3_warsh_p003.png      the print's page beside the page in the best three (--best)

The renders are web/scripts/madd_sheet.ts's (--shapes and --spec, into build/print_sheets/madd/raw3/); the choice is
Eisa's link (HASH). The counts are read from build/madd/corpus_round3/clearance_warsh.json (made by
`node scripts/madd_sheet.ts --corpus warsh --hash HASH --forms ... --out ../build/madd/corpus_round3`, one run per form
is fine: the files are merged from corpus_round3/*/clearance_warsh.json too). The print is books/ (gitignored,
image-only; tools/print_books.json). A precedent not in books/ is named and linked under its candidate, not shown.
--quick: the large shapes and the strips only, to build/print_sheets/madd/raw3/quick.png. Needs pymupdf and Node.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build/print_sheets/madd"
RAW = OUT / "raw3"
CORPUS = ROOT / "build/madd/corpus_round3"
HASH = "#r=warsh&p=3&c=badal.tawassut,hamzatayn.ibdal,imala_ya.taqlil,madd_arid.ishba"
RAWI, PAGE, LINE = "warsh", 3, 10
REFS = ["double", "tick"]
# what each derives from, and the precedent (ASCII: the sheet's labels are set in Helvetica)
FROM = {
    "double": ("reference (round 1): the font's maddah twice, the second 50 units above. Eisa: the clearest, the ugliest.", ""),
    "tick": ("reference (round 1): the font's maddah and a short stroke over its middle. Risks reading as a sign of its own.", ""),
    "lined": ("the font's maddah kept whole, a hairline riding its back from the foot over the head to short of the tip, a narrow white gap between.",
              "Printed: the Tunis Qalun mushaf's sign for its madd lazim (three alifs) beside the plain maddah for the muttasil "
              "(tawassut); encoded as U+089E ARABIC DOUBLED MADDA. Its own end notes are reproduced in unicode.org/L2/L2019/"
              "19306-quranic-additions.pdf pp. 17-18 (not in books/). There the line is thinner and the gap narrower; both "
              "opened here so they survive at phone width."),
    "twin": ("the font's maddah kept whole and a smaller, lighter copy (0.8 wide, 0.62 high) nested over its back: the doubled "
             "maddah made light, between 'double' and 'lined'.",
             "No print of its own: it is U+089E's idea (a second, lighter line over the maddah) drawn as a second maddah."),
    "wajib": ("the font's maddah heavier (1.12 wide, its stroke 1.45 thick) and its foot drawn down and out into a barb.",
              "Printed: the Indonesian standard mushaf (MSI) gives madd wajib a heavier sign with a hooked foot and madd jaiz the "
              "plain one (Madzkur, Suhuf 7:1, 2014, p. 17: jurnalsuhuf.kemenag.go.id/suhuf/article/download/20/20); encoded as "
              "U+089C ARABIC MADDA WAAJIB (chart unicode.org/charts/PDF/U0870.pdf; drawn so in Lateef and Noto Naskh)."),
    "hollow": ("the font's maddah larger (1.15 wide, 1.5 high) drawn in outline, the thin foot and tip filled.",
               "Printed (some Indo-Pak tajwid editions): an outlined madda for madd lazim beside the solid one, proposed as "
               "ARABIC OUTLINED MADDA WAAJIB in unicode.org/L2/L2026/26125-arabic-indo-pak-mushafs.pdf sec. 2.7 fig. 7 "
               "(not encoded; the proposal says regular Indo-Pak mushafs do not use it)."),
    "deep": ("the font's outline warped: the head lifted 34, the tip 80 (eased in, so the climb keeps the font's curve), the "
             "dip where it was, 1.12 wide. The same stroke, a deeper wave.",
             "No print found draws a longer madd with a deeper wave (our own)."),
    "long": ("the font's maddah drawn out: its heel and tip as cut, the level run 1.5 times as long.",
             "No print found widens the sign for a longer madd (our own). The sign is named a 'matta', a drawn line, in the "
             "Maghribi dabt (as reported at mtafsir.net, thread 80045)."),
    "word": ("the word madd (mim, dal) in the font's own letters at the maddah's width.",
             "The Maghribi dabt's account of the sign is the word madd with its letters worn down (reported at mtafsir.net, "
             "thread 80045, citing al-Marghani); a Turkish print writes the small word under a word (U+10EFF ARABIC SMALL "
             "LOW WORD MADDA, unicode.org/L2/L2021/21133-quranic-marks.pdf). Reads as a word, not a sign."),
}


def run(*cmd: str) -> str:
    r = subprocess.run(cmd, cwd=ROOT / "web", capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"{' '.join(cmd)}\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
    return r.stdout


def renders(forms: list[str]) -> dict:
    RAW.mkdir(parents=True, exist_ok=True)
    run("node", "scripts/madd_sheet.ts", "--shapes", "--out", str(RAW), "--forms", ",".join(forms))
    spec = [{"name": "p_live", "rawi": RAWI, "page": PAGE, "hash": HASH, "form": None},
            {"name": "p375_live", "rawi": RAWI, "page": PAGE, "hash": HASH, "form": None, "width": 375}]
    for f in forms:
        spec.append({"name": f"p_{f}", "rawi": RAWI, "page": PAGE, "hash": HASH, "form": f})
        spec.append({"name": f"p375_{f}", "rawi": RAWI, "page": PAGE, "hash": HASH, "form": f, "width": 375})
    (RAW / "spec.json").write_text(json.dumps(spec))
    run("node", "scripts/madd_sheet.ts", "--spec", str(RAW / "spec.json"), "--out", str(RAW))
    return json.loads((RAW / "report.json").read_text())


def line_clip(rep: dict, name: str, x0: float = 0.0, x1: float = 1.0) -> pymupdf.IRect:
    """Line 10's band of a page render, px of its PNG: from the line above's descenders' room to its own."""
    r = rep[name]
    ln = next(l for l in r["lines"] if l["n"] == LINE)
    lh = r["lineHeight"]
    pix = pymupdf.Pixmap(str(RAW / f"{name}.png"))
    return pymupdf.IRect(int(pix.width * x0), int(ln["y"] - 0.78 * lh), int(pix.width * x1), int(ln["y"] + 0.42 * lh))


def book_page(index_from_page: int) -> pymupdf.Page:
    b = json.loads((ROOT / "tools/print_books.json").read_text())["books"][RAWI]
    return pymupdf.open(ROOT / "books" / b["file"])[index_from_page + b["offset"] - 1]


def print_line(dpi: int = 220) -> pymupdf.Pixmap:
    """The print's line 10 of page 3 (the Warsh book): its place read from the page image (the 15 lines' pitch)."""
    pg = book_page(PAGE)
    r = pg.rect
    return pg.get_pixmap(dpi=dpi, clip=pymupdf.Rect(r.width * 0.025, r.height * 0.602, r.width * 0.80, r.height * 0.655))


def print_key(dpi: int = 200) -> pymupdf.Pixmap:
    """The Warsh book's key of dabt signs (mushaf p. 609, PDF p. 613), its first row: one sign for every added madd."""
    pg = book_page(609)
    r = pg.rect
    return pg.get_pixmap(dpi=dpi, clip=pymupdf.Rect(r.width * 0.04, r.height * 0.083, r.width * 0.80, r.height * 0.122))


def print_page(height: int) -> pymupdf.Pixmap:
    pg = book_page(PAGE)
    k = height / pg.rect.height
    return pg.get_pixmap(matrix=pymupdf.Matrix(k, k))


class Sheet:
    """Rows of images and text, top to bottom, on a white page as wide as the widest row."""

    def __init__(self, width: int):
        self.w, self.y, self.ops = width, 20, []

    def text(self, s: str, size: float = 15, x: float = 24, gap: float = 8, colour=(0, 0, 0)):
        self.y += size
        self.ops.append(("t", x, self.y, s, size, colour))
        self.y += gap

    def para(self, s: str, wrap: int, size: float = 12, colour=(0.25, 0.25, 0.25)):
        for part in _wrap(s, wrap):
            self.text(part, size=size, gap=2, colour=colour)

    def image(self, pix: pymupdf.Pixmap, x: float = 24, scale: float = 1.0, advance: bool = True, clip=None):
        if clip is not None:
            pix = _crop(pix, clip)
        w, h = pix.width * scale, pix.height * scale
        self.ops.append(("i", x, self.y, w, h, pix))
        self.w = max(self.w, int(x + w + 24))
        if advance:
            self.y += h + 6
        return w, h

    def save(self, path: Path):
        doc = pymupdf.open()
        pg = doc.new_page(width=self.w, height=self.y + 20)
        pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
        for op in self.ops:
            if op[0] == "t":
                pg.insert_text((op[1], op[2]), op[3], fontsize=op[4], fontname="helv", color=op[5])
            else:
                pg.insert_image(pymupdf.Rect(op[1], op[2], op[1] + op[3], op[2] + op[4]), pixmap=op[5])
        pg.get_pixmap(matrix=pymupdf.Matrix(1, 1)).save(path)
        print(path)


def _crop(pix: pymupdf.Pixmap, clip: pymupdf.IRect) -> pymupdf.Pixmap:
    clip = clip & pix.irect
    out = pymupdf.Pixmap(pix.colorspace, pymupdf.IRect(0, 0, clip.width, clip.height), pix.alpha)
    out.set_origin(clip.x0, clip.y0)
    out.copy(pix, clip)
    out.set_origin(0, 0)
    return out


def _wrap(s: str, n: int) -> list[str]:
    out, cur = [], ""
    for w in s.split():
        if len(cur) + len(w) + 1 > n:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return [*out, cur] if cur else out


def count(rep: dict, name: str) -> str:
    c = rep[name]["clear"]["formB"]
    return f"p. 3: {c['within']} of {c['n']} near (within 40 units of another glyph), {c['touching']} touching"


def corpus_counts() -> dict:
    """{form: text} from build/madd/corpus_round3/clearance_warsh.json and corpus_round3/*/clearance_warsh.json."""
    tot: dict = {}
    for f in [CORPUS / "clearance_warsh.json", *sorted(CORPUS.glob("*/clearance_warsh.json"))]:
        if f.exists():
            tot.update(json.loads(f.read_text()))
    out = {}
    for k, v in tot.items():
        there = f"; the font's maddah in the same places: {v['thereWithin']} near / {v['thereTouching']} touching" if k != "double" else ""
        out[k] = f"Warsh pp. 1-267 (Eisa's link): {v['within']} near / {v['touching']} touching of {v['signs']} signs, closest {v['min']:.0f} units{there}"
    return out


def shape_pair(sh: Sheet, f: str, scale: float, x: float = 24) -> float:
    """The font's maddah and the shape, large, side by side from x; returns the width used."""
    w0 = 0.0
    for g in ["font", f]:
        pix = pymupdf.Pixmap(str(RAW / f"shape_{g}.png"))
        w, h = sh.image(pix, x=x + w0, scale=scale, advance=False)
        sh.ops.append(("t", x + w0 + 6, sh.y + h - 4, "font (A)" if g == "font" else f, 11, (0.4, 0.4, 0.4)))
        w0 += w
    return w0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forms", default="lined,twin,wajib,hollow,deep,long,word")
    ap.add_argument("--best", default="lined,twin,wajib")
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    forms = a.forms.split(",")
    every = [*REFS, *forms]
    rep = renders(every)
    corpus = corpus_counts()

    if a.quick:
        sh = Sheet(900)
        for f in every:
            sh.text(f + "  |  " + count(rep, f"p_{f}"), size=12, gap=2)
            y0 = sh.y
            shape_pair(sh, f, 0.3)
            sh.y = y0 + 110
            sh.image(pymupdf.Pixmap(str(RAW / f"p_{f}.png")), clip=line_clip(rep, f"p_{f}"), scale=0.62)
            sh.image(pymupdf.Pixmap(str(RAW / f"p375_{f}.png")), clip=line_clip(rep, f"p375_{f}"))
        sh.save(RAW / "quick.png")
        return

    # --- the candidates at reading size
    S = 0.42  # the large shapes (1 font unit = 0.75 px x S)
    sh = Sheet(2100)
    sh.text("Round 3: the maddah's second form (form B, a tul). Warsh p. 3 line 10, Eisa's link: badal tawassut = form A (the font's "
            "maddah), munfasil / muttasil ishba = form B (here on kama x2, qaluu, as-sufahaa).", size=18)
    sh.text("What the print does: one maddah for every length (the Warsh book, p. 3 line 10; the badal's in green). Its key (p. 609, first "
            "row, 'al-madd al-zaid') gives one sign for every added madd; none of the twelve books in books/ draws a length by the shape.", size=13)
    sh.image(print_line(), scale=0.9)
    sh.image(print_key(), scale=0.9)
    sh.y += 6
    sh.text("Line 10 as live today (bars; the text's own maddahs)", size=13)
    sh.image(pymupdf.Pixmap(str(RAW / "p_live.png")), clip=line_clip(rep, "p_live"))
    sh.text("Per candidate: what it is, where it comes from (printed, or our own), its count over the corpus; the font's maddah and the "
            "shape large (left), line 10 at reading size (the page at 1.5x of 1040 px; right).", size=13)
    sh.y += 6
    for f in every:
        sh.text(f, size=17, gap=3)
        what, prec = FROM[f]
        sh.para(what, 240, colour=(0, 0, 0))
        if prec:
            sh.para(prec, 240)
        sh.para((corpus.get(f, "corpus: not counted")) + "; " + count(rep, f"p_{f}"), 240)
        y0 = sh.y + 4
        sh.y = y0
        wpair = shape_pair(sh, f, S)
        sh.y = y0
        _, h = sh.image(pymupdf.Pixmap(str(RAW / f"p_{f}.png")), x=24 + wpair + 10, clip=line_clip(rep, f"p_{f}"), advance=False)
        sh.y = y0 + max(h, 480 * 0.75 * S) + 18
    sh.save(OUT / "round3_candidates.png")

    # --- at phone width
    sh = Sheet(1200)
    sh.text("Round 3 at phone width: line 10 at 375 CSS px, 2x (the image's own pixels), and its right part again at 2x of that (close-up).", size=15)
    sh.text("Form A (the font's maddah) is on the first word (right); form B on kama (2nd and 6th words), qaluu, as-sufahaa.", size=13)
    for f in ["live", *every]:
        sh.text(f if f != "live" else "live today (the text's own maddahs, bars)", size=15, gap=3)
        if f != "live":
            sh.para(corpus.get(f, ""), 150)
        y0 = sh.y
        name = f"p375_{f}"
        w, h = sh.image(pymupdf.Pixmap(str(RAW / f"{name}.png")), clip=line_clip(rep, name), advance=False)
        zoom = _crop(pymupdf.Pixmap(str(RAW / f"{name}.png")), line_clip(rep, name, 0.62, 1.0))
        sh.image(zoom, x=24 + w + 16, scale=1.4, advance=False)
        sh.y = y0 + max(h, zoom.height * 1.4) + 14
    sh.save(OUT / "round3_candidates_375.png")

    # --- the page, in the best three
    best = a.best.split(",")
    H = 1900
    sh = Sheet(1000)
    sh.text(f"Warsh p. 3, Eisa's link (badal tawassut, hamzatayn ibdal, imala_ya taqlil, madd_arid ishba): the print, then the page in {', '.join(best)}. "
            "Length by the sign: qasr none, tawassut the maddah, tul the second form; the madd kinds' bars off.", size=17)
    y0, x = sh.y + 22, 24
    pp = print_page(H)
    for label, pix in [("print (the Warsh book) p. 3", pp), *[(f"{f}: {count(rep, f'p_{f}')}", pymupdf.Pixmap(str(RAW / f"p_{f}.png"))) for f in best]]:
        k = H / pix.height
        sh.ops.append(("t", x, y0 - 8, label, 13, (0, 0, 0)))
        sh.y = y0
        w, _ = sh.image(pix, x=x, scale=k, advance=False)
        x += w + 24
    sh.y = y0 + H + 6
    sh.save(OUT / "round3_warsh_p003.png")


if __name__ == "__main__":
    main()
