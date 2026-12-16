"""data/statements/place_wujuh.yaml (the places whose wujūh differ from the category's elsewhere) names real ruwāt and keys."""
import unittest

from mushaf_core.ruwat import RUWAT
from mushaf_model.api import Mushaf
from mushaf_model.sources import DATA, load_yaml

KEYS = load_yaml(DATA / "statements" / "keys.yaml")


def problems(places: list) -> list:
    out = []
    for e in places:
        if e.get("rawi") not in RUWAT:
            out.append((e.get("word"), "unknown rāwī"))
        if e.get("category") not in KEYS:
            out.append((e.get("word"), "unknown key"))
        if not e.get("wujuh"):
            out.append((e.get("word"), "no wujūh"))
    return out


class PlaceWujuh(unittest.TestCase):
    def test_place_wujuh_name_real_ruwat_and_keys(self):
        places = Mushaf().places
        self.assertTrue(places)
        self.assertEqual(problems(places), [])

    def test_planted_bad_entries_are_caught(self):
        good = Mushaf().places[0]
        for bad, why in (({**good, "rawi": "nobody"}, "unknown rāwī"), ({**good, "category": "no_such_key"}, "unknown key"),
                         ({**good, "wujuh": []}, "no wujūh")):
            self.assertIn(why, [w for _, w in problems([bad])], why)


def case_problems(statements: list) -> list:
    """Every `kind: case` statement of data/statements names each of the twenty ruwāt itself, with a value and a cite (the
    old profiles' and usul tables' rule: a `default:` must not be what gives a rāwī his value). (statement id, rāwī, what)."""
    out = []
    for st in statements:
        if st.get("kind") != "case":
            continue
        vals, cite = st.get("values") or {}, st.get("cite")
        for r in RUWAT:
            if not vals.get(r):
                out.append((st.get("id"), r, "no value" + (" (the default gives it)" if "default" in vals else "")))
            elif not (cite.get(r) if isinstance(cite, dict) else cite):
                out.append((st.get("id"), r, "no cite"))
    return out


class CaseStatements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mushaf_model.statements import read_dir
        cls.st = read_dir()[0]

    @unittest.expectedFailure   # open finding (2026-12-14): nine case statements leave a rāwī to `default:` or to a row with no cite (21 problems: run the test body to list them). STATUS.md, Open
    def test_every_case_names_the_twenty_with_a_cite(self):
        self.assertEqual(case_problems(self.st), [])

    def _first_case(self):
        import copy
        st = copy.deepcopy(next(s for s in self.st if s.get("kind") == "case" and isinstance(s.get("cite"), dict)))
        self.assertEqual(case_problems([st]), [])   # (a good one to plant into)
        return st

    def test_planted_missing_rawi_is_caught(self):
        st = self._first_case()
        del st["values"]["idris"]   # Idrīs left to the default
        self.assertEqual(case_problems([st]), [(st["id"], "idris", "no value (the default gives it)")])

    def test_planted_missing_cite_is_caught(self):
        st = self._first_case()
        st["cite"]["warsh"] = []
        self.assertEqual(case_problems([st]), [(st["id"], "warsh", "no cite")])
