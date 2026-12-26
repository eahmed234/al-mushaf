"""The ḥizb and sajdah places per rāwī (render/marks.py, data/layout/signs.json), from KFGQPC's prints."""
import json
import unittest
from unittest import mock

from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import words
from render import marks as M

from .needs import sources


@sources
class Signs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.proof = M.build()

    def test_file_is_a_fresh_build(self):
        self.assertEqual(json.loads(M.OUT.read_text(encoding="utf-8")), self.data)

    def test_hafs_print_equals_the_spine(self):
        self.assertEqual(self.proof["hafs_equals_spine"], {"hizb": True, "sajdah": True, "overline": True})
        sp = M.spine_signs()
        self.assertEqual((len(sp["hizb"]), len(sp["sajdah"]), len(sp["overline"])), (199, 15, 26))

    def test_every_sign_of_every_print_is_placed(self):
        for r, p in self.proof["prints"].items():
            self.assertEqual(p["counts"], p["raw"], r)
            self.assertEqual(p["uncertain"], [], r)

    def test_the_signs_held_are_the_prints_and_not_drawn(self):
        """Warsh's v3.0 has two sajdahs that wait for a ruling, Qālūn's one: they are in the print, counted, and not on the page."""
        held = {f: h["sajdah"] for f, h in M.HELD.items()}
        self.assertEqual(held, {"kfgqpc/official/warsh-3.0.zip": ["84:21:6", "96:19:5"], "kfgqpc/official/qalun-3.0.zip": ["53:62:3"]})
        for r, n in (("warsh", 13), ("qalun", 12)):
            p = self.proof["prints"][r]
            self.assertEqual(p["raw"]["sajdah"], n)
            self.assertFalse(set(held[p["file"]]) & set(M.signs(r)["sajdah"]))
        self.assertEqual({r for r, p in self.proof["prints"].items() if p["held"]}, {"warsh", "qalun"})

    def test_planted_hold_where_the_print_has_no_sign(self):
        with mock.patch.object(M, "HELD", {"kfgqpc/official/warsh-3.0.zip": {"sajdah": ["2:2:1"]}}), \
                self.assertRaisesRegex(SystemExit, "held sajdah at 2:2:1, where the print has none"):
            M.build()

    def test_every_rawi_has_a_print_and_slots_are_spine_words(self):
        w = words()
        self.assertEqual(set(self.data["ruwat"]), set(RUWAT))
        own = {r for r, e in self.data["ruwat"].items() if e["own"]}
        self.assertEqual(own, {"hafs", "shuba", "warsh", "qalun", "bazzi", "qunbul", "duri_abuamr", "susi"})
        for f, p in self.data["prints"].items():
            for k in M.KINDS:
                self.assertTrue(all(s in w for s in p[k]), (f, k))

    def test_counts_per_print(self):
        n = {r: (len(M.signs(r)["hizb"]), len(M.signs(r)["sajdah"]), len(M.signs(r)["overline"])) for r in RUWAT}
        self.assertEqual(n["hafs"], (199, 15, 26))
        self.assertEqual(n["warsh"], (435, 11, 0))
        self.assertEqual(n["qalun"], (437, 11, 0))
        self.assertEqual(n["susi"], (433, 15, 26))
        self.assertEqual(n["khallad"], n["hafs"])


if __name__ == "__main__":
    unittest.main()
