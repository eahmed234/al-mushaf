"""Where a madd's sign goes: for a word of a reading and one of its madd rules, the letter (cluster) the maddah sits on.

A rendering aid on top of the page view (ruled 2026-12-04: the page shows the madd length read by the sign, not by bars).
It reads nothing the engine decides: the rule's category and wajh come from the view; this module only says which
letter of the reading's text carries the sign. Each kind has one stated rule, on the reading's own text (the view's
`text`, else `hafs`), split into letters by the engine's `clusters`:

A **madd letter** (`madd_letter`; "after" skips an alif written and not read, U+0652 / U+06DF): an alif with no mark but a maddah after a letter with fatḥah or the imālah sign (U+065C); a wāw with no vowel or sukūn after ḍammah; a yāʾ or alif maqṣūrah with no vowel or sukūn after kasrah; a letter
carrying a dagger alif (the sign sits on that letter); a small wāw or yāʾ (the ṣilah's). A hamzah carrying its alif in
one letter (آ, أٓ) counts as hamzah and madd letter at once.

- **muttaṣil**: the first madd letter of the word immediately followed by a hamzah (ء أ إ ؤ ئ آ, a hamzah on a
  tatweel, or one eased, its seat carrying the tas-hīl dot; also a tatweel, a yāʾ or an alif maqṣūrah carrying the hamzah
  mark itself, above U+0654 or below U+0655: `_hamzah_after_madd`), not the vocative's or tanbīh's alif (munfaṣil,
  `_vocative`). None where the reading has no hamzah left in the word (dropped: counted apart).
- **the madd before a changed hamzah** (wafi 94-95): before one eased, the muttaṣil's rule (its length has a key
  of its own, `muttasil_tashil`); the madd letter left before one dropped at the word's end (`muttasil_isqat`), the munfaṣil's. Its `as_munfasil` has no length
  here: the munfaṣil's rule of the word gives it.
- **munfaṣil**, at the word's end: the last letter if it is a madd letter; else, if the last letter is an alif with no
  mark but one saying it is not read (U+0652 or U+06DF: the alif after the plural's wāw), the letter before it. Inside a word:
  the letter `_inner_munfasil` names (the vocative yāʾ, the hāʾ of tanbīh) once a maddah is put
  on it to ask (`_vocative`: a qaṣr reading has none). A word with two munfaṣil
  rules has the end one first (the detector's order); a word's end counts only before a word opening with a hamzah. Where the word's own
  hamzah is dropped and its madd keeps the muttaṣil's length (`muttasil_isqat`: هَٰٓؤُلَآ إِن 2:31:12, Abū ʿAmr), the end is that rule's.
- **ṣilat al-mīm before a hamzah** (`silah_mim_hamza`): the small wāw or yāʾ after the plural mīm, the word's last letter
  (none when the reading has sukūn: no madd).
- **lāzim, moved by a ḥarakah** (`madd_lazim_haraka`: the opening letters' mīm before the name Allāh or a naql, usul.py): the word's last letter (the mīm).
- **the ʿayn of the openings, and the līn before a doubled nūn** (`madd_lazim_lin`): the ʿayn with its maddah, else the wāw or yāʾ
  after a fatḥah, with sukūn or the maddah, before the shaddah (Ibn Kathīr's 28:27:8 and 41:29:6, written with the maddah).
- **badal** (`_badal`): the madd letter after a hamzah, kept or changed (by naql, tas-hīl or ibdāl; wafi 75), one per
  word, as the engine's `rules.find_badal` finds its site: the first such alif, else the first such wāw or yāʾ. A letter
  is after a hamzah where the letter before is a hamzah (`_hamzah_after_madd`; not the eased hamzah's own seat), a small
  wāw or yāʾ carrying a vowel (the hamzah made a letter), or the alif a naql left without its hamzah (`_seat`); or, after
  the article's lām carrying the naql's fatḥah, the alif itself (ٱلَاخِرَةِ). A letter carrying hamzah and madd at once
  is its own place: آ، أٓ، a hamzah carrying a dagger alif or the small yāʾ (ـِٔۧ), the naql's alif or lām carrying a
  dagger alif (اٰمَنَ، ٱلَٰنَ). Not a madd letter before a sākin or a doubled letter (the lāzim's), nor one ending its
  word before a hamzah (the munfaṣil's). The listed words (`badal_listed`, data/statements/tags.yaml: الآن، آلآن) take
  the letter after their first hamzah as it stands, as the engine tags it; آلآن (10:51, 10:91) its second alif, the lām's,
  the first being no badal but the istifhām's madd (wafi 77). Where the reading has no hamzah letter left
  (naql), counted apart ("naql"). Held to the engine's own sites by tests/test_madd_place.py.
- **ʿāriḍ** (`madd_arid`, at a stop): the letter before the last if it is a madd letter (the detector's condition).
- **līn before a hamzah** (`lin_hamz`): the first wāw or yāʾ with sukūn after fatḥah, before a hamzah letter; an alif
  written and not read between the fatḥah and the letter is passed over (لِشَاْيۡءٍ 18:23, يَاْيۡـَٔسُ 12:87). No row where the reading
  has no hamzah left and the rule says qaṣr (Abū Jaʿfar's كَهَيَّةِ, 3:49:16 and 5:110:31).

Two lengths no rule of the word names (`text_places`), read off the maddah the text carries; their rows have no rule (`i` null):

- **lāzim** (`madd_lazim`, ishbāʿ for all: wafi 73, 80): a madd letter with a maddah before a sākin or a doubled letter of its word;
  the letters of the openings (a maddah on a letter that is no madd letter; the ʿayn has its own rule). So too the second hamzah
  made a madd letter, in one word (wafi 84), after the article's hamzah (wafi 87) or across two words (wafi 93-94), and there also
  before a letter vowelled for a cause that is not its own (آلآن with ishbāʿ, 24:33:33, 33:32:7, 33:50:34, 15:61:3, 54:41:3). And a
  maddah that ends its word before a letter that is no hamzah: the next word begins with a doubled or a sākin letter, al-Bazzī's
  tāʾ (وَلَآ تَّيَمَّمُواْ, wafi 226), Abū Jaʿfar's at 37:25 (idah 348) and his ʿayn at 9:36 (budur 135); or the word ends in his sākin yāʾ (39:56).
- **munfaṣil**, the rāwī's own length of it that has a maddah (`munfasil_of`): the ṣilah of the plural mīm (budur 20), whose value
  `silah` names no length, and a ṣilah or a yāʾ ending its word before a hamzah where the reading carries no munfaṣil rule (27:28:4,
  17:62:8). Where he may read it with qaṣr too (Qālūn), the text then has no maddah there, and no row is made.

`unread_maddahs` names a maddah of a text that none of these reads: the check that a sign never stands for a length nobody gave.

Two rules of a letter's sound (`SOUND`), which are no madd, take a sign under their letter (the reader's squares):

- **rāʾ** (`tarqiq_ra`): the word's last rāʾ with a fatḥah or a ḍammah, tanwīn or not; the word's only rāʾ where none has
  (firq 26:63, a stop). A rāʾ with a kasrah is read thin by all (wafi 164) and has no rule.
- **lām** (`taghliz_lam`): the first lām with a fatḥah, tanwīn or not, after a ṣād, a ṭāʾ or a ẓāʾ, an alif between them
  passed over. The lām of the Name has no square, heavy or light, as nowhere on the page: al-Sūsī's three (2:55:9, 9:94:18,
  9:105:4) have no row. Both are held to the engine's own letters by tests/test_madd_place.py.

`place` returns the [start, end) code-point range of that letter in the text, or None with the reason.

Lengths (`ALIFS`): the reading names the decision of 2026-11-25 gives a number for, docs/decisions.md «Madd lengths are
three»: qaṣr 1, tawassuṭ 2, ṭūl 3 alifs; and «Ishbāʿ is ṭūl» (ruled 2026-12-04): `ishba` 3. No other name is mapped
(the ṣilah's own `silah`): those places are left as the text has them. Form: 1 alif none, 2 form A (the maddah), 3 form B.

  python3 -m render.madd_place [--out build/madd]    the check over every pack (twenty ruwāt) and the side files
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from mushaf_core.text import (DAGGER, DAMMA, FATHA, HAMZA_ABOVE, IMALA, KASRA, MADDAH, SHADDA, SMALL_WAW, SMALL_YEH, SUKUN, TASHIL,
                              VOWELS, clusters, core as _core)

ROOT = Path(__file__).resolve().parents[1]

# docs/decisions.md, «Madd lengths are three» (2026-11-25): qaṣr 1, tawassuṭ 2, ṭūl 3 alifs
ALIFS = {"qasr": 1, "tawassut": 2, "tul": 3,
         # «Ishbāʿ is ṭūl» (ruled 2026-12-04; docs/decisions.md under «Madd lengths are three»): one length, 3 alifs
         "ishba": 3}
FORM = {1: None, 2: "A", 3: "B"}
# the madd keys whose length the sign shows (their wujuh are lengths)
GRADED = ("badal", "munfasil", "muttasil", "muttasil_isqat", "madd_arid", "lin_hamz", "madd_lazim_haraka", "madd_lazim_lin", "madd_lazim")
# the rules of a letter's sound, not of a madd: the lām with taghlīẓ and the rāʾ with tarqīq take a square under the letter
SOUND = ("tarqiq_ra", "taghliz_lam")
KINDS = GRADED + ("silah_mim_hamza",) + SOUND
# kinds whose reading's text already carries a maddah at the place (the check)
TEXT_MADDAH = ("muttasil", "munfasil", "madd_lazim_haraka", "silah_mim_hamza")

HAMZAH = "ءأإؤئآ"
HAMZA_BELOW = "\u0655"   # (mushaf_core.text has the one above, U+0654)
SUKUNS = {SUKUN, "ْ"}
SILENT = "۟"  # small high rounded zero: a letter written, not read
HIGH_YEH = "\u06e7"   # small high yāʾ (the madd letter written over a tatweel or a hamzah's seat)


def _hamzah(c: str) -> bool:
    """A hamzah letter: on the line, on a seat or a tatweel, or eased (the tas-hīl dot U+06EC on its seat)."""
    return c[0] in HAMZAH or (c[0] == "\u0640" and HAMZA_ABOVE in c) or TASHIL in c


def _hamzah_after_madd(c: str) -> bool:
    """A hamzah letter as the muttaṣil sees it after its madd letter: `_hamzah`'s, or a tatweel, a yāʾ or an alif maqṣūrah
    carrying the hamzah mark itself, above (U+0654) or below (U+0655): the print's hamzah on the yāʾ seat (Warsh's 10:15:24
    and six more places, and every rāwī's 6 or 7 of them). The naql test keeps `_hamzah`."""
    return _hamzah(c) or (c[0] in "\u0640\u064a\u0649" and (HAMZA_ABOVE in c or HAMZA_BELOW in c))


