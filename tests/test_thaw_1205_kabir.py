"""usul_problems idgham_kabir_list_misses: al-Sūsī merges the dāl of 41:50:6 into 41:50:7 (wafi 62's merged example, budur 286);
wafi 62's iẓhār exception is Hūd 11:10:4-5 only (a fatḥah after a sākin). Fails on 71b6ffe."""
import unittest

from mushaf_data.api import Mushaf

M = Mushaf()


def word(slot):
    su, ay = slot.split(":")[:2]
    return next(w for w in M.read("susi", f"{su}:{ay}") if w.slot == slot)


class Kabir(unittest.TestCase):
    def test_fussilat_merged(self):
        r = next(x for x in word("41:50:6").rules if x.table == "idgham_kabir")
        self.assertEqual(r.chosen, "idgham")
        self.assertIn("\u0651", word("41:50:7").text[:3])  # the ḍād doubled

    def test_hud_kept(self):
        self.assertFalse([x for x in word("11:10:4").rules if x.table == "idgham_kabir" and x.chosen == "idgham"])
        self.assertNotIn("\u0651", word("11:10:5").text[:3])


if __name__ == "__main__":
    unittest.main()
