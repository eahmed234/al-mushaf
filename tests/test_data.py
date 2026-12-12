"""data/statements/place_wujuh.yaml (the places whose wujūh differ from the category's elsewhere) names real ruwāt and keys."""
import unittest

from mushaf_data.ruwat import RUWAT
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
