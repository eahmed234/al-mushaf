"""The rukūʿ marks of the 13-line Indo-Pak scan (render/ruku.py, render/ruku_marks.py,
data/layout/ruku_indopak13.json)."""
import json
import unittest

from mushaf_core.paths import SPINE
from mushaf_core.spine import words
from render import numbering, ruku as R, ruku_marks as RM


spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


def data() -> dict:
    return json.loads(R.OUT.read_text(encoding="utf-8"))


@spine
class Ruku(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = data()
        cls.probs, cls.rep = R.problems(cls.d)
        cls.open, cls.stale = R.settle(cls.d)

    def test_every_check_passes_or_is_a_known_peculiarity(self):
        self.assertEqual(self.open, [])
        self.assertEqual(self.stale, [])

    def test_known_entries_name_their_page(self):
        for k in self.d["known"]:
            self.assertTrue(2 <= k["page"] <= R.NPAGES and k["what"], k)

    def test_114_bands_and_marks_match_their_counts(self):
        self.assertEqual([b["surah"] for b in self.d["surahs"]], list(range(1, 115)))
        legible = {b["surah"] for b in self.d["surahs"] if b["rukuat"] is not None}
        self.assertEqual(legible, set(range(1, 115)) - {2})  # al-Baqarah's count is not legible (known)
        marks = sum(1 for r in self.d["ruku"] if int(r["end"].split(":")[0]) in legible)
        self.assertEqual(marks, self.rep["band_rukuat"])
        self.assertEqual(self.rep["ruku"], 558)

    def test_thirty_juz(self):
        self.assertEqual(list(self.rep["per_juz"]), list(range(1, 31)))

    def test_every_end_is_an_ayah_end_of_the_spine(self):
        sp = R.spine_ayat()
        for r in self.d["ruku"]:
            s, a = map(int, r["end"].split(":"))
            self.assertEqual(sp[s][a], r["word"], r)

    def test_entries_are_in_order_and_cite_a_page_and_line(self):
        keys = [(r["page"], r["line"]) for r in self.d["ruku"]]
        self.assertEqual(keys, sorted(keys))
        for r in self.d["ruku"]:
            self.assertTrue(2 <= r["page"] <= R.NPAGES and 1 <= r["line"] <= 13, r)

    def test_source_is_named(self):
        s = self.d["source"]
        self.assertEqual((s["file"], s["pages"]), ("sources/indopak13/complete_quran_13line.pdf", 848))
        self.assertEqual(len(s["sha256"]), 64)
        self.assertTrue(s["not_established"])


class RukuMarks(unittest.TestCase):
    def test_one_mark_per_rukuc_on_a_spine_word(self):
        m = RM.by_word()
        self.assertEqual(len(m), 558)
        w = set(words())
        self.assertTrue(all(x in w for x in m))
        self.assertEqual(m["2:46:8"], {"in_surah": 5, "ayat": 7, "in_juz": 5})
        self.assertEqual(m["1:7:9"], {"in_surah": 1, "ayat": 7, "in_juz": None})

    def test_every_rukuc_word_is_an_ayah_end_of_every_count(self):
        """The report's finding: no rāwī's count lacks an āyah end at a rukūʿ's place (so every small ع stands over an
        āyah end today; the drawing still handles a word with none)."""
        res = RM.not_ayah_ends()
        self.assertEqual(res["hafs_check"], [])
        self.assertEqual({tuple(g["count"]) for g in res["groups"]}, {("madani2",), ("makki",), ("madani1",), ("dimashqi",), ("basri",)})
        self.assertEqual(set(RM.differing_ruwat()), {"warsh", "qalun", "bazzi", "qunbul", "duri_abuamr", "susi",
                                                     "hisham", "ibn_dhakwan", "ibn_wardan", "ibn_jammaz", "ruways", "rawh"})
        for g in res["groups"]:
            self.assertEqual(g["places"], [], g["ruwat"])
            for r in g["ruwat"]:
                self.assertTrue(set(RM.by_word()) <= numbering.ends(r), r)


if __name__ == "__main__":
    unittest.main()
