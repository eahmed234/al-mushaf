"""Justification trials beside the print: the same pages under each setting, and single lines under each setting.

    ../mushaf/.venv/bin/python -I tools/justify_trial_sheet.py pages --rawi hafs --pages 3 145 579 \\
        --setting floor25='{"spaceFloor":25}' --setting floor50='{}' ...
        → build/print_sheets/justify/page_{rawi}_pNNN.png: the print | ours under each setting, each line our fit
          tightened (spaces below the natural space) or scaled marked at its left with its plain space (× the natural
          space) and, where scaled, its horizontal scale
    ... lines --lines hafs:145:14 hafs:205:2 ... → build/print_sheets/justify/lines_{name}.png: each line, the print's line
          above ours under each setting

A setting is a name and JSON over the default fit (web/src/justify.ts DEFAULT_JUSTIFY); the default fit is '{}'. Ours is
`npm run render` (web/scripts/render.ts --fit, marks off); the line numbers come from web/scripts/justify_report.ts's
JSON for the setting, read from build/print_sheets/justify/runs/report_{name}.json when it is there. The print is the
rāwī's book (tools/print_books.json); its line bands are found as in tools/line_samples.py.

A setting's JSON may carry "engine": "dk" (taken out before the fit): that render runs with HB_ENGINE=dk, DigitalKhatt's
own HarfBuzz build as the shaper (web/src/dkhb.ts; trial in build/print_sheets/justify/dk_hb/). "engine": "dkengine"
(Ḥafṣ only; the rest of the JSON is ignored but an optional "fontScale") is not our renderer at all: the page as
DigitalKhatt's MetaPost engine sets it (web/scripts/dk_engine.ts; trial in build/print_sheets/justify/dk_engine/), its
lines marked from its own output. --out puts the sheets, tmp/ and the runs/ read for line numbers under another directory.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
OUT = ROOT / "build/print_sheets/justify"
DEFAULT = {"spaceFloor": 50, "silahPad": 60, "skipOverflow": True, "pauseGap": True}  # justify.ts DEFAULT_JUSTIFY
H = 1600


def dk_engine_render(rawi, page, name, fit):
    """The page from DigitalKhatt's engine (web/scripts/dk_engine.ts), as tmp/{name}_pNNN.{svg,png,json}."""
    if rawi != "hafs":
        raise SystemExit("dkengine: Ḥafṣ only (DigitalKhatt's text)")
    tmp = OUT / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    svg = tmp / f"{name}_p{page:03d}.svg"
    cmd = ["node", "scripts/dk_engine.ts", "--pages", str(page), "--tag", name, "--out", str(tmp)]
    fs = json.loads(fit).get("fontScale")
    if fs:
        cmd += ["--font-scale", str(fs)]
    r = subprocess.run(cmd, cwd=ROOT / "web", capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout[-1500:] + r.stderr[-1500:])
    png = svg.with_suffix(".png")
    subprocess.run(["rsvg-convert", "-z", "1.5", "-b", "white", "-o", str(png), str(svg)], check=True)
    return png


def dk_engine_rows(name, page):
    """Rows like justify_report.ts's for the engine's page: mode, plain space (units, before its xscale), xScale."""
    f = OUT / "tmp" / f"{name}_p{page:03d}.json"
    if not f.exists():
        return {}
    d = json.loads(f.read_text())
    rows = {}
    for ln in d["lines"]:
        text = d["text"][ln["n"] - 1]
        sp = [g["x_advance"] for g in ln["glyphs"] if g["cluster"] < len(text) and text[g["cluster"]] == " "]
        simple = sum(sp) / len(sp) if sp else 100
        shrunk = any(g["lefttatweel"] < 0 or g["righttatweel"] < 0 for g in ln["glyphs"])
        mode = "shrink" if ln["xscale"] < 1 or shrunk else "stretch"
        rows[("hafs", page, ln["n"])] = {"mode": mode, "simple": simple, "xScale": ln["xscale"]}
    return rows


def is_engine(fit):
    return json.loads(fit).get("engine") == "dkengine"


def render(rawi, page, name, fit):
    if is_engine(fit):
        return dk_engine_render(rawi, page, name, fit)
    tmp = OUT / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    svg = tmp / f"{name}_{rawi}_p{page:03d}.svg"
    full = {**DEFAULT, **json.loads(fit)}
    env = {k: v for k, v in os.environ.items() if k != "HB_ENGINE"}
    if full.pop("engine", None) == "dk":
        env["HB_ENGINE"] = "dk"
    r = subprocess.run(["node", "scripts/render.ts", "--rawi", rawi, "--page", str(page), "--no-marks", "--fit",
                        json.dumps(full), "--out", str(svg)], cwd=ROOT / "web", capture_output=True, text=True, env=env)
    if r.returncode:
        raise SystemExit(r.stdout[-1500:] + r.stderr[-1500:])
    png = svg.with_suffix(".png")
    subprocess.run(["rsvg-convert", "-z", "1.5", "-b", "white", "-o", str(png), str(svg)], check=True)
    return png


def report_lines(name):
    f = OUT / "runs" / f"report_{name}.json"
    if not f.exists():
        return {}
    d = json.loads(f.read_text())
    return {(x["rawi"], x["page"], x["n"]): x for x in d["lines"]}


def geometry():
    """Our page's line boxes (render.ts geometry: top 60, line pitch, 1.5x PNG) from line_samples' render JSON."""
    g = json.loads(next((ROOT / "build/print_sheets/lines/render").glob("dk_p*.json")).read_text())
    return g["lines"][0]["top"], g["lineHeight"], g["height"]


