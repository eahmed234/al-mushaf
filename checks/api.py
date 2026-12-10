"""The retrieval API's readings against KFGQPC's eight riwāyāt, whole sūrahs.

    python3 -m checks.api [--surah 1 2 3] [--rawi warsh ...] [--farsh books|budur] [--show N] [--jobs N]
    python3 -m checks.api --quick        # between edits: one rāwī (warsh), one sūrah (3), a few seconds
    python3 -m checks.api --engine old   # the old engine (default: render.engine's, the model since stage 4)

The (sūrah, rāwī) jobs are independent, so they run in parallel (`--jobs N`, default the CPU count;
`--jobs 1` runs them in this process). Lines and totals come out in the same order and are the
same whatever N is. `--rawi` / `--surah` given with `--quick` replace its defaults.

Each riwāyah's KFGQPC words are aligned with the API's reading of the sūrah (the rāwī's spine
projection; checks.spine shows they align without gaps). A word agrees when KFGQPC's form is the
API's text under some choice the rāwī has: the default reading, or one category switched to another
of his wujūh (a khulf). `unknown`: the API has no text (a farsh reading stored only as the book's
words). KFGQPC reads one wajh throughout, which the single switches cover.

The engine is render.engine's (`--engine`, MUSHAF_ENGINE; the model by default since stage 4, 2026-12-10): both have
one call signature, and the result cache keys each engine's rows apart (`check_rows`). `_occs_once` speeds the old
engine only (it memoises the old engine's own `_occs`); the model's facade memoises its runs itself.
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import difflib
import os
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from typing import TYPE_CHECKING

from mushaf_data.usul import TANWIN
from render import engine

from .kfgqpc import FILES, key, keys, small, wasl_vowel
from .kfgqpc import skel as kskel
from .spine import BASMALAH, UNNUMBERED_BASMALAH, kwords

if TYPE_CHECKING:
    from mushaf_model.api import Mushaf   # either engine's (render.engine): one call signature


def candidates(m: Mushaf, rawi: str, ref: str) -> dict[str, set]:
    """slot → every text the rāwī's reading gives it, default and one switch at a time. A switch taḥrīr rules out alone is
    tried with one switch of another category too (Warsh's taqlīl of dhawāt al-yāʾ goes only with a badal other than his
    default qaṣr: KFGQPC reads one allowed combination throughout, which needs both switched)."""
    base = m.read(rawi, ref, stop=False)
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


def tanwin_features(m: Mushaf, rawi: str, ref: str) -> dict[str, list[str]]:
    """slot of a tanwīn before a hamzat waṣl that opens with ḍamm → the rāwī's wujūh of its vowel (a feature: the text is the same)."""
    return {w.slot: list(r.wujuh) for w in m.read(rawi, ref, stop=False) for r in w.rules if r.cat == TANWIN_CAT}


def tanwin_vowels(slots: list[str], hafs: dict, status: dict, feats: dict) -> list[tuple]:
    """Every word after a tanwīn whose first letter is Ḥafṣ's hamzat waṣl and on whose alif KFGQPC prints a vowel: (tanwīn slot,
    next slot, KFGQPC's word, its vowel, the wujūh the rāwī has there). Where the engine finds no ḍamm case the tanwīn is kasr
    (data/usul/iltiqa_sakinayn.yaml cases 4 and 5, and every other hamzat waṣl: the first sākin's kasr)."""
    out = []
    for i in range(1, len(slots)):
        p, s = slots[i - 1], slots[i]
        if s not in status or not hafs[s].startswith("\u0671") or not _ENDS_IN_TANWIN.search(hafs[p]):
            continue
        v = wasl_vowel(status[s][1])
        if v:
            out.append((p, s, status[s][1], v, feats.get(p, ["kasr"])))
    return out


@contextlib.contextmanager
def _occs_once(m: Mushaf):
    """For one check: the old engine's detection (Mushaf._occs) run once per word list and stop, not once per
    reading (a sūrah's default, each single switch, Ḥafṣ's words and the tanwīn features all detect on the
    same words). Each call gets fresh copies of the occurrences, since a reading sets their `key`; nothing
    is kept after the check, so a patch made between checks is always seen (build/fast_tests.md). The model's
    facade has no `_occs` (it memoises its runs itself): there only the default reading is read once."""
    has_occs = hasattr(m, "_occs")
    real, seen = (m._occs if has_occs else None), {}
    real_read, got = m.read, {}

    def occs(rawi, ws, stop):
        k = (rawi, tuple(ws), stop)
        if k not in seen:
            seen[k] = real(rawi, ws, stop)
        return [dataclasses.replace(o) for o in seen[k]]

    def read(rawi, ref, choice=None, stop=None, marks=False):
        # the default reading, asked for three times by one check (candidates, Ḥafṣ's words, the tanwīn): read once (its
        # words are only looked at)
        if choice or marks:
            return real_read(rawi, ref, choice=choice, stop=stop, marks=marks)
        k = (rawi, ref, stop)
        if k not in got:
            got[k] = real_read(rawi, ref, stop=stop)
        return got[k]
    if has_occs:
        m._occs = occs
    m.read = read
    try:
        yield
    finally:
        if has_occs:
            del m._occs
        del m.read


def check(rawi: str, surah: int, m: Mushaf) -> dict:
    with _occs_once(m):
        return _check(rawi, surah, m)


