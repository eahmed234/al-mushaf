"""The juzʾ and quarter marks of the 13-line Indo-Pak scan: data/layout/juz_quarters_indopak13.json.

The data file is the source, edited by hand. The print divides a juzʾ into four and has no ḥizb: a word in the margin
says where the juzʾ begins and where its second, third and fourth quarters do.

    python3 -m render.juz_quarters    # the checks, and the places against the 16-line print's margin

Checks (`problems`): juzʾ 1-30 are all there, each with its start and then one `rub`, `nisf` and `thalatha`; every id is
in `words`; the places are āyāt of the spine in text order; a juzʾ's start begins the line it is recorded on, and a
quarter's mark stands on the line where the āyah before its place ends (data/layout/indopak13.json). An entry with
`off_line` is one the print does not set so: it says why, no āyah end of its place is on its line, and its place is at
most two lines off. `ruku` is held to data/layout/ruku_indopak13.json, read off the margins apart from this. Where
KFGQPC's Ḥafṣ data is there, `differs_from_kfgqpc` must be the juzʾ it begins elsewhere.

The cross-check (`cross`) reports and fails nothing: the 16-line print's margin has a tab on the rows that have a mark
(data/layout/margin_indopak16.json), so each quarter's place should have one on its row in indopak16.json, either the row
where the āyah before it ends or the row where it begins. The two prints may differ.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from functools import lru_cache

from mushaf_core.paths import DATA, SOURCES
from mushaf_core.spine import wid, words

LAYOUT = DATA / "layout"
OUT = LAYOUT / "juz_quarters_indopak13.json"
KFGQPC = SOURCES / "kfgqpc" / "mirror" / "hafs" / "hafsData_v18.json"
QUARTERS = ("rub", "nisf", "thalatha")
ORNATE = {2: 4, 3: 4}      # their text begins under an ornament: the layout's first line is the print's row 5
NEAR = 2                   # how many lines off an `off_line` place may be


@lru_cache(maxsize=1)
def spine_order() -> tuple[list[str], dict[str, int]]:
    """The words in text order, and word id → where it is in it."""
    order = list(words())
    return order, {w: k for k, w in enumerate(order)}


def rows_of_words(layout: dict, ornate: dict[int, int]) -> dict[str, tuple[int, int]]:
    """Word id → the page and printed row it stands on."""
    order, pos = spine_order()
    at: dict[str, tuple[int, int]] = {}
    for p in layout["pages"]:
        for n, line in enumerate(p["lines"], 1):
            if line["type"] == "text":
                row = (p["page"], n + ornate.get(p["page"], 0))
                at.update(dict.fromkeys(order[pos[line["first"]]:pos[line["last"]] + 1], row))
    return at


@lru_cache(maxsize=1)
def ends_of_ayat() -> dict[str, tuple[str, str | None]]:
    """"s:a" → its first word and the last word of the āyah before it (None for the first of all); cached, read-only."""
    out: dict[str, tuple[str, str | None]] = {}
    prev = None
    for w in words():
        s, a, n = wid(w)
        if n == 1:
            out[f"{s}:{a}"] = (w, prev)
        prev = w
    return out


def kfgqpc_starts(path=KFGQPC) -> dict[int, str]:
    """Juzʾ → the āyah KFGQPC's Ḥafṣ data begins it with."""
    out: dict[int, str] = {}
    for a in json.loads(path.read_text(encoding="utf-8")):
        out.setdefault(int(a["jozz"]), f"{a['sora']}:{a['aya_no']}")
    return out


