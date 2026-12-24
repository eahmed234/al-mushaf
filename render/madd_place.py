"""Where a madd's sign goes: for a word of a reading and one of its madd rules, the letter the maddah sits on. The rule of each
kind is stated, and applied, in engine/src/madd_place.rs; here Python asks it, for the tests and the tools.

A letter is given by its [start, end) code points in the text. `ALIFS`: the length of each reading name in alifs; `GRADED`: the
kinds whose length the sign shows; `SOUND`: the two rules of a letter's sound, which take a square under the letter.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from mushaf_model.api import madd as _ask

FORM = {1: None, 2: "A", 3: "B"}   # 1 alif no sign, 2 the maddah, 3 the ṭūl's
_RULE: dict[str, bool] = {}


@lru_cache(maxsize=1)
def _names() -> dict:
    return dict(zip(("ALIFS", "GRADED", "SOUND"), _ask("names")))


def __getattr__(name: str):
    if name in ("ALIFS", "GRADED", "SOUND"):
        return _names()[name]
    raise AttributeError(name)


@contextmanager
def without(part: str) -> Iterator[None]:
    """The rule with a part of it taken out (`Rule` in engine/src/madd_place.rs): `marked_hamzah`, `dagger_ya` or `text_places`.
    The broken input a test shows the checks to catch."""
    _RULE[part] = False
    try:
        yield
    finally:
        del _RULE[part]


@lru_cache(maxsize=1)
def badal_listed() -> frozenset:
    """The badal's listed words (data/statements/tags.yaml)."""
    return frozenset(_ask("badal_listed"))


def _letters(text: str) -> list[dict]:
    return _ask("letters", text=text)


def ranges(text: str) -> list[tuple[int, int]]:
    """The place of each letter of `text`, one that is a pause sign alone left out."""
    return [tuple(x["at"]) for x in _letters(text)]


def _hamzah(c: str) -> bool:
    """A hamzah letter: on the line, on a seat or a tatweel, or eased."""
    return _letters(c)[0]["hamzah"]


def _carries_alif(c: str) -> bool:
    """A hamzah letter that carries its alif: آ, أٓ."""
    return _letters(c)[0]["carries_alif"]


def madd_letter(cls: list[str], k: int) -> bool:
    return _letters("".join(cls))[k]["madd_letter"]


def candidates(text: str, cat: str, nxt: str | None, listed: bool = False, isqat: bool = False) -> list[int] | str:
    """The letters the rule's sign may sit on, in the detector's order; or why it has none. `listed`: the word is one of
    `badal_listed`. `isqat`: the madd at its end has a length of its own (`muttasil_isqat`)."""
    got, = _ask("candidates", text=text, cat=cat, nxt=nxt, listed=listed, isqat=isqat, rule=_RULE).values()
    return got


def place(text: str, cat: str, nxt: str | None, nth: int = 0, of: int = 1,
          listed: bool = False, isqat: bool = False) -> tuple[tuple[int, int] | None, str]:
    """The letter the `nth` of the word's `of` rules of `cat` puts its sign on, or None and why."""
    got = _ask("place", text=text, cat=cat, nxt=nxt, nth=nth, many=of, listed=listed, isqat=isqat, rule=_RULE)
    return (tuple(got["Ok"]), "") if "Ok" in got else (None, got["Err"])


def text_places(text: str, nxt: str | None, taken: set[int]) -> dict[str, list[int]]:
    """The letters whose maddah no rule of the word reads, by the length they take. `taken`: the letters the word's rules have."""
    return dict(zip(("madd_lazim", "munfasil"), _ask("text_places", text=text, nxt=nxt, taken=sorted(taken))))


def unread_maddahs(text: str, rows: list[dict]) -> list[tuple[int, int]]:
    """The letters of `text` with a maddah that no row of the word gives a length."""
    return [tuple(x) for x in _ask("unread_maddahs", text=text, rows=rows)]


def munfasil_of(pages: list[dict]) -> str | None:
    """The length of the munfaṣil a rāwī has on these pack pages where it is written with a maddah."""
    return _ask("munfasil_of", pages=pages)


def form(cat: str, wajh: str) -> str | None | bool:
    """"A", "B", None (qaṣr: no sign) or False (a reading name the decision gives no length for: left as the text has it)."""
    n = _ask("alifs", cat=cat, wajh=wajh)
    return FORM[n] if n else False


def page_items(pack: dict) -> list[tuple[str, str | None]]:
    """The word of each word item of a pack page (the default view's, then the variants of `var`), and the text of the word after it."""
    return [(slot, nxt) for slot, nxt in _ask("page_items", page=pack)]


def word_places(it: dict, nxt: str | None) -> list[dict]:
    """Every madd rule of a word item: its index among the word's own rules, its kind, wajh and letter (None: it has none)."""
    return _ask("word_places", item=it, nxt=nxt)


def page_side(pack: dict, munfasil: str | None = None) -> dict[str, dict[str, list]]:
    """A pack page's places as the madd data has them: slot → the word's text → its rows."""
    return _ask("page_side", page=pack, munfasil=munfasil, rule=_RULE)
