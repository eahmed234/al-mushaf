"""The printed muṣḥaf's page beside a text dump of what our engine reads on it: the by-eye audit of the engine against
the print, word by word (the print marks on every word how the rāwī differs from Ḥafṣ in waṣl, and how the word is
read if stopped on: above all the stop on a hamzah, mid-āyah too).

    .venv/bin/python -I tools/print_audit.py RAWI PAGE [PAGE ...]    (from the repo root)
    .venv/bin/python -I tools/print_audit.py RAWI --pages A-B [--jobs N] [--no-images]
        → build/print_audit/{rawi}/pNNN.txt         the engine's dump of the page, one row per word, in its 15 lines
        → build/print_audit/{rawi}/pNNN_top.png     the PRINT page (side margin with its notes included), lines 1-8
        → build/print_audit/{rawi}/pNNN_bottom.png  the same, lines 8-15 (the two overlap on line 8)

**The dump** (line breaks from the page view, build/page/madinah15/{rawi}_pNNN.json, exported when missing as
tools/print_sheet.py does). A row, in reading order, numbered within the line:

    L.N  slot  text  [hafs=…]  [farsh …]  [wasl: …]  [stop: …]

- `text`: the rāwī's default waṣl reading of the word, every word of the page the same way: the page's span read on
  into the next verse with no stop (`page_reads`), so the page's last word is joined to the next page's first;
  `hafs=` Ḥafṣ's reading of the same word where it differs.
- `farsh`: a farsh place of the rāwī where he does not read the muṣḥaf's base reading; `farsh{a|b}` lists his khulf texts
  (the `farsh:<slot>` choice), the default first.
- `wasl:`: every uṣūl rule at the word, in the default reading, whose (category, value) Ḥafṣ's reading lacks at the
  slot: `cat=chosen[other wujuh]`, `*` after it where the text cannot show it (`text_visible` false). A rule that
  falls on the seam with the next word stands on the word that carries it, as the page view has it.
- `stop:`: how the word reads if the reader stops ON IT (mid-āyah too), printed where it says something: the word has
  a hamzah the stop can change (waqf.spots under the rāwī's scope, the `initial` class included), or a rule holds at
  the stop that neither Ḥafṣ's stop on the word nor the rāwī's own waṣl rules there have. `label «text»` per stop form
  in the engine's order (the first is the default), then each distinct result the engine derives and gives no label
  as `(unlabelled) «text»`, `forms=` the number of distinct results (labelled or not), `n=` the count of readings of
  the stop (waqf.count), `rules` those stop-only rules as `cat=chosen[other wujuh]`.

**A stop in the middle of an āyah.** The facade reads whole āyahs and stops on the span's last slot. Here the span of
the page (render.page.page_span) is read once as the model reads it (span.read), and for a word the span is cut after
it from one word before its verse in the rāwī's count (`context_start`: the previous verse's last word, read
joined, so that the `initial` class is found across a verse end; none at a sūrah's first word) (`cut`: dataclasses.replace on the Span, its slots, texts, farsh and
sub cut, the context word the spine's next, the stop the word): the same Span the facade builds for a span ending
there, so the previous word's context is right. The choices of the cut are choices.of's with that Span (`of_cut`),
the stop forms choices.stop_forms' with the word before given to waqf.spots (`stop_forms`: the `initial` class reads it;
without a word before it is choices.stop_forms exactly), and the form's text is the one choices.read writes
(`_run` with the form given to the waqf stratum, write.write with the spine's signs).

Needs pymupdf (the render extras, .venv) for the print images (`--no-images`: the dump only, which needs the model
alone; an existing page view is not exported again). The
books are the PDFs in books/ (gitignored, image-only; tools/print_books.json). Holds no book text.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import multiprocessing as mp
import os
import sys
import time
from bisect import bisect_left
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import print_sheet as PS  # noqa: E402

OUT = ROOT / "build/print_audit"
WIDTH = 2000          # px, the print images
TOP_END, BOTTOM_START = 0.535, 0.455   # fractions of the print page's height: lines 1-8 and 8-15 overlap on line 8


# --- the cut span -----------------------------------------------------------------------------------------------------

def _spine_next(slot: str):
    """The spine word after a slot's spine word (span.read's `nxt`), None at the Qurʾān's end."""
    from mushaf_model import span as SP
    order, pos = SP._order()
    i = pos[slot.rstrip(SP.SUFFIX)]
    return order[i + 1] if i + 1 < len(order) else None


