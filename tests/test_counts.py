"""The verse-count table (data/counts.yaml), its loader, and the ruʾūs al-āy read from it."""
import unittest

from checks import counts as check
from mushaf_data import counts as C
from mushaf_data.api import RAS_COUNT, Mushaf
from mushaf_data.cases import ELEVEN


class TestTable(unittest.TestCase):
    def test_arithmetic_closes(self):
        self.assertEqual(check.arithmetic(range(1, 115)), [])

    def test_all_surahs(self):
        self.assertEqual(sorted(C.table()["surahs"]), list(range(1, 115)))

    def test_kufi_is_the_spine(self):
        self.assertEqual(C.ends("kufi"), C.spine_ends())
        self.assertEqual(len(C.ends("kufi")), 6236)

    def test_whole_totals(self):
        # faraid 26-27: Madanī akhīr 6214, Baṣrī 6204, Dimashqī 6227 (or 6226), Ḥimṣī 6232, Kūfī 6236;
        # Madanī awwal 6217 in the Kūfans' transmission (the one al-Dānī and al-Shāṭibī follow)
        got = {c: len(C.ends(c)) for c in C.COUNTS}
        self.assertEqual(got["kufi"], 6236)
        self.assertEqual(got["madani2"], 6214)
        self.assertEqual(got["makki"], 6219)  # bayan 81: «في قول المكيين» 6219; 6210 is Ubayy's (faraid 26 gives that one)
        self.assertEqual(got["basri"], 6204)
        self.assertIn(got["dimashqi"], (6226, 6227))
        self.assertEqual(got["madani1"], 6217)

    def test_places(self):
        def ends(slot):
            return {c for c in C.COUNTS if C.is_end(slot, c)}
        self.assertEqual(ends("1:1:4"), {"makki", "kufi"})          # the basmalah (faraid 27, bayan 139)
        self.assertEqual(ends("2:1:1"), {"kufi"})                   # الٓمٓ (faraid 28, bayan 140)
        self.assertEqual(ends("20:131:12"), set(C.COUNTS) - {"kufi", "himsi"})  # الدنيا (faraid 47, bayan 183)
        self.assertEqual(ends("20:88:11"), {"madani1", "makki"})    # وإله موسى (faraid 46, bayan 183)

    def test_every_place_cited(self):
        for p in C.places():
            self.assertTrue(p["cite"], p["slot"])


class TestRasAy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def test_counts_named(self):
        self.assertEqual(RAS_COUNT["warsh"], ("madani2", "madani1"))
        self.assertEqual(RAS_COUNT["duri_abuamr"], ("basri", "madani1"))
        self.assertEqual(ELEVEN, {20, 53, 91, 87, 92, 93, 96, 79, 80, 75, 70})

    def test_79_37(self):
        # من طغى: Baṣrī, Shāmī, Kūfī count it, the Madanīs and the Makkī not (budur 337; faraid, bayan)
        susi = {k: list(v) for k, v in self.m.choices("susi", "79:37").items() if k.startswith("imala")}
        self.assertIn(["taqlil", "fath"], list(susi.values()))
        warsh = {k: list(v) for k, v in self.m.choices("warsh", "79:37").items() if k.startswith("imala")}
        self.assertIn(["fath", "taqlil"], list(warsh.values()))

    def test_20_131(self):
        warsh = {k: list(v) for k, v in self.m.choices("warsh", "20:131").items() if k.startswith("imala")}
        self.assertIn(["taqlil"], list(warsh.values()))


class TestKfgqpc(unittest.TestCase):
    def test_prints_follow_their_count(self):
        # each print's verse ends equal its count's in every sūrah but the table's khulf places (and one print slip, al-Sūsī 71:26)
        want = {"hafs": "kufi", "shuba": "kufi", "warsh": "madani2", "qalun": "madani2", "bazzi": "makki", "qunbul": "makki",
                "duri_abuamr": "madani1", "susi": "madani1"}
        khulf = {p["slot"] for p in C.places() if p.get("khulf")}
        for r, c in want.items():
            for s in range(1, 115):
                plus, minus = check.diff(r, c, s)
                odd = set(plus) | set(minus)
                if r == "susi" and s == 71:
                    odd -= {"71:25:4", "71:25:5"}
                self.assertLessEqual(odd, khulf, (r, s, plus, minus))


if __name__ == "__main__":
    unittest.main()