def _inner_munfasil(cls: list[str]) -> int | None:
    """The index of a yāʾ of the vocative or a hāʾ of tanbīh at a word's start (after a wāw or fāʾ), its dagger alif with a
    maddah, before a hamzah (يَٰٓأَيُّهَا، يَٰٓـَٔادَمُ، هَٰٓؤُلَآءِ، هَٰٓأَنتُمۡ), else None."""
    k = 1 if len(cls) > 2 and cls[0][0] in "\u0648\u0641\u0623" and len(cls[0]) == 2 else 0  # (wa-, fa-, the interrogative a-: أَهَٰٓؤُلَآءِ)
    if len(cls) < k + 2:
        return None
    c, n = cls[k], cls[k + 1]
    if c[0] in "\u064a\u0647" and FATHA in c and DAGGER in c and MADDAH in c and \
            (n[0] in "\u0621\u0623\u0625\u0624\u0626" or (n[0] == "\u0640" and HAMZA_ABOVE in n) or (n[0] == "\u0627" and TASHIL in n)):
        # (the hamzah eased in a farsh text: هَٰٓا۬نتُمۡ, Qālūn and Abū ʿAmr; wafi 94 / 236: a madd before a changed hamzah)
        return k
    return None


def _vocative(cls: list[str], k: int) -> bool:
    """Letter k is the vocative yāʾ's or tanbīh's alif (munfaṣil, not muttaṣil): `_inner_munfasil` names it
    once the letter carries a maddah (it may have none in a qaṣr reading)."""
    probe = cls[:k] + [cls[k] + MADDAH if MADDAH not in cls[k] else cls[k]] + cls[k + 1:]
    return _inner_munfasil(probe) == k


