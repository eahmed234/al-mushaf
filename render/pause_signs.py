"""The pause signs of two Indo-Pak muṣḥafs, by spine word id: the 13-line one's (data/layout/pause_indopak13.json), and where
Darussalam's 16-line one has another sign than the text (data/layout/pause_darussalam16.json).

The 13-line file:

The data file is the source, edited by hand; the reader draws from it (web/src/pausesigns.ts), the same signs at the same words
for every rāwī but those of `hafs_only`. It was made from DigitalKhatt's text of a 15-line Indo-Pak print and then held to the scan
sources/indopak13/complete_quran_13line.pdf on all 10,769 text lines: every small shape of the scan was sorted by its
form, the signs counted between each two āyah circles and over each, and every line whose count differed from the text's
(with every line that has a rare sign) read by eye. The two prints differ at the places in `differs`; there the scan is followed, but where it has
no sign at all: there the other's is taken and the entry has `taken` (the maintainer, 2026-12-26: docs/decisions.md).

    python3 -m render.pause_signs check    # the checks on the data file (needs only the repository)

Checks (`problems`): every place is a spine word, in order; `ends` are Ḥafṣ's āyah ends and `words` are not; the signs are known
and none is there twice, and those of `hafs_only` are signs the file has; no sign stands at a sūrah's end; the three dots come in pairs, a few words apart; the sign of an āyah
end of another count stands where one of the other counts ends an āyah (data/counts.yaml), but for the print's own
`FIVE_ALONE`; and `differs` says what the file has there (the scan's signs `here`, or the other's `text` where `taken`), with
`taken` exactly where the scan has none, on the page the word is on.

The 16-line file, edited by hand too (web/src/pausesigns.ts draws from it on that print's pages): its `about` says how it was
read. Checks (`problems16`): each sign name is the pause sign it names; every place is a spine word, in order and in one part
only; `ends` are the Kūfī's āyah ends and `words` are not; no entry is what the spine has there already; and `pages` gives each
place, and no other, the page it is on by data/layout/indopak16.json.
"""
from __future__ import annotations

import argparse
import json
import sys

from mushaf_core import counts
from mushaf_core.paths import DATA
from mushaf_core.spine import wid, words

from . import lines13, lines16

OUT = DATA / "layout" / "pause_indopak13.json"
OUT16 = DATA / "layout" / "pause_darussalam16.json"
# the signs of the 16-line file (the Madinah muṣḥaf's system)
SIGNS16 = {"sala": "U+06D6", "qala": "U+06D7", "mim": "U+06D8", "la": "U+06D9", "jim": "U+06DA", "three": "U+06DB"}
SIGNS = ("mim", "ta", "jim", "zay", "sad", "la", "sala", "qaf", "qif", "waqfa", "sakta", "three", "five")
PAIR = 20            # the two of a pair of three dots are at most this many words apart
FIVE_ALONE = {"2:215:3", "2:282:115", "85:11:11"}     # the print has its sign there, and no count of data/counts.yaml an end
OTHER = ("madani1", "madani2", "makki", "basri", "dimashqi", "himsi")


def pages_of(layout: dict) -> dict[str, int]:
    """Each spine word's page of a layout file."""
    order = list(words())
    pos = {w: k for k, w in enumerate(order)}
    return {w: p["page"] for p in layout["pages"] for r in p["lines"] if r["type"] == "text"
            for w in order[pos[r["first"]]:pos[r["last"]] + 1]}


