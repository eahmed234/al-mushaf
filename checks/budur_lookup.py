"""al-Budūr's sentence for a place: where to read the tiebreaker (STATUS, the plan of 2026-12-01: al-Budūr is only looked up
where the books and al-Futūḥ's footnotes disagree, or only one of them states a place). No model call in the tool; nothing in
data/ changes. Ruled 2026-12-02: a required stage of every batch (`pipeline.batch --after`): the tool finds the sentences, a
model reader (pipeline/prompt_budur.md) judges each place, the verdicts are sorted; no reading changes on its strength.

    python3 -m checks.budur_lookup --surah 7 8 9                 # the pilot's differing places and the places only the books state
    python3 -m checks.budur_lookup --places 8:11:6 9:107:1        # these places
    python3 -m checks.budur_lookup --surah 7 8 9 --hits           # the hit rate only
    python3 -m checks.budur_lookup --surah 7 8 9 --packet         # the reader's packet (pipeline/work/budur/7-8-9.md)
    python3 -m checks.budur_lookup --surah 7 8 9 --sort           # its verdicts (pipeline/out/budur_verdicts/7-8-9.json), sorted

For each place: the rubʿ of the Ḥafṣ text it is in, and al-Budūr's pages for that rubʿ (checks.mudgham ties each of the
book's per-rubʿ "المدغم" lists to a rubʿ of the spine; a rubʿ's farsh notes are the pages before its list, back to the
previous list), then every sentence on those pages (split at "." and line ends) with a word that is the place's Ḥafṣ word
(checks.mudgham._same: the skeleton, a prefix allowed, the alif key for short words) heading a statement of who reads it:
the word stands before "قرأ" (or "الباقون", a reading's verb) and within a few words of it; a word of one or two letters
(هو، هي) also needs a neighbour of the place in the sentence. Sentences that also have the neighbours rank first. A word al-Budūr states
once for all its places ("حيث وقع", رءوف at 2:143) is searched in the earlier pages when the rubʿ's own pages have none.

Writes build/budur_lookup_<label>.md and .json: per place, its hits as (page, start, end) offsets into
tools/book.py's page text and a short excerpt for the reader (build/ is gitignored; no book text in the repo).
"""
from __future__ import annotations

import argparse
import json
import re
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

from mushaf_data.paths import BUILD
from mushaf_data.spine import words
from tools import book

from .mudgham import WORD, _same, align, lists, rubs

STATEMENT = re.compile("قرأ|قرا |الباقون|الباقين|وافق|بالياء|بالتاء|بالنون|بفتح|بضم|بكسر|بإسكان|باسكان|بالتشديد|بتشديد|بالتخفيف|"
                       "بتخفيف|بالمد|بالقصر|بالهمز|بالجمع|بالإفراد|بالافراد|بحذف|بإثبات|باثبات|بالرفع|بالنصب|بالخفض|بالجر")
FIRST = 15  # al-Fātiḥah's page
BACK = re.compile("تقدم|سبق|مر في|مر فى|كما مر")
LISTS = re.compile("الكبير|الصغير|المدغم|الممال|الإدغام الكبير")


@lru_cache(maxsize=1)
def rub_pages() -> tuple[list[str], list[tuple[int, int]]]:
    """(the first word id of each rubʿ span, (first page, last page) of the span's notes)."""
    L, R = lists(), rubs()
    a = align(L, R)
    page_of = {}
    for j, i in a.items():
        page_of.setdefault(i, []).append(L[j]["page"])
    starts, spans, prev = [r[0] for r in R], [], FIRST
    for i in range(len(R)):
        ps = page_of.get(i)
        if ps:
            spans.append((prev, max(ps)))
            prev = max(ps)
        else:
            spans.append((prev, None))  # closed by the next tied span
    out, nxt = [], None
    for i in range(len(spans) - 1, -1, -1):
        a0, b0 = spans[i]
        b = b0 if b0 is not None else (nxt if nxt is not None else len(book.pages("budur")) - 1)
        out.append((a0, b))
        nxt = a0 if b0 is not None else nxt
    return starts, out[::-1]


def pages_of(slot: str) -> tuple[int, int]:
    order = {w: i for i, w in enumerate(words())}
    starts, spans = rub_pages()
    i = bisect_right([order[s] for s in starts], order[slot]) - 1
    return spans[max(i, 0)]


def sentences(page: int) -> list[tuple[int, int, str]]:
    """(start, end, text) of each sentence of the page (tools/book.py's page text)."""
    t = book.page("budur", page)
    out, s = [], 0
    for m in re.finditer(r"[.\n]", t):
        if m.end() - s > 3:
            out.append((s, m.end(), t[s:m.end()]))
        s = m.end()
    if len(t) - s > 3:
        out.append((s, len(t), t[s:]))
    return out


