"""The rukūʿ marks in the page view (render/ruku_marks.py, page view schema 4 `ruku`): an edition mark set, the same for
every rāwī, from data/layout/ruku_indopak13.json."""
import unittest

from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import words
from mushaf_model.api import Mushaf
from render import numbering
from render import page as P
from render import ruku_marks as R


class RukuMarks(unittest.TestCase):
    def test_one_mark_per_rukuc_on_a_spine_word(self):
        m = R.by_word()
        self.assertEqual(len(m), 558)
        w = set(words())
        self.assertTrue(all(x in w for x in m))
        self.assertEqual(m["2:46:8"], {"in_surah": 5, "ayat": 7, "in_juz": 5})
        self.assertEqual(m["1:7:9"], {"in_surah": 1, "ayat": 7, "in_juz": None})

    def test_view_field(self):
        f = R.view_field(["2:46:7", "2:46:8", "2:47:1"])
        self.assertEqual(f, {"set": "indopak13", "file": "ruku_indopak13.json",
                             "marks": {"2:46:8": {"in_surah": 5, "ayat": 7, "in_juz": 5}}})
        self.assertEqual(R.view_field(["2:47:1"])["marks"], {})

    def test_every_rukuc_word_is_an_ayah_end_of_every_printed_count(self):
        """The report's finding: no rāwī's count lacks an āyah end at a rukūʿ's place (so every small ع stands over an
        āyah end today; the drawing still handles a word with none)."""
        res = R.not_ayah_ends()
        self.assertEqual(res["hafs_check"], [])
        self.assertEqual({tuple(g["count"]) for g in res["groups"]}, {("madani2",), ("makki",), ("madani1",)})
        self.assertEqual(set(R.differing_ruwat()), {"warsh", "qalun", "bazzi", "qunbul", "duri_abuamr", "susi"})
        for g in res["groups"]:
            self.assertEqual(g["places"], [], g["ruwat"])
            for r in g["ruwat"]:
                self.assertTrue(set(R.by_word()) <= numbering.ends(r), r)

    def test_page_view_carries_it_for_every_rawi_alike(self):
        m = Mushaf()
        lines = P.page_lines(7)
        vs = [P.view(m, r, lines, page=7) for r in ("hafs", "warsh", "khallad")]
        self.assertTrue(all(v["schema"] == 5 for v in vs))
        self.assertEqual(vs[0]["ruku"], vs[1]["ruku"])
        self.assertEqual(vs[0]["ruku"], vs[2]["ruku"])
        self.assertEqual(sorted(vs[0]["ruku"]["marks"]), ["2:39:10", "2:46:8"])
        self.assertIn("2:39:10", R.by_word())
        self.assertEqual([v["rawi"] for v in vs], ["hafs", "warsh", "khallad"])   # (three different readers' views)
        self.assertEqual({v["page"] for v in vs}, {7})
        self.assertEqual(len(RUWAT), 20)
        self.assertEqual(sorted(set(RUWAT) & {"hafs", "warsh", "khallad"}), ["hafs", "khallad", "warsh"])


if __name__ == "__main__":
    unittest.main()
