"""Each rāwī's āyah ends and numbers on the page: the count of ʿadd al-āy his muṣḥaf numbers by (data/layout/numbering.yaml).

The owner's rule (ruled 2026-12-03): a rāwī's āyah numbering follows the count KFGQPC's own print of his riwāyah uses.
KFGQPC prints eight (sources/kfgqpc/mirror/); for them the count is not taken on trust but derived here from the print's
verse ends, and every place where the print departs from the count's default is an explicit override in the data file,
so the numbers equal KFGQPC's verse numbers exactly. The other twelve ruwāt keep the Kūfī (Ḥafṣ's) numbering, marked
"no ruling yet".

    python3 -m render.numbering check     # derive from KFGQPC, compare with the data file, write build/numbering_check.md
    python3 -m render.numbering derive    # the same, and print the overrides the data file should hold

Verse ends come only from data/counts.yaml (`mushaf_core.counts.ends`) and KFGQPC's files; this module decides nothing.

    ends(rawi)      the slots after which his numbering ends a verse
    numbers(rawi)   slot → his verse number for each of those ends
    verses(rawi)    slot → his number of the verse every word is in (the options panel's place keys)
    count(rawi)     the count name ("kufi", "madani2", ...)

This is only the numbering printed on the page. The count by which a rāwī reads the ruʾūs al-āy (imālah) is the
model's own and is not touched.

Alignment (KFGQPC's words to the spine's, per sūrah): both sides reduced to a consonantal skeleton (letters only, alif,
wāw, yāʾ and hamzah seats dropped, so a farsh word of the riwāyah still pairs with Ḥafṣ's); difflib's opcodes; a print
verse end on a word of an `equal` block, or of a `replace` block of equal length, maps to its spine word; one inside any
other block is mapped to the block's last spine word and listed as uncertain (none is, today: `check` says so). As a
second proof, the word after every mapped end must map to the spine word right after it (the verses tile the sūrah).
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from mushaf_core import counts as C
from mushaf_core.paths import BUILD, DATA, SOURCES
from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import wid, words

PATH = DATA / "layout" / "numbering.yaml"
NUM = re.compile("[٠-٩۰-۹]+|[ۖ-۞]")
_DROP = re.compile("[^ء-غف-ي]")
_FOLD = str.maketrans("أإآٱىؤئةے", "ااااييوهي")


# --- the data file ----------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def table() -> dict:
    import yaml
    return yaml.safe_load(PATH.read_text(encoding="utf-8"))


def entry(rawi: str) -> dict:
    t = table()["ruwat"]
    if rawi not in t:
        raise KeyError(f"{rawi!r} has no line in {PATH.name}")
    return t[rawi]


def count(rawi: str) -> str:
    return entry(rawi)["count"]


@lru_cache(maxsize=None)
def ends(rawi: str) -> frozenset[str]:
    """The slots after which `rawi`'s numbering ends a verse: his count's default ends, then the overrides."""
    e = entry(rawi)
    out = set(C.ends(e["count"]))
    for o in e.get("overrides") or []:
        (out.add if o["end"] else out.discard)(o["slot"])
    return frozenset(out)


@lru_cache(maxsize=None)
def numbers(rawi: str) -> dict[str, int]:
    """slot → the verse number his numbering gives the verse ending after it (1 at each sūrah's first end)."""
    e = ends(rawi)
    out, n, s0 = {}, 0, None
    for w in words():
        s = wid(w)[0]
        if s != s0:
            n, s0 = 0, s
        if w in e:
            n += 1
            out[w] = n
    return out


@lru_cache(maxsize=None)
def verses(rawi: str) -> dict[str, int]:
    """spine slot → the number his numbering gives the verse the word is in: the number of the sūrah's next end at or
    after it (web/src/layout.ts `verseOf` reads the same from a page view's "ayah" items). Al-Fātiḥah's basmalah words
    get 1 in every count (in the counts that do not number it they come before verse 1's end)."""
    e = numbers(rawi)
    out, pending, s0 = {}, [], None
    for w in words():
        s = wid(w)[0]
        if s != s0:
            pending, s0 = [], s
        pending.append(w)
        if w in e:
            for x in pending:
                out[x] = e[w]
            pending = []
    return out


def surah_totals(rawi: str) -> dict[int, int]:
    out: Counter = Counter()
    for w in numbers(rawi):
        out[wid(w)[0]] += 1
    return dict(out)


# --- KFGQPC's prints --------------------------------------------------------------------------------

@lru_cache(maxsize=None)  # a pure function of the word, asked of the spine's 77,430 words once per print
def skel(w: str) -> str:
    """Consonantal skeleton: letters only, hamzah seats folded, alif / wāw / yāʾ / hamzah dropped (checks.counts.skel)."""
    return _DROP.sub("", w.translate(_FOLD)).replace("ا", "").replace("ء", "").replace("ي", "").replace("و", "")


@lru_cache(maxsize=1)
def spine_by_surah() -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    for w in words():
        out.setdefault(wid(w)[0], []).append(w)
    return out


@lru_cache(maxsize=None)
def kfgqpc_verses(rawi: str) -> dict[int, list[list[str]]]:
    """sūrah → the print's verses, each its words (the verse number and pause signs dropped), in the file's order. The
    verse numbers are checked to run 1..n in each sūrah."""
    f = SOURCES / entry(rawi)["source"]["file"]
    d = json.loads(f.read_text(encoding="utf-8"))
    sk = "sura_no" if "sura_no" in d[0] else "sora"
    out: dict[int, list[list[str]]] = {}
    for a in d:
        s = int(a[sk])
        vs = out.setdefault(s, [])
        if int(a["aya_no"]) != len(vs) + 1:
            raise ValueError(f"{f.name}: sūrah {s} verse {a['aya_no']} after {len(vs)}")
        vs.append([w for w in a["aya_text"].replace("\xa0", " ").split() if not NUM.fullmatch(w)])
    return out


@lru_cache(maxsize=None)
def kfgqpc_ends(rawi: str) -> dict:
    """The print's verse ends on the spine: {"ends": {slot: verse number}, "uncertain": [...], "tiling": [...]}."""
    res = {"ends": {}, "uncertain": [], "tiling": []}
    sw = words()
    for s, verses in sorted(kfgqpc_verses(rawi).items()):
        kw, last = [], []
        for v in verses:
            kw += v
            last.append(len(kw) - 1)
        sp = spine_by_surah()[s]
        a = [skel(w) for w in kw]
        b = [skel(sw[w]) for w in sp]
        m: dict[int, int] = {}
        sure: set[int] = set()
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
                for k in range(i2 - i1):
                    m[i1 + k] = j1 + k
                    sure.add(i1 + k)
            elif tag in ("replace", "delete"):
                for k in range(i1, i2):
                    m[k] = j2 - 1 if j2 > j1 else j1 - 1
        for n, i in enumerate(last, 1):
            j = m.get(i, -1)
            if j < 0:
                res["uncertain"].append({"surah": s, "n": n, "kfgqpc": kw[i], "slot": None})
                continue
            slot = sp[j]
            res["ends"][slot] = n
            if i not in sure:
                res["uncertain"].append({"surah": s, "n": n, "kfgqpc": kw[i], "slot": slot, "spine": sw[slot]})
            # tiling: the next verse's first word is the next spine word (the print and the spine cut the same text)
            if i + 1 < len(kw) and (i + 1) in sure and m[i + 1] != j + 1:
                res["tiling"].append({"surah": s, "n": n, "slot": slot, "next_kfgqpc": kw[i + 1],
                                      "next_spine": sp[m[i + 1]]})
            if i + 1 == len(kw) and j != len(sp) - 1:
                res["tiling"].append({"surah": s, "n": n, "slot": slot, "note": "the print's last verse ends before the "
                                      "sūrah's last spine word"})
    return res


def kfgqpc_numbered(rawi: str) -> list[str]:
    return [r for r in table()["ruwat"] if table()["ruwat"][r].get("source")]


# --- deriving the count -----------------------------------------------------------------------------

def _khulf_place(slot: str, count_: str) -> dict | None:
    s = wid(slot)[0]
    for p in C.places(s):
        if p["slot"] == slot and count_ in (p.get("khulf") or []):
            return p
    return None


def _place(slot: str) -> dict | None:
    return next((p for p in C.places(wid(slot)[0]) if p["slot"] == slot), None)


def derive(rawi: str) -> dict:
    """Which count reproduces the print's ends; per count, the differing slots; for the best, every slot sorted."""
    k = kfgqpc_ends(rawi)
    got = set(k["ends"])
    surahs = sorted(kfgqpc_verses(rawi))
    def by_surah(ends) -> dict:
        out = {}
        for w in ends:
            out.setdefault(wid(w)[0], set()).add(w)
        return out
    score, got_at = {}, by_surah(got)
    for c in C.COUNTS:
        want = C.ends(c)
        want_at = by_surah(want)
        exact = sum(1 for s in surahs if want_at.get(s, set()) == got_at.get(s, set()))
        score[c] = {"surahs_exact": exact, "diff": len(got ^ want)}
    best = min(C.COUNTS, key=lambda c: (score[c]["diff"], -score[c]["surahs_exact"]))
    want = C.ends(best)
    rows = []
    for slot in sorted(got ^ want, key=wid):
        print_ends = slot in got
        p = _khulf_place(slot, best)
        known = {s for d in entry(rawi).get("known_differences") or [] for s in (d["slot"], d["count_slot"])}
        kind = "khulf" if p is not None else ("finding (known_differences)" if slot in known else "finding")
        pl = _place(slot)
        rows.append({"slot": slot, "word": words()[slot], "print_ends": print_ends, "count_ends": slot in want,
                     "kind": kind, "place": pl})
    return {"rawi": rawi, "best": best, "score": score, "rows": rows, "uncertain": k["uncertain"],
            "tiling": k["tiling"], "verses": sum(len(v) for v in kfgqpc_verses(rawi).values())}


def proof(rawi: str) -> dict:
    """The data file's numbering against the print: slots and numbers that differ (both empty = equal)."""
    k = dict(kfgqpc_ends(rawi)["ends"])
    mine = dict(numbers(rawi))
    for d in entry(rawi).get("known_differences") or []:   # reported, not followed: taken out of both sides
        if k.get(d["slot"]) is not None and k.get(d["slot"]) == mine.get(d["count_slot"]):
            del k[d["slot"]], mine[d["count_slot"]]
    return {"missing": sorted(set(k) - set(mine), key=wid), "extra": sorted(set(mine) - set(k), key=wid),
            "renumbered": sorted((s for s in set(k) & set(mine) if k[s] != mine[s]), key=wid)}


def crossing_pages(rawi: str) -> list[tuple[int, str]]:
    """(page, its last word) where the page's last word is no verse end of the rāwī's numbering (madinah15)."""
    from . import page as P
    e = ends(rawi)
    out = []
    for p in range(1, 605):
        last = P.text_words(P.page_lines(p))[-1][-1]
        if last not in e:
            out.append((p, last))
    return out


# --- the report -------------------------------------------------------------------------------------

def report(results: list[dict]) -> str:
    L = ["# Āyah numbering per rāwī against KFGQPC's prints", "",
         "Written by `python3 -m render.numbering check`. Each print's verse ends aligned to the spine's words "
         "(render/numbering.py docstring), then compared with every count of data/counts.yaml (`counts.ends(count)`, "
         "the table's default side at a khulf place). The data file is data/layout/numbering.yaml.", ""]
    L += ["## Summary", "", "| rāwī | print verses | count that fits | slots differing from its default | of them khulf "
          "| findings | uncertain alignments | tiling breaks | data file = print |", "|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        kinds = Counter(x["kind"] for x in r["rows"])
        pr = r["proof"]
        eq = "yes" if not any(pr.values()) else f"no ({sum(len(v) for v in pr.values())})"
        L.append(f"| {r['rawi']} | {r['verses']} | {r['best']} ({C.NAMES[r['best']]}) | {len(r['rows'])} | "
                 f"{kinds['khulf']} | {kinds['finding'] + kinds['finding (known_differences)']} | {len(r['uncertain'])} | {len(r['tiling'])} | {eq} |")
    L += ["", "Per count, the slots where the print and the count's default differ (fewer is closer):", "",
          "| rāwī | " + " | ".join(C.COUNTS) + " |", "|---|" + "---|" * len(C.COUNTS)]
    for r in results:
        L.append(f"| {r['rawi']} | " + " | ".join(f"{r['score'][c]['diff']} ({r['score'][c]['surahs_exact']} sūrahs exact)"
                                                  for c in C.COUNTS) + " |")
    for r in results:
        L += ["", f"## {r['rawi']}: {C.NAMES[r['best']]}", ""]
        tot_p = Counter(wid(s)[0] for s in kfgqpc_ends(r["rawi"])["ends"])
        tot_c = Counter(wid(s)[0] for s in C.ends(r["best"]))
        bay = {s: C.totals(s).get(r["best"]) for s in range(1, 115)}
        diff_s = [s for s in range(1, 115) if tot_p[s] != tot_c[s] or (bay[s] is not None and bay[s] != tot_p[s])]
        L.append(f"Per-sūrah totals: the print's equal the count's default ends in {114 - len(diff_s)} of 114 sūrahs"
                 + (f"; they differ in {', '.join(f'{s} (print {tot_p[s]}, count {tot_c[s]}, al-Bayān {bay[s]})' for s in diff_s)}."
                    if diff_s else "."))
        L.append(f"Total verses: print {sum(tot_p.values())}, count {sum(tot_c.values())}.")
        if not r["rows"]:
            L.append("")
            L.append("Every verse end is the count's default.")
        for x in r["rows"]:
            p = x["place"] or {}
            side = ("ends a verse" if x["print_ends"] else "does not end a verse")
            cs = ", ".join(p.get("cite") or []) if isinstance(p.get("cite"), list) else (p.get("cite") or "")
            if x["kind"] == "khulf":
                L.append(f"- **khulf** {x['slot']} {x['word']}: the table's default for {r['best']} "
                         f"{'ends' if x['count_ends'] else 'does not end'} a verse (khulf_default "
                         f"{p.get('khulf_default', True)}); KFGQPC's print takes the other side: it {side}. "
                         f"Cites: {cs}." + (f" Note: {p['note']}" if p.get("note") else ""))
            else:
                L.append(f"- **{x['kind']}** {x['slot']} {x['word']}: the print {side}, the count's default "
                         f"{'ends' if x['count_ends'] else 'does not end'} one; table place: "
                         + (f"ends {p.get('ends')}, khulf {p.get('khulf')}, cites {cs}" if p else "none (all counts agree here)")
                         + "".join(f". Data file: print: {d['print']}; count: {d['count']}"
                                   for d in entry(r["rawi"]).get("known_differences") or [] if x["slot"] == d["slot"]))
        cross = crossing_pages(r["rawi"])
        if cross:
            L.append(f"- verses over a page break (the page's last word, a Kūfī end, ends no verse of this count; the page "
                     f"shows no marker there): " + ", ".join(f"p{p} after {s}" for p, s in cross))
        for u in r["uncertain"]:
            L.append(f"- uncertain alignment: sūrah {u['surah']} verse {u['n']} ends on {u['kfgqpc']} → {u['slot']} "
                     f"{u.get('spine', '')}")
        for t in r["tiling"]:
            L.append(f"- tiling break: {t}")
    return "\n".join(L) + "\n"


def check(write: bool = True) -> list[dict]:
    res = []
    for r in kfgqpc_numbered(""):
        d = derive(r)
        d["proof"] = proof(r)
        res.append(d)
    if write:
        BUILD.mkdir(exist_ok=True)
        (BUILD / "numbering_check.md").write_text(report(res), encoding="utf-8")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["check", "derive"])
    a = ap.parse_args(argv)
    res = check()
    bad = 0
    for r in res:
        kinds = Counter(x["kind"] for x in r["rows"])
        pr = r["proof"]
        ok = not any(pr.values())
        bad += not ok or r["best"] != count(r["rawi"]) or bool(r["uncertain"]) or bool(r["tiling"])
        print(f"{r['rawi']:12} {r['verses']} verses, fits {r['best']:9} (data: {count(r['rawi'])}); differing "
              f"{len(r['rows'])} (khulf {kinds['khulf']}, finding {kinds['finding'] + kinds['finding (known_differences)']}); uncertain {len(r['uncertain'])}, "
              f"tiling {len(r['tiling'])}; data file = print: {'yes' if ok else pr}")
        if a.cmd == "derive":
            for x in r["rows"]:
                print(f"    {x['kind']:8} {x['slot']:10} print_ends={x['print_ends']} count_ends={x['count_ends']}")
    print(f"wrote {BUILD / 'numbering_check.md'}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
