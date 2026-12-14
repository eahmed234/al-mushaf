"""The choices the API offers: a place-fixed wajh is its own choice (PlaceWujuh), `Rule.at` indexes the stop word's waqf
form (WaqfMarks), `choices()` lists `waqf` and `read()` refuses an unknown label (WaqfChoice). The API thaw of 2026-12-03 (ruled)."""
import unittest

from mushaf_core.text import clusters
from mushaf_model import api

from .needs import sources


@sources
class PlaceWujuh(unittest.TestCase):
    """data/statements/place_wujuh.yaml: a place whose wujūh differ from the category's elsewhere is `cat@slot`; the span's other
    occurrences keep the `elsewhere` / profile wujūh whatever the span's order."""

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def rules(self, rawi, ref, cat, choice=None):
        return {w.slot: (list(r.wujuh), r.chosen, w.text) for w in self.m.read(rawi, ref, choice=choice)
                for r in w.rules if r.cat == cat}

    def test_ibn_dhakwan_zad(self):
        """2:10:4 imālah alone; 3:173:11 (later in a span that starts at 2:10:4) fatḥ and imālah, fatḥ first."""
        ref = "2:10-3:173"
        ch = self.m.choices("ibn_dhakwan", ref)
        self.assertEqual(list(ch["imala_zad@2:10:4"]), ["imala"])
        self.assertEqual(list(ch["imala_zad"]), ["fath", "imala"])
        r = self.rules("ibn_dhakwan", ref, "imala_zad")
        self.assertEqual(r["2:10:4"][:2], (["imala"], "imala"))
        self.assertEqual(r["3:173:11"][:2], (["fath", "imala"], "fath"))
        r2 = self.rules("ibn_dhakwan", ref, "imala_zad", {"imala_zad": "imala"})
        self.assertEqual(r2["3:173:11"][1], "imala")
        self.assertEqual(r2["2:10:4"][1:], r["2:10:4"][1:])  # the place is not the category's choice
        with self.assertRaises(ValueError):
            self.m.read("ibn_dhakwan", ref, choice={"imala_zad@2:10:4": "fath"})

    def test_ruways_idgham_kabir(self):
        """2:20:17 izhār and idghām; the span's other places izhār only, before it and after it."""
        for ref in ("2:20-2:30", "2:17-2:30"):
            ch = self.m.choices("ruways", ref)
            self.assertEqual(list(ch["idgham_kabir@2:20:17"]), ["izhar", "idgham"])
            self.assertEqual(list(ch["idgham_kabir"]), ["izhar"])
            r = self.rules("ruways", ref, "idgham_kabir", {"idgham_kabir@2:20:17": "idgham"})
            self.assertEqual(r["2:20:17"][1], "idgham")
            self.assertTrue(all(v[:2] == (["izhar"], "izhar") for s, v in r.items() if s != "2:20:17"), r)
            with self.assertRaises(ValueError):
                self.m.read("ruways", ref, choice={"idgham_kabir": "idgham"})

    def test_order_of_the_span_does_not_matter(self):
        """A span with an occurrence of the category before the place: the place keeps its own wujūh."""
        before = [s for s, v in self.rules("ruways", "2:1-2:20", "idgham_kabir").items() if s != "2:20:17"]
        r = self.rules("ruways", "2:1-2:20", "idgham_kabir", {"idgham_kabir@2:20:17": "idgham"})
        self.assertEqual(r["2:20:17"][:2], (["izhar", "idgham"], "idgham"))
        self.assertTrue(before and all(r[s][:2] == (["izhar"], "izhar") for s in before))

    def test_every_place_entry(self):
        """Every entry of data/place_wujuh: its own key exactly where its wujūh differ from `elsewhere`."""
        for p in self.m.places:
            su, ay, _ = p["word"].split(":")
            ch = self.m.choices(p["rawi"], f"{su}:{ay}", stop=False)
            key = f"{p['category']}@{p['word']}"
            if set(p["wujuh"]) != set(p.get("elsewhere") or []):
                self.assertEqual(list(ch[key]), p["wujuh"], p)
            else:  # (Warsh's البغاء إن, هؤلاء إن: their own key comes from the listed entry, as before the thaw)
                self.assertEqual(set((ch.get(key) or ch[p["category"]])), set(p["wujuh"]), p)

    # The place entries' wujūh as their pages state them (sets: the pages list them, they do not all rank them):
    # idah 63-64: Ruways' khulf at لَذَهَبَ بِسَمۡعِهِمۡ, both idghām and iẓhār; wafi 151: Ibn Dhakwān's imālah of زاد at its
    # first place (فزادهم الله مرضا), a khulf at the rest; wafi 94: Warsh at هؤلاء إن 2:31 and البغاء إن 24:33, tas-hīl of the
    # second, its ibdāl as a madd letter, and (some ahl al-adāʾ) its ibdāl as a yāʾ maksūrah.
    PAGES = {("ruways", "idgham_kabir", "2:20:17"): {"izhar", "idgham"},
             ("ibn_dhakwan", "imala_zad", "2:10:4"): {"imala"},
             ("warsh", "hamzatayn_kal_kasr", "2:31:12"): {"tashil_thaniya", "ibdal_thaniya", "ibdal_thaniya_ya"},
             ("warsh", "hamzatayn_kal_kasr", "24:33:32"): {"tashil_thaniya", "ibdal_thaniya", "ibdal_thaniya_ya"}}

    @unittest.expectedFailure   # open finding (2026-12-14): warsh at 2:31:12 and 24:33:32 is offered two wujūh; wafi 94 states a third (ibdal_thaniya_ya, in hamzatayn_kalimatayn_muttafiq.yaml, never offered). STATUS.md, Needs a ruling
    def test_every_place_entry_as_its_page(self):
        """The place entries are these four, and each place offers the wujūh its page states (not the yaml's own list)."""
        self.assertEqual({(p["rawi"], p["category"], p["word"]) for p in self.m.places}, set(self.PAGES))
        for (rawi, cat, slot), want in self.PAGES.items():
            su, ay, _ = slot.split(":")
            ch = self.m.choices(rawi, f"{su}:{ay}", stop=False)
            self.assertEqual(set(ch.get(f"{cat}@{slot}") or ch[cat]), want, (rawi, cat, slot))

    def test_switches_follow(self):
        sw = self.m.switches("ruways", "2:17-2:30")
        c = {"idgham_kabir@2:20:17": "idgham"}
        want = {w.slot: w.text for w in self.m.read("ruways", "2:17-2:30", choice=c) if w.text != sw.default[w.slot]}
        self.assertIn("2:20:17", want)
        self.assertEqual(sw(c), want)


