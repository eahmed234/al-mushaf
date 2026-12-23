"""checks.mudgham: al-Sūsī's idghām kabīr against al-Budūr's per-rubʿ "المدغم" lists (needs books/ and the spine).

The planted faults are cuts of the engine's place list, or a fake engine whose records are cut."""
import unittest
from types import SimpleNamespace

from checks import mudgham

from . import needs


class FakeEngine:
    """Mushaf.read for the engine_places test: {sūrah: [(slot, [(cat, wujuh), …]), …]}."""

    def __init__(self, surahs):
        self.surahs = surahs

    def read(self, rawi, ref, choice=None, stop=None):
        return [SimpleNamespace(slot=s, rules=[SimpleNamespace(cat=c, wujuh=dict.fromkeys(w, [])) for c, w in rs])
                for s, rs in self.surahs[int(ref)]]


@needs.sources
class EnginePlaces(unittest.TestCase):
    def test_a_place_is_a_word_with_a_kabir_record_offering_a_merging_wajh(self):
        m = FakeEngine({2: [("2:58:8", [("idgham_kabir", ["idgham"])]),
                            ("2:58:9", [("idgham_kabir", ["izhar"])]),                        # izhar only: not a place
                            ("2:21:6", [("idgham_kabir_word", ["idgham"])]),
                            ("2:113:24", [("idgham_kabir_mim", ["ikhfa_mim"])]),
                            ("2:83:22", [("idgham_kabir", ["izhar", "idgham"]), ("imala_listed", ["imala"])]),   # a khulf: a place
                            ("2:84:1", [("imala_listed", ["imala"])])]})                       # another category: not a place
        got = mudgham.engine_places(m, surahs=[2])
        self.assertEqual([e["word"] for e in got], ["2:58:8", "2:21:6", "2:113:24", "2:83:22"])
        self.assertEqual(got[0]["nxt"], "2:58:9")                    # the next word of the spine
        self.assertEqual(got[3]["wujuh"], ["izhar", "idgham"])
        self.assertEqual(got[1]["cat"], "idgham_kabir_word")

    def test_the_engine_has_susis_known_places(self):
        eng = {e["word"] for e in mudgham.engine_places(surahs=[2])}
        self.assertIn("2:58:8", eng)                                 # حَيۡثُ شِئۡتُمۡ (wafi 63)
        self.assertGreater(len(eng), 60)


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
        first = self.lists[0]  # budur p. 26, whose list opens with 1:3-4 and 2:2
        self.assertEqual((first["page"], first["places"][2]["n"]), (26, 2))
        p36 = next(x for x in self.lists if x["page"] == 36)  # (budur p. 36 gives one of its places by one of two wujūh: a khulf)
        self.assertTrue(any(p["khulf"] for p in p36["places"]))

    @staticmethod
    def miss(r):
        return {x["run"][0] for x in r["missed"]}

    @staticmethod
    def merged(r):
        return {e["word"] for e, _ in r["eng_in"]}

    def test_a_place_the_engine_does_not_merge_shows_up_as_a_miss(self):
        """budur 33 lists حيث شئتم (2:58, ث into ش, wafi 63); with the engine's place cut it is a miss."""
        eng = mudgham.engine_places(surahs=(2,))
        r = mudgham.compare(eng=eng)
        self.assertIn("2:58:8", self.merged(r))
        self.assertNotIn("2:58:8", self.miss(r))
        r = mudgham.compare(eng=[e for e in eng if e["word"] != "2:58:8"])         # planted: the place cut
        self.assertIn("2:58:8", self.miss(r))

    def test_the_taa_marbutah_place_of_the_lists(self):
        """budur 200 lists النخلة تساقط (19:25); ruled 2026-12-01: merged. Planted: the engine's place cut → a miss."""
        eng = mudgham.engine_places(surahs=(19,))
        self.assertNotIn("19:25:4", self.miss(mudgham.compare(eng=eng)))
        self.assertIn("19:25:4", self.miss(mudgham.compare(eng=[e for e in eng if e["word"] != "19:25:4"])))

    def test_a_place_the_book_says_is_not_merged(self):
        """budur 340 says there is no merge at 82:13 (82:13: fatḥ after a sākin, wafi 64); planted: the engine merges it."""
        eng = mudgham.engine_places(surahs=(82, 83))
        r = mudgham.compare(eng=eng)
        self.assertFalse([e for _, e in r["contra"] if e["word"] == "82:13:2"])
        planted = eng + [{"word": "82:13:2", "nxt": "82:13:3", "cat": "idgham_kabir", "wujuh": ["idgham"]}]
        r = mudgham.compare(eng=planted)
        self.assertTrue([e for _, e in r["contra"] if e["word"] == "82:13:2"])

    def test_stray_and_cut_items_are_no_misses(self):
        """Eleven listed runs are a stray phrase or the cut part
        of a longer item (budur 105-286, read on the images). Runs with no pair the kabīr can take (wafi 53: both letters
        with a vowel) are set apart; a run tied inside a longer item holds the pair across its edge (40:3:8-9, the item's
        first word garbled). Planted: the engine's place cut, a miss again."""
        surahs = (6, 7, 13, 18, 24, 39, 40, 42)
        eng = mudgham.engine_places(surahs=surahs)
        self.assertTrue(all(mudgham.can_merge((e["word"], e["nxt"])) for e in eng if e["nxt"]))
        r = mudgham.compare(eng=eng)
        eleven = {"6:71:32", "7:59:12", "7:200:3", "7:201:7", "13:37:11", "18:73:2", "24:13:11", "24:15:14", "39:23:33",
                  "40:3:9", "42:5:15"}
        self.assertFalse(self.miss(r) & eleven)
        self.assertLessEqual(eleven - {"40:3:9"}, {x["run"][0] for x in r["no_pair"]})
        self.assertIn("40:3:8", self.merged(r))
        # planted: 18:73:1-2 (budur 195) and 40:3:8-9 (budur 279) not merged by the engine
        cut = [e for e in eng if e["word"] not in ("18:73:1", "40:3:8")]
        self.assertEqual(len(cut), len(eng) - 2)
        r = mudgham.compare(eng=cut)
        self.assertIn("18:73:1", self.miss(r))
        self.assertIn("40:3:9", self.miss(r))


if __name__ == "__main__":
    unittest.main()
