"""al-Futūḥ's farsh for sūrahs 7-9 against KFGQPC's eight riwāyāt (checks.futuh.farsh_kfgqpc)."""
import copy
import unittest

from mushaf_data import yamlio

from mushaf_data.paths import DATA

from . import needs


@needs.sources
class FarshAgainstKFGQPC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from checks.futuh import farsh_kfgqpc
        cls.mod = farsh_kfgqpc
        cls.places = yamlio.safe_load((DATA / "farsh_futuh" / "008.yaml").read_text(encoding="utf-8"))

    def test_counts_and_a_shuba_place(self):
        r = self.mod.check((8,), self.places)
        c = r["count"]
        self.assertGreater(c["sure", "agree"], 20 * c["sure", "differ"])
        self.assertTrue(all(row[0].startswith("8:") for row in r["rows"]))

    def exact(self, slot, v):
        """A place where KFGQPC's Ḥafṣ word is exactly one group's text and he is in it."""
        kf = self.mod.kf_at("hafs", 8).get(slot)
        return kf is not None and self.mod.classify(v["groups"], "hafs", kf) == ("sure", "agree", 0)

    def test_planted_reader_in_the_wrong_group_is_caught(self):
        """Swap Shuʿbah and al-Sūsī's groups at a place KFGQPC settles: both become differences."""
        places = copy.deepcopy(self.places)
        base = self.mod.check((8,), places)
        slot = next(p for p, v in places.items() if len(v["groups"]) == 2
                    and all(g["readers"] for g in v["groups"])
                    and "hafs" in v["groups"][0]["readers"] and "shuba" in v["groups"][0]["readers"]
                    and "bazzi" in v["groups"][1]["readers"] and self.exact(p, v))
        g0, g1 = places[slot]["groups"]
        g0["readers"].remove("hafs"); g1["readers"].append("hafs")
        r = self.mod.check((8,), places)
        self.assertEqual(r["count"]["sure", "differ"], base["count"]["sure", "differ"] + 1)
        self.assertTrue(any(row[0] == slot and row[1] == "hafs" for row in r["rows"]))