def read_span(rawi: str, ref: str):
    """The rāwī's whole span as span.read reads it, the word after it joined (`stop` False): the Span every cut is
    made from."""
    from mushaf_model import span as SP
    return SP.read(rawi, ref, stop=False)


def cut(P, k: int, start: int = 0):
    """The Span of P's slots `start`..`k`, stopped on slot k: the Span span.read builds for a span that ends there
    (its context the spine's next word, its stop the last slot), made by dataclasses.replace, the engine untouched."""
    if not 0 <= start <= k < len(P.slots):
        raise ValueError(f"cut {start}..{k} is outside the span's {len(P.slots)} slots")
    sl = P.slots[start:k + 1]
    keep = set(sl)
    return dataclasses.replace(
        P, slots=sl, context=_spine_next(sl[-1]), stop=sl[-1], texts=list(P.texts[start:k + 1]),
        farsh={s: v for s, v in P.farsh.items() if s in keep}, sub={s: v for s, v in P.sub.items() if s in keep},
        chosen={s: v for s, v in P.chosen.items() if s in keep},
        keys={q: v for q, v in P.keys.items() if q[6:] in keep})


def verse_start(P, k: int, ends: frozenset) -> int:
    """The index in P.slots where the rāwī's verse holding slot k begins: after the nearest earlier slot his numbering
    ends a verse on (render.numbering.ends), else the span's start."""
    from mushaf_model.span import SUFFIX
    j = k
    while j > 0 and P.slots[j - 1].rstrip(SUFFIX) not in ends:
        j -= 1
    return j


def context_start(P, k: int, ends: frozenset) -> int:
    """Where the cut for slot k begins: one word before its verse (the previous verse's last word, read joined to the
    verse's first), so that a first word opening with a hamzah after a sākin or tanwīn is found across the verse end
    (`waqf.initial_spot`); at a sūrah's first word, or the span's start, the verse's own start."""
    from mushaf_model.span import wid
    j = verse_start(P, k, ends)
    if j > 0 and wid(P.slots[j - 1].rstrip("abcdefgh"))[0] == wid(P.slots[k].rstrip("abcdefgh"))[0]:
        return j - 1
    return j


def back_ref(ref: str) -> str:
    """`ref` begun one āyah earlier in its sūrah (none before a sūrah's first āyah): the span the cuts are made from."""
    from mushaf_model.span import parse_ref
    (s1, a1), (s2, a2) = parse_ref(ref)
    return f"{s1}:{max(a1 - 1, 1)}-{s2}:{a2}"


def forward_ref(rawi: str, ref: str) -> str:
    """`ref` ended at the āyah after it (the word after the span's last is then read on, not stopped on): where a page's
    last word is read as any word is. `ref` itself where nothing follows."""
    from mushaf_model import span as SP
    from mushaf_model.span import parse_ref
    last = SP.span(rawi, ref)[-1]
    nxt = _spine_next(last)
    if nxt is None:
        return ref
    (s1, a1), _ = parse_ref(ref)
    s2, a2, _ = SP.wid(nxt)
    return f"{s1}:{a1}-{s2}:{a2}"


def of_cut(rawi: str, P, ref: str, stop):
    """choices.of for a Span made by `cut` (choices.of's body, SP.read left out): the Choices, the stop word's forms
    those of `stop_forms`. `ref` and `stop` are the span's, as choices.of takes them."""
    from mushaf_model import choices as CH
    from mushaf_model.relations import load as relations
    from mushaf_model.statements import load as statements
    S = statements()
    ws, p, hits = CH._run(P, rawi, {})
    keep = [s for s in p.sites if CH.keeps(s, P, p, ref, stop)]
    keep.sort(key=lambda s: CH.sort_key(s, S.keys))
    avail: dict = {}
    for s in keep:
        a = s.answer
        if a.key not in avail:
            avail[a.key] = {v: CH._cite(a.statement, rawi, v) for v in a.values}
    C = CH.Choices(rawi, ref, P, keep, avail, {}, dict(P.keys), [], hits=hits)
    C._stop = stop
    C.tied = relations().tied(rawi, list(avail), {q: list(v) for q, v in avail.items()}, C.tag_sites())
    scope = None
    prev = None
    if P.stop_word:
        k = P.slots.index(P.stop_word)
        C.stop_text = ws[k]
        scope = p.answer("waqf_hamz", k).values[0]
        prev = ws[k - 1] if k > 0 else None
        C.forms = stop_forms(ws[k], scope, rawi, prev)
    return C, ws, p, scope, prev