def _carries_alif(c: str) -> bool:
    """A hamzah letter that carries its alif: آ, أٓ."""
    return c[0] == "آ" or (c[0] == "أ" and MADDAH in c)


@lru_cache(maxsize=1)
def badal_listed() -> frozenset:
    """The badal's listed words (data/statements/tags.yaml `badal_listed`, the list the engine tags them from)."""
    from mushaf_core import yamlio
    return frozenset(yamlio.safe_load((ROOT / "data/statements/tags.yaml").read_text(encoding="utf-8"))["badal_listed"])


def _seat(c: str) -> bool:
    """An alif a naql left without its hamzah: a bare alif (no hamzah, maddah, dagger or other mark but a vowel)."""
    return c[0] == "\u0627" and not set(c[1:]) - VOWELS


def _after_letter(c: str) -> bool:
    """A letter that is a madd letter where it follows a hamzah: an alif, wāw, yāʾ or alif maqṣūrah with no mark but a
    maddah or the imālah sign; an alif maqṣūrah carrying a dagger alif (رَأَىٰ 53:18); a small wāw or yāʾ with no vowel or sukūn; a tatweel carrying the small yāʾ (U+06E7)."""
    marks = set(c[1:])
    if c[0] in (SMALL_WAW, SMALL_YEH) or (c[0] == "\u0640" and HIGH_YEH in marks):
        return not marks & (VOWELS | SUKUNS)
    return c[0] in "\u0627\u0648\u064a\u0649" and marks - ({DAGGER} if c[0] == "\u0649" else set()) <= {MADDAH, IMALA}


