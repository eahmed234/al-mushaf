"""Readers' helper for the verse-count table (data/counts.yaml).

    python3 -m pipeline.counts ayah S:A [S:A2]   the verse's words with their slot ids (Kūfī numbering)
    python3 -m pipeline.counts find S REGEX       words of sūrah S matching REGEX (diacritics folded), with context
    python3 -m pipeline.counts check FILE.json    validate a reader's file: slots, Kūfī ends, totals' arithmetic
    python3 -m pipeline.counts build              merge pipeline/out/counts/*.json (and the audit's FIXES) into data/counts.yaml

A reader's file (pipeline/out/counts/<range>.json) is
    {"surahs": [{"surah": 2,
                 "totals": {"madani1": 285, "madani2": 285, "makki": 285, "basri": 287, "dimashqi": 285, "kufi": 286},
                 "totals_cite": "bayan 140",
                 "himsi_total": null,
                 "faraid_n": 11, "bayan_n": 11,
                 "places": [{"slot": "2:1:1", "quote": "الم", "kufi_ayah": 1,
                             "ends": {"madani1": false, "madani2": false, "makki": false, "basri": false,
                                      "dimashqi": false, "himsi": false, "kufi": true},
                             "faraid": 28, "bayan": 140, "note": ""}]}]}
`ends` values: true, false, or "khulf" (the book reports a khulf within that count; say which in `note`).
"""
from __future__ import annotations

import json
import re
import sys
from functools import lru_cache

from mushaf_core.spine import items, wid

COUNTS = ("madani1", "madani2", "makki", "basri", "dimashqi", "himsi", "kufi")
TOTALED = ("madani1", "madani2", "makki", "basri", "dimashqi", "kufi")

_MARKS = re.compile("[\u0610-\u061A\u064B-\u065F\u06D6-\u06ED\u0640]")
_ALIF = str.maketrans("أإآٱىؤئ", "اااايوي")


def fold(s: str) -> str:
    """Letters only: marks and tatweel dropped, dagger alif as alif, hamzah seats and alif maqṣūrah folded."""
    return _MARKS.sub("", s.replace("\u0649\u0670", "\u0649").replace("\u0670", "ا")).translate(_ALIF)


def _text(it):
    return "".join(chr(int(c[2:], 16)) for cl in it["clusters"] for c in cl["cps"].split())


@lru_cache(maxsize=1)
def verses() -> dict[tuple[int, int], list[tuple[str, str]]]:
    """(sūrah, āyah) → [(slot, text)] in order, Kūfī numbering."""
    out: dict[tuple[int, int], list[tuple[str, str]]] = {}
    for it in items():
        if it["kind"] == "word":
            s, a, _ = wid(it["id"])
            out.setdefault((s, a), []).append((it["id"], _text(it)))
    return out


def n_ayat(s: int) -> int:
    return max(a for (ss, a) in verses() if ss == s)


def is_verse_end(slot: str) -> bool:
    s, a, w = wid(slot)
    return verses()[(s, a)][-1][0] == slot


def slot_exists(slot: str) -> bool:
    try:
        s, a, w = wid(slot)
    except ValueError:
        return False
    return any(sl == slot for sl, _ in verses().get((s, a), []))


def cmd_ayah(args):
    lo = args[0]
    hi = args[1] if len(args) > 1 else lo
    s, a = map(int, lo.split(":"))
    s2, a2 = map(int, hi.split(":"))
    for ayah in range(a, a2 + 1):
        ws = verses().get((s, ayah))
        if not ws:
            continue
        print(f"{s}:{ayah}  " + "  ".join(f"{t}[{sl.split(':')[2]}]" for sl, t in ws) + "  ۝")


def cmd_find(args):
    s = int(args[0])
    rx = re.compile(fold(args[1]))
    for (ss, a), ws in sorted(verses().items()):
        if ss != s:
            continue
        for i, (sl, t) in enumerate(ws):
            if rx.search(fold(t)):
                ctx = " ".join(x for _, x in ws[max(0, i - 3): i + 4])
                end = " ۝END" if i == len(ws) - 1 else ""
                print(f"{sl}  {t}{end}   … {ctx}")


def check_surah(su: dict) -> list[str]:
    errs = []
    s = su["surah"]
    n = n_ayat(s)
    places = su.get("places", [])
    seen = set()
    for p in places:
        sl = p.get("slot")
        tag = f"{s} {sl} «{p.get('quote', '')}»"
        if not sl or not slot_exists(sl):
            errs.append(f"{tag}: slot not in the spine")
            continue
        if sl in seen:
            errs.append(f"{tag}: slot twice")
        seen.add(sl)
        ends = p.get("ends", {})
        if set(ends) != set(COUNTS):
            errs.append(f"{tag}: ends must name all of {COUNTS}")
            continue
        if ends["kufi"] is True and not is_verse_end(sl):
            errs.append(f"{tag}: Kūfī ends here but the spine has no verse end after this slot")
        if ends["kufi"] is False and is_verse_end(sl):
            errs.append(f"{tag}: Kūfī does not end here but the spine does")
        vals = [ends[c] for c in COUNTS]
        if all(v is True for v in vals) or all(v is False for v in vals):
            errs.append(f"{tag}: every count agrees: not a differing place")
        if not p.get("faraid") and not p.get("bayan"):
            errs.append(f"{tag}: no page cited")
    tot = su.get("totals") or {}
    if tot.get("kufi") is not None and tot["kufi"] != n:
        errs.append(f"{s}: Kūfī total {tot['kufi']} ≠ spine {n}")
    for c in TOTALED:
        if c == "kufi" or tot.get(c) is None:
            continue
        for khulf_as in (True, False):
            calc = n
            for p in places:
                e = p.get("ends", {})
                v = e.get(c)
                v = khulf_as if v == "khulf" else v
                k = e.get("kufi")
                k = khulf_as if k == "khulf" else k
                if k is True and v is False:
                    calc -= 1
                if k is False and v is True:
                    calc += 1
            if calc == tot[c]:
                break
        else:
            errs.append(f"{s}: {c} total {tot[c]} ≠ computed {calc}")
    return errs


