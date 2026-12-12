"""The engine's uṣūl gaps against KFGQPC (split from test_engine_gaps, build/fast_tests.md): iltiqāʾ al-sākinayn: the tanwīn's vowel, a checked feature (al-Nisāʾ).
Each test runs the KFGQPC check over whole sūrahs."""
import unittest

from .engine_gaps_kfgqpc import KFGQPCCase
from .needs import sources


@sources
class AgainstKFGQPC(KFGQPCCase):
    """The KFGQPC check over the sūrahs each rule closes."""

    def test_iltiqa_sakinayn_tanwin_is_a_checked_feature(self):
        """4:49:14 فَتِيلًا ٱنظُرۡ: the tanwīn's ḍamm (Nāfiʿ, wafi 216) is a feature, the text unchanged; KFGQPC's Warsh prints it on the
        next word's alif (اُ۟نظُرْ), and the check reads it there (ruled 2026-12-01). Ḥafṣ and al-Bazzī print no vowel: not compared."""
        from .shared import kfgqpc_check as check  # checks.api.check, once per process while nothing is patched
        w = self.m.read("warsh", "4:49", stop=False)[13]
        self.assertEqual((w.slot, w.text), ("4:49:14", w.hafs))
        self.assertEqual([(r.cat, r.chosen, r.text_visible) for r in w.rules], [("iltiqa_sakinayn_tanwin", "damm", False)])
        tested = {r: [(t[1], t[4]) for t in check(r, 4, self.m)["tanwin"] if t[1] == "4:49:14"] for r in ("warsh", "qalun", "susi", "hafs", "bazzi")}
        self.assertEqual(tested, {"warsh": [("4:49:14", "damm")], "qalun": [("4:49:14", "damm")], "susi": [("4:49:14", "kasr")],
                                  "hafs": [], "bazzi": []})
        self.assertNotIn("4:50:1", self.diffs("warsh", 4))


if __name__ == "__main__":
    unittest.main()
