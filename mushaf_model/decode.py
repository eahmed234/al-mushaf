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

from functools import lru_cache

from . import write as W
from .segments import LETTERS, SEATS, Seg, Word

TATWEEL = W.TATWEEL


class Undecodable(ValueError):
    """A word the segment model cannot hold."""


class Unknown(Undecodable):
    """A code point the inventory does not have."""


# every code point the texts use, and the field it decodes to
BASES = {**{c: "rasm" for c in LETTERS}, W.WASL: "rasm+wasl", TATWEEL: "tatweel",
         **{b: "hamzah" for b, m in W.HAMZAH_BASE.values() if not m}, W.SMALL["waw"]: "small", W.SMALL["ya"]: "small",
         W.SAJDAH: "sajdah"}   # (the boundary's: decode() takes it off the end of the word)
MARKS = {**{g: "vowel" for g in W.VOWEL.values()}, **{g: "vowel+tanwin" for g in W.CLOSED.values()},
         **{g: "vowel+tanwin" for g in W.OPEN.values()}, W.IQLAB_HIGH: "iqlab", W.IQLAB_LOW: "iqlab",
         W.SHADDA: "shadda", W.SUKUN: "sukun", W.SILENT["always"]: "silent", W.SILENT["wasl"]: "silent",
         W.MADD: "madd", W.HAMZA_ABOVE: "hamzah", W.HAMZA_BELOW: "hamzah", W.IMALA: "imala", W.IMALA_LOZENGE: "imala",
         W.DOT: "tashil|ishmam", W.SMALL_SIN: "sakt|sin", W.SAJDAH_LINE: "line",
         **{g: "pause" for g in W.PAUSE.values()},   # (the boundary's, like the sajdah sign)
         W.SMALL["alif"]: "small", W.SMALL["high_ya"]: "small",
         W.SMALL["high_nun"]: "small", W.SMALL["high_waw"]: "small"}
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
    return s.but(**kw)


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
            s = s.but(iqlab=False, tanwin="iqlab", alt=frozenset(alt))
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
            return cur.but(tanwin="iqlab", alt=alt)
        return _set(cur, word, iqlab=True).but(alt=alt)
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
        if m == W.IMALA and cur.rasm == "ا" and not (cur.wasl or cur.hamzah or cur.small or cur.tatweel or cur.vowel
                                                   or cur.imala or cur.shadda or cur.madd):
            # the low dot on a bare alif: a kasr hamzah's tas-hīl on its alif seat (stop forms; no text has an imālah
            # sign on an alif)
            return _set(cur, word, tashil=True).but(hamzah="below", alt=cur.alt | {"dot_below"})
        s = _set(cur, word, imala=True)
        if m == W.IMALA_LOZENGE:
            s = s.but(alt=s.alt | {"imala_lozenge"})
        if not s.small and s.vowel is None:
            s = s.but(vowel="a")   # the imālah sign stands in the fatḥah's place
        return s
    if kind == "tashil|ishmam":
        if _seat(cur):
            hamzah = cur.hamzah or ("below" if cur.vowel == "i" else "above")
            return _set(cur, word, tashil=True).but(hamzah=hamzah)
        return _set(cur, word, ishmam=True)
    if kind == "sakt|sin":
        if cur.rasm == "ص" and not cur.madd:
            return _set(cur, word, sin=True)
        return _set(cur, word, sakt=True)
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
                segs[-1] = cur.but(small=name)   # the kashida is the small letter's own seat
            else:
                new = Seg(small=name)
                if name == "alif" and prev == W.MADD and cur.madd:
                    segs[-1] = cur.but(madd=False)
                    new = new.but(madd=True)
                segs.append(new)
        elif MARKS[m] == "imala" and cur.small == "alif" and not cur.tatweel and len(segs) >= 2 \
                and not segs[-2].small and segs[-2].vowel is None and not segs[-2].imala:
            # the imālah sign after a dagger alif whose letter has no vowel (as in كٰٜفِرِينَ; KFGQPC's كٰ۪فِرِينَ
            # the other way round): the sign is in the letter's fatḥah's place, drawn after the dagger; the order is kept
            segs[-2] = _mark(segs[-2], m, word)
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
        segs[0] = segs[0].but(order=tuple(order))
    return segs


def decode(word: str) -> Word:
    """The word's segments, and its boundary: the overline, the pause sign and the sajdah sign, which end the word (the
    sajdah sign must; an overline or pause sign written before something else is kept as `Word.line_back` /
    `pause_back`). A new Word on every call: the rules change a word in place, so the cache keeps only what cannot be
    changed (the segments are frozen, held in a tuple)."""
    segs, pause, sajdah, pb, line, lb = _decoded(word)
    return Word(segs, pause=pause, sajdah=sajdah, pause_back=pb, line=line, line_back=lb)


@lru_cache(maxsize=1 << 18)
def _decoded(word: str) -> tuple:
    """decode's work, kept per text (the spine is decoded by the sign set, the base words and the variants alike): (segments as a tuple, pause, sajdah, pause_back, line, line_back). An Undecodable is not kept."""
    sajdah = word.endswith(W.SAJDAH)
    body = word[:-1] if sajdah else word
    if W.SAJDAH in body:
        raise Undecodable(f"{word!r}: the sajdah sign must end the word")
    if sajdah and not body:
        raise Undecodable(f"{word!r}: the sajdah sign must follow a letter")
    marks = {}
    for name, test in (("pause", lambda c: c in _PAUSE), ("line", lambda c: c == W.SAJDAH_LINE)):
        ps = [k for k, c in enumerate(body) if test(c)]
        if len(ps) > 1:
            raise Undecodable(f"{word!r}: two {name} marks")
        if ps:
            k = ps[0]
            if k == 0:
                raise Undecodable(f"{word!r}: a mark with no letter before it")
            marks[name] = (body[k], len(body) - k - 1 or None)
            body = body[:k] + body[k + 1:]
    segs = _segs(body, word)
    pause, pb = marks.get("pause", (None, None))
    line, lb = marks.get("line", (None, None))
    return tuple(segs), _PAUSE[pause] if pause else None, sajdah, pb, bool(line), lb


def _segs(body: str, word: str) -> list[Seg]:
    segs: list[Seg] = []
    for cl in split(body):
        segs += _cluster(cl, word)
    return segs