def _check(rawi: str, surah: int, m: Mushaf) -> dict:
    ref = str(surah)
    cand = candidates(m, rawi, ref)
    slots = [s for s in cand if not (surah == 1 and rawi in UNNUMBERED_BASMALAH and s in BASMALAH)]  # their count
    kw = kwords(rawi)[surah]
    hafs = {w.slot: w.hafs for w in m.read(rawi, ref, stop=False)}
    A = [kskel(hafs[s]) for s in slots]
    B = [kskel(w) for w in kw]
    res, rows, status = Counter(), [], {}
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        if tag != "equal" and i2 - i1 != j2 - j1:
            res["unaligned"] += i2 - i1
            continue
        for s, k in zip(slots[i1:i2], kw[j1:j2]):
            if not cand[s]:
                res["unknown"] += 1
                continue
            kk = keys(k)
            hit = [t for t in cand[s] if key(t) in kk]
            if hit and small(k) not in {small(t) for t in hit}:
                # guard 4: the key agrees but the small wāw / yāʾ (a ṣilah, a yāʾ zāʾidah) does not
                res["small_differ"] += 1
                res["differ"] += 1
                status[s] = ("differ", k)
                rows.append((rawi, s, hafs[s], " / ".join(sorted(hit)) + "  (small wāw/yāʾ)", k))
            elif hit:
                res["agree"] += 1
                status[s] = ("agree", k)
            else:
                res["differ"] += 1
                status[s] = ("differ", k)
                rows.append((rawi, s, hafs[s], " / ".join(sorted(cand[s])), k))
    # the tanwīn's vowel (a feature): KFGQPC's vowel on the next word's alif against the rāwī's wujūh there
    tv = tanwin_vowels(slots, hafs, status, tanwin_features(m, rawi, ref))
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
        import yaml
        from mushaf_data.paths import DATA
        f = DATA / "kfgqpc_explained.yaml"
        groups = yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else []
        _EXPLAINED = {(r, s): g["id"] for g in groups or [] for r, ss in g["ruwat"].items() for s in ss}
    return _EXPLAINED


_M: Mushaf | None = None


def _init(farsh: str) -> None:
    global _M
    _M = engine.Mushaf(farsh=farsh)


def check_rows(rawi: str, surah: int, m: Mushaf | None = None) -> dict:
    """`check`'s counts and differing rows for one (rāwī, sūrah), from the result cache (mushaf_data.cache: any change to an
    input file is a miss) or computed. The key names the engine (render.engine.of), so one engine's rows are never
    served for the other's."""
    from mushaf_data import cache
    m = m or _M
    eng = engine.of(m)

    def run():
        r = check(rawi, surah, m)
        return {"counts": {k: v for k, v in r.items() if k not in ("rows", "status", "tanwin")}, "rows": r["rows"]}
    if eng is None:  # (a subclass reads otherwise: never cached)
        r = run()
        return {**r["counts"], "rows": [tuple(x) for x in r["rows"]]}
    r = cache.get("api", (eng, m.source, m.edition, ",".join(m.options), rawi, surah), run)
    return {**r["counts"], "rows": [tuple(x) for x in r["rows"]]}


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


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--surah", type=int, nargs="+", default=None, help="default 1 2 3 (3 with --quick)")
    ap.add_argument("--rawi", nargs="+", choices=list(FILES), default=None, help="default all eight (warsh with --quick)")
    ap.add_argument("--quick", action="store_true", help="warsh, sūrah 3, unless --rawi / --surah say otherwise")
    ap.add_argument("--farsh", default="books")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="processes (default: CPU count; 1: serial)")
    ap.add_argument("--no-cache", action="store_true", help="read everything again (mushaf_data.cache: build/cache/)")
    engine.add_argument(ap)
    a = ap.parse_args()
    engine.use(a.engine)   # (before the pool: its workers inherit MUSHAF_ENGINE)
    if a.no_cache:
        from mushaf_data import cache
        cache.enabled(False)
    surahs = a.surah or ([3] if a.quick else [1, 2, 3])
    ruwat = a.rawi or (["warsh"] if a.quick else list(FILES))
    todo = [(rawi, s) for s in surahs for rawi in ruwat]
    tot = Counter()
    if a.jobs > 1 and len(todo) > 1:
        with ProcessPoolExecutor(min(a.jobs, len(todo)), initializer=_init, initargs=(a.farsh,)) as ex:
            results = list(ex.map(_job, todo))
    else:
        _init(a.farsh)
        results = map(_job, todo)  # lazily: lines print as each job finishes
    for (rawi, s), (res, rows) in zip(todo, results):
        tot.update(res)
        print(f"{s:3} {rawi:12} agree {res.get('agree', 0):5}  differ {res.get('differ', 0):4} (explained {res.get('explained', 0)}, "
              f"open {res.get('open', 0)})  unknown {res.get('unknown', 0):3}  unaligned {res.get('unaligned', 0)}")
        for x in rows[: a.show]:
            print("     ", *x)
    n = tot["agree"] + tot["differ"]
    print(f"total: {tot['agree']}/{n} agree ({100 * tot['agree'] / max(n, 1):.1f}%), {tot['unknown']} unknown, "
          f"{tot['unaligned']} unaligned")
    print(f"of the {tot['differ']} that differ: explained {tot['explained']} (data/kfgqpc_explained.yaml), open {tot['open']}")
    print(f"small wāw / yāʾ (ṣilah, yāʾāt al-zawāʾid; guard 4): {tot['small_differ']} words agree on the key and differ on them")
    print(f"tanwīn's vowel (KFGQPC's vowel on the next word's alif): {tot['tanwin_tested']} places tested, "
          f"{tot['tanwin_differ']} differ")
    print(f"engine: {engine.name()} (render.engine)")


if __name__ == "__main__":
    main()
