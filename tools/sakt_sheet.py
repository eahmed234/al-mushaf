"""Abū Jaʿfar's sakt sign on the openings, by eye: for each distinct opening shape, the print's word (above) and ours (below),
cut from the same place of the same line and shown large, on one sheet.

    ../mushaf/.venv/bin/python -I tools/sakt_sheet.py [--rawi ibn_wardan] [--tight UNITS] [--out build/print_sheets/sakt_openings.png]

Ours: web/scripts/sakt_crop.ts (the page laid out as the site draws it, justified; --tight narrows every line's width by
UNITS to check the signs hold on a tight line). The print: the Abū Jaʿfar book in books/ (gitignored), muṣḥaf page n =
PDF page n + 4; its text block is x 37-556 at 100 dpi, line n's baseline at 68.5 + 56.5 (n - 1) (pages 1-2: line 3's at 339, 59 apart,
the line's ends from its ink), read from the page images, then the baseline found on the page (the densest row of
black and blue ink under the word near there); the crop is widened by 15% each side (the print's word is
wider than ours). Needs pymupdf and Node.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OPENINGS = [  # (slot, page, shape) — one of each distinct opening; 12:1 for a pause sign after the last letter
    ("2:1:1", 2, "alif lam mim"), ("7:1:1", 151, "alif lam mim sad"), ("10:1:1", 208, "alif lam ra"),
    ("12:1:1", 235, "alif lam ra + pause"), ("13:1:1", 249, "alif lam mim ra"), ("19:1:1", 305, "kaf ha ya ain sad"),
    ("20:1:1", 312, "ta ha"), ("26:1:1", 367, "ta sin mim"), ("27:1:1", 377, "ta sin"), ("36:1:1", 440, "ya sin"),
    ("38:1:1", 453, "sad"), ("40:1:1", 467, "ha mim"), ("42:2:1", 483, "ain sin qaf"), ("50:1:1", 518, "qaf"),
    ("68:1:1", 564, "nun"),
]
PITCH = 56.5  # px at 100 dpi


def book() -> Path:
    m = json.loads((ROOT / "tools/print_books.json").read_text())
    for v in (m.get("books") or m).values():
        if isinstance(v, dict) and v.get("main") == "ibn_wardan":
            return ROOT / "books" / v["file"], int(v.get("offset", 4))
    raise SystemExit("no Abū Jaʿfar book in tools/print_books.json")


def baseline(page: int, n: int) -> float:
    """Line n's baseline, px at 100 dpi."""
    return 339 + (n - 3) * 59 if page <= 2 else 68.5 + PITCH * (n - 1)


def print_crop(doc, offset: int, it: dict, dpi: int = 400) -> pymupdf.Pixmap:
    pg = doc[it["page"] + offset - 1]
    b = baseline(it["page"], it["line"])
    x0, x1 = 37, 556
    if it["page"] <= 2:  # the opening pages' lines are short and centred: their ends from the black ink
        pix = pg.get_pixmap(dpi=100)
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3].astype(int)
        ink = (a.max(axis=2) < 140) & (a.max(axis=2) - a.min(axis=2) < 40)
        cols = np.where(ink[int(b) - 30:int(b) + 10, 150:560].sum(axis=0) > 0)[0] + 150
        x0, x1 = cols.min(), cols.max()
    f0, f1 = it["frac"]
    pad = 0.15 * (f1 - f0) * (x1 - x0)
    # the baseline: the row with the most text ink under the word, near where the line should be (a sūrah header
    # shifts the lines after it)
    pix = pg.get_pixmap(dpi=100)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3].astype(int)
    r, g, bl = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    ink = (a.max(axis=2) < 110) | ((bl > 150) & (r < 90) & (g < 90))  # black and blue (the openings are blue)
    xa, xb = int(max(0, x1 - f1 * (x1 - x0))), int(min(pix.w, x1 - f0 * (x1 - x0)))
    ya, yb = int(b - 25), int(b + 45)  # (not higher: a basmalah's baseline above)
    rows = ink[ya:yb, xa:xb].sum(axis=1)
    if rows.max() > 0:
        b = ya + int(np.argmax(rows))
    k = 72 / 100
    clip = pymupdf.Rect((x1 - f1 * (x1 - x0) - pad) * k, (b - 1.3 * PITCH) * k, (x1 - f0 * (x1 - x0) + pad) * k,
                        (b + 0.35 * PITCH) * k)
    return pg.get_pixmap(dpi=dpi, clip=clip)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rawi", default="ibn_wardan")
    ap.add_argument("--tight", default="0")
    ap.add_argument("--out", default=str(ROOT / "build/print_sheets/sakt_openings.png"))
    x = ap.parse_args()
    work = ROOT / "build/print_sheets/sakt"
    specs = [f"{x.rawi}:{p}:{s}" for s, p, _ in OPENINGS]
    res = subprocess.run(["node", "scripts/sakt_crop.ts", "--out", str(work), "--tight", x.tight, *specs], cwd=ROOT / "web",
                         check=True, capture_output=True, text=True)
    items = [json.loads(l) for l in res.stdout.splitlines() if l.startswith("{")]
    path, offset = book()
    doc = pymupdf.open(path)
    cols, cw, ih, lab = 3, 560, 260, 26  # cell width, each image's height, label height
    rows = (len(items) + cols - 1) // cols
    ch = lab + 2 * ih + 30
    sheet = pymupdf.open()
    page = sheet.new_page(width=cols * cw, height=rows * ch + 40)
    page.insert_text((10, 26), f"sakt on the openings: the Abū Jaʿfar print (above) and ours, {x.rawi} (below)"
                     + (f"; lines {x.tight} units tighter" if x.tight != "0" else "") + " — tools/sakt_sheet.py",
                     fontsize=16)
    for i, (it, (_, _, shape)) in enumerate(zip(items, OPENINGS)):
        cx, cy = (i % cols) * cw, 40 + (i // cols) * ch
        check = "clear" if it.get("fault") is None else "FAULT"
        page.insert_text((cx + 10, cy + 18), f"{it['slot']} p{it['page']}  {shape}  ({check}, line x-scale {it['xScale']:.2f})",
                         fontsize=13)
        if it.get("fault"):
            print("fault:", it["fault"])
        pr = print_crop(doc, offset, it)
        ours = pymupdf.Pixmap(it["png"])
        for j, pm in enumerate((pr, ours)):
            s = min((cw - 20) / pm.width, ih / pm.height)
            w, h = pm.width * s, pm.height * s
            r = pymupdf.Rect(cx + (cw - w) / 2, cy + lab + j * (ih + 8), cx + (cw + w) / 2, cy + lab + j * (ih + 8) + h)
            page.insert_image(r, pixmap=pm)
            page.draw_rect(r, color=(0.8, 0.8, 0.8), width=0.5)
    Path(x.out).parent.mkdir(parents=True, exist_ok=True)
    page.get_pixmap(dpi=72).save(x.out)
    print(x.out)


if __name__ == "__main__":
    main()
