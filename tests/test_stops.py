"""Stop data (render/stops.py): the stop on any word, as the engine reads it, for a client with no engine.

Builds the stops of a few pages here (not from build/stop) and compares words of them (`stops.check_page`, against
packs built here) with `stops.truth`: the page's
whole span read by the engine up to the word, stopped there, and on from the next word. Each check is shown to catch a
broken input: a passage read too short after the fresh start, a changed item, a wrong `base`, the reference outside
`word_spans`. The big sampled check is `python -m render.stops check`."""
import copy
import json
import unittest
from unittest import mock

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

    def test_the_end_of_a_word_at_a_stop(self):
        # one word of each kind, as the engine writes it stopped (render/stops.py ENDS: the pages each rests on)
        kinds = {"2:7:9": "taa", "2:7:12": "tanwin", "2:2:6": "tanwin_fath", "2:6:2": "vowel", "2:6:7": "sakin",
                 "2:8:3": "sakin", "2:8:9": "same"}
        with S.word_spans():
            R = S.Reads(self.m, "khalaf_an_hamzah")
            texts = {x: R.stop(x)["forms"][0][2][x].text for x in kinds}
        self.assertEqual({x: S.end_of(t) for x, t in texts.items()}, kinds)
        self.assertEqual(self.got["khalaf_an_hamzah", 3]["stops"]["2:7:12"]["e"], "tanwin")
        self.assertNotIn("e", self.got["khalaf_an_hamzah", 3]["stops"]["2:6:4"])   # (named forms say it themselves)
        # broken input: the final vowel taken off the word is a sākin end, the tāʾ marbūṭah a letter with tanwīn
        self.assertEqual(S.end_of(texts["2:6:2"][:-1]), "sakin")
        self.assertNotEqual(S.end_of(texts["2:7:9"].replace("\u0629", "\u062a")), "taa")
        for kind, e in S.ENDS.items():
            self.assertTrue(e["en"].startswith("Written the same"), kind)

    def test_every_offered_form_has_a_label(self):
        here = [S.bundle(r, "t", {p: self.got[r, p]}) for r, p, _ in WORDS]
        self.assertEqual(S.unlabelled(here), [])
        built = list(S.built_bundles())
        self.assertEqual(S.unlabelled(built), [], "build/stop")
        tables = copy.deepcopy(S._tables())
        tables["hamz_waqf"]["wujuh"] = [w for w in tables["hamz_waqf"]["wujuh"] if w["id"] != "ibdal_madd"]
        with mock.patch.object(S, "_tables", lambda: tables):
            self.assertIn(("khalaf_an_hamzah", "ibdal_madd"), S.unlabelled(here))

    def test_the_check_of_rules_resting_on_the_next_word_catches_one(self):
        got = copy.deepcopy(self.got["hisham", 300])
        with S.word_spans():
            ok = S.next_word_rules(self.m, "hisham", 300, got, self.pv["hisham", 300])
            x = next(x for x, e in got["stops"].items() if e["f"][0][2] is not None and x in e["f"][0][2])
            its = got["stops"][x]["f"][0][2][x]
            its["rules"] = list(its.get("rules") or []) + [{"cat": "idgham_ghunna", "wajh": "ghunna", "differs": False,
                                                            "text_visible": True, "placed": False}]
            bad = S.next_word_rules(self.m, "hisham", 300, got, self.pv["hisham", 300])
        self.assertIn((x, None, "idgham_ghunna"), set(bad) - set(ok))

    def test_no_rule_on_a_stopped_word_rests_on_the_next_word(self):
        # the engine reads no idghām, plural hāʾ or mīm, or yāʾ al-iḍāfah's case at a stop; the munfaṣil and the ṣilah of
        # a hāʾ it keeps as writing, which the stop data takes off the stopped word (`writing_only`)
        with S.word_spans():
            for r, p, _ in WORDS:
                self.assertEqual(S.next_word_rules(self.m, r, p, self.got[r, p], self.pv[r, p]), [], (r, p))

    def test_writing_only_takes_the_rule_its_bars_and_marks(self):
        it = {"t": "word", "slot": "1:1:1", "text": "x", "bars": ["1:1:1#0", "1:1:1#1"],
              "marks": [{"rule": "1:1:1#1", "cp": [[0, 1]]}, {"rule": "1:1:1#0", "cp": [[1, 2]]}],
              "rules": [{"cat": "munfasil"}, {"cat": "madd_arid"}]}
        nb = {"t": "word", "slot": "1:1:2", "marks": [{"rule": "1:1:1#1", "cp": [[0, 1]]}]}
        got = S.writing_only({"1:1:1": it, "1:1:2": nb}, "1:1:1")
        self.assertEqual(got["1:1:1"]["rules"], [{"cat": "madd_arid"}])
        self.assertEqual(got["1:1:1"]["bars"], ["1:1:1#0"])
        self.assertEqual(got["1:1:1"]["marks"], [{"rule": "1:1:1#0", "cp": [[0, 1]]}])
        self.assertEqual(got["1:1:2"]["marks"], [{"rule": "1:1:1#0", "cp": [[0, 1]]}])
        self.assertIs(S.writing_only({"1:1:2": nb}, "1:1:2")["1:1:2"], nb)
        # broken input: a stop on Khalaf p3 with the munfaṣil left on 2:7:7 is found by the check
        got = copy.deepcopy(self.got["khalaf_an_hamzah", 3])
        base = K.word_items(self.pv["khalaf_an_hamzah", 3])
        if "munfasil" in {r["cat"] for r in base["2:7:7"].get("rules") or []}:
            got["stops"]["2:7:7"]["f"][0][2].pop("2:7:7", None)
            with S.word_spans():
                bad = S.next_word_rules(self.m, "khalaf_an_hamzah", 3, got, self.pv["khalaf_an_hamzah", 3])
            self.assertIn(("2:7:7", None, "munfasil"), bad)
        else:
            self.fail("2:7:7 has no munfaṣil on the page any more: pick another word")

    def test_a_hamzah_the_form_changes_keeps_no_rule_of_its_wasl(self):
        # 26:61:2: eased, its madd named by the form: no muttaṣil, no badal after it; its imālahs stay. 14:10:30: the
        # second hamzah eased, the first kept: the first's badal stays, the muttaṣil before the second goes
        with S.word_spans():
            R = S.Reads(self.m, "khalaf_an_hamzah")
            for x, gone, kept in (("26:61:2", {"muttasil", "badal"}, {"imala_listed", "imala_listed_stop"}),
                                  ("14:10:30", {"muttasil"}, {"badal"}), ("70:13:3", {"ibdal_sakin"}, {"madd_arid"})):
                st = R.stop(x)
                for k, (lab, _c, ws) in enumerate(st["forms"]):
                    cats = [r.cat for r in ws[x].rules]
                    self.assertEqual({cats[n] for n in st["gone"][k]}, gone, (x, lab))
                    self.assertTrue(kept <= set(cats) - gone, (x, lab))
            # one form, named by the engine, with its pages
            lab, cites, _ = R.stop("70:13:3")["forms"][0]
        self.assertEqual((lab, cites), ("ibdal", S.waqf_cites("ibdal")))
        self.assertTrue(cites)
        # a hamzah gone, eased or kept, by its letters
        from mushaf_model.segments import Seg
        w = [Seg(rasm="ا", vowel="a"), Seg(hamzah="line", vowel="u")]
        self.assertEqual(S.changed_hamzahs(w, w[:1]), {1})
        self.assertEqual(S.changed_hamzahs(w, [w[0], Seg(hamzah="above", tatweel=True, tashil=True)]), {1})
        self.assertEqual(S.changed_hamzahs(w, [w[0], Seg(hamzah="line", sukun=True)]), set())

    def test_the_check_of_forms_against_their_rules(self):
        here = [S.bundle(r, "t", {p: self.got[r, p]}) for r, p, _ in WORDS]
        items = lambda r, p: K.word_items(self.pv[r, p])
        self.assertEqual(S.contradictions(here, items), [])
        # broken inputs on 2:6:4 (ibdāl with madd): the muttaṣil left on it, and its hamzah said to be pronounced
        b = copy.deepcopy(here[0])
        row = b["pages"]["3"]["stops"]["2:6:4"]
        lab, _c, its = row["f"][0]
        it = b["items"][its["2:6:4"]]
        it["rules"] = [{"cat": "muttasil", "wajh": "tawassut"}, {"cat": "hamz_mufrad_listed", "wajh": "tahqiq"}]
        kinds = {(k, c) for *_, k, c in S.contradictions([b], items)}
        self.assertEqual(kinds, {("length", "muttasil"), ("pronounced", "hamz_mufrad_listed")}, lab)

    def test_every_rule_on_a_stopped_word_has_a_name(self):
        b = {"rawi": "r", "items": [{"rules": [{"cat": "imala_listed", "wajh": "imala"},
                                               {"cat": "farsh_feature", "wajh": "ishmam"}]}],
             "pages": {"1": {"stops": {"1:1:1": {"f": [[None, [], {"1:1:1": 0}]]}}}}}
        cat = {"imala_listed@1:1:1": {"labels": {"imala": {"en": "imālah"}}}}
        self.assertEqual(S.unlabelled_rules([b], lambda r: cat), [])
        # broken inputs: the stop-only category left under its own name; a wajh the key does not label
        b["items"][0]["rules"][0]["cat"] = "imala_listed_stop"
        self.assertEqual(S.unlabelled_rules([b], lambda r: cat), [("r", "imala_listed_stop", "imala")])
        b["items"][0]["rules"][0].update(cat="imala_listed", wajh="taqlil")
        self.assertEqual(S.unlabelled_rules([b], lambda r: cat), [("r", "imala_listed", "taqlil")])

    def test_a_stop_only_category_is_listed_under_its_family(self):
        it = {"t": "word", "slot": "1:1:1", "marks": [{"rule": "1:1:1#0", "cp": [[0, 1]]}, {"rule": "1:1:1#2", "cp": [[2, 3]]}],
              "rules": [{"cat": "imala_listed_stop", "wajh": "imala"}, {"cat": "muttasil", "wajh": "ishba"},
                        {"cat": "imala_listed", "wajh": "imala"}]}
        got = S.writing_only({"1:1:1": it}, "1:1:1", {1})
        self.assertEqual(got["1:1:1"]["rules"], [{"cat": "imala_listed", "wajh": "imala"}])
        self.assertEqual(got["1:1:1"]["marks"], [{"rule": "1:1:1#0", "cp": [[0, 1]]}, {"rule": "1:1:1#0", "cp": [[2, 3]]}])
        # alone it is renamed, not merged
        one = {"t": "word", "slot": "1:1:1", "rules": [{"cat": "imala_listed_stop", "wajh": "fath"}]}
        self.assertEqual(S.writing_only({"1:1:1": one}, "1:1:1")["1:1:1"]["rules"], [{"cat": "imala_listed", "wajh": "fath"}])

    def test_delta_and_merged(self):
        a = {"t": "word", "slot": "1:1:1", "text": "x", "marks": [1]}
        b = {"t": "word", "slot": "1:1:1", "text": "y", "rules": [2]}
        d = S.delta(a, b)
        self.assertEqual(d, {"text": "y", "rules": [2], "marks": None})
        self.assertEqual(S.merged(a, d), b)


if __name__ == "__main__":
    unittest.main()
