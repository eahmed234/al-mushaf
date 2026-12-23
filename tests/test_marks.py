"""The ḥizb and sajdah places per rāwī (render/marks.py, data/layout/signs.json), from KFGQPC's prints."""
import json
import unittest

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
        self.assertEqual(n["warsh"], (434, 11, 0))
        self.assertEqual(n["qalun"], (440, 11, 0))
        self.assertEqual(n["susi"], (433, 15, 26))
        self.assertEqual(n["khallad"], n["hafs"])


if __name__ == "__main__":
    unittest.main()