def hits(slot: str, pages: range) -> list[dict]:
    h = words()
    order = list(h)
    i = order.index(slot)
    near = [h[order[k]] for k in (i - 1, i + 1) if 0 <= k < len(order) and order[k].split(":")[:2] == slot.split(":")[:2]]
    from pipeline.farsh_books import _key
    short = len(re.sub("^[وفل]", "", _key(h[slot]))) <= 2
    out = []
    for p in pages:
        for s, e, t in sentences(p):
            ft = book.fold(t)
            if LISTS.search(ft):
                continue  # a rubʿ's "المدغم" / "الممال" list names words, not readings
            toks = [(m.start(), m.group()) for m in WORD.finditer(ft)]
            st = STATEMENT.search(ft)
            # the word heads the statement: before its verb, within a few words of it ("وينزل » قرأ بالتخفيف …")
            at = [i for i, x in toks if (_same(x, h[slot]) or (len(x) > 3 and x[0] in "وفبلك" and _same(x[1:], h[slot])))
                  and st and i < st.start() and st.start() - i < 60]
            if not at:
                continue
            stated = True
            n_near = sum(1 for w in near if any(_same(x, w) for _, x in toks))
            if short and not n_near:
                continue  # هو، هي، قيل: the word alone is everywhere in the prose
            out.append({"page": p, "start": s, "end": e, "statement": stated, "near": n_near,
                        "excerpt": re.sub(r"\s+", " ", t.strip())[:160]})
    out.sort(key=lambda x: (not x["statement"], -x["near"], x["page"], x["start"]))
    return out


def lookup(slot: str) -> dict:
    a, b = pages_of(slot)
    got = [x for x in hits(slot, range(a, b + 1)) if x["statement"]]
    where = "rubʿ"
    back = any(BACK.search(book.fold(x["excerpt"])) for x in got)
    if not got or back:  # a word stated once for all its places ("تقدم", "سبق"): the earlier pages
        earlier = [x for x in hits(slot, range(FIRST, a)) if x["statement"]]
        if not got:
            got, where = earlier, "earlier"
        else:
            got, where = got + earlier, "rubʿ, and earlier (it refers back)"
    return {"slot": slot, "hafs": words()[slot], "pages": [a, b], "found_in": where if got else None, "hits": got[:6]}


def default_places(surahs: list[int]) -> dict[str, list[str]]:
    """The pilot's differing places and the places only the books state (checks.futuh.footnote_pilot)."""
    from .futuh.footnote_pilot import run
    res = run(surahs)
    differ = sorted({p["slot"] for p in res["pairs"] if p["kind"] == "differ"}, key=lambda w: tuple(map(int, w.split(":"))))
    return {"differ": differ, "books_only": res["books_only"]}


# --- the reader's stage (ruled 2026-12-02: al-Budūr is a targeted third reading in every batch) ----------------------

WORK = Path(__file__).resolve().parents[1] / "pipeline" / "work" / "budur"
VERDICTS = Path(__file__).resolve().parents[1] / "pipeline" / "out" / "budur_verdicts"
KINDS = ("books", "footnote", "other", "not_found")


def _book_groups(slot: str) -> list[dict]:
    from mushaf_data import yamlio
    from mushaf_data.paths import DATA
    su = int(slot.split(":")[0])
    e = (yamlio.safe_load((DATA / "farsh_text" / f"{su:03d}.yaml").read_text(encoding="utf-8")) or {}).get(slot) or {}
    out = []
    for g in e.get("groups") or []:
        cites = sorted({m.group(1) for ref in g.get("from") or [] if (m := re.match(r"\S+ (\w+ \d+)", ref))})
        out.append({"text": g["text"] + (f" +{g['feature']['name']}" if g.get("feature") else ""), "readers": g["readers"],
                    "khulf": g.get("khulf") or [], "cites": cites})
    return out


USUL_DESC = re.compile("تسهيل|إدخال|ادخال|بالإدخال|صلة|بالصلة|الصلة|إشباع|اشباع|المد|القصر|بين بين|إبدال|ابدال|نقل|النقل|"
                       "إمالة|امالة|تقليل|سكت|ترقيق|تغليظ|وقفا|الوقف")


