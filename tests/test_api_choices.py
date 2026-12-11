"""The choices the API offers: a place-fixed wajh is its own choice (PlaceWujuh), `Rule.at` indexes the stop word's waqf
form (WaqfMarks), `choices()` lists `waqf` and `read()` refuses an unknown label (WaqfChoice). The API thaw of 2026-12-03 (ruled)."""
import unittest

from mushaf_data import api, usul_tables
from mushaf_data.text import clusters

from .needs import sources


@sources
class PlaceWujuh(unittest.TestCase):
    """data/place_wujuh.yaml: a place whose wujūh differ from the category's elsewhere is `cat@slot`; the span's other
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
                if key in ch:
                    self.assertTrue(usul_tables.listed_wujuh(p["rawi"], p["category"], p["word"]), p)
                self.assertEqual(set((ch.get(key) or ch[p["category"]])), set(p["wujuh"]), p)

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

    def test_mapped_from_wasl(self):
        """The same reading with no waqf form: every other word's `at` the same, the stop word's mapped by _map_cluster."""
        from unittest import mock
        moved = 0
        for rawi, ref in CASES_B:
            a = self.check(rawi, ref)
            st = a[-1]
            with mock.patch.object(api, "waqf_forms", lambda t, r: []):
                b = self.m.read(rawi, ref, marks=True)
            wasl = b[-1].text
            for x, y in zip(a, b):
                for ra, rb in zip(x.rules, y.rules):
                    self.assertEqual(len(ra.at), len(rb.at))
                    for ea, eb in zip(ra.at, rb.at):
                        if ea["slot"] != st.slot:
                            self.assertEqual(ea, eb)
                        else:
                            m = sorted({api._map_cluster(clusters(wasl), clusters(st.text), i) for i in eb["clusters"]})
                            self.assertEqual(ea["clusters"], m, (rawi, ref, x.slot, ra.cat))
                            moved += ea["clusters"] != eb["clusters"]
        # (none moves in these spans, nor at any āyah end of the Qurʾān under any waqf label: build/thaw_api_diff.md)

    def test_mapping_when_the_form_shifts_letters(self):
        """A waqf form that adds a letter before the marked one, or drops the marked one (patched forms: no real form does
        either before a mark today): 2:118:24's idghām mark (cluster 0, from 2:118:23) moves to 1, or stays where it stood."""
        from unittest import mock
        base = self.m.read("khalaf_an_hamzah", "2:118", marks=True)
        mark = [e for r in base[-2].rules for e in r.at if e["slot"] == "2:118:24"]
        self.assertEqual(mark, [{"slot": "2:118:24", "clusters": [0]}])
        t = base[-1].text
        for form, want in (("ا" + t, [1]), ("".join(clusters(t)[1:]), [0])):
            with mock.patch.object(api, "waqf_forms", lambda w, r, f=form: [("x", f)]):
                ws = self.m.read("khalaf_an_hamzah", "2:118", marks=True)
            self.assertEqual(ws[-1].text, form)
            self.assertEqual([e["clusters"] for r in ws[-2].rules for e in r.at if e["slot"] == "2:118:24"], [want])
            self.assertEqual([[e for e in r.at if e["slot"] != "2:118:24"] for w in ws for r in w.rules],
                             [[e for e in r.at if e["slot"] != "2:118:24"] for w in base for r in w.rules])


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

    def test_count_includes_it(self):
        c = self.m.count("khalaf_an_hamzah", "2:14")
        n = self.m.count("khalaf_an_hamzah", "2:14", stop=False)
        self.assertGreaterEqual(c["product"], 3)
        self.assertIsNotNone(n["product"])


CASES_B = [("khalaf_an_hamzah", "2:118"), ("khalaf_an_hamzah", "2:14"), ("khallad", "2:14"), ("hisham", "97")]

if __name__ == "__main__":
    unittest.main()