def stop_forms(segs, scope: str, rawi: str, prev=None) -> list[tuple[str, tuple]]:
    """choices.stop_forms with `prev`, the word before (read joined), given to waqf.spots and waqf.combos: the
    `initial` class (a word opening with a hamzah after a sākin) reads it, as the waqf rules do (Ctx.prv). With no word
    before, or none that makes an initial spot, the same list choices.stop_forms gives."""
    from mushaf_model import waqf as Q
    from mushaf_model.relations import load as relations
    if not segs or scope == "none":
        return []
    if not Q.spots(segs, scope, prev):
        return [("tahqiq", ())]
    R = relations()
    out, seen = [], set()
    for c in Q.combos(segs, scope, prev=prev, **Q.ALL_OPTIONS):
        lab = Q.label(tuple(d for _, d in c))
        if lab is None or lab in seen:
            continue
        if any(x.kind == "equality" for x in R.check(rawi, {}, scope="span", span=[], waqf=c)):
            continue
        seen.add(lab)
        out.append((lab, c))
    return out


def form_texts(rawi: str, P, C, forms) -> dict[str, str]:
    """label → the stop word as choices.read writes it under that stop form (default selection)."""
    from mushaf_model import choices as CH
    from mushaf_model.signs import spine
    from mushaf_model.write import write
    r = C.resolve({})
    sg = spine()
    k = P.slots.index(P.stop_word)
    out = {}
    for lab, _ in forms:
        try:
            ws, _, _ = CH._run(P, rawi, dict(r.selection), waqf={P.stop_word: lab}, upto_stop=False)
            out[lab] = write(ws[k], sg.get(P.stop_word))
        except Exception as e:   # a form the rules cannot give: shown, not hidden
            out[lab] = f"?{type(e).__name__}"
    return out


# --- what a stop on one word says ---------------------------------------------------------------------------------------

def stop_only_rules(C, p, k: int, wasl_keys: set, hafs_keys: set) -> list[tuple[str, str, list]]:
    """The choice-key sites of the stop word in the cut (a stop's rules), as (category, chosen, other values), less
    those Ḥafṣ's stop on the same word has and the rāwī's own waṣl rules there have (both as (category, value))."""
    out, seen = [], set()
    for s in C.sites:
        if s.i != k:
            continue
        a = s.answer
        vals = list(C.avail.get(a.key, a.values))
        cat, v = a.base, vals[0]
        if (cat, v) in wasl_keys or (cat, v) in hafs_keys or (cat, v) in seen:
            continue
        seen.add((cat, v))
        out.append((cat, v, vals[1:]))
    return out


def forms_at(rawi: str, P0, k: int, start: int, ref: str, stop) -> list[tuple[str, str]]:
    """[(label, written text)] of the stop forms of slot k of the span P0 cut from index `start`, the engine's order,
    the first the default; [] where the rāwī chooses no stop form there."""
    P = cut(P0, k, start)
    C = of_cut(rawi, P, ref, stop)[0]
    if not P.stop_word:
        return []
    texts = form_texts(rawi, P, C, C.forms)
    return [(lab, texts[lab]) for lab, _ in C.forms]


def stop_at(rawi: str, P0, H0, slot: str, ref: str, stop, wasl_keys: set, ends: frozenset):
    """The stop on `slot` of the span P0 (H0: Ḥafṣ's span, his stop is the one compared): None where it says nothing
    (no hamzah the stop can change, no stop-only rule), else {"forms": [(label, text)], "n": count, "rules":
    [(cat, chosen, others)]}. `wasl_keys`: the (category, value) of the rāwī's own waṣl rules on the word."""
    from mushaf_model import span as SP
    from mushaf_model import waqf as Q
    k = P0.slots.index(slot)
    start = context_start(P0, k, ends)
    P = cut(P0, k, start)
    C, ws, p, scope, prev = of_cut(rawi, P, ref, stop)
    kk = len(P.slots) - 1
    hk: set = set()
    if slot in H0.slots:   # (a slot Ḥafṣ lacks has no stop of his to compare)
        order = {s: i for i, s in enumerate(SP.all_slots())}
        hs = bisect_left([order[s] for s in H0.slots], order[P0.slots[start]])
        HP = cut(H0, H0.slots.index(slot), hs)
        HC = of_cut("hafs", HP, ref, stop)[0]
        hk = {(s.answer.base, list(HC.avail.get(s.answer.key, s.answer.values))[0]) for s in HC.sites
              if s.i == len(HP.slots) - 1}
    rules = stop_only_rules(C, p, kk, wasl_keys, hk)
    info: dict = {"forms": [], "unlabelled": [], "distinct": None, "n": None, "rules": rules}
    if P.stop_word and scope not in (None, "none") and Q.spots(ws[kk], scope, prev):
        from mushaf_model.signs import spine
        from mushaf_model.write import write
        texts = form_texts(rawi, P, C, C.forms)
        info["forms"] = [(lab, texts[lab]) for lab, _ in C.forms]
        # what the engine derives and gives no label: each distinct result with no labelled derivation behind it
        results = Q.forms(ws[kk], scope, prev=prev, **Q.ALL_OPTIONS)
        info["distinct"] = len(results)
        info["unlabelled"] = [write(r.segments, spine().get(slot)) for r in results if not r.labels]
        info["n"] = Q.count(ws[kk], scope, prev=prev)
    return info if (info["forms"] or rules) else None


