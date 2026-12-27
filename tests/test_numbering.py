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
        self.assertEqual({r for r in N.table()["ruwat"] if r not in self.PRINTED}, {r for r, *_ in self.PAGES})

    # The twelve KFGQPC does not print: the count of the qāriʾ's city, its āyāt, and the places where the books name him on the
    # other side than the count's default (ruled 2026-12-26; the pages are in the data file).
    PAGES = [(r, count, total, sides) for ruwat, count, total, sides in (
        (("hisham", "ibn_dhakwan"), "dimashqi", 6226, {}),
        (("khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ishaq", "idris"), "kufi", 6236, {}),
        (("ibn_wardan", "ibn_jammaz"), "madani1", 6214,
         {"3:92:7": False, "3:97:5": True, "37:167:3": False, "67:9:5": False, "80:24:4": False, "81:26:2": False}),
        (("ruways", "rawh"), "basri", 6205, {"38:84:4": True})) for r in ruwat]

    def test_the_twelve_by_their_own_city(self):
        for r, count, total, sides in self.PAGES:
            with self.subTest(r):
                self.assertEqual((N.count(r), len(N.ends(r))), (count, total))
                self.assertEqual({s: s in N.ends(r) for s in sides}, sides)
                changed = {o["slot"]: o["end"] for o in N.entry(r).get("overrides") or []}
                self.assertEqual(changed, {s: v for s, v in sides.items() if (s in C.ends(count)) != v})   # no override idle or missing
                self.assertTrue(N.entry(r)["pages"])
        self.assertEqual(N.verses("ruways")["38:85:1"], N.verses("ruways")["38:84:4"] + 1)   # a planted loss of the override is seen:
        with mock.patch.object(N, "ends", lambda r: frozenset(C.ends(N.count(r)))):
            N.numbers.cache_clear(); N.verses.cache_clear()
            self.assertEqual(N.verses("ruways")["38:85:1"], N.verses("ruways")["38:84:4"])
        N.numbers.cache_clear(); N.verses.cache_clear()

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
        for r, slot, end in (("qunbul", "78:40:4", True), ("bazzi", "91:14:2", False),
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
