"""checks.mudgham: al-Sūsī's idghām kabīr against al-Budūr's per-rubʿ "المدغم" lists (needs books/ and the spine)."""
import copy
import unittest
from unittest import mock

from checks import mudgham
from mushaf_data import usul_tables

from . import needs


@needs.sources
@needs.books
class MudghamLists(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lists = mudgham.lists()

    def test_the_lists_are_read_and_tied(self):
        self.assertGreaterEqual(len(self.lists), 220)
        where = mudgham.align(self.lists, mudgham.rubs())
        self.assertGreaterEqual(len(where), 220)
        first = self.lists[0]  # budur p. 26: الرحيم ملك، فيه هدى، قيل لهم معا …
        self.assertEqual((first["page"], first["places"][2]["n"]), (26, 2))
        p36 = next(x for x in self.lists if x["page"] == 36)  # "الزكاة ثم على أحد الوجهين": a khulf
        self.assertTrue(any(p["khulf"] for p in p36["places"]))

    def compare(self, surahs=(2,)):
        return mudgham.compare(eng=mudgham.engine_places(surahs=surahs))

    def test_a_pair_cut_from_the_table_shows_up_as_misses(self):
        """budur 33 lists حيث شئتم (2:58, ث into ش, wafi 63); with ث's row cut from the table the engine misses it."""
        miss = lambda r: {x["run"][0] for x in r["missed"]}  # noqa: E731
        inn = lambda r: {e["word"] for e, _ in r["eng_in"]}  # noqa: E731
        r = self.compare()
        self.assertIn("2:58:8", inn(r))
        self.assertNotIn("2:58:8", miss(r))
        t = copy.deepcopy(usul_tables.tables())
        m = t["idgham_kabir"]["mutaqaribayn"]
        m["letters"] = [x for x in m["letters"] if x["first"] != "ث"]
        with mock.patch.object(usul_tables, "tables", lambda: t):  # planted: ث's row cut
            r = self.compare()
        self.assertIn("2:58:8", miss(r))

    def test_the_taa_marbutah_places_of_the_lists(self):
        """budur 200 lists النخلة تساقط (19:25); ruled 2026-12-01: merged. Planted: the ruling cut → a miss again."""
        miss = lambda r: {x["run"][0] for x in r["missed"]}  # noqa: E731
        self.assertNotIn("19:25:4", miss(self.compare((19,))))
        t = copy.deepcopy(usul_tables.tables())
        t["idgham_kabir"]["mithlayn"].pop("taa_marbutah")
        with mock.patch.object(usul_tables, "tables", lambda: t):
            self.assertIn("19:25:4", miss(self.compare((19,))))

    def test_a_place_the_book_says_is_not_merged(self):
        """budur 340: ولا إدغام في إن الأبرار لفي (82:13: fatḥ after a sākin, wafi 64); planted: the engine merges it."""
        r = mudgham.compare(eng=mudgham.engine_places(surahs=(82, 83)))
        self.assertFalse([e for _, e in r["contra"] if e["word"] == "82:13:2"])
        planted = r["eng"] + [{"word": "82:13:2", "nxt": "82:13:3", "cat": "idgham_kabir", "wujuh": ["idgham"]}]
        r = mudgham.compare(eng=planted)
        self.assertTrue([e for _, e in r["contra"] if e["word"] == "82:13:2"])

    def test_stray_and_cut_items_are_no_misses(self):
        """usul_problems idgham_kabir_list_misses (thaw 2026-12-05): eleven listed runs were a stray phrase or the cut part
        of a longer item (budur 105-286, read on the images: build/thaw_1205/03_idgham_kabir.md). Runs with no pair the
        kabīr can take (wafi 53: both letters with a vowel) are set apart; a run tied inside a longer item holds the pair
        across its edge (40:3:8-9, the item's first word garbled). Planted: the engine's place cut, a miss again."""
        surahs = (6, 7, 13, 18, 24, 39, 40, 42)
        eng = mudgham.engine_places(surahs=surahs)
        self.assertTrue(all(mudgham.can_merge((e["word"], e["nxt"])) for e in eng if e["nxt"]))
        miss = lambda r: {x["run"][0] for x in r["missed"]}  # noqa: E731
        r = mudgham.compare(eng=eng)
        eleven = {"6:71:32", "7:59:12", "7:200:3", "7:201:7", "13:37:11", "18:73:2", "24:13:11", "24:15:14", "39:23:33",
                  "40:3:9", "42:5:15"}
        self.assertFalse(miss(r) & eleven)
        self.assertLessEqual(eleven - {"40:3:9"}, {x["run"][0] for x in r["no_pair"]})
        self.assertIn("40:3:8", {e["word"] for e, _ in r["eng_in"]})
        # planted: 18:73:1-2 (budur 195) and 40:3:8-9 (budur 279) not merged by the engine
        cut = [e for e in eng if e["word"] not in ("18:73:1", "40:3:8")]
        self.assertEqual(len(cut), len(eng) - 2)
        r = mudgham.compare(eng=cut)
        self.assertIn("18:73:1", miss(r))
        self.assertIn("40:3:9", miss(r))


if __name__ == "__main__":
    unittest.main()
