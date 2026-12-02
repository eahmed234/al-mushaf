"""Coverage of the books' matn by the extraction: every verse of the Shāṭibiyyah (al-Wāfī) or the Durrah
(al-Īḍāḥ) whose commentary produced no kept row (STATUS, the plan of 2026-12-01, step 2).

    python3 -m pipeline.coverage [--book wafi idah] [--pages 199-269] [--rows farsh|rules] [--out FILE]

Rows are the extraction outputs the data was built from: pipeline/out/farsh/{book}/pNNN.json (read by
pipeline.farsh_books) or, with `--rows rules`, pipeline/out/rules/{book}/pNNN.json (the uṣūl chapters,
pipeline.rules). Each kept row's quote is located on its page as pipeline.validate does (`span`: [page,
start, end], offsets into the page's squashed text; the next page's start counts). Default pages: those
the run has output for.

The matn is found per book (the two print it differently):
  al-Wāfī   each verse is a paragraph that opens with its number ("٥١ - وضمك أولى …", "100 - …"), its
            commentary on the same paragraph and after it; a verse whose number the OCR lost isn't seen
            (its commentary then counts for the verse before).
  al-Īḍāḥ   each verse is two short, fully vowelled half-lines on lines of their own (sometimes numbered),
            above the commentary; the footnotes at the page's foot (from the first "(١)" line) quote the
            Shāṭibiyyah and are not matn.
A run of verses with no commentary between them (al-Wāfī's ٥١-٥٤ on p. 213, al-Īḍāḥ's two verses
on p. 239) is one unit: its commentary follows the last. A unit's commentary runs to the next unit,
across pages. A unit no kept row's span falls in is uncovered. Expect false positives: a verse that
only states a transition or a rule classed elsewhere, or a unit whose verse number the OCR garbled.

Reports give the page, the verse number (if printed) and the verse's first two words, never more.

Explained items (`data/coverage_explained.yaml`, tracked; page, verse, reason, no book text): every item read on its page
and found to need no row (an introduction, a verse of praise, a rule another row or a data/usul table already carries, a verse
whose rows fall in the next unit, a later sūrah's word …). The report lists them apart from the open items, and the summary
counts open ones only (`open` in the line it prints). An entry names the item as the report does: `book`, `rows`, `kind`
(unit | statement | unplaced), `page` (the unit's page), `verse` (its printed number, null when none), and for a statement or
an unplaced statement `at` (its page) and `n` (its place among the unit's statements, 1-based).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from tools import book

from .validate import locate, pages as squashed, squash

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "pipeline" / "out"
EXPLAINED = ROOT / "data" / "coverage_explained.yaml"


def explained(path: Path = EXPLAINED) -> dict[tuple, dict]:
    """(book, rows, kind, page, verse, at, n) → the entry."""
    import yaml
    if not path.exists():
        return {}
    out = {}
    for e in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
        k = (e["book"], e["rows"], e["kind"], e["page"], e.get("verse"), e.get("at"), e.get("n"))
        if k in out:  # two units with one key (the OCR printed one number twice, wafi 129): one reason each, both kept
            out[k] = {**out[k], "reason": out[k]["reason"] + " / " + e["reason"]}
            continue
        out[k] = e
    return out


def item_key(book: str, rows: str, kind: str, u: dict, x: dict | None = None, n: int | None = None) -> tuple:
    return (book, rows, kind, u["page"], u["number"], x["page"] if x else None, n)
DIGITS = "0-9٠-٩۰-۹"
TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
                      "01234567890123456789")
HARAKAT = re.compile("[ً-ْ]")
LETTERS = re.compile("[ء-ي]")
# al-Wāfī: a verse number at the start of a paragraph (or after another verse), a dash after it
WAFI_VERSE = re.compile(rf"(?:^|(?<=\s))([{DIGITS}]{{1,3}})\s?[-ـ–]\s?(?=[ء-يً-ْ])", re.M)
NOTE = re.compile(rf"^\s*\(\s*[{DIGITS}]{{1,2}}\s*\)")


def run_pages(rows: str, slug: str) -> list[int]:
    return sorted(int(f.stem[1:]) for f in (OUT / rows / slug).glob("p*.json"))


def spans(rows: str, slug: str, pgs: list[int]) -> list[list[int]]:
    """[page, start, end] of every kept row's quote (pipeline.validate.locate; a row whose quote
    isn't found once is the validator's reject and gives nothing)."""
    return [sp for sp, _ in located(rows, slug, pgs)]


def located(rows: str, slug: str, pgs: list[int]) -> list[tuple[list[int], dict]]:
    out = []
    for p in pgs:
        f = OUT / rows / slug / f"p{p:03d}.json"
        if not f.exists():
            continue
        for r in json.loads(f.read_text(encoding="utf-8")).get("rows", []):
            if r.get("quote") and (sp := locate(slug, p, r["quote"])):
                out.append((sp, {**r, "book": slug, "page": p}))
    return out


def placed(r: dict) -> bool:
    """A farsh row pipeline.farsh_books places somewhere in its own sūrah (its pins, else its anchor).
    combine() leaves a "listed" or "all" row that has no place there without a word (it expects another
    sūrah's table to take it), so a row the anchor can't place is lost silently."""
    from .farsh_books import _pin, anchor
    if not r.get("sura") or r.get("where") == "here":
        return True  # combine() reports a "here" row it can't place (problems: unanchored)
    try:
        return bool(_pin(r, r["sura"]) or anchor(r, r["sura"]))
    except (KeyError, ValueError, TypeError):
        return True


def _first_words(s: str, n: int = 2) -> str:
    ws = [w for w in re.sub(rf"[{DIGITS}\-ـ–().,:«»]", " ", s).split() if LETTERS.search(w)]
    return " ".join(ws[:n])


def wafi_verses(page: int) -> list[dict]:
    """[{page, at, number, words}] in the page's squashed text."""
    text = squashed("wafi")[page]
    out = []
    for m in WAFI_VERSE.finditer(text):
        n = int(m.group(1).translate(TRANS))
        if n == 0 or n > 400:
            continue
        out.append({"page": page, "at": m.start(), "number": n, "words": _first_words(text[m.end():m.end() + 60])})
    return out


def _verse_line(line: str) -> bool:
    """A half-line of the Durrah: short, nearly every letter vowelled, not a quotation of the muṣḥaf."""
    numbered = re.match(rf"^\s*[{DIGITS}]{{1,3}}\s*[-–]", line)
    s = re.sub(rf"^[{DIGITS}]{{1,3}}\s*[-–]\s*", "", line.strip())
    letters = len(LETTERS.findall(s))
    if not (8 <= letters <= 45) or re.search("[﴾﴿\\[\\]():]|﴿|﴾", s):
        return False
    if re.match(r"^و?(?:قرأ|قوله|يعني|أي|المعنى)", s):
        return False
    return len(HARAKAT.findall(s)) >= (0.35 if numbered else 0.6) * letters  # a numbered line: the OCR drops marks


def idah_verses(page: int) -> list[dict]:
    """[{page, at, number, words, lines}]: one per run of verse half-lines above the footnotes."""
    raw = book.pages("idah")[page]
    text = squashed("idah")[page]
    out, pos, run = [], 0, None
    for line in raw.splitlines():
        if NOTE.match(line):
            break  # the footnotes
        sq = squash(line)
        if not sq:
            continue
        k = text.find(sq, pos)
        if k < 0:
            continue
        pos = k + len(sq)
        if _verse_line(line):
            if run is None:
                m = re.match(rf"^\s*([{DIGITS}]{{1,3}})\s*[-–]", line)
                run = {"page": page, "at": k, "number": int(m.group(1).translate(TRANS)) if m else None,
                       "words": _first_words(line), "lines": 0}
                out.append(run)
            run["lines"] += 1
        elif len(LETTERS.findall(line)) > 3:
            run = None
    return out


def units(slug: str, pgs: list[int]) -> list[dict]:
    """The book's matn units over the pages, in order, each with where its commentary ends: [{page, at,
    number, words, verses, end: (page, offset)}]. al-Wāfī's verses with no commentary between them are
    joined (a unit's own text shorter than a verse and with no قرأ)."""
    vs = []
    for p in pgs:
        vs += wafi_verses(p) if slug == "wafi" else idah_verses(p)
    for v in vs:
        v["verses"] = max(1, v.get("lines", 2) // 2) if slug == "idah" else 1
    text = squashed(slug)
    out: list[dict] = []
    have = set(pgs)
    for i, v in enumerate(vs):
        nxt = vs[i + 1] if i + 1 < len(vs) else None
        last = v["page"]
        while last + 1 in have and (nxt is None or last + 1 < nxt["page"]):
            last += 1  # the commentary runs on over the pages the run has, not over a gap
        v["end"] = (nxt["page"], nxt["at"]) if nxt and nxt["page"] <= last + 1 else (last + 1, 0)
        if slug == "wafi" and out:
            prev = out[-1]
            if prev["page"] == v["page"]:
                own = text[v["page"]][prev["at"]:v["at"]]
                if len(own) < 130 and not re.search("قرأ|قرا ", own):
                    prev["end"] = v["end"]
                    prev["verses"] += 1
                    prev.setdefault("joined", []).append(v["number"])
                    continue
        out.append(v)
    return out


# a statement of who reads how opens with قرأ; "وقرأ الباقون / غيره …" goes on with the same one
STATEMENT = re.compile(r"(?:^|(?<=[\s.:،]))و?قرأ(?:ه|ها|هما)?\b(?!\s*:?\s*(?:الباقون|غيره|غيرهما|غيرهم|الجميع|الآخرون|سائر|بقية))")


def statements(slug: str, u: dict) -> list[tuple[int, int, int]]:
    """(page, start, end) of each قرأ statement in the unit's commentary (al-Īḍāḥ: above its footnotes)."""
    text = squashed(slug)
    out = []
    p, at = u["page"], u["at"]
    while (p, at) < u["end"] and p < len(text):
        stop = u["end"][1] if p == u["end"][0] else len(text[p])
        body = text[p][:stop]
        if slug == "idah":
            m = re.search(rf"(?:^|\s)\(\s*[{DIGITS}]{{1,2}}\s*\)\s*(?:قال|وكذا|والباقي|و?خلف|أي|يعني|وأبو|وهو|انظر|راجع)", body[at:])
            if m:
                body = body[:at + m.start()]
        starts = [m.start() for m in STATEMENT.finditer(body, at)]
        for k, s in enumerate(starts):
            out.append((p, s, starts[k + 1] if k + 1 < len(starts) else len(body)))
        p, at = p + 1, 0
    return out


def _norm_words(ws) -> frozenset:
    import re
    return frozenset(re.sub("[^\u0621-\u064a]", "", str(w)) for w in ws or [])


def rule_placed(r: dict) -> bool:
    """An uṣūl row that names words (scope "listed") reaches the engine only through a data/usul listed entry with places
    (pipeline.anchor); one whose entry the anchor could not place applies nowhere, which the coverage had counted as covered
    (Khalaf's naql in وسل / فسل, idah 120-121: batch 2 audit). A general row (no words) is the table's case: covered."""
    if r.get("scope") != "listed" or not r.get("words") or not r.get("category"):
        return True
    from mushaf_data.usul_tables import tables
    t = tables().get(r["category"]) or {}
    want = _norm_words(r["words"])
    hits = [e for e in t.get("listed") or [] if _norm_words(e.get("words")) & want]
    return not hits or any(e.get("places") for e in hits)  # (no entry with its words: a row the merge left out; judged elsewhere)


def coverage(slug: str, pgs: list[int], rows: str = "farsh", loc: list | None = None) -> dict:
    """`loc`: [(span, row)] standing in for the run's rows (tests)."""
    us = units(slug, pgs)
    loc = located(rows, slug, pgs) if loc is None else loc
    sp = [x for x, _ in loc]
    ok = [placed(r) if rows == "farsh" else rule_placed(r) for _, r in loc]
    for u in us:
        a, b = (u["page"], u["at"]), u["end"]
        u["rows"] = sum(1 for p, s, _ in sp if a <= (p, s) < b)
        u["statements"] = []
        for p, s, e in statements(slug, u):
            hit = [k for k, (q, x, y) in enumerate(sp) if q == p and x < e and y > s]
            u["statements"].append({"page": p, "start": s, "end": e, "rows": len(hit),
                                    "placed": sum(1 for k in hit if ok[k])})
    unapplied = [r for (_, r), o in zip(loc, ok) if rows == "rules" and not o]
    return {"book": slug, "rows": rows, "pages": pgs, "units": us, "spans": len(sp), "unapplied": unapplied}


def items(res: dict) -> list[tuple[str, tuple, dict, dict | None, int | None]]:
    """Every item the report names: (kind, key, unit, statement, n)."""
    out = []
    for u in res["units"]:
        if not u["rows"]:
            out.append(("unit", item_key(res["book"], res["rows"], "unit", u), u, None, None))
            continue
        for k, x in enumerate(u["statements"], 1):
            if not x["rows"]:
                out.append(("statement", item_key(res["book"], res["rows"], "statement", u, x, k), u, x, k))
    if True:  # (farsh: placed in its sūrah; rules: its data/usul entry has places, batch 2 audit)
        for u in res["units"]:
            for k, x in enumerate(u["statements"], 1):
                if x["rows"] and not x["placed"]:
                    out.append(("unplaced", item_key(res["book"], res["rows"], "unplaced", u, x, k), u, x, k))
    return out


def summary(res: dict, expl: dict | None = None) -> dict:
    us = res["units"]
    st = [x for u in us for x in u["statements"]]
    expl = explained() if expl is None else expl
    its = items(res)
    return {"units": len(us), "verses": sum(u["verses"] for u in us),
            "covered": sum(1 for u in us if u["rows"]), "uncovered": sum(1 for u in us if not u["rows"]),
            "statements": len(st), "statements_uncovered": sum(1 for x in st if not x["rows"]),
            "statements_unplaced": sum(1 for x in st if x["rows"] and not x["placed"]),
            "spans": res["spans"], "items": len(its), "explained": sum(1 for i in its if i[1] in expl),
            "open": sum(1 for i in its if i[1] not in expl)}


def _range(s: str) -> list[int]:
    a, _, b = s.partition("-")
    return list(range(int(a), int(b or a) + 1))


def name(u: dict) -> str:
    j = f" (+{', '.join(map(str, u['joined']))})" if u.get("joined") else ""
    return f"p{u['page']} v{u['number'] if u['number'] is not None else '?'}{j}: {u['words']}"


def report(results: list[dict], expl: dict | None = None) -> str:
    expl = explained() if expl is None else expl
    return _report(results, expl) + _open_explained(results, expl)


def _open_explained(results: list[dict], expl: dict) -> str:
    L = ["", "# Open and explained (data/coverage_explained.yaml)", "",
         "| book | rows | items | explained | open |", "|---|---|---|---|---|"]
    for r in results:
        s = summary(r, expl)
        L.append(f"| {r['book']} | {r['rows']} | {s['items']} | {s['explained']} | {s['open']} |")
    for r in results:
        its = items(r)
        L += ["", f"## {r['book']} ({r['rows']}): open", ""]
        L += [f"- {kind} p{(x or u)['page']}{f' statement {n}' if n else ''} under {name(u)}" for kind, key, u, x, n in its
              if key not in expl] or ["(none)"]
        L += ["", f"## {r['book']} ({r['rows']}): explained", ""]
        L += [f"- {kind} p{(x or u)['page']}{f' statement {n}' if n else ''} under p{u['page']} v{u['number']}: {expl[key]['reason']}"
              for kind, key, u, x, n in its if key in expl]
    return "\n".join(L) + "\n"


def _report(results: list[dict], expl: dict) -> str:
    L = ["# Matn verses whose commentary produced no row", "",
         "`python3 -m pipeline.coverage`. A unit is a verse (or a run of verses with no commentary between them) and",
         "its commentary up to the next unit; uncovered: no kept row's quote falls in it. Each uncovered unit is",
         "named by page, verse number (when printed) and its first two words.", "",
         "Statements: each \"قرأ …\" sentence of a unit's commentary (\"وقرأ الباقون / غيره\" goes on with the one before);",
         "an uncovered statement is named by its page, its unit and its place among the unit's statements.", "",
         "| book | rows | pages | units | verses | units with rows | with none | statements | with no row | rows placed nowhere |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        s = summary(r)
        L.append(f"| {r['book']} | {r['rows']} | {r['pages'][0]}-{r['pages'][-1]} ({len(r['pages'])}) | {s['units']} | {s['verses']} "
                 f"| {s['covered']} | {s['uncovered']} | {s['statements']} | {s['statements_uncovered']} | {s['statements_unplaced']} |")
    for r in results:
        L += ["", f"## {r['book']} ({r['rows']}): units with no row", ""]
        for u in r["units"]:
            if not u["rows"]:
                L.append(f"- {name(u)}")
        L += ["", f"## {r['book']} ({r['rows']}): statements with no row, in units that have rows", ""]
        for u in r["units"]:
            if u["rows"]:
                for k, x in enumerate(u["statements"], 1):
                    if not x["rows"]:
                        L.append(f"- p{x['page']} statement {k} of {len(u['statements'])} under {name(u)}")
        if r["rows"] == "rules":
            L += ["", f"## {r['book']}: uṣūl rows that name words whose data/usul entry has no places (the engine applies them nowhere)", ""]
            L += [f"- p{x['page']} {x.get('category')}: {'، '.join(map(str, x.get('words') or []))} ({', '.join(x.get('readers') or [])})"
                  for x in r.get("unapplied", [])]
        if r["rows"] in ("farsh", "rules"):
            L += ["", f"## {r['book']}: statements whose rows pipeline.farsh_books places nowhere in their sūrah", ""]
            for u in r["units"]:
                for k, x in enumerate(u["statements"], 1):
                    if x["rows"] and not x["placed"]:
                        L.append(f"- p{x['page']} statement {k} of {len(u['statements'])} under {name(u)} ({x['rows']} rows)")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--book", nargs="*", default=["wafi", "idah"])
    ap.add_argument("--pages", default=None, help="A-B (default: the pages the run has output for)")
    ap.add_argument("--rows", default="farsh", choices=["farsh", "rules"])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    results = []
    for slug in a.book:
        pgs = _range(a.pages) if a.pages else run_pages(a.rows, slug)
        res = coverage(slug, pgs, a.rows)
        results.append(res)
        s = summary(res)
        print(f"{slug} ({a.rows}, pages {pgs[0]}-{pgs[-1]}): {s['units']} units ({s['verses']} verses), "
              f"{s['covered']} with rows, {s['uncovered']} with none; statements {s['statements']}, "
              f"{s['statements_uncovered']} with none, {s['statements_unplaced']} whose rows are placed nowhere; {s['spans']} row spans; "
              f"items {s['items']}: explained {s['explained']}, open {s['open']}")
    out = Path(a.out) if a.out else ROOT / "build" / f"coverage_{a.rows}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(report(results), encoding="utf-8")
    print(f"report: {out}")


if __name__ == "__main__":
    main()
