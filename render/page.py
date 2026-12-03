"""The page view (schema 0): one page of one reading as plain JSON, for a renderer that knows no qirāʾāt and runs no Python.

This module reshapes `mushaf_data.api.Mushaf.read()` output and knows no rule. Per page and rāwī it gives the
lines (Ḥafṣ's 15-line breaks from render.layout). Each line holds the words as read and Ḥafṣ's āyah ends. Each rule
on the page carries its letters as code-point ranges into the word's `text`, so a renderer never needs
`mushaf_data.text.clusters`.

    PYTHONPATH=.:../mushaf ../mushaf/.venv/bin/python -m render.page --page 3 19 --ruwat hafs warsh susi [--all]
    PYTHONPATH=.:../mushaf ../mushaf/.venv/bin/python -m render.page --page 19 --ruwat hafs warsh susi --shape-dump

Writes build/page/{layout}/{rāwī}_pNNN.json; with --shape-dump, build/page/shape/{rāwī}_pNNN.json (HarfBuzz's
output for every distinct word text on the page, for checking that the TypeScript renderer shapes the same).

Schema 0, per page:

    {"schema": 0, "rawi", "layout", "page",
     "ref": "first-last",            the page's first and last spine (Ḥafṣ) word
     "ayah_count": "kufi",           whose āyah ends and numbers the "ayah" items are (Ḥafṣ's, for every rāwī, for now)
     "choice": {},                   the choice passed to the API ({} = the default reading)
     "lines": [{"n", "type": "text", "items": [...]}],
     "rules": [{"id", "cat", "wajh", "slot", "differs", "text_visible", "placed"[, "off_page"]}],
     "notes": [{"kind", ...}]}       what could not be put on the page (a mark landing off it, ...)

Items, in reading order (right to left is the renderer's business):

- {"t": "word", "slot", "text"[, "hafs"][, "added"][, "farsh"][, "marks"]}: `text` is the word as read, code points
  as the API stores them (no font mapping; null for a farsh word with no written text). `hafs` is Ḥafṣ's text at the
  slot, given only when it differs from `text`. `added` marks a slot Ḥafṣ doesn't read (an added word, like Ibn
  Kathīr's مِن at 9:100:17a). `farsh` marks a farsh place for this rāwī. `marks` are [{"rule": id, "cp": [[start,
  end), ...]}], code-point ranges into `text`.
- {"t": "empty", "slot", "hafs"}: a slot of Ḥafṣ's this rāwī doesn't read (40:26:13 for the Madanīyān, ...); nothing
  is drawn for it.
- {"t": "ayah", "n"}: an āyah end, numbered in `ayah_count`.

A page that starts or ends mid-āyah is read as whole āyahs (the API reads no less) and cut to the page's words here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from mushaf_data.api import Mushaf, Word
from mushaf_data.counts import spine_ends
from mushaf_data.paths import BUILD
from mushaf_data.ruwat import RUWAT
from mushaf_data.spine import wid
from mushaf_data.text import clusters

SCHEMA = 0
OUT = BUILD / "page"
LAYOUTS = ("madinah15",)

# Font encoding, not a reading: the spine keeps KFGQPC v2.0's code points for the open (mutatābiʿ)
# tanwīn, which DigitalKhatt doesn't map; it has Unicode's open tanwīn (U+08F0-08F2) instead.
FONT_MAP = str.maketrans({"ٗ": "ࣰ", "ٞ": "ࣱ", "ٖ": "ࣲ"})


def base(slot: str) -> str:
    """An added slot's spine word (9:100:17a → 9:100:17); a spine slot itself."""
    return slot.rstrip("abcdefgh")


def differences(word: Word, hafs: Word | None) -> list:
    """The word's rules whose (category, wajh) Ḥafṣ doesn't have at the same slot."""
    h = {(r.cat, r.chosen) for r in (hafs.rules if hafs else [])}
    return [r for r in word.rules if (r.cat, r.chosen) not in h]


def is_farsh(w: Word) -> bool:
    """A farsh place for this rāwī, as render.slice draws it (a non-base farsh option, or a text not Ḥafṣ's)."""
    return any(not o["base"] for o in w.farsh) or w.source != "hafs"


# --- the page's words ---------------------------------------------------------------------------

def page_lines(page: int, layout: str = "madinah15", first: str | None = None) -> list[list[str]]:
    """The page's lines as spine word ids (render.layout: needs pymupdf and sources/kfgqpc/official)."""
    if layout not in LAYOUTS:
        raise ValueError(f"unknown layout {layout!r}; one of {LAYOUTS}")
    from . import layout as L
    return L.breaks(page, first or L.first_word(page))


def covering_ref(lines: list[list[str]]) -> str:
    """The whole āyahs that cover the lines, as an API reference (the API reads no less than an āyah)."""
    s1, a1, _ = wid(lines[0][0])
    s2, a2, _ = wid(lines[-1][-1])
    return f"{s1}:{a1}-{s2}:{a2}"


