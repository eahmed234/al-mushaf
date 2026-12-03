"""The engine's uṣūl gaps against KFGQPC (split from test_engine_gaps, build/fast_tests.md): the yāʾāt al-iḍāfah, naql across words and the ṣilah of the mīm (warsh, bazzi, shuba, duri_abuamr 3, hafs 5).
Each test runs the KFGQPC check over whole sūrahs with the rule in place and planted out."""
import unittest
from unittest import mock

from mushaf_data import api, usul, usul_tables

from .engine_gaps_kfgqpc import KFGQPCCase
from .needs import sources


@sources
class AgainstKFGQPC(KFGQPCCase):
    """The KFGQPC check over the sūrahs each rule closes, with the rule planted out."""

    def test_naql_word_vowel(self):
        self.assertNotIn("2:33:9", self.diffs("warsh"))
        with mock.patch.object(usul, "_sakin_takes", lambda w, v: w):  # planted: the vowel never moves
            self.assertIn("2:33:9", self.diffs("warsh"))

    def test_silah_mim_not_on_kam(self):
        self.assertNotIn("2:211:4", self.diffs("bazzi"))
        real = api.detect

        def old(ws, stop=None, **kw):  # planted: the old detector took any mīm after a kāf
            return real(ws, stop, **kw) + [usul.Occ("silah_mim", "2:211:4", "2:211:5")]
        with mock.patch.object(api, "detect", old):
            self.assertIn("2:211:4", self.diffs("bazzi"))

    def test_ya_idafa_opened_before_a_hamzah_waslah(self):
        self.assertNotIn("2:125:18", self.diffs("bazzi"))  # بَيۡتِي: sukūn, against Ḥafṣ's opened yāʾ
        with mock.patch.object(usul_tables, "listed_cats", lambda s: []):  # planted: no listed places
            self.assertIn("2:125:18", self.diffs("bazzi"))

    def test_ya_idafa_rows_before_hamzat_waṣl_with_lam(self):
        """2:124:18 عَهۡدِي: Shuʿbah opens the yāʾ (wafi 189); his row once read as Ḥafṣ's own sukūn."""
        self.assertNotIn("2:124:18", self.diffs("shuba"))
        real = usul_tables.listed_wujuh
        plant = lambda r, c, s: {"sukun": ["planted"]} if (r, s) == ("shuba", "2:124:18") else real(r, c, s)  # noqa: E731
        with mock.patch.object(usul_tables, "listed_wujuh", plant):  # planted: Shuʿbah given Ḥafṣ's sukūn
            self.assertIn("2:124:18", self.diffs("shuba"))

    def test_ya_idafa_nafi_alone_opens_before_hamzat_qat_maksurah(self):
        """3:52:8 أَنصَارِيٓ إِلَى: Nāfiʿ alone opens it (wafi 188); Abū ʿAmr is sākin."""
        self.assertNotIn("3:52:8", self.diffs("duri_abuamr", 3))
        self.assertNotIn("3:52:8", self.diffs("warsh", 3))
        real = usul_tables.listed_wujuh
        plant = lambda r, c, s: {"opened": ["planted"]} if (r, s) == ("duri_abuamr", "3:52:8") else real(r, c, s)  # noqa: E731
        with mock.patch.object(usul_tables, "listed_wujuh", plant):  # planted: Abū ʿAmr given the fatḥ
            self.assertIn("3:52:8", self.diffs("duri_abuamr", 3))

    def test_ya_idafa_ibn_amr_and_hafs_open_at_the_listed_places(self):
        """5:28:9 يَدِيَ إِلَيۡكَ: Ḥafṣ opens it (wafi 188) and his yāʾ comes from the listed entry, not from a spine reading."""
        self.assertNotIn("5:28:9", self.diffs("hafs", 5))
        real = usul_tables.listed_wujuh
        plant = lambda r, c, s: {"sukun": ["planted"]} if (r, s) == ("hafs", "5:28:9") else real(r, c, s)  # noqa: E731
        with mock.patch.object(usul_tables, "listed_wujuh", plant):
            self.assertIn("5:28:9", self.diffs("hafs", 5))


if __name__ == "__main__":
    unittest.main()
