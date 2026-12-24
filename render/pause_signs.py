"""The pause signs of the 13-line Indo-Pak muṣḥaf, by spine word id: data/layout/pause_indopak13.json.

The data file is the source, edited by hand; the reader draws from it (web/src/pausesigns.ts), the same signs at the same words
for every rāwī but those of `hafs_only`. It was made from DigitalKhatt's text of a 15-line Indo-Pak print and then held to the scan
sources/indopak13/complete_quran_13line.pdf on all 10,769 text lines: every small shape of the scan was sorted by its
form, the signs counted between each two āyah circles and over each, and every line whose count differed from the text's
(with every line that has a rare sign) read by eye. The two prints differ at the places in `differs`; there the scan is followed.

    python3 -m render.pause_signs check    # the checks on the data file (needs only the repository)

Checks (`problems`): every place is a spine word, in order; `ends` are Ḥafṣ's āyah ends and `words` are not; the signs are known
and none is there twice, and those of `hafs_only` are signs the file has; no sign stands at a sūrah's end; the three dots come in pairs, a few words apart; the sign of an āyah
end of another count stands where one of the other counts ends an āyah (data/counts.yaml), but for the print's own
`FIVE_ALONE`; and `differs` says what the file has there, on the page the word is on.
"""
from __future__ import annotations

import argparse
import json
import sys

from mushaf_core import counts
from mushaf_core.paths import DATA
from mushaf_core.spine import wid, words

from . import lines13

OUT = DATA / "layout" / "pause_indopak13.json"
SIGNS = ("mim", "ta", "jim", "zay", "sad", "la", "sala", "qaf", "qif", "waqfa", "sakta", "three", "five")
PAIR = 20            # the two of a pair of three dots are at most this many words apart
FIVE_ALONE = {"2:215:3", "2:282:115", "85:11:11"}     # the print has its sign there, and no count of data/counts.yaml an end
OTHER = ("madani1", "madani2", "makki", "basri", "dimashqi", "himsi")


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
    page = {}
    for p in layout["pages"]:
        for r in p["lines"]:
            if r["type"] == "text":
                for w in order[pos[r["first"]]:pos[r["last"]] + 1]:
                    page[w] = p["page"]
    for r in d["differs"]:
        w = r["word"]
        has = d["ends" if w in ends else "words"].get(w, "")
        if has != r["here"] or r["here"] == r["text"]:
            out.append(f"differs {w}: the file has {has!r}")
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
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