def print_page(rawi, page):
    import line_samples as L
    import pymupdf
    import numpy as np
    books = json.loads((ROOT / "tools/print_books.json").read_text(encoding="utf-8"))["books"]
    import print_sheet as P
    bid = P.books_for(rawi, books)[0][0]
    b = books[bid]
    doc = pymupdf.open(ROOT / "books" / b["file"])
    pg = doc[page + b["offset"] - 1]
    pix = pg.get_pixmap(matrix=pymupdf.Matrix(H / pg.rect.height, H / pg.rect.height))
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].astype(int)
    return pix, L.print_lines(a), bid


def pages_sheet(rawi, page, settings):
    import pymupdf
    pix, bands, bid = print_page(rawi, page)
    top0, lh, height = geometry()
    pngs = [(n, render(rawi, page, n, f), dk_engine_rows(n, page) if is_engine(f) else report_lines(n)) for n, f in settings]
    panels = [pix] + [pymupdf.Pixmap(str(p)) for _, p, _ in pngs]
    widths = [p.width * H / p.height for p in panels]
    gap, top, foot = 30, 60, 40
    doc = pymupdf.open()
    pg = doc.new_page(width=sum(widths) + (len(panels) + 1) * gap, height=H + top + foot)
    pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
    x = gap
    labels = [f"print: {bid} p{page}"] + [f"{n}: {s}" for n, s in settings]
    for k, (px, w, lab) in enumerate(zip(panels, widths, labels)):
        pg.insert_image(pymupdf.Rect(x, top, x + w, top + H), pixmap=px)
        eng = k and is_engine(settings[k - 1][1])
        pg.insert_text((x, top - 25), lab if k == 0 else (f"DigitalKhatt's engine ({settings[k - 1][0]})" if eng else f"ours, {lab}"),
                       fontsize=18, fontname="helv")
        if k:
            rows = pngs[k - 1][2]
            sc = H / height
            for n in range(1, 16):
                row = rows.get((rawi, page, n))
                if not row or row["mode"] != "shrink":
                    continue
                y = top + (top0 + (n - 0.5) * lh) * sc
                txt = f"{row['simple'] / 100:.2f}" + (f" x{row['xScale']:.3f}" if row["xScale"] < 1 else "")
                pg.draw_line((x - 4, y - 12), (x - 4, y + 12), color=(0.85, 0.1, 0.1), width=3)
                pg.insert_text((x + 2, y + 30), txt, fontsize=11, fontname="helv", color=(0.85, 0.1, 0.1))
        x += w + gap
    pg.insert_text((gap, top + H + 28), "Red: a line the fit tightened (ours: spaces below the natural space; the engine: "
                   "letters shortened or the line scaled); the number is its plain space x the natural one, then its horizontal "
                   "scale where it was scaled.", fontsize=16, fontname="helv")
    out = OUT / f"page_{rawi}_p{page:03d}.png"
    pg.get_pixmap(matrix=pymupdf.Matrix(0.8, 0.8)).save(out)
    return out


def lines_sheet(name, specs, settings, h=80):
    import pymupdf
    top0, lh, height = geometry()
    rows = []
    for spec in specs:
        rawi, page, n = spec.split(":")
        page, n = int(page), int(n)
        pix, bands, bid = print_page(rawi, page)
        b0, b1 = bands[n - 1]
        crops = [(f"print {bid} p{page}:{n}", pix, pymupdf.IRect(0, int(b0), pix.width, int(b1)))]
        for sname, fit in settings:
            p = pymupdf.Pixmap(str(render(rawi, page, sname, fit)))
            z = p.height / height
            crops.append((sname, p, pymupdf.IRect(0, int((top0 + (n - 1) * lh) * z), p.width, int((top0 + n * lh) * z))))
        rows.append((spec, crops))
    W = 1300
    Hh = 40 + sum(len(c) * (h + 22) + 20 for _, c in rows)
    doc = pymupdf.open()
    pg = doc.new_page(width=W + 200, height=Hh)
    pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
    y = 30
    for spec, crops in rows:
        for lab, pix, r in crops:
            sub = pymupdf.Pixmap(pymupdf.csRGB, r, 0)
            sub.copy(pix if pix.n == 3 else pymupdf.Pixmap(pymupdf.csRGB, pix), r)
            w = min(W, sub.width * h / sub.height)
            pg.insert_text((8, y + h / 2), lab, fontsize=13, fontname="helv")
            pg.insert_image(pymupdf.Rect(190, y, 190 + w, y + h), pixmap=sub)
            y += h + 22
        pg.draw_line((0, y - 8), (W + 200, y - 8), color=(0.6, 0.6, 0.6), width=1)
        y += 20
    out = OUT / f"lines_{name}.png"
    pg.get_pixmap().save(out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["pages", "lines"])
    ap.add_argument("--rawi", default="hafs")
    ap.add_argument("--pages", type=int, nargs="*", default=[])
    ap.add_argument("--lines", nargs="*", default=[], help="rawi:page:line")
    ap.add_argument("--name", default="skip_overflow")
    ap.add_argument("--setting", action="append", default=[], help="name=JSON over the default fit")
    ap.add_argument("--out", type=Path, help="output directory (default build/print_sheets/justify)")
    ap.add_argument("--row-height", type=int, default=80, help="lines: each line's height on the sheet, px")
    a = ap.parse_args(argv)
    if a.out:
        global OUT
        OUT = a.out.resolve()
    settings = [tuple(s.split("=", 1)) for s in a.setting] or [("default", "{}")]
    if a.what == "pages":
        for p in a.pages:
            print(pages_sheet(a.rawi, p, settings))
    else:
        print(lines_sheet(a.name, a.lines, settings, a.row_height))
    return 0


if __name__ == "__main__":
    sys.exit(main())
