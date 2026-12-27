"""The verse-count table (data/counts.yaml), its loader, and the ruʾūs al-āy read from it."""
import unittest
from unittest import mock

from checks import counts as check
from mushaf_core import counts as C
from mushaf_core.paths import DATA
from mushaf_core.yamlio import load_cached
from mushaf_model.api import Mushaf


class TestTable(unittest.TestCase):
    def test_arithmetic_closes(self):
        self.assertEqual(check.arithmetic(range(1, 115)), [])

    def test_planted_breaks_in_the_arithmetic_are_named(self):
        """Each broken input to the check: a total one too many, a Kūfī total that is not the spine's, a place that is
        not a word of the sūrah, a place twice, a place the Kūfī ends where the spine does not."""
        real_totals, real_places = C.totals, C.places

        def totals(s):
            t = real_totals(s)
            if s == 2:
                t["basri"] += 1
            if s == 3:
                t["kufi"] += 1
            return t
        with mock.patch.object(C, "totals", totals):
            self.assertEqual(check.arithmetic([2]), ["2: basri total 288 ≠ computed 287"])
            self.assertEqual(check.arithmetic([3]), ["3: Kūfī total 201 ≠ spine 200"])
            self.assertEqual(check.arithmetic([1]), [])

        def places(s=None):
            ps = [dict(p) for p in real_places(s)]
            if s == 1:
                ps.append({**ps[0], "slot": "1:99:1"})
                ps.append(dict(ps[1]))
            if s == 2:
                ps.append({**ps[0], "slot": real_places(2)[0]["slot"], "ends": ["makki"]})
            return ps
        with mock.patch.object(C, "places", places):
            got = check.arithmetic([1])
            self.assertIn("1: 1:99:1 not in the spine", got)
            self.assertIn("1: 1:7:4 twice", got)
            got = check.arithmetic([2])
            self.assertTrue(any("Kūfī does not end here, the spine does" in e or "twice" in e for e in got), got)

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
        # bayan 79 gives the Makkīs 6219, the whole without 73:15:11, which is counted since 2026-12-26 (faraid 69 and bayan 257 call
        # that the sound report); 6210 is Ubayy's (faraid 26 gives that one)
        self.assertEqual((got["makki"], len(C.ends("makki") - {"73:15:11"})), (6220, 6219))
        self.assertEqual(got["basri"], 6204)
        # Dimashqī: faraid 26 says 6227 "or" 6226; this table has 6226, the sum of al-Bayān's totals for it (data/counts.yaml
        # `totals`, sūrahs 1-114), and none of its places is a khulf of the Dimashqī, so no side of a khulf gives 6227
        self.assertEqual(got["dimashqi"], 6226)
        self.assertEqual(sum((C.totals(s).get("dimashqi") or 0) for s in range(1, 115)), 6226)
        self.assertEqual({len(C.ends("dimashqi", khulf=k)) for k in (True, False)}, {6226})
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


class TestRasAyTags(unittest.TestCase):
    """The verse ends are kept twice: the table's, and the `ras_ay:<count>` tags the engine's imālah reads."""

    def test_the_tags_are_the_tables_ends(self):
        self.assertEqual(check.ras_ay(), [])

    def test_planted_differences_are_named(self):
        """Broken inputs: an end taken out of one count's tag, a word that ends no verse put in, an end of a sūrah that is not
        one of the eleven, and a count with no tag."""
        tags = {k: list(v) for k, v in load_cached(DATA / "statements" / "tags.yaml").items() if k.startswith("ras_ay:")}
        self.assertEqual(check.ras_ay(tags=tags), [])
        tags["ras_ay:basri"].remove("20:2:5")
        tags["ras_ay:makki"] += ["53:1:1", "2:2:7"]
        self.assertEqual(check.ras_ay(tags=tags), [
            "2: ras_ay:makki has 2:2:7, no verse end of the table", "53: ras_ay:makki has 53:1:1, no verse end of the table",
            "20: ras_ay:basri lacks 20:2:5, a verse end of the table"])
        del tags["ras_ay:himsi"]
        self.assertGreater(len(check.ras_ay(tags=tags)), 400)


class TestRasAy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def test_79_37(self):
        # من طغى: Baṣrī, Shāmī, Kūfī count it, the Madanīs and the Makkī not (budur 337; faraid, bayan)
        susi = {k: list(v) for k, v in self.m.choices("susi", "79:37").items() if k.startswith("imala")}
        self.assertEqual(susi, {"imala_ras_ay@79:37:3": ["taqlil", "fath"]})
        warsh = {k: list(v) for k, v in self.m.choices("warsh", "79:37").items() if k.startswith("imala")}
        self.assertEqual(warsh, {"imala_ya": ["fath", "taqlil"]})

    def test_20_131(self):
        warsh = {k: list(v) for k, v in self.m.choices("warsh", "20:131").items() if k.startswith("imala")}
        self.assertEqual(warsh, {"imala_ras_ay": ["taqlil"]})


ODD = {"bazzi": {78: ["78:40:4"], 91: ["91:14:2"]}, "qunbul": {78: ["78:40:4"], 91: ["91:14:2"]},
       "duri_abuamr": {3: ["3:92:7", "3:97:5"]}, "susi": {3: ["3:92:7", "3:97:5"], 67: ["67:9:5"]}}   # pinned; each is a khulf place
# (67:9:5 came with KFGQPC's v3.0 of al-Sūsī: faraid 66, bayan 251)


class TestKfgqpc(unittest.TestCase):
    WANT = {"hafs": "kufi", "shuba": "kufi", "warsh": "madani2", "qalun": "madani2", "bazzi": "makki", "qunbul": "makki",
            "duri_abuamr": "madani1", "susi": "madani1"}

    def odd(self):
        """rāwī → {sūrah: the slots where his print's verse end and his count's differ} (al-Sūsī's 71:26 print slip left out)."""
        out = {}
        for r, c in self.WANT.items():
            for s in range(1, 115):
                plus, minus = check.diff(r, c, s)
                odd = set(plus) | set(minus)
                if r == "susi" and s == 71:
                    odd -= {"71:25:4", "71:25:5"}
                if odd:
                    out.setdefault(r, {})[s] = sorted(odd, key=lambda x: tuple(map(int, x.split(":"))))
        return out

    def test_prints_follow_their_count(self):
        # each print's verse ends equal its count's in every sūrah but the table's khulf places (and one print slip, al-Sūsī 71:26)
        khulf = {p["slot"] for p in C.places() if p.get("khulf")}
        odd = self.odd()
        self.assertEqual(odd, ODD)
        for r, by in odd.items():
            for s, slots in by.items():
                self.assertLessEqual(set(slots), khulf, (r, s))

    def test_planted_print_slip_is_named(self):
        """A broken input: al-Fātiḥah's print (Ḥafṣ) with a verse end after the first word, and one fewer at the last."""
        real = check.print_ends("hafs")
        n, ends = real[1]
        last = max(ends, key=lambda x: tuple(map(int, x.split(":"))))
        self.assertEqual(check.diff("hafs", "kufi", 1), ([], []))
        planted = {**real, 1: (n, (ends - {last}) | {"1:2:1"})}
        with mock.patch.object(check, "print_ends", lambda r: planted):
            plus, minus = check.diff("hafs", "kufi", 1)
        self.assertEqual((plus, minus), (["1:2:1"], [last]))


if __name__ == "__main__":
    unittest.main()