# --- the dump -----------------------------------------------------------------------------------------------------------

def fmt_rule(cat: str, chosen: str, others: list, visible: bool = True) -> str:
    return f"{cat}={chosen}" + (f"[{'|'.join(others)}]" if others else "") + ("" if visible else "*")


def fmt_stop(info: dict) -> str:
    parts = [f"{lab} «{t}»" for lab, t in info["forms"]] + [f"(unlabelled) «{t}»" for t in info["unlabelled"]]
    out = "; ".join(parts)
    if info["n"] is not None:
        out += f" forms={info['distinct']} n={info['n']}"
    if info["rules"]:
        out += (" " if out else "") + "rules " + ",".join(fmt_rule(*r) for r in info["rules"])
    return out


def page_words(view: dict) -> list[tuple[int, int, dict]]:
    """[(line, position in the line, item)] of the view's text lines: words, empty slots and verse ends, in order."""
    out = []
    for ln in view["lines"]:
        if ln["type"] != "text":
            continue
        k = 0
        for it in ln["items"]:
            if it["t"] in ("word", "empty"):
                k += 1
                out.append((ln["n"], k, it))
            elif it["t"] == "ayah":
                out.append((ln["n"], 0, it))
    return out


def page_reads(m, rawi: str, ref: str) -> tuple[dict, dict]:
    """(rāwī's words, Ḥafṣ's) by slot, each read over `forward_ref(ref)` with no stop: every word of the page, its last
    too, is read as any word is, joined to the one after it (the next page's first for the last)."""
    fr = forward_ref(rawi, ref)
    return ({w.slot: w for w in m.read(rawi, fr, stop=False)}, {w.slot: w for w in m.read("hafs", fr, stop=False)})


def dump_page(rawi: str, page: int, m=None) -> str:
    """The text of pNNN.txt for the page."""
    from mushaf_model.api import Mushaf
    from mushaf_model import span as SP
    from render import numbering
    from render import page as RP
    m = m or Mushaf()
    PS.ensure_view(rawi, page)
    view = json.loads((PS.VIEWS / f"{rawi}_p{page:03d}.json").read_text(encoding="utf-8"))
    lines = RP.page_lines(page)
    ref, stop = RP.page_span(rawi, lines)
    words, hwords = page_reads(m, rawi, ref)
    cref = back_ref(ref)
    P0 = read_span(rawi, cref)
    H0 = read_span("hafs", cref)
    ends = numbering.ends(rawi)
    out = [f"print_audit  rawi={rawi}  page={page}  ref={ref} stop={stop}  count={view['ayah_count']}",
           "row: L.N slot text [hafs=Ḥafṣ's text] [farsh] [wasl: cat=chosen[other wujuh] *=not shown in the text]",
           "     [stop: label «text» ... (unlabelled) «text» forms=distinct results n=count rules cat=chosen[others]]",
           "     (stop = reader stops ON this word; printed where it has a hamzah the stop changes, or a rule only the",
           "     stop has; first form = default; unlabelled = derived by the engine, no stop-form label)",
           "-" * 100]
    for ln, k, it in page_words(view):
        if it["t"] == "ayah":
            out.append(f"{ln:>2}.-  ---- end of verse {it['n']} ({it['slot']}) ----")
            continue
        slot = it["slot"]
        if it["t"] == "empty":
            out.append(f"{ln:>2}.{k}  {slot}  (none for {rawi}; hafs={it.get('hafs')})")
            continue
        w, hw = words[slot], hwords.get(slot)
        row = [f"{ln:>2}.{k}  {slot}  {w.text}"]
        if hw is not None and hw.text != w.text:
            row.append(f"hafs={hw.text}")
        elif hw is None:
            row.append("hafs=(no such word)")
        if any(not o["base"] for o in w.farsh) or w.source != "hafs":
            ts = m.farsh_texts(rawi, slot)
            if len(ts) > 1:
                row.append("farsh{" + " | ".join(SP.groups(rawi, slot)[g]["text"] for g in ts) + "}")
            else:
                row.append("farsh" + ("" if w.source != "none" else "(no written text)"))
        hr = {(r.cat, r.chosen) for r in (hw.rules if hw else [])}
        diff = [r for r in w.rules if (r.cat, r.chosen) not in hr]
        if diff:
            row.append("wasl: " + ", ".join(fmt_rule(r.cat, r.chosen, [v for v in r.wujuh if v != r.chosen],
                                                    r.text_visible) for r in diff))
        info = stop_at(rawi, P0, H0, slot, cref, stop, {(r.cat, r.chosen) for r in w.rules}, ends)
        if info:
            row.append("stop: " + fmt_stop(info))
        out.append("  ".join(row))
    return "\n".join(out) + "\n"


