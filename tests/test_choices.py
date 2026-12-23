"""A rāwī's choices: what a place offers, in what order, and what choosing one changes."""
import itertools
import unittest

from mushaf_core.ruwat import RUWAT
from mushaf_core.text import clusters
from mushaf_model import api
from mushaf_model.text import IMALA

from . import needs
from .needs import sources
from .shared import mushaf, planted, rule, rule_wujuh, stopped, values, word, words


CASES_B = [("khalaf_an_hamzah", "2:118"), ("khalaf_an_hamzah", "2:14"), ("khallad", "2:14"), ("hisham", "97")]
# (rāwī, reference, stop)
CASES = [
    ("warsh", "2:1-25", False),              # badal, taqlīl, their taḥrīr refusals, naql
    ("warsh", "1:1-2:5", False),             # over a sūrah's end
    ("qalun", "2:1-20", False),              # the ṣilah of the mīm, tied to its hamzah's
    ("susi", "3:1-40", False),               # idghām kabīr
    ("khalaf_an_hamzah", "112:1-114:6", None),   # over two sūrahs' ends, Ḥamzah's sakt
    ("khalaf_an_hamzah", "2:14", None),      # stop forms (three)
    ("khalaf_an_hamzah", "3:3", None),       # stop forms (naql)
    ("hisham", "3:5", None),                 # stop forms (four)
    ("hisham", "2:1-10", True),
    ("warsh", "107", False),                 # a farsh choice
    ("ibn_dhakwan", "69:38-52", None),       # two farsh choices
    ("khallad", "1:6", None),                # two farsh texts of the same letters, told apart by the feature
    ("qalun", "43:19", None),                # a farsh choice that changes which rules the word has
    ("khallad", "2:14", True),
    ("khallad", "2:14", False),              # the same āyah read on: no stop form
]


def _said(f):
    try:
        return f()
    except ValueError as e:
        return str(e)