def _ranges(text: str, ks: list[int]) -> tuple[list[list[int]], list[int]]:
    """Cluster indices of `text` → merged [start, end) code-point ranges, and the indices out of range."""
    cls = clusters(text)
    off = [0]
    for c in cls:
        off.append(off[-1] + len(c))
    out, bad = [], []
    for k in sorted(set(ks)):
        if not 0 <= k < len(cls):
            bad.append(k)
            continue
        s, e = off[k], off[k + 1]
        if out and out[-1][1] == s:
            out[-1][1] = e
        else:
            out.append([s, e])
    return out, bad


def view(m: Mushaf, rawi: str, lines: list[list[str]], *, page: int | None = None, layout: str = "madinah15",
         choice: dict | None = None, hafs: list[Word] | None = None, words: list[Word] | None = None) -> dict:
    """The page view of `lines` (spine word ids per line) for `rawi`. `hafs` / `words`: the reads of
    `covering_ref(lines)` (Ḥafṣ's default and the rāwī's with marks) when the caller has them."""
    ref = covering_ref(lines)
    choice = dict(choice or {})
    if words is None:
        words = m.read(rawi, ref, choice or None, marks=True)
    if hafs is None:
        hafs = words if rawi == "hafs" and not choice else m.read("hafs", ref)
    on_page = [b for ln in lines for b in ln]
    page_set = set(on_page)
    hafs_by = {w.slot: w for w in hafs}
    by_base: dict[str, list[Word]] = {}
    for w in words:
        by_base.setdefault(base(w.slot), []).append(w)
    here = {w.slot: w for w in words if base(w.slot) in page_set}
    ends = spine_ends()

    # rules: every rule of a page word, and a rule of a word off the page whose letters land on it
    rules, notes, marks = [], [], {}   # marks: slot → [{"rule", "cp"}]
    for w in words:
        own = w.slot in here
        hw = hafs_by.get(w.slot)
        diff = {id(r) for r in differences(w, hw)}
        for r in w.rules:
            targets = [a for a in (r.at or []) if a["clusters"]]
            if not own and not any(a["slot"] in here for a in targets):
                continue
            rid = len(rules) + 1
            placed = False
            for a in targets:
                tw = here.get(a["slot"])
                if tw is None:
                    notes.append({"kind": "mark_off_page", "rule": rid, "slot": a["slot"]})
                    continue
                if tw.text is None:
                    notes.append({"kind": "mark_on_word_without_text", "rule": rid, "slot": a["slot"]})
                    continue
                cp, bad = _ranges(tw.text, a["clusters"])
                if bad:
                    notes.append({"kind": "mark_cluster_out_of_range", "rule": rid, "slot": a["slot"], "clusters": bad})
                if tw.waqf:
                    # the API computes `at` before it puts the stop word in its waqf form
                    notes.append({"kind": "mark_on_waqf_form", "rule": rid, "slot": a["slot"], "waqf": tw.waqf})
                if cp:
                    marks.setdefault(a["slot"], []).append({"rule": rid, "cp": cp})
                    placed = True
            row = {"id": rid, "cat": r.cat, "wajh": r.chosen, "slot": w.slot, "differs": id(r) in diff,
                   "text_visible": r.text_visible, "placed": placed}
            if not own:
                row["off_page"] = True
            rules.append(row)

    out_lines = []
    for n, ln in enumerate(lines, 1):
        items = []
        for b in ln:
            ws = by_base.get(b, [])
            if not any(w.slot == b for w in ws):
                items.append({"t": "empty", "slot": b, "hafs": hafs_by[b].text if b in hafs_by else None})
            for w in ws:
                it = {"t": "word", "slot": w.slot, "text": w.text}
                h = hafs_by.get(w.slot)
                if h is None:
                    it["added"] = True
                elif h.text != w.text:
                    it["hafs"] = h.text
                if is_farsh(w):
                    it["farsh"] = True
                if w.slot in marks:
                    it["marks"] = marks[w.slot]
                items.append(it)
            if b in ends:
                items.append({"t": "ayah", "n": wid(b)[1]})
        out_lines.append({"n": n, "type": "text", "items": items})

    return {"schema": SCHEMA, "rawi": rawi, "layout": layout, "page": page,
            "ref": f"{on_page[0]}-{on_page[-1]}", "ayah_count": "kufi",
            "choice": {k: choice[k] for k in sorted(choice)},
            "lines": out_lines, "rules": rules, "notes": notes}


def page_view(m: Mushaf, rawi: str, page: int, layout: str = "madinah15", choice: dict | None = None, *,
              lines: list[list[str]] | None = None, first: str | None = None, hafs: list[Word] | None = None) -> dict:
    """The page view of `page` for `rawi` (see the module's docstring). `lines`: the page's breaks when already
    known; `first`: the page's first word, for a page render.layout can't start by itself."""
    lines = lines or page_lines(page, layout, first)
    return view(m, rawi, lines, page=page, layout=layout, choice=choice, hafs=hafs)


