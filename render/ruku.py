"""The rukūʿ marks of the 13-line Indo-Pak scan: data/layout/ruku_indopak13.json.

The data file is the source, edited by hand. It was read off the scan sources/indopak13/complete_quran_13line.pdf (848
pages of 1-bit images, no text layer; supplied by the maintainer), and says there how the edition marks a rukūʿ
(`how_marked`), which peculiarities of the print are kept as printed (`known`, each with its page) and what was corrected.

    python3 -m render.ruku check    # the checks on the data file (needs only the spine)

Checks (`problems`): per sūrah, the marks equal the count its header band prints and are numbered 1..n without
gaps; its last rukūʿ ends at its last āyah; the āyāt count printed with each rukūʿ equals the distance from the
previous end and they sum to the band's āyāt count; the in-juzʾ numbers run 1..n within each juzʾ, over 30 juzʾ;
every end is an āyah of the spine. A band's āyāt count that differs from the spine's is reported (`ayat_vs_spine`),
not failed: the edition numbers by its own count. A problem listed in the file's `known` is not failed; a `known` entry
that matches no problem is itself a problem (stale).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from functools import lru_cache

from mushaf_core.paths import DATA
from mushaf_core.spine import items, wid

OUT = DATA / "layout" / "ruku_indopak13.json"
NPAGES = 848


@lru_cache(maxsize=1)
def spine_ayat() -> dict[int, dict[int, str]]:
    """sūrah → āyah → the spine id of the āyah's last word."""
    out: dict[int, dict[int, str]] = defaultdict(dict)
    for it in items():
        if it["kind"] == "word":
            s, a, w = wid(it["id"])
            prev = out[s].get(a)
            if prev is None or wid(prev)[2] < w:
                out[s][a] = it["id"]
    return dict(out)


def problems(d: dict) -> tuple[list[tuple[str, str, str]], dict]:
    """Every failed check as (check, key, detail); and a report (totals, āyāt counts against the spine)."""
    out: list[tuple[str, str, str]] = []
    sp = spine_ayat()
    bands = {b["surah"]: b for b in d["surahs"]}
    if sorted(bands) != list(range(1, 115)) or len(d["surahs"]) != 114:
        out.append(("bands", "all", f"{len(d['surahs'])} bands for sūrahs {sorted(Counter(bands))[:5]}..."))
    by_surah: dict[int, list[dict]] = defaultdict(list)
    for r in d["ruku"]:
        by_surah[int(r["end"].split(":")[0])].append(r)
    for s in range(1, 115):
        rs, b = by_surah.get(s, []), bands.get(s)
        if b is None:
            continue
        if b["rukuat"] is None or b["ayat"] is None:
            out.append(("band", str(s), f"band prints āyāt {b['ayat']}, rukūʿāt {b['rukuat']} (a number not legible)"))
        if b["rukuat"] is not None and len(rs) != b["rukuat"]:
            out.append(("count", str(s), f"{len(rs)} marks, band prints {b['rukuat']}"))
        nums = [r["in_surah"] for r in rs]
        if nums != list(range(1, len(rs) + 1)):
            out.append(("numbering", str(s), f"in_surah {nums}"))
        ends = [int(r["end"].split(":")[1]) if r["end"].split(":")[1].isdigit() else None for r in rs]
        if rs and ends[-1] != b["ayat"]:
            out.append(("last", str(s), f"last rukūʿ ends at {ends[-1]}, band prints {b['ayat']} āyāt"))
        prev = 0
        for r, e in zip(rs, ends):
            if e is None or r["ayat"] is None or e - prev != r["ayat"]:
                out.append(("distance", r["end"], f"prints {r['ayat']} āyāt, previous end {s}:{prev}"))
            prev = e if e is not None else prev
        tot = sum(r["ayat"] or 0 for r in rs)
        if tot != b["ayat"]:
            out.append(("sum", str(s), f"āyāt of its rukūʿāt sum to {tot}, band prints {b['ayat']}"))
    by_juz: dict[int, list[int]] = defaultdict(list)
    for r in d["ruku"]:
        by_juz[r["juz"]].append(r["in_juz"])
    if sorted(by_juz) != list(range(1, 31)):
        out.append(("juz", "all", f"{len(by_juz)} juzʾ found by the in-juzʾ numbers"))
    for r in d["ruku"]:
        for f in ("in_surah", "ayat", "in_juz"):
            if r[f] is None:
                out.append(("unprinted", f"{r['end']}:{f}", f"no {f} number read on page {r['page']}"))
    for j, nums in by_juz.items():
        nums = [n for n in nums if n is not None]
        if nums != list(range(1, len(nums) + 1)):
            out.append(("juz", str(j), f"in_juz {nums}"))
    for r in d["ruku"]:
        if r["word"] is None or sp.get(int(r["end"].split(":")[0]), {}).get(
                int(r["end"].split(":")[1]) if r["end"].split(":")[1].isdigit() else -1) != r["word"]:
            out.append(("spine", r["end"], "not an āyah of the spine"))
    diff = {s: {"printed": b["ayat"], "spine": len(sp.get(s, {}))} for s, b in sorted(bands.items())
            if b["ayat"] != len(sp.get(s, {}))}
    report = {"ruku": len(d["ruku"]), "band_rukuat": sum(b["rukuat"] or 0 for b in d["surahs"]),
              "per_juz": {j: len(v) for j, v in sorted(by_juz.items())}, "ayat_vs_spine": diff,
              "corrections": len(d["corrections"]), "known": len(d["known"])}
    return out, report


def settle(d: dict) -> tuple[list[tuple[str, str, str]], list[dict]]:
    """Problems not explained by `known`; and `known` entries that match no problem."""
    probs, _ = problems(d)
    known = {(k["check"], k["key"]) for k in d["known"]}
    open_ = [p for p in probs if (p[0], p[1]) not in known]
    hit = {(p[0], p[1]) for p in probs}
    stale = [k for k in d["known"] if (k["check"], k["key"]) not in hit]
    return open_, stale


def report(d: dict) -> int:
    open_, stale = settle(d)
    _, rep = problems(d)
    pj = rep["per_juz"]
    print(f"rukūʿāt: {rep['ruku']} marks (the legible bands print {rep['band_rukuat']}); per juzʾ: "
          + " ".join(f"{j}:{n}" for j, n in pj.items()))
    print(f"āyāt count differs from the spine in {len(rep['ayat_vs_spine'])} sūrahs: {rep['ayat_vs_spine']}")
    print(f"corrections {rep['corrections']}, known {rep['known']}")
    for p in open_:
        print("FAIL", *p)
    for k in stale:
        print("STALE known", k)
    return 1 if open_ or stale else 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("check",))
    ap.parse_args(argv)
    return report(json.loads(OUT.read_text(encoding="utf-8")))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
