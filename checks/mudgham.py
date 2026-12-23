"""al-Sūsī's idghām kabīr against al-Budūr's per-rubʿ "المدغم" lists, the whole Qurʾān.

    python3 -m checks.mudgham              counts; writes build/mudgham_check.md (misses and extras in full)
    python3 -m checks.mudgham --show 20    also prints the first lines of each list
    python3 -m checks.mudgham --surah 2 3  only the engine's places of these sūrahs (the lists are always read whole)

The lists, their reading and their tie
to the spine's rubʿs are `checks.budur_lists` (read its docstring for how al-Budūr writes them: pp. 5, 11, 26, 31, 33-39,
53, 71-79, 144-149, 200-201). What is here is the comparison: which places the engine merges for al-Sūsī (a word with an
`idgham_kabir`, `idgham_kabir_mim` or `idgham_kabir_word` record that offers the idghām or the mīm's ikhfāʾ as a wajh, whatever
its default, read from `Mushaf.read` word by word) against the places the lists name:

  listed places the engine misses      a list names the place; the engine does not merge it for al-Sūsī in any wajh
  engine places no list has            the engine merges it, in a rubʿ whose list has a kabīr part, and the list does not
  contra                               the list says "ولا إدغام في …" (not merged) and the engine merges it
  no_pair                              a listed run with no pair the kabīr can take (wafi 53: both letters with a vowel): a stray
                                       phrase of the notes or the cut part of a longer item whose other word the OCR garbled
                                       (6:71:32-34, 40:3:8-12, 39:23:33-34, 18:73:2-3, 7:200:3-4), set apart, not a miss

Nothing here is a qirāʾāt rule: the engine's places come from the data through the model, the list's places from the book; this
only ties the two and reports where they differ. Reports differences, fixes none. The book's text is parsed at run time and
never written into the repo (the report goes under build/, which is gitignored). Needs books/ and the spine.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from functools import lru_cache
from typing import TYPE_CHECKING

from mushaf_core.paths import BUILD
from mushaf_core.spine import words
from mushaf_core.text import clusters
from mushaf_model.text import skel

from .budur_lists import _index, _same, _wskels, align, find_all, lists, rubs
from .budur_lists import same as _book_same

if TYPE_CHECKING:
    from mushaf_model.api import Mushaf

same = _book_same
REPORT = BUILD / "mudgham_check.md"
MARK = "<!-- checks.mudgham: generated below this line -->"
CATS = ("idgham_kabir", "idgham_kabir_mim", "idgham_kabir_word")
MERGED = ("idgham", "ikhfa_mim")
SMALL_WAW, SMALL_YEH = "\u06e5", "\u06e6"
PAUSE = "\u06d6\u06d7\u06d8\u06d9\u06da\u06db\u06dc"


def _core(cl: str) -> str:
    """A cluster without pause signs."""
    return "".join(c for c in cl if c not in PAUSE)


IN_WORD = re.compile("كك|قك")  # the two letters that merge inside a word (wafi 54: مناسككم، سلككم; wafi 59: خلقكم)
_VOWEL = re.compile("[\u064e\u064f\u0650]")
_TANWIN = re.compile("[\u064b-\u064d\u08f0-\u08f2]")


def find(ws: list[str], rub: list[str]) -> list[tuple[str, ...]]:
    """The runs of find_all that start inside the rubʿ."""
    inside = set(rub)
    return [r for r in find_all(tuple(ws)) if r[0] in inside]  # (a pair may run over the ۞: العظيم ما 2:105-106)


IN_WORD = re.compile("كك|قك")  # the two letters that merge inside a word (wafi 54: مناسككم، سلككم; wafi 59: خلقكم)
_VOWEL = re.compile("[\u064e\u064f\u0650]")
_TANWIN = re.compile("[\u064b-\u064d\u08f0-\u08f2]")


def _letters(w: str) -> list[str]:
    return [c for c in clusters(w) if c and ("\u0621" <= c[0] <= "\u064a" or c[0] in ("\u0671", SMALL_WAW, SMALL_YEH))]


def _ends_moving(w: str) -> bool:
    """The word's last letter has a vowel (a ṣilah's small wāw / yāʾ passed over; a tanwīn, a sukūn, a madd letter: no)."""
    cls = _letters(w)
    while len(cls) > 1 and cls[-1][0] in (SMALL_WAW, SMALL_YEH):
        cls = cls[:-1]
    return bool(cls) and bool(_VOWEL.search(cls[-1])) and not _TANWIN.search(cls[-1])


def _starts_moving(w: str) -> bool:
    """The word's first letter is read with a vowel (not a hamzat al-waṣl, whose next letter is sākin or merged)."""
    cls = _letters(w)
    return bool(cls) and cls[0][0] != "\u0671" and bool(_VOWEL.search(cls[0]))