def _badal(cls: list[str], nxt: str | None, listed: bool = False) -> list[int] | str:
    """The badal's letter (module docstring)."""
    if listed:
        h = next((k for k, c in enumerate(cls) if _hamzah(c)), None)
        second = next((k for k, c in enumerate(cls) if h is not None and k > h + 1 and DAGGER in c), None)
        if h == 0 and second is not None and cls[1][0] == "\u0627":
            return [second]   # (آلآن: the first alif is the istifhām's)
        if h is not None:
            return [h] if _carries_alif(cls[h]) or DAGGER in cls[h] else [h + 1] if h + 1 < len(cls) else "no letter after the hamzah"
    alif, wy = [], []
    for k, c in enumerate(cls):
        p = cls[k - 1] if k else None
        own = _carries_alif(c) or (_hamzah(c) and DAGGER in c) or (_hamzah_after_madd(c) and HIGH_YEH in c) \
            or (DAGGER in c and c[0] in "\u0627\u0671\u0644" and not _hamzah(c) and SHADDA not in c
                and (k == 0 or cls[k - 1][0] == "\u0671"))
        after = p is not None and _after_letter(c) and (
            (_hamzah_after_madd(p) and TASHIL not in c)
            or (p[0] in (SMALL_WAW, SMALL_YEH) and bool(set(p[1:]) & VOWELS))
            or _seat(p)
            or (c[0] == "\u0627" and p[0] == "\u0644" and FATHA in p and k >= 2 and cls[k - 2][0] in "\u0671\u0644"
                and not set(p[1:]) & (SUKUNS | {SHADDA})))
        if not (own or after):
            continue
        if not own:
            q = k + 1
            while q < len(cls) and cls[q][0] == "\u0627" and set(cls[q][1:]) & {"\u0652", SILENT}:
                q += 1   # (an alif written, not read)
            if q < len(cls) and (SHADDA in cls[q] or set(cls[q][1:]) & SUKUNS) and not _hamzah(cls[q]):
                continue   # before a sākin or a doubled letter: the lāzim's
            if q == len(cls) and nxt and nxt[:1] in "\u0623\u0625\u0621\u0622":
                continue   # ending its word before a hamzah: the munfaṣil's
        (alif if c[0] in "\u0627\u0623\u0622" or DAGGER in c else wy).append(k)
    return (alif or wy)[:1] or "no madd letter after a hamzah"


def madd_letter(cls: list[str], k: int) -> bool:
    c = cls[k]
    marks = set(c[1:])
    j = k - 1
    while j > 0 and cls[j][0] == "\u0627" and set(cls[j][1:]) & {"\u0652", SILENT}:
        j -= 1  # a letter written, not read (an alif marked not read between a kasrah and its yāʾ)
    prev = cls[j] if j >= 0 else ""
    if c[0] in (SMALL_WAW, SMALL_YEH):
        return True
    if DAGGER in c:
        return True
    if SILENT in marks or marks & SUKUNS or marks & VOWELS:
        return False
    if c[0] == "ا":
        return marks <= {MADDAH} and (FATHA in prev or IMALA in prev)
    if c[0] == "و":
        return DAMMA in prev
    if c[0] in "يى":
        return KASRA in prev
    return False


def _end_munfasil(cls: list[str]) -> int | None:
    n = len(cls)
    if n and madd_letter(cls, n - 1):
        return n - 1
    if n >= 2 and cls[-1][0] == "\u0627" and set(cls[-1][1:]) <= {"\u0652", SILENT} and madd_letter(cls, n - 2):
        return n - 2
    return None


_FATHAS = {FATHA, "\u064b", "\u0657", "\u08f0"}   # fatḥah, fatḥatān
_DAMMAS = {DAMMA, "\u064c", "\u065e", "\u08f1"}   # ḍammah, ḍammatān


