"""The rukūʿ marks of data/layout/ruku_indopak13.json (render.ruku) against each rāwī's āyah ends. The engine puts them on
the page view (engine/src/layout.rs, engine/src/page.rs: `ruku`).

The ruling (2026-12-03): the rukūʿ marks of the 13-line Indo-Pak print are shown for all twenty ruwāt as an option,
off by default; drawn as the print does (a small ع over the āyah end, and in the outer margin a larger ع with the
rukūʿ's number in its sūrah above it, its āyāt count inside its bowl, its number in the juzʾ below it); where a rāwī's
own āyah count has no āyah end at a rukūʿ's place, the mark still sits after the same word.

Nothing here is a reading and nothing is decided here: the places and the three numbers are the data file's (its
`word`, the spine id of the last word of the āyah the print ends the rukūʿ with, and `in_surah`, `ayat`, `in_juz`). The
place is a spine word, so it is the same for every rāwī; the numbers are the print's, which numbers by the Kūfī
count (`ayat` counts Kūfī āyāt: render.ruku checks them against the spine).

    python3 -m render.ruku_marks report                 # the rukūʿ ends that are no āyah end in a rāwī's count

`report` writes build/ruku_draw/not_ayah_ends.md and .json: for each rāwī whose numbering differs from Ḥafṣ's
(render.numbering), the rukūʿ ends after which his count ends no verse, grouped by count.
"""
from __future__ import annotations

import argparse
import json
from functools import lru_cache

from mushaf_core.paths import BUILD, DATA
from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import words

from . import numbering

FILE = DATA / "layout" / "ruku_indopak13.json"
OUT = BUILD / "ruku_draw"


@lru_cache(maxsize=1)
def table() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def by_word() -> dict[str, dict]:
    """spine word id → {"in_surah", "ayat", "in_juz"} (in_juz null where the print has none: al-Fātiḥah)."""
    out: dict[str, dict] = {}
    for r in table()["ruku"]:
        if r["word"] in out:
            raise ValueError(f"two rukūʿ marks after {r['word']}")
        out[r["word"]] = {"in_surah": r["in_surah"], "ayat": r["ayat"], "in_juz": r["in_juz"]}
    return out


# --- the report: rukūʿ ends that are no āyah end in a rāwī's count ---------------------------------------------------

def differing_ruwat() -> list[str]:
    """The ruwāt whose āyah ends differ from Ḥafṣ's (render.numbering)."""
    h = numbering.ends("hafs")
    return [r for r in RUWAT if numbering.ends(r) != h]


def not_ayah_ends() -> dict:
    """{"hafs_check": [...], "groups": [{"count", "ruwat", "places": [{"word", "end", "in_surah", "ayat", "in_juz",
    "next_end"}]}]}: per set of ruwāt with the same ends, the rukūʿ words after which their count ends no verse;
    `next_end` the slot of the count's next verse end (where the verse goes on to)."""
    marks = table()["ruku"]
    order = {w: k for k, w in enumerate(words())}
    hafs = numbering.ends("hafs")
    res = {"marks": len(marks), "hafs_check": [r["word"] for r in marks if r["word"] not in hafs], "groups": []}
    groups: dict[frozenset, list[str]] = {}
    for r in differing_ruwat():
        groups.setdefault(numbering.ends(r), []).append(r)
    for ends, rs in groups.items():
        ordered = sorted(ends, key=order.__getitem__)
        places = []
        for r in marks:
            if r["word"] in ends:
                continue
            k = order[r["word"]]
            nxt = next((e for e in ordered if order[e] > k), None)
            places.append({"word": r["word"], "end": r["end"], "in_surah": r["in_surah"], "ayat": r["ayat"],
                           "in_juz": r["in_juz"], "page": r["page"], "next_end": nxt})
        res["groups"].append({"count": sorted({numbering.count(x) for x in rs}), "ruwat": rs, "places": places})
    return res


def report_md(res: dict) -> str:
    out = ["# Rukūʿ ends that are no āyah end in a rāwī's count", "",
           f"{res['marks']} rukūʿ marks (data/layout/ruku_indopak13.json). Every mark is still drawn after the same "
           "word for every rāwī (ruled 2026-12-03); there the small ع stands over the word's end, with no āyah-end "
           "marker under it. Built by `python3 -m render.ruku_marks report` from render.numbering's ends.", "",
           f"Ḥafṣ's own ends: every rukūʿ word is one ({'yes' if not res['hafs_check'] else res['hafs_check']}).", ""]
    for g in res["groups"]:
        out += [f"## {', '.join(g['count'])}: {', '.join(g['ruwat'])}", "",
                f"{len(g['places'])} of {res['marks']} rukūʿ ends are no verse end in this count.", ""]
        if g["places"]:
            out += ["| rukūʿ end (Ḥafṣ) | word | in sūrah | āyāt | in juzʾ | scan page | the verse ends after |",
                    "|---|---|---|---|---|---|---|"]
            for p in g["places"]:
                out.append(f"| {p['end']} | {p['word']} | {p['in_surah']} | {p['ayat']} | "
                           f"{'' if p['in_juz'] is None else p['in_juz']} | {p['page']} | {p['next_end']} |")
            out.append("")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["report"])
    ap.parse_args(argv)
    res = not_ayah_ends()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "not_ayah_ends.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT / "not_ayah_ends.md").write_text(report_md(res), encoding="utf-8")
    print(f"Ḥafṣ: rukūʿ words that are no Ḥafṣ end: {res['hafs_check']}")
    for g in res["groups"]:
        print(f"{'/'.join(g['count']):10} {', '.join(g['ruwat']):40} {len(g['places']):3}: "
              + ", ".join(p["end"] for p in g["places"]))
    print(f"wrote {OUT.relative_to(BUILD.parent)}/not_ayah_ends.md")


if __name__ == "__main__":
    main()
