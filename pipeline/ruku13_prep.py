"""Page images for the rukūʿ readers of the 13-line Indo-Pak scan (sources/indopak13/complete_quran_13line.pdf).

    python3 -m pipeline.ruku13_prep [FIRST LAST]     # default: every page, 2..848

Writes, per PDF page N, under pipeline/work/ruku13/read/ (ignored by git; scan images are never committed):

- pNNN_page.png: the whole page, about 150 dpi, with the 13 line slots labelled L1..L13 in red on a strip added at
  the left edge (outside the scan, so a label never covers print);
- pNNN_mK.png: one per ink blob found in the outer margins (outside the frame), as K=1,2,...: the blob at 300 dpi,
  enlarged, beside the text line it stands against (the line slot of the blob's centre) at 300 dpi; labelled
  "M<K> line <slot>" in red;
- pNNN_lines.json: the frame and line slots found, and each blob's box and slot (for build/ruku13 crops later).

Geometry: the text block is the region between the frame's thick top and bottom rules; it holds 13 equal line
slots (a sūrah header band and a basmalah each take one slot). The frame's vertical rules bound the margins.
"""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "sources" / "indopak13" / "complete_quran_13line.pdf"
HI = ROOT / "pipeline" / "work" / "ruku13" / "hi"
READ = ROOT / "pipeline" / "work" / "ruku13" / "read"
NPAGES = 848


def font(size: int):
    for f in ("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def hi(p: int) -> Path:
    f = HI / f"p{p:03d}.png"
    if not f.exists():
        HI.mkdir(parents=True, exist_ok=True)
        subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", "300", "-gray", "-png", "-singlefile",
                        str(PDF), str(f)[:-4]], check=True)
    return f


def groups(idx: np.ndarray, gap: int) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for i in idx:
        if out and i <= out[-1][1] + gap:
            out[-1] = (out[-1][0], int(i))
        else:
            out.append((int(i), int(i)))
    return out


def geometry(a: np.ndarray) -> dict:
    """Frame and line slots of a page (a: True = ink)."""
    h, w = a.shape
    cols = a[int(.25 * h):int(.75 * h)].mean(0)
    vc = groups(np.where(cols > 0.6)[0], 5)
    left = vc[0][0] if vc and vc[0][0] < w / 2 else int(.14 * w)
    right = vc[-1][1] if vc and vc[-1][1] > w / 2 else int(.86 * w)
    rows = a[:, int(.3 * w):int(.7 * w)].mean(1)
    rg = [g for g in groups(np.where(rows > 0.7)[0], 3)]
    thick = [g for g in rg if g[1] - g[0] >= 9]
    # the frame's heavy rules: the text block starts ~20 px under the top one and ends ~20 px over the bottom one
    tops = [g for g in thick if g[0] < .25 * h]
    top = tops[-1][1] + 20 if tops else int(.155 * h)
    bots = [g for g in thick if g[0] > .75 * h]
    bottom = bots[0][0] - 19 if bots else int(.847 * h)
    return {"w": w, "h": h, "frame_left": int(left), "frame_right": int(right), "text_top": int(top),
            "text_bottom": int(bottom)}


def slot(g: dict, y: float) -> int:
    s = (g["text_bottom"] - g["text_top"]) / 13
    return max(1, min(13, int((y - g["text_top"]) // s) + 1))


def blobs(a: np.ndarray, g: dict) -> list[dict]:
    h, w = a.shape
    out = []
    y0, y1 = int(g["text_top"] - .02 * h), int(g["text_bottom"] + .02 * h)
    for side, x0, x1 in (("left", 0, g["frame_left"] - 8), ("right", g["frame_right"] + 8, w)):
        m = a[y0:y1, x0:x1]
        m = m & ~(m.mean(0) > 0.5)[None, :]  # drop any frame column that leaked in
        for s0, s1 in groups(np.where(m.any(1))[0], 45):
            if s1 - s0 < 25:
                continue
            cols = np.where(m[s0:s1 + 1].any(0))[0]
            if len(cols) == 0 or cols[-1] - cols[0] < 12:
                continue
            box = [x0 + int(cols[0]), y0 + s0, x0 + int(cols[-1]) + 1, y0 + s1 + 1]
            out.append({"side": side, "box": box, "slot": slot(g, (box[1] + box[3]) / 2)})
    out.sort(key=lambda b: b["box"][1])
    return out


def prep(p: int) -> dict:
    im = Image.open(hi(p)).convert("L")
    a = np.array(im) < 128
    g = geometry(a)
    bl = blobs(a, g)
    READ.mkdir(parents=True, exist_ok=True)
    # whole page with slot labels
    sc = 0.5
    pg = im.resize((int(g["w"] * sc), int(g["h"] * sc)), Image.LANCZOS).convert("RGB")
    canvas = Image.new("RGB", (pg.width + 70, pg.height), "white")
    canvas.paste(pg, (70, 0))
    d = ImageDraw.Draw(canvas)
    s = (g["text_bottom"] - g["text_top"]) / 13
    f = font(22)
    for k in range(13):
        yc = (g["text_top"] + s * (k + .5)) * sc
        d.text((4, yc - 12), f"L{k + 1}", fill=(220, 0, 0), font=f)
        d.line((0, (g["text_top"] + s * k) * sc, 66, (g["text_top"] + s * k) * sc), fill=(255, 150, 150))
    canvas.save(READ / f"p{p:03d}_page.png")
    f2 = font(30)
    for k, b in enumerate(bl, 1):
        x0, y0, x1, y1 = b["box"]
        pad = 20
        mc = im.crop((max(0, x0 - pad), max(0, y0 - pad), min(g["w"], x1 + pad), min(g["h"], y1 + pad)))
        z = 2 if mc.height < 700 else 1
        mc = mc.resize((mc.width * z, mc.height * z), Image.LANCZOS)
        ly0 = int(g["text_top"] + s * (b["slot"] - 1)) - 15
        lc = im.crop((g["frame_left"], ly0, g["frame_right"], int(ly0 + s + 30)))
        H = max(mc.height, lc.height) + 50
        o = Image.new("RGB", (mc.width + 40 + lc.width, H), "white")
        o.paste(mc.convert("RGB"), (0, 50))
        o.paste(lc.convert("RGB"), (mc.width + 40, 50))
        ImageDraw.Draw(o).text((5, 5), f"M{k}  ({b['side']} margin)  beside line L{b['slot']}", fill=(220, 0, 0),
                               font=f2)
        o.save(READ / f"p{p:03d}_m{k}.png")
        b["id"] = f"M{k}"
    rec = {"page": p, "geometry": g, "blobs": bl}
    (READ / f"p{p:03d}_lines.json").write_text(json.dumps(rec))
    return {"page": p, "blobs": len(bl), "text_top": g["text_top"], "text_bottom": g["text_bottom"]}


def main(argv: list[str]) -> None:
    a, b = (int(argv[0]), int(argv[1])) if len(argv) >= 2 else (2, NPAGES)
    with ProcessPoolExecutor() as ex:
        res = list(ex.map(prep, range(a, b + 1)))
    n = sum(r["blobs"] for r in res)
    odd = [r["page"] for r in res if not (400 < r["text_top"] < 650 and 2850 < r["text_bottom"] < 3100)]
    print(f"pages {a}-{b}: {n} margin blobs; pages with unusual text block: {odd[:40]}{'...' if len(odd) > 40 else ''}")


if __name__ == "__main__":
    main(sys.argv[1:])