def the_name(text: str) -> bool:
    """The word is the Name, alone or after a letter or two of its own word (وَٱللَّهُ، بِٱللَّهِ، لِلَّهِ، فَلِلَّهِ)."""
    letters = "".join(c[0] for c in (_core(c) for c in clusters(text)) if c)
    return letters.lstrip("وفبتأ") in ("ٱلله", "الله", "لله")


def _sound(cls: list[str], cat: str) -> list[int] | str:
    """The letter of a `SOUND` rule (module docstring)."""
    if cat == "tarqiq_ra":
        ras = [k for k, c in enumerate(cls) if c[0] == "ر"]
        vowelled = [k for k in ras if set(cls[k][1:]) & (_FATHAS | _DAMMAS)]
        return vowelled[-1:] or (ras if len(ras) == 1 else "no rāʾ with a fatḥah or a ḍammah")
    for k, c in enumerate(cls):
        p = k - 1
        if p > 0 and cls[p] == "ا":
            p -= 1
        if c[0] == "ل" and set(c[1:]) & _FATHAS and p >= 0 and cls[p][0] in "صطظ":
            return [k]
    return "no lām with a fatḥah after a ṣād, a ṭāʾ or a ẓāʾ"


def candidates(text: str, cat: str, nxt: str | None, listed: bool = False, isqat: bool = False) -> list[int] | str:
    """The letter indexes (of `_core` letters) the rule's sign may sit on, in the detector's order; or a reason.
    `listed`: the word is one of the badal's listed words (`badal_listed`). `isqat`: the madd at its end has a length of its own
    (`muttasil_isqat`), which is not the munfaṣil's."""
    cls = [c for c in (_core(c) for c in clusters(text)) if c]
    if cat == "muttasil_isqat":
        return [e] if (e := _end_munfasil(cls)) is not None else "no madd letter at the end"
    if cat == "muttasil":
        if not any(_hamzah_after_madd(c) for c in cls):
            return "no hamzah left in the reading"
        ks = [k for k in range(len(cls) - 1) if _hamzah_after_madd(cls[k + 1]) and madd_letter(cls, k) and not _vocative(cls, k)]
        return ks[:1] or "no madd letter before a hamzah"
    if cat == "munfasil":
        out = []
        e = _end_munfasil(cls)
        if e is not None and not isqat and (nxt is None or nxt[:1] in "أإءآ"):
            out.append(e)
        out += [k for k in (0, 1) if k < len(cls) and _vocative(cls, k)]
        return out or "no madd letter at the end, none inside (a yāʾ al-iḍāfah read with fatḥ has none)"
    if cat == "silah_mim_hamza":
        return [len(cls) - 1] if cls and cls[-1][0] in (SMALL_WAW, SMALL_YEH) else "no ṣilah letter (sukūn read)"
    if cat == "madd_lazim_haraka":
        return [len(cls) - 1] if cls else "empty"
    if cat == "madd_lazim_lin":
        lin = [k for k in range(1, len(cls) - 1) if cls[k][0] in "وي" and set(cls[k][1:]) & (SUKUNS | {MADDAH})
               and FATHA in cls[k - 1] and SHADDA in cls[k + 1]]
        return [k for k, c in enumerate(cls) if c[0] == "ع" and MADDAH in c] or lin or "no ʿayn with a maddah, no līn before a shaddah"
    if cat == "badal":
        return _badal(cls, nxt, listed)
    if cat == "madd_arid":
        return [len(cls) - 2] if len(cls) >= 3 and madd_letter(cls, len(cls) - 2) else "no madd letter before the last"
    if cat == "lin_hamz":
        for k in range(1, len(cls) - 1):
            p = k - 1
            while p > 0 and cls[p][0] == "\u0627" and set(cls[p][1:]) & {"\u0652", SILENT}:
                p -= 1   # (an alif written, not read)
            if cls[k][0] in "وي" and set(cls[k][1:]) & SUKUNS and FATHA in cls[p] and _hamzah(cls[k + 1]):
                return [k]
        return "no līn letter before a hamzah"
    if cat in SOUND:
        return _sound(cls, cat)
    raise ValueError(cat)


def _maddah(c: str) -> bool:
    return MADDAH in c or c[0] == "\u0622"


