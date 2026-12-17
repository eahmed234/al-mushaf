"""The segment of the uṣūl model (docs/usul-model.md §5.1): one written letter of a word, with the rasm letter it
stands on, the sound it carries and the ḍabṭ a reading has applied to it.

A word is a list of `Seg` (a `Word`, which also holds the pause and sajdah signs of the boundary after it). `decode.decode` makes it from text, `write.write` makes text from it; nothing else knows
which code point draws which state. The inventory below is what the Ḥafṣ spine and the twenty ruwāt's default
readings (`Mushaf.read`) actually contain, found by surveying them (2026-12-07), not a list of every mark Unicode
has: an unknown code point is an error (`decode.Unknown`).

Kinds of segment (`Seg.kind`):

  letter   a rasm letter (ب … ي, ة, ى, ا), alif al-waṣl (`wasl`), or a hamzah: on a seat (أ إ ؤ ئ, يٕ وٕ), on the line
           (ء), or on a kashida (ـٔ). A hamzah with tas-hīl is still a hamzah; the writer leaves its head off.
  small    a letter that is not in the rasm: `small` is "alif" (the small alif U+0670), "waw" / "ya" (U+06E5 / U+06E6,
           the small wāw and yāʾ of ṣilah and of missing madd letters), "high_ya" (U+06E7), "high_nun" (U+06E8),
           "high_waw" (U+08F3: over a hamzah's kept seat, `small_on_seat`, in stop forms and waṣl). alif, high_ya, high_nun
           and high_waw are drawn inside the cluster before them (`attached`), or on a kashida of their own.

The fields are the state; `write.write` decides the glyphs. Where one state has two glyphs in the texts, the
less common one is named in `alt` (see `ALTS`). Where the texts write a cluster's marks in an order the writer
would not, `order` keeps the permutation (see decode.py); both are counted by checks so they stay rare.
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields, replace

VOWELS = ("a", "u", "i")
TANWIN = ("closed", "open", "iqlab")     # closed: iẓhār (ًٌٍ); open: the staggered sign of idghām / ikhfāʾ (ٖٗٞ); iqlab: vowel + small mīm
SILENT = ("always", "wasl")              # always: the round zero (U+0652) on a letter never read; wasl: the oblong zero (U+06E0), read at a stop only
HAMZAH = ("above", "below", "line")
SMALL = ("alif", "waw", "ya", "high_ya", "high_nun", "high_waw")
PAUSE = ("sala", "qala", "lazim", "jaiz", "muanaqah")   # ۖ ۗ ۘ ۚ ۛ  (the stop signs after a word: `Word.pause`)
ALTS = ("imala_lozenge",   # imālah drawn U+06EA (the spine's مَجۡر۪ىٰهَا, Warsh's يَٰبُشۡرٰ۪يَ) instead of the dot U+065C
        "iqlab_low",       # the small mīm of iqlāb below (U+06ED) where the vowel would put it above, or above where it would be below
        "dot_below",       # the tas-hīl dot of a kasr hamzah on an alif seat drawn below the alif (U+065C), in stop forms only
        )
SEATS = frozenset("اويى")  # rasm letters a hamzah stands on

ATTACHED = ("alif", "high_ya", "high_nun", "high_waw")   # small letters drawn inside the cluster before them

# rasm letters: the base characters that are a letter of the skeleton (hamzah forms are decoded to seat + hamzah)
LETTERS = frozenset("ابتثجحخدذرزسشصضطظعغفقكلمنهويةى")


@dataclass(frozen=True)
class Seg:
    rasm: str | None = None        # the rasm letter (seat of a hamzah included); None: ء, a kashida, or a small letter
    hamzah: str | None = None      # HAMZAH: the hamzah this segment is, and where its head goes
    wasl: bool = False             # alif al-waṣl (ٱ)
    small: str | None = None       # SMALL: a letter not in the rasm
    tatweel: bool = False          # drawn on a kashida of its own (ـٔ, ـۧ, ـٰ); otherwise a small alif/high yāʾ/high nūn is attached
    shadda: bool = False
    vowel: str | None = None       # VOWELS
    tanwin: str | None = None      # TANWIN (with `vowel`)
    sukun: bool = False            # the written sukūn (U+06E1); a sākin with no sign (madd letter, idghām, ikhfāʾ) has none
    iqlab: bool = False            # nūn sākin turned to mīm (small mīm U+06E2 on a bare nūn)
    silent: str | None = None      # SILENT
    madd: bool = False             # the madd sign (U+0653)
    imala: bool = False            # imālah (on a fatḥah the writer draws the dot instead of the fatḥah)
    tashil: bool = False           # tas-hīl of this hamzah (the dot U+06EC; the head is not written)
    ishmam: bool = False           # ishmām / ikhtilās drawn with the same dot (only تَأۡمَ۬نَّا 12:11 in the texts)
    sakt: bool = False             # sakt after this letter (small sīn U+06DC, not on a ṣād)
    sin: bool = False              # a ṣād that may be read as sīn (small sīn U+06DC on a ṣād that has no madd sign)
    alt: frozenset = field(default_factory=frozenset)   # ALTS
    order: tuple | None = None     # the written order of this cluster's marks where it is not the writer's (index permutation)
    tags: frozenset = field(default_factory=frozenset)   # facts about the letter that rules read (base.TAGS); never written

    @property
    def kind(self) -> str:
        return "small" if self.small else "letter"

    @property
    def attached(self) -> bool:
        """Drawn inside the cluster before it (a small alif, high yāʾ or high nūn not on a kashida)."""
        return self.small in ATTACHED and not self.tatweel

    def but(self, **kw) -> "Seg":
        """A copy with these fields changed (the segment is immutable). As dataclasses.replace, without its per-call
        field walk: the copy's own cache (`wk`) is kept where only the tags change, which the writer does not read."""
        for k in kw:
            if k not in _FIELDS:
                raise TypeError(f"Seg has no field {k!r}")
        new = object.__new__(Seg)
        d = new.__dict__
        d.update(self.__dict__)
        d.update(kw)
        if "_wk" in d and (len(kw) != 1 or "tags" not in kw):
            del d["_wk"]
        d.pop("_sid", None)    # (rules._seg_id)
        d.pop("_bare", None)   # (records._tag_words)
        return new

    @property
    def wk(self) -> tuple:
        """The fields the writer and `check` read (all but `tags`), as a tuple: a key for their caches, kept on the
        segment (it is immutable)."""
        d = self.__dict__
        k = d.get("_wk")
        if k is None:
            k = d["_wk"] = tuple(d[f] for f in _WRITTEN)
        return k

    def __getstate__(self):
        return {k: v for k, v in self.__dict__.items() if k not in ("_wk", "_sid", "_bare")}

    def __repr__(self) -> str:
        d = {f.name: getattr(self, f.name) for f in fields(self)}
        kept = {k: v for k, v in d.items() if v not in (None, False, frozenset())}
        return "Seg(" + ", ".join(f"{k}={v!r}" for k, v in kept.items()) + ")"


