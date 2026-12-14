"""The engine's uṣūl gaps against KFGQPC (split from test_engine_gaps, build/fast_tests.md): iltiqāʾ al-sākinayn: the tanwīn's vowel, a checked feature (al-Nisāʾ).
Each test runs the KFGQPC check over whole sūrahs, and a planted twin: the other vowel planted at the tanwīn, the vowel no
longer KFGQPC's."""
import unittest

from .engine_gaps_kfgqpc import KFGQPCCase, plant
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
        # the default wajh is the vowel KFGQPC prints on the next word's alif (not only one of the wujūh)
        from checks.kfgqpc import wasl_vowel

        from .shared import kfgqpc_word
        for r in ("warsh", "qalun", "susi", "duri_abuamr"):
            w = next(w for w in self.m.read(r, "4:49", stop=False) if w.slot == "4:49:14")
            self.assertEqual([x.chosen for x in w.rules if x.cat == "iltiqa_sakinayn_tanwin"],
                             [wasl_vowel(kfgqpc_word(r, "4:50:1"))], r)

    def test_planted_twins(self):
        """Warsh given kasr, al-Sūsī given ḍamm at 4:49:14: the wujūh checks.api compares with KFGQPC's vowel no longer hold it."""
        from checks.api import tanwin_features
        from checks.kfgqpc import wasl_vowel
        from mushaf_model import records
        from mushaf_model.api import Mushaf

        from .shared import kfgqpc_word
        for r, wrong in (("warsh", "kasr"), ("susi", "damm")):
            want = wasl_vowel(kfgqpc_word(r, "4:50:1"))
            self.assertIn(want, tanwin_features(self.m, r, "4:49")["4:49:14"], r)
            with plant(r, "4:49:14", "iltiqa_sakinayn_tanwin", [wrong]), records.fresh():
                self.assertNotIn(want, tanwin_features(Mushaf(), r, "4:49")["4:49:14"], r)


if __name__ == "__main__":
    unittest.main()
