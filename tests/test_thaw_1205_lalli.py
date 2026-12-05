"""usul_problems ya_idafa_lalli_wrong_places: the لعلي row of ya_idafa (wafi 187: six places) is placed at its six places only,
not at the 21 other words the anchor's skeleton folding gave it. Fails on 71b6ffe."""
import unittest

from mushaf_data import usul_tables
from mushaf_data.api import Mushaf

SIX = {"12:46:17", "20:10:10", "23:100:1", "28:29:18", "28:38:19", "40:36:7"}


class Lalli(unittest.TestCase):
    def test_the_entry_has_the_six_places(self):
        e = next(x for x in usul_tables.tables()["ya_idafa"]["listed"] if (x.get("words") or [""])[0] == "لعلي")
        self.assertEqual(set(e["places"]), SIX)

    def test_no_yaa_rule_on_other_words(self):
        m = Mushaf()
        for rawi, slot in (("hisham", "2:255:49"), ("qalun", "16:60:9"), ("ibn_dhakwan", "16:60:9")):
            su, ay = slot.split(":")[:2]
            w = next(w for w in m.read(rawi, f"{su}:{ay}") if w.slot == slot)
            self.assertFalse([r for r in w.rules if r.table == "ya_idafa"], (rawi, slot))


if __name__ == "__main__":
    unittest.main()
