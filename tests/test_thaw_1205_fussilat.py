"""usul_problems ya_idafa_fussilat_rabbi_on_ila: the yāʾ al-iḍāfah of Fuṣṣilat 50 (idah 162, wafi 356) is read at 41:50:19, not
at 41:50:18. Fails on 71b6ffe."""
import unittest

from mushaf_data.api import Mushaf

M = Mushaf()
YA_FATHA = "\u064a\u064e"  # the yāʾ opened


def word(rawi, slot):
    return next(w for w in M.read(rawi, "41:50") if w.slot == slot)


class Fussilat(unittest.TestCase):
    def test_opened_on_rabbi(self):
        for r in ("qalun", "warsh", "duri_abuamr", "susi", "ibn_wardan", "ibn_jammaz"):
            self.assertTrue(word(r, "41:50:19").text.endswith(YA_FATHA), r)
            self.assertFalse([x for x in word(r, "41:50:18").rules if x.table == "ya_idafa"], r)

    def test_sukun_readers_keep_the_yaa(self):
        for r in ("hafs", "shuba", "bazzi"):
            self.assertFalse(word(r, "41:50:19").text.endswith(YA_FATHA), r)


if __name__ == "__main__":
    unittest.main()
