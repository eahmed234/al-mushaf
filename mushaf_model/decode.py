"""Text → segments (docs/usul-model.md §5.1). The inverse of `write.write`: `write(decode(w)) == w` for every word of
the spine and of every rāwī's reading (tools/model_roundtrip.py).

A cluster is read mark by mark into the current segment. A small alif, high yāʾ or high nūn starts a new segment
attached to the cluster; the marks after it are its own, and a madd sign just before a small alif is the small
alif's (the spine writes لَٰٓ as lām, fatḥah, madd, small alif). Then the cluster is written back the writer's way;
if the source wrote the same marks in another order, the permutation is kept in the first segment's `order`.
Anything else that does not come back the same is an error (`Undecodable`), as is any code point not in the
inventory (`Unknown`).
"""
from __future__ import annotations

from dataclasses import replace

from . import write as W
from .segments import LETTERS, SEATS, Seg

TATWEEL = W.TATWEEL


class Undecodable(ValueError):
    """A word the segment model cannot hold."""


class Unknown(Undecodable):
    """A code point the inventory does not have."""


# every code point the texts use, and the field it decodes to
BASES = {**{c: "rasm" for c in LETTERS}, W.WASL: "rasm+wasl", TATWEEL: "tatweel",
         **{b: "hamzah" for b, m in W.HAMZAH_BASE.values() if not m}, W.SMALL["waw"]: "small", W.SMALL["ya"]: "small",
         W.SAJDAH: "sajdah"}
MARKS = {**{g: "vowel" for g in W.VOWEL.values()}, **{g: "vowel+tanwin" for g in W.CLOSED.values()},
         **{g: "vowel+tanwin" for g in W.OPEN.values()}, W.IQLAB_HIGH: "iqlab", W.IQLAB_LOW: "iqlab",
         W.SHADDA: "shadda", W.SUKUN: "sukun", W.SILENT["always"]: "silent", W.SILENT["wasl"]: "silent",
         W.MADD: "madd", W.HAMZA_ABOVE: "hamzah", W.HAMZA_BELOW: "hamzah", W.IMALA: "imala", W.IMALA_LOZENGE: "imala",
         W.DOT: "tashil|ishmam", W.SMALL_SIN: "sakt|sin", W.SAJDAH_LINE: "sajdah_line",
         **{g: "pause" for g in W.PAUSE.values()}, W.SMALL["alif"]: "small", W.SMALL["high_ya"]: "small",
         W.SMALL["high_nun"]: "small"}
INVENTORY = {**BASES, **MARKS}   # code point → field

_HAMZAH = {b: (seat, place) for (seat, place), (b, m) in W.HAMZAH_BASE.items() if not m}
_SMALL = {g: name for name, g in W.SMALL.items()}
_VOWEL = {g: v for v, g in W.VOWEL.items()}
_TANWIN = {**{g: (v, "closed") for v, g in W.CLOSED.items()}, **{g: (v, "open") for v, g in W.OPEN.items()}}
_SILENT = {g: k for k, g in W.SILENT.items()}
_PAUSE = {g: k for k, g in W.PAUSE.items()}


def split(word: str) -> list[str]:
    """The word's clusters: a base character and the marks after it. Raises Unknown on a code point not in the
    inventory, Undecodable on a mark with no base."""
    out: list[str] = []
    for k, c in enumerate(word):
        if c in MARKS:
            if not out:
                raise Undecodable(f"{word!r}: a mark with no letter before it")
            out[-1] += c
        elif c in BASES:
            out.append(c)
        else:
            raise Unknown(f"{word!r}: U+{ord(c):04X} at {k} is not in the segment inventory")
    return out


def _set(s: Seg, word: str, **kw) -> Seg:
    for k, v in kw.items():
        old = getattr(s, k)
        if old not in (None, False) and old != v:
            raise Undecodable(f"{word!r}: {k} written twice ({old!r}, {v!r})")
        if old == v and v not in (None, False):
            raise Undecodable(f"{word!r}: {k}={v!r} written twice")
    return replace(s, **kw)


def _seat(s: Seg) -> bool:
    """Can carry a hamzah (so the dot on it is tas-hīl)."""
    return s.hamzah is not None or s.rasm in SEATS or s.tatweel or s.small == "alif"


def _base(c: str) -> Seg:
    if c in _HAMZAH:
        seat, place = _HAMZAH[c]
        return Seg(rasm=seat, hamzah=place)
    if c == W.WASL:
        return Seg(rasm="ا", wasl=True)
    if c == TATWEEL:
        return Seg(tatweel=True)
    if c in _SMALL:
        return Seg(small=_SMALL[c])
    return Seg(rasm=c)


