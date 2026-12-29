"""The juzʾ and quarter marks of the 13-line Indo-Pak scan (render/juz_quarters.py,
data/layout/juz_quarters_indopak13.json)."""
import copy
import unittest
from unittest import mock

from render import juz_quarters as Q
from tests import needs


@needs.sources
class JuzQuarters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.layout, cls.ruku = Q.load()
        cls.kfgqpc = Q.kfgqpc_starts()
        cls.rows = Q.rows_of_words(cls.layout, Q.ORNATE)     # (the same for every copy of the data: laid once)

    def broken(self, change):
        """The problems of a copy of the data with `change` made to it."""
        d = copy.deepcopy(self.d)
        change(d)
        with mock.patch.object(Q, "rows_of_words", return_value=self.rows):
            return Q.problems(d, self.layout, self.ruku, self.kfgqpc)

    def mark(self, d, juz, mark):
        return next(m for m in d["marks"] if (m["juz"], m["mark"]) == (juz, mark))

    def assertCaught(self, change, said):
        probs = self.broken(change)
        self.assertTrue(any(said in p for p in probs), probs)

    def test_the_file_passes(self):
        self.assertEqual(self.broken(lambda d: None), [])

    def test_a_mark_out_of_order_is_caught(self):
        def swap(d):
            a, b = self.mark(d, 3, "rub"), self.mark(d, 3, "nisf")
            a["at"], b["at"] = b["at"], a["at"]
        self.assertCaught(swap, "out of order")

    def test_a_place_not_on_its_line_is_caught(self):
        self.assertCaught(lambda d: self.mark(d, 5, "rub").update(line=8), "the mark is at p(120, 8)")
        self.assertCaught(lambda d: self.mark(d, 5, "juz").update(line=2), "begins at p(113, 1)")

    def test_an_unknown_id_is_caught(self):
        self.assertCaught(lambda d: self.mark(d, 1, "nisf").update(mark="hizb"), "unknown id hizb")

    def test_a_missing_juz_is_caught(self):
        self.assertCaught(lambda d: d.update(marks=[m for m in d["marks"] if m["juz"] != 12]), "juzʾ 12 is missing")

    def test_a_place_that_is_no_ayah_is_caught(self):
        self.assertCaught(lambda d: self.mark(d, 30, "rub").update(at="82:20"), "no such āyah")

    def test_an_off_line_place_is_held(self):
        self.assertCaught(lambda d: self.mark(d, 7, "thalatha").pop("off_line"), "the āyah before it ends at")
        self.assertCaught(lambda d: self.mark(d, 5, "rub").update(off_line=True, note="x"), "off_line, but")
        self.assertCaught(lambda d: self.mark(d, 7, "thalatha").update(at="6:80"), "more than 2 lines")

    def test_a_wrong_ruku_flag_is_caught(self):
        self.assertCaught(lambda d: self.mark(d, 1, "rub").pop("ruku"), "the rukūʿ file has")
        self.assertCaught(lambda d: self.mark(d, 1, "nisf").update(ruku=True), "the rukūʿ file has None")

    def test_a_juz_start_unlike_kfgqpc_left_out_is_caught(self):
        self.assertCaught(lambda d: d["differs_from_kfgqpc"].pop(), "differs_from_kfgqpc")

    def test_an_uncertain_place_without_a_note_is_caught(self):
        self.assertCaught(lambda d: self.mark(d, 2, "nisf").pop("note"), "no note")

    def test_a_quarter_left_out_of_a_juz_is_caught(self):
        self.assertCaught(lambda d: d["marks"].remove(self.mark(d, 4, "nisf")), "juzʾ 4: marks ['juz', 'rub', 'thalatha']")

    def test_juz_out_of_order_or_beyond_thirty_are_caught(self):
        self.assertCaught(lambda d: d["marks"].reverse(), "the juzʾ are not in order")
        self.assertCaught(lambda d: self.mark(d, 30, "thalatha").update(juz=31), "one is not 1-30")

    def test_a_bad_confidence_or_alternative_is_caught(self):
        self.assertCaught(lambda d: self.mark(d, 2, "rub").update(confidence="sure"), "confidence sure")
        self.assertCaught(lambda d: self.mark(d, 2, "nisf").update(alternative=["2:999"]), "alternative 2:999")

    def test_a_rukuc_that_ends_elsewhere_on_the_line_is_caught(self):
        self.assertCaught(lambda d: self.mark(d, 27, "thalatha").update(at="56:76"), "the line's rukūʿ ends at")

    def test_the_16_line_print_reports_a_tab_it_has_not(self):
        first = next(m for m in self.d["marks"] if m["mark"] == "rub")
        layout16 = {"pages": [{"page": 1, "lines": [{"type": "text", "first": "1:1:1", "last": "114:6:3"}]}]}
        d = {"marks": [first]}
        with_tab = Q.cross(d, layout16, {"pages": [{"page": 1, "rows": [1]}]})
        without = Q.cross(d, layout16, {"pages": [{"page": 1, "rows": [2]}]})
        self.assertEqual((with_tab["agree"], with_tab["other"]), (1, []))
        self.assertEqual((without["agree"], without["other"][0]["at"]), (0, "2:47"))


if __name__ == "__main__":
    unittest.main()
