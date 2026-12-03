"""Reference for the tas-hīl dot test: checks.sheets.render.Renderer.pieces on every dot-letter word in the shape
dumps, written to web/test/dot_reference.json. Run from the repo root:

    PYTHONPATH=.:../mushaf ../mushaf/.venv/bin/python web/test/dot_reference.py
"""
import glob
import json
from pathlib import Path

from checks.sheets.render import Renderer
from render.page import FONT_MAP

R = Renderer()
out = {}
for f in sorted(glob.glob("build/page/shape/*.json")):
    for w in json.loads(Path(f).read_text())["dot_letter"]:
        pcs, adv = R.pieces(w["text"].translate(FONT_MAP))
        out[w["text"]] = {"advance": adv, "pieces": [list(p) for p in pcs]}
Path("web/test/dot_reference.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
print(len(out), "words")