def _mark(cur: Seg, m: str, word: str) -> Seg:
    kind = MARKS[m]
    if kind == "vowel":
        s = _set(cur, word, vowel=_VOWEL[m])
        if s.iqlab:   # the small mīm was written before the vowel: a tanwīn of iqlāb after all
            low = ("iqlab_low" in s.alt) != False  # noqa: E712  (no vowel yet: the high mīm was expected)
            alt = s.alt - {"iqlab_low"} | ({"iqlab_low"} if low != (s.vowel == "i") else set())
            s = replace(s, iqlab=False, tanwin="iqlab", alt=frozenset(alt))
        return s
    if kind == "vowel+tanwin":
        v, t = _TANWIN[m]
        return _set(cur, word, vowel=v, tanwin=t)
    if kind == "iqlab":
        alt = cur.alt
        if (m == W.IQLAB_LOW) != (cur.vowel == "i"):
            alt = alt | {"iqlab_low"}
        if cur.vowel:
            if cur.tanwin is not None:
                raise Undecodable(f"{word!r}: iqlāb on a tanwīn already written")
            return replace(cur, tanwin="iqlab", alt=alt)
        return replace(_set(cur, word, iqlab=True), alt=alt)
    if kind == "shadda":
        return _set(cur, word, shadda=True)
    if kind == "sukun":
        return _set(cur, word, sukun=True)
    if kind == "silent":
        return _set(cur, word, silent=_SILENT[m])
    if kind == "madd":
        return _set(cur, word, madd=True)
    if kind == "hamzah":
        if not cur.tatweel and cur.rasm not in ("ي", "و"):
            raise Undecodable(f"{word!r}: a hamzah mark on {cur!r}")
        return _set(cur, word, hamzah="above" if m == W.HAMZA_ABOVE else "below")
    if kind == "imala":
        s = _set(cur, word, imala=True)
        if m == W.IMALA_LOZENGE:
            s = replace(s, alt=s.alt | {"imala_lozenge"})
        if not s.small and s.vowel is None:
            s = replace(s, vowel="a")   # the imālah sign stands in the fatḥah's place
        return s
    if kind == "tashil|ishmam":
        if _seat(cur):
            hamzah = cur.hamzah or ("below" if cur.vowel == "i" else "above")
            return replace(_set(cur, word, tashil=True), hamzah=hamzah)
        return _set(cur, word, ishmam=True)
    if kind == "sakt|sin":
        if cur.rasm == "ص" and not cur.madd:
            return _set(cur, word, sin=True)
        return _set(cur, word, sakt=True)
    if kind == "sajdah_line":
        return _set(cur, word, sajdah_line=True)
    if kind == "pause":
        return _set(cur, word, pause=_PAUSE[m])
    raise AssertionError(kind)


def _cluster(cl: str, word: str) -> list[Seg]:
    segs = [_base(cl[0])]
    if cl[0] in _SMALL:
        pass
    prev = ""
    for m in cl[1:]:
        cur = segs[-1]
        if m in _SMALL:   # a small alif, high yāʾ or high nūn
            name = _SMALL[m]
            if cur.tatweel and not cur.small and cur.hamzah is None and not cur.tashil and len(segs) == 1:
                segs[-1] = replace(cur, small=name)   # the kashida is the small letter's own seat
            else:
                new = Seg(small=name)
                if name == "alif" and prev == W.MADD and cur.madd:
                    segs[-1] = replace(cur, madd=False)
                    new = replace(new, madd=True)
                segs.append(new)
        else:
            segs[-1] = _mark(cur, m, word)
        prev = m
    if cl[0] == TATWEEL and not segs[0].small and segs[0].hamzah is None and not segs[0].tashil and len(cl) > 1:
        raise Undecodable(f"{word!r}: a kashida with marks but no hamzah or small letter")
    # the writer's order, or the source's kept as a permutation
    try:
        canon = W.write_cluster(segs, canonical=True)
    except ValueError as e:
        raise Undecodable(f"{word!r}: cluster {cl!r}: {e}") from None
    if canon != cl:
        if canon[0] != cl[0] or sorted(canon[1:]) != sorted(cl[1:]):
            raise Undecodable(f"{word!r}: cluster {cl!r} comes back as {canon!r}")
        marks, pos = canon[1:], {}
        order = []
        for c in cl[1:]:
            k = marks.index(c, pos.get(c, 0))
            pos[c] = k + 1
            order.append(k)
        segs[0] = replace(segs[0], order=tuple(order))
    return segs


def decode(word: str) -> list[Seg]:
    """The word's segments."""
    segs: list[Seg] = []
    for cl in split(word):
        if cl[0] == W.SAJDAH:
            if len(cl) > 1 or not segs or segs[-1].sajdah:
                raise Undecodable(f"{word!r}: the sajdah sign must follow a letter and carry nothing")
            segs[-1] = replace(segs[-1], sajdah=True)
            continue
        segs += _cluster(cl, word)
    return segs