def dumps(v: dict) -> str:
    return json.dumps(v, ensure_ascii=False, indent=1) + "\n"


def page_words(v: dict) -> list[dict]:
    return [it for ln in v["lines"] for it in ln["items"] if it["t"] == "word"]


# --- the shaping dump ---------------------------------------------------------------------------

def shape_dump(views: dict[str, dict]) -> dict[str, dict]:
    """rāwī → HarfBuzz's plain shaping (hb-madina.otf, no features) of every distinct word text on the page, after
    FONT_MAP. The raw mapped text is shaped: checks.sheets.render's ZWNJ wrapping of the tas-hīl dot letter is not
    applied, and the words that have that letter are listed under `dot_letter` instead."""
    import uharfbuzz as hb

    from checks.sheets.render import _DOT_LETTER, DK

    font_bytes = Path(DK).read_bytes()
    font = hb.Font(hb.Face(hb.Blob(font_bytes)))
    meta = {"file": Path(DK).name, "sha256": hashlib.sha256(font_bytes).hexdigest(), "upem": font.face.upem}
    fmap = {f"U+{k:04X}": f"U+{ord(v):04X}" for k, v in sorted(FONT_MAP.items())}

    def shape(text: str) -> dict:
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
        hb.shape(font, buf, {})
        gl = [{"g": i.codepoint, "cl": i.cluster, "ax": p.x_advance, "dx": p.x_offset, "dy": p.y_offset}
              for i, p in zip(buf.glyph_infos, buf.glyph_positions)]
        return {"glyphs": gl, "advance": sum(g["ax"] for g in gl)}

    out = {}
    for rawi, v in views.items():
        seen: dict[str, dict] = {}
        dot = []
        for it in page_words(v):
            text = it["text"] if it["text"] is not None else it.get("hafs")
            if text is None:
                continue
            if text not in seen:
                mapped = text.translate(FONT_MAP)
                seen[text] = {"text": text, "shaped": mapped, "slots": [], **shape(mapped)}
            seen[text]["slots"].append(it["slot"])
            if _DOT_LETTER.search(text):
                dot.append({"slot": it["slot"], "text": text})
        out[rawi] = {"schema": SCHEMA, "rawi": rawi, "layout": v["layout"], "page": v["page"],
                     "font": meta, "uharfbuzz": hb.__version__, "harfbuzz": hb.version_string(),
                     "shaping": {"features": {}, "cluster_level": "MONOTONE_CHARACTERS",
                                 "segment": "guess_segment_properties", "cl": "code-point index into `shaped`"},
                     "font_map": fmap, "dot_letter": dot, "words": list(seen.values())}
    return out


# --- export -------------------------------------------------------------------------------------

def export(pages: list[int], ruwat: list[str], layout: str = "madinah15", shape: bool = False,
           first: dict[int, str] | None = None) -> list[Path]:
    m = Mushaf()
    written = []
    for p in pages:
        lines = page_lines(p, layout, (first or {}).get(p))
        ref = covering_ref(lines)
        hafs = m.read("hafs", ref, marks=True)
        views = {r: view(m, r, lines, page=p, layout=layout, hafs=hafs,
                         words=hafs if r == "hafs" else None) for r in ruwat}
        d = OUT / layout
        d.mkdir(parents=True, exist_ok=True)
        for r, v in views.items():
            f = d / f"{r}_p{p:03}.json"
            f.write_text(dumps(v), encoding="utf-8")
            written.append(f)
        if shape:
            d = OUT / "shape"
            d.mkdir(parents=True, exist_ok=True)
            for r, v in shape_dump(views).items():
                f = d / f"{r}_p{p:03}.json"
                f.write_text(dumps(v), encoding="utf-8")
                written.append(f)
    return written


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--page", type=int, nargs="+", default=[19])
    ap.add_argument("--ruwat", nargs="+", default=["hafs", "warsh", "susi"])
    ap.add_argument("--all", action="store_true", help="all twenty ruwāt")
    ap.add_argument("--layout", default="madinah15", choices=LAYOUTS)
    ap.add_argument("--first", nargs="*", default=[], metavar="PAGE=SLOT",
                    help="a page's first word, for a page render.layout can't start by itself (e.g. 4=2:17:1)")
    ap.add_argument("--shape-dump", action="store_true", help="also write build/page/shape/")
    a = ap.parse_args(argv)
    ruwat = list(RUWAT) if a.all else a.ruwat
    bad = [r for r in ruwat if r not in RUWAT]
    if bad:
        ap.error(f"unknown ruwāt {bad}")
    first = {int(k): v for k, v in (x.split("=", 1) for x in a.first)}
    for f in export(a.page, ruwat, a.layout, a.shape_dump, first):
        print(f.relative_to(BUILD.parent), f.stat().st_size)


if __name__ == "__main__":
    main()
