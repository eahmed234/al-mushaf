"""The verses that give the rulings (render/shawahid_data.py, data/shawahid): whose verse a reader gets, that every farsh word has its verse,
and that a fault in the data is found. That every uṣūl rule on every word of the site has one is asked of the packs by
`python3 -m render.shawahid_data build` (tools/ship.py --site, CI); here the asking is shown to catch a gap."""
import copy
import json
import unittest

from mushaf_core.paths import ROOT
from mushaf_core.ruwat import QARI, RUWAT
from render import shawahid_data as D

CASES = json.loads((ROOT / "tests/fixtures/shawahid_cases.json").read_text(encoding="utf-8"))


class Lookup(unittest.TestCase):
    """The cases web/test/shawahid.test.ts holds the reader's own lookup to."""

    def test_whose_verse(self):
        for c in CASES["cases"]:
            got = D.shahid(CASES["usul"].get(c["rule"], {}), c["rawi"], c.get("wajh", ""), c.get("slot"))
            self.assertEqual(list(got) if got else None, c["want"], c["why"])

    def test_the_forms_of_a_stop(self):
        for f in CASES["forms"]:
            self.assertEqual(D.form_rules(f["labels"]), f["want"])


class Data(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.places = D.load(), D.farsh_places()

    def test_no_problem(self):
        self.assertEqual(D.problems(self.d, self.places), [])

    def faults(self, change) -> list[str]:
        d = {**self.d, "farsh": copy.deepcopy(self.d["farsh"]), "usul": copy.deepcopy(self.d["usul"])}
        change(d)
        return D.problems(d, self.places)

    def test_a_planted_fault_is_found(self):
        def row(word_at):
            return lambda d: next(r for r in d["farsh"] if word_at in r["places"])
        yakhda = row("2:9:6")
        planted = {
            "a verse past the poem's end": lambda d: yakhda(d).update(shatibiyyah=[1174]),
            "verses out of order": lambda d: yakhda(d).update(shatibiyyah=[446, 445]),
            "a farsh word of the seven with no verse": lambda d: yakhda(d).pop("shatibiyyah"),
            "an imām who leaves his aṣl and is not named": lambda d: yakhda(d)["durrah"].pop("yaqub"),
            "an imām who is not of the three": lambda d: yakhda(d)["durrah"].update(nafi=[62]),
            "a word no farsh place has": lambda d: yakhda(d)["places"].append("2:9:1"),
            "a word that is not one": lambda d: yakhda(d)["places"].append("2:9"),
            "a row taken out": lambda d: d["farsh"].remove(yakhda(d)),
            "a rule's verse of the other poem's length": lambda d: d["usul"]["badal"]["durrah"].append({"verses": [242]}),
            "one of the seven under the Durrah": lambda d: d["usul"]["badal"]["durrah"].append({"verses": [22], "readers": ["warsh"]}),
            "one of the three under al-Shāṭibiyyah": lambda d: d["usul"]["badal"]["shatibiyyah"].append({"verses": [171], "readers": ["yaqub"]}),
            "a reader misspelt": lambda d: d["usul"]["badal"]["shatibiyyah"].append({"verses": [171], "readers": ["wersh"]}),
            "an unknown key": lambda d: d["usul"]["badal"]["shatibiyyah"].append({"verses": [171], "wujooh": ["qasr"]}),
            "`none` with no reason": lambda d: d["usul"]["badal"].update(none=[{"readers": ["warsh"]}]),
            "`none` and verses": lambda d: d["usul"]["badal"].update(none="nothing"),
            "silent of one of the seven": lambda d: d["usul"]["badal"].update(silent=["warsh"]),
        }
        for what, change in planted.items():
            with self.subTest(what):
                self.assertTrue(self.faults(change), what)

    def test_a_poem_a_verse_short(self):
        d = copy.deepcopy(self.d)
        d["matn"]["durrah"]["verses"].pop(241)
        self.assertTrue(D.problems(d))

    def test_the_bundle_names_ruwat_and_carries_no_note(self):
        b = D.bundle(self.d)
        names = {r for row in b["usul"].values() for p in D.VERSES for e in row.get(p, ()) for r in e.get("readers", ())}
        names |= {r for row in b["usul"].values() for r in row.get("silent", ())}
        self.assertLessEqual(names, set(RUWAT))
        self.assertNotIn("note", {k for row in b["usul"].values() for p in D.VERSES for e in row.get(p, ()) for k in e})
        self.assertEqual({p: len(v) for p, v in b["poems"].items()}, D.VERSES)
        self.assertLessEqual({i for _, durr in b["farsh"].values() for i in durr}, set(D.ASL))
        self.assertEqual(set(D.ASL), {q for q, rs in QARI.items() if set(rs) <= set(RUWAT[14:])})


class Coverage(unittest.TestCase):
    """What the site shows is asked for its verse: made-up rules on two words."""
    USUL = {"madd": {"shatibiyyah": [{"verses": [168]}], "durrah": [{"verses": [22], "readers": ["abu_jafar", "yaqub"]}], "silent": ["khalaf_ashir"]},
            "own": {"shatibiyyah": [{"verses": [171], "readers": ["warsh"], "words": ["2:1:1"]}], "none": [{"why": "x", "readers": ["warsh"], "words": ["2:1:2"]}]},
            "tahrir": {"none": "in neither poem"}}
    WORDS = {"warsh": [("madd", "tul", "2:1:1"), ("own", "qasr", "2:1:1"), ("own", "qasr", "2:1:2"), ("tahrir", "", "2:1:1")],
             "rawh": [("madd", "qasr", "2:1:1")], "idris": [("madd", "tawassut", "2:1:1")]}

    def gaps(self, words=(), usul=None):
        d = {"matn": {p: {"verses": {}} for p in D.VERSES}, "farsh": [], "usul": usul or self.USUL}
        rows = [(rule, wajh, [slot], [r]) for r, ws in self.WORDS.items() for rule, wajh, slot in (*ws, *(w for who, w in words if who == r))]
        return D.uncovered(d, [], rows)

    def test_all_covered(self):
        self.assertEqual(self.gaps(), [])

    def test_a_gap_is_named(self):
        self.assertIn("no verse for warsh", self.gaps([("warsh", ("own", "qasr", "2:1:3"))])[0], "a word no entry speaks of")
        self.assertIn("no verse for rawh", self.gaps([("rawh", ("own", "qasr", "2:1:1"))])[0], "an imām the Durrah is not said to be silent of")
        self.assertIn("does not have it", self.gaps([("warsh", ("new_rule", "", "2:1:1"))])[0], "a rule the file does not have")
        usul = copy.deepcopy(self.USUL)
        del usul["madd"]["silent"]
        self.assertIn("no verse for idris", self.gaps(usul=usul)[0], "`silent` taken out")


if __name__ == "__main__":
    unittest.main()
