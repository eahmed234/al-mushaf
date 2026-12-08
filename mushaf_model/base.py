"""Base words (docs/usul-model.md §5.1): each spine word's segments with Ḥafṣ's uṣūl un-applied for the three families
of the spike (yāʾ al-iḍāfah, ṣilah, madd), and the tags the rules need.

Un-applied:

  madd       no madd sign on a letter. A madd sign on a hamzah (أٓ) stays: it writes the alif after the hamzah, the same
             for every reader, not a length (the badal is read on it, never drawn).
  ṣilah      no ṣilah letter: the small wāw or yāʾ after a word-final pronoun hāʾ is taken off.
  yāʾ        at a yāʾ al-iḍāfah, the yāʾ has no vowel, no sukūn and no madd sign (neutral); where Ḥafṣ drops it (his word
             ends in the kasrah), a neutral yāʾ is added after the kasrah, so that dropping is a value like the others.

No boundary sign: the pause signs, the sajdah sign and its overline are a sign set's (signs.py, §5.7); the writer is
given the set.

Everything else of Ḥafṣ's text stays as the spine writes it (his imālah of 11:41, his tas-hīl, his sakt, his idghām and
ikhfāʾ marks): those are rule families outside the spike, and the round trip of `tools/model_parity.py` proves the base
plus his values gives the spine back.

A tag is a fact about a letter, never about a rāwī (`TAGS` says where each comes from). Where the old engine knows a
fact only from a listed place, the list is read from the existing data (mushaf_data.usul_tables); where it knows it
from a pattern in its code, the pattern is reused as it is (mushaf_data.usul). Nothing here is typed from memory.
"""
from __future__ import annotations

import re
from functools import lru_cache

from .decode import decode
from .segments import Seg, Word
from .write import clusters as seg_clusters

# tag → where it comes from
TAGS = {
    "pronoun_ha": "a word-final hāʾ the spine writes a ṣilah letter after; a word-final hāʾ with a vowel (no tanwīn) that "
                  "is not a root hāʾ (mushaf_data.usul.ROOT_HA, the old engine's list of root hāʾ words); and the hāʾ of "
                  "every silah_ha listed place (usul_tables._silah_listed_places)",
    "silah_listed": "the pronoun hāʾ of a silah_ha listed place (يؤده، فألقه، أرجه …; usul_tables._silah_listed_places from "
                    "data/usul/silah_ha.yaml)",
    "mim_jam": "a word-final mīm of the plural pronoun: sākin, after a kāf or tāʾ with ḍammah or a hāʾ with ḍammah or "
               "kasrah, not the verb حكم (the old engine's detector, mushaf_data.usul._find_silah_mim)",
    "ya_idafa": "the yāʾ of a yāʾ al-iḍāfah listed place (usul_tables._ya_places from data/usul/ya_idafa.yaml)",
    "ya_absent": "a yāʾ al-iḍāfah Ḥafṣ drops (his word ends in its kasrah): the yāʾ is added neutral (the same list)",
    "inner_munfasil": "the small alif of the vocative yāʾ or the hāʾ of tanbīh, joined in writing to a hamzah "
                      "(mushaf_data.usul._inner_munfasil): a madd across a word boundary inside one written word",
    "article": "a hamzat al-waṣl followed by a lām (ٱل…): the yāʾ al-iḍāfah's case «before hamzat waṣl with lām al-taʿrīf» "
               "reads it from the next word's first segment",
    "badal_listed": "a badal the old engine finds only from the badal table's listed entries (الآن، آلآن after the naql; "
                    "usul_tables._badal_listed_places from data/usul/badal.yaml): the word's hamzah",
    "madd_harfi": "a letter of a sūrah's opening letters whose name the spine draws with a madd sign (the old engine's "
                  "sakt_huruf words: an āyah's first word with no vowel); the madd of the letter's name",
}


def _plain_text(w: str) -> str:
    from mushaf_data.usul import _plain
    return _plain(w)


def _tag(s: Seg, *names: str) -> Seg:
    return s.but(tags=s.tags | set(names))


def _is_fawatih(slot: str, w: str) -> bool:
    """The old engine's sakt_huruf words (mushaf_data.usul._find_sakt_huruf): an āyah's first word with no vowel."""
    from mushaf_data.text import clusters
    from mushaf_data.usul import DAGGER, SHADDA, SUKUN, VOWELS, _core
    cls = [c for c in (_core(c) for c in clusters(w)) if c]
    return slot.endswith(":1") and not any(set(c[1:]) & (VOWELS | {SUKUN, "ْ", SHADDA, DAGGER}) for c in cls)


