"""The kept rasm letter in waṣl (decisions.md, "The same rule in waṣl", 2026-12-16; "Stop forms keep the rasm" for the
writing): where a hamzah read in waṣl as a wāw, a yāʾ or an alif has no such letter in the rasm, the written letter stays
and the small letter goes on it, as the stop forms write it (mushaf_model/hamz.py `_as_letter`, segments.small_on_seat):

  - two hamzahs across words, the second made a wāw or yāʾ (wafi 96; and Warsh's yāʾ of 2:31, 24:33, wafi 93-94): its
    alif kept with U+08F3 / U+06E7 over it, the vowel on the alif; a second hamzah on the line (ءَالِهَةٗ 21:99, ءَايَةٗ
    26:4) a small own-base yāʾ (U+06E6) with its vowel;
  - a sākin hamzah with no seat made a madd letter (al-Sūsī's رؤيا, wafi 99-100; Abū Jaʿfar merges it:
    tests/test_ruya_idgham.py): a small wāw (U+06E5);
    on a kashida (يستأذن, تؤوي: Warsh, al-Sūsī, Abū Jaʿfar) a small alif or high wāw on the kashida.

The reading does not move: only how it is written. No Arabic is typed here: words come from the spine and the engine.
"""
import unittest
from unittest import mock

from mushaf_model.api import Mushaf
from tests.test_listed_entries import m, word


def read_word(mm, rawi, slot, choice=None):
    su, ay = slot.split(":")[:2]
    return next(w for w in mm.read(rawi, f"{su}:{ay}", choice=choice, stop=False) if w.slot == slot)


def whole(s, letter, vowel, tags):
    """The broken input: the hamzah written as the whole letter, as before 2026-12-17 (a rasm letter added or replaced)."""
    from mushaf_model.segments import Seg
    return [Seg(rasm=letter, vowel=vowel, tags=frozenset(tags))]

SEAT = {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و",
        "ئ": "ي", "ى": "ي"}
HIGH_WAW, HIGH_YA, SMALL_WAW, SMALL_YA, SMALL_ALIF = "ࣳ", "ۧ", "ۥ", "ۦ", "ٰ"

# (rāwī, slot, choice or None, the small letter written for the hamzah): one of every kind
KINDS = [
    ("bazzi", "2:13:13", None, HIGH_WAW),          # a wāw on the alif (kinds 3: maḍmūmah then maftūḥah)
    ("susi", "12:76:5", None, HIGH_YA),            # a yāʾ on the alif (kind 4: maksūrah then maftūḥah)
    ("warsh", "2:31:13", {"hamzatayn_kal_kasr@2:31:12": "ibdal_thaniya_ya"}, HIGH_YA),   # a kasr yāʾ on the alif
    ("bazzi", "21:99:4", None, SMALL_YA),          # the second hamzah on the line
    ("susi", "12:5:5", None, SMALL_WAW),           # رؤيا: no seat
    ("susi", "12:43:20", None, SMALL_WAW),
    ("warsh", "9:44:2", None, SMALL_ALIF),         # a kashida: the alif small on it
    ("ibn_jammaz", "70:13:3", None, HIGH_WAW),     # a kashida: the wāw small on it
]


def rasm(text: str) -> str:
    """The rasm letters of a text: seats as their letter, the hamzah on the line and every mark, small letter and kashida
    left out, a dotless yāʾ as ي."""
    return "".join(SEAT.get(c, c) for c in text if "ء" < c <= "ي" and c != "ـ" or c in SEAT)


class KeptLetter(unittest.TestCase):
    def test_rasm_of_a_word(self):
        """The helper: the alif of أ and the seat of ؤ are letters, the hamzah on the line none."""
        self.assertEqual(rasm(word("hafs", "2:13:13").hafs), "الا")
        self.assertEqual(rasm(word("hafs", "21:99:4").hafs), "الهة")

    def test_each_kind(self):
        for rawi, slot, choice, small in KINDS:
            w = read_word(m(), rawi, slot, choice)
            self.assertEqual(rasm(w.text), rasm(w.hafs), (rawi, slot))
            self.assertIn(small, w.text, (rawi, slot))

    def test_the_reading_is_the_same(self):
        """Only the writing moves: the rule records (key, value) are those of the letter written whole."""
        from mushaf_model import hamz, records
        now = {(r, s): read_word(m(), r, s, c) for r, s, c, _ in KINDS}
        with mock.patch.object(hamz, "_as_letter", whole), records.fresh():
            mm = Mushaf()
            old = {(r, s): read_word(mm, r, s, c) for r, s, c, _ in KINDS}
        for k, w in now.items():
            self.assertEqual([(r.cat, r.chosen) for r in w.rules], [(r.cat, r.chosen) for r in old[k].rules], k)
            self.assertNotEqual(rasm(old[k].text), rasm(old[k].hafs), k)   # (the broken input: a letter added)


