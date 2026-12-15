"""Boundary signs (docs/usul-model.md §5.7): pause signs, the sajdah sign and the sajdah overline, as a table
`ref → Sign` of their own, named for the print or madhhab they follow.

They are not part of a reading: base words (base.py) and variants (variants.py) carry none, no rule reads them, and the
writer is given a set (or none) and places each word's sign after its last letter (`write.write(word, sign)`). What a
rule may need is whether the reader stops, which is the passage's (`rules.Passage.stops`), not a sign.

    spine()            the set the spine is written with: KFGQPC's Madinah print for Ḥafṣ, read off the spine's words
    SignSet(name, {})  any other set (another print's stops, another madhhab's sajdah places); an empty set writes none
    bare(word)         the word without its boundary (what base words and variants are)
    of(word)           the sign a decoded text carries, or None

A `Word` decoded from a text still holds that text's own boundary (the round trip needs it: some texts
place some signs where no set would); it is never given a set's sign as well (`write` refuses both).
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from .segments import PAUSE, Word


@dataclass(frozen=True)
class Sign:
    """What stands at one word boundary, in the order the writer puts it: the overline, the pause sign, the sajdah
    sign."""
    line: bool = False
    pause: str | None = None     # segments.PAUSE
    sajdah: bool = False

    def __post_init__(self):
        if self.pause is not None and self.pause not in PAUSE:
            raise ValueError(f"pause {self.pause!r} is not one of {PAUSE}")
        if not (self.line or self.pause or self.sajdah):
            raise ValueError("an empty sign: leave the ref out of the set")


class SignSet(dict):
    """ref → Sign, with the name of the print or madhhab it follows."""

    def __init__(self, name: str, signs: dict | None = None):
        super().__init__(signs or {})
        self.name = name
        for ref, s in self.items():
            if not isinstance(s, Sign):
                raise TypeError(f"{name} {ref}: {s!r} is not a Sign")

    def moved(self, ref: str, to: str) -> "SignSet":
        """A copy with the sign of `ref` moved to `to` (another print's stop, for tests and comparisons)."""
        d = dict(self)
        d[to] = d.pop(ref)
        return SignSet(f"{self.name}, {ref} → {to}", d)


NONE = SignSet("none")


def of(word: Word) -> Sign | None:
    """The sign a decoded text carries at its end (a text that wrote it early, `Word.pause_back`, counts the same)."""
    if not (word.line or word.pause or word.sajdah):
        return None
    return Sign(word.line, word.pause, word.sajdah)


def bare(word: Word) -> Word:
    """The word with no boundary sign."""
    return Word(word)


def has_sign(word) -> bool:
    return any(getattr(word, k, None) for k in Word.BOUNDARY)


@lru_cache(maxsize=1)
def _spine() -> SignSet:
    from . import write as W
    from .decode import decode
    from .sources import words
    # (decode reads a boundary sign only from these code points: a word with none of them has no sign, and is not
    # decoded here; the base words decode the words a reading needs)
    marks = frozenset(W.PAUSE.values()) | {W.SAJDAH, W.SAJDAH_LINE}
    out = {}
    for slot, w in words().items():
        if marks.isdisjoint(w):
            continue
        s = of(decode(w))
        if s:
            out[slot] = s
    return SignSet("kfgqpc-hafs", out)


def spine() -> SignSet:
    """The spine's own set: KFGQPC's Madinah print for Ḥafṣ (its pause signs, sajdah signs and overlines), read off the
    spine's words."""
    return _spine()