@sources
class WaqfMarks(unittest.TestCase):
    """`Rule.at` for the stop word indexes `Word.text` as returned (the waqf form), not the word as read in waṣl."""

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def check(self, rawi, ref, choice=None):
        ws = self.m.read(rawi, ref, choice=choice, marks=True)
        n = {w.slot: len(clusters(w.text)) for w in ws if w.text}
        for w in ws:
            for r in w.rules:
                for e in r.at:
                    if e["slot"] in n:
                        self.assertTrue(all(0 <= i < n[e["slot"]] for i in e["clusters"]), (rawi, ref, w.slot, r.cat, e))
        return ws

    def test_indices_in_range(self):
        for rawi, ref in CASES_B:
            self.check(rawi, ref)


@sources
class WaqfChoice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_listed(self):
        ch = self.m.choices("khalaf_an_hamzah", "2:14")
        self.assertEqual(list(ch["waqf"]), ["tashil", "ibdal_ya", "hadhf"])
        self.assertNotIn("waqf", self.m.choices("khalaf_an_hamzah", "2:14", stop=False))
        self.assertNotIn("waqf", self.m.choices("hafs", "2:14"))
        for lab in ch["waqf"]:
            w = self.m.read("khalaf_an_hamzah", "2:14", choice={"waqf": lab})[-1]
            self.assertEqual(w.waqf, lab)

    def test_unknown_label(self):
        with self.assertRaises(ValueError):
            self.m.read("khalaf_an_hamzah", "2:14", choice={"waqf": "naql"})
        with self.assertRaises(ValueError):
            self.m.switches("khalaf_an_hamzah", "2:14")({"waqf": "naql"})
        # no stop: nothing to choose, the key is ignored (as a category the span doesn't hold)
        self.m.read("khalaf_an_hamzah", "2:14", choice={"waqf": "naql"}, stop=False)


CASES_B = [("khalaf_an_hamzah", "2:118"), ("khalaf_an_hamzah", "2:14"), ("khallad", "2:14"), ("hisham", "97")]

if __name__ == "__main__":
    unittest.main()
