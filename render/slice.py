"""The render slice: one 15-line page from mushaf_data.api's output alone, with provisional feature marks.

The renderer knows no qirāʾāt rule. It takes, per rāwī, `Mushaf.read()` for the page's āyahs and draws
each word's `text` with DigitalKhatt (checks.sheets.render); a rule's letters come from the API's
`Rule.at`. What it compares is only API output against API output (a rāwī's rules against Ḥafṣ's at
the same slot). Line breaks are Ḥafṣ's (render.layout). Marks are deliberately plain:

- a letter a rule changed (`Rule.at`): the letter drawn in the rule's colour;
- a rule that differs from Ḥafṣ's but changed no letter (a madd length, a feature-only rule): a
  coloured bar under the word with a small label;
- a farsh word: a dashed bar under it; a farsh word with no text: Ḥafṣ's text in grey with "?".

- a farsh feature (data/farsh_text `feature`: ishmām, ikhtilās) comes as a rule like the others
  (`farsh_feature`, its letter in `Rule.at`) and is drawn on its letter.

    PYTHONPATH=.:../mushaf ../mushaf/.venv/bin/python -m render.slice [--page 19] [--ruwat hafs warsh susi]

Writes build/render_slice/{rāwī}_pNNN.png (Ḥafṣ first, the control), kfgqpc_{rāwī}_pNNN.png for the
ruwāt KFGQPC publishes, sheet_pNNN.png and measures_pNNN.json.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import time
from html import escape
from pathlib import Path

from checks.kfgqpc import FILES, MIRROR
from checks.kfgqpc import skel as kskel
from checks.sheets.render import DK, Renderer, to_png
from mushaf_data.api import Mushaf, Word
from mushaf_data.paths import BUILD
from mushaf_data.spine import wid

from . import layout

OUT = BUILD / "render_slice"
RUWAT = ["hafs", "warsh", "susi"]
NAMES = {"hafs": "Ḥafṣ (control)", "warsh": "Warsh", "susi": "al-Sūsī", "qalun": "Qālūn", "duri_abuamr": "al-Dūrī ʿan Abī ʿAmr",
         "hisham": "Hishām", "khalaf_an_hamzah": "Khalaf ʿan Ḥamzah", "khallad": "Khallād", "duri_kisai": "al-Dūrī ʿan al-Kisāʾī",
         "bazzi": "al-Bazzī", "qunbul": "Qunbul", "shuba": "Shuʿbah", "ruways": "Ruways"}
KFONTS = {"warsh": "warsh/warsh.10.ttf", "susi": "soosi/soosi.9.ttf", "hafs": "hafs/hafs.18.ttf",
          "qalun": "qaloon/qaloon.10.ttf", "duri_abuamr": "doori/doori.9.ttf", "bazzi": "bazzi/bazzi.7.ttf",
          "qunbul": "qumbul/qumbul.7.ttf", "shuba": "shouba/shouba.8.ttf"}

# Provisional colours, one per feature family (docs/04 §2: colour may repeat a mark, never replace it;
# these are only to see which letters carry what). #76923c is the decided imālah green (STATUS).
COLOURS = [
    ("imala_", {"imala": "#76923c", "taqlil": "#c58b00"}),
    ("ibdal_", "#d62728"), ("naql", "#9467bd"), ("idgham_kabir", "#e377c2"), ("idgham_", "#bcbd22"),
    ("ya_idafa", "#8c564b"), ("silah_", "#17becf"), ("ha_", "#17becf"), ("mim_jam", "#17becf"),
    ("hamzatayn", "#ff7f0e"), ("hamz_", "#ff7f0e"), ("munfasil", "#1f4e9c"), ("muttasil", "#3a7bd5"),
    ("badal", "#6baed6"), ("lin_hamz", "#08519c"), ("madd_arid", "#4a90a4"), ("sakt", "#555555"),
    ("iltiqa", "#aa6600"), ("tarqiq", "#999999"), ("taghliz", "#999999"),
    ("farsh_feature", {"ishmam": "#b0006e", "ikhtilas": "#cc5500"}),
]
FARSH = "#0b6e4f"

# Font encoding, not a reading: the spine keeps KFGQPC v2.0's code points for the open (mutatābiʿ)
# tanwīn, which DigitalKhatt doesn't map; it has Unicode's open tanwīn (U+08F0-08F2) instead.
FONT_MAP = str.maketrans({"\u0657": "\u08f0", "\u065e": "\u08f1", "\u0656": "\u08f2"})


def colour(cat: str, chosen: str) -> str:
    for pre, c in COLOURS:
        if cat.startswith(pre):
            return c.get(chosen, "#76923c") if isinstance(c, dict) else c
    return "#7f7f7f"


def base(slot: str) -> str:
    return slot.rstrip("abcdefgh")


AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


# --- reading ------------------------------------------------------------------------------------

def page_ref(lines: list[list[str]]) -> str:
    """The page's āyahs as an API reference. The API reads whole āyahs only, so a page that starts or
    ends mid-āyah can't be asked for exactly (a finding; page 19 starts and ends on āyah ends)."""
    s1, a1, w1 = wid(lines[0][0])
    s2, a2, _ = wid(lines[-1][-1])
    if w1 != 1 or s1 != s2:
        raise ValueError("the slice handles a page of one sūrah that starts on an āyah")
    return f"{s1}:{a1}-{a2}"


