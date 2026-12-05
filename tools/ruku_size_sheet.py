"""The rukūʿ margin's top and bottom numbers before and after they were made smaller (2026-12-05), at desktop size and at
a 375 px viewport, for judging by eye.

    ../mushaf/.venv/bin/python -I tools/ruku_size_sheet.py [--rawi hafs] [--pages 7 604]
        → build/print_sheets/ruku/stacks.png: one row a margin stack, columns before | after at desktop (the page
          1,096 px wide, 1:1), then before | after at a 375 px viewport (the demo draws the page 359 CSS px wide
          there) on a 2x screen and on a 1x screen, each at its device pixels
        → build/print_sheets/ruku/page_pNNN_375.png: the whole page at a 375 px viewport (2x screen), before | after
        → build/print_sheets/ruku/sizes.json: the sizes (web/scripts/ruku_sizes.ts)

"Before" is the same code with `--ruku-style '{"digitScale":1.9}'` (the size the numbers had); the ع and the āyāt count
are the same in both (web/test/ruku.test.ts). Needs pymupdf (../mushaf/.venv), Node and rsvg-convert.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build/print_sheets/ruku"
BEFORE = '{"digitScale":1.9}'
AT375 = 359  # CSS px: the page's width in the demo at a 375 px viewport (measured)


def run(cmd, cwd=ROOT / "web"):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"{' '.join(cmd)} failed:\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
    return r.stdout


def main(argv=None):
    import pymupdf
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rawi", default="hafs")
    ap.add_argument("--pages", type=int, nargs="*", default=[7, 604])
    a = ap.parse_args(argv)
    tmp = OUT / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    sizes = json.loads(run(["node", "scripts/ruku_sizes.ts", "--rawi", a.rawi, "--pages", ",".join(map(str, a.pages)),
                            "--before", BEFORE]))
    (OUT / "sizes.json").write_text(json.dumps(sizes, indent=1), encoding="utf-8")
    png = {}
    for p in a.pages:
        for v in ("before", "after"):
            svg = tmp / f"{v}_p{p:03d}.svg"
            extra = ["--ruku-style", BEFORE] if v == "before" else []
            run(["node", "scripts/render.ts", "--rawi", a.rawi, "--page", str(p), "--ruku", "--no-marks", "--out", str(svg),
                 *extra])
            W = sizes[str(p)][v]["width"]
            for tag, w in (("1", W), ("375x2", 2 * AT375), ("375x1", AT375)):
                out = tmp / f"{v}_p{p:03d}_{tag}.png"
                run(["rsvg-convert", "-w", str(round(w)), "-b", "white", "-o", str(out), str(svg)])
                png[(p, v, tag)] = out
    # one row a stack
    rows = []
    for p in a.pages:
        b, af = sizes[str(p)]["before"], sizes[str(p)]["after"]
        for sb, sa in zip(b["stacks"], af["stacks"]):
            x0 = b["x0"]
            odd = sb["box"]["x0"] >= 1040 - 1
            rx0, rx1 = (1040 - 300, 1096) if odd else (-56, 300)
            ry0 = min(sb["box"]["y0"], sa["box"]["y0"]) - 45
            ry1 = max(sb["box"]["y1"], sa["box"]["y1"]) + 45
            rows.append((p, sb, sa, (rx0 - x0, ry0, rx1 - x0, ry1), b["width"]))
    cols = [("before, desktop 1:1", "before", "1"), ("after, desktop 1:1", "after", "1"),
            ("before, 375 px (2x screen)", "before", "375x2"), ("after, 375 px (2x screen)", "after", "375x2"),
            ("before, 375 px (1x)", "before", "375x1"), ("after, 375 px (1x)", "after", "375x1")]
    cells = []
    for p, sb, sa, (x0, y0, x1, y1), W in rows:
        row = []
        for _, v, tag in cols:
            pix = pymupdf.Pixmap(str(png[(p, v, tag)]))
            f = pix.width / W
            r = pymupdf.IRect(int(x0 * f), int(y0 * f), int(x1 * f), int(y1 * f)) & pymupdf.IRect(0, 0, pix.width, pix.height)
            sub = pymupdf.Pixmap(pymupdf.csRGB, r, 0)
            sub.copy(pix if pix.n == 3 else pymupdf.Pixmap(pymupdf.csRGB, pix), r)
            row.append(sub)
        cells.append(row)
    gap, head, lab = 24, 60, 26
    cw = [max(r[c].width for r in cells) for c in range(len(cols))]
    rh = [max(c.height for c in r) + lab for r in cells]
    Wd, Hd = gap + sum(w + gap for w in cw), head + sum(h + gap for h in rh) + 90
    doc = pymupdf.open()
    pg = doc.new_page(width=Wd, height=Hd)
    pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
    x = gap
    for (title, _, _), w in zip(cols, cw):
        pg.insert_text((x, head - 30), title, fontsize=15, fontname="helv")
        x += w + gap
    y = head
    for (p, sb, sa, _, _), row, h in zip(rows, cells, rh):
        x = gap
        for (_, v, tag), sub, w in zip(cols, row, cw):
            pg.insert_image(pymupdf.Rect(x, y, x + sub.width, y + sub.height), pixmap=sub)
            s = sb if v == "before" else sa
            if tag == "1":
                txt = f"p{p} {s['slot']}: numbers {s['numbers']:.0f} px, ain {s['ain']:.0f}, inside {s['inside']:.0f}"
            elif tag == "375x2":
                t = s["at375"]
                txt = f"numbers {t['numbers']:.1f} css px, inside {t['inside']:.1f}"
            else:
                txt = ""
            pg.insert_text((x, y + sub.height + 18), txt, fontsize=12, fontname="helv")
            x += w + gap
        y += h + gap
    note = ("Heights are a tall digit's (the font's 4) at the number's size; 'ain' the big ain's ink. The demo draws the "
            "1,096 px page 359 CSS px wide at a 375 px viewport (measured). Numbers: digitScale 1.9 -> 1.3; the ain and "
            "the count inside it unchanged.")
    pg.insert_text((gap, Hd - 50), note, fontsize=13, fontname="helv")
    out = OUT / "stacks.png"
    pg.get_pixmap().save(out)
    print(out)
    # the whole page at 375 px (2x screen), before | after
    for p in a.pages:
        pix = [pymupdf.Pixmap(str(png[(p, v, "375x2")])) for v in ("before", "after")]
        doc = pymupdf.open()
        Wp = sum(x.width for x in pix) + 3 * gap
        pg = doc.new_page(width=Wp, height=max(x.height for x in pix) + head)
        pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
        x = gap
        for v, px in zip(("before", "after"), pix):
            pg.insert_image(pymupdf.Rect(x, head, x + px.width, head + px.height), pixmap=px)
            pg.insert_text((x, head - 20), f"{v}: p{p} at a 375 px viewport (2x screen, device pixels)", fontsize=15,
                           fontname="helv")
            x += px.width + gap
        out = OUT / f"page_p{p:03d}_375.png"
        pg.get_pixmap().save(out)
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