def one_letter(a: str, b: str) -> bool:
    """b is a with one letter added or replaced (what a hamzah written as a letter does to the rasm)."""
    if len(b) == len(a):
        return sum(x != y for x, y in zip(a, b)) == 1
    return len(b) == len(a) + 1 and any(b[:k] + b[k + 1:] == a for k in range(len(b)))


def unkept(rawi: str, ref: str, mm=None) -> list[tuple[str, str]]:
    """(slot, text) of every text the rāwī reads (default and each switch: checks.candidates) whose rasm is Ḥafṣ's with one
    letter added or replaced, where Ḥafṣ's word has a hamzah."""
    from checks.candidates import candidates
    mm = mm or m()
    hafs = {w.slot: w.hafs for w in mm.read(rawi, ref, stop=False)}
    out = []
    for slot, texts in candidates(mm, rawi, ref).items():
        h = hafs.get(slot)
        if h and any(c in h for c in "\u0621\u0623\u0625\u0624\u0626\u0654\u0655") and slot not in FARSH:
            out += [(slot, t) for t in sorted(texts) if one_letter(rasm(h), rasm(t))]
    return out


FARSH = {"12:56:9", "12:76:28"}   # (farsh: the first letter, a yāʾ or a nūn, not the hamzah)


class EveryReading(unittest.TestCase):
    """Every text the twenty ruwāt read at the hamzah words of these passages keeps the rasm (a broken input: the letter
    written whole, as before)."""
    REFS = ("12", "21:99", "26:4", "9:44", "70:13", "2:13", "2:31")

    def test_kept(self):
        from mushaf_model.sources import RUWAT
        bad = [(r, *x) for r in RUWAT for ref in self.REFS for x in unkept(r, ref)]
        self.assertEqual(bad, [])

    def test_the_old_writing_is_caught(self):
        from mushaf_model import hamz, records
        with mock.patch.object(hamz, "_as_letter", whole), records.fresh():
            mm = Mushaf()
            bad = {(r, s) for r, ref in (("bazzi", "2:13"), ("susi", "12:5"), ("susi", "12:76"), ("warsh", "9:44"),
                                         ("bazzi", "21:99"), ("ibn_jammaz", "70:13")) for s, _ in unkept(r, ref, mm)}
        self.assertEqual(bad, {("bazzi", "2:13:13"), ("susi", "12:5:5"), ("susi", "12:76:5"), ("susi", "12:76:10"),
                               ("warsh", "9:44:2"), ("bazzi", "21:99:4"), ("ibn_jammaz", "70:13:3")})


if __name__ == "__main__":
    unittest.main()


MADDAH = "ٓ"


class NoMaddOnTheSmallLetter(unittest.TestCase):
    """The small letter over a kept seat writes the seat's reading, its vowel on the seat: it is no madd letter, so no madd
    rule puts a maddah on it (rules.madd_letter). al-Dūrī's 2:235:10, a yāʾ on the alif before a sākin wāw."""

    def test_no_maddah(self):
        for rawi, slot in (("duri_abuamr", "2:235:10"), ("susi", "12:76:5"), ("bazzi", "2:13:13")):
            w = read_word(m(), rawi, slot)
            self.assertNotIn(MADDAH, w.text, (rawi, slot))

    def test_the_broken_input_is_caught(self):
        """madd_letter as before 2026-12-17 (the small letter over a seat read as a madd letter): the maddah comes back."""
        from mushaf_model import records, rules
        old = rules.madd_letter

        def before(segs, j):
            s = segs[j]
            if s.attached and "from_hamzah" in s.tags and s.small in ("high_ya",):
                return True
            return old(segs, j)
        with mock.patch.object(rules, "madd_letter", before), records.fresh():
            w = read_word(Mushaf(), "duri_abuamr", "2:235:10")
        self.assertIn(MADDAH, w.text)
