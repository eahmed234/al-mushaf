"""The verse-count table (data/counts.yaml) checked three ways, report build/counts.md.

    python3 -m checks.counts [--surah N …]

1. Arithmetic, every sūrah and count: each place's slot is in the spine; the Kūfī ends a verse at a place exactly
   when the spine does; the Kūfī total is the spine's verse count; every other count's total (al-Bayān's, as stored)
   is the spine's count less the Kūfī ends it lacks plus its own ends the Kūfī lacks. A khulf place may fall either
   way: the total says which side the book counted (the place's `khulf_default`).
2. KFGQPC's eight prints: each print's own verse ends (its words aligned to the spine's) against each count's ends.
   For every print, the count it matches in the most sūrahs, and every sūrah where it matches none, with the slots.
3. The `ras_ay:<count>` tags (data/statements/tags.yaml), the verse ends the engine's imālah reads: in the eleven sūrahs
   they are this table's ends, for every count.
"""
from __future__ import annotations

import argparse
import difflib
import re
from collections import Counter
from functools import lru_cache

from mushaf_core import counts as C
from mushaf_core.kfgqpc import load
from mushaf_core.paths import BUILD, DATA
from mushaf_core.spine import wid, words
from mushaf_core.yamlio import load_cached

from .kfgqpc import FILES, PRINTS

NUM = re.compile("[٠-٩۰-۹]+|[ۖ-۞]")
_DROP = re.compile("[^ء-غف-ي]")
_FOLD = str.maketrans("أإآٱىؤئة", "ااااييوه")


@lru_cache(maxsize=None)  # a pure function of the word, asked of the spine's 77,430 words once per print
def skel(w: str) -> str:
    """Consonantal skeleton for alignment: letters only, hamzah seats and alifs folded, alifs dropped."""
    return _DROP.sub("", w.translate(_FOLD)).replace("ا", "").replace("ء", "").replace("ي", "").replace("و", "")


@lru_cache(maxsize=1)
def spine_by_surah() -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    for w in words():
        out.setdefault(wid(w)[0], []).append(w)
    return out


def arithmetic(surahs) -> list[str]:
    errs = []
    sw = spine_by_surah()
    ends_k = C.spine_ends()
    for s in surahs:
        n = sum(1 for w in sw[s] if w in ends_k)
        ps = C.places(s)
        tot = C.totals(s)
        seen = set()
        for p in ps:
            sl = p["slot"]
            if sl not in set(sw[s]):
                errs.append(f"{s}: {sl} not in the spine")
                continue
            if sl in seen:
                errs.append(f"{s}: {sl} twice")
            seen.add(sl)
            if ("kufi" in p["ends"]) != (sl in ends_k):
                errs.append(f"{s}: {sl} Kūfī {'ends' if 'kufi' in p['ends'] else 'does not end'} here, the spine "
                            f"{'does' if sl in ends_k else 'does not'}")
        if tot.get("kufi") != n:
            errs.append(f"{s}: Kūfī total {tot.get('kufi')} ≠ spine {n}")
        for c, t in tot.items():
            if c == "kufi" or t is None:
                continue
            calc = n - sum(1 for p in ps if "kufi" in p["ends"] and not C._ends_here(p, c, None)) \
                + sum(1 for p in ps if "kufi" not in p["ends"] and C._ends_here(p, c, None))
            if calc != t:
                errs.append(f"{s}: {c} total {t} ≠ computed {calc}")
    return errs


@lru_cache(maxsize=None)
def print_ends(rawi: str) -> dict[int, tuple[int, set[str]]]:
    """sūrah → (the print's verse count, the spine slots its verses end after)."""
    d = load(PRINTS / FILES[rawi])
    sk = "sura_no" if "sura_no" in d[0] else "sora"
    per: dict[int, list[list[str]]] = {}
    for a in d:
        ws = [w for w in a["aya_text"].replace("\xa0", " ").split() if not NUM.fullmatch(w)]
        per.setdefault(a[sk], []).append(ws)
    out = {}
    for s, verses in per.items():
        kw, last = [], []
        for v in verses:
            kw += v
            last.append(len(kw) - 1)
        sp = spine_by_surah()[s]
        spw = words()
        a = [skel(w) for w in kw]
        b = [skel(spw[w]) for w in sp]
        m = {}
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
                for k in range(i2 - i1):
                    m[i1 + k] = j1 + k
            elif tag == "replace" or tag == "delete":
                for k in range(i1, i2):
                    m[k] = j2 - 1 if j2 > j1 else j1 - 1  # a word merged or split: the block's last spine word
        out[s] = (len(verses), {sp[m[i]] for i in last if m.get(i, -1) >= 0})
    return out


