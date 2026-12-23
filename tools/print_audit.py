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

- `text`: the rāwī's default waṣl reading of the word, every word of the page the same way: the page read with no
  stop (`page_reads`), so its last word is joined to the next page's first;
  `hafs=` Ḥafṣ's reading of the same word where it differs.
- `farsh`: a farsh place of the rāwī where he does not read the muṣḥaf's base reading; `farsh{a|b}` lists his khulf texts
  (the `farsh:<slot>` choice), the default first.
- `wasl:`: every uṣūl rule at the word, in the default reading, whose (category, value) Ḥafṣ's reading lacks at the
  slot: `cat=chosen[other wujuh]`, `*` after it where the text cannot show it (`text_visible` false). A rule that
  falls on the seam with the next word stands on the word that carries it, as the page view has it.
- `stop:`: how the word reads if the reader stops ON IT (mid-āyah too), printed where it says something: the word has
  a hamzah the stop can change (`Mushaf.stop_results`), or a rule holds at the stop that neither Ḥafṣ's stop on the
  word nor the rāwī's own waṣl rules there have. `label «text»` per stop form in the engine's order (the first is the
  default), then each distinct result the engine derives and gives no label as `(unlabelled) «text»`, `forms=` the
  number of distinct results (labelled or not), `n=` the count of readings of the stop, `rules` those stop-only rules as
  `cat=chosen[other wujuh]`.