def cmd_check(args):
    data = json.loads(open(args[0], encoding="utf-8").read())
    bad = 0
    for su in data["surahs"]:
        for e in check_surah(su):
            print(e)
            bad += 1
    print(f"{len(data['surahs'])} sūrahs, {sum(len(s.get('places', [])) for s in data['surahs'])} places, {bad} problems")
    return 1 if bad else 0


# The audit's corrections to the readers' files, each read on its page: (sūrah, slot) → fields to set. A slot not in a
# reader's file is a place the reader missed (a full place: ends, faraid, bayan, note).
FIXES: dict[tuple[int, str], dict] = {}
# Places a reader wrote that the audit found are no place (sūrah, slot) → why.
DROP: dict[tuple[int, str], str] = {}

HEADER = """\
# ʿAdd al-āy: where the seven counts end a verse (mushaf_core/counts.py reads it; checks/counts.py checks it).
# Built by `python3 -m pipeline.counts build` from the readers' files (pipeline/out/counts/, gitignored) and the audit's
# FIXES in pipeline/counts.py. Main source al-Qāḍī, «نفائس البيان شرح الفرائد الحسان» (faraid, Aljam3 3509/8429), page by
# page; second witness al-Dānī, «البيان في عد آي القرآن» (bayan, Aljam3 3482/8369), whose sūrah sections give the totals.
# The spine is Ḥafṣ's text in the Kūfī numbering: agreed verse ends are the spine's and have no entry. Each place is the
# slot after which some count ends a verse and another does not; `ends` names the counts that end one there, `khulf` a
# count the book reports a khulf in (`khulf_default`: the side its total counts), `bayan_ends` al-Bayān's own where it
# differs (the six counts it covers), `word` the spine's word at the slot. `totals` are al-Bayān's per sūrah (the Ḥimṣī
# has none there; faraid 26 gives its whole: 6232).
"""


def cmd_build(args):
    import glob
    import yaml
    from mushaf_core.counts import PATH
    from mushaf_core.spine import words
    W = words()
    surahs = {}
    for f in sorted(glob.glob("pipeline/out/counts/*.json")):
        for su in json.loads(open(f, encoding="utf-8").read())["surahs"]:
            surahs[su["surah"]] = su
    missing = sorted(set(range(1, 115)) - set(surahs))
    if missing:
        print(f"sūrahs missing: {missing}")
    for (s, slot), fx in FIXES.items():
        ps = surahs[s].setdefault("places", [])
        p = next((p for p in ps if p["slot"] == slot), None)
        if p is None:
            ps.append({"slot": slot, **fx})
        else:
            p.update(fx)
    out = {}
    for s in sorted(surahs):
        su = surahs[s]
        places = []
        for p in sorted(su.get("places") or [], key=lambda p: wid(p["slot"])):
            if (s, p["slot"]) in DROP:
                continue
            e = p["ends"]
            x = {"slot": p["slot"], "word": W.get(p["slot"]), "ends": [c for c in COUNTS if e.get(c) is True]}
            kh = [c for c in COUNTS if e.get(c) == "khulf"]
            if kh:
                x["khulf"] = kh
                x["khulf_default"] = p.get("khulf_default", True)
            if p.get("bayan_ends"):
                be = [c for c in TOTALED if p["bayan_ends"].get(c) is True]
                bk = [c for c in TOTALED if p["bayan_ends"].get(c) == "khulf"]
                if be != [c for c in x["ends"] if c != "himsi"] or bk:
                    x["bayan_ends"] = be + [f"{c} (khulf)" for c in bk]
            cite = []
            for book in ("faraid", "bayan"):
                v = p.get(book)
                for n in (v if isinstance(v, list) else [v] if v else []):
                    cite.append(f"{book} {n}")
            x["cite"] = cite
            if p.get("note"):
                x["note"] = p["note"]
            places.append(x)
        e = {"totals": {c: su["totals"].get(c) for c in TOTALED if (su.get("totals") or {}).get(c) is not None},
             "cite": su.get("totals_cite")}
        if su.get("note"):
            e["note"] = su["note"]
        e["places"] = places
        out[s] = e
    for s, e in out.items():  # a khulf place's default: the side the sūrah's total counts
        for x in e["places"]:
            for c in x.get("khulf") or []:
                t = e["totals"].get(c)
                if t is None:
                    continue
                n = n_ayat(s)
                def calc(v):
                    k = 0
                    for y in e["places"]:
                        here = v if (y is x) else ((y.get("khulf_default", True) if c in (y.get("khulf") or []) else c in y["ends"]))
                        k += (here and "kufi" not in y["ends"]) - ((not here) and "kufi" in y["ends"])
                    return n + k
                if calc(True) != t and calc(False) == t:
                    x["khulf_default"] = False
    body = yaml.safe_dump({"surahs": out}, allow_unicode=True, sort_keys=False, width=140)
    PATH.write_text(HEADER + body, encoding="utf-8")
    print(f"wrote {PATH}: {len(out)} sūrahs, {sum(len(e['places']) for e in out.values())} places")


def main(argv):
    cmd, *rest = argv
    return {"ayah": cmd_ayah, "find": cmd_find, "check": cmd_check, "build": cmd_build}[cmd](rest) or 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
