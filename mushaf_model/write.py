"""Segments → text, in the KFGQPC Madinah ḍabṭ the spine is written in (docs/usul-model.md §5.6).

The only module that knows which code point draws which state. `decode.py` reads its tables from here, so the two
cannot drift apart.

A cluster is one written base character and the marks on it: a letter segment (or an own-base small wāw / yāʾ)
followed by the attached small letters drawn inside it (a small alif, high yāʾ or high nūn). Inside a cluster the
marks go in one order (`RANK`); a segment whose `order` is set had its marks written in another order by its
source, and that order is kept.
"""
from __future__ import annotations

from .segments import SEATS, Seg, check, check_word

# --- the glyphs -------------------------------------------------------------------------------------------------

VOWEL = {"a": "َ", "u": "ُ", "i": "ِ"}
CLOSED = {"a": "ً", "u": "ٌ", "i": "ٍ"}           # tanwīn of iẓhār
OPEN = {"a": "ٗ", "u": "ٞ", "i": "ٖ"}             # KFGQPC's staggered tanwīn (idghām, ikhfāʾ)
IQLAB_HIGH, IQLAB_LOW = "ۢ", "ۭ"
SHADDA, SUKUN, MADD = "ّ", "ۡ", "ٓ"
SILENT = {"always": "ْ", "wasl": "۠"}
HAMZA_ABOVE, HAMZA_BELOW = "ٔ", "ٕ"
IMALA, IMALA_LOZENGE = "ٜ", "۪"
DOT = "۬"                       # tas-hīl, and the ishmām of تَأۡمَ۬نَّا
SMALL_SIN = "ۜ"                 # sakt; on a ṣād, the sīn reading
SAJDAH_LINE, SAJDAH = "ۤ", "۩"
PAUSE = {"sala": "ۖ", "qala": "ۗ", "lazim": "ۘ", "jaiz": "ۚ", "muanaqah": "ۛ"}
TATWEEL, WASL = "ـ", "ٱ"
SMALL = {"alif": "ٰ", "waw": "ۥ", "ya": "ۦ", "high_ya": "ۧ", "high_nun": "ۨ", "high_waw": "\u08f3"}
OWN_BASE = ("waw", "ya")             # small letters that are base characters of their own (category Lm)
# a hamzah with its head: (seat, place) → base character, plus the mark when the head is a combining one
HAMZAH_BASE = {("ا", "above"): ("أ", ""), ("ا", "below"): ("إ", ""), ("و", "above"): ("ؤ", ""),
               ("ي", "above"): ("ئ", ""), ("ي", "below"): ("ي", HAMZA_BELOW),
               ("و", "below"): ("و", HAMZA_BELOW), (TATWEEL, "above"): (TATWEEL, HAMZA_ABOVE),
               (TATWEEL, "below"): (TATWEEL, HAMZA_BELOW), (None, "line"): ("ء", "")}


# --- writing ----------------------------------------------------------------------------------------------------

def _vowel(s: Seg) -> tuple[str, str]:
    """(the vowel glyph written in the vowel slot, the open-tanwīn glyph written after the hamzah's head)."""
    if s.vowel is None:
        return "", ""
    if s.tashil and s.rasm in SEATS and s.hamzah != "line" and not s.tatweel:
        return "", ""   # tas-hīl on a seat letter shows the dot only (ا۬ذۡ, أَي۬نَّكُمۡ); on a kashida the vowel stays (ٱلنِّسَآـِ۬)
    if s.tanwin == "open":
        return "", OPEN[s.vowel]
    if s.tanwin == "closed":
        return CLOSED[s.vowel], ""
    if s.imala and s.vowel == "a" and not s.small:
        return IMALA_LOZENGE if "imala_lozenge" in s.alt else IMALA, ""   # the imālah sign takes the fatḥah's place
    return VOWEL[s.vowel], ""


def _tail(s: Seg) -> str:
    """Marks after the letter itself (and after any attached small letter's own marks): imālah, the dot, sakt, the
    (The overline and the pause sign are the word boundary's: `write`.)"""
    out = ""
    if s.imala and not (s.vowel == "a" and not s.small and s.tanwin is None):
        out += IMALA_LOZENGE if "imala_lozenge" in s.alt else IMALA
    if s.tashil and "dot_below" in s.alt:
        out += IMALA   # (the low dot: a kasr hamzah's tas-hīl on an alif seat, stop forms only)
    elif s.tashil or s.ishmam:
        out += DOT
    if s.sakt or s.sin:
        out += SMALL_SIN
    return out


def _iqlab(s: Seg) -> str:
    if not (s.iqlab or s.tanwin == "iqlab"):
        return ""
    low = s.vowel == "i"
    if "iqlab_low" in s.alt:
        low = not low
    return IQLAB_LOW if low else IQLAB_HIGH


def _head(s: Seg) -> tuple[str, str]:
    """(base character, combining head mark) of a letter segment."""
    if s.hamzah and not (s.tashil and s.hamzah != "line"):
        seat = TATWEEL if s.tatweel else s.rasm
        if (seat, s.hamzah) not in HAMZAH_BASE:
            raise ValueError(f"no glyph for a hamzah {s.hamzah} on {seat!r}")
        return HAMZAH_BASE[(seat, s.hamzah)]
    if s.tatweel:
        return TATWEEL, ""
    if s.wasl:
        return WASL, ""
    return s.rasm, ""