def can_merge(run: tuple[str, ...]) -> bool:
    """A run of two words or more holds a pair the idghām kabīr can take: two letters that meet, both with a vowel (wafi
    53). A listed run with no such pair (a sākin or madd letter first, a hamzat al-waṣl second: 39:23:33-34, 18:73:2-3,
    7:200:3-4) is a stray phrase or the cut part of a longer item, not a place. One word, or a place inside one of its
    words: True. Every place the engine merges passes (tests/test_mudgham.py)."""
    h = words()
    if len(run) < 2 or any(IN_WORD.search(skel(h[w])) for w in run):  # (a place inside one of its words: 7:50:13)
        return True
    return any(_ends_moving(h[a]) and _starts_moving(h[b]) for a, b in zip(run, run[1:]))


@lru_cache(maxsize=1)
def _position() -> dict[str, int]:
    return {w: i for i, w in enumerate(_index()[0])}


def _edges(ws: list[str], run: tuple[str, ...]) -> set[tuple[str, str]]:
    """The pairs across the run's edges that the list item also covers: where the run is tied to the middle of the
    item's words (a word before or after it garbled, as at 40:3:8), the Ḥafṣ word before the run and its first, or its
    last and the word after."""
    order, _ = _index()
    h = words()
    at = _position()
    n = len(run)
    out = set()
    for a in range(len(ws) - n + 1):
        if all(_same(ws[a + j], h[run[j]]) for j in range(n)):
            i, k = at[run[0]], at[run[-1]]
            if a > 0 and i > 0:
                out.add((order[i - 1], run[0]))
            if a + n < len(ws) and k + 1 < len(order):
                out.add((run[-1], order[k + 1]))
    return out


def tie(place: dict, rub: list[str]) -> list[tuple[str, ...]]:
    """The places of the rubʿ a listed place names: the whole run, else (a lost comma) each adjacent pair of its
    words that the rubʿ has. One word is a place inside a word (كك، قك), or two words the OCR joined (ماتبين);
    any other single word is not a place (a word of the notes around the list)."""
    ws = place["words"]
    if len(ws) == 1:
        t = skel(ws[0])
        if IN_WORD.search(t):
            return find(ws, rub)
        if len(t) < 4:
            return []
        h = words()
        return [(a, b) for a, b in zip(rub, rub[1:]) if any(same(t, x + y) for x in _wskels(h[a]) for y in _wskels(h[b]))]
    hits = find(ws, rub)
    if not hits and len(ws) == 2 and len(skel(ws[1])) >= 4:  # the second word is two words joined (العلم مالك = ٱلۡعِلۡمِ مَا لَكَ)
        h = words()
        t = skel(ws[1])
        hits = [(a, b) for a, b, c in zip(rub, rub[1:], rub[2:]) if _same(ws[0], h[a])
                and any(same(t, x + y) for x in _wskels(h[b]) for y in _wskels(h[c]))]
    if hits:
        return hits
    # a lost comma: the runs of two words or more (one, inside a word: وهم مناسككم), end to end, that cover most of the words
    # (fewest runs on a tie)
    n = len(ws)
    best = [(0, 0, [])] * (n + 1)  # best[k]: (words covered, -runs, runs) over ws[:k]
    for k in range(1, n + 1):
        cand = [best[k - 1]]
        for a in range(0, k - 1 if not IN_WORD.search(skel(ws[k - 1])) else k):
            f = find(ws[a:k], rub)
            if f:
                c, r, runs = best[a]
                cand.append((c + k - a, r - 1, runs + f))
        best[k] = max(cand, key=lambda x: (x[0], x[1]))
    return best[n][2]



