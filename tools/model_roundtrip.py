"""The round trip of the new model's decoder and writer: `write(decode(w)) == w` byte for byte, for every word of the
Ḥafṣ spine (decoded bare and written with the spine's sign set, mushaf_model/signs.py) and every word `Mushaf.read()` returns for the twenty ruwāt (default choices, each sūrah read whole).

    python3 tools/model_roundtrip.py                  # all 114 sūrahs, all twenty (about a minute on 10 cores)
    python3 tools/model_roundtrip.py --quick          # sūrahs 1-2 and 18
    python3 tools/model_roundtrip.py --surah 2-5 --rawi warsh,hafs
    python3 tools/model_roundtrip.py --show 20        # list up to 20 words whose marks are kept out of order, per source

Prints, per source: words, distinct words, failures, words whose cluster keeps a source order (`Seg.order`), words whose
pause sign is written before something else (`Word.pause_back`; the writer puts it at the end) and words using a glyph
variant (`Seg.alt`). Every failure is listed with its slot. Exit status 1 if any word fails.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mushaf_model.decode import Undecodable, decode  # noqa: E402
from mushaf_model.signs import bare  # noqa: E402
from mushaf_model.signs import spine as spine_signs  # noqa: E402
from mushaf_model.write import write  # noqa: E402


def trip(word: str, sign=False) -> tuple[str | None, bool, frozenset, bool]:
    """(failure or None, keeps a cluster's mark order (`Seg.order`), the glyph variants used, keeps the pause sign before
    something else (`Word.pause_back`)). `sign`: a sign set's sign for the word (a `signs.Sign` or None): the word is
    decoded, its own boundary taken off, and written with that sign instead (the spine with its own set)."""
    try:
        segs = decode(word)
        out = write(segs) if sign is False else write(bare(segs), sign)
    except (Undecodable, ValueError) as e:
        return f"{type(e).__name__}: {e}", False, frozenset(), False
    if out != word:
        return f"comes back as {out!r}", False, frozenset(), False
    return (None, any(s.order for s in segs), frozenset().union(*(s.alt for s in segs)) if segs else frozenset(),
            segs.pause_back is not None)


def check(words: list[tuple[str, str]], show: int = 0, signs=None) -> dict:
    """Round-trip (slot, text) pairs; distinct texts are decoded once. `signs`: a sign set the words are written with
    (signs.spine() for the spine), instead of each text's own boundary."""
    seen: dict[tuple, tuple] = {}
    fails, ordered, alts, paused = [], [], Counter(), []
    for slot, w in words:
        if w is None:
            continue
        k = (w, signs.get(slot) if signs is not None else False)
        if k not in seen:
            seen[k] = trip(*k)
        err, order, alt, pb = seen[k]
        if err:
            fails.append((slot, w, err))
        if order:
            ordered.append((slot, w))
        if pb:
            paused.append((slot, w))
        for a in alt:
            alts[a] += 1
    return {"words": sum(1 for _, w in words if w is not None), "none": sum(1 for _, w in words if w is None),
            "distinct": len({k[0] for k in seen}), "fails": fails, "ordered": len(ordered), "ordered_ex": ordered[:show], "alt": dict(alts),
            "pause": len(paused), "pause_ex": paused[:show]}


def _rawi(args) -> tuple[str, dict]:
    rawi, suras, show = args
    from mushaf_model.api import Mushaf
    m = Mushaf()
    words = [(w.slot, w.text) for s in suras for w in m.read(rawi, str(s))]
    return rawi, check(words, show)


def _spine(suras) -> list[tuple[str, str]]:
    from mushaf_core.spine import words
    keep = set(suras)
    return [(k, w) for k, w in words().items() if int(k.split(":")[0]) in keep]


def _range(s: str) -> list[int]:
    out = []
    for part in s.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def main(argv=None) -> int:
    from mushaf_core.ruwat import RUWAT
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--surah", default="1-114")
    ap.add_argument("--quick", action="store_true", help="sūrahs 1-2 and 18")
    ap.add_argument("--rawi", default=",".join(RUWAT))
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--show", type=int, default=0)
    a = ap.parse_args(argv)
    suras = _range("1-2,18") if a.quick else _range(a.surah)
    ruwat = a.rawi.split(",")
    results = {"spine": check(_spine(suras), a.show, signs=spine_signs())}
    with ProcessPoolExecutor(a.jobs) as ex:
        for rawi, r in ex.map(_rawi, [(r, suras, a.show) for r in ruwat]):
            results[rawi] = r
    print(f"{'source':18} {'words':>8} {'distinct':>9} {'fails':>6} {'ordered':>8} {'pause':>6}  alt")
    bad = 0
    for name, r in results.items():
        print(f"{name:18} {r['words']:8} {r['distinct']:9} {len(r['fails']):6} {r['ordered']:8} {r['pause']:6}  {r['alt'] or ''}"
              + (f"  (+{r['none']} without text)" if r["none"] else ""))
        bad += len(r["fails"])
    total = sum(r["words"] for r in results.values())
    print(f"{'total':18} {total:8}            {bad:6}")
    from mushaf_model import variants as V
    vs = [v for l in V.variants().values() for v in l if int(v.slot.split(":")[0]) in set(suras)]
    ps = [p for p in V.problems() if int(p.slot.split(":")[0]) in set(suras)]
    print(f"\nvariants (data/farsh_text as segments): {len(vs)} groups, {sum(v.normalised for v in vs)} with marks "
          f"normalised to the writer's order, {sum(v.lexical for v in vs)} lexical, kept orders "
          f"{sum(1 for v in vs for x in v.word if x.order)}, texts listed for data/farsh_edits {len(ps)}")
    for p in ps[:a.show]:
        print(f"problem {p.slot} {p.kind} {','.join(p.readers)} {p.text} {' '.join(p.codepoints)}")
    for name, r in results.items():
        for slot, w, err in r["fails"]:
            print(f"FAIL {name} {slot} {w}  {err}")
        for slot, w in r["ordered_ex"]:
            print(f"order {name} {slot} {w}")
        for slot, w in r["pause_ex"]:
            print(f"pause {name} {slot} {w}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