def problems16(d: dict, layout: dict) -> list[str]:
    spine = words()
    pos = {w: k for k, w in enumerate(spine)}
    ends, page = counts.ends("kufi"), pages_of(layout)
    out = [f"signs: {n!r} is not {c}" for n, c in d["signs"].items() if SIGNS16.get(n) != c]
    out += [f"{w}: in words and in ends" for w in d["words"].keys() & d["ends"].keys()]
    for part in ("words", "ends"):
        at = -1
        for w, name in d[part].items():
            if w not in pos:
                out.append(f"{part} {w}: no such word")
                continue
            if pos[w] <= at:
                out.append(f"{part} {w}: out of order")
            at = pos[w]
            if (w in ends) != (part == "ends"):
                out.append(f"{part} {w}: " + ("an āyah ends there" if w in ends else "no āyah ends there"))
            if name not in d["signs"] and (name or part == "ends"):
                out.append(f"{part} {w}: sign {name!r}")
                continue
            sign = chr(int(SIGNS16.get(name, "U+0000")[2:], 16)) if name else ""
            if sign == "".join(c for c in spine[w] if "\u06d6" <= c <= "\u06db"):
                out.append(f"{part} {w}: the spine has that already")
            if d["pages"].get(w) != page.get(w):
                out.append(f"pages {w}: on page {page.get(w)}, not {d['pages'].get(w)}")
    out += [f"pages {w}: no place of the file" for w in d["pages"] if w not in d["words"] and w not in d["ends"]]
    return out


def problems(d: dict, layout: dict) -> list[str]:
    out: list[str] = []
    order = list(words())
    pos = {w: k for k, w in enumerate(order)}
    surah_ends = {w for w, n in zip(order, order[1:] + [None]) if n is None or wid(n)[0] != wid(w)[0]}
    ends = counts.ends("kufi")
    other = set().union(*(counts.ends(c, k) for c in OTHER for k in (None, True)))
    three = []
    for part in ("words", "ends"):
        at = -1
        for w, signs in d[part].items():
            if w not in pos:
                out.append(f"{part} {w}: no such word")
                continue
            if pos[w] <= at:
                out.append(f"{part} {w}: out of order")
            at = pos[w]
            if (w in ends) != (part == "ends"):
                out.append(f"{part} {w}: " + ("an āyah ends there" if w in ends else "no āyah ends there"))
            names = signs.split()
            if not names or set(names) - set(SIGNS) or len(set(names)) != len(names):
                out.append(f"{part} {w}: signs {signs!r}")
            if w in surah_ends:
                out.append(f"{part} {w}: a sign at a sūrah's end")
            if "three" in names:
                three.append(w)
            if "five" in names and w not in FIVE_ALONE and (w in ends or w not in other):
                out.append(f"{part} {w}: no other count ends an āyah there")
    used = {n for part in ("words", "ends") for v in d[part].values() for n in v.split()}
    out += [f"hafs_only: {n!r} is no sign of the file" for n in d["hafs_only"] if n not in used]
    three.sort(key=pos.__getitem__)
    while three:
        a = three.pop(0)
        if three and pos[three[0]] - pos[a] <= PAIR:
            three.pop(0)
        else:
            out.append(f"{a}: three dots without their pair")
    page = pages_of(layout)
    for r in d["differs"]:
        w = r["word"]
        has, taken = d["ends" if w in ends else "words"].get(w, ""), r.get("taken", False)
        if has != r["text" if taken else "here"] or r["here"] == r["text"]:
            out.append(f"differs {w}: the file has {has!r}")
        if taken != (r["here"] == ""):
            out.append(f"differs {w}: the other print's sign is taken where the scan has none, and only there")
        if page.get(w) != r["page"]:
            out.append(f"differs {w}: on page {page.get(w)}, not {r['page']}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["check"])
    ap.parse_args(argv)
    d, layout = (json.loads(f.read_text(encoding="utf-8")) for f in (OUT, lines13.OUT))
    bad = problems(d, layout)
    for b in bad:
        print(b)
    print(f"pause signs: {len(d['words'])} between words, {len(d['ends'])} over āyah ends, {len(d['differs'])} where the other print "
          f"differs; {len(bad)} problems")
    d, layout = (json.loads(f.read_text(encoding="utf-8")) for f in (OUT16, lines16.OUT))
    bad16 = problems16(d, layout)
    for b in bad16:
        print(b)
    print(f"16-line pause signs: {len(d['words'])} after words, {len(d['ends'])} over āyah ends where the print has another than "
          f"the text; {len(bad16)} problems")
    return 1 if bad or bad16 else 0


if __name__ == "__main__":
    sys.exit(main())
