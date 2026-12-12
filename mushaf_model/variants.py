"""Variants (docs/usul-model.md §5.2): the farsh as segments. For every place in data/farsh_text, each reading group's
text decoded once, by the spine's decoder, into the segments a base word has (base.py): the same tags, the three
spike families' ḍabṭ un-applied (no madd sign but on a hamzah, no ṣilah letter after a pronoun hāʾ, a yāʾ al-iḍāfah
neutral), no boundary sign (those are a sign set's, signs.py) and no kept mark order. A variant replaces the base
word's segments for the rāwī ids of its group; the rules then run on it unchanged.

    variants()             slot → [Variant], every group of every place (the base group, Ḥafṣ's, included)
    problems()             the texts that cannot be loaded without a guess (`Problem`), for data/farsh_edits
    lookup(slot, group)    the Variant of one data/farsh_text group (as Mushaf.prepare hands it over)
    for_rawi(rawi, slot)   the rāwī's variants at the slot ([] where he reads Ḥafṣ's word)

Loading a text (`make`):

  1. decode it (decode.decode); a code point not in the inventory or a cluster the decoder refuses is a Problem;
  2. take the boundary sign off (a farsh text that carries one carries the spine's, or none);
  3. drop a kept mark order (`Seg.order`: the text wrote a cluster's marks in another order) — but only where the
     writer's order decodes back to the same segments. Where it would not, or where a vowel sits on an attached small
     letter (the decoder gives the marks after a small alif to it; the spine never has a vowel there), the decoder read
     something the text probably did not mean, and the place is a Problem: listed, not guessed;
  4. write it back in the writer's order and build the base word from that text (base.make), so the tags and the
     un-applied ḍabṭ are exactly a base word's.

The groups come from data/farsh_text as it is; this module never edits it or data/farsh_edits.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from . import sources
from .decode import Undecodable, decode
from .segments import Word, check_word
from .signs import bare, has_sign
from .write import write


class VariantError(ValueError):
    """A farsh text that cannot be a variant without a guess."""

    def __init__(self, kind: str, slot: str, text: str, detail: str, readers=()):
        self.kind, self.slot, self.text, self.detail, self.readers = kind, slot, text, detail, tuple(readers)
        super().__init__(f"{slot} {kind}: {detail} ({' '.join(codepoints(text))})")


def codepoints(text: str) -> list[str]:
    return [f"U+{ord(c):04X}" for c in text]


@dataclass(frozen=True)
class Variant:
    slot: str
    key: str                 # the group's key (`group_key`): its text, and its feature
    readers: frozenset
    khulf: frozenset
    base: bool               # the group that holds Ḥafṣ
    text: str                # as data/farsh_text stores it
    word: Word               # the segments (never changed: rules get `segments()`)
    normalised: bool         # the text's marks were in another order than the writer's
    lexical: bool = False    # the group differs from another of its place only in a mark the three families own: the
                             # text keeps that mark as typed, and the rules are not given it (see `LEXICAL_OFF`)

    def segments(self) -> Word:
        """A fresh copy for a passage (rules change the words they run on)."""
        return self.word.copy()


@dataclass(frozen=True)
class Problem:
    """A text the loader will not guess at: where, who, what, and the code points."""
    slot: str
    readers: tuple
    text: str
    kind: str                # undecodable | small_vowel | tashil_after_alif | order_changes_reading | unknown_rawi
    detail: str

    @property
    def codepoints(self) -> list[str]:
        return codepoints(self.text)


def normalise(slot: str, text: str) -> tuple[Word, bool]:
    """The text's segments, bare and in the writer's mark order, and whether an order was dropped. Raises VariantError
    where that would change what the decoder reads."""
    try:
        w = bare(decode(text))
    except Undecodable as e:
        raise VariantError("undecodable", slot, text, str(e)) from None
    for j, s in enumerate(w):
        if s.attached and (s.vowel or s.shadda or s.sukun or s.tanwin):
            raise VariantError("small_vowel", slot, text,
                               f"a vowel or shadda written after the attached small {s.small} (segment {j}): the decoder "
                               f"gives it to the small letter, the spine never has one there")
    for j, s in enumerate(w):
        if s.small == "alif" and s.tashil and j and w[j - 1].rasm == "ا" and w[j - 1].vowel is None \
                and w[j - 1].hamzah is None and not w[j - 1].wasl:
            raise VariantError("tashil_after_alif", slot, text,
                               f"the tas-hīl dot is on the small alif after a bare alif (segment {j}): the decoder reads "
                               f"the alif as a madd letter and the small alif as the hamzah; whether the alif is the "
                               f"hamzah's seat is not the loader's to guess")
    ordered = any(s.order for s in w)
    w = Word([s.but(order=None) if s.order else s for s in w])
    again = decode(write(w))
    if list(again) != list(w):
        raise VariantError("order_changes_reading", slot, text,
                           f"in the writer's order the text reads {write(w)!r} ({' '.join(codepoints(write(w)))}), which "
                           f"decodes to other segments")
    return w, ordered


# tags that hand a letter to a rule of the three families: a lexical variant's letters do not carry them
LEXICAL_OFF = frozenset({"pronoun_ha", "silah_listed", "mim_jam", "ya_idafa", "ya_absent", "madd_harfi"})


def _silah_mim(w: Word) -> Word:
    """A ṣilah of the mīm al-jamʿ the text writes (تَسۡقِيكُمُۥ: the spine never has one, Ḥafṣ reads none) taken off, as
    base.make takes off the ṣilah of a hāʾ: the mīm is left with no vowel, which is what the rule reads."""
    if len(w) >= 3 and w[-1].small == "waw" and not w[-1].tatweel and w[-1].vowel is None:
        m, p = w[-2], w[-3]
        pron = (p.rasm in ("ك", "ت") and p.vowel == "u") or (p.rasm == "ه" and p.vowel in ("u", "i"))
        if m.rasm == "م" and m.vowel == "u" and m.tanwin is None and not m.shadda and pron:
            return Word(list(w[:-2]) + [m.but(vowel=None)])
    return w


def make(slot: str, text: str) -> tuple[Word, bool]:
    """The variant's segments for a text at a slot: normalised, its ṣilah of the mīm taken off, then built as a base
    word is (base.make). A madd sign on a letter no madd rule finds (a līn letter before a doubled letter: هَٰتَيٓنِّ) is
    not un-applied, since no rule would write it back."""
    from .base import make as base_make
    from .rules import madd_letter
    w, ordered = normalise(slot, text)
    made = base_make(slot, write(_silah_mim(w)))
    for j in range(min(len(w), len(made))):
        if w[j].madd and not made[j].madd and made[j].hamzah is None and "madd_harfi" not in made[j].tags \
                and not madd_letter(made, j) and made[j].rasm == w[j].rasm and made[j].small == w[j].small:
            made[j] = made[j].but(madd=True)
    return made, ordered


def lexical(slot: str, text: str) -> Word:
    """The text as typed (normalised, bare), with a base word's tags but those of `LEXICAL_OFF`: for a group that
    differs from another of its place only in what the three families own (اقتده 6:90 with and without the ṣilah;
    اثنا 9:36 with and without the madd), where un-applying would merge the two readings."""
    from .base import make as base_make
    w, _ = normalise(slot, text)
    made = base_make(slot, write(w))
    return Word([s.but(tags=(made[j].tags if j < len(made) and made[j].rasm == s.rasm and made[j].small == s.small
                             else frozenset()) - LEXICAL_OFF) for j, s in enumerate(w)])


def check(v: Variant) -> None:
    """Raise ValueError on a variant no load could give: an unknown rāwī, a boundary sign, a kept order, an impossible
    segment."""
    bad = sorted(set(v.readers) - set(sources.RUWAT))
    if bad:
        raise VariantError("unknown_rawi", v.slot, v.text, f"unknown rāwī {bad}", v.readers)
    if not v.khulf <= v.readers:
        raise ValueError(f"{v.slot}: khulf {sorted(v.khulf - v.readers)} not among the readers")
    if has_sign(v.word):
        raise ValueError(f"{v.slot}: a variant carries no boundary sign (it is the sign set's)")
    if any(s.order for s in v.word):
        raise ValueError(f"{v.slot}: a variant keeps no mark order")
    check_word(v.word)


def group_key(g: dict) -> str:
    """The text, and the feature where there is one (`text +name@at`): what tells one group's reading from another's, the
    key of the API's farsh choice. (mushaf_data.farsh_features.group_key)"""
    f = g.get("feature")
    return g["text"] if not f else f"{g['text']} +{f['name']}@{f['at']}"


