"""The printed muṣḥaf's page beside our rendered page: the by-eye check for rendering.

    ../mushaf/.venv/bin/python -I tools/print_sheet.py RAWI PAGE [PAGE ...]   (from the repo root)
        → build/print_sheets/{rawi}_pNNN.png: the print's page (left) beside ours (right), one PNG per page
    ... --suffix before          → {rawi}_pNNN_before.png (keep a sheet from before a change)
    ... --render-arg=--no-marks  → passes an argument through to `npm run render` (repeatable)
    ... --book kisai_2           → another book for the rāwī (al-Kisāʾī has two: the ijmālī and tafṣīlī madhhab)
    ../mushaf/.venv/bin/python -I tools/print_sheet.py --key QARI   → build/print_sheets/key/{book}_NNN.png: the pages
        after 604 (the colour key and the summary of the qāriʾ's uṣūl); QARI is a book id or a rāwī id
    ../mushaf/.venv/bin/python -I tools/print_sheet.py --offsets    → build/print_sheets/offsets.png: the printed page
        number at the foot of muṣḥaf pages 1, 302 and 604 of every book, to check the offsets by eye

The books are Eisa's PDFs in books/ (gitignored, image-only). tools/print_books.json maps each to its file, its page
offset and whose text its main lines follow; a rāwī whose differences stand in the margin (Qunbul, Rawḥ, …) is shown
the same print page, labelled so. Ours is `npm run render -- --rawi R --page N --png` (justified, marks on) from
build/page/madinah15/{rawi}_pNNN.json; a missing view is exported first with `render.page` (default reading).
Needs pymupdf (the ../mushaf venv) and Node for web/.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "tools/print_books.json"
BOOKS = ROOT / "books"
OUT = ROOT / "build/print_sheets"
VIEWS = ROOT / "build/page/madinah15"
VENV_PY = ROOT.parent / "mushaf/.venv/bin/python"
H = 1600  # sheet height, px; both pages are scaled to it


class Missing(Exception):
    """An input the sheet needs is absent: printed as one line, no traceback."""


def load_map(path=MAP):
    return json.loads(path.read_text(encoding="utf-8"))


def books_for(rawi, books):
    """[(book id, role)] for a rāwī: 'main' first, then 'margin', then 'qiraah' (a book naming no main rāwī)."""
    out = []
    for role in ("main", "margin", "qiraah"):
        for bid, b in books.items():
            if role == "main" and b.get("main") == rawi:
                out.append((bid, role))
            elif role == "margin" and rawi in b.get("margin", []):
                out.append((bid, role))
            elif role == "qiraah" and rawi in b.get("ruwat", []):
                out.append((bid, role))
    return out


def book_of(arg, books):
    """A book id, or the first book of a rāwī id."""
    if arg in books:
        return arg
    found = books_for(arg, books)
    if not found:
        raise Missing(f"no book for {arg!r} in {MAP.relative_to(ROOT)} (books: {', '.join(books)})")
    return found[0][0]


def pdf_page(book, page, last_page=604):
    """The 0-based PDF page index of muṣḥaf page `page` (1..last_page)."""
    if not 1 <= page <= last_page:
        raise Missing(f"page {page} is outside 1-{last_page}")
    return page + book["offset"] - 1


def open_pdf(book, books_dir=BOOKS):
    path = books_dir / book["file"]
    if not path.exists():
        raise Missing(f"missing {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}: "
                      f"put Eisa's PDF there (books/ is gitignored)")
    import pymupdf
    return pymupdf.open(path)


def print_png(book, page, out, height=H):
    import pymupdf
    doc = open_pdf(book)
    p = doc[pdf_page(book, page)]
    p.get_pixmap(matrix=pymupdf.Matrix(height / p.rect.height, height / p.rect.height)).save(out)


def ensure_view(rawi, page):
    view = VIEWS / f"{rawi}_p{page:03d}.json"
    if view.exists():
        return
    py = VENV_PY if VENV_PY.exists() else Path(sys.executable)
    env = dict(os.environ, PYTHONPATH=f"{ROOT}:{ROOT.parent / 'mushaf'}")
    print(f"exporting {view.relative_to(ROOT)}", flush=True)
    r = subprocess.run([str(py), "-m", "render.page", "--pages", f"{page}-{page}", "--ruwat", rawi],
                       cwd=ROOT, env=env, capture_output=True, text=True)
    if r.returncode or not view.exists():
        raise Missing(f"could not export {view.relative_to(ROOT)}:\n{r.stdout[-800:]}{r.stderr[-800:]}")


def render_png(rawi, page, svg, extra=()):
    ensure_view(rawi, page)
    cmd = ["node", "scripts/render.ts", "--rawi", rawi, "--page", str(page), "--out", str(svg), "--png", *extra]
    r = subprocess.run(cmd, cwd=ROOT / "web", capture_output=True, text=True)
    png = svg.with_suffix(".png")
    if r.returncode or not png.exists():
        raise Missing(f"render failed ({' '.join(cmd)}):\n{r.stdout[-800:]}{r.stderr[-800:]}")
    return png


def side_by_side(left, right, out, labels, height=H):
    """Two PNGs scaled to one height, left and right, with a label line over each."""
    import pymupdf
    pix = [pymupdf.Pixmap(str(p)) for p in (left, right)]
    widths = [px.width * height / px.height for px in pix]
    gap, top = 24, 40
    W, Hh = sum(widths) + 3 * gap, height + top + gap
    doc = pymupdf.open()
    pg = doc.new_page(width=W, height=Hh)
    pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
    x = gap
    for px, w, path, label in zip(pix, widths, (left, right), labels):
        pg.insert_image(pymupdf.Rect(x, top, x + w, top + height), filename=str(path))
        pg.insert_text((x, top - 12), label, fontsize=18, fontname="helv")
        x += w + gap
    pg.get_pixmap(matrix=pymupdf.Matrix(1, 1)).save(out)


def sheet(rawi, page, data, book_id=None, suffix="", extra=()):
    books = data["books"]
    found = books_for(rawi, books)
    if book_id:
        if book_id not in books:
            raise Missing(f"no book {book_id!r} in {MAP.relative_to(ROOT)}")
        role = next((r for b, r in found if b == book_id), "other")
    elif found:
        book_id, role = found[0]
    else:
        raise Missing(f"no printed book for rāwī {rawi!r} in {MAP.relative_to(ROOT)}")
    book = books[book_id]
    tmp = OUT / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    tag = f"_{suffix}" if suffix else ""
    left = tmp / f"print_{book_id}_p{page:03d}.png"
    print_png(book, page, left)
    right = render_png(rawi, page, tmp / f"ours_{rawi}_p{page:03d}{tag}.svg", extra)
    main = book.get("main") or "/".join(book.get("ruwat", []))
    how = {"main": "main text", "margin": f"margin only; main text {main}",
           "qiraah": f"main text, the qiraah of {main}"}.get(role, f"main text {main}")
    out = OUT / f"{rawi}_p{page:03d}{tag}.png"
    side_by_side(left, right, out, [f"print: {book['file']} pdf p{pdf_page(book, page) + 1} ({how})",
                                    f"ours: {rawi} p{page}" + (f" ({suffix})" if suffix else "")
                                    + (f" {' '.join(extra)}" if extra else "")])
    return out


def key_pages(arg, data):
    import pymupdf
    books = data["books"]
    bid = book_of(arg, books)
    book = books[bid]
    doc = open_pdf(book)
    first = pdf_page(book, data["last_page"]) + 1
    out = OUT / "key"
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for i in range(first, len(doc)):
        p = doc[i]
        path = out / f"{bid}_{i + 1:03d}.png"
        p.get_pixmap(matrix=pymupdf.Matrix(H / p.rect.height, H / p.rect.height)).save(path)
        paths.append(path)
    return paths


def offsets_sheet(data, pages=(1, 302, 604)):
    """Each book's footer strip (the printed page number) at `pages`, one row per book, labelled."""
    import pymupdf
    books = data["books"]
    rows = []
    for bid, b in books.items():
        try:
            doc = open_pdf(b)
        except Missing as e:
            print(e)
            continue
        strips = []
        for n in pages:
            p = doc[pdf_page(b, n)]
            r = p.rect
            clip = pymupdf.Rect(r.width * 0.29, r.height * 0.957, r.width * 0.72, r.height)
            strips.append(p.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=clip))
        rows.append((bid, strips))
    if not rows:
        raise Missing("no book PDF found under books/")
    sw, sh = rows[0][1][0].width, rows[0][1][0].height
    lab, gap = 160, 8
    doc = pymupdf.open()
    pg = doc.new_page(width=lab + len(pages) * (sw + gap), height=(sh + gap) * len(rows) + 30)
    pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
    for k, n in enumerate(pages):
        pg.insert_text((lab + k * (sw + gap) + 4, 20), f"expected {n}", fontsize=14, fontname="helv")
    for j, (bid, strips) in enumerate(rows):
        y = 30 + j * (sh + gap)
        pg.insert_text((4, y + sh / 2), bid, fontsize=14, fontname="helv")
        for k, px in enumerate(strips):
            x = lab + k * (sw + gap)
            pg.insert_image(pymupdf.Rect(x, y, x + px.width, y + px.height), pixmap=px)
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / "offsets.png"
    pg.get_pixmap().save(out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rawi", nargs="?")
    ap.add_argument("pages", nargs="*", type=int)
    ap.add_argument("--key", metavar="QARI", help="dump the pages after 604 of this book (book or rāwī id)")
    ap.add_argument("--offsets", action="store_true", help="the footer page numbers at pages 1, 302, 604 of every book")
    ap.add_argument("--book", help="book id from tools/print_books.json (default: the rāwī's main-text book)")
    ap.add_argument("--suffix", default="", help="added to the output name, e.g. before / after")
    ap.add_argument("--render-arg", action="append", default=[], help="passed to npm run render (repeatable)")
    a = ap.parse_args(argv)
    try:
        import pymupdf  # noqa: F401
    except ImportError:
        print(f"needs pymupdf: run it as {VENV_PY} -I tools/print_sheet.py ...", file=sys.stderr)
        return 2
    data = load_map()
    try:
        if a.offsets:
            print(offsets_sheet(data))
        elif a.key:
            for p in key_pages(a.key, data):
                print(p)
        elif a.rawi and a.pages:
            for n in a.pages:
                print(sheet(a.rawi, n, data, a.book, a.suffix, a.render_arg))
        else:
            ap.error("give RAWI PAGE [PAGE ...], --key QARI or --offsets")
    except Missing as e:
        print(f"print_sheet: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