def problems(d: dict, layout: dict, ruku: dict, kfgqpc: dict[int, str] | None = None) -> list[str]:
    out: list[str] = []
    at = rows_of_words(layout, ORNATE)
    ayat = ends_of_ayat()
    order = spine_order()[1]
    ruku_rows = {(r["page"], r["line"]): r["word"] for r in ruku["ruku"]}
    marks = d["marks"]

    got: dict[int, list[str]] = {}
    for m in marks:
        got.setdefault(m["juz"], []).append(m["mark"])
        if m["mark"] not in d["words"]:
            out.append(f"juzʾ {m['juz']}: unknown id {m['mark']}")
    for j in range(1, 31):
        if j not in got:
            out.append(f"juzʾ {j} is missing")
        elif got[j] != ["juz", *QUARTERS]:
            out.append(f"juzʾ {j}: marks {got[j]}, not {['juz', *QUARTERS]}")
    if [m["juz"] for m in marks] != sorted(m["juz"] for m in marks) or set(got) - set(range(1, 31)):
        out.append("the juzʾ are not in order, or one is not 1-30")

    last = (-1, "")
    for m in marks:
        name = f"juzʾ {m['juz']} {m['mark']} {m['at']}"
        if m["confidence"] not in ("high", "medium", "low"):
            out.append(f"{name}: confidence {m['confidence']}")
        if (m["confidence"] != "high" or m.get("off_line")) and not m.get("note"):
            out.append(f"{name}: no note")
        for other in m.get("alternative", []):
            if other not in ayat:
                out.append(f"{name}: alternative {other} is no āyah")
        if m["at"] not in ayat:
            out.append(f"{name}: no such āyah")
            continue
        first, before = ayat[m["at"]]
        if order[first] <= last[0]:
            out.append(f"{name}: out of order, not after {last[1]}")
        last = (order[first], m["at"])
        here = (m["page"], m["line"])
        if m["mark"] == "juz":
            if at.get(first) != here:
                out.append(f"{name}: begins at p{at.get(first)}, not at p{here}")
            continue
        on = at.get(before) == here
        if m.get("off_line"):
            near = [p for p in (at.get(before), at.get(first)) if p and p[0] == here[0] and abs(p[1] - here[1]) <= NEAR]
            if on:
                out.append(f"{name}: off_line, but the āyah before it ends on p{here}")
            elif not near:
                out.append(f"{name}: more than {NEAR} lines from p{here}")
        elif not on:
            out.append(f"{name}: the āyah before it ends at p{at.get(before)}, the mark is at p{here}")
        if bool(m.get("ruku")) != (here in ruku_rows):
            out.append(f"{name}: ruku {bool(m.get('ruku'))}, the rukūʿ file has {ruku_rows.get(here)} on p{here}")
        elif m.get("ruku") and not m.get("off_line") and ruku_rows[here] != before:
            out.append(f"{name}: the line's rukūʿ ends at {ruku_rows[here]}, not before this place")

    if kfgqpc is not None:
        starts = {m["juz"]: m["at"] for m in marks if m["mark"] == "juz"}
        want = [{"juz": j, "print": a, "kfgqpc": kfgqpc[j]} for j, a in sorted(starts.items()) if a != kfgqpc.get(j)]
        if d["differs_from_kfgqpc"] != want:
            out.append(f"differs_from_kfgqpc is not {want}")
    return out


def cross(d: dict, layout16: dict, margin16: dict) -> dict:
    """The places against the 16-line print: `agree` the quarters with a tab on a row of theirs (`plain` of them with no
    rukūʿ to explain the tab), `other` the rest with their rows and any alternative that has one; `opens` the juzʾ whose
    start is the first text of a page there too."""
    at = rows_of_words(layout16, {})
    ayat = ends_of_ayat()
    tabs = {(p["page"], r) for p in margin16["pages"] for r in p["rows"]}
    heads = {}
    for p in layout16["pages"]:
        heads[p["page"]] = next((x["first"] for x in p["lines"] if x["type"] == "text"), None)

    def rows(place: str) -> list[tuple[int, int]]:
        first, before = ayat[place]
        return [at[w] for w in (before, first) if w in at]

    res = {"agree": 0, "plain": 0, "quarters": 0, "other": [], "opens": 0, "not_opening": []}
    for m in d["marks"]:
        if m["mark"] == "juz":
            first = ayat[m["at"]][0]
            if heads.get(at[first][0]) == first:
                res["opens"] += 1
            else:
                res["not_opening"].append(m["juz"])
            continue
        res["quarters"] += 1
        here = rows(m["at"])
        if any(r in tabs for r in here):
            res["agree"] += 1
            res["plain"] += not m.get("ruku")
        else:
            res["other"].append({"juz": m["juz"], "mark": m["mark"], "at": m["at"], "rows": here,
                                 "tabbed": [a for a in m.get("alternative", []) if any(r in tabs for r in rows(a))]})
    return res


def load() -> tuple[dict, dict, dict]:
    return tuple(json.loads(f.read_text(encoding="utf-8"))
                 for f in (OUT, LAYOUT / "indopak13.json", LAYOUT / "ruku_indopak13.json"))


def main() -> int:
    d, layout, ruku = load()
    bad = problems(d, layout, ruku, kfgqpc_starts() if KFGQPC.exists() else None)
    for x in bad[:40]:
        print(x)
    count = Counter(m["mark"] for m in d["marks"])
    print(f"{OUT.name}: {len(d['marks'])} marks ({', '.join(f'{k} {n}' for k, n in count.items())}), "
          f"{sum(m['confidence'] != 'high' for m in d['marks'])} not certain, "
          f"{len(d['differs_from_kfgqpc'])} juzʾ starts unlike KFGQPC{'' if KFGQPC.exists() else ' (not compared)'}; "
          f"{len(bad)} problems")
    if not bad:
        sixteen = (json.loads((LAYOUT / f).read_text(encoding="utf-8")) for f in ("indopak16.json", "margin_indopak16.json"))
        r = cross(d, *sixteen)
        print(f"16-line print: a margin tab at {r['agree']} of {r['quarters']} quarters ({r['plain']} of them with no rukūʿ "
              f"there); {r['opens']} of 30 juzʾ open a page{'' if not r['not_opening'] else ', not ' + str(r['not_opening'])}")
        for o in r["other"]:
            print(f"  no tab: juzʾ {o['juz']} {o['mark']} {o['at']}, rows {o['rows']}; tab at {o['tabbed'] or 'no alternative'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
