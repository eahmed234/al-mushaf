"""The retrieval API's readings against KFGQPC's eight riwāyāt, whole sūrahs.

    python3 -m checks.api [--surah 1 2 3] [--rawi warsh ...] [--show N] [--jobs N]
    python3 -m checks.api --quick        # between edits: one rāwī (warsh), one sūrah (3), a few seconds

The (sūrah, rāwī) jobs are independent, so they run in parallel (`--jobs N`, default the CPU count;
`--jobs 1` runs them in this process). Lines and totals come out in the same order and are the
same whatever N is. `--rawi` / `--surah` given with `--quick` replace its defaults.

Each riwāyah's KFGQPC words are aligned with the API's reading of the sūrah (the rāwī's spine
projection; checks.spine shows they align without gaps). A word agrees when KFGQPC's form is the
API's text under some choice the rāwī has: the default reading, or one category switched to another
of his wujūh (a khulf). `unknown`: the API has no text (a farsh reading stored only as the book's
words). KFGQPC reads one wajh throughout, which the single switches cover.

Exit status 1 where a compared word is open (differs, and no entry of data/kfgqpc_explained.yaml names it), and where an
entry whose rāwī and sūrah were in the run explained no word of it (a stale entry). A word is unaligned where KFGQPC divides
the words otherwise than the spine, and is not compared: the run fails where a rāwī's sūrah has more or fewer of them than
`UNALIGNED` lists.
"""
from __future__ import annotations

import argparse
import difflib
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from typing import TYPE_CHECKING

from mushaf_core.text import TANWIN

from .kfgqpc import FILES, below, key, keys, nun_shaddah, opens_doubled, small, wasl_vowel
from .kfgqpc import skel as kskel
from .spine import BASMALAH, UNNUMBERED_BASMALAH, kwords

if TYPE_CHECKING:
    from mushaf_model.api import Mushaf


def candidates(m: Mushaf, rawi: str, ref: str, base: list | None = None) -> dict[str, set]:
    """slot → every text the rāwī's reading gives it, default and one switch at a time. A switch taḥrīr rules out alone is
    tried with one switch of another category too (Warsh's taqlīl of dhawāt al-yāʾ goes only with a badal other than his
    default qaṣr: KFGQPC reads one allowed combination throughout, which needs both switched). `base`: the default
    reading's words, where the caller has them."""
    base = base or m.read(rawi, ref, stop=False)
    out = {w.slot: ({w.text} if w.text is not None else set()) for w in base}
    choices = m.choices(rawi, ref, stop=False)
    sw = m.switches(rawi, ref, stop=False)  # each reading below as its difference from the default (Mushaf.switches)

    def add(choice):
        try:
            alt = sw(choice)
        except ValueError:  # taḥrīr rules the combination out
            return False
        for s, t in alt.items():
            if t is not None:
                out[s].add(t)
        return True
    for cat, ws in choices.items():
        for wj in list(ws)[1:]:
            if not add({cat: wj}):
                for c2, ws2 in choices.items():
                    if c2 != cat:
                        for wj2 in list(ws2)[1:]:
                            add({cat: wj, c2: wj2})
    # two switches on one word (Warsh's وَمَحۡيَايَ 6:162: taqlīl and the sākin yāʾ, KFGQPC's one wajh of the word)
    pairs = set()
    for w in base:
        cats = {r.cat for r in w.rules}  # (a listed place's choice is keyed cat@slot)
        cs = sorted(k for k in choices if len(choices[k]) > 1 and
                    (k in cats or (k.split("@")[0] in cats and k.endswith("@" + w.slot))))
        pairs |= {(a, b) for i, a in enumerate(cs) for b in cs[i + 1:]}
    for a, b in pairs:
        for wa in list(choices[a])[1:]:
            for wb in list(choices[b])[1:]:
                add({a: wa, b: wb})
    return out


TANWIN_CAT = "iltiqa_sakinayn_tanwin"
_ENDS_IN_TANWIN = re.compile("[" + "".join(TANWIN) + "][\u0627\u0649]?[^\u0621-\u064a]*$")


def tanwin_features(m: Mushaf, rawi: str, ref: str, base: list | None = None) -> dict[str, list[str]]:
    """slot of a tanwīn before a hamzat waṣl that opens with ḍamm → the rāwī's wujūh of its vowel (a feature: the text is the same)."""
    words = base or m.read(rawi, ref, stop=False)
    return {w.slot: list(r.wujuh) for w in words for r in w.rules if r.cat == TANWIN_CAT}