def differences(word: Word, hafs: Word | None) -> list:
    """The word's rules whose (category, wajh) Ḥafṣ doesn't have at the same slot."""
    h = {(r.cat, r.chosen) for r in (hafs.rules if hafs else [])}
    return [r for r in word.rules if (r.cat, r.chosen) not in h]


# --- drawing ------------------------------------------------------------------------------------

class Page:
    def __init__(self, R: Renderer, lines: list[list[str]], words: list[Word], hafs: dict[str, Word], rawi: str,
                 font_map: bool = True):
        self.R, self.lines, self.rawi, self.map = R, lines, rawi, font_map
        self.by_base: dict[str, list[Word]] = {}
        for w in words:
            self.by_base.setdefault(base(w.slot), []).append(w)
        self.hafs = hafs
        self.fill: dict[str, dict[int, str]] = {}      # slot → letter → colour
        self.bars: dict[str, list[tuple[str, str]]] = {}  # slot → [(colour, label)]
        self.marks: list[dict] = []                    # every rule on the page, with how it was drawn
        self.missing: list[dict] = []                  # shaping problems
        for w in words:
            hw = hafs.get(w.slot)
            diff = {id(r) for r in differences(w, hw)} if self.rawi != "hafs" else set()
            for r in w.rules:
                placed = bool(r.at)
                row = {"slot": w.slot, "text": w.text, "cat": r.cat, "chosen": r.chosen, "visible": r.text_visible,
                       "at": r.at, "differs": id(r) in diff}
                if id(r) in diff:
                    c = colour(r.cat, r.chosen)
                    if placed:
                        for a in r.at:
                            for k in a["clusters"]:
                                self.fill.setdefault(a["slot"], {})[k] = c
                        row["drawn"] = "letter"
                    else:
                        self.bars.setdefault(w.slot, []).append((c, f"{r.cat}:{r.chosen}"))
                        row["drawn"] = "word"
                self.marks.append(row)
            if any(not o["base"] for o in w.farsh) or w.source != "hafs":
                self.bars.setdefault(w.slot, []).append((FARSH, "farsh" + (" ?" if w.text is None else "")))

    def word_pieces(self, w: Word):
        text = (w.text if w.text is not None else w.hafs).translate(FONT_MAP if self.map else {})
        pcs, adv = self.R.pieces(text)
        for gid, *_ in pcs:
            if gid == 0:
                self.missing.append({"slot": w.slot, "text": text, "problem": ".notdef"})
        for ch in text:
            if self.R.font.get_nominal_glyph(ord(ch)) is None:
                self.missing.append({"slot": w.slot, "text": text, "problem": f"no glyph for U+{ord(ch):04X}"})
        dc = self.R.font.get_nominal_glyph(0x25CC)
        if dc and any(g == dc for g, *_ in pcs) and "◌" not in text:
            self.missing.append({"slot": w.slot, "text": text, "problem": "dotted circle (broken mark sequence)"})
        return pcs, adv

    def layout(self):
        """Per line: [(kind, slot or āyah, pieces, advance)] and its width in font units."""
        sp = self.R.pieces(" ")[1]
        out = []
        for ln in self.lines:
            items, width = [], 0.0
            for k, b in enumerate(ln):
                for w in self.by_base.get(b, []):
                    pcs, adv = self.word_pieces(w)
                    items.append(("word", w, pcs, adv))
                    width += adv + sp
                nxt = ln[k + 1] if k + 1 < len(ln) else None
                if nxt is None or wid(nxt)[:2] != wid(b)[:2]:
                    # Ḥafṣ's āyah end (the API gives none; ends per rāwī's count don't exist yet)
                    if self._ayah_ends(b):
                        n = str(wid(b)[1]).translate(AR_DIGITS)
                        pcs, adv = self.R.pieces("۝" + n)
                        items.append(("ayah", wid(b)[1], pcs, adv))
                        width += adv + sp
            out.append((items, width - sp))
        return out

    def _ayah_ends(self, b: str) -> bool:
        from mushaf_data.api import _word_order
        order, pos = _word_order()
        i = pos[b]
        return i + 1 == len(order) or wid(order[i + 1])[:2] != wid(b)[:2]

    def svg(self, scale: float, page_w: float, title: str) -> tuple[str, list[float]]:
        lh = 2300 * scale
        top = 60
        laid = self.layout()
        body = [f'<text x="{page_w / 2:.0f}" y="30" font-family="sans-serif" font-size="20" text-anchor="middle">{escape(title)}</text>']
        widths = []
        for li, (items, width) in enumerate(laid):
            widths.append(width)
            y = top + (li + 0.75) * lh
            x = page_w - 20  # right-aligned, no justification
            body.append(f'<text x="6" y="{y:.0f}" font-family="sans-serif" font-size="11" fill="#999">{li + 1}</text>')
            sp = self.R.pieces(" ")[1]
            for kind, w, pcs, adv in items:
                x -= adv * scale
                if kind == "word":
                    fill = self.fill.get(w.slot, {})
                    grey = w.text is None
                    g = self.R.paths(pcs, None if grey else fill)
                    body.append(f'<g transform="translate({x:.1f},{y:.1f}) scale({scale},{-scale})"'
                                + (' fill="#aaa"' if grey else "") + f'>{g}</g>')
                    for k, (c, label) in enumerate(self.bars.get(w.slot, [])):
                        by = y + 620 * scale + k * 15
                        dash = ' stroke-dasharray="6,3"' if label.startswith("farsh") else ""
                        body.append(f'<line x1="{x:.1f}" x2="{x + adv * scale:.1f}" y1="{by:.1f}" y2="{by:.1f}" '
                                    f'stroke="{c}" stroke-width="3"{dash}/>')
                        body.append(f'<text x="{x + adv * scale / 2:.1f}" y="{by + 11:.1f}" font-family="sans-serif" '
                                    f'font-size="9" fill="{c}" text-anchor="middle">{escape(label)}</text>')
                else:
                    body.append(f'<g transform="translate({x:.1f},{y:.1f}) scale({scale},{-scale})">{self.R.paths(pcs)}</g>')
                x -= sp * scale
        # legend
        y = top + 15 * lh + 30
        seen = {}
        for m in self.marks:
            if m.get("drawn"):
                seen.setdefault((colour(m["cat"], m["chosen"]), m["cat"] + ":" + m["chosen"]), m["drawn"])
        if any(self.bars.get(s) and any(l.startswith("farsh") for _, l in self.bars[s]) for s in self.bars):
            seen[(FARSH, "farsh (word)")] = "word"
        for k, ((c, label), how) in enumerate(sorted(seen.items(), key=lambda kv: kv[0][1])):
            col, row = k % 3, k // 3
            lx, ly = 20 + col * (page_w - 40) / 3, y + row * 18
            body.append(f'<rect x="{lx:.0f}" y="{ly - 10:.0f}" width="12" height="12" fill="{c}"/>'
                        f'<text x="{lx + 16:.0f}" y="{ly:.0f}" font-family="sans-serif" font-size="12">'
                        f'{escape(label)} ({"letter" if how == "letter" else "word bar"})</text>')
        h = y + (len(seen) // 3 + 1) * 18 + 20
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{page_w:.0f}" height="{h:.0f}">'
               f'<rect width="100%" height="100%" fill="white"/>{"".join(body)}</svg>')
        return svg, widths