def _usul_only(slot: str, rawi: str, res: dict) -> bool:
    """al-Futūḥ's difference from the books for this rāwī is uṣūl only: its word for him differs from the books' text by
    uṣūl alone (mushaf_data.diff: the ṣilah of the mīm, tas-hīl …), or it only describes an uṣūl matter (the two hamzahs'
    tas-hīl and idkhāl, the ṣilah, madd, ibdāl, naql, imālah)."""
    from .futuh.farsh_text import strict_same
    from .futuh.footnote_pilot import FARSH
    books = [t.split(" +")[0] for p in res["pairs"] if p["slot"] == slot and p["rawi"] == rawi for t in p["books"]]
    verdicts = []
    for c in res["claims"].get(slot, []):
        for g in c["groups"]:
            if rawi not in g["readers"]:
                continue
            if g["word"]:
                verdicts.append(any(strict_same(g["word"], b, True) for b in books))
            else:
                d = g.get("desc") or ""
                verdicts.append(bool(USUL_DESC.search(d)) and not re.search("بالجمع|بالإفراد|بالتاء|بالياء|بالنون|بضم|بفتح|بكسر", d)
                                or (bool(d) and not FARSH.search(d)))
    return bool(verdicts) and all(verdicts)


def packet(surahs: list[int], label: str) -> dict:
    """pipeline/work/budur/<label>.md (for the reader) and places.json: per place, the books' groups (data/farsh_text),
    al-Futūḥ's side where the pilot differs, and the tool's candidate sentences (page and offsets)."""
    from .futuh.footnote_pilot import run
    res = run(surahs)
    differ: dict[str, list] = {}
    for p in res["pairs"]:
        if p["kind"] == "differ":
            differ.setdefault(p["slot"], []).append({"rawi": p["rawi"], "footnote": p["footnote"], "ref": p["ref"],
                                                     "books": p["books"], "book_pages": p["cites"]})
    places, quiet = [], []
    for kind, slots in (("differ", sorted(differ, key=lambda w: tuple(map(int, w.split(":"))))), ("books_only", res["books_only"])):
        for slot in slots:
            groups = _book_groups(slot)
            if kind == "books_only" and len(groups) <= 1:
                # every rāwī has the base text here (a later هو / هي whose condition doesn't hold): nothing to confirm
                quiet.append({"slot": slot, "hafs": words()[slot], "why": "no difference at this place"})
                continue
            lk = lookup(slot)
            fn = differ.get(slot, [])
            for d in fn:
                d["usul"] = _usul_only(slot, d["rawi"], res)
            places.append({"slot": slot, "kind": kind, "hafs": lk["hafs"], "books": groups,
                           "footnote": fn, "usul_only": bool(fn) and all(d["usul"] for d in fn), "rub_pages": lk["pages"],
                           "candidates": [{k: h[k] for k in ("page", "start", "end")} for h in lk["hits"]]})
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / f"{label}.json").write_text(json.dumps(places, ensure_ascii=False, indent=1), encoding="utf-8")
    (WORK / f"{label}.quiet.json").write_text(json.dumps(quiet, ensure_ascii=False, indent=1), encoding="utf-8")
    L = [f"# al-Budūr verdicts, {label}: {len(places)} places", "",
         "Prompt: pipeline/prompt_budur.md. Read pages with `python3 tools/book.py budur PAGE`; offsets are into that page text.", ""]
    for x in places:
        L.append(f"## {x['slot']} {x['hafs']} ({x['kind']}; the rubʿ's pages {x['rub_pages'][0]}-{x['rub_pages'][1]})")
        for g in x["books"]:
            L.append(f"- books: {g['text']} — {', '.join(g['readers'])}" + (f" (khulf {', '.join(g['khulf'])})" if g["khulf"] else "")
                     + f" [{', '.join(g['cites'])}]")
        for d in x["footnote"]:
            L.append(f"- al-Futūḥ differs for {d['rawi']}: footnote {' / '.join(d['footnote'])} ({d['ref']}); books {' / '.join(d['books'])}")
        L.append("- candidates: " + ("; ".join(f"p{c['page']} [{c['start']}:{c['end']}]" for c in x["candidates"]) or "none found by the tool"))
        L.append("")
    (WORK / f"{label}.md").write_text("\n".join(L), encoding="utf-8")
    return {"places": len(places), "differ": len(differ), "books_only": len(res["books_only"]), "no_difference": len(quiet),
            "packet": str(WORK / f"{label}.md")}


def check_verdicts(label: str) -> dict:
    """pipeline/out/budur_verdicts/<label>.json against the packet: every place once, a known verdict, offsets inside the
    page, a sentence for every verdict but not_found, no book text (Arabic runs of more than six words) in the notes."""
    places = {x["slot"]: x for x in json.loads((WORK / f"{label}.json").read_text(encoding="utf-8"))}
    f = VERDICTS / f"{label}.json"
    if not f.exists():
        return {"missing": True, "places": len(places)}
    d = json.loads(f.read_text(encoding="utf-8"))
    bad, seen = {}, set()
    for v in d.get("verdicts") or []:
        e = []
        s = v.get("slot")
        if s not in places:
            continue  # a place the packet no longer sends (no difference there)
        if s in seen:
            e.append("twice")
        seen.add(s)
        if v.get("verdict") not in KINDS:
            e.append(f"verdict {v.get('verdict')!r}")
        if v.get("verdict") != "not_found":
            pg, a, b = v.get("page"), v.get("start"), v.get("end")
            if not (isinstance(pg, int) and isinstance(a, int) and isinstance(b, int) and 0 <= a < b <= len(book.page("budur", pg))):
                e.append("page / start / end not a span of the page")
        if re.search("(?:[\u0621-\u064a\u064b-\u0652]+\\s+){6,}", v.get("note") or ""):
            e.append("note quotes the book: give offsets")
        if e:
            bad[s] = e
    return {"places": len(places), "given": len(seen), "missing_places": sorted(set(places) - seen), "bad": bad,
            "verdicts": d.get("verdicts") or [], "reader": d.get("reader")}