def from_group(slot: str, g: dict) -> Variant:
    """One data/farsh_text group as a Variant. Raises VariantError."""
    text = g.get("text")
    if not text:
        raise VariantError("undecodable", slot, "", "a group with no text")
    readers = frozenset(g.get("readers") or ())
    try:
        word, ordered = make(slot, text)
    except VariantError as e:
        e.readers = tuple(sorted(readers))
        raise
    v = Variant(slot, group_key(g), readers, frozenset(g.get("khulf") or ()), bool(g.get("base")), text, word, ordered)
    check(v)
    return v


@lru_cache(maxsize=1)
def _load() -> tuple[dict, list]:
    out: dict[str, list[Variant]] = {}
    probs: list[Problem] = []
    for slot in sources.farsh_texts():
        vs, ps = _slot(slot)
        probs += ps
        out[slot] = vs
    return out, probs


@lru_cache(maxsize=None)
def _slot(slot: str) -> tuple[list, list]:
    """One place's (variants, problems), loaded on first use (a read needs only its span's places; `_load` gathers
    every place from here, so both give the same Variant objects)."""
    probs: list[Problem] = []
    vs = []
    for g in sources.farsh_texts()[slot].get("groups") or []:
        try:
            vs.append(from_group(slot, g))
        except VariantError as x:
            probs.append(Problem(slot, tuple(sorted(g.get("readers") or ())), x.text, x.kind, x.detail))
    return _lexical(slot, vs), probs


