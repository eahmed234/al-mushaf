"""The rukūʿ marks on the page: data/layout/ruku_indopak13.json (render.ruku) as an edition mark set of the page view.

Eisa's ruling (2026-12-03): the rukūʿ marks of the 13-line Indo-Pak print are shown for all twenty ruwāt as an option,
off by default; drawn as the print does (a small ع over the āyah end, and in the outer margin a larger ع with the
rukūʿ's number in its sūrah above it, its āyāt count inside its bowl, its number in the juzʾ below it); where a rāwī's
own āyah count has no āyah end at a rukūʿ's place, the mark still sits after the same word.

Nothing here is a reading and nothing is decided here: the places and the three numbers are the data file's (its
`word`, the spine id of the last word of the āyah the print ends the rukūʿ with, and `in_surah`, `ayat`, `in_juz`). The
place is a spine word, so it is the same for every rāwī; the numbers are the print's, which numbers by the Kūfī
count (`ayat` counts Kūfī āyāt: render.ruku checks them against the spine).

    python3 -m render.ruku_marks report                 # the rukūʿ ends that are no āyah end in a rāwī's count
    python3 -m render.ruku_marks prove-views OLD_DIR [NEW_DIR]   # schema 3 → 4: every view the same but `ruku`

`report` writes build/ruku_draw/not_ayah_ends.md and .json: for each rāwī whose numbering differs from Ḥafṣ's
(render.numbering), the rukūʿ ends after which his count ends no verse, grouped by count.
"""
from __future__ import annotations

import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path

from mushaf_data.paths import BUILD, DATA
from mushaf_data.ruwat import RUWAT
from mushaf_data.spine import wid, words

from . import numbering

FILE = DATA / "layout" / "ruku_indopak13.json"
SET = "indopak13"          # the mark set's name in the page view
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


def view_field(on_page: list[str]) -> dict:
    """The page view's `ruku` (schema 4) for the page's spine words `on_page`, the same for every rāwī."""
    m = by_word()
    return {"set": SET, "file": FILE.name, "marks": {w: dict(m[w]) for w in on_page if w in m}}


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
           "word for every rāwī (Eisa, 2026-12-03); there the small ع stands over the word's end, with no āyah-end "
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


# --- schema 3 → 4 ------------------------------------------------------------------------------------------------

def prove_views(old_dir, new_dir) -> dict:
    """Two exports of the same pages (old: schema 3, new: schema 4): each new view without `ruku` and `schema` equals
    the old one without `schema`; `ruku` holds exactly the data file's marks whose word is on the page, the same for
    every rāwī of a page; per rāwī with all 604 pages, every mark exactly once. Also lists the marks whose word a
    rāwī reads as an empty slot or follows with an added word (where the drawn place needs a thought)."""
    old_dir, new_dir = Path(old_dir), Path(new_dir)
    res = {"files": 0, "lines": 0, "marks": 0, "failures": [], "per_rawi": {}, "empty_word": [], "added_after": [], "skipped": []}
    m = by_word()
    seen: dict[str, dict[str, int]] = {}
    per_page: dict[int, dict] = {}
    for f in sorted(new_dir.glob("*_p*.json")):
        o = old_dir / f.name
        if not o.exists():
            continue
        a, b = json.loads(o.read_text(encoding="utf-8")), json.loads(f.read_text(encoding="utf-8"))
        if a == b and b.get("schema") == 3:   # a file the new export did not write (left from another run)
            res["skipped"].append(f.name)
            continue
        res["files"] += 1
        res["lines"] += len(b["lines"])
        if b.get("schema") != 4 or a.get("schema") != 3:
            res["failures"].append(f"{f.name}: schema {a.get('schema')} → {b.get('schema')}")
        rest_a = {k: v for k, v in a.items() if k != "schema"}
        rest_b = {k: v for k, v in b.items() if k not in ("schema", "ruku")}
        if rest_a != rest_b:
            res["failures"].append(f"{f.name}: differs beyond `ruku`: {sorted(k for k in rest_a.keys() | rest_b.keys() if rest_a.get(k) != rest_b.get(k))}")
        rk = b.get("ruku")
        if not rk or rk.get("set") != SET:
            res["failures"].append(f"{f.name}: no `ruku` field")
            continue
        on_page = [it["slot"] for ln in b["lines"] for it in ln.get("items", []) if it["t"] in ("word", "empty")]
        want = {w: m[w] for w in on_page if w in m}
        if rk["marks"] != want:
            res["failures"].append(f"{f.name}: marks {sorted(rk['marks'])} != the data's {sorted(want)}")
        if per_page.setdefault(b["page"], rk) != rk:
            res["failures"].append(f"{f.name}: `ruku` differs from another rāwī's on the page")
        s = seen.setdefault(b["rawi"], {})
        for w in rk["marks"]:
            s[w] = s.get(w, 0) + 1
            res["marks"] += 1
        for ln in b["lines"]:
            its = ln.get("items", [])
            for k, it in enumerate(its):
                if it.get("slot") not in rk["marks"]:
                    continue
                if it["t"] == "empty":
                    res["empty_word"].append(f"{b['rawi']} p{b['page']} {it['slot']}")
                nx = its[k + 1] if k + 1 < len(its) else None
                if nx and nx["t"] == "word" and nx.get("added") and nx["slot"].rstrip("abcdefgh") == it["slot"]:
                    res["added_after"].append(f"{b['rawi']} p{b['page']} {nx['slot']}")
    for r, s in seen.items():
        pages = {int(p.stem.split("_p")[-1]) for p in new_dir.glob(f"{r}_p*.json")}
        full = pages == set(range(1, 605))
        res["per_rawi"][r] = {"pages": len(pages), "marks": sum(s.values()), "distinct": len(s)}
        if full and (len(s) != len(m) or any(n != 1 for n in s.values())):
            res["failures"].append(f"{r}: over 604 pages {len(s)} distinct marks, {sum(s.values())} in all; want {len(m)} once each")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["report", "prove-views"])
    ap.add_argument("dirs", nargs="*", help="prove-views: OLD_DIR [NEW_DIR (default build/page/madinah15)]")
    a = ap.parse_args(argv)
    if a.cmd == "prove-views":
        new = a.dirs[1] if len(a.dirs) > 1 else BUILD / "page" / "madinah15"
        r = prove_views(a.dirs[0], new)
        print(f"{r['files']} views, {r['lines']} lines: the same but `ruku`; {r['marks']} marks placed; per rāwī "
              + ", ".join(f"{k} {v['marks']}/{v['pages']}p" for k, v in sorted(r["per_rawi"].items()))
              + f"; mark on an empty slot {len(r['empty_word'])}, added word after a mark {len(r['added_after'])}; "
              f"skipped (not re-exported, unchanged schema 3) {r['skipped']}; failures {len(r['failures'])}")
        for x in r["empty_word"] + r["added_after"]:
            print("  note", x)
        for x in r["failures"][:20]:
            print("FAIL", x)
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "prove_views.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        sys.exit(1 if r["failures"] else 0)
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
