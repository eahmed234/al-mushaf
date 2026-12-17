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
            else:  # (a rāwī the file's `elsewhere` does not name: Qunbul at 33:32, his other places from the case)
                self.assertEqual(set((ch.get(key) or ch[p["category"]])), set(p["wujuh"]), p)

    # The place entries' wujūh as their pages state them, in order (the first the default): idah 63-64: Ruways' khulf at
    # لَذَهَبَ بِسَمۡعِهِمۡ, both idghām and iẓhār; wafi 151: Ibn Dhakwān's imālah of زاد at its first place (فزادهم الله مرضا), a
    # khulf at the rest. wafi 93-94 (budur 28, 223, 256-257), two hamzahs of the same vowel across words, tas-hīl of the
    # second first: Warsh at هؤلاء إن 2:31 its ibdāl as a madd letter (long before the sākin nūn), and (some ahl al-adāʾ)
    # a yāʾ maksūrah; where the sākin after it is moved in waṣl, ibdāl with madd then with qaṣr (wafi's order at these
    # places; at جاء آل 15:61, 54:41 it is qaṣr then ishbāʿ, wafi 94): Warsh by naql at البغاء إن 24:33 (and the yāʾ
    # maksūrah last) and للنبي إن 33:50, Warsh and Qunbul by the kasrah against two sākins at النساء إن 33:32.
    PAGES = {("ruways", "idgham_kabir", "2:20:17"): ["izhar", "idgham"],
             ("ibn_dhakwan", "imala_zad", "2:10:4"): ["imala"],
             ("warsh", "hamzatayn_kal_kasr", "2:31:12"): ["tashil_thaniya", "ibdal_thaniya", "ibdal_thaniya_ya"],
             ("warsh", "hamzatayn_kal_kasr", "24:33:32"): ["tashil_thaniya", "ibdal_thaniya_ishba", "ibdal_thaniya",
                                                          "ibdal_thaniya_ya"],
             ("warsh", "hamzatayn_kal_kasr", "33:32:6"): ["tashil_thaniya", "ibdal_thaniya_ishba", "ibdal_thaniya"],
             ("qunbul", "hamzatayn_kal_kasr", "33:32:6"): ["tashil_thaniya", "ibdal_thaniya_ishba", "ibdal_thaniya"],
             ("warsh", "hamzatayn_kal_kasr", "33:50:33"): ["tashil_thaniya", "ibdal_thaniya_ishba", "ibdal_thaniya"]}
    # Where these places are not place entries: Qunbul at 2:31 and 24:33 has no naql, so his ibdāl stays long, two wujūh
    # (wafi 93, 94); he reads النبي without a hamzah, so 33:50 has no key for him.
    OTHERS = {("qunbul", "hamzatayn_kal_kasr", "2:31:12"): ["tashil_thaniya", "ibdal_thaniya"],
              ("qunbul", "hamzatayn_kal_kasr", "24:33:32"): ["tashil_thaniya", "ibdal_thaniya"],
              ("qunbul", "hamzatayn_kal_kasr", "33:50:33"): None}

    @staticmethod
    def offered(ch, cat, slot):
        """The wujūh a span's choices offer at the slot: its own key's, else the category's (None: neither)."""
        w = ch.get(f"{cat}@{slot}") or ch.get(cat)
        return list(w) if w is not None else None

    def test_every_place_entry_as_its_page(self):
        """The place entries are these, and each place offers the wujūh its page states, in its order."""
        self.assertEqual({(p["rawi"], p["category"], p["word"]) for p in self.m.places}, set(self.PAGES))
        for (rawi, cat, slot), want in {**self.PAGES, **self.OTHERS}.items():
            su, ay, _ = slot.split(":")
            ch = self.m.choices(rawi, f"{su}:{ay}", stop=False)
            self.assertEqual(self.offered(ch, cat, slot), want, (rawi, cat, slot))

    def test_every_place_entry_order_breaks(self):
        """The check above catches a wrong order and a dropped wajh: 15:61's order (qaṣr first) and the old two wujūh."""
        ch = {"hamzatayn_kal_kasr@24:33:32": ["tashil_thaniya", "ibdal_thaniya", "ibdal_thaniya_ishba", "ibdal_thaniya_ya"]}
        self.assertNotEqual(self.offered(ch, "hamzatayn_kal_kasr", "24:33:32"),
                            self.PAGES["warsh", "hamzatayn_kal_kasr", "24:33:32"])
        ch = {"hamzatayn_kal_kasr@2:31:12": ["tashil_thaniya", "ibdal_thaniya"]}
        self.assertNotEqual(self.offered(ch, "hamzatayn_kal_kasr", "2:31:12"),
                            self.PAGES["warsh", "hamzatayn_kal_kasr", "2:31:12"])

    def test_the_wujuh_as_written(self):
        """Each wajh at the new places reads as the print draws its length (build/khalaf_fix/7_*.png): the ibdāl with
        madd a maddah on the alif, with qaṣr none; the yāʾ maksūrah a yāʾ; tas-hīl the eased alif. The default reading
        does not move."""
        words = {"2:31:12": "2:31:13", "24:33:32": "24:33:33", "33:32:6": "33:32:7", "33:50:33": "33:50:34"}
        for (rawi, cat, slot), want in self.PAGES.items():
            if slot not in words:
                continue
            su, ay, _ = slot.split(":")
            nxt = {}
            for v in want:
                w = {x.slot: x.text for x in self.m.read(rawi, f"{su}:{ay}", choice={f"{cat}@{slot}": v}, stop=False)}
                nxt[v] = w[words[slot]]
            default = {x.slot: x.text for x in self.m.read(rawi, f"{su}:{ay}", stop=False)}[words[slot]]
            self.assertEqual(default, nxt["tashil_thaniya"], (rawi, slot))
            self.assertIn("\u06ec", nxt["tashil_thaniya"], (rawi, slot))
            if "ibdal_thaniya_ishba" in nxt:
                self.assertTrue(nxt["ibdal_thaniya_ishba"].startswith("\u0627\u0653"), (rawi, slot, nxt))
            self.assertTrue(nxt["ibdal_thaniya"].startswith("\u0627") and "\u0653" not in nxt["ibdal_thaniya"][:2]
                            and "\u06ec" not in nxt["ibdal_thaniya"], (rawi, slot, nxt))
            if "ibdal_thaniya_ya" in nxt:
                # the alif kept, the kasrah on it, a small yāʾ over it (decisions.md, "The same rule in waṣl")
                self.assertTrue(nxt["ibdal_thaniya_ya"].startswith("\u0627\u0650\u06e7"), (rawi, slot, nxt))

    def test_switches_follow(self):
        sw = self.m.switches("ruways", "2:17-2:30")
        c = {"idgham_kabir@2:20:17": "idgham"}
        want = {w.slot: w.text for w in self.m.read("ruways", "2:17-2:30", choice=c) if w.text != sw.default[w.slot]}
        self.assertIn("2:20:17", want)
        self.assertEqual(sw(c), want)