def _of_slot(slot: str) -> list:
    """variants().get(slot, []) without loading every place."""
    return _slot(slot)[0] if slot in sources.farsh_texts() else []


def _bare_segs(w: Word) -> list:
    return [s.but(tags=frozenset()) for s in w]


def _lexical(slot: str, vs: list[Variant]) -> list[Variant]:
    """Groups of one place whose un-applied segments coincide although their texts differ become lexical."""
    clash = {v.key for v in vs for u in vs if u.key != v.key and u.text != v.text
             and _bare_segs(u.word) == _bare_segs(v.word)}
    out = []
    for v in vs:
        if v.key in clash:
            v = Variant(v.slot, v.key, v.readers, v.khulf, v.base, v.text, lexical(slot, v.text), v.normalised, True)
            check(v)
        out.append(v)
    return out


def variants() -> dict[str, list[Variant]]:
    return _load()[0]


def problems() -> list[Problem]:
    return list(_load()[1])


def lookup(slot: str, group: dict) -> Variant | None:
    """The Variant of a data/farsh_text group (None: the group is a Problem)."""
    k = group_key(group)
    return next((v for v in _of_slot(slot) if v.key == k), None)


def for_rawi(rawi: str, slot: str) -> list[Variant]:
    """The rāwī's variants at the slot, base group included where he is in it alongside another (khulf)."""
    vs = [v for v in _of_slot(slot) if rawi in v.readers]
    return [] if all(v.base for v in vs) else vs


def compare_to_base(v: Variant) -> str:
    """How the variant differs from Ḥafṣ's base word: `same` (only in what the three families own, now un-applied),
    `letters` (a rasm letter, hamzah or small letter), `vowels` (vowel, tanwīn, shadda, sukūn; letters equal) or
    `dabt` (anything else: a silent letter's zero, imālah, tas-hīl, …), `feature` (the same segments: an ishmām or
    ikhtilās the letters cannot show, data/farsh_text's `feature`)."""
    from .base import base
    b = base(v.slot)
    a = v.word

    def letters(w):
        return [(s.rasm, s.hamzah is not None, s.wasl, s.small, s.tatweel) for s in w]

    def vowels(w):
        return [(s.vowel, s.tanwin, s.shadda, s.sukun) for s in w]

    if letters(a) != letters(b):
        return "letters"
    if vowels(a) != vowels(b):
        return "vowels"
    strip = [s.but(tags=frozenset()) for s in a], [s.but(tags=frozenset()) for s in b]
    if strip[0] != strip[1]:
        return "dabt"
    return "feature" if v.key != v.text else "same"