def kfgqpc(surahs) -> dict:
    res = {}
    for r in FILES:
        pe = print_ends(r)
        match = Counter()
        none = []
        total = 0
        for s in surahs:
            n, got = pe[s]
            total += n
            sp = set(spine_by_surah()[s])
            hits = [c for c in C.COUNTS if (C.ends(c) & sp) == got]
            for c in hits:
                match[c] += 1
            if not hits:
                none.append(s)
        res[r] = {"verses": total, "match": dict(match), "none": none}
    return res


def diff(rawi: str, count: str, s: int) -> tuple[list[str], list[str]]:
    """(slots the print ends a verse after and the count does not, the reverse)."""
    sp = set(spine_by_surah()[s])
    got = print_ends(rawi)[s][1]
    want = C.ends(count) & sp
    return sorted(got - want, key=wid), sorted(want - got, key=wid)


RAS_AY = (20, 53, 70, 75, 79, 80, 87, 91, 92, 93, 96)   # the eleven sūrahs (wafi 146)


def ras_ay(surahs=RAS_AY, tags: dict | None = None) -> list[str]:
    """Where the verse ends the engine reads (`ras_ay:<count>`) are not the table's; `tags`: tags.yaml, as a value."""
    tags = load_cached(DATA / "statements" / "tags.yaml") if tags is None else tags
    errs = []
    for c in C.COUNTS:
        name = f"ras_ay:{c}"
        have = set(tags.get(name, ()))
        want = {s for s in C.ends(c) if wid(s)[0] in RAS_AY}
        errs += [f"{wid(s)[0]}: {name} has {s}, no verse end of the table" for s in sorted(have - want, key=wid)
                 if wid(s)[0] in surahs or wid(s)[0] not in RAS_AY]
        errs += [f"{wid(s)[0]}: {name} lacks {s}, a verse end of the table" for s in sorted(want - have, key=wid)
                 if wid(s)[0] in surahs]
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surah", nargs="*", type=int)
    a = ap.parse_args()
    surahs = a.surah or list(range(1, 115))
    lines = ["# Verse counts (data/counts.yaml)", ""]
    errs = arithmetic(surahs)
    tagged = ras_ay(surahs)
    places = [p for s in surahs for p in C.places(s)]
    lines += [f"## Arithmetic: {len(surahs)} sūrahs, {len(places)} differing places, {len(errs)} problems", ""]
    lines += [f"- {e}" for e in errs] or ["Every sūrah closes for every count with a total."]
    lines += ["", "Differing places per count (ends the Kūfī lacks / Kūfī ends it lacks):", ""]
    for c in C.COUNTS:
        plus = sum(1 for p in places if "kufi" not in p["ends"] and C._ends_here(p, c, None))
        minus = sum(1 for p in places if "kufi" in p["ends"] and not C._ends_here(p, c, None))
        tot = sum(1 for _ in C.ends(c) if wid(_)[0] in set(surahs))
        lines.append(f"- {C.NAMES[c]}: +{plus} / −{minus}, verses {tot}")
    lines += ["", f"## The engine's verse ends (tags.yaml): {len(tagged)} problems", ""] + [f"- {e}" for e in tagged]
    lines += ["", "## KFGQPC's prints: which count each numbers by", ""]
    res = kfgqpc(surahs)
    for r, v in res.items():
        best = max(v["match"], key=v["match"].get) if v["match"] else None
        lines.append(f"- **{r}**: {v['verses']} verses; sūrahs matching each count exactly: "
                     + ", ".join(f"{C.NAMES[c]} {n}" for c, n in sorted(v["match"].items(), key=lambda x: -x[1])))
        if best:
            for s in surahs:
                plus, minus = diff(r, best, s)
                if plus or minus:
                    also = [C.NAMES[c] for c in C.COUNTS if not any(diff(r, c, s))]
                    kh = [p["slot"] for p in C.places(s) if p.get("khulf") and p["slot"] in set(plus) | set(minus)]
                    lines.append(f"  - {s} against {C.NAMES[best]}: print ends after {plus or '—'}, the count after {minus or '—'}"
                                 + (f"; a khulf place of the table: {kh}" if kh else "")
                                 + (f"; matches {', '.join(also)}" if also else "; matches no count"))
    BUILD.mkdir(exist_ok=True)
    (BUILD / "counts.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:4 + len(errs) + 12]))
    print("\n".join(tagged) or "the engine's verse ends (tags.yaml) are the table's")
    print(f"wrote {BUILD / 'counts.md'}")
    return 1 if errs or tagged else 0


if __name__ == "__main__":
    raise SystemExit(main())
