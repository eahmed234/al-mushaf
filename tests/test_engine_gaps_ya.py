"""The engine's uṣūl gaps against KFGQPC (split from test_engine_gaps, build/fast_tests.md): the yāʾāt al-iḍāfah, naql across words and the ṣilah of the mīm (warsh, bazzi, shuba, duri_abuamr 3, hafs 5).
Each test runs the KFGQPC check over whole sūrahs (the default reading must be KFGQPC's word: engine_gaps_kfgqpc), and a
planted twin: the wrong wajh planted at the place, the default reading no longer KFGQPC's."""
import unittest

from .engine_gaps_kfgqpc import KFGQPCCase, plant
from .needs import sources

TAWASSUT = {"munfasil": "tawassut"}


@sources
class AgainstKFGQPC(KFGQPCCase):
    """The KFGQPC check over the sūrahs each rule closes."""

    def test_naql_word_vowel(self):
        self.assertAgrees("warsh", "2:33:9")
        self.assertAgrees("warsh", "2:33:10")

    def test_silah_mim_not_on_kam(self):
        """(The old twin planted a ṣilah occurrence on كَمۡ; the model has no site there to plant a wajh on: not restored.)"""
        self.assertAgrees("bazzi", "2:211:4")

    def test_ya_idafa_opened_before_a_hamzah_waslah(self):
        self.assertAgrees("bazzi", "2:125:18")  # بَيۡتِي: sukūn, against Ḥafṣ's opened yāʾ

    def test_ya_idafa_rows_before_hamzat_waṣl_with_lam(self):
        """2:124:18 عَهۡدِي: Shuʿbah opens the yāʾ (wafi 189); his row once read as Ḥafṣ's own sukūn."""
        self.assertAgrees("shuba", "2:124:18")

    def test_ya_idafa_nafi_alone_opens_before_hamzat_qat_maksurah(self):
        """3:52:8 أَنصَارِيٓ إِلَى: Nāfiʿ alone opens it (wafi 188); Abū ʿAmr is sākin."""
        self.assertAgrees("duri_abuamr", "3:52:8", besides=TAWASSUT)  # (KFGQPC's al-Dūrī reads the munfaṣil's tawassuṭ)
        self.assertAgrees("warsh", "3:52:8")

    def test_ya_idafa_ibn_amr_and_hafs_open_at_the_listed_places(self):
        """5:28:9 يَدِيَ إِلَيۡكَ: Ḥafṣ opens it (wafi 188) and his yāʾ comes from the listed entry, not from a spine reading."""
        self.assertAgrees("hafs", "5:28:9")

    def test_planted_twins(self):
        self.assertCaught("warsh", "2:33:9", plant("warsh", "2:33:10", "naql_word", ["none"]))   # the vowel never moves
        self.assertCaught("bazzi", "2:125:18", plant("bazzi", "2:125:18", "ya_idafa_other", ["opened"]))
        self.assertCaught("shuba", "2:124:18", plant("shuba", "2:124:18", "ya_idafa_lam", ["sukun"]))  # Ḥafṣ's sukūn
        self.assertCaught("duri_abuamr", "3:52:8", plant("duri_abuamr", "3:52:8", "ya_idafa_kasr", ["opened"]),
                          besides=TAWASSUT)
        self.assertCaught("warsh", "3:52:8", plant("warsh", "3:52:8", "ya_idafa_kasr", ["sukun"]))
        self.assertCaught("hafs", "5:28:9", plant("hafs", "5:28:9", "ya_idafa_kasr", ["sukun"]))


if __name__ == "__main__":
    unittest.main()
