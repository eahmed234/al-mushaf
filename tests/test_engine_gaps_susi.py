"""The engine's uṣūl gaps against KFGQPC (split from test_engine_gaps, build/fast_tests.md): al-Sūsī's idghām kabīr and the mīm of the plural (susi 2 and 3, duri_abuamr 2).
Each test runs the KFGQPC check over whole sūrahs."""
import unittest

from .engine_gaps_kfgqpc import KFGQPCCase
from .needs import sources


@sources
class AgainstKFGQPC(KFGQPCCase):
    """The KFGQPC check over the sūrahs each rule closes."""

    def test_ha_mim_jam_kasr_of_the_mim(self):
        self.assertNotIn("2:61:38", self.diffs("duri_abuamr"))

    def test_idgham_kabir_keeps_the_tanwin(self):
        self.assertNotIn("2:79:1", self.diffs("susi"))

    def test_mutaqaribayn_across_two_words(self):
        """2:30:22 لَكَ قَالَ ... al-Sūsī's pairs from wafi 61-64 (3:185:11 زُحۡزِحَ عَنِ, 2:35:10 حَيۡثُ شِئۡتُمَا, 2:200:14 يَقُولُ رَبَّنَآ)."""
        for slot, s in (("3:185:11", 3), ("2:35:10", 2), ("2:200:14", 2), ("2:30:22", 2)):
            self.assertNotIn(slot, self.diffs("susi", s))

    def test_silah_before_an_idgham(self):
        """2:249:31 جَاوَزَهُۥ هُوَ: KFGQPC's al-Sūsī prints جَاوَزَه (wafi 53, ghayth-1 40, budur 53)."""
        self.assertNotIn("2:249:31", self.diffs("susi", 2))
        self.assertNotIn("2:249:31", self.diffs("duri_abuamr", 2))  # al-Dūrī: iẓhār, the ṣilah stays (جَاوَزَهُۥ)


if __name__ == "__main__":
    unittest.main()
