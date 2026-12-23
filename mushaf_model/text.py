"""Text helpers and mark constants the model reads a written word with.

    clusters(word)      one base character and the marks after it
    normalize(word)     the internal encoding of one word
    plain(word)         the word's letters only, hamzah forms as alif, ى as ي
    core(cluster)       a cluster without pause signs
    letters(word)       the word's clusters without pause signs, empty ones dropped: what the patterns read
    fold(s), skel(word) the letters a book word is matched by (tools.book.fold)
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

# the marks
MADDAH, SHADDA, SUKUN = "ٓ", "ّ", "ۡ"
FATHA, DAMMA, KASRA = "َ", "ُ", "ِ"
TANWIN = {"ً", "ٌ", "ٍ", "ࣰ", "ࣱ", "ࣲ", "ٖ", "ٗ", "ٞ"}  # incl. KFGQPC open tanwīn
VOWELS = {FATHA, DAMMA, KASRA} | TANWIN
DAGGER, IMALA, TASHIL = "ٰ", "ٜ", "۬"
HAMZA_ABOVE = "ٔ"
SMALL_WAW, SMALL_YEH = "ۥ", "ۦ"
PAUSE = set("ۖۗۘۙۚۛ۞۩")  # not U+06DC, the sign of sakt
TATWEEL = "ـ"


# --- clusters and encoding -------------------------------------------------------------------------------------------------

# Mark order inside one letter: KFGQPC writes shadda before the vowel (U+0651 U+064E), the reverse of Unicode's canonical
# order, so NFC/NFD can't be used; marks are sorted into these ranks, the source order kept within a rank.
_RANK = {SHADDA: 0}
for _c in "ًࣰٌࣱٍࣲَُِْۡ":
    _RANK[_c] = 1  # vowels, tanwīn (open tanwīn too), sukūn (both forms)
_RANK["ٓ"] = 2  # maddah


@lru_cache(maxsize=None)
def _is_mark(c: str) -> bool:
    return unicodedata.category(c) == "Mn"


def clusters(word: str) -> list[str]:
    """Split a word into letters: one base character plus the marks after it. Small wāw and yāʾ (U+06E5/U+06E6,
    category Lm) count as bases: they are written letters of ṣilah. A leading mark with no base forms its own cluster."""
    return list(_clusters(word))


@lru_cache(maxsize=200_000)
def _clusters(word: str) -> tuple[str, ...]:
    out: list[str] = []
    for c in word:
        if _is_mark(c) and out:
            out[-1] += c
        else:
            out.append(c)
    return tuple(out)


def _sort_marks(cl: str) -> str:
    base, marks = cl[0], cl[1:]
    if _is_mark(base):
        return cl
    return base + "".join(sorted(marks, key=lambda m: _RANK.get(m, 3)))


@lru_cache(maxsize=1 << 17)   # (a pure function of the text: the spine's 77,430 words have about 18,000 forms)
def normalize(word: str) -> str:
    """Internal encoding of one word: a precomposed alif with maddah (U+0622) as alif + maddah; a tatweel used as a
    stretch dropped (one that carries a mark kept); the marks inside a letter in one order (shadda, vowel / sukūn /
    tanwīn, maddah, the rest)."""
    w = word.replace("آ", "آ")
    kept = []
    for i, c in enumerate(w):
        if c == TATWEEL:
            nxt = w[i + 1] if i + 1 < len(w) else ""
            if not (nxt and _is_mark(nxt)):
                continue
        kept.append(c)
    return "".join(_sort_marks(cl) for cl in clusters("".join(kept)))


# --- letters and clusters -------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1 << 17)   # (pure: the base words and the rules ask it of the same few thousand texts)
def plain(w: str) -> str:
    """The word's letters only (hamzah forms as alif, alif maqṣūrah as yāʾ)."""
    w = re.sub("[ً-ٰٟۖ-ۭـ]", "", w)
    return re.sub("[أإآٱ]", "ا", w).replace("ى", "ي")


def core(cl: str) -> str:
    """A cluster without pause signs."""
    return "".join(c for c in cl if c not in PAUSE)


def letters(w: str) -> list[str]:
    """The word's clusters as the patterns read them: pause signs out, empty clusters dropped (a new list each call;
    the work is kept per text, `_letters`)."""
    return list(_letters(w))


@lru_cache(maxsize=1 << 17)
def _letters(w: str) -> tuple[str, ...]:
    return tuple(c for c in (core(c) for c in clusters(w)) if c)


# --- fold and skeleton ----------------------------------------------------------------------

_MARKS = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
_ALIF = str.maketrans("أإآٱى", "ااااي")


def fold(s: str) -> str:
    """Marks and tatweel out, أ إ آ ٱ as ا and ى as ي. (tools.book.fold)"""
    return _MARKS.sub("", s).translate(_ALIF)


def skel(w: str) -> str:
    """Letters for matching a book word with a Ḥafṣ word: no marks, alifs, hamzah or tatweel."""
    w = fold(w).replace("ى", "ي")
    w = re.sub("[أإؤئآ]", "ء", w)  # one hamzah, any seat
    return re.sub("[^ء-ي]|[اـ]", "", w)