# --- the print images -----------------------------------------------------------------------------------------------------

def print_halves(rawi: str, page: int, outdir: Path, data: dict | None = None, book_id: str | None = None):
    """pNNN_top.png and pNNN_bottom.png: the print's page, its margin included, `WIDTH` px wide, lines 1-8 and 8-15."""
    import pymupdf
    data = data or PS.load_map()
    books = data["books"]
    bid = book_id or PS.book_of(rawi, books)
    book = books[bid]
    doc = PS.open_pdf(book)
    p = doc[PS.pdf_page(book, page, data["last_page"])]
    s = WIDTH / p.rect.width
    H = p.rect.height
    paths = []
    for name, (y0, y1) in (("top", (0.0, TOP_END)), ("bottom", (BOTTOM_START, 1.0))):
        clip = pymupdf.Rect(0, H * y0, p.rect.width, H * y1)
        path = outdir / f"p{page:03d}_{name}.png"
        p.get_pixmap(matrix=pymupdf.Matrix(s, s), clip=clip).save(path)
        paths.append(path)
    return paths


def audit_page(rawi: str, page: int, book_id: str | None = None, images: bool = True) -> tuple[Path, float]:
    outdir = OUT / rawi
    outdir.mkdir(parents=True, exist_ok=True)
    t = time.time()
    txt = outdir / f"p{page:03d}.txt"
    txt.write_text(dump_page(rawi, page), encoding="utf-8")
    if images:
        print_halves(rawi, page, outdir, book_id=book_id)
    return txt, time.time() - t


def _job(a):
    rawi, page, book_id, images = a
    try:
        return page, audit_page(rawi, page, book_id, images), None
    except PS.Missing as e:
        return page, None, str(e)


def parse_pages(specs: list[str], pages: str | None) -> list[int]:
    out = [int(x) for x in specs]
    if pages:
        a, _, b = pages.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return sorted(set(out))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rawi")
    ap.add_argument("pages", nargs="*")
    ap.add_argument("--pages", dest="range", metavar="A-B", help="a range of pages")
    ap.add_argument("--jobs", type=int, default=7, help="pages in parallel (default 7)")
    ap.add_argument("--book", help="book id from tools/print_books.json (default: the rāwī's main-text book)")
    ap.add_argument("--no-images", action="store_true", help="write the text dump only (no print images, no pymupdf)")
    a = ap.parse_args(argv)
    try:
        if not a.no_images:
            import pymupdf  # noqa: F401
    except ImportError:
        print(f"needs pymupdf: run it as {PS.VENV_PY} -I tools/print_audit.py ...", file=sys.stderr)
        return 2
    pages = parse_pages(a.pages, a.range)
    if not pages:
        ap.error("give RAWI PAGE [PAGE ...] or --pages A-B")
    for p in pages:   # the views first, one process (each export starts the model)
        try:
            PS.ensure_view(a.rawi, p)
        except PS.Missing as e:
            print(f"print_audit: {e}", file=sys.stderr)
            return 1
    jobs = [(a.rawi, p, a.book, not a.no_images) for p in pages]
    n = max(1, min(a.jobs, 7, len(jobs)))
    res = [_job(j) for j in jobs] if n == 1 else mp.get_context("fork").Pool(n).map(_job, jobs, chunksize=1)
    bad = 0
    for page, ok, err in res:
        if err:
            bad += 1
            print(f"print_audit: page {page}: {err}", file=sys.stderr)
        else:
            print(f"{ok[0]}  ({ok[1]:.1f} s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