KILTA = "18:33:1"
SECOND = {**dict.fromkeys(("warsh", "duri_abuamr", "susi"), "taqlil"),
          **dict.fromkeys(("khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ishaq", "idris"), "imala")}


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
        """2:20:17 idghām and iẓhār; the span's other places izhār only, before it and after it."""
        for ref in ("2:20-2:30", "2:17-2:30"):
            ch = self.m.choices("ruways", ref)
            self.assertEqual(list(ch["idgham_kabir@2:20:17"]), ["idgham", "izhar"])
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
        self.assertEqual(r["2:20:17"][:2], (["idgham", "izhar"], "idgham"))
        self.assertTrue(before and all(r[s][:2] == (["izhar"], "izhar") for s in before))

    def test_every_place_entry(self):
        """Every place statement: its own key exactly where its wujūh differ from `elsewhere`."""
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
    PAGES = {("ruways", "idgham_kabir", "2:20:17"): ["idgham", "izhar"],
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
        """The check above catches a wrong order and a dropped wajh: 15:61's order (qaṣr first) and two wujūh only."""
        ch = {"hamzatayn_kal_kasr@24:33:32": ["tashil_thaniya", "ibdal_thaniya", "ibdal_thaniya_ishba", "ibdal_thaniya_ya"]}
        self.assertNotEqual(self.offered(ch, "hamzatayn_kal_kasr", "24:33:32"),
                            self.PAGES["warsh", "hamzatayn_kal_kasr", "24:33:32"])
        ch = {"hamzatayn_kal_kasr@2:31:12": ["tashil_thaniya", "ibdal_thaniya"]}
        self.assertNotEqual(self.offered(ch, "hamzatayn_kal_kasr", "2:31:12"),
                            self.PAGES["warsh", "hamzatayn_kal_kasr", "2:31:12"])

    def test_the_wujuh_as_written(self):
        """Each wajh at the new places reads as the print draws its length: the ibdāl with
        madd a maddah on the alif, with qaṣr none; the yāʾ maksūrah a yāʾ; tas-hīl the eased alif. The default reading
        stays."""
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
            # the ibdāl's madd letter: before a sākin (2:31:13 إن كنتم) its ishbāʿ, the maddah; before the nūn that took a
            # vowel (24:33, 33:32, 33:50) qaṣr, none (wafi 93-94, budur 28)
            sakin = slot == "2:31:12"
            self.assertTrue(nxt["ibdal_thaniya"].startswith("\u0627")
                            and ("\u0653" in nxt["ibdal_thaniya"][:2]) == sakin
                            and "\u06ec" not in nxt["ibdal_thaniya"], (rawi, slot, nxt))
            if "ibdal_thaniya_ya" in nxt:
                # the alif kept, the kasrah on it, a small yāʾ over it (decisions.md, "The same rule in waṣl")
                self.assertTrue(nxt["ibdal_thaniya_ya"].startswith("\u0627\u0650\u06e7"), (rawi, slot, nxt))

    def test_switches_follow(self):
        sw = self.m.switches("ruways", "2:17-2:30")
        c = {"idgham_kabir@2:20:17": "izhar"}   # (his second way there: the default is the idghām)
        default = {w.slot: w.text for w in self.m.read("ruways", "2:17-2:30")}
        want = {w.slot: w.text for w in self.m.read("ruways", "2:17-2:30", choice=c) if w.text != default[w.slot]}
        self.assertIn("2:20:17", want)
        self.assertEqual(sw(c), want)


class Shadowed(unittest.TestCase):
    """mushaf_model.validate.shadowed: a value a place statement states that a statement of the same rank shadows. The
    files have none; planted, a listed statement that gives Warsh's yāʾ maksūrah at 2:31:12 and 24:33:32 beside
    the place entries (the key's own statement wins, and the value is never offered) is named."""

    def test_none_and_planted(self):
        from mushaf_model.sources import RUWAT
        from mushaf_model.statements import read_dir
        from mushaf_model.validate import shadowed
        sts, keys, lemmas = read_dir()
        self.assertEqual(shadowed((sts, keys, lemmas), RUWAT), [])
        old = {"id": "{key}@{place}", "rule": "table:hamzatayn_kalimatayn_muttafiq", "kind": "listed",
               "values": {"warsh": ["ibdal_thaniya_ya"]}, "cite": ["wafi 94"], "where": {"place": ["2:31:12", "24:33:32"]}}
        place = next(s for s in sts if s.get("kind") == "place" and s["where"]["place"] == ["2:31:12"])
        planted = [dict(place, values={"warsh": ["tashil_thaniya", "ibdal_thaniya"]}) if s is place else s for s in sts]
        got = shadowed((planted + [old], keys, lemmas), RUWAT)
        self.assertEqual(len(got), 1, got)
        self.assertTrue(got[0].startswith("2:31:12 warsh hamzatayn_kal_kasr") and "ibdal_thaniya_ya" in got[0], got)
        # the same value stated by both (today's files with the listed statement added back) is no loss
        self.assertEqual([g for g in shadowed((sts + [old], keys, lemmas), RUWAT) if g.startswith("2:31:12")], [])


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
    """`choices()` lists `waqf` and `read()` refuses an unknown label."""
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


@sources
class AKeyChosen(unittest.TestCase):
    """What a passage lets a reader choose and what a choice reads: a key tied to another follows it, a value that is not offered
    is refused, so is a selection the taḥrīr bars, and the stop form chosen is read."""
    TIE = {"silah_mim", "silah_mim_hamza"}

    def test_a_tied_key_follows(self):
        """Qālūn's ṣilah of the mīm before a hamzah moves with his ṣilah elsewhere (2:6): one choice, not two. Without
        the row that ties them they are two."""
        def read(**choice):
            ws = words("qalun", "2:6", **choice).values()
            return {(r.cat, r.chosen) for w in ws for r in w.rules if r.cat in self.TIE}
        offered = mushaf().choices("qalun", "2:6")
        self.assertEqual(self.TIE & set(offered), {"silah_mim"})
        first, second = offered["silah_mim"]
        self.assertEqual(read(), {(k, first) for k in self.TIE})
        self.assertEqual(read(silah_mim=second), {(k, second) for k in self.TIE})

        def untied(rows):
            return [r for r in rows if set(r.get("keys") or ()) != self.TIE]
        with planted({"relations/equalities.yaml": untied}) as m:
            self.assertLessEqual(self.TIE, set(m.choices("qalun", "2:6")))

    def test_the_tahrir_refuses(self):
        """Warsh's longer badal beside a shorter ʿāriḍ: refused by the rows of the data, and by nothing else."""
        choice = {"badal": "tul", "madd_arid": "qasr"}
        with self.assertRaisesRegex(ValueError, "^taḥrīr: .*'badal': 'tul'"):
            words("warsh", "2:1-10", **choice)
        with planted({"relations/implications.yaml": lambda rows: []}) as m:
            ws = words("warsh", "2:1-10", m=m, **choice).values()
            self.assertEqual({r.chosen for w in ws for r in w.rules if r.cat == "badal"}, {"tul"})

    def test_a_listed_word_has_its_own_key(self):
        """The word of 7:111:2 and 26:36:2 keeps its hamzah for al-Sūsī (wafi 100), whose other sākin hamzahs are ibdāl: each
        place names its own rule, and a passage that begins there does not name it for the words after it."""
        def named(m, ref):
            return {w.slot: r.chosen for w in m.read("susi", ref) for r in w.rules if r.cat == "ibdal_sakin"}
        places = {"7:111:2": "7:111-120", "26:36:2": "26:36-45"}
        for slot, ref in places.items():
            got = named(mushaf(), ref)
            self.assertEqual(got.pop(slot), "tahqiq")
            self.assertEqual(set(got.values()), {"ibdal"}, ref)
            self.assertEqual(list(mushaf().choices("susi", ref)[f"ibdal_sakin@{slot}"]), ["tahqiq"])
            self.assertEqual(named(mushaf(), slot.split(":")[0])[slot], "tahqiq")

        def one_key(rows):   # the broken input: the two places share the key of all the others
            next(r for r in rows if "lemma" in r["where"])["id"] = "{key}"
        with planted({"statements/ibdal_sakin.yaml": one_key}) as m:
            for slot in places:
                self.assertEqual(named(m, slot.split(":")[0])[slot], "ibdal")

    def test_a_value_not_offered(self):
        k = next(k for k, v in mushaf().choices("warsh", "2:1-10").items() if len(v) > 1)
        with self.assertRaisesRegex(ValueError, "here; has"):
            words("warsh", "2:1-10", **{k: "no_such_value"})

    def test_stop_forms(self):
        """Each form offered is read where it is chosen, and the first is the default reading's."""
        def last(**choice):
            return list(words("khallad", "2:14", **choice).values())[-1]
        labels = list(mushaf().choices("khallad", "2:14")["waqf"])
        self.assertGreater(len(labels), 1)
        self.assertEqual([last(waqf=x).waqf for x in labels], labels)
        self.assertEqual(len({last(waqf=x).text for x in labels}), len(labels))
        self.assertEqual(last(), last(waqf=labels[0]))
        with self.assertRaises(ValueError):
            last(waqf="no_such_form")


@sources
class Switches(unittest.TestCase):
    """A choice switched over the default reading (`Mushaf.switches`) is the whole reading under that choice, compared word by
    word; a choice the taḥrīr refuses is refused by both in the same words."""

    def test_a_switched_reading_is_the_whole_reading(self):
        m, changed, refused = mushaf(), set(), 0
        for rawi, ref, stop in CASES:
            default = {w.slot: w.text for w in m.read(rawi, ref, stop=stop)}
            sw = m.switches(rawi, ref, stop)
            self.assertEqual(sw({}), {})
            one = [{k: v} for k, vs in m.choices(rawi, ref, stop).items() for v in list(vs)[1:]]
            two = [a | b for a, b in itertools.combinations(one, 2) if a.keys() != b.keys()]
            for c in one + two[:200]:
                whole = _said(lambda: {w.slot: w.text for w in m.read(rawi, ref, c, stop, marks=True)})
                got = _said(lambda: sw(c))
                if isinstance(whole, str):
                    refused += 1
                    self.assertEqual(got, whole, (rawi, ref, c))
                    continue
                self.assertEqual({**default, **got}, whole, (rawi, ref, c))
                if whole != default:
                    changed.add((rawi, ref, stop, next(iter(c)).split(":")[0]))
        # (switches that changed nothing would agree with anything)
        self.assertGreater(refused, 0)
        self.assertIn(("qalun", "43:19", None, "farsh"), changed)
        self.assertIn(("khallad", "2:14", True, "waqf"), changed)
        self.assertNotIn(("khallad", "2:14", False, "waqf"), changed)


@needs.sources
class Kilta(unittest.TestCase):
    """The alif of kiltā 18:33:1 at a stop (wafi 150, budur 193; docs/decisions.md, 2026-12-23)."""

    def test_fath_first_and_the_other_where_the_page_gives_it(self):
        for r in RUWAT:
            w = stopped(r, KILTA)
            self.assertEqual(values(w, "imala_listed"), ["fath"] + ([SECOND[r]] if r in SECOND else []), r)
            self.assertNotIn(IMALA, w.text, r)
        for r, v in SECOND.items():
            self.assertIn(IMALA, stopped(r, KILTA, **{f"imala_listed@{KILTA}": v}).text, r)

    def test_nothing_in_wasl(self):
        for r in RUWAT:
            self.assertNotIn(IMALA, word(r, KILTA).text, r)
            self.assertNotIn(f"imala_listed@{KILTA}", mushaf().choices(r, "18:33", stop=False), r)


@needs.sources
class YaAsafa(unittest.TestCase):
    """yā asafā 12:84:4 for al-Dūrī ʿan Abī ʿAmr (wafi 149, budur 167)."""
    KEY = "imala_ya@12:84:4"

    def test_al_duris_two(self):
        self.assertEqual(list(mushaf().choices("duri_abuamr", "12:84")[self.KEY]), ["taqlil", "fath"])
        self.assertIn(IMALA, word("duri_abuamr", "12:84:4").text)
        self.assertNotIn(IMALA, word("duri_abuamr", "12:84:4", **{self.KEY: "fath"}).text)

    def test_the_other_words_of_the_row_keep_one(self):
        for s in ("5:31:13", "11:72:2", "25:28:1", "39:56:4"):
            self.assertEqual(rule(word("duri_abuamr", s), "imala_ya").wujuh.keys(), {"taqlil"}, s)


@needs.sources
class RuwaysAjmiu(unittest.TestCase):
    """Ruways's 10:71:20 (idah 276-277)."""

    def test_the_qat_first(self):
        texts = list(mushaf().choices("ruways", "10:71")["farsh:10:71:20"])
        self.assertEqual(len(texts), 2)
        self.assertEqual([("\u0623" in t, "\u0671" in t) for t in texts], [(True, False), (False, True)])
        self.assertIn("\u0623", word("ruways", "10:71:20").text)


@needs.sources
class AlanBesideTheLin(unittest.TestCase):
    """budur 147 gives the līn both lengths with the short badal of the lām; dabba 201-202 does not forbid it. The ṭūl of the
    līn beside the tawassuṭ of the badal stays refused."""
    PLACES = ("10:51:7", "10:91:1")
    PAIRS = [("qasr", "tawassut"), ("qasr", "tul"), ("tawassut", "tawassut"), ("tul", "tawassut"), ("tul", "tul")]

    def allowed(self, slot, m=None):
        """The pairs of the word's badal and the līn that sūrah 10, which has both, is read with."""
        out = []
        for b in ("qasr", "tawassut", "tul"):
            for lin in ("tawassut", "tul"):
                rest = {"badal": "tul"}   # (the other words read what this word's badal goes with)
                if b == "tawassut":
                    rest = {"badal": b, "imala_ya": "taqlil", "imala_alif_tanith": "taqlil"}
                try:
                    (m or mushaf()).read("warsh", "10", {**rest, f"badal@{slot}": b, "lin_hamz": lin}, False)
                    out.append((b, lin))
                except ValueError as e:
                    self.assertIn("taḥrīr", str(e))
        return out

    def test_the_short_badal_goes_with_both(self):
        for s in self.PLACES:
            self.assertEqual(self.allowed(s), self.PAIRS, s)

    def test_without_the_pair_in_the_row(self):
        """The broken input: the rows without the pair."""
        def old(rows):
            for r in rows:
                if r["id"].startswith("warsh_alan_lin_"):
                    r["allowed"].remove(["qasr", "tul"])
        with planted({"relations/implications.yaml": old}) as m:
            for s in self.PLACES:
                self.assertNotIn(("qasr", "tul"), self.allowed(s, m), s)


class PlacesOfThePage(unittest.TestCase):
    """Uṣūl places whose one wajh, or whose first, is the page's."""
    FIRST = {("hisham", "20:75:2", "silah_ha"): ["silah", "none"],          # wafi 70: his by the poem's way the ishbāʿ alone
             ("qalun", "20:75:2", "silah_ha"): ["none", "silah"],           # wafi 70: both, no preference
             ("duri_abuamr", "89:15:11", "ya_zaida"): ["dropped", "kept_wasl"],   # wafi 194-195
             ("susi", "89:16:10", "ya_zaida"): ["dropped", "kept_wasl"],
             ("qalun", "89:15:11", "ya_zaida"): ["kept_wasl"],
             ("bazzi", "28:78:6", "ya_idafa"): ["sukun", "opened"],         # wafi 187, budur 243
             ("qunbul", "28:78:6", "ya_idafa"): ["opened", "sukun"],
             ("warsh", "53:5:3", "imala"): ["taqlil"],                      # wafi 149
             ("warsh", "93:1:1", "imala"): ["taqlil"],
             ("warsh", "91:1:2", "imala"): ["fath", "taqlil"],              # (with the hāʾ his khulf stays: wafi 149)
             ("ibn_dhakwan", "3:39:7", "imala"): ["imala"]}

    def test_the_order(self):
        self.assertEqual({k: rule_wujuh(*k) for k in self.FIRST}, self.FIRST)

    def test_the_other_order_is_seen(self):
        self.assertNotEqual(rule_wujuh("qunbul", "28:78:6", "ya_idafa"), self.FIRST["bazzi", "28:78:6", "ya_idafa"])


if __name__ == "__main__":
    unittest.main()
