"""Abū Jaʿfar's sakt on the openings (idah 188; budur 16, 114, 197 …): every opening, a single letter too, the small sīn on
every letter, the last included, after its maddah and before a pause sign (usul_problems sakt_huruf_openings, the thaw of
2026-12-04)."""
import unittest

from mushaf_data import usul
from mushaf_data.api import Mushaf
from mushaf_data.spine import words


M = Mushaf()


def word(rawi, slot, stop=False):
    su, ay = slot.split(":")[:2]
    return next(w for w in M.read(rawi, f"{su}:{ay}", stop=stop) if w.slot == slot)


def cats(w):
    return {r.cat: r.chosen for r in w.rules}


def occs(pairs):
    return {(o.cat, o.word) for o in usul._detect(pairs)}


SIN, MADDAH = "ۜ", "ٓ"

OPENINGS = ["2:1:1", "3:1:1", "7:1:1", "10:1:1", "11:1:1", "12:1:1", "13:1:1", "14:1:1", "15:1:1", "19:1:1", "20:1:1", "26:1:1",
            "27:1:1", "28:1:1", "29:1:1", "30:1:1", "31:1:1", "32:1:1", "36:1:1", "38:1:1", "40:1:1", "41:1:1", "42:1:1", "42:2:1",
            "43:1:1", "44:1:1", "45:1:1", "46:1:1", "50:1:1", "68:1:1"]


class Sakt(unittest.TestCase):
    def test_detector_finds_the_thirty(self):
        w = words()
        found = {s for s in w if ("sakt_huruf", s) in occs([(s, w[s])])}
        self.assertEqual(found, set(OPENINGS))

    def test_detector_broken_inputs(self):
        # (the old detector: every letter with a maddah or a bare alif; طه has neither, صٓ is one letter)
        self.assertIn(("sakt_huruf", "20:1:1"), occs([("20:1:1", "طه")]))
        self.assertIn(("sakt_huruf", "38:1:1"), occs([("38:1:1", "صٓۚ")]))
        self.assertNotIn(("sakt_huruf", "2:2:1"), occs([("2:2:1", "ذَٰلِكَ")]))   # a vowelled first word
        self.assertNotIn(("sakt_huruf", "2:2:3"), occs([("2:2:3", "طه")]))       # not an āyah's first word

    def test_every_letter_the_last_too(self):
        for s in OPENINGS:
            for rawi in ("ibn_wardan", "ibn_jammaz"):
                w = word(rawi, s)
                letters = [c for c in usul.clusters(w.text) if usul._core(c)]
                self.assertTrue(all(SIN in c for c in letters), (rawi, s, w.text))
                self.assertEqual(cats(w).get("sakt_huruf"), "sakt")

    def test_sin_over_the_maddah_before_the_pause(self):
        self.assertEqual(word("ibn_wardan", "2:1:1").text, "ا" + SIN + "ل" + MADDAH + SIN + "م" + MADDAH + SIN)
        self.assertEqual(word("ibn_wardan", "10:1:1").text, "اۜلٓۜرۜۚ")          # the sīn before the pause sign
        w = next(w for w in M.read("ibn_wardan", "3:1-2") if w.slot == "3:2:1")
        self.assertEqual(w.text[:2], "\u0623\u064e")                            # الم الله: the hamzah cut (budur 58)

    def test_others_unchanged(self):
        for rawi in ("hafs", "warsh", "susi", "ruways"):
            for s in ("10:1:1", "19:1:1", "26:1:1", "36:1:1"):
                self.assertNotIn(SIN, word(rawi, s).text, (rawi, s))
        self.assertIn("ٜ", word("warsh", "10:1:1").text)                    # imala_fawatih_ra: Warsh's taqlīl
        self.assertEqual(cats(word("hafs", "26:1:1")).get("idgham_saghir_word"), "idgham")
        self.assertEqual(cats(word("ibn_wardan", "26:1:1")).get("idgham_saghir_word"), "izhar")


if __name__ == "__main__":
    unittest.main()
