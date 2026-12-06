"""al-Sūsī's idghām kabīr.

Places (usul_problems idgham_kabir_list_misses; fails on 71b6ffe): he merges the dāl of 41:50:6 into 41:50:7 (wafi 62's merged
example, budur 286); wafi 62's iẓhār exception is Hūd 11:10:4-5 only (a fatḥah after a sākin).
NearLetters (idgham_kabir_label_mithlayn; fails on 27360a5): his merge of two near letters carries the mutaqāribayn case
(wafi 53, 62)."""
import unittest

from mushaf_data.api import Mushaf


M = None


def m() -> Mushaf:
    global M
    if M is None:
        M = Mushaf()
    return M


def word(rawi, slot, choice=None, stop=None):
    su, ay = slot.split(":")[:2]
    return next(w for w in m().read(rawi, f"{su}:{ay}", choice=choice, stop=stop) if w.slot == slot)


def rule(w, cat):
    return next((r for r in w.rules if r.cat == cat), None)


class Places(unittest.TestCase):
    def test_fussilat_merged(self):
        r = next(x for x in word("susi", "41:50:6").rules if x.table == "idgham_kabir")
        self.assertEqual(r.chosen, "idgham")
        self.assertIn("\u0651", word("susi", "41:50:7").text[:3])  # the ḍād doubled

    def test_hud_kept(self):
        self.assertFalse([x for x in word("susi", "11:10:4").rules if x.table == "idgham_kabir" and x.chosen == "idgham"])
        self.assertNotIn("\u0651", word("susi", "11:10:5").text[:3])


class NearLetters(unittest.TestCase):
    def test_mutaqarib_case(self):
        self.assertTrue(rule(word("susi", "41:50:6"), "idgham_kabir").case.startswith("mutaqāribayn"))
        self.assertTrue(rule(word("susi", "10:21:6"), "idgham_kabir").case.startswith("mutaqāribayn"))
        self.assertTrue(rule(word("susi", "2:255:27"), "idgham_kabir").case.startswith("mithlayn"))  # يَعۡلَمُ مَا


if __name__ == "__main__":
    unittest.main()
