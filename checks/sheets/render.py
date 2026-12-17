"""A tiny preview renderer: HarfBuzz shaping, glyph outlines drawn as SVG paths.

It exists so display choices (like the standalone tas-hil dot) can be made in the drawing,
not by abusing characters. Stored text uses tatweel + U+06EC for the book's standalone dot (its
own letter); here it is shaped as ZWNJ tatweel U+06EC ZWNJ (so neighbours keep their
non-joining forms), the tatweel is not drawn, and it gets the width `dot_advance`; the dot,
drawn as the eased hamzah's hollow diamond (ruled 2026-12-17), is centred in that width at mid-letter height.

    .venv/bin/python -m checks.sheets.render "TEXT" out.png
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import NamedTuple

import pymupdf
import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen

from mushaf_core.paths import BUILD, ROOT, SOURCES
from mushaf_core.text import clusters
from ..futuh.rows import FUTUH, MUSHAF, RUWAT

DK = SOURCES / "digitalkhatt/digitalkhatt-js/hb-madina.otf"
STANDALONE_DOT = "ـ۬"  # internal encoding of the book's standalone tas-hil dot
_DOT_LETTER = re.compile("\u0640[\u064b-\u065f\u0670\u06d6-\u06ed]*\u06ec[\u064b-\u065f\u0670\u06d6-\u06ed]*")


# The eased hamzah's sign drawn as a hollow diamond (ruled 2026-12-17; web/src/shape.ts SIGN_GLYPH, SIGN_SHAPE): a glyph id
# past the font's, centred on the font's U+06EC dot's ink centre, `R` units to a corner, its hole `hole` units.
DIAMOND = 0x10001
DIAMOND_R, DIAMOND_HOLE = 108, 52


class Glyph(NamedTuple):
    codepoint: int  # the glyph id (HarfBuzz's name for it after shaping)
    cluster: int    # the code-point index in the text shaped


class Renderer:
    def __init__(self, font_path: Path = DK):
        blob = hb.Blob.from_file_path(str(font_path))
        self.face = hb.Face(blob)
        self.font = hb.Font(self.face)
        self.upem = self.face.upem
        self.tatweel = self.font.get_nominal_glyph(0x0640)
        self.dot = self.font.get_nominal_glyph(0x06EC)
        self.low_vowels = {self.font.get_nominal_glyph(c) for c in (0x0650, 0x064D)}   # drawn below the standing dot
        self.imala = self.font.get_nominal_glyph(0x065C)   # the imālah sign: at the font's height under a kashida
        buf = hb.Buffer(); buf.add_str("\u0640\u065c"); buf.guess_segment_properties(); hb.shape(self.font, buf, {})
        self.imala_y = next((p.y_offset for i, p in zip(buf.glyph_infos, buf.glyph_positions) if i.codepoint == self.imala), -260)
        self._paths: dict[int, str] = {}

    def _diamond(self) -> list[tuple[str, tuple]]:
        """The diamond's outline as pen calls: two squares on their corners, the hole the other way round."""
        x0, y0, x1, y1 = self._bounds(self.dot)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        out = []
        for r, cw in ((DIAMOND_R, False), (DIAMOND_HOLE, True)):
            pts = [(cx, cy + r), (cx + r, cy), (cx, cy - r), (cx - r, cy)] if cw else \
                [(cx, cy + r), (cx - r, cy), (cx, cy - r), (cx + r, cy)]
            out += [("moveTo", (pts[0],))] + [("lineTo", (q,)) for q in pts[1:]] + [("closePath", ())]
        return out

    def _draw(self, gid: int, pen) -> None:
        if gid == DIAMOND:
            for m, a in self._diamond():
                getattr(pen, m)(*a)
        else:
            self.font.draw_glyph_with_pen(gid, pen)

    def _path(self, gid: int) -> str:
        if gid not in self._paths:
            pen = SVGPathPen(None)
            self._draw(gid, pen)
            self._paths[gid] = pen.getCommands()
        return self._paths[gid]

    def shape(self, text: str):
        """Glyph infos and positions, each info's `cluster` the code-point index in `text` (cluster
        level: characters). The standalone-dot letter is wrapped in ZWNJs for shaping; indices are
        mapped back, a ZWNJ to the letter beside it."""
        # wrap the whole standalone-dot letter (tatweel and all its marks, in any order) in ZWNJs
        src, at = [], []
        last = 0
        for m in _DOT_LETTER.finditer(text):
            for k in range(last, m.start()):
                src.append(text[k]); at.append(k)
            src.append("\u200c"); at.append(m.start())
            for k in range(m.start(), m.end()):
                src.append(text[k]); at.append(k)
            src.append("\u200c"); at.append(m.end() - 1)
            last = m.end()
        for k in range(last, len(text)):
            src.append(text[k]); at.append(k)
        buf = hb.Buffer()
        buf.add_str("".join(src))
        buf.guess_segment_properties()
        buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
        hb.shape(self.font, buf, {})
        infos = [Glyph(i.codepoint, at[i.cluster]) for i in buf.glyph_infos]
        return infos, buf.glyph_positions

    def _bounds(self, gid: int) -> tuple[float, float, float, float]:
        from fontTools.pens.boundsPen import BoundsPen

        pen = BoundsPen(None)
        self._draw(gid, pen)
        return pen.bounds or (0, 0, 0, 0)

    def pieces(self, text: str, gap: int = 80, dot_scale: float = 0.85, dot_mid: int = 230,
               vowel_gap: int = 50, min_open: int = 0) -> tuple[list[tuple], float]:
        """The shaped text as drawn: [(gid, x, y, scale, char, letter)] in font units and its advance
        width. `char` is the code-point index in `text`, `letter` the index of its letter
        (mushaf_core.text.clusters). The standalone dot stands between its neighbours, `gap` font
        units from the whole ink of each (it takes the width it needs, at least `min_open`); the
        softened hamza's vowel goes above it, a kasrah below it."""
        infos, poss = self.shape(text)
        letter = [k for k, cl in enumerate(clusters(text)) for _ in cl]
        dx0, dy0, dx1, dy1 = self._bounds(DIAMOND)   # the standing dot is an eased hamzah: drawn as the diamond
        dot_w, dot_h = (dx1 - dx0) * dot_scale, (dy1 - dy0) * dot_scale
        dot_bottom, dot_top = dot_mid - dot_h / 2, dot_mid + dot_h / 2
        dot_clusters = {letter[i.cluster] for i in infos if i.codepoint == self.tatweel}
        # pass 1: lay out with zero-width slots; pieces are (gid, x, y, letter, advance, char)
        pieces, slot_at, x = [], {}, 0
        for info, pos in zip(infos, poss):
            lt = letter[info.cluster]
            if info.codepoint == self.tatweel and lt in dot_clusters:
                slot_at[lt] = len(pieces)
                continue
            pieces.append([info.codepoint, x + pos.x_offset, pos.y_offset, lt, pos.x_advance, info.cluster])
            x += pos.x_advance
        # pass 2: open each slot just enough to keep `gap` from both neighbours' ink
        dot_x: dict[int, float] = {}
        for cl, k in sorted(slot_at.items(), key=lambda kv: kv[1]):
            slot_x = pieces[k][1] if k < len(pieces) else x
            left = next((p for p in reversed(pieces[:k]) if p[4] > 0), None)
            right = next((p for p in pieces[k:] if p[4] > 0), None)
            L = left[1] + self._bounds(left[0])[2] if left else slot_x
            # The dot stands between the whole ink of its two neighbours, `gap` from each: it never
            # tucks under a tail (zay) or into a head (waw), as in KFGQPC's fonts.
            R = right[1] + self._bounds(right[0])[0] if right else slot_x
            need = max(float(min_open), dot_w + 2 * gap - (R - L))
            for p in pieces[k:]:
                p[1] += need
            x += need
            dot_x[cl] = (L + R + need - dot_w) / 2
        out = []
        for gid, gx, gy, cl, _, ch in pieces:
            sc = 1.0
            if gid == self.dot and cl in dot_x:
                gid, sc = DIAMOND, dot_scale
                gx, gy = dot_x[cl] - dx0 * sc, dot_bottom - dy0 * sc
            elif cl in dot_x:   # its vowel: a kasrah below the dot, any other above it (web/src/layout.ts LOW_VOWELS)
                vx0, vy0, vx1, vy1 = self._bounds(gid)
                gx = dot_x[cl] + dot_w / 2 - (vx0 + vx1) / 2
                gy = self.imala_y if gid == self.imala else \
                    dot_bottom - vowel_gap - vy1 if gid in self.low_vowels else dot_top + vowel_gap - vy0
            out.append((gid, gx, gy, sc, ch, cl))
        return out, x

    def paths(self, pieces, fill: dict[int, str] | None = None) -> str:
        """SVG paths for `pieces`; `fill` gives a colour per letter index."""
        out = []
        for gid, gx, gy, sc, _, cl in pieces:
            p = self._path(gid)
            if p:
                tf = f"translate({gx:.1f},{gy:.1f})" + (f" scale({sc})" if sc != 1.0 else "")
                col = (fill or {}).get(cl)
                out.append(f'<path transform="{tf}"' + (f' fill="{col}"' if col else "") + f' d="{p}"/>')
        return "".join(out)

    def svg(self, text: str, size: float = 60, gap: int = 80, dot_scale: float = 0.85,
            dot_mid: int = 230, vowel_gap: int = 50, min_open: int = 0) -> tuple[str, float, float]:
        """One line of text as an SVG (see `pieces`)."""
        pcs, width = self.pieces(text, gap, dot_scale, dot_mid, vowel_gap, min_open)
        asc, desc = 1100, 600
        scale = size / self.upem
        w, h = width * scale + 20, (asc + desc) * scale + 10
        body = self.paths(pcs)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}">'
               f'<g transform="translate(10,{asc * scale + 5:.1f}) scale({scale},{-scale})">{body}</g></svg>')
        return svg, w, h


def to_png(svg: str, out: Path, zoom: float = 2.0) -> None:
    doc = pymupdf.open(stream=svg.encode(), filetype="svg")
    doc[0].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).save(out)


if __name__ == "__main__":
    s, _, _ = Renderer().svg(sys.argv[1])
    to_png(s, Path(sys.argv[2]))