def text_places(text: str, nxt: str | None, taken: set[int]) -> dict[str, list[int]]:
    """The letters whose maddah no rule of the word reads, by the length they take (module docstring): `madd_lazim` and
    `munfasil`. `taken`: the letters the word's rules have."""
    cls = [c for c in (_core(c) for c in clusters(text)) if c]
    out: dict[str, list[int]] = {"madd_lazim": [], "munfasil": []}
    for k, c in enumerate(cls):
        if k in taken or not _maddah(c):
            continue
        q = k + 1
        while q < len(cls) and cls[q][0] == "\u0627" and set(cls[q][1:]) & {"\u0652", SILENT}:
            q += 1   # (an alif written, not read)
        after = cls[q] if q < len(cls) else None
        if not (c[0] in "\u0627\u0622\u0648\u064a\u0649" + SMALL_WAW + SMALL_YEH or DAGGER in c):
            out["madd_lazim"].append(k)   # an opening's letter
        elif after is None:
            if nxt is None or nxt[:1] in "\u0623\u0625\u0621\u0622\u0627":   # (an alif: a hamzah eased or moved)
                out["munfasil"].append(k)
            elif {SHADDA, *SUKUNS} & (set(clusters(nxt)[0]) | set(c)):   # (or his own sākin yāʾ, written small on the letter)
                out["madd_lazim"].append(k)
        elif _hamzah_after_madd(after):
            continue   # the muttaṣil's: its rule places it
        elif SHADDA in after or not set(after[1:]) & (VOWELS | {DAGGER}) or k == 0 or (k == 1 and _hamzah(cls[0])):
            out["madd_lazim"].append(k)
    return out


def unread_maddahs(text: str, rows: list[dict]) -> list[tuple[int, int]]:
    """The letters of `text` with a maddah that no row of the word gives a length: `rows` are its side rows."""
    read = {tuple(r["cp"]) for r in rows if r["cp"] and form(r["cat"], r.get("wajh")) is not False}
    return [r for r, c in zip(ranges(text), [c for c in (_core(c) for c in clusters(text)) if c]) if _maddah(c) and r not in read]


def munfasil_of(pages) -> str | None:
    """The length of the munfaṣil a rāwī has on these pack pages where it is written with a maddah: the one he has besides qaṣr, for
    which the texts have none. None where he has qaṣr alone, or two others (no text could tell which)."""
    got = {w for pg in pages for k in pg.get("keys", []) if k[0] == "munfasil" for w in k[1]} - {"qasr"}
    return got.pop() if len(got) == 1 else None


def ranges(text: str) -> list[tuple[int, int]]:
    """[start, end) code points of each `_core` letter of `text`."""
    out, at = [], 0
    for c in clusters(text):
        if _core(c):
            out.append((at, at + len(c)))
        at += len(c)
    return out


def place(text: str, cat: str, nxt: str | None, nth: int = 0, of: int = 1,
          listed: bool = False, isqat: bool = False) -> tuple[tuple[int, int] | None, str]:
    """The [start, end) code points of the letter the `nth` of the word's `of` rules of `cat` puts its sign on."""
    c = candidates(text, cat, nxt, listed, isqat)
    if isinstance(c, str):
        return None, c
    if len(c) != of:
        return None, f"{len(c)} candidates for {of} rule(s)"
    k = c[nth]
    return ranges(text)[k], ("naql" if cat == "badal" and not any(_hamzah(x) for x in clusters(text)) else "")


def form(cat: str, wajh: str) -> str | None | bool:
    """"A", "B", None (qaṣr: no sign) or False (a reading name the decision gives no length for: left as the text has it)."""
    if cat not in GRADED or wajh not in ALIFS:
        return False
    return FORM[ALIFS[wajh]]


# --- over the packs --------------------------------------------------------------------------------------------------

def _words(view: dict) -> list[dict]:
    return [it for ln in view["lines"] for it in (ln.get("items") or []) if it.get("t") == "word"]