class Shadowed(unittest.TestCase):
    """mushaf_model.validate.shadowed: a value a place statement states that a statement of the same rank shadows. The
    files have none; planted, the listed statement that once gave Warsh's yāʾ maksūrah at 2:31:12 and 24:33:32 beside
    the place entries (the key's own statement won, and the value was never offered) is named."""

    def test_none_and_planted(self):
        from mushaf_model.sources import RUWAT
        from mushaf_model.statements import Statements, read_dir
        from mushaf_model.validate import shadowed
        sts, keys, lemmas = read_dir()
        self.assertEqual(shadowed(Statements(sts, keys, lemmas), RUWAT), [])
        old = {"id": "{key}@{place}", "rule": "table:hamzatayn_kalimatayn_muttafiq", "kind": "listed",
               "values": {"warsh": ["ibdal_thaniya_ya"]}, "cite": ["wafi 94"], "where": {"place": ["2:31:12", "24:33:32"]}}
        place = next(s for s in sts if s.get("kind") == "place" and s["where"]["place"] == ["2:31:12"])
        planted = [dict(place, values={"warsh": ["tashil_thaniya", "ibdal_thaniya"]}) if s is place else s for s in sts]
        got = shadowed(Statements(planted + [old], keys, lemmas), RUWAT)
        self.assertEqual(len(got), 1, got)
        self.assertTrue(got[0].startswith("2:31:12 warsh hamzatayn_kal_kasr") and "ibdal_thaniya_ya" in got[0], got)
        # the same value stated by both (today's files with the listed statement added back) is no loss
        self.assertEqual([g for g in shadowed(Statements(sts + [old], keys, lemmas), RUWAT) if g.startswith("2:31:12")], [])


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
