"""Abū Jaʿfar's sakt on the openings (idah 188; budur 16, 114, 197 …): every opening, a single letter too, the small sīn on
every letter, the last included, after its maddah and before a pause sign (usul_problems sakt_huruf_openings, the thaw of
2026-12-04)."""
import unittest

from mushaf_core.text import clusters
from mushaf_model.api import Mushaf


M = Mushaf()


def word(rawi, slot, stop=False):
    su, ay = slot.split(":")[:2]
    return next(w for w in M.read(rawi, f"{su}:{ay}", stop=stop) if w.slot == slot)


def _core(cl):
    """A cluster without its pause signs."""
    return "".join(c for c in cl if c not in PAUSE)


def cats(w):
    return {r.cat: r.chosen for r in w.rules}


SIN, MADDAH = "ۜ", "ٓ"
PAUSE = set("\u06d6\u06d7\u06d8\u06d9\u06da\u06db\u06de\u06e9")  # not U+06DC, the sign of sakt

OPENINGS = ["2:1:1", "3:1:1", "7:1:1", "10:1:1", "11:1:1", "12:1:1", "13:1:1", "14:1:1", "15:1:1", "19:1:1", "20:1:1", "26:1:1",
            "27:1:1", "28:1:1", "29:1:1", "30:1:1", "31:1:1", "32:1:1", "36:1:1", "38:1:1", "40:1:1", "41:1:1", "42:1:1", "42:2:1",
            "43:1:1", "44:1:1", "45:1:1", "46:1:1", "50:1:1", "68:1:1"]


class Sakt(unittest.TestCase):
    @staticmethod
    def found():
        """Every slot of the spine whose base word the sakt_huruf rule finds (hamz.find_sakt_huruf on the base word, Ḥafṣ's
        text: the whole spine; reading all of Ibn Wardān's sūrahs through the API takes minutes)."""
        import types

        from mushaf_core.spine import words
        from mushaf_model import base, hamz
        return {s for s in words() if hamz.find_sakt_huruf(types.SimpleNamespace(word=base._base(s)))}

    def test_detector_finds_the_thirty(self):
        self.assertEqual(self.found(), set(OPENINGS))

    def test_detector_broken_input(self):
        """Planted: the old detector's kind of fault, every āyah's first word taken for an opening; the thirty no longer hold."""
        from unittest import mock

        from mushaf_model import base
        base._base.cache_clear()
        try:
            with mock.patch.object(base, "_is_fawatih", lambda slot, w: slot.endswith(":1")):
                self.assertNotEqual(self.found(), set(OPENINGS))
        finally:
            base._base.cache_clear()

    def test_every_letter_the_last_too(self):
        for s in OPENINGS:
            for rawi in ("ibn_wardan", "ibn_jammaz"):
                w = word(rawi, s)
                letters = [c for c in clusters(w.text) if _core(c)]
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
