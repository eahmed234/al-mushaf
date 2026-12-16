"""The engine's uṣūl gaps against KFGQPC (split from test_engine_gaps, build/fast_tests.md): iltiqāʾ al-sākinayn: the first sākin's ḍamm before a hamzat waṣl (al-Baqarah and al-Nisāʾ).
Each test runs the KFGQPC check over whole sūrahs (the default reading must be KFGQPC's word: engine_gaps_kfgqpc), and a
planted twin: the wrong vowel planted at the place, the default reading no longer KFGQPC's."""
import unittest

from .engine_gaps_kfgqpc import KFGQPCCase, plant
from .needs import sources


@sources
class AgainstKFGQPC(KFGQPCCase):
    """The KFGQPC check over the sūrahs each rule closes."""

    def test_iltiqa_sakinayn_damm_before_hamzat_wasl(self):
        """2:173:13 فَمَنِ ٱضۡطُرَّ: Nāfiʿ and Ibn Kathīr give the first sākin ḍamm (wafi 214); 4:66:8 أَوِ: Abū ʿAmr too (wafi 216)."""
        for r in ("warsh", "qalun", "bazzi", "qunbul"):
            self.assertAgrees(r, "2:173:13")
        self.assertAgrees("duri_abuamr", "4:66:8")
        self.assertAgrees("susi", "4:66:8")
        self.assertAgrees("hafs", "2:173:13")

    def test_planted_twins(self):
        self.assertCaught("warsh", "2:173:13", plant("warsh", "2:173:13", "iltiqa_sakinayn", ["kasr"]))  # Warsh given kasr
        self.assertCaught("qalun", "2:173:13", plant("qalun", "2:173:13", "iltiqa_sakinayn", ["kasr"]))  # the rule's ḍamm out
        self.assertCaught("susi", "4:66:8", plant("susi", "4:66:8", "iltiqa_sakinayn_aw", ["kasr"]))
        self.assertCaught("hafs", "2:173:13", plant("hafs", "2:173:13", "iltiqa_sakinayn", ["damm"]))


class BeforeAFarshWasl(unittest.TestCase):
    """A sākin before a hamzat waṣl that only the farsh makes (usul_problems iltiqa_sakinayn_before_farsh_wasl; wafi 292): the
    nūn of أَنۡ 20:77 and 26:52 takes kasr for those who read the next word with a hamzat waṣl, and stays sākin for those who
    read a hamzat qaṭʿ. The uṣūl pass of 2026-12-07; fails on 419c3f0."""

    def test_kasr(self):
        from mushaf_model.api import Mushaf
        m = Mushaf()

        def text(rawi, slot):
            su, ay = slot.split(":")[:2]
            return next(w for w in m.read(rawi, f"{su}:{ay}") if w.slot == slot).text
        for s in ("20:77:5", "26:52:4"):
            for r in ("qalun", "bazzi", "ibn_wardan"):
                self.assertTrue(text(r, s).endswith("\u0650"), (r, s))
            for r in ("hafs", "susi"):
                self.assertTrue(text(r, s).endswith("\u06e1"), (r, s))
        self.assertTrue(text("ibn_wardan", "5:32:1").endswith("\u0650"))  # Abū Jaʿfar's من اجل (idah 239)
        self.assertTrue(text("rawh", "5:32:1").endswith("\u06e1"))


if __name__ == "__main__":
    unittest.main()
