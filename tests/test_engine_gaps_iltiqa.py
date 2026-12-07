"""The engine's uṣūl gaps against KFGQPC (split from test_engine_gaps, build/fast_tests.md): iltiqāʾ al-sākinayn: the first sākin's ḍamm before a hamzat waṣl (al-Baqarah and al-Nisāʾ).
Each test runs the KFGQPC check over whole sūrahs with the rule in place and planted out."""
import unittest
from unittest import mock

from mushaf_data import usul_tables

from .engine_gaps_kfgqpc import KFGQPCCase, without
from .needs import sources


@sources
class AgainstKFGQPC(KFGQPCCase):
    """The KFGQPC check over the sūrahs each rule closes, with the rule planted out."""

    def test_iltiqa_sakinayn_damm_before_hamzat_wasl(self):
        """2:173:13 فَمَنِ ٱضۡطُرَّ: Nāfiʿ and Ibn Kathīr give the first sākin ḍamm (wafi 214); 4:66:8 أَوِ: Abū ʿAmr too (wafi 216)."""
        for r in ("warsh", "qalun", "bazzi", "qunbul"):
            self.assertNotIn("2:173:13", self.diffs(r))
        self.assertNotIn("4:66:8", self.diffs("duri_abuamr", 4))
        self.assertNotIn("4:66:8", self.diffs("susi", 4))
        self.assertNotIn("2:173:13", self.diffs("hafs"))
        real = usul_tables.listed_wujuh
        plant = lambda r, c, s: {"kasr": ["planted"]} if (r, s) == ("warsh", "2:173:13") else real(r, c, s)  # noqa: E731
        with mock.patch.object(usul_tables, "listed_wujuh", plant):  # planted: Warsh given the wrong vowel
            self.assertIn("2:173:13", self.diffs("warsh"))
        with without("iltiqa_sakinayn"):  # planted: no such category
            self.assertIn("2:173:13", self.diffs("qalun"))
        with without("iltiqa_sakinayn_aw"):
            self.assertIn("4:66:8", self.diffs("susi", 4))


class BeforeAFarshWasl(unittest.TestCase):
    """A sākin before a hamzat waṣl that only the farsh makes (usul_problems iltiqa_sakinayn_before_farsh_wasl; wafi 292): the
    nūn of أَنۡ 20:77 and 26:52 takes kasr for those who read the next word with a hamzat waṣl, and stays sākin for those who
    read a hamzat qaṭʿ. The uṣūl pass of 2026-12-07; fails on 419c3f0."""

    def test_kasr(self):
        from mushaf_data.api import Mushaf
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