def sort_verdicts(label: str) -> dict:
    """confirmed (al-Budūr sides with the books: settled without a ruling), to_eisa (it sides with the footnote against the
    books: the three pages), usul (al-Futūḥ differs from the books on uṣūl only: not farsh), to_auditor (it says something
    else, or nothing was found); and no_difference, the places not sent to the reader (every rāwī has the base text)."""
    places = {x["slot"]: x for x in json.loads((WORK / f"{label}.json").read_text(encoding="utf-8"))}
    c = check_verdicts(label)
    out = {"confirmed": [], "to_eisa": [], "usul": [], "to_auditor": [], "check": {k: v for k, v in c.items() if k != "verdicts"}}
    for v in c.get("verdicts", []):
        x = places.get(v.get("slot"))
        if not x:
            continue
        item = {"slot": v["slot"], "hafs": x["hafs"], "kind": x["kind"], "verdict": v["verdict"],
                "budur": f"budur {v['page']} [{v['start']}:{v['end']}]" if v.get("page") else None,
                "books": sorted({c for g in x["books"] for c in g["cites"]}), "footnote": sorted({d["ref"] for d in x["footnote"]}),
                "note": v.get("note", "")}
        if v["verdict"] == "books":
            out["confirmed"].append(item)
        elif v["verdict"] == "footnote" and x.get("usul_only"):
            out["usul"].append(item)  # al-Futūḥ differs from the books on uṣūl only: not farsh, not for a ruling
        elif v["verdict"] == "footnote":
            out["to_eisa"].append(item)
        else:
            out["to_auditor"].append(item)
    qf = WORK / f"{label}.quiet.json"
    out["no_difference"] = json.loads(qf.read_text(encoding="utf-8")) if qf.exists() else []
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surah", type=int, nargs="*", default=[])
    ap.add_argument("--places", nargs="*", default=[])
    ap.add_argument("--hits", action="store_true", help="print the hit rate only")
    ap.add_argument("--label", default=None)
    ap.add_argument("--packet", action="store_true", help="write the reader's packet (pipeline/work/budur/<label>.md)")
    ap.add_argument("--sort", action="store_true", help="check and sort the reader's verdicts (pipeline/out/budur_verdicts)")
    a = ap.parse_args()
    if a.packet or a.sort:
        label = a.label or "-".join(map(str, a.surah))
        r = packet(a.surah, label) if a.packet else sort_verdicts(label)
        print(json.dumps(r if a.packet else {k: (len(v) if isinstance(v, list) else v) for k, v in r.items()}, ensure_ascii=False))
        return
    groups = {"given": a.places} if a.places else default_places(a.surah)
    res = {k: [lookup(s) for s in v] for k, v in groups.items()}
    for k, v in res.items():
        n = sum(1 for x in v if x["hits"])
        print(f"{k}: {n} of {len(v)} places with a sentence ({sum(1 for x in v if x['found_in'] == 'rubʿ')} in the rubʿ's pages, "
              f"{sum(1 for x in v if x['found_in'] == 'earlier')} earlier)")
    if a.hits:
        return
    label = a.label or ("-".join(map(str, a.surah)) if a.surah else "places")
    BUILD.mkdir(exist_ok=True)
    (BUILD / f"budur_lookup_{label}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    L = [f"# al-Budūr's sentences for the places ({label})", "",
         "`python3 -m checks.budur_lookup`. Offsets are into `python3 tools/book.py budur PAGE`. Read them; nothing here is judged.", ""]
    for k, v in res.items():
        L += [f"## {k} ({sum(1 for x in v if x['hits'])} of {len(v)} found)", ""]
        for x in v:
            L.append(f"- **{x['slot']}** {x['hafs']} (rubʿ pages {x['pages'][0]}-{x['pages'][1]}): "
                     + ("; ".join(f"p{h['page']} [{h['start']}:{h['end']}]{' +near' * h['near']} «{h['excerpt'][:90]}»" for h in x["hits"][:3])
                        or "no sentence"))
        L.append("")
    out = BUILD / f"budur_lookup_{label}.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"report: {out}")


if __name__ == "__main__":
    main()
