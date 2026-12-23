"""The letter a farsh reading names, and the mark it names on it, checked against the written text.

A reading like iskān of the ʿayn, or fatḥ of the yāʾ and kasr of the ḍād, names a mark and a letter. The text of the group
that realises it must carry that mark on that letter: Abū Jaʿfar's عشر at 9:36:7 with the sukūn on the shīn is wrong
for «بإسكان العين» (idah 270). `named` reads the pairs; `misses` lists the pairs the text does not carry.

Only what the reading says is checked: a pair is (mark, letter). A letter the word does not contain is not checked
(the reading may speak of a neighbour, «بضم الهاء» of هُوَ after a wāw). A letter the word holds more than once
passes when any of them carries the mark; `misses` then also says when the mark sits on another letter only.
"""
from __future__ import annotations

import re

from mushaf_core.text import clusters, normalize

FATHA, DAMMA, KASRA, SUKUN, SHADDA = "َ", "ُ", "ِ", "ۡ", "ّ"
TANWIN = {"ً": FATHA, "ࣰ": FATHA, "ٌ": DAMMA, "ࣱ": DAMMA, "ٍ": KASRA, "ࣲ": KASRA,
          # KFGQPC's tanwīn before a letter it merges into or is hidden at (U+0657, U+065E, U+0656: سَلَٰمٗا، ءَايَٰتٞ،
          # لِسَبَإٖ 34:15)
          "ٗ": FATHA, "ٞ": DAMMA, "ٖ": KASRA}

MARKS = {"فتح": FATHA, "الفتح": FATHA, "ضم": DAMMA, "الضم": DAMMA, "كسر": KASRA, "الكسر": KASRA,
         "إسكان": SUKUN, "الإسكان": SUKUN, "سكون": SUKUN, "السكون": SUKUN, "تسكين": SUKUN,
         "تشديد": SHADDA, "التشديد": SHADDA, "تخفيف": "-" + SHADDA, "التخفيف": "-" + SHADDA}

LETTERS = {"الهمزة": "ءأإؤئٱآ", "الهمز": "ءأإؤئٱآ", "الباء": "ب", "التاء": "تة", "الثاء": "ث", "الجيم": "ج",
           "الحاء": "ح", "الخاء": "خ", "الدال": "د", "الذال": "ذ", "الراء": "ر", "الزاي": "ز", "السين": "س",
           "الشين": "ش", "الصاد": "ص", "الضاد": "ض", "الطاء": "ط", "الظاء": "ظ", "العين": "ع", "الغين": "غ",
           "الفاء": "ف", "القاف": "ق", "الكاف": "ك", "اللام": "ل", "الميم": "م", "النون": "ن", "الهاء": "ه",
           "الواو": "و", "الياء": "يى"}

_M = "|".join(sorted(MARKS, key=len, reverse=True))
_L = "|".join(sorted(LETTERS, key=len, reverse=True))
# «بإسكان العين»; «بإسكان ضم السين» (the ḍamm made a sukūn: the first word is the mark read); «بفتح التاء/الياء»
_PAIR = re.compile(r"(?:^|[\sوبف])(" + _M + r")\s+(?:(?:" + _M + r")\s+)?((?:" + _L + r")(?:/(?:" + _L + r"))*)(?![ء-ي])")
# what one word's written text (read in waṣl) cannot show: the start after a pause, the stop; and an exception clause
_START = re.compile(r"ابتداء|وقفا|الوقف")
_EXCEPT = re.compile(r"\sإلا\s")


def named(reading: str) -> list[tuple[str, str]]:
    """[(mark word, letter name)] in the reading, in order: a reading with fatḥ of the yāʾ and kasr of the ḍād → [(فتح, الياء), (كسر, الضاد)].
    Nothing after "إلا" (the exception's own marks), and nothing in a reading of the start or the stop."""
    r = reading or ""
    if _START.search(r):
        return []
    r = _EXCEPT.split(r)[0]
    return [(m.group(1), m.group(2)) for m in _PAIR.finditer(r)]


def _has(cl: str, mark: str) -> bool:
    if mark == "-" + SHADDA:
        return SHADDA not in cl
    if mark == SUKUN:  # a sākin letter: the sukūn sign, or a bare consonant (no vowel, no tanwīn)
        return SUKUN in cl or not (set(cl[1:]) & {FATHA, DAMMA, KASRA, SHADDA, *TANWIN})
    return mark in cl or any(TANWIN.get(c) == mark for c in cl[1:])


def misses(text: str, reading: str) -> list[str]:
    """What the text lacks of the reading's named (mark, letter) pairs; [] when every named letter it holds carries
    its mark."""
    out = []
    cls = clusters(text or "")
    for mw, ln in named(reading):
        mark, letters = MARKS[mw], "".join(LETTERS[x] for x in ln.split("/"))
        at = [i for i, cl in enumerate(cls) if cl[0] in letters]
        if not at or any(_has(cls[i], mark) for i in at):
            continue
        wrong = [i for i, cl in enumerate(cls) if i not in at and mark != "-" + SHADDA and mark in cl]
        out.append(f"«{mw} {ln}»: no {ln} carries it" + (f"; it sits on {''.join(cls[i][0] for i in wrong)}" if wrong else ""))
    return out


# Page-read places where the named letter rightly lacks the mark in this word's text: (Ḥafṣ word, cite) → why.
# A new place needs its page read before it goes here.
READ = {
    ("قَٰتَلُوكُمۡ", "wafi 218"): "the page's marks are of the first two verbs («فيهما»); فإن قاتلوكم only loses the alif",
    ("فَيُوَفِّيهِمۡ", "idah 225"): "Ruways' ḍamm of the hāʾ is his aṣl («على أصل»): the engine's ha_jam_yaqub adds it",
    ("أَجۡلِ", "idah 239"): "the hamzah is dropped, its kasrah moved to the nūn of مِنۡ",
    ("لَّعۡنَةُ", "wafi 271"): "the tashdīd is on the nūn of أَنَّ (7:44:24, its own entry)",
}


_READ_N = {(normalize(w), c) for w, c in READ}


def option_misses(hafs: str, text: str, reading: str, cite: str | None) -> list[str]:
    """`misses`, less the page-read places in READ."""
    if (normalize(hafs), (cite or "").strip()) in _READ_N:
        return []
    return misses(text, reading)
