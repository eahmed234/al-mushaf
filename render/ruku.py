"""The rukūʿ marks of the 13-line Indo-Pak scan: data/layout/ruku_indopak13.json.

Source: sources/indopak13/complete_quran_13line.pdf (848 A4 pages of 1-bit images, no text layer; supplied by the maintainer,
2026-12-03). How the edition marks a rukūʿ (read from the pages, see `HOW` below) and every place come from the scan:
each page was read by a vision reader into pipeline/out/ruku13/pNNN.json (prompt: pipeline/prompt_ruku13.md, page
images: pipeline/ruku13_prep.py), and every reading a check rejected was looked at again at full resolution and either
corrected in that page's file (a `corrected` list there, copied into the data file's `corrections`) or kept as printed
and listed in `KNOWN` below.

    python3 -m render.ruku build    # read the page files, check, write data/layout/ruku_indopak13.json
    python3 -m render.ruku check    # the checks on the committed data file (needs only the spine)

Checks (`problems`): per sūrah, the marks equal the count its header band prints and are numbered 1..n without
gaps; its last rukūʿ ends at its last āyah; the āyāt count printed with each rukūʿ equals the distance from the
previous end and they sum to the band's āyāt count; the in-juzʾ numbers run 1..n within each juzʾ, over 30 juzʾ;
every end is an āyah of the spine. A band's āyāt count that differs from the spine's is reported (`ayat_vs_spine`),
not failed: the edition numbers by its own count. A problem listed in `KNOWN` is a peculiarity of the print, kept as
printed; a `KNOWN` entry that matches no problem is itself a problem (stale).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from mushaf_data.paths import DATA, ROOT, SOURCES
from mushaf_data.spine import items, wid

OUT = DATA / "layout" / "ruku_indopak13.json"
PDF = SOURCES / "indopak13" / "complete_quran_13line.pdf"
READS = ROOT / "pipeline" / "out" / "ruku13"
NPAGES = 848

HOW = {
    "text_sign": "a small ع over the āyah-end circle (the circle with the āyah's number) that ends the rukūʿ",
    "margin_sign": "a larger ع in the outer margin, against the line of that āyah end, with three numbers",
    "number_above": "the rukūʿ's number in its sūrah (`in_surah`)",
    "number_inside": "written small in the bowl of the ع: the number of āyāt in the rukūʿ (`ayat`)",
    "number_below": "the rukūʿ's number in its juzʾ (`in_juz`)",
    "header_band": "each sūrah's band: اٰیاتها + the sūrah's āyāt; (sūrah number) name (a second number, read as "
                   "printed in `other_number`, not interpreted here); رکوعها/رکوعاتها + its rukūʿāt",
    "page_header": "printed page number (centre; equals the PDF page), juzʾ name and number, sūrah name(s) and number(s)",
    "other_margin": "not rukūʿ: منزل + number (also in the footer), the juzʾ's name where it starts, وقف لازم, "
                    "وقف منزل, وقف النبی ﷺ, معانقة, احتیاط with an arrow, and notes ending in ۱۲",
    "verified": "the three numbers were followed over al-Fātiḥah, al-Baqarah and juzʾ 30 by eye, then over every "
                "sūrah and juzʾ by the checks of this module",
}

# Peculiarities of the print, kept as printed: (check, key) → {"page": N, "what": "..."}.
KNOWN: dict[tuple[str, str], dict] = {
    ("band", "2"): {"page": 3, "line": 5,
                    "what": "al-Baqarah's band: after رکوعاتها the number is not legible in this scan (a blot, seen at "
                            "600 dpi); its 40 marks are numbered 1..40 without a gap, and 40 is not written in here"},
    ("unprinted", "1:7:in_juz"): {"page": 2, "line": 12,
                                  "what": "al-Fātiḥah's margin ع prints 1 above and 7 inside and nothing below it: no "
                                          "in-juzʾ number (seen at 400 dpi); juzʾ 1's numbering starts at al-Baqarah's "
                                          "first rukūʿ"},
}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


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


def pages() -> list[dict]:
    missing = [p for p in range(2, NPAGES + 1) if not (READS / f"p{p:03d}.json").exists()]
    if missing:
        raise SystemExit(f"{len(missing)} pages not read yet: {missing[:20]}")
    return [json.loads((READS / f"p{p:03d}.json").read_text(encoding="utf-8")) for p in range(2, NPAGES + 1)]


def assemble(pgs: list[dict]) -> dict:
    """The data file from the page readings (corrections already applied in the page files)."""
    bands, ruku, corrections, odd = [], [], [], []
    surah = 0
    for pg in pgs:
        p = pg["pdf_page"]
        events = [("band", b["line"], b) for b in pg.get("bands", [])] + \
                 [("ruku", r["line"], r) for r in pg.get("ruku", [])]
        events.sort(key=lambda e: (e[1], e[0] == "ruku"))
        for kind, line, e in events:
            if kind == "band":
                surah = e["surah_number"]
                bands.append({"surah": surah, "ayat": e["ayat"], "rukuat": e["rukuat"],
                              "other_number": e.get("other_number"), "page": p, "line": line})
            else:
                ruku.append({"surah": surah, "ayah": e["ayah"], "in_surah": e["above"], "ayat": e["inside"],
                             "in_juz": e["below"], "page": p, "line": line,
                             **({"text_sign": False} if not e.get("text_sign", True) else {}),
                             **({"margin_sign": False} if e.get("margin") is None and e.get("above") is None
                                else {})})
        for c in pg.get("corrected", []):
            corrections.append({"page": p, **c})
        for o in pg.get("odd", []):
            odd.append({"page": p, "note": o})
    sp = spine_ayat()
    for r in ruku:
        a = sp.get(r["surah"], {})
        r["end"] = f"{r['surah']}:{r['ayah']}"
        r["word"] = a.get(r["ayah"])
    # juzʾ by the margin's in-juzʾ numbers: a new juzʾ starts at a 1 once the current one has had its 1 (a rukūʿ whose
    # margin prints no in-juzʾ number stays in the current juzʾ)
    juz, seen1 = 1, False
    for r in ruku:
        if r["in_juz"] == 1:
            if seen1:
                juz += 1
            seen1 = True
        r["juz"] = juz
    ordered = [{k: r[k] for k in ("end", "word", "in_surah", "in_juz", "juz", "ayat", "page", "line")} |
               {k: r[k] for k in ("text_sign", "margin_sign") if k in r} for r in ruku]
    src = {"file": "sources/indopak13/complete_quran_13line.pdf", "pages": NPAGES,
           "sha256": sha256(PDF) if PDF.exists() else None,
           "zip_sha256": "702b2c659c8699b86aea31cdf446d83c058fc0fbe04cb9b5755e70119ec8bef2",
           "title_page": "قرآن مجید، جدید کتابت و تصحیح شدہ، معریٰ / Qur'an Majeed, Redrafted And Checked (PDF page 1)",
           "colophon": "PDF page 848, under the last line of al-Nās: كتبه أضعف الخطاطين خليق الأسدي غفر له (the "
                       "calligrapher's name; seen by eye)",
           "numbering_notes": ["al-Fātiḥah (page 2): the basmalah carries an empty circle and is not numbered, and an "
                               "āyah end without a number follows أَنْعَمْتَ عَلَيْهِمْ; the numbered āyāt are 7 and the "
                               "seventh ends at الضَّآلِّينَ, the spine's 1:7, so the rukūʿ end maps to the spine "
                               "unchanged"],
           "not_established": ["the publisher, printer, place and year: no page names them (the only name printed is "
                               "the calligrapher's, page 848)",
                               "whether this is the Waterval edition",
                               "which count the edition's āyah numbering follows (only compared with the spine "
                               "here, `ayat_vs_spine`)"]}
    return {"about": "Rukūʿ ends of the 13-line Indo-Pak scan, one entry per rukūʿ in Qurʾān order: `end` the āyah "
                     "(sūrah:āyah as numbered in the print), `word` the spine id of that āyah's last word, `in_surah` "
                     "and `in_juz` the margin's numbers, `ayat` the āyāt count the margin prints for it, `page` the "
                     "PDF page (= the printed page) and `line` its line slot (1-13). Built by `python3 -m render.ruku "
                     "build` from readings of the scan; no text or image of the scan is recorded.",
            "source": src, "how_marked": HOW,
            "surahs": bands, "ruku": ordered,
            "known": [{"check": k[0], "key": k[1], **v} for k, v in sorted(KNOWN.items())],
            "corrections": corrections, "reader_notes": odd}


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
    ap.add_argument("cmd", choices=("build", "check"))
    a = ap.parse_args(argv)
    if a.cmd == "build":
        d = assemble(pages())
        OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(ROOT)}")
    else:
        d = json.loads(OUT.read_text(encoding="utf-8"))
    return report(d)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