def _inner_munfasil_seg(w: str, segs: list[Seg]) -> int | None:
    """The segment of the old engine's inner munfaṣil (its cluster index mapped to the small alif drawn in it). The old
    pattern also asks for the madd sign on the small alif, which is the madd rule's own mark: a text written without it
    (a farsh text: يا أبتَ) is read as if it had it, so the tag does not depend on the ḍabṭ being un-applied."""
    from mushaf_data.text import clusters
    from mushaf_data.usul import MADDAH, _core, _inner_munfasil
    cls = [c for c in (_core(c) for c in clusters(w)) if c]
    k = _inner_munfasil(cls)
    for at in (0, 1):
        if k is not None or at >= len(cls) or MADDAH in cls[at]:
            continue
        k = _inner_munfasil(cls[:at] + [cls[at] + MADDAH] + cls[at + 1:])
        k = k if k == at else None
    if k is None:
        return None
    groups = seg_clusters(segs)
    if len(groups) != len(cls):
        raise AssertionError(f"{w!r}: {len(groups)} segment clusters, {len(cls)} text clusters")
    start = sum(len(g) for g in groups[:k])
    j = next(start + i for i, s in enumerate(groups[k]) if s.small == "alif")
    return j


@lru_cache(maxsize=1)
def _ya_places() -> dict[str, list[str]]:
    from mushaf_data import usul_tables
    return usul_tables._ya_places()


@lru_cache(maxsize=1)
def _badal_places() -> frozenset[str]:
    from mushaf_data import usul_tables
    return frozenset(usul_tables._badal_listed_places())


@lru_cache(maxsize=1)
def _silah_places() -> frozenset[str]:
    from mushaf_data import usul_tables
    return frozenset(usul_tables._silah_listed_places())


_HUKM = re.compile("(?:^|[وفل])[يتنا]?حكم$")


def _mim_jam(w: str, segs: list[Seg]) -> bool:
    """The old detector's shape (mushaf_data.usul._find_silah_mim) on segments."""
    if len(segs) < 2:
        return False
    last, prev = segs[-1], segs[-2]
    if last.rasm != "م" or last.vowel is not None:
        return False
    pron = (prev.rasm in ("ك", "ت") and prev.vowel == "u") or (prev.rasm == "ه" and prev.vowel in ("u", "i"))
    return pron and not _HUKM.search(_plain_text(w))


def make(slot: str, w: str) -> Word:
    """The base word of a spine word `w` at `slot`."""
    from mushaf_data.usul import ROOT_HA
    word = decode(w)
    segs = list(word)
    fawatih = _is_fawatih(slot, w)
    inner = _inner_munfasil_seg(w, segs)
    if inner is not None:
        segs[inner] = _tag(segs[inner], "inner_munfasil")
    # madd: off every letter but a hamzah (أٓ: the alif after it)
    for i, s in enumerate(segs):
        if s.madd and s.hamzah is None:
            segs[i] = s.but(madd=False)
            if fawatih:
                segs[i] = _tag(segs[i], "madd_harfi")
    listed_ha = slot in _silah_places()
    # ṣilah: the small letter after a word-final hāʾ
    if len(segs) >= 2 and segs[-1].small in ("waw", "ya") and not segs[-1].tatweel and segs[-2].rasm == "ه" \
            and segs[-1].vowel is None:
        segs = segs[:-1]   # (the spine writes its ṣilah: a pronoun, whatever ROOT_HA says: فِتۡنَتَهُۥ 5:41)
        segs[-1] = _tag(segs[-1], "pronoun_ha")
    elif segs and segs[-1].rasm == "ه" and (segs[-1].vowel in ("i", "u") or listed_ha) and segs[-1].tanwin is None \
            and (not ROOT_HA.search(_plain_text(w)) or listed_ha):
        segs[-1] = _tag(segs[-1], "pronoun_ha")
    if listed_ha:   # neutral: no sukūn (the rule gives the hāʾ its vowel, or sukūn); Ḥafṣ's vowel stays as the lexical one
        k = max(i for i, s in enumerate(segs) if s.rasm == "ه")
        segs[k] = _tag(segs[k].but(sukun=False), "pronoun_ha", "silah_listed")
    if segs and segs[0].wasl and len(segs) > 1 and segs[1].rasm == "ل":
        segs[0] = _tag(segs[0], "article")
    if _mim_jam(w, segs):
        segs[-1] = _tag(segs[-1], "mim_jam")
    if slot in _badal_places():
        k = next((i for i, x in enumerate(segs) if x.hamzah is not None), None)
        if k is not None:
            segs[k] = _tag(segs[k], "badal_listed")
    # yāʾ al-iḍāfah
    if slot in _ya_places():
        last = segs[-1] if segs else None
        if last is not None and last.rasm == "ي" and not last.shadda:
            segs[-1] = _tag(last.but(vowel=None, sukun=False, madd=False), "ya_idafa")
        elif last is not None and last.vowel == "i" and last.rasm != "ي":
            segs.append(Seg(rasm="ي", tags=frozenset({"ya_idafa", "ya_absent"})))
    return Word(segs)   # bare: the boundary signs are the sign set's (signs.py, §5.7), not the word's


@lru_cache(maxsize=None)
def _base(slot: str) -> Word:
    from mushaf_data.spine import words
    return make(slot, words()[slot])


def base(slot: str) -> Word:
    """The base word of a spine slot (a fresh copy: rules may change it)."""
    return _base(slot).copy()


def tag_counts(slots=None) -> dict[str, int]:
    """How many spine words carry each tag (all of them, or `slots`)."""
    from mushaf_data.spine import words
    out = {t: 0 for t in TAGS}
    for s in slots or words():
        seen = set().union(*(x.tags for x in _base(s))) if _base(s) else set()
        for t in seen:
            out[t] += 1
    return out
