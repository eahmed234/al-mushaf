"""The engine's uṣūl gaps against KFGQPC (split from test_engine_gaps, build/fast_tests.md): al-Sūsī's idghām kabīr and the mīm of the plural (susi 2 and 3, duri_abuamr 2).
Each test runs the KFGQPC check over whole sūrahs with the rule in place and planted out."""
import copy
import unittest
from unittest import mock

from mushaf_data import api, usul, usul_tables

from .engine_gaps_kfgqpc import KFGQPCCase, without
from .needs import sources


@sources
class AgainstKFGQPC(KFGQPCCase):
    """The KFGQPC check over the sūrahs each rule closes, with the rule planted out."""

    def test_ha_mim_jam_kasr_of_the_mim(self):
        self.assertNotIn("2:61:38", self.diffs("duri_abuamr"))
        with without("mim_jam_sakin"):  # planted: the engine has no such category
            self.assertIn("2:61:38", self.diffs("duri_abuamr"))

    def test_idgham_kabir_keeps_the_tanwin(self):
        self.assertNotIn("2:79:1", self.diffs("susi"))
        real = api.detect

        def old(ws, stop=None, **kw):  # planted: the old detector took a tanwīn's letter for a mudgham
            return real(ws, stop, **kw) + [usul.Occ("idgham_kabir", "2:79:1", "2:79:2")]
        with mock.patch.object(api, "detect", old):
            self.assertIn("2:79:1", self.diffs("susi"))

    def test_mutaqaribayn_across_two_words(self):
        """2:30:22 لَكَ قَالَ ... al-Sūsī's pairs from wafi 61-64 (3:185:11 زُحۡزِحَ عَنِ, 2:35:10 حَيۡثُ شِئۡتُمَا, 2:200:14 يَقُولُ رَبَّنَآ)."""
        for slot, s in (("3:185:11", 3), ("2:35:10", 2), ("2:200:14", 2), ("2:30:22", 2)):
            self.assertNotIn(slot, self.diffs("susi", s))
        real = api.detect

        def old(ws, stop=None, **kw):  # planted: the engine without the table's pairs (only the same-letter rule)
            return [o for o in real(ws, stop, **kw) if o.word not in ("3:185:11", "2:35:10", "2:200:14", "2:30:22")]
        with mock.patch.object(api, "detect", old):
            self.assertIn("2:35:10", self.diffs("susi", 2))
            self.assertIn("3:185:11", self.diffs("susi", 3))

    def test_mutaqaribayn_pairs_come_from_the_table(self):
        self.assertNotIn("2:35:10", self.diffs("susi", 2))
        t = copy.deepcopy(usul_tables.tables())
        t["idgham_kabir"]["mutaqaribayn"]["letters"] = [r for r in t["idgham_kabir"]["mutaqaribayn"]["letters"] if r["first"] != "ث"]
        with mock.patch.object(usul_tables, "tables", lambda: t):  # planted: ث's row cut from the table
            self.assertIn("2:35:10", self.diffs("susi", 2))

    def test_silah_before_an_idgham(self):
        """2:249:31 جَاوَزَهُۥ هُوَ: KFGQPC's al-Sūsī prints جَاوَزَه (the table's `silah`: wafi 53, ghayth-1 40, budur 53)."""
        self.assertNotIn("2:249:31", self.diffs("susi", 2))
        self.assertNotIn("2:249:31", self.diffs("duri_abuamr", 2))  # al-Dūrī: iẓhār, the ṣilah stays (جَاوَزَهُۥ)
        t = copy.deepcopy(usul_tables.tables())
        t["idgham_kabir"].pop("silah")
        with mock.patch.object(usul_tables, "tables", lambda: t):  # planted: the rule cut from the table
            self.assertIn("2:249:31", self.diffs("susi", 2))

    def test_mutaqaribayn_stops(self):
        """The shaddah stop (wafi 60: أشد ذكرا) and the addressee's tāʾ stop come from the table (a tanwīn is no vowel, so it stops by itself)."""
        def with_stops(drop):
            t = copy.deepcopy(usul_tables.tables())
            m = t["idgham_kabir"]["mutaqaribayn"]
            m["stops"] = [x for x in m["stops"] if x["id"] != drop]
            return mock.patch.object(usul_tables, "tables", lambda: t)
        W = [("2:1:1", "أَشَدَّ"), ("2:1:2", "ذِكۡرٗا")]
        self.assertEqual([o.cat for o in usul.detect(W)], [])
        with with_stops("shadda"):  # planted: the shaddah stop cut from the table
            self.assertIn("idgham_kabir", [o.cat for o in usul.detect(W)])
        W = [("2:1:1", "كُنتَ"), ("2:1:2", "ثَاوِيٗا")]
        self.assertEqual([o.cat for o in usul.detect(W)], [])
        with with_stops("taa_mukhatab"):
            self.assertIn("idgham_kabir", [o.cat for o in usul.detect(W)])


if __name__ == "__main__":
    unittest.main()