# --- the engine -------------------------------------------------------------------------------------

def engine_places(m: Mushaf | None = None, rawi: str = "susi", surahs=range(1, 115)) -> list[dict]:
    """Every place the engine merges for the rāwī (any wajh of his an idghām or the mīm's ikhfāʾ): word, next word, category,
    wujūh. Read from the model's records: a word whose rule record of the kabīr kinds offers a merging wajh (the default or
    not), read in waṣl; the next word is the next in the spine's order."""
    if m is None:
        from mushaf_model.api import Mushaf
        m = Mushaf()
    order = _index()[0]
    at = _position()
    out = []
    for s in surahs:
        for w in m.read(rawi, str(s), stop=False):
            for r in w.rules:
                if r.cat in CATS and set(r.wujuh) & set(MERGED):
                    i = at[w.slot]
                    out.append({"word": w.slot, "nxt": order[i + 1] if i + 1 < len(order) else None, "cat": r.cat,
                                "wujuh": list(r.wujuh)})
    return out


def _letter(w: str, last: bool) -> str:
    cls = [c for c in (_core(c) for c in clusters(w)) if c]
    if last:
        while len(cls) > 1 and (cls[-1][0] in (SMALL_WAW, SMALL_YEH) or (cls[-1][0] == "ا" and len(cls[-1]) == 1)):
            cls = cls[:-1]
        c = cls[-1][0]
    else:
        c = cls[0][0]
    return {"ة": "ت", "ٱ": "ا"}.get(c, c)


def pair(word: str, nxt: str | None, cat: str = "") -> str:
    h = words()
    if cat == "idgham_kabir_word" or not nxt:
        return "in a word"
    return f"{_letter(h[word], True)}→{_letter(h[nxt], False)}"


# --- the comparison ---------------------------------------------------------------------------------