# --- KFGQPC's own text, in its own font, broken at the same lines -------------------------------

def kfgqpc_lines(rawi: str, lines: list[list[str]]) -> list[str]:
    """KFGQPC's words for the page, each line ending where the slot it aligns with ends; its own āyah
    numbers kept (its count, not Ḥafṣ's). The whole sūrah is aligned by checks.kfgqpc.skel, as
    checks.api does, since KFGQPC's āyah numbers can't pick the page's span."""
    from mushaf_data.api import hafs_text, span
    d = json.loads((MIRROR / FILES[rawi]).read_text(encoding="utf-8"))
    sk = "sura_no" if "sura_no" in d[0] else "sora"
    s = wid(lines[0][0])[0]
    toks = [t for a in d if a[sk] == s for t in a["aya_text"].replace("\xa0", " ").split()]
    num = re.compile("[\u0660-\u0669\u06f0-\u06f9]+|[\u06d6-\u06de]")
    kidx = [i for i, t in enumerate(toks) if not num.fullmatch(t)]
    slots = [x for x in span("hafs", str(s))]
    line_of = {b: i for i, ln in enumerate(lines) for b in ln}
    A = [kskel(hafs_text(b)) for b in slots]
    B = [kskel(toks[i]) for i in kidx]
    tok_line = {}
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        if tag == "equal" or i2 - i1 == j2 - j1:
            for k in range(j2 - j1):
                if slots[i1 + k] in line_of:
                    tok_line[kidx[j1 + k]] = line_of[slots[i1 + k]]
        else:  # unequal runs: each KFGQPC word goes with the nearest slot before it
            for k in range(j2 - j1):
                sl = slots[min(i1 + k, i2 - 1)] if i2 > i1 else slots[max(i1 - 1, 0)]
                if sl in line_of:
                    tok_line[kidx[j1 + k]] = line_of[sl]
    out = [[] for _ in lines]
    lo, hi = min(tok_line), max(tok_line)
    cur = 0
    for i in range(lo, hi + 2 if hi + 1 < len(toks) and num.fullmatch(toks[hi + 1]) else hi + 1):
        cur = tok_line.get(i, cur)
        out[cur].append(toks[i])
    return [" ".join(x) for x in out]