def word_places(it: dict, nxt: str | None) -> list[dict]:
    """Every madd rule of a word item: its index among the word's own rules, kind, wajh, place and reason. A rule of a word
    off the page that the item carries (`off_page`, engine/src/pack.rs `packed`) is not the word's: it has no letter here,
    and the reader does not count it (web/src/madd.ts)."""
    text = it.get("text") if it.get("text") is not None else it.get("hafs")
    rs = [r for r in it.get("rules") or [] if not r.get("off_page")]
    out = []
    if not text:
        return out
    listed = it["slot"] in badal_listed()
    isqat = any(r["cat"] == "muttasil_isqat" and r["wajh"] != "as_munfasil" for r in rs)
    for cat in KINDS:
        if cat == "taghliz_lam" and the_name(text):
            continue
        ks = [i for i, r in enumerate(rs) if r["cat"] == cat]
        for n, i in enumerate(ks):
            cp, why = place(text, cat, nxt, n, len(ks), listed, isqat)
            if cat == "lin_hamz" and rs[i]["wajh"] == "qasr" and not any(_hamzah_after_madd(c) for c in clusters(text)):
                continue
            row = {"i": i, "cat": cat, "wajh": rs[i]["wajh"], "cp": list(cp) if cp else None, "why": why, "text": text}
            h = it.get("hafs")
            if h and h != text:  # the same rule on Ḥafṣ's text (the check's second look, where the reading has no maddah)
                row["hafs"] = h
                row["hafs_cp"] = (lambda c: list(c) if c else None)(place(h, cat, nxt, n, len(ks), listed, isqat)[0])
            out.append(row)
    return out


def maddah_at(text: str) -> list[tuple[int, int]]:
    """The letters of `text` carrying a maddah."""
    return [r for r, c in zip(ranges(text), [c for c in (_core(c) for c in clusters(text)) if c]) if MADDAH in c]


def check_place(p: dict, munfasil_qasr: bool = False) -> str:
    """For a kind whose text carries the maddah: "agree" (the placed letter carries the text's maddah), "qaṣr" (the
    reading is qaṣr and the placed letter has none: the engine took it away; then checked on Ḥafṣ's text, the same
    letter), "disagree", or "unplaced"."""
    if p["cp"] is None:
        return "sukūn" if p["wajh"] == "sukun" else "unplaced"
    if tuple(p["cp"]) in maddah_at(p["text"]):
        return "agree"
    if not (p["wajh"] == "qasr" or (p["cat"] == "silah_mim_hamza" and munfasil_qasr)):
        return "disagree"
    # qaṣr: the reading has no maddah to check against; the same rule on Ḥafṣ's text must land on Ḥafṣ's maddah, the
    # same letter counted from the word's start
    if p["cat"] == "silah_mim_hamza":
        return "qaṣr (the munfaṣil's), unchecked: Ḥafṣ reads no ṣilah"
    if not p.get("hafs"):
        return "qaṣr, unchecked"
    hc = p.get("hafs_cp")
    if not hc or tuple(hc) not in maddah_at(p["hafs"]):
        return "qaṣr, disagree on Ḥafṣ's text"
    k = ranges(p["text"]).index(tuple(p["cp"]))
    return "qaṣr, agree on Ḥafṣ's text" if ranges(p["hafs"]).index(tuple(hc)) == k else "qaṣr, another letter on Ḥafṣ's text"


def page_items(pack: dict) -> list[tuple[dict, str | None]]:
    """Every word item of a page pack (the default view's words, then each variant of `var`) with the text of the word
    after it: the next on the page, and for the page's last word the pack's `after` (the page ends inside an āyah), else
    None. What `word_places` reads."""
    ws = _words(pack["view"])
    nxt = {w["slot"]: (ws[k + 1].get("text") or ws[k + 1].get("hafs")) if k + 1 < len(ws) else pack.get("after")
           for k, w in enumerate(ws)}
    items = list(ws) + [it for _, table in pack["var"].values() for it in table.values()]
    return [(it, nxt.get(it["slot"])) for it in items]


def page_side(pack: dict, munfasil: str | None = None) -> dict[str, dict[str, list]]:
    """A page pack's places, as the reader's side data holds them: slot → the word's text → its madd rows
    (`{"i", "cat", "wajh", "cp"}`, the letter's code-point range or None). Items whose reading has no text are left out
    (the reader draws no madd on a word with no text). `munfasil`: the rāwī's one length of it (`munfasil_of`), for the rows
    of `text_places`; None: those of the munfaṣil are left out."""
    side: dict[str, dict[str, list]] = {}
    seen: set = set()
    for it, nxt in page_items(pack):
        text = it.get("text")
        key = (it["slot"], text, json.dumps(it.get("rules"), sort_keys=True))
        if text is None or key in seen:
            continue
        seen.add(key)
        for p in word_places(it, nxt):
            row = {"i": p["i"], "cat": p["cat"], "wajh": p["wajh"], "cp": p["cp"]}
            rows = side.setdefault(it["slot"], {}).setdefault(text, [])
            if row not in rows:
                rows.append(row)
        rs, at = side.get(it["slot"], {}).get(text, []), ranges(text)
        taken = {at.index(tuple(r["cp"])) for r in rs if r["cp"] and r["cat"] in GRADED}
        for cat, ks in text_places(text, nxt, taken).items():
            wajh = "ishba" if cat == "madd_lazim" else munfasil
            for k in ks:
                row = {"i": None, "cat": cat, "wajh": wajh, "cp": list(at[k])}
                if wajh and row not in rs:
                    side.setdefault(it["slot"], {}).setdefault(text, []).append(row)
        if any(MADDAH in c or c[0] == "\u0622" for c in clusters(text)):
            side.setdefault(it["slot"], {}).setdefault(text, [])   # (a word with a maddah is always listed: `madd_data.unread` looks there)
    return side


