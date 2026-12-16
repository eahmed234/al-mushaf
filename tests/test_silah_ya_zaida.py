"""Facts the uṣūl guards of 2026-12-02 found in sūrahs 1-9, read through the model. wafi 68: the pronoun hāʾ after a sākin
and before a mutaḥarrik has Ibn Kathīr's ṣilah (2:249:12, 6:92:3), and only his. wafi 194-196: three yāʾāt al-zawāʾid
that were placed wrongly (ahl samā's is al-Qamar's, not al-Baqarah's; Abū ʿAmr's is at 6:80 and 5:44, not 5:3). Each test fails if the mark is read everywhere or nowhere."""
import unittest

from .needs import sources

WAW, YA = "ۥ", "ۦ"   # the small wāw (ṣilah) and the small yāʾ


@sources
class Silah(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def text(self, rawi, ref, slot):
        return next(w.text for w in self.m.read(rawi, ref, stop=False) if w.slot == slot)

    def test_ibn_kathir_only(self):
        for slot, ref in (("2:249:12", "2:249"), ("6:92:3", "6:92")):
            for rawi in ("bazzi", "qunbul"):
                self.assertIn(WAW, self.text(rawi, ref, slot), (rawi, slot))
            for rawi in ("hafs", "warsh"):
                self.assertNotIn(WAW, self.text(rawi, ref, slot), (rawi, slot))

    def test_ya_zaida_places(self):
        self.assertTrue(self.text("susi", "6:80", "6:80:8").replace("ۚ", "").endswith(YA))
        self.assertNotIn(YA, self.text("susi", "5:3", "5:3:39"))
        self.assertIn(YA, "".join(self.text("susi", "5:44", f"5:44:{i}") for i in (27, 28, 29)))
        self.assertNotIn(YA, self.text("qalun", "2:186", "2:186:9"))
        self.assertNotIn(YA, self.text("bazzi", "2:186", "2:186:9"))
        self.assertIn(YA, self.text("warsh", "2:186", "2:186:9"))


if __name__ == "__main__":
    unittest.main()
