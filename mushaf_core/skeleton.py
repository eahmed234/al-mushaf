"""The two letter skeletons words of different texts are matched by (a third, for a book's words, is `text.skel`).

    compare_skel(word)   the skeleton the KFGQPC checks compare by: the word under KFGQPC's conventions (`norm`), its
                         letters (`letters`, the dagger alif one of them), then every hamzah (seated, on the line, above or
                         below), alif, wāw, yāʾ and the small wāw and yāʾ dropped
    align_skel(word)     the skeleton two texts are aligned by: marks and every character outside the letters dropped, each
                         hamzah seat folded to its letter, then alif, wāw, yāʾ and hamzah dropped
"""
from __future__ import annotations

import re
from functools import lru_cache

MARKS = re.compile("[\u064b-\u0652\u0653-\u065f\u0670\u06d6-\u06ed\u08f0-\u08f2]")
_DROP = re.compile("[^ء-غف-ي]")
_FOLD = str.maketrans("أإآٱىؤئة", "ااااييوه")


@lru_cache(maxsize=1 << 18)  # a pure function of the word; the checks ask it of the same words again and again
def norm(w: str) -> str:
    """KFGQPC conventions to ours, as far as a reading is concerned."""
    w = w.replace("\u0622", "\u0627\u0653")  # آ precomposed (KFGQPC's al-Dūrī ءَآلذَّكَرَيۡنِ 6:143) is the alif and its maddah
    w = w.replace("\u0652", "\u06e1").replace("\u06d2", "\u064a").replace("\u0649", "\u064a")
    w = re.sub("^([\u0648\u0641\u0628\u0644\u0643]?[\u064e\u0650]?)\u0627[\u064e\u064f\u0650]?[\u06ec\u06ea]", "\\1\u0671", w)  # اَ۬لْكِتَٰبُ
    # the second hamzah of أَئِنَّكُمۡ / أَئِمَّةَ eased: KFGQPC writes its yāʾ seat with the dot below (أَٰى۪نَّكُمۡ، أَي۪مَّةَ), the engine
    # with the tas-hīl sign (أَٰي۬نَّكُمۡ): the same reading, not an imālah
    w = re.sub("^([\u0648\u0641]?[\u0623\u0627]\u064e\u0670?)[\u064a\u0649\u066e]\u0650?\u06ea", "\\1\u064a\u06ec", w)
    w = w.replace("\u0670\u06ea", "\u065c").replace("\u06ea", "\u065c")  # KFGQPC's imālah mark
    # al-Dūrī's and al-Sūsī's taqlīl: a small low mīm on the letter before the alif (مُوسۭيٰ, ٱلدُّنۡيۭا);
    # elsewhere U+06ED is the iqlāb of a kasr tanwīn, which isn't before an alif
    w = re.sub("\u06ed(?=[\u0670]?[\u064a\u0649\u0627\u0670])|(?<=\u0670)\u06ed", "\u065c", w)  # (بِسِيمٰۭهُمۡ)
    w = re.sub("\u0635([\u064b-\u0652\u06e1]*)\u06dc([\u064b-\u0652\u06e1]*)", "\u0633\\1\\2", w)  # صۜ: read with sīn (the sign before or after the vowel)
    w = w.replace("\u064a\u0654", "\u0626")
    return w


def letters(w: str) -> str:
    w = w.replace("\u0649", "\u064a").replace("\u06d2", "\u064a")
    w = re.sub("[\u0623\u0625\u0624\u0626\u0621]", "\u0621", w)
    w = re.sub("[\u0671\u0622]", "\u0627", w)
    w = w.replace("\u0670", "\u0627")  # dagger alif is an alif
    w = w.replace("\u0654", "\u0621").replace("\u0655", "\u0621")  # a hamzah above or below its seat (on a kashida: `below`)
    w = w.replace("\u06e7", "\u064a")  # a small yāʾ added to the rasm is a yāʾ (Ḥafṣ's إِبۡرَٰهِـۧمَ in al-Baqarah, the others' إِبۡرَٰهِيمَ)
    return re.sub("[^\u0621-\u064a\u06e5\u06e6]", "", MARKS.sub(lambda m: m.group(0) if m.group(0) == "\u0654" else "", w)).replace("\u0640", "")


@lru_cache(maxsize=1 << 18)  # a pure function of the word; the checks ask it of the same words again and again
def compare_skel(w: str) -> str:
    return re.sub("[\u0621\u0627\u06e5\u06e6\u0648\u064a]", "", letters(norm(w)))


@lru_cache(maxsize=None)  # a pure function of the word, asked of the spine's 77,430 words once per print
def align_skel(w: str) -> str:
    """Consonantal skeleton for alignment: letters only, hamzah seats and alifs folded, alif / wāw / yāʾ / hamzah dropped."""
    return _DROP.sub("", w.translate(_FOLD)).replace("ا", "").replace("ء", "").replace("ي", "").replace("و", "")
