"""The agreed idghām of two like letters across words, the first sākin (wafi 134-135), where a reading's word before
ends otherwise than Ḥafṣ's. Ḥafṣ's text writes the merge (the next word's first letter doubled, tag merged_before):

- where the reading's word before ends vowelled, nothing merges and the doubling goes (`idgham.find_unmerged`): 25:10:15
  read with rafʿ by Ibn Kathīr, Shuʿbah and Ibn ʿĀmir (wafi 330), so 25:10:16 is not doubled (al-Bazzī's print and
  ʿĀṣim's print with Shuʿbah in the margin, p. 360); al-Sūsī reads it jazm and keeps the merge, and his idghām kabīr of
  the word after stays;
- where it ends sākin on the same letter, the merge is written (`idgham.find_mithlayn`): Abū Jaʿfar's 20:39:20 (idah
  309, its note 4) into 20:39:21.

The broken input: the two rules taken out of the strata, each fault comes back. No Arabic word is typed here: words
come from the spine and the engine.
"""
import unittest

from mushaf_model.text import DAMMA, FATHA, KASRA, SHADDA, SUKUN, letters

RAF = ("bazzi", "qunbul", "shuba", "hisham", "ibn_dhakwan")
KEEP = ("hafs", "susi", "duri_abuamr", "warsh", "qalun", "khalaf_an_hamzah")
ABU_JAFAR = ("ibn_wardan", "ibn_jammaz")
SUKUNS = (SUKUN, "ْ")


def texts(rawi: str, slots: tuple, broken: bool = False) -> list[str]:
    """The words at `slots` (consecutive) as the rāwī reads them joined, strata a-e with his first values. `broken`:
    without the two rules."""
    from mushaf_model.rules import RULES, Passage, run
    from mushaf_model.statements import Params
    from mushaf_model.write import write
    from tests.test_model_waqf import _rawi_word
    ws = [_rawi_word(rawi, s).copy() for s in slots]
    rs = [r for r in RULES if r.stratum != "f" and not (broken and r.name in ("unmerged", "mithlayn"))]
    run(Passage(ws, set()), Params(rawi, list(slots), {}, words=ws), rs)
    return [write(w) for w in ws]


def doubled(text: str) -> bool:
    return SHADDA in letters(text)[0]


def vowelled_end(text: str) -> bool:
    return bool(set(letters(text)[-1][1:]) & {"َ", "ُ", "ِ"})


def sakin_end(text: str) -> bool:
    return bool(set(letters(text)[-1][1:]) & set(SUKUNS))


class Unmerged(unittest.TestCase):
    SLOTS = ("25:10:15", "25:10:16", "25:10:17")

    def test_the_spine_merges(self):
        from mushaf_model.base import base
        self.assertIn("merged_before", base(self.SLOTS[1])[0].tags)

    def test_rafa_leaves_the_next_word_undoubled(self):
        for r in RAF:
            a, b, _ = texts(r, self.SLOTS)
            self.assertTrue(vowelled_end(a), r)
            self.assertFalse(doubled(b), r)

    def test_jazm_keeps_the_merge(self):
        for r in KEEP:
            a, b, _ = texts(r, self.SLOTS)
            self.assertFalse(vowelled_end(a), r)
            self.assertTrue(doubled(b), r)

    def test_susi_kabir_after_it_stays(self):
        _, _, c = texts("susi", self.SLOTS)
        self.assertTrue(doubled(c))

    def test_api(self):
        from tests.test_listed_entries import word
        for r in RAF:
            self.assertFalse(doubled(word(r, self.SLOTS[1]).text), r)
        self.assertTrue(doubled(word("susi", self.SLOTS[1]).text))

    def test_broken_input_caught(self):
        for r in RAF:
            self.assertTrue(doubled(texts(r, self.SLOTS, broken=True)[1]), r)


class Mithlayn(unittest.TestCase):
    SLOTS = ("20:39:20", "20:39:21")

    def test_sakin_merges(self):
        for r in ABU_JAFAR:
            a, b = texts(r, self.SLOTS)
            self.assertFalse(sakin_end(a), r)
            self.assertTrue(doubled(b), r)

    def test_others_unchanged(self):
        for r in ("hafs", "ruways"):
            a, b = texts(r, self.SLOTS)
            self.assertTrue(vowelled_end(a), r)
            self.assertFalse(doubled(b), r)

    def test_broken_input_caught(self):
        for r in ABU_JAFAR:
            a, b = texts(r, self.SLOTS, broken=True)
            self.assertTrue(sakin_end(a), r)
            self.assertFalse(doubled(b), r)

    def test_hamzah_word_left(self):
        """65:4:1's yāʾ put for a hamzah, sākin before a yāʾ, keeps its izhār (wafi 58 gives both; not taken here)."""
        for r in ("bazzi", "duri_abuamr", "susi"):
            a, b = texts(r, ("65:4:1", "65:4:2"))
            self.assertTrue(sakin_end(a), r)
            self.assertFalse(doubled(b), r)


if __name__ == "__main__":
    unittest.main()