def _letter(s: Seg) -> str:
    """A letter segment, its tail left out: base, shadda, vowel/sukūn/silent, head, open tanwīn, iqlāb, madd."""
    base, head = _head(s)
    v, open_ = _vowel(s)
    return (base + (SHADDA if s.shadda else "") + v + (SUKUN if s.sukun else "") + (SILENT[s.silent] if s.silent else "")
            + head + open_ + _iqlab(s) + (MADD if s.madd else ""))


def _small(s: Seg) -> str:
    """A small letter, its tail left out. Own-base (ۥ ۦ): the letter, then its marks. On a kashida: ـ, shadda, vowel,
    the letter. Attached: its madd sign, then the letter (U+0653 U+0670, as the spine writes لَٰٓ and عَلَىٰٓ)."""
    v, open_ = _vowel(s)
    marks = (SHADDA if s.shadda else "") + v + (SUKUN if s.sukun else "") + (SILENT[s.silent] if s.silent else "") + open_
    if s.hamzah and not s.tashil:
        raise ValueError("a hamzah on a small letter is only written with tas-hīl")
    if s.small in OWN_BASE:
        return SMALL[s.small] + marks + _iqlab(s) + (MADD if s.madd else "")
    if s.tatweel:
        return TATWEEL + marks + SMALL[s.small] + _iqlab(s) + (MADD if s.madd else "")
    return marks + (MADD if s.madd else "") + SMALL[s.small] + _iqlab(s)


def clusters(segs: list[Seg]) -> list[list[Seg]]:
    """The segments grouped by written cluster: each group is one segment that has a base character of its own and
    the attached small letters after it."""
    out: list[list[Seg]] = []
    for s in segs:
        if s.attached:
            if not out:
                raise ValueError("an attached small letter needs a letter before it")
            out[-1].append(s)
        else:
            out.append([s])
    return out


_WRITTEN: dict = {}   # (the segments' Seg.wk, canonical) → write_cluster's text (the writer reads no tag)


def write_cluster(group: list[Seg], canonical: bool = False) -> str:
    """One cluster's text. `canonical`: ignore a kept `order` (decode uses it to find the permutation)."""
    k = (tuple(s.wk for s in group), canonical)
    t = _WRITTEN.get(k)
    if t is None:
        t = _write_cluster(group, canonical)
        if len(_WRITTEN) > 500_000:
            _WRITTEN.clear()
        _WRITTEN[k] = t
    return t


def _write_cluster(group: list[Seg], canonical: bool) -> str:
    for s in group:
        check(s)
    head = group[0]
    text = (_small(head) if head.small else _letter(head)) + _tail(head)
    for s in group[1:]:
        text += _small(s) + _tail(s)
    if head.order and not canonical:
        marks = text[1:]
        if len(head.order) != len(marks):
            # A rule added or took a mark after decode kept the source's order (a text on variants.problems is read
            # bare with its order: Span.words; Ibn Wardān's sukūn at 39:56:4 gets the madd lāzim, idah 353): that
            # order was a permutation of the marks the source wrote, not of these, so the cluster is written in the
            # writer's order.
            return text
        if sorted(head.order) != list(range(len(marks))):
            raise ValueError(f"order {head.order} does not fit {len(marks)} marks")
        text = text[0] + "".join(marks[k] for k in head.order)
    return text


_WORDS: dict = {}   # (Seg.wk of each segment, the word's boundary, sign) → write's text (the writer reads no tag)


def write(segs: list[Seg], sign=None) -> str:
    """The word's text (`_write`), cached on what it reads."""
    k = (tuple(s.wk for s in segs), getattr(segs, "line", False), getattr(segs, "pause", None),
         getattr(segs, "sajdah", False), getattr(segs, "line_back", None), getattr(segs, "pause_back", None),
         None if sign is None else (sign.line, sign.pause, sign.sajdah))
    t = _WORDS.get(k)
    if t is None:
        t = _write(segs, sign)
        if len(_WORDS) > 300_000:
            _WORDS.clear()
        _WORDS[k] = t
    return t


def _write(segs: list[Seg], sign=None) -> str:
    """The word's text: its clusters, then the boundary's pause sign and sajdah sign, in the order overline, pause sign,
    sajdah sign. The boundary is `sign` (a `signs.Sign`, from the sign set the writer is given, §5.7), or else the
    word's own (a `Word` decoded from a text that carries one; a plain list has none); a word with its own sign is not
    given another. A kept `line_back` / `pause_back` writes the overline / the pause sign that many code points before
    the end instead."""
    check_word(segs)
    if sign is not None:
        if any(getattr(segs, k, None) for k in ("line", "pause", "sajdah", "line_back", "pause_back")):
            raise ValueError("a word that carries its own boundary sign is not given a set's sign as well")
        from .segments import Word
        segs = Word(segs, pause=sign.pause, sajdah=sign.sajdah, line=sign.line)
    text = "".join(write_cluster(g) for g in clusters(segs))
    for flag, glyph, back in ((getattr(segs, "line", False), SAJDAH_LINE, getattr(segs, "line_back", None)),
                              (getattr(segs, "pause", None), PAUSE.get(getattr(segs, "pause", None) or ""), getattr(segs, "pause_back", None))):
        if not flag:
            continue
        back = back or 0
        if back > len(text) - 1:
            raise ValueError(f"a boundary mark {back} code points before the end of a text of {len(text)}")
        text = text[:len(text) - back] + glyph + text[len(text) - back:]
    return text + (SAJDAH if getattr(segs, "sajdah", False) else "")
