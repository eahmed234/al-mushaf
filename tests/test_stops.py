"""Stop data (render/stops.py): the stop on any word, as the engine reads it, for a client with no engine.

Builds the stops of a few pages here (not from build/stop) and compares words of them (`stops.check_page`, against
packs built here) with `stops.truth`: the page's
whole span read by the engine up to the word, stopped there, and on from the next word. Each check is shown to catch a
broken input: a passage read too short after the fresh start, a changed item, a wrong `base`, the reference outside
`word_spans`. The big sampled check is `python -m render.stops check`."""
import copy
import json
import unittest

from mushaf_model import api
from mushaf_model import span as SP
from render import pack as K
from render import stops as S

from .needs import sources

# (rāwī, page, words): Khalaf ʿan Ḥamzah p3: 2:6:4 four stop forms (a final hamzah after an alif), 2:11:1 whose
# default is not the engine's first form, 2:7:12 an āyah's end; Hishām p300; Ḥafṣ p50 (a madd ʿāriḍ, the next word's
# start); al-Sūsī p355 (24:37:1, coloured by the idghām of a word on the page before)
WORDS = [("khalaf_an_hamzah", 3, ["2:6:4", "2:11:1", "2:7:12"]), ("hisham", 300, ["18:54:3"]),
         ("hafs", 50, ["3:2:3", "3:3:5"]), ("susi", 355, ["24:37:1", "24:37:2"])]


@sources
class Stops(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()
        cls.got = {}
        with S.word_spans():
            H = S.Reads(cls.m, "hafs")
            for r, p, _ in WORDS:
                cls.got[r, p] = S.page_stops(cls.m, r, p, H)
        cls.pv = {(r, p): K.build_page(cls.m, r, p)[0]["view"] for r, p, _ in WORDS}

    def check(self, r, p, words, got):
        with S.word_spans():
            return S.check_page(self.m, r, p, words, got, self.pv[r, p])

    def test_the_stops_are_the_whole_passages(self):
        for r, p, words in WORDS:
            self.assertEqual(self.check(r, p, words, self.got[r, p]), [], (r, p))

    def test_forms_in_the_engines_order(self):
        e = self.got["khalaf_an_hamzah", 3]["stops"]
        self.assertGreater(len(e["2:6:4"]["f"]), 1)
        with S.word_spans():
            ref = S.Reads(self.m, "khalaf_an_hamzah").stop("2:6:4")["ref"]
            labels = list(self.m.choices("khalaf_an_hamzah", ref, stop=True)["waqf"])
            self.assertEqual([f[0] for f in e["2:6:4"]["f"]], labels)
            # the default is the form Mushaf.read gives with no label
            ref = S.Reads(self.m, "khalaf_an_hamzah").stop("2:11:1")["ref"]
            dflt = self.m.read("khalaf_an_hamzah", ref, stop=True)[-1].waqf
        self.assertEqual(e["2:11:1"]["f"][e["2:11:1"]["d"]][0], dflt)
        self.assertNotEqual(e["2:11:1"]["d"], 0)

    def test_a_short_passage_after_the_start_is_caught(self):
        was = S.AFTER
        try:
            S.AFTER = 1   # the word after the fresh start read as stopped
            with S.word_spans():
                bad = S.page_stops(self.m, "hafs", 50, S.Reads(self.m, "hafs"))
        finally:
            S.AFTER = was
        self.assertTrue(self.check("hafs", 50, ["3:2:1", "3:3:1"], bad))

    def test_a_changed_item_is_caught(self):
        got = copy.deepcopy(self.got["khalaf_an_hamzah", 3])
        f = got["stops"]["2:6:4"]["f"][0][2]
        f["2:6:4"]["text"] = f["2:6:4"]["text"][:-1]
        self.assertEqual(len(self.check("khalaf_an_hamzah", 3, ["2:6:4"], got)), 1)
        got["stops"].pop("2:6:4")   # left out: read as no change
        self.assertTrue(self.check("khalaf_an_hamzah", 3, ["2:6:4"], got))

    def test_base_is_the_pack_page_view(self):
        got = copy.deepcopy(self.got["hisham", 300])
        self.assertEqual(self.check("hisham", 300, ["18:54:3"], got), [])
        got["base"] = "0" * 16
        self.assertIn("is not the pack page's view", " ".join(self.check("hisham", 300, ["18:54:3"], got)))

    def test_word_refs_only_inside_word_spans(self):
        ref = S.word_ref("2:6:2", "2:6:4")
        with S.word_spans():
            self.assertEqual(SP.span("hafs", ref), ("2:6:2", "2:6:3", "2:6:4"))
        with self.assertRaises(ValueError):
            SP.span("hafs", ref)   # (parse_ref cannot read it: no stop mid-āyah without the shim)
        self.assertEqual(SP.span("hafs", "2:6")[0], "2:6:1")

    def test_bundle_round_trip(self):
        pages = {3: self.got["khalaf_an_hamzah", 3]}
        b = S.bundle("khalaf_an_hamzah", "p001-008", json.loads(json.dumps(pages)))
        self.assertEqual(S.unbundle(b, 3), json.loads(json.dumps(pages[3])))
        self.assertTrue(set(b["labels"]) <= {f[0] for e in pages[3]["stops"].values() for f in e["f"]})
        self.assertEqual(len(b["items"]), len({json.dumps(d, sort_keys=True) for e in pages[3]["stops"].values()
                                               for f in e["f"] if f[2] for d in f[2].values()}))

    def test_delta_and_merged(self):
        a = {"t": "word", "slot": "1:1:1", "text": "x", "marks": [1]}
        b = {"t": "word", "slot": "1:1:1", "text": "y", "rules": [2]}
        d = S.delta(a, b)
        self.assertEqual(d, {"text": "y", "rules": [2], "marks": None})
        self.assertEqual(S.merged(a, d), b)


if __name__ == "__main__":
    unittest.main()
