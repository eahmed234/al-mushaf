"""Abū Jaʿfar's رؤيا in all seven places: the sākin hamzah made a wāw, the wāw a yāʾ, merged into the yāʾ after it (idah
104: every form of the word, with and without the article; budur 160, 187; his print p236, 240, 247, 288, 450, 514):
`ibdal_idgham`, in waṣl and at a stop. al-Sūsī keeps the wāw apart (budur 160, 187). تؤوي 33:51:5 and تؤويه 70:13:3 are
not merged (idah 104). No Arabic word is typed here: words come from the spine and the engine.
"""
import unittest

from mushaf_model.text import SUKUN
from tests.test_listed_entries import m, rule, word

SLOTS = ("12:5:5", "12:43:20", "12:43:23", "12:100:12", "17:60:10", "37:105:3", "48:27:5")
BOTH = ("ibn_wardan", "ibn_jammaz")
YA, SHADDA, SMALL_WAW = "ي", "ّ", "ۥ"


def merged(text: str, hafs: str) -> bool:
    """`text` is Ḥafṣ's word with its hamzah and sukūn gone and the yāʾ after them doubled."""
    cut = "ء" + SUKUN + YA
    k = hafs.index(cut)
    want = hafs[:k] + YA + SHADDA + hafs[k + len(cut):]
    return text.replace("ٓ", "") == want.replace("ٓ", "")   # (the munfaṣil's madd sign at 37:105:3)


class Ruya(unittest.TestCase):
    def test_every_place_of_the_word(self):
        """SLOTS are all the words of the muṣḥaf written rāʾ, ḍammah, hamzah on the line, sukūn, yāʾ."""
        import re
        got = [w.slot for su in range(1, 115) for w in m().read("hafs", str(su))
               if re.search("ر[ُّ]+ء" + SUKUN + YA, w.text)]
        self.assertEqual(tuple(got), SLOTS)

    def test_merged(self):
        for r in BOTH:
            for s in SLOTS:
                w = word(r, s)
                self.assertTrue(merged(w.text, w.hafs), (r, s))
                self.assertEqual(rule(w, "ibdal_sakin_ayn").chosen, "ibdal_idgham", (r, s))

    def test_merged_at_a_stop(self):
        from mushaf_model.rules import RULES, Passage, run
        from mushaf_model.statements import Params
        from mushaf_model.write import write
        from tests.test_model_waqf import _rawi_word
        for r in BOTH:
            for s in SLOTS:
                w = _rawi_word(r, s)
                run(Passage([w], {0}), Params(r, [s], {}, words=[w]), [x for x in RULES if x.stratum != "f"])
                self.assertIn(YA + SHADDA, write(w), (r, s))
                self.assertNotIn("ء", write(w), (r, s))

    def test_the_old_reading_is_caught(self):
        """The broken input: al-Sūsī's reading, the wāw kept, is what Abū Jaʿfar's was before 2026-12-17."""
        for s in SLOTS:
            w = word("susi", s)
            self.assertIn(SMALL_WAW, w.text, s)
            self.assertFalse(merged(w.text, w.hafs), s)

    def test_the_iwa_words_are_not_merged(self):
        for r in BOTH:
            for s in ("33:51:5", "70:13:3"):
                got = [x.chosen for x in word(r, s).rules if x.cat.startswith("ibdal_sakin")]
                self.assertEqual(got, ["ibdal"], (r, s))


if __name__ == "__main__":
    unittest.main()
