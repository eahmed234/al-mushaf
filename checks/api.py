"""The retrieval API's readings against KFGQPC's eight riwāyāt, whole sūrahs.

    python3 -m checks.api [--surah 1 2 3] [--rawi warsh ...] [--farsh books|budur] [--show N] [--jobs N]
    python3 -m checks.api --quick        # between edits: one rāwī (warsh), one sūrah (3), a few seconds

The (sūrah, rāwī) jobs are independent, so they run in parallel (`--jobs N`, default the CPU count;
`--jobs 1` runs them in this process). Lines and totals come out in the same order and are the
same whatever N is. `--rawi` / `--surah` given with `--quick` replace its defaults.

Each riwāyah's KFGQPC words are aligned with the API's reading of the sūrah (the rāwī's spine
projection; checks.spine shows they align without gaps). A word agrees when KFGQPC's form is the
API's text under some choice the rāwī has: the default reading, or one category switched to another
of his wujūh (a khulf). `unknown`: the API has no text (a farsh reading stored only as the book's
words). KFGQPC reads one wajh throughout, which the single switches cover.

The engine is the model (`mushaf_model.api`). Its facade memoises its runs itself; `_occs_once` only reads the default
reading once per check.
"""
from __future__ import annotations

import argparse
import contextlib
import difflib
import functools
import hashlib
import os
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from typing import TYPE_CHECKING

from mushaf_core.text import TANWIN

from .candidates import candidates  # noqa: F401 (lives apart so tools/recorded.py can use it with mushaf_core refused)
from .kfgqpc import FILES, MIRROR, key, keys, small, wasl_vowel
from .kfgqpc import skel as kskel
from .spine import BASMALAH, UNNUMBERED_BASMALAH, kwords

if TYPE_CHECKING:
    from mushaf_model.api import Mushaf


TANWIN_CAT = "iltiqa_sakinayn_tanwin"
_ENDS_IN_TANWIN = re.compile("[" + "".join(TANWIN) + "][\u0627\u0649]?[^\u0621-\u064a]*$")


def tanwin_features(m: Mushaf, rawi: str, ref: str) -> dict[str, list[str]]:
    """slot of a tanwīn before a hamzat waṣl that opens with ḍamm → the rāwī's wujūh of its vowel (a feature: the text is the same)."""
    return {w.slot: list(r.wujuh) for w in m.read(rawi, ref, stop=False) for r in w.rules if r.cat == TANWIN_CAT}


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


@contextlib.contextmanager
def _occs_once(m: Mushaf):
    """For one check: the default reading read once (a check asks for it three times: the candidates, Ḥafṣ's words and
    the tanwīn features). Nothing is kept after the check, so a patch made between checks is always seen
    (build/fast_tests.md)."""
    real_read, got = m.read, {}

    def read(rawi, ref, choice=None, stop=None, marks=False):
        # the default reading, asked for three times by one check (candidates, Ḥafṣ's words, the tanwīn): read once (its
        # words are only looked at)
        if choice or marks:
            return real_read(rawi, ref, choice=choice, stop=stop, marks=marks)
        k = (rawi, ref, stop)
        if k not in got:
            got[k] = real_read(rawi, ref, stop=stop)
        return got[k]
    m.read = read
    try:
        yield
    finally:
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
        from mushaf_core.paths import DATA
        f = DATA / "kfgqpc_explained.yaml"
        groups = yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else []
        _EXPLAINED = {(r, s): g["id"] for g in groups or [] for r, ss in g["ruwat"].items() for s in ss}
    return _EXPLAINED


_M: Mushaf | None = None


def _init(farsh: str) -> None:
    global _M
    from mushaf_model.api import Mushaf
    _M = Mushaf(farsh=farsh)


@functools.lru_cache(maxsize=1)
def _read_rows() -> tuple[dict, str]:
    """(the record's rows read already that no edit since reaches: tools/recorded.py `kept`; a hash of what else a verdict
    is made from: the checks' own code, the shared base and KFGQPC's files)."""
    from mushaf_core.paths import ROOT
    from tools import recorded
    h = hashlib.sha256()
    files = [ROOT / "checks" / f"{f}.py" for f in ("api", "candidates", "kfgqpc", "spine")]
    for f in files + sorted((ROOT / "mushaf_core").glob("*.py")) + [x for x in sorted(MIRROR.rglob("*")) if x.is_file()]:
        h.update(str(f.name).encode() + hashlib.sha256(f.read_bytes()).digest())
    return recorded.kept(), h.hexdigest()


def reading_key(rawi: str, surah: int) -> str | None:
    """The reading of one (rāwī, sūrah) named by the record's hashes of it and of Ḥafṣ's; None where it is not known to be
    read already as today's engine and data give it."""
    rows, rest = _read_rows()
    a, b = rows.get(f"{rawi}:{surah}"), rows.get(f"hafs:{surah}")
    return hashlib.sha256(f"{a}{b}{rest}".encode()).hexdigest()[:20] if a and b else None


def check_rows(rawi: str, surah: int, m: Mushaf | None = None) -> dict:
    """`check`'s counts and differing rows for one (rāwī, sūrah), from the result cache (mushaf_core.cache: by its reading,
    `reading_key`, where the record has read it; else any change to an input file is a miss) or computed. An object that is not the model's own `Mushaf` (a test's subclass) reads
    otherwise: its rows are never cached."""
    from mushaf_core import cache
    m = m or _M
    own = type(m).__module__ == "mushaf_model.api" and type(m).__name__ == "Mushaf"

    def run():
        r = check(rawi, surah, m)
        return {"counts": {k: v for k, v in r.items() if k not in ("rows", "status", "tanwin")}, "rows": r["rows"]}
    if not own:
        r = run()
        return {**r["counts"], "rows": [tuple(x) for x in r["rows"]]}
    r = cache.get("api", ("model", m.source, m.edition, ",".join(m.options), rawi, surah), run,
                  key=reading_key(rawi, surah) if cache.enabled() else None)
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
    ap.add_argument("--no-cache", action="store_true", help="read everything again (mushaf_core.cache: build/cache/)")
    a = ap.parse_args()
    if a.no_cache:
        from mushaf_core import cache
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


if __name__ == "__main__":
    main()