def tanwin_vowels(slots: list[str], hafs: dict, status: dict, feats: dict) -> list[tuple]:
    """Every word after a tanwīn whose first letter is Ḥafṣ's hamzat waṣl and on whose alif KFGQPC prints a vowel: (tanwīn slot,
    next slot, KFGQPC's word, its vowel, the wujūh the rāwī has there). Where the engine finds no ḍamm case the tanwīn is kasr
    (the iltiqa_sakinayn statements, and every other hamzat waṣl: the first sākin's kasr)."""
    out = []
    for i in range(1, len(slots)):
        p, s = slots[i - 1], slots[i]
        if s not in status or not hafs[s].startswith("\u0671") or not _ENDS_IN_TANWIN.search(hafs[p]):
            continue
        v = wasl_vowel(status[s][1])
        if v:
            out.append((p, s, status[s][1], v, feats.get(p, ["kasr"])))
    return out


def check(rawi: str, surah: int, m: Mushaf) -> dict:
    ref = str(surah)
    base = m.read(rawi, ref, stop=False)   # (the default reading: candidates, Ḥafṣ's words and the tanwīn look at it)
    cand = candidates(m, rawi, ref, base)
    slots = [s for s in cand if not (surah == 1 and rawi in UNNUMBERED_BASMALAH and s in BASMALAH)]  # their count
    kw = kwords(rawi)[surah]
    hafs = {w.slot: w.hafs for w in base}
    A = [kskel(hafs[s]) for s in slots]
    B = [kskel(w) for w in kw]
    res, rows, status = Counter(), [], {}
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        if tag != "equal" and i2 - i1 != j2 - j1:
            res["unaligned"] += i2 - i1
            continue
        for j, (s, k) in enumerate(zip(slots[i1:i2], kw[j1:j2]), j1):
            if not cand[s]:
                res["unknown"] += 1
                continue
            kk = keys(k)
            hit = [t for t in cand[s] if key(t) in kk]
            if hit and small(k) not in {small(t) for t in hit}:
                # the key agrees but the small wāw / yāʾ (a ṣilah, a yāʾ zāʾidah) does not
                res["small_differ"] += 1
                res["differ"] += 1
                status[s] = ("differ", k)
                rows.append((rawi, s, hafs[s], " / ".join(sorted(hit)) + "  (small wāw/yāʾ)", k))
            elif hit and below(k) not in {below(t) for t in hit}:
                # the key agrees but a hamzah is above its kashida in one and below it in the other
                res["below_differ"] += 1
                res["differ"] += 1
                status[s] = ("differ", k)
                rows.append((rawi, s, hafs[s], " / ".join(sorted(hit)) + "  (hamzah above or below the kashida)", k))
            elif hit and opens_doubled(k) not in {opens_doubled(t) for t in hit} and \
                    not nun_shaddah(rawi, kw[j - 1] if j else "", k):
                # the key agrees but the first letter's shaddah (the idghām of the word before) does not
                res["first_differ"] += 1
                res["differ"] += 1
                status[s] = ("differ", k)
                rows.append((rawi, s, hafs[s], " / ".join(sorted(hit)) + "  (first letter's shaddah)", k))
            elif hit:
                res["agree"] += 1
                status[s] = ("agree", k)
            else:
                res["differ"] += 1
                status[s] = ("differ", k)
                rows.append((rawi, s, hafs[s], " / ".join(sorted(cand[s])), k))
    # the tanwīn's vowel (a feature): KFGQPC's vowel on the next word's alif against the rāwī's wujūh there
    tv = tanwin_vowels(slots, hafs, status, tanwin_features(m, rawi, ref, base))
    for p, s, k, v, want in tv:
        res["tanwin_tested"] += 1
        if v not in want:
            res["tanwin_differ"] += 1
            if status[s][0] == "agree":
                res["agree"] -= 1
                res["differ"] += 1
                status[s] = ("differ", k)
                rows.append((rawi, s, hafs[s], f"(tanwīn {p}: {'/'.join(want)})", k))
    return {**res, "rows": rows, "status": status, "tanwin": [(rawi, *t) for t in tv]}


_EXPLAINED: dict | None = None


def explained() -> dict[tuple[str, str], str]:
    """(rāwī, slot) → the group id of data/kfgqpc_explained.yaml (KFGQPC's print and the check's limits, read group by group)."""
    global _EXPLAINED
    if _EXPLAINED is None:
        from mushaf_core import yamlio
        from mushaf_core.paths import DATA
        f = DATA / "kfgqpc_explained.yaml"
        groups = yamlio.safe_load(f.read_text(encoding="utf-8")) if f.exists() else []
        _EXPLAINED = {(r, s): g["id"] for g in groups or [] for r, ss in g["ruwat"].items() for s in ss}
    return _EXPLAINED


_M: Mushaf | None = None


def _init() -> None:
    global _M
    from mushaf_model.api import Mushaf
    _M = Mushaf()


def check_rows(rawi: str, surah: int, m: Mushaf | None = None) -> dict:
    """`check`'s counts and differing rows for one (rāwī, sūrah)."""
    r = check(rawi, surah, m or _M)
    return {k: v for k, v in r.items() if k not in ("status", "tanwin")}