def kfgqpc_svg(rawi: str, text_lines: list[str], scale_px: float, page_w: float, title: str) -> str:
    R = Renderer(MIRROR / KFONTS[rawi])
    lh = 2300 * scale_px * (R.upem / 1000)
    body = [f'<text x="{page_w / 2:.0f}" y="30" font-family="sans-serif" font-size="20" text-anchor="middle">{escape(title)}</text>']
    sc = scale_px * 1000 / R.upem * 0.9
    for li, t in enumerate(text_lines):
        if not t:
            continue
        pcs, adv = R.pieces(t)
        y = 60 + (li + 0.75) * 2300 * scale_px
        x = page_w - 20 - adv * sc
        body.append(f'<g transform="translate({x:.1f},{y:.1f}) scale({sc},{-sc})">{R.paths(pcs)}</g>')
    h = 60 + 15 * 2300 * scale_px + 40
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{page_w:.0f}" height="{h:.0f}">'
            f'<rect width="100%" height="100%" fill="white"/>{"".join(body)}</svg>')


# --- the sheet ----------------------------------------------------------------------------------

def side_by_side(pngs: list[Path], out: Path) -> None:
    import pymupdf
    pix = [pymupdf.Pixmap(str(p)) for p in pngs]
    W = sum(p.width for p in pix) + 20 * (len(pix) - 1)
    H = max(p.height for p in pix)
    doc = pymupdf.open()
    pg = doc.new_page(width=W, height=H)
    pg.draw_rect(pg.rect, color=None, fill=(1, 1, 1))
    x = 0
    for p, f in zip(pix, pngs):
        pg.insert_image(pymupdf.Rect(x, 0, x + p.width, p.height), filename=str(f))
        x += p.width + 20
    pg.get_pixmap().save(out)


