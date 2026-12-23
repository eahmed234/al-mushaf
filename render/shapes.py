"""HarfBuzz's own shaping of every text the pages draw, which web's shaping is held to (web/test/parity.test.ts).

    .venv/bin/python -m render.shapes        # build/page/madinah15 → build/page/shapes.json

Each distinct text is shaped once, by the font alone (hb-madina.otf, no features), as `font_text` gives it to the font and
with a tatweel under a dagger alif drawn as a stretched joint (`kashida_alif`). `at` names one place that draws it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from mushaf_core.paths import BUILD, SOURCES

VIEWS = BUILD / "page" / "madinah15"
OUT = BUILD / "page" / "shapes.json"
FONT = SOURCES / "digitalkhatt/digitalkhatt-js/hb-madina.otf"

# Code points of the texts that the font has under another one (engine/src/layout.rs `FONT_MAP` says why; the view's `font`
# block and web/src/shape.ts have the same map).
FONT_MAP = str.maketrans({"\u0657": "\u08f0", "\u065e": "\u08f1", "\u0656": "\u08f2",
                          "\u06ea": "\u065c", "\u06e4": "\u034f", "\u0652": "\u06df"})
# An eased hamzah on a yāʾ seat: a bare seat with the dot under it (web/src/shape.ts `easedYa`).
EASED_YA = re.compile("[\u064a\u0649][\u064b-\u065f\u0670\u06d6-\u06ed]*\u06ec")
KASHIDA_ALIF = re.compile("\u0640\u0670")
SAJDAH_SIGN = "\u06e9"


def font_text(text: str) -> str:
    """The text as the font takes it, one code point to one."""
    return EASED_YA.sub(lambda m: "\u0649" + m[0][1:].replace("\u06ec", "\u065c", 1), text).translate(FONT_MAP)


def drawn(word: dict) -> str | None:
    """The text a view's word item draws: its own or Ḥafṣ's, with the pause sign and the sajdah sign back in their places."""
    text = word["text"] if word.get("text") is not None else word.get("hafs")
    if text is None:
        return None
    signs = [(p["at"], 0, p["mark"]) for p in [word.get("pause")] if p]
    signs += [(word["sajdah"], 1, SAJDAH_SIGN)] if word.get("sajdah") is not None else []
    for at, _, sign in sorted(signs, reverse=True):
        text = text[:at] + sign + text[at:]
    return text


def texts(view: dict) -> dict[str, str]:
    """text → a place, for every run of the page: its words, āyah ends, ḥizb signs and basmalahs."""
    page, out = f"{view['rawi']} p{view['page']}", {}
    for line in view["lines"]:
        if line["type"] == "basmalah":
            out.update(dict.fromkeys(line["text"].split(" "), f"{page} basmalah"))
        for it in line.get("items", []):
            text = drawn(it) if it["t"] == "word" else it.get("text")
            if text is not None and it["t"] != "empty":
                out.setdefault(text, f"{page} {it['slot']}")
    return out


def _texts_of(files: list[Path]) -> dict[str, str]:
    out: dict[str, str] = {}
    for f in files:
        out = texts(json.loads(f.read_text(encoding="utf-8"))) | out
    return out


def kashida_alif(raw, small_ya: int, text: str) -> list[dict]:
    """The glyphs of a text (`raw`: text → [{g, cl, ax, dx, dy}], the font alone), a tatweel directly under a dagger alif
    drawn as a stretched joint, as web/src/shape.ts `withKashidaAlif` does (the same rule: its docstring has the reasons).
    The font ligates U+0640 U+0670 into the dagger alif alone and shapes the letter before plain; with U+06E7 in the dagger
    alif's place it takes its long form, its marks carried with it. So the text is shaped that way and the dagger alif's
    glyph, as the plain shaping sets it, put on the small yāʾ's place, moved by what its base moved (advance, offset,
    rise). Where the font gives no such pair of shapings the plain shaping stays."""
    plain = raw(text)
    at = [m.start() for m in KASHIDA_ALIF.finditer(text)]
    if not at:
        return plain
    kash = raw("".join("\u06e7" if i - 1 in at else c for i, c in enumerate(text)))
    if len(kash) != len(plain):
        return plain
    out = list(kash)

    def base(gs: list[dict], k: int):
        return next((g for g in gs[k + 1:] if g["ax"] > 0), None)

    for i in at:
        k = next((n for n, g in enumerate(plain) if g["cl"] == i and g["ax"] == 0), -1)
        if k < 0 or kash[k]["cl"] != i or kash[k]["g"] != small_ya:
            return plain
        b0, b1 = base(plain, k), base(kash, k)
        if b0 is None or b1 is None or b1["ax"] <= b0["ax"]:
            return plain
        out[k] = {**plain[k], "dx": plain[k]["dx"] + (b1["ax"] - b0["ax"]) + (b1["dx"] - b0["dx"]),
                  "dy": plain[k]["dy"] + (b1["dy"] - b0["dy"])}
    return out


def shaped(places: dict[str, str]) -> dict:
    """The file: the font, HarfBuzz's version, the map, and every text with its glyphs."""
    import uharfbuzz as hb
    data = FONT.read_bytes()
    font = hb.Font(hb.Face(hb.Blob(data)))
    small_ya = font.get_nominal_glyph(0x06E7)

    def raw(text: str) -> list[dict]:
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
        hb.shape(font, buf, {})
        return [{"g": i.codepoint, "cl": i.cluster, "ax": p.x_advance, "dx": p.x_offset, "dy": p.y_offset}
                for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

    words = []
    for text in sorted(places):
        glyphs = kashida_alif(raw, small_ya, font_text(text))
        words.append({"text": text, "at": places[text], "advance": sum(g["ax"] for g in glyphs), "glyphs": glyphs})
    return {"font": {"file": FONT.name, "sha256": hashlib.sha256(data).hexdigest(), "upem": font.face.upem},
            "harfbuzz": hb.version_string(), "uharfbuzz": hb.__version__,
            "font_map": {f"U+{k:04X}": f"U+{ord(v):04X}" for k, v in sorted(FONT_MAP.items())}, "words": words}


def write(views: Path = VIEWS, out: Path = OUT, jobs: int = 1) -> dict:
    files = sorted(views.glob("*_p*.json"))
    if not files:
        raise SystemExit(f"no page views in {views}: build them with `mushaf build` (docs/render.md)")
    places: dict[str, str] = {}
    with ProcessPoolExecutor(jobs) as ex:
        for part in ex.map(_texts_of, [files[i::jobs] for i in range(jobs)]):
            places = part | places
    got = shaped(places)
    out.write_text(json.dumps(got, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return got


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    got = write(jobs=ap.parse_args().jobs)
    print(f"{len(got['words'])} texts shaped by HarfBuzz {got['harfbuzz']}")


if __name__ == "__main__":
    main()