def run(packs: Path, out: Path, seed: int = 1204) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    agree: dict[str, Counter] = defaultdict(Counter)
    found: dict[str, Counter] = defaultdict(Counter)
    samples: dict[str, list] = defaultdict(list)
    bad: list = []
    seen: set = set()
    for rd in sorted(p for p in packs.iterdir() if p.is_dir()):
        side: dict[str, dict[str, list]] = {}
        cat_ = json.loads((packs.parent / "options" / f"{rd.name}.json").read_text())
        mq = any(k.get("category") == "munfasil" and any(w["wajh"] == "qasr" for w in k["wujuh"]) for k in cat_["keys"])
        for f in sorted(rd.glob("*.json")):
            b = json.loads(f.read_text())
            for pack in b["pages"].values():
                for it, nxt in page_items(pack):
                    text = it.get("text") if it.get("text") is not None else it.get("hafs")
                    key = (rd.name, it["slot"], text, json.dumps(it.get("rules"), sort_keys=True))
                    if key in seen:
                        continue
                    seen.add(key)
                    ps = word_places(it, nxt)
                    for p in ps:
                        side.setdefault(it["slot"], {}).setdefault(text, [])
                        row = {"i": p["i"], "cat": p["cat"], "wajh": p["wajh"], "cp": p["cp"]}
                        if row not in side[it["slot"]][text]:
                            side[it["slot"]][text].append(row)
                        found[p["cat"]]["placed" if p["cp"] else p["why"]] += 1
                        if p["why"] == "naql":
                            found[p["cat"]]["of which after naql"] += 1
                        if p["cat"] in TEXT_MADDAH:
                            r = check_place(p, mq)
                            agree[p["cat"]][r] += 1
                            if r not in ("agree", "sukūn", "qaṣr, agree on Ḥafṣ's text"):
                                bad.append({"rawi": rd.name, "slot": it["slot"], "cat": p["cat"], "wajh": p["wajh"], "cp": p["cp"],
                                            "why": p["why"], "maddah": maddah_at(text), "text": text})
                        else:
                            samples[p["cat"]].append({"rawi": rd.name, "slot": it["slot"], "wajh": p["wajh"], "cp": p["cp"],
                                                      "why": p["why"], "text": text,
                                                      "letter": text[p["cp"][0]:p["cp"][1]] if p["cp"] else None})
        (out / f"{rd.name}.json").write_text(json.dumps({"alifs": ALIFS, "places": side}, ensure_ascii=False))
    rnd = random.Random(seed)
    picked = {k: rnd.sample(v, min(20, len(v))) for k, v in samples.items()}
    report = {"agree": {k: dict(v) for k, v in agree.items()}, "found": {k: dict(v) for k, v in found.items()},
              "disagree": bad, "samples": picked}
    (out / "check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    with (out / "samples.txt").open("w") as fh:
        for k, v in picked.items():
            fh.write(f"## {k}: 20 sampled places (the letter the sign sits on in brackets)\n")
            for s in v:
                t, cp = s["text"], s["cp"]
                shown = f"{t[:cp[0]]}[{t[cp[0]:cp[1]]}]{t[cp[1]:]}" if cp else f"{t}  — {s['why']}"
                fh.write(f"{s['rawi']:18} {s['slot']:10} {s['wajh']:9} {shown}  {s['why']}\n")
            fh.write("\n")
    return report


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--packs", default=str(ROOT / "build/pack/madinah15"))
    ap.add_argument("--out", default=str(ROOT / "build/madd"))
    a = ap.parse_args(argv)
    r = run(Path(a.packs), Path(a.out))
    for k, v in r["agree"].items():
        print(f"{k:18} " + ", ".join(f"{x} {n}" for x, n in sorted(v.items())))
    for k, v in r["found"].items():
        print(f"{k:18} found: " + ", ".join(f"{x} {n}" for x, n in sorted(v.items())))
    print(f"side files and check.json, samples.txt in {a.out}")


if __name__ == "__main__":
    main()