_FIELDS = frozenset(f.name for f in fields(Seg))
_WRITTEN = tuple(f.name for f in fields(Seg) if f.name != "tags")


class Word(list):
    """A word: its segments, and what stands at the boundary after it. The overline of a sajdah word (`line`, U+06E4 in
    the KFGQPC encoding), the pause sign (`pause`, one of PAUSE) and the sajdah sign (`sajdah`) belong to the boundary,
    not to a letter: the writer puts them after the last segment, in that order.
    `pause_back` keeps a text that wrote the pause sign before something else (as in فِيهِۖۦ: Ibn Kathīr's
    ṣilah letter after the sign; farsh texts with the sign before a tanwīn): how many code points follow it; None is the
    writer's place, the end. `line_back` is the same for the overline (counted without the pause sign). Like `Seg.order`,
    it exists only so such a text comes back; checks count it."""

    BOUNDARY = ("line", "pause", "sajdah", "line_back", "pause_back")

    def __init__(self, segs=(), pause: str | None = None, sajdah: bool = False, pause_back: int | None = None,
                 line: bool = False, line_back: int | None = None):
        super().__init__(segs)
        self.pause, self.sajdah, self.pause_back, self.line, self.line_back = pause, sajdah, pause_back, line, line_back

    def copy(self) -> "Word":
        return Word(self, self.pause, self.sajdah, self.pause_back, self.line, self.line_back)

    def but(self, segs) -> "Word":
        """Other segments, the same boundary (a kept `pause_back` or `line_back` is dropped: the writer's place)."""
        return Word(segs, self.pause, self.sajdah, line=self.line)

    def __eq__(self, other):
        if isinstance(other, Word):
            return list.__eq__(self, other) and all(getattr(self, k) == getattr(other, k) for k in self.BOUNDARY)
        return list.__eq__(self, other) and not any(getattr(self, k) for k in self.BOUNDARY)

    __hash__ = None

    def __repr__(self) -> str:
        extra = "".join(f", {k}={getattr(self, k)!r}" for k in self.BOUNDARY if getattr(self, k))
        return f"Word({list.__repr__(self)}{extra})"