def _job(args: tuple[str, int]) -> tuple[Counter, list]:
    """One (rāwī, sūrah): its counts and differing rows (the per-slot status stays in the worker)."""
    rawi, surah = args
    r = check_rows(rawi, surah, _M)
    ex = explained()
    c = Counter({k: v for k, v in r.items() if k not in ("rows", "status", "tanwin")})
    c["explained"] = sum(1 for x in r["rows"] if (x[0], x[1]) in ex)
    c["open"] = c["differ"] - c["explained"]
    return c, [x for x in r["rows"] if (x[0], x[1]) not in ex] + [(*x[:4], x[4] + "  [explained: " + ex[(x[0], x[1])] + "]")
                                                                   for x in r["rows"] if (x[0], x[1]) in ex]


# The words not compared, KFGQPC dividing them otherwise than the spine: sūrah → the ruwāt, each with that many words. The
# register only shrinks: a rāwī's sūrah with another number fails the run.
UNALIGNED = {
    27: {"hafs": 1, "shuba": 1, "warsh": 1, "qalun": 1, "susi": 1},
    36: {"hafs": 1, "shuba": 1, "warsh": 1, "qalun": 1, "qunbul": 1, "duri_abuamr": 1, "susi": 1},
    41: {"duri_abuamr": 2},
    73: {"duri_abuamr": 1, "susi": 1},
    75: {"bazzi": 2},
}


def stale(todo: list[tuple[str, int]], rows: list, ex: dict) -> list[str]:
    """The entries of `ex` (explained()) whose (rāwī, sūrah) is in `todo` and that no differing row of the run is."""
    ran, used = set(todo), {(x[0], x[1]) for x in rows}
    return [f"{rawi} {slot} ({group})" for (rawi, slot), group in ex.items()
            if (rawi, int(slot.split(":")[0])) in ran and (rawi, slot) not in used]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--surah", type=int, nargs="+", default=None, help="default 1 2 3 (3 with --quick)")
    ap.add_argument("--all", action="store_true", help="every sūrah")
    ap.add_argument("--rawi", nargs="+", choices=list(FILES), default=None, help="default all eight (warsh with --quick)")
    ap.add_argument("--quick", action="store_true", help="warsh, sūrah 3, unless --rawi / --surah say otherwise")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="processes (default: CPU count; 1: serial)")
    a = ap.parse_args()
    surahs = a.surah or (list(range(1, 115)) if a.all else [3] if a.quick else [1, 2, 3])
    ruwat = a.rawi or (["warsh"] if a.quick else list(FILES))
    todo = [(rawi, s) for s in surahs for rawi in ruwat]
    tot, differing, loose = Counter(), [], []
    if a.jobs > 1 and len(todo) > 1:
        with ProcessPoolExecutor(min(a.jobs, len(todo)), initializer=_init) as ex:
            results = list(ex.map(_job, todo))
    else:
        _init()
        results = map(_job, todo)  # lazily: lines print as each job finishes
    for (rawi, s), (res, rows) in zip(todo, results):
        tot.update(res)
        differing += rows
        if res.get("unaligned", 0) != UNALIGNED.get(s, {}).get(rawi, 0):
            loose.append(f"{rawi} sūrah {s}: {res.get('unaligned', 0)} unaligned, {UNALIGNED.get(s, {}).get(rawi, 0)} listed")
        print(f"{s:3} {rawi:12} agree {res.get('agree', 0):5}  differ {res.get('differ', 0):4} (explained {res.get('explained', 0)}, "
              f"open {res.get('open', 0)})  unknown {res.get('unknown', 0):3}  unaligned {res.get('unaligned', 0)}")
        for x in rows[: a.show]:
            print("     ", *x)
    n = tot["agree"] + tot["differ"]
    print(f"total: {tot['agree']}/{n} agree ({100 * tot['agree'] / max(n, 1):.1f}%), {tot['unknown']} unknown, "
          f"{tot['unaligned']} unaligned")
    print(f"of the {tot['differ']} that differ: explained {tot['explained']} (data/kfgqpc_explained.yaml), open {tot['open']}")
    print(f"small wāw / yāʾ (ṣilah, yāʾāt al-zawāʾid): {tot['small_differ']} words agree on the key and differ on them")
    print(f"first letter's shaddah (the merge of the word before): {tot['first_differ']} words agree on the key and "
          f"differ on it")
    print(f"hamzah above or below a kashida: {tot['below_differ']} words agree on the key and differ on it")
    print(f"tanwīn's vowel (KFGQPC's vowel on the next word's alif): {tot['tanwin_tested']} places tested, "
          f"{tot['tanwin_differ']} differ")
    old = stale(todo, differing, explained())
    for x in old:
        print(f"stale entry of data/kfgqpc_explained.yaml, explains no word: {x}")
    for x in loose:
        print(f"unaligned words, not as UNALIGNED lists them: {x}")
    if tot["open"] or old or loose:
        sys.exit(f"checks.api failed: {tot['open']} open, {len(old)} stale, {len(loose)} with unaligned words not as listed")


if __name__ == "__main__":
    main()
