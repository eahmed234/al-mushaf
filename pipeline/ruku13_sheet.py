"""A sheet for the eye: ten rukūʿ marks picked at random plus every `known` peculiarity and every correction, each
a crop of the scan's line (margin included) beside the entry extracted for it.

    python3 -m pipeline.ruku13_sheet [SEED]     # writes build/ruku13/sheet.html and its crops (never committed)
"""
from __future__ import annotations

import html
import json
import random
import sys

from PIL import Image

from mushaf_data.paths import BUILD
from render import ruku as R

from .ruku13_prep import READ, hi

OUT = BUILD / "ruku13"


def crop(page: int, line: int, name: str) -> str:
    g = json.loads((READ / f"p{page:03d}_lines.json").read_text())["geometry"]
    im = Image.open(hi(page)).convert("L")
    s = (g["text_bottom"] - g["text_top"]) / 13
    # the line slot and its neighbours (the slot grid can be a line off where the frame is irregular)
    y0 = int(g["text_top"] + s * (line - 2)) - 10
    c = im.crop((0, max(0, y0), g["w"], min(g["h"], int(y0 + 3 * s + 20))))
    c = c.resize((c.width * 6 // 10, c.height * 6 // 10), Image.LANCZOS)
    c.save(OUT / name)
    return name


def main(argv: list[str]) -> None:
    seed = int(argv[0]) if argv else 13
    OUT.mkdir(parents=True, exist_ok=True)
    d = json.loads(R.OUT.read_text(encoding="utf-8"))
    rows = []
    for r in sorted(random.Random(seed).sample(d["ruku"], 10), key=lambda r: (r["page"], r["line"])):
        rows.append(("random", r["page"], r["line"], json.dumps(r, ensure_ascii=False)))
    by_pl = {(r["page"], r["line"]): r for r in d["ruku"]}
    for k in d["known"]:
        e = by_pl.get((k["page"], k.get("line"))) if k.get("line") else None
        rows.append(("known", k["page"], k.get("line") or 1,
                     json.dumps(k, ensure_ascii=False) + ("\n" + json.dumps(e, ensure_ascii=False) if e else "")))
    for c in d["corrections"]:
        rows.append(("corrected", c["page"], c.get("line") or 1, json.dumps(c, ensure_ascii=False)))
    parts = ["<!DOCTYPE html><meta charset=utf-8><title>Rukūʿ marks, 13-line scan</title>",
             "<style>body{font:14px sans-serif;margin:1em}td{vertical-align:top;border-bottom:1px solid #ccc;"
             "padding:6px}pre{white-space:pre-wrap;max-width:32em}img{max-width:62vw}</style>",
             f"<h1>Rukūʿ marks of the 13-line scan: {len(rows)} rows</h1>"
             f"<p>Ten picked at random (seed {seed}), every known peculiarity, every reader correction. Left: the "
             "scan's line slot with the lines above and below, margin included; right: what the data file holds.</p><table>"]
    for i, (kind, p, line, text) in enumerate(rows):
        name = crop(p, line, f"{i:02d}_{kind}_p{p}_l{line}.png")
        parts.append(f"<tr><td><b>{kind}</b><br>PDF page {p}, line {line}<br><img src='{name}'></td>"
                     f"<td><pre>{html.escape(text)}</pre></td></tr>")
    parts.append("</table>")
    (OUT / "sheet.html").write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {OUT / 'sheet.html'}: {len(rows)} rows")


if __name__ == "__main__":
    main(sys.argv[1:])