**A page and a stop.** The page is read as a run of words, from the āyah before it where that is in the same sūrah
(`page_ref`); a stop on a word is the run of words from one word before its verse in the rāwī's count to the word
(`context_start`: the previous verse's last word, read joined, so that a hamzah that opens the verse is found across the
verse end; none at a sūrah's first word), stopped on it.

Needs pymupdf (the render extras, .venv) for the print images (`--no-images`: the dump only, which needs the model
alone; an existing page view is not exported again). The
books are the PDFs in books/ (gitignored, image-only; tools/print_books.json). Holds no book text.
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mushaf_core.spine import wid, words as spine_words  # noqa: E402
from mushaf_model.statements import load as statements  # noqa: E402
from render.lines import page_lines, text_words  # noqa: E402
from tools import print_sheet as PS  # noqa: E402

OUT = ROOT / "build/print_audit"
WIDTH = 2000          # px, the print images
TOP_END, BOTTOM_START = 0.535, 0.455   # fractions of the print page's height: lines 1-8 and 8-15 overlap on line 8


# --- the page and a stop as runs of words -----------------------------------------------------------------------------

def page_ref(page: int) -> tuple[str, bool]:
    """(ref, stop): the page as a run of words, and whether it ends in a stop, as the page view reads it: begun one āyah
    earlier where that is in the same sūrah (its last word read joined to the page's first), and stopped only where the
    page ends its sūrah, every rāwī's default between two sūrahs joining nothing."""
    words = [w for line in text_words(page_lines(page)) for w in line]
    s, a, _ = wid(words[0])
    end, last, _ = wid(words[-1])
    return f"{s}:{max(a - 1, 1)}:1-{words[-1]}", f"{end}:{last + 1}:1" not in spine_words()


def verse_start(slots: list, k: int, ends: frozenset) -> int:
    """The index in `slots` where the rāwī's verse holding slot k begins: after the nearest earlier slot his numbering
    ends a verse on (render.numbering.ends), else the first."""
    j = k
    while j > 0 and slots[j - 1].rstrip("abcdefgh") not in ends:
        j -= 1
    return j


def context_start(slots: list, k: int, ends: frozenset) -> int:
    """Where a stop on slot k is read from: one word before its verse (the previous verse's last word, read joined to
    the verse's first), so that a first word opening with a hamzah after a sākin or tanwīn is found across the verse
    end; at a sūrah's first word, or the first of `slots`, the verse's own start."""
    j = verse_start(slots, k, ends)
    if j > 0 and slots[j - 1].split(":")[0] == slots[k].split(":")[0]:
        return j - 1
    return j


def forms_at(m, rawi: str, ref: str) -> list[tuple[str, str]]:
    """[(label, text)] of the word the passage stops on under each of the rāwī's stop forms, the default first; the one
    form where he chooses none."""
    labels = m.choices(rawi, ref, stop=True).get("waqf")
    if not labels:
        w = m.read(rawi, ref, stop=True)[-1]
        return [(w.waqf, w.text)]

    def text(label):
        try:
            return m.read(rawi, ref, {"waqf": label}, stop=True)[-1].text
        except ValueError:      # refused with the other choices at their default: shown, not hidden
            return "?refused"
    return [(label, text(label)) for label in labels]


def stop_rules(m, rawi: str, ref: str, slot: str) -> list[tuple[str, list]]:
    """[(category, values, the default first)] of what the rules ask at the word `slot`, the passage stopped."""
    ch = m.choices(rawi, ref, stop=True)
    out = []
    for at, key in m.sites(rawi, ref, stop=True):
        if at == slot:
            cat = key.split("@")[0]
            out.append((cat, list(ch.get(key) or statements().values(rawi, cat, slot))))
    return out


def stop_at(m, rawi: str, slots: list, slot: str, wasl_keys: set, ends: frozenset):
    """The stop on `slot`, one of the rāwī's `slots`: None where it says nothing (no hamzah the stop can change, no
    stop-only rule), else {"forms": [(label, text)], "unlabelled": [text], "distinct", "n", "rules": [(cat, chosen,
    others)]}. `wasl_keys`: the (category, value) of the rāwī's own waṣl rules on the word."""
    ref = f"{slots[context_start(slots, slots.index(slot), ends)]}-{slot}"
    seen = wasl_keys | {(cat, vals[0]) for cat, vals in stop_rules(m, "hafs", ref, slot)}
    rules = []
    for cat, (v, *others) in stop_rules(m, rawi, ref, slot):
        if (cat, v) not in seen:
            seen.add((cat, v))
            rules.append((cat, v, others))
    info: dict = {"forms": [], "unlabelled": [], "distinct": None, "n": None, "rules": rules}
    got = m.stop_results(rawi, ref)
    if got:
        info["forms"] = forms_at(m, rawi, ref)
        info["distinct"] = len(got["results"])
        info["unlabelled"] = [r["text"] for r in got["results"] if not r["labels"]]
        info["n"] = got["count"]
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
    """(rāwī's words, Ḥafṣ's) by slot, each read over `ref` with no stop: every word of the page, its last too, is read
    as any word is, joined to the one after it."""
    return ({w.slot: w for w in m.read(rawi, ref, stop=False)}, {w.slot: w for w in m.read("hafs", ref, stop=False)})


def dump_page(rawi: str, page: int, m=None) -> str:
    """The text of pNNN.txt for the page."""
    from mushaf_model.api import Mushaf
    from render import numbering
    m = m or Mushaf()
    PS.ensure_view(rawi, page)
    view = json.loads((PS.VIEWS / f"{rawi}_p{page:03d}.json").read_text(encoding="utf-8"))
    ref, stop = page_ref(page)
    words, hwords = page_reads(m, rawi, ref)
    slots = m.span(rawi, ref)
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
                row.append("farsh{" + " | ".join(re.sub(r" \+\w+@\S+$", "", k) for k in ts) + "}")   # (no feature)
            else:
                row.append("farsh" + ("" if w.source != "none" else "(no written text)"))
        hr = {(r.cat, r.chosen) for r in (hw.rules if hw else [])}
        diff = [r for r in w.rules if (r.cat, r.chosen) not in hr]
        if diff:
            row.append("wasl: " + ", ".join(fmt_rule(r.cat, r.chosen, [v for v in r.wujuh if v != r.chosen],
                                                    r.text_visible) for r in diff))
        info = stop_at(m, rawi, slots, slot, {(r.cat, r.chosen) for r in w.rules}, ends)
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