def check_word(w) -> None:
    """Raise ValueError on a word boundary no text could have."""
    for s in w:
        check(s)
    pause = getattr(w, "pause", None)
    if pause is not None and pause not in PAUSE:
        raise ValueError(f"pause {pause!r}")
    at = getattr(w, "pause_back", None)
    if at is not None and not (pause and at > 0):
        raise ValueError(f"pause_back {at} without a pause sign, or not after one")
    lb = getattr(w, "line_back", None)
    if lb is not None and not (getattr(w, "line", False) and lb > 0):
        raise ValueError(f"line_back {lb} without the overline, or not after it")


_CHECKED: set = set()   # Seg.wk of the segments `check` passed (it reads no tag)


def check(s: Seg) -> None:
    """Raise ValueError on a segment no text could have (the writer's precondition)."""
    k = s.wk
    if k in _CHECKED:
        return
    _check(s)
    if len(_CHECKED) > 500_000:
        _CHECKED.clear()
    _CHECKED.add(k)


def _check(s: Seg) -> None:
    if s.vowel is not None and s.vowel not in VOWELS:
        raise ValueError(f"vowel {s.vowel!r}")
    if s.tanwin is not None and (s.tanwin not in TANWIN or s.vowel is None):
        raise ValueError(f"tanwin {s.tanwin!r} needs a vowel")
    if s.silent is not None and s.silent not in SILENT:
        raise ValueError(f"silent {s.silent!r}")
    if s.hamzah is not None and s.hamzah not in HAMZAH:
        raise ValueError(f"hamzah {s.hamzah!r}")
    if s.small is not None and s.small not in SMALL:
        raise ValueError(f"small {s.small!r}")
    if not s.alt <= set(ALTS):
        raise ValueError(f"alt {set(s.alt) - set(ALTS)}")
    if s.small and s.rasm:
        raise ValueError("a small letter has no rasm letter")
    if s.small and s.hamzah and not (s.small == "alif" and s.tashil):
        raise ValueError("the only small letter that is a hamzah is a small alif with tas-hīl (أَرَٰ۬يۡتَ)")
    if s.rasm is not None and s.rasm not in LETTERS:
        raise ValueError(f"rasm {s.rasm!r}")
    if s.hamzah in ("above", "below") and not (s.rasm in SEATS or s.tatweel or s.small == "alif"):
        raise ValueError("a hamzah above or below needs a seat")
    if s.hamzah == "line" and (s.rasm or s.tatweel):
        raise ValueError("a hamzah on the line has no seat")
    if not s.small and not s.rasm and not s.hamzah and not s.tatweel:
        raise ValueError("a letter segment needs a rasm letter, a hamzah or a kashida")
    if s.wasl and s.rasm != "ا":
        raise ValueError("waṣl is an alif's")
    if "dot_below" in s.alt and not (s.tashil and s.rasm == "ا" and s.hamzah == "below" and not s.tatweel):
        raise ValueError("the dot below is a kasr hamzah's tas-hīl on an alif seat")
    if s.iqlab and s.vowel:
        raise ValueError("iqlāb of a voweled letter is tanwin='iqlab'")


# --- a hamzah's seat kept at the stop ----------------------------------------------------------------------------

SMALL_ON_SEAT = {"ا": "alif", "و": "high_waw", "ي": "high_ya"}   # the small letter drawn over a kept seat


def small_on_seat(seat: str, letter: str, vowel: str | None = None) -> list[Seg]:
    """A hamzah read as `letter` (ا و ي) where the rasm writes it on `seat` (ا و ي): the seat letter kept, so that no
    rasm letter is added, dropped or replaced (docs/decisions.md, "Stop forms keep the rasm"). The seat itself where it
    is that letter; else the seat bare (a yāʾ without its dots, ى) with the small letter over it (U+0670, U+08F3,
    U+06E7), the vowel on the seat."""
    if seat == letter:
        return [Seg(rasm=letter, vowel=vowel)]
    return [Seg(rasm="ى" if seat == "ي" else seat, vowel=vowel), Seg(small=SMALL_ON_SEAT[letter])]
