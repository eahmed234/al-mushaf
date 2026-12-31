"""`normalize` as mushaf_model has it: mushaf_core.text.normalize but for a precomposed alif with maddah (U+0622), which
this one leaves as it is and that one writes as alif + maddah. The spine has none."""
from __future__ import annotations

from functools import lru_cache

from mushaf_core.text import TATWEEL, _is_mark, _sort_marks, clusters


@lru_cache(maxsize=1 << 17)   # (a pure function of the text: the spine's 77,430 words have about 18,000 forms)
def normalize(word: str) -> str:
    """Internal encoding of one word: a tatweel used as a stretch dropped (one that carries a mark kept); the marks
    inside a letter in one order (shadda, vowel / sukūn / tanwīn, maddah, the rest). U+0622 is left as it is."""
    w = word.replace("آ", "آ")
    kept = []
    for i, c in enumerate(w):
        if c == TATWEEL:
            nxt = w[i + 1] if i + 1 < len(w) else ""
            if not (nxt and _is_mark(nxt)):
                continue
        kept.append(c)
    return "".join(_sort_marks(cl) for cl in clusters("".join(kept)))
