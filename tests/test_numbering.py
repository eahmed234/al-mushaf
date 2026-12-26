"""Each rāwī's āyah ends and numbers (render/numbering.py, data/layout/numbering.yaml), against KFGQPC's own prints. The
ends the pages draw are held in engine/tests/page.rs."""
import unittest
from unittest import mock

from mushaf_core import counts as C
from mushaf_core.spine import words
from render import numbering as N

from .needs import sources


@sources
class Numbering(unittest.TestCase):
    PRINTED = {"hafs": "kufi", "shuba": "kufi", "warsh": "madani2", "qalun": "madani2", "bazzi": "makki",
               "qunbul": "makki", "duri_abuamr": "madani1", "susi": "madani1"}

    def test_mapping_is_derived_from_the_prints(self):
        for r, want in self.PRINTED.items():
            with self.subTest(r):
                self.assertEqual(N.count(r), want)
                self.assertEqual(N.derive(r)["best"], want)
        others = [r for r in N.table()["ruwat"] if r not in self.PRINTED]
        self.assertEqual(len(others), 12)
        for r in others:
            self.assertEqual((N.count(r), N.entry(r).get("ruling")), ("kufi", "none"))
            self.assertEqual(N.ends(r), N.ends("hafs"))

    def test_numbers_equal_the_prints(self):
        """Every verse end and number of the eight equals KFGQPC's."""
        for r in self.PRINTED:
            with self.subTest(r):
                k = N.kfgqpc_ends(r)
                self.assertEqual((k["uncertain"], k["tiling"]), ([], []))
                self.assertEqual(N.proof(r), {"missing": [], "extra": [], "renumbered": []})

    def test_planted_verse_end(self):
        """A verse end the data has and the print has not, and the numbers after it, are named."""
        with mock.patch.object(N, "numbers", lambda r, real=N.numbers("hafs"): {**real, "1:7:3": 7, "1:7:9": 8}):
            self.assertEqual(N.proof("hafs"), {"missing": [], "extra": ["1:7:3"], "renumbered": ["1:7:9"]})

    def test_last_verse_of_every_surah(self):
        for r in self.PRINTED:
            with self.subTest(r):
                verses = N.kfgqpc_verses(r)
                self.assertEqual(sorted(verses), list(range(1, 115)))
                self.assertEqual(N.surah_totals(r), {s: len(v) for s, v in verses.items()})

    def test_khulf_overrides_follow_the_print(self):
        for r, slot, end in (("bazzi", "73:15:11", True), ("qunbul", "78:40:4", True), ("bazzi", "91:14:2", False),
                             ("duri_abuamr", "3:92:7", True), ("susi", "3:97:5", False), ("susi", "67:9:5", True)):
            with self.subTest(r=r, slot=slot):
                self.assertNotEqual(slot in C.ends(N.count(r)), end)        # the table's default is the other side
                self.assertEqual(slot in N.ends(r), end)
                self.assertEqual(slot in N.kfgqpc_ends(r)["ends"], end)

    def test_the_verse_of_a_word(self):
        """In the rāwī's own numbering, not the slot's (Ḥafṣ's): Warsh's verse 1 of al-Baqarah ends at 2:2:7."""
        self.assertEqual((N.verses("warsh")["2:2:1"], N.verses("hafs")["2:2:1"]), (1, 2))
        # al-Sūsī: 2:219:17 ends a verse of his, so 2:219:26 is in his next one
        self.assertEqual(N.verses("susi")["2:219:26"], N.verses("susi")["2:219:17"] + 1)
        self.assertEqual(len(N.verses("warsh")), len(words()))


if __name__ == "__main__":
    unittest.main()
