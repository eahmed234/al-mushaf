"""The engine's uṣūl gaps against KFGQPC (split from test_engine_gaps, build/fast_tests.md): al-Sūsī's idghām kabīr and the mīm of the plural (susi 2 and 3, duri_abuamr 2).
Each test runs the KFGQPC check over whole sūrahs (the default reading must be KFGQPC's word: engine_gaps_kfgqpc), and a
planted twin: the rule's wajh planted out at the place, the default reading no longer KFGQPC's."""
import unittest

from .engine_gaps_kfgqpc import KFGQPCCase, plant
from .needs import sources


@sources
class AgainstKFGQPC(KFGQPCCase):
    """The KFGQPC check over the sūrahs each rule closes."""

    def test_ha_mim_jam_kasr_of_the_mim(self):
        self.assertAgrees("duri_abuamr", "2:61:38")

    def test_idgham_kabir_keeps_the_tanwin(self):
        self.assertAgrees("susi", "2:79:1")

    def test_mutaqaribayn_across_two_words(self):
        """2:30:22 لَكَ قَالَ ... al-Sūsī's pairs from wafi 61-64 (3:185:11 زُحۡزِحَ عَنِ, 2:35:10 حَيۡثُ شِئۡتُمَا, 2:200:14 يَقُولُ رَبَّنَآ)."""
        for slot in ("3:185:11", "2:35:10", "2:200:14", "2:30:22"):
            self.assertAgrees("susi", slot)

    def test_silah_before_an_idgham(self):
        """2:249:31 جَاوَزَهُۥ هُوَ: KFGQPC's al-Sūsī prints جَاوَزَه (wafi 53, ghayth-1 40, budur 53)."""
        self.assertAgrees("susi", "2:249:31")
        self.assertAgrees("duri_abuamr", "2:249:31")  # al-Dūrī: iẓhār, the ṣilah stays (جَاوَزَهُۥ)

    def test_planted_twins(self):
        """(The old twin of the tanwīn stop planted an idghām occurrence at 2:79:1; the model has no site there to plant a wajh
        on, so that one twin is not restored.)"""
        self.assertCaught("duri_abuamr", "2:61:38", plant("duri_abuamr", "2:61:38", "mim_jam_sakin", ["damm_mim"]))
        for slot in ("3:185:11", "2:35:10", "2:200:14", "2:30:22", "2:249:31"):
            self.assertCaught("susi", slot, plant("susi", slot, "idgham_kabir", ["izhar"]))


if __name__ == "__main__":
    unittest.main()
