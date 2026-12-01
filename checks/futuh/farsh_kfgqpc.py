"""data/farsh_futuh (sūrahs 7-9, farsh from al-Futūḥ alone) against KFGQPC's eight riwāyāt.

    python3 -m checks.futuh.farsh_kfgqpc [--surah 7 8 9] [--show]

At each place with more than one group, each of the eight riwāyāt's KFGQPC word (aligned with the
spine as checks.spine does: same letters, equal length blocks) is compared with the groups' texts by
the vowel-aware key (checks.kfgqpc.key). The group nearest to KFGQPC's word is the one KFGQPC
"prints" (the groups' texts carry al-Futūḥ's uṣūl, KFGQPC's carry the rāwī's own, so an exact match is
not always there: the distance counts the key's parts that differ, and vowels by edit distance).
Then: does that group hold the rāwī? `readers` = sure, `maybe` = possible, neither = absent.
"""
from __future__ import annotations

import argparse
import difflib
from collections import Counter

from mushaf_data import yamlio

from mushaf_data.paths import DATA
from mushaf_data.spine import projection, words

from ..kfgqpc import FILES, key, skel
from ..spine import added_text, kwords


def _lev(a: tuple, b: tuple) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            new.append(min(row[j] + 1, new[j - 1] + 1, row[j - 1] + (x != y)))
        row = new
    return row[-1]


def distance(a: str, b: str) -> int:
    """How far two words are as the key sees them: parts that differ, the vowels by edit distance."""
    ka, kb = key(a), key(b)
    return sum(x != y for x, y in zip(ka[:-1], kb[:-1])) + _lev(ka[-1], kb[-1])


def kf_at(rawi: str, surah: int) -> dict[str, str]:
    """slot → KFGQPC's word for the rāwī, where the spine's projection and his text align one to one."""
    h = words()
    proj = [s for s in projection(rawi) if int(s.split(":")[0]) == surah]
    text = {s: h.get(s) or added_text(rawi, s) or "" for s in proj}
    kw = kwords(rawi)[surah]
    out = {}
    sm = difflib.SequenceMatcher(None, [skel(text[s]) for s in proj], [skel(w) for w in kw], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("equal", "replace") and i2 - i1 == j2 - j1:
            out.update(zip(proj[i1:i2], kw[j1:j2]))
    return out


def classify(groups: list[dict], rawi: str, kf: str) -> tuple[str, str, int]:
    """(sure | maybe | absent, agree | differ, distance of the nearest group)."""
    dist = [distance(g["text"], kf) for g in groups]
    near = {i for i, d in enumerate(dist) if d == min(dist)}
    sure = [i for i, g in enumerate(groups) if rawi in g.get("readers", [])]
    maybe = [i for i, g in enumerate(groups) if rawi in g.get("maybe", [])]
    mine, how = (sure, "sure") if sure else (maybe, "maybe") if maybe else ([], "absent")
    if not mine:
        return how, "-", min(dist)
    return how, "agree" if set(mine) & near else "differ", min(dist)


def check(surahs=(7, 8, 9), places: dict | None = None) -> dict:
    """{"count": Counter of (sure|maybe|absent, agree|differ), "rows": the differs, "near": agrees
    that are not an exact match}. `places` replaces the data (for tests)."""
    if places is None:
        places = {}
        for s in surahs:
            places.update(yamlio.safe_load((DATA / "farsh_futuh" / f"{s:03d}.yaml").read_text(encoding="utf-8")))
    count, rows, near = Counter(), [], []
    for s in sorted({int(p.split(":")[0]) for p in places}):
        for rawi in FILES:
            kf = kf_at(rawi, s)
            for p, v in places.items():
                if int(p.split(":")[0]) != s or len(v["groups"]) < 2 or p not in kf:
                    continue
                how, res, d = classify(v["groups"], rawi, kf[p])
                count[(how, res)] += 1
                if res == "differ":
                    rows.append((p, rawi, how, kf[p], [g["text"] for g in v["groups"]],
                                 [i for i, g in enumerate(v["groups"]) if rawi in g.get("readers", []) + g.get("maybe", [])]))
                elif res == "agree" and d:
                    near.append((p, rawi, how, kf[p]))
    return {"count": count, "rows": rows, "near": near}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--surah", type=int, nargs="+", default=[7, 8, 9])
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    r = check(a.surah)
    c = r["count"]
    print(f"sure: {c['sure', 'agree']} agree, {c['sure', 'differ']} differ; maybe: {c['maybe', 'agree']} agree, "
          f"{c['maybe', 'differ']} differ; absent: {c['absent', '-']}; (agree without an exact match: {len(r['near'])})")
    if a.show:
        for row in r["rows"]:
            print("  ", *row)


if __name__ == "__main__":
    main()
