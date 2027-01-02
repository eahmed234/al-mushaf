"""HarfBuzz's own shaping of every text the pages draw, which web's shaping is held to (web/test/parity.test.ts).

    .venv/bin/python -m render.shapes        # build/page/madinah15 → build/page/shapes.json

Each distinct text is shaped once, by the font alone (hb-madina.otf, no features), as `font_text` gives it to the font and
with a tatweel under a dagger alif drawn as a stretched joint (`kashida_alif`) and a hamzah on a tatweel clear above its
join (`hamzah_join`, `hamzah_beside`, `hamzahs_up`), and a lām-alif written with أٓ as the prints have it (`lam_hamzah_alif`). `at` names one place that draws it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import unicodedata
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
# A tatweel with a sukūn and then a hamzah (web/src/shape.ts `hamzahJoinAt`).
HAMZAH_JOIN = re.compile("\u0640\u06e1\u0654")
# A dagger alif with no maddah and then a tatweel with a hamzah (`hamzahBesideAt`).
HAMZAH_BESIDE = re.compile("(?<!\u0653)\u0670(?=\u0640[\u064b-\u0652\u06e1]*\u0654)")
# A lām, its marks, and the hamzah on an alif whose maddah spells its own alif (`lamHamzahAlif`).
LAM_HAMZAH = re.compile("(?<=\u0644)([\u064b-\u065f\u0670\u06d6-\u06dc\u06df-\u06e4\u06e7\u06e8\u06ea-\u06ed]*)\u0623\u0653")
SAJDAH_SIGN = "\u06e9"


def font_text(text: str) -> str:
    """The text as the font takes it, one code point to one."""
    return EASED_YA.sub(lambda m: "\u0649" + m[0][1:].replace("\u06ec", "\u065c", 1), text).translate(FONT_MAP)


def lam_hamzah_alif(text: str) -> tuple[str, list[int]]:
    """The text as it is shaped, and the index in `text` each of its code points stands for: أٓ after a lām is a hamzah and a
    fatḥah on a tatweel and then the alif, as web/src/shape.ts `lamHamzahAlif` has it (its docstring has the reasons)."""
    out, at, start = [], [], 0
    for m in LAM_HAMZAH.finditer(text):
        n = m.end() - 2
        out.append(text[start:n] + "\u0640\u0654\u034f\u064e\u0627")
        at += [*range(start, n), n, n, n, n + 1, n]
        start = m.end()
    return "".join(out) + text[start:], at + list(range(start, len(text)))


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


def hamzah_join(shape, text: str) -> list[dict]:
    """The glyphs of a text (`shape`: text → glyphs), a hamzah with a sukūn on a tatweel raised above the join, as
    web/src/shape.ts `hamzahJoinAt` does (its docstring has the reasons): shaped with the hamzah before the sukūn, each glyph
    then given back its own mark's index."""
    at = {m.start() for m in HAMZAH_JOIN.finditer(text)}
    if not at:
        return shape(text)
    own = {i + 1: i + 2 for i in at} | {i + 2: i + 1 for i in at}
    return [{**g, "cl": own.get(g["cl"], g["cl"])} for g in shape(HAMZAH_JOIN.sub("\u0640\u0654\u06e1", text))]


def hamzah_beside(shape, text: str) -> list[dict]:
    """The glyphs of a text (`shape`: text → glyphs), a hamzah on a tatweel after a dagger alif set beside that alif, as
    web/src/shape.ts `hamzahBesideAt` does (its docstring has the reasons): shaped with a maddah on the alif, that sign then left
    out."""
    m = HAMZAH_BESIDE.search(text)
    if not m:
        return shape(text)
    i = m.start()
    glyphs = shape(text[:i + 1] + "\u0653" + text[i + 1:])
    rest = [g for g in glyphs if g["cl"] != i + 1]
    if len(rest) != len(glyphs) - 1:
        return shape(text)
    return [{**g, "cl": g["cl"] - 1} if g["cl"] > i else g for g in rest]


def hamzahs_up(glyphs: list[dict], hamzah: int, text: str) -> list[dict]:
    """A hamzah on a tatweel (`hamzah`: the font's glyph of it there) whose foot the font sets under 110, raised to the usual 144
    with its tatweel's marks, as web/src/shape.ts `HAMZAH_JOIN` says."""
    for h in glyphs:
        if h["g"] == hamzah and text[h["cl"]] == "\u0640" and h["dy"] < 110:
            end = h["cl"] + 1
            while end < len(text) and unicodedata.category(text[end]) == "Mn":
                end += 1
            glyphs = [{**g, "dy": g["dy"] + 144 - h["dy"]} if g["ax"] == 0 and h["cl"] <= g["cl"] < end else g for g in glyphs]
    return glyphs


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

    hamzah = next((g["g"] for g in raw("\u0628\u064e\u0640\u0654") if g["ax"] == 0 and g["cl"] == 2), -1)
    words = []
    for text in sorted(places):
        written, at = lam_hamzah_alif(text)
        glyphs = hamzah_join(lambda t: hamzah_beside(lambda u: kashida_alif(raw, small_ya, u), t), font_text(written))
        glyphs = [{**g, "cl": at[g["cl"]]} for g in hamzahs_up(glyphs, hamzah, font_text(written))]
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
