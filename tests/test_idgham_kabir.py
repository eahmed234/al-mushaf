"""al-Sūsī's idghām kabīr.

Places (usul_problems idgham_kabir_list_misses; fails on 71b6ffe): he merges the dāl of 41:50:6 into 41:50:7 (wafi 62's merged
example, budur 286); wafi 62's iẓhār exception is Hūd 11:10:4-5 only (a fatḥah after a sākin).
NearLetters (idgham_kabir_label_mithlayn; fails on 27360a5): his merge of two near letters carries the mutaqāribayn case
(wafi 53, 62)."""
import unittest

from mushaf_model.api import Mushaf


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


class YaZaidaBetween(unittest.TestCase):
    """A yāʾ zāʾidah kept in waṣl stands between the two letters (usul_problems idgham_kabir_ya_zaida_between; wafi 194):
    al-Sūsī does not merge 18:24:12 يَهۡدِيَنِۦ. The uṣūl pass of 2026-12-07; fails on 419c3f0."""

    def test_kept_yaa(self):
        for r in ("susi", "duri_abuamr"):
            w = word(r, "18:24:12")
            self.assertIsNone(rule(w, "idgham_kabir"), r)
            self.assertTrue(w.text.endswith("\u06e6"), (r, w.text))


class HamzahSaffat(unittest.TestCase):
    """Ḥamzah's idghām of the tāʾ (usul_problems hamzah_idgham_saffat_dhariyat; wafi 350, idah 68): والصافات صفا and its three
    fellows for both his ruwāt; فالملقيات ذكرا and فالمغيرات صبحا Khallād's khulf. Khalaf al-ʿĀshir shows all. Fails on 419c3f0."""

    def test_the_four(self):
        for s in ("37:1:1", "37:2:1", "37:3:1", "51:1:1"):
            for r in ("khalaf_an_hamzah", "khallad"):
                self.assertEqual(rule(word(r, s), "idgham_kabir").chosen, "idgham", (r, s))
            self.assertEqual(rule(word("ishaq", s), "idgham_kabir").chosen, "izhar", s)
        self.assertTrue(word("khallad", "37:1:2").text.startswith("\u0635\u0651"))

    def test_khallad_khulf(self):
        for s in ("77:5:1", "100:3:1"):
            self.assertEqual(list(rule(word("khallad", s), "idgham_kabir").wujuh), ["idgham", "izhar"], s)
            self.assertEqual(list(rule(word("khalaf_an_hamzah", s), "idgham_kabir").wujuh), ["izhar"], s)


if __name__ == "__main__":
    unittest.main()
