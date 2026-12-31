"""Each rāwī's āyah ends and numbers (data/layout/numbering.yaml), against KFGQPC's own prints. They are the engine's, the
ones it draws the pages with; that a page has them at their words is held in engine/tests/page.rs."""
import unittest
from collections import Counter
from unittest import mock

from mushaf_core import counts as C
from mushaf_core.spine import wid, words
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
        with mock.patch.object(N, "drawn", self.without_overrides):
            N.verses.cache_clear()
            self.assertEqual(N.verses("ruways")["38:85:1"], N.verses("ruways")["38:84:4"])
        N.verses.cache_clear()

    @staticmethod
    def without_overrides(rawi: str, real=N.drawn) -> dict:
        """The engine's answer had it left out the overrides of numbering.yaml."""
        a, ends, last = real(rawi), {}, Counter()
        for s in sorted(set(a["ends"]) ^ {o["slot"] for o in N.entry(rawi).get("overrides") or []}, key=wid):
            last[wid(s)[0]] += 1
            ends[s] = last[wid(s)[0]]
        return {**a, "ends": ends}

    @staticmethod
    def not_by_the_table(rawi: str) -> tuple[set, list]:
        """The ends that are not his count's (data/counts.yaml) with his overrides, and those not numbered from 1 on in their sūrah."""
        want = C.ends(N.count(rawi)) ^ {o["slot"] for o in N.entry(rawi).get("overrides") or []}
        last, odd = Counter(), []
        for s, n in N.numbers(rawi).items():
            last[wid(s)[0]] += 1
            if n != last[wid(s)[0]]:
                odd.append(s)
        return want ^ N.ends(rawi), odd

    def test_the_ends_of_all_twenty_by_the_table(self):
        """Every end and number: for the twelve no print shows an end the engine moves, and their totals can hide it."""
        self.assertEqual(len(N.table()["ruwat"]), 20)
        for r in N.table()["ruwat"]:
            with self.subTest(r):
                self.assertEqual(self.not_by_the_table(r), (set(), []))
        a = N.drawn("hisham")      # planted: an end one word early, the total the same; then a number skipped
        moved = {("2:5:7" if s == "2:5:8" else s): n for s, n in a["ends"].items()}
        for ends, want in ((moved, ({"2:5:7", "2:5:8"}, [])), ({**a["ends"], "114:6:3": 9}, (set(), ["114:6:3"]))):
            with mock.patch.object(N, "drawn", lambda r, ends=ends: {**a, "ends": ends}):
                self.assertEqual(self.not_by_the_table("hisham"), want)

    def test_planted_loss_of_the_overrides(self):
        """What is held to the prints is the engine's answer: one that leaves the overrides out is named, place by place."""
        with mock.patch.object(N, "drawn", self.without_overrides):
            for r in self.PRINTED:
                with self.subTest(r):
                    p, sides = N.proof(r), {o["slot"]: o["end"] for o in N.entry(r).get("overrides") or []}
                    self.assertEqual(p["missing"], sorted((s for s, end in sides.items() if end), key=wid))
                    self.assertEqual(p["extra"], sorted((s for s, end in sides.items() if not end), key=wid))
                    self.assertEqual(bool(p["renumbered"]), bool(sides))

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
                self.assertEqual(Counter(wid(w)[0] for w in N.numbers(r)), {s: len(v) for s, v in verses.items()})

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
