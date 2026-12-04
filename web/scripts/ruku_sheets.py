"""Side-by-side sheets for the rukūʿ marks: our page's line (marks on, with its outer margin) beside the scan's line for
the same rukūʿ (the 13-line Indo-Pak print). Everything written goes under build/ruku_draw/sheet/ (scan crops stay in
build/, never committed).

    ../mushaf/.venv/bin/python -I web/scripts/ruku_sheets.py      (from the repo root; needs pymupdf and pdftoppm)

Places come from data/layout/ruku_indopak13.json (the scan page and line) and the exported page views (our page and
line); the scan's line slots from pipeline/work/ruku13/read/pNNN_lines.json (render.ruku's extraction).
"""
import html
import json
import subprocess
import sys
from pathlib import Path

import pymupdf

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "build" / "ruku_draw" / "sheet"
PDF = REPO / "sources" / "indopak13" / "complete_quran_13line.pdf"
VIEWS = REPO / "build" / "page" / "madinah15"
TOP, LH, ZOOM = 60, None, 1.5   # madinaGeometry(1040): top 60 px; the line height is read from the render

# (rāwī, rukūʿ end word): 2:46 (rukūʿ 5 of al-Baqarah), al-Fātiḥah, juzʾ 30 (three on one page), Āl ʿImrān 3:54
CASES = [("hafs", "2:46:8"), ("warsh", "2:46:8"), ("hafs", "1:7:9"), ("warsh", "1:7:9"), ("hafs", "3:54:6"),
         ("warsh", "3:54:6"), ("hafs", "112:4:5"), ("hafs", "113:5:5"), ("hafs", "114:6:3"), ("susi", "114:6:3")]


def run(*a):
    subprocess.run(a, check=True, cwd=REPO, capture_output=True)


def our_page(rawi: str, slot: str) -> tuple[int, int]:
    """(page, line n) of the word in the exported views."""
    for f in sorted(VIEWS.glob(f"{rawi}_p*.json")):
        v = json.loads(f.read_text(encoding="utf-8"))
        if slot in (v.get("ruku") or {}).get("marks", {}):
            for li, ln in enumerate(v["lines"]):
                if any(it.get("slot") == slot for it in ln.get("items", [])):
                    return v["page"], li
    raise SystemExit(f"{rawi} {slot}: not in the exported views")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = {r["word"]: r for r in json.loads((REPO / "data/layout/ruku_indopak13.json").read_text(encoding="utf-8"))["ruku"]}
    rows = []
    for rawi, slot in CASES:
        r = data[slot]
        page, li = our_page(rawi, slot)
        svg = OUT / f"{rawi}_p{page:03}.svg"
        if not svg.exists():
            run("node", "web/scripts/render.ts", "--rawi", rawi, "--page", str(page), "--ruku", "--out", str(svg))
        doc = pymupdf.open(svg)
        pg = doc[0]
        # the line box from the SVG's own size: 15 lines of LH from TOP (pages 1-2: 8 lines, the same pitch)
        lh = 148.98643499466544
        clip = pymupdf.Rect(0, TOP + li * lh - lh * 0.15, pg.rect.width, TOP + (li + 1) * lh + lh * 0.15)
        ours = OUT / f"ours_{rawi}_{slot.replace(':', '-')}.png"
        pg.get_pixmap(matrix=pymupdf.Matrix(ZOOM, ZOOM), clip=clip).save(ours)
        # the scan's line slot (300 dpi), the whole width, a little above and below
        lj = json.loads((REPO / f"pipeline/work/ruku13/read/p{r['page']:03}_lines.json").read_text())
        g = lj["geometry"]
        h = (g["text_bottom"] - g["text_top"]) / 13
        y0 = int(g["text_top"] + (r["line"] - 1) * h - h * 0.25)
        full = OUT / f"scan_p{r['page']:03}.png"
        if not full.exists():
            run("pdftoppm", "-f", str(r["page"]), "-l", str(r["page"]), "-r", "300", "-png", "-singlefile", str(PDF),
                str(full.with_suffix("")))
        scan = OUT / f"scan_{slot.replace(':', '-')}.png"
        sp = pymupdf.Pixmap(str(full))
        d = pymupdf.open()
        p2 = d.new_page(width=sp.width, height=sp.height)
        p2.insert_image(p2.rect, pixmap=sp)
        p2.get_pixmap(clip=pymupdf.Rect(0, y0, sp.width, y0 + h * 1.5), matrix=pymupdf.Matrix(0.6, 0.6)).save(scan)
        rows.append((rawi, slot, r, page, li + 1, ours.name, scan.name))
    body = "".join(
        f"<section><h2>{html.escape(rawi)} · rukūʿ ending {html.escape(r['end'])} ({html.escape(slot)}): "
        f"{r['in_surah']} in the sūrah, {r['ayat']} āyāt, in the juzʾ {r['in_juz'] if r['in_juz'] is not None else '(none printed)'}</h2>"
        f"<div class=row><figure><img src='{o}'><figcaption>ours: page {p}, line {n} (marks on)</figcaption></figure>"
        f"<figure><img src='{s}'><figcaption>scan: page {r['page']}, line {r['line']}</figcaption></figure></div></section>"
        for rawi, slot, r, p, n, o, s in rows)
    (OUT / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><title>Rukūʿ marks: ours beside the scan</title><style>body{font:14px system-ui;"
        "margin:24px;background:#f4f2ee}section{background:#fff;padding:12px 16px;margin:0 0 16px;border-radius:6px}"
        "h2{font-size:14px;font-weight:500;margin:0 0 8px}.row{display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap}"
        "figure{margin:0}img{max-width:780px;border:1px solid #ddd;display:block}figcaption{color:#777;font-size:12px}</style>"
        "<h1 style='font-size:18px'>Rukūʿ marks: our page beside the 13-line Indo-Pak scan</h1>"
        "<p>The arrangement is the print's (small ع over the āyah end; in the outer margin the number in the sūrah, the ع "
        "with its āyāt in the bowl, the number in the juzʾ); the lettering is our font's. Scan crops are local only.</p>"
        + body, encoding="utf-8")
    print(OUT / "index.html", len(rows), "rows")


if __name__ == "__main__":
    sys.exit(main())