def compare(m: Mushaf | None = None, eng: list[dict] | None = None) -> dict:
    h = words()
    L, R = lists(), rubs()
    where = align(L, R)
    rub_of = {w: i for i, r in enumerate(R) for w in r}
    eng = engine_places(m) if eng is None else eng
    eng_by_rub = defaultdict(list)
    for e in eng:
        eng_by_rub[rub_of[e["word"]]].append(e)

    def holds(x, e):  # an engine place is a listed run's: the run holds its word (and next word, across two words), or
        run = x["run"]    # it is a pair across the run's edge that the item's other words cover (_edges)
        return (e["word"] in run and (e["cat"] == "idgham_kabir_word" or e["nxt"] in run or len(run) == 1)
                or (e["word"], e["nxt"]) in x.get("edges", ()))
    listed, untied, nots, no_pair = [], [], [], []
    rubs_listed = defaultdict(set)  # spans whose list has a kabīr part
    count_off = []
    for j, lst in enumerate(L):
        if j not in where:
            continue
        i = where[j]
        if lst["kabir"]:
            rubs_listed[i].add(lst["page"])
        neg = [run for ws in lst["not"] for run in tie({"words": ws}, R[i])]
        nots += [{"page": lst["page"], "run": run} for run in neg]
        for p in lst["places"]:
            hits = [run for run in tie(p, R[i]) if not any(set(run) <= set(x) for x in neg)]  # (the list's own "not merged")
            stray = [run for run in hits if not can_merge(run)]
            no_pair += [{"page": lst["page"], "run": run, "raw": p["raw"]} for run in stray]
            hits = [run for run in hits if can_merge(run)]
            if stray and not hits:
                continue
                untied.append((lst["page"], p["raw"]))
                continue
            whole = len(p["words"]) < 3 or find(p["words"], R[i])  # (a run cut by a lost comma counts its pieces)
            if whole and len(hits) > p["n"]:
                # more places than the list counts: the ones the engine merges, if it merges any
                pick = [run for run in hits if any(holds({"run": run}, e) for e in eng_by_rub[i])]
                count_off.append((lst["page"], p["raw"], p["n"], len(hits)))
                hits = pick[: p["n"]] or hits
            elif whole and len(hits) < p["n"]:
                count_off.append((lst["page"], p["raw"], p["n"], len(hits)))
            for run in hits:
                listed.append({"page": lst["page"], "run": run, "khulf": p["khulf"], "raw": p["raw"],
                               "edges": _edges(p["words"], run)})
    by_rub = defaultdict(list)
    for x in listed:
        by_rub[rub_of[x["run"][0]]].append(x)
    eng_in, eng_out, eng_unlisted_rub = [], [], []
    for e in eng:
        i = rub_of[e["word"]]
        hit = [x for x in by_rub[i] if holds(x, e)]
        if hit:
            eng_in.append((e, hit[0]))
        elif i in rubs_listed:
            eng_out.append(e)
        else:
            eng_unlisted_rub.append(e)
    missed = [x for x in listed if not any(holds(x, e) for e in eng if rub_of[e["word"]] == rub_of[x["run"][0]])]
    contra = [(x, e) for x in nots for e in eng if holds({"run": x["run"]}, e)]
    return {"lists": L, "where": where, "listed": listed, "untied": untied, "no_pair": no_pair, "count_off": count_off, "eng": eng,
            "eng_in": eng_in, "eng_out": eng_out, "eng_unlisted_rub": eng_unlisted_rub, "missed": missed,
            "nots": nots, "contra": contra, "rubs_listed": rubs_listed, "pages": {i: sorted(v) for i, v in rubs_listed.items()}}


def _miss_pair(x: dict) -> str:
    run = x["run"]
    if len(run) == 1:
        return "in a word"
    return pair(run[0], run[1])