def run(page: int = 19, ruwat: list[str] | None = None) -> dict:
    RUWAT = ["hafs"] + [r for r in (ruwat or ["warsh", "susi"]) if r != "hafs"]
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    lines = layout.save(page)
    t_layout = time.perf_counter() - t0
    ref = page_ref(lines)
    t0 = time.perf_counter()
    m = Mushaf()
    t_load = time.perf_counter() - t0
    R = Renderer(DK)
    reads, times = {}, {}
    for r in RUWAT:
        t0 = time.perf_counter()
        reads[r] = m.read(r, ref, marks=True)
        times[r] = {"read": time.perf_counter() - t0}
    hafs = {w.slot: w for w in reads["hafs"]}
    # shaping problems with the text exactly as stored (no font map), for the report
    raw = {r: Page(R, lines, reads[r], hafs, r, font_map=False) for r in RUWAT}
    for p in raw.values():
        p.layout()
    pages = {r: Page(R, lines, reads[r], hafs, r) for r in RUWAT}
    # one scale for all three: the widest line of any rāwī fits 1000 px
    allw = {r: [w for _, w in pages[r].layout()] for r in RUWAT}
    scale = 1000 / max(max(v) for v in allw.values())
    page_w = 1040
    pngs = {}
    for r in RUWAT:
        t0 = time.perf_counter()
        svg, widths = pages[r].svg(scale, page_w, f"{NAMES[r]}: page {page} ({ref}), Ḥafṣ's line breaks")
        p = OUT / f"{r}_p{page:03}.png"
        to_png(svg, p, zoom=1.5)
        times[r]["render"] = time.perf_counter() - t0
        pngs[r] = p
    # KFGQPC's text for those it publishes, same lines
    k_lines = {}
    for r in [r for r in RUWAT if r in FILES and r != "hafs"]:
        k_lines[r] = kfgqpc_lines(r, lines)
        p = OUT / f"kfgqpc_{r}_p{page:03}.png"
        to_png(kfgqpc_svg(r, k_lines[r], scale, page_w, f"KFGQPC {NAMES[r]} (its text and font, cut at the same lines)"), p, zoom=1.5)
        pngs["k_" + r] = p
    side_by_side([pngs["hafs"]] + [p for r in RUWAT[1:] for p in (pngs[r], pngs.get("k_" + r)) if p],
                 OUT / f"sheet_p{page:03}.png")
    res = {
        "page": page, "ref": ref, "lines": lines, "load_s": t_load, "layout_s": t_layout, "times": times,
        "widths": allw, "kfgqpc_lines": k_lines,
        "marks": {r: pages[r].marks for r in RUWAT},
        "farsh": {r: [{"slot": w.slot, "hafs": w.hafs, "text": w.text, "source": w.source,
                       "farsh": [o["reading"] for o in w.farsh if not o["base"]]}
                      for w in reads[r] if any(not o["base"] for o in w.farsh) or w.source != "hafs"] for r in RUWAT},
        "shaping_as_stored": {r: raw[r].missing for r in RUWAT},
        "shaping": {r: pages[r].missing for r in RUWAT},
        "texts": {r: {w.slot: w.text for w in reads[r]} for r in RUWAT},
        "stops": {r: [w.slot for w in reads[r] if w.stop] for r in RUWAT},
    }
    (OUT / f"measures_p{page:03}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", type=int, default=19)
    ap.add_argument("--ruwat", nargs="+", default=["warsh", "susi"], help="besides Ḥafṣ (the control)")
    a = ap.parse_args()
    res = run(a.page, a.ruwat)
    for r in res["texts"]:
        print(r, {k: round(v, 3) for k, v in res["times"][r].items()},
              "shaping problems:", len(res["shaping"][r]))
    print("load", round(res["load_s"], 2), "layout", round(res["layout_s"], 2))