def summary(r: dict) -> str:
    h = words()
    L = r["lists"]
    by = lambda xs, f: Counter(f(x) for x in xs)  # noqa: E731
    lines = [
        f"al-Budūr's \"المدغم\" sections: {len(L)}; with a kabīr part: {sum(x['kabir'] for x in L)}; tied to a rubʿ: {len(r['where'])}",
        f"rubʿ spans (the spine's ۞): {len(rubs())}; spans with a tied kabīr list: {len(r['rubs_listed'])}",
        f"listed places: {sum(len(x['places']) for j, x in enumerate(L) if j in r['where'])} in tied lists; "
        f"tied to slots: {len(r['listed'])} runs; not tied: {len(r['untied'])}; a count (معا) that differs: {len(r['count_off'])}",
        f"engine places (al-Sūsī, the whole Qurʾān): {len(r['eng'])}; in the lists: {len(r['eng_in'])}; "
        f"in a listed rubʿ but not in its list: {len(r['eng_out'])}; in a rubʿ with no tied kabīr list: {len(r['eng_unlisted_rub'])}",
        f"listed places the engine misses: {len(r['missed'])}; listed runs with no pair the kabīr can take (wafi 53; a stray "
        f"or cut item): {len(r['no_pair'])}",
        f"places the book says are not merged (ولا إدغام في …): {len(r['nots'])}; of them the engine merges: {len(r['contra'])}",
    ]
    def grp(title, c):
        return [f"{title}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items(), key=lambda kv: -kv[1]))]
    lines += grp("engine places in the lists, by pair", by(r["eng_in"], lambda x: pair(x[0]["word"], x[0]["nxt"], x[0]["cat"])))
    lines += grp("listed places the engine misses, by pair", by(r["missed"], _miss_pair))
    lines += grp("engine places no list has, by pair", by(r["eng_out"], lambda e: pair(e["word"], e["nxt"], e["cat"])))
    return "\n".join(lines)


def write(r: dict) -> None:
    h = words()
    rub_of = {w: i for i, rr in enumerate(rubs()) for w in rr}
    pages = r["pages"]
    out = ["# al-Sūsī's idghām kabīr against al-Budūr's \"المدغم\" lists (checks.mudgham)", "",
           "Generated by `python3 -m checks.mudgham`; gitignored (it quotes the book's lists).", "", "```", summary(r), "```", ""]
    out += ["## Listed places the engine misses", "", "| slot | words | pair | khulf | page | the list's words |", "|---|---|---|---|---|---|"]
    for x in sorted(r["missed"], key=lambda x: tuple(map(int, x["run"][0].split(":")))):
        out.append(f"| {x['run'][0]} | {' '.join(h[w] for w in x['run'])} | {_miss_pair(x)} | {'yes' if x['khulf'] else ''} | {x['page']} | {x['raw']} |")
    out += ["", "## Listed runs with no pair the kabīr can take (wafi 53: both letters with a vowel; not counted as misses)", "",
            "| slot | words | page | the list's words |", "|---|---|---|---|"]
    for x in sorted(r["no_pair"], key=lambda x: tuple(map(int, x["run"][0].split(":")))):
        out.append(f"| {x['run'][0]} | {' '.join(h[w] for w in x['run'])} | {x['page']} | {x['raw']} |")
    out += ["", "## Engine places no list has (in a rubʿ whose list has a kabīr part)", "",
            "| slot | words | pair | category | wujūh | page |", "|---|---|---|---|---|---|"]
    for e in sorted(r["eng_out"], key=lambda e: tuple(map(int, e["word"].split(":")))):
        ws = h[e["word"]] + (" " + h[e["nxt"]] if e["nxt"] in h else "")
        out.append(f"| {e['word']} | {ws} | {pair(e['word'], e['nxt'], e['cat'])} | {e['cat']} | {'/'.join(e['wujuh'])} | "
                   f"{', '.join(map(str, pages.get(rub_of[e['word']], [])))} |")
    out += ["", "## The engine merges what the book says is not merged", "", "| slot | words | page |", "|---|---|---|"]
    for x, e in r["contra"]:
        out.append(f"| {e['word']} | {' '.join(h[w] for w in x['run'])} | {x['page']} |")
    out += ["", "## Listed places not tied to a slot", "", "| page | the list's words |", "|---|---|"]
    out += [f"| {p} | {raw} |" for p, raw in r["untied"]]
    out += ["", "## A count (معا) that differs from the places found", "", "| page | words | the list's count | found |", "|---|---|---|---|"]
    out += [f"| {p} | {raw} | {n} | {k} |" for p, raw, n, k in r["count_off"]]
    out += ["", "## Engine places in rubʿs with no tied kabīr list", "", "| slot | words | pair |", "|---|---|---|"]
    for e in r["eng_unlisted_rub"]:
        out.append(f"| {e['word']} | {h[e['word']]} {h.get(e['nxt'], '')} | {pair(e['word'], e['nxt'], e['cat'])} |")
    REPORT.parent.mkdir(exist_ok=True)
    head = ""
    if REPORT.exists() and MARK in (old := REPORT.read_text(encoding="utf-8")):
        head = old[: old.index(MARK)]  # a report written above the marker stays; the check's part below it is rewritten
    REPORT.write_text(head + MARK + "\n\n" + "\n".join(out) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--show", type=int, default=0, help="print the first N parsed lists")
    ap.add_argument("--surah", type=int, nargs="*", default=None, help="only the engine's places of these sūrahs")
    a = ap.parse_args(argv)
    for x in lists()[: a.show]:
        print(x["page"], x["kabir"], [p["raw"] for p in x["places"]], "| not:", x["not"])
    r = compare(eng=engine_places(surahs=a.surah or range(1, 115)))
    print(summary(r))
    write(r)
    print("→", REPORT)


if __name__ == "__main__":
    main()
