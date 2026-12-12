"""The farsh table: every place covers the twenty (its agreement with KFGQPC on al-Baqarah and
al-Fātiḥah is in test_farsh_kfgqpc, split for the parallel runner: build/fast_tests.md). Numbers
are al-Baqarah's at milestone 2; a drop is a regression."""
import unittest

from mushaf_data import yamlio

from mushaf_data.paths import DATA
from mushaf_data.ruwat import RUWAT
from pipeline.farsh import coverage

from . import needs


class Coverage(unittest.TestCase):
    def opts(self):
        return [{"readers": ["bazzi", "qunbul"], "khulf": [], "reading": "a"},
                {"readers": [r for r in RUWAT if r not in ("bazzi", "qunbul")], "khulf": [], "reading": "b"}]

    def test_full(self):
        self.assertEqual(coverage(self.opts()), {"missing": [], "twice": []})

    def test_khulf_gets_the_other_option(self):
        o = self.opts()
        o[0]["readers"].append("qalun"); o[0]["khulf"] = ["qalun"]
        o[1]["readers"].remove("qalun")
        self.assertEqual(coverage(o), {"missing": [], "twice": []})
        self.assertEqual(o[1]["implied"], ["qalun"])

    def test_planted_rawi_in_two_options(self):
        o = self.opts()
        o[0]["readers"].append("warsh")
        self.assertEqual(coverage(o)["twice"], ["warsh"])

    def test_planted_rawi_missing_with_hafs_named(self):
        o = self.opts()
        o[1]["readers"].remove("warsh")
        self.assertEqual(coverage(o)["missing"], ["warsh"])


@needs.books
class AslOrFarsh(unittest.TestCase):
    """Each place of al-Baqarah classed as an uṣūl rule (data/usul) or true farsh (the farsh
    chapters of al-Wāfī pp. 199-231 / al-Īḍāḥ pp. 187-222), 2026-11-27."""

    def test_every_place_is_classed(self):
        places = yamlio.safe_load((DATA / "farsh" / "002.yaml").read_text(encoding="utf-8"))
        kinds = [e["class"]["kind"] for e in places]
        self.assertEqual((kinds.count("rule"), kinds.count("farsh"), kinds.count("unclear")), (21, 129, 0))
        for e in places:
            c = e["class"]
            self.assertTrue(c.get("rule") if c["kind"] == "rule" else c.get("farsh"), e["place"])

    def test_no_place_left_flagged(self):
        """أمانيهم (one reading in two clauses) and جدال (wafi 218, idah 214) settled 2026-11-27."""
        for s in ("001", "002"):
            flagged = [e["place"] for e in yamlio.safe_load((DATA / "farsh" / f"{s}.yaml").read_text(encoding="utf-8"))
                       if "review" in e]
            self.assertEqual(flagged, [], s)

    def test_planted_merge_keeps_khulf_apart(self):
        from pipeline.farsh import merge
        o = [{"readers": ["qalun"], "khulf": ["qalun"], "reading": "a", "cite": "x"},
             {"readers": ["qalun"], "khulf": ["qalun"], "reading": "b", "cite": "x"}]
        self.assertEqual(len(merge(o)), 2)  # Qālūn's two wujūh are not one reading

    def test_fatiha(self):
        """al-Budūr p. 15: مالك, and الصراط / صراط as two places (Khallād's ishmām is in the first)."""
        f = {tuple(e["place"]): e for e in yamlio.safe_load((DATA / "farsh" / "001.yaml").read_text(encoding="utf-8"))}
        self.assertEqual(set(f), {("1:4:1",), ("1:6:2",), ("1:7:1",), ("1:7:4", "1:7:7")})
        self.assertTrue(all("review" not in e for e in f.values()))
        who = lambda p, reading: next(o["readers"] for o in f[p]["options"] if reading in o["reading"])  # noqa: E731
        self.assertIn("khallad", who(("1:6:2",), "مثل خلف"))
        self.assertIn("khallad", who(("1:7:1",), "الخالصة"))
        self.assertEqual(f[("1:7:4", "1:7:7")]["class"]["kind"], "rule")
        # reviewed 2026-11-27: Khallād has both wujūh at 1:6 (wafi 51 n. 1), and the pure ṣād is the base
        first = f[("1:6:2",)]
        self.assertTrue(all("khallad" in o["khulf"] for o in first["options"] if "khallad" in o["readers"]))
        self.assertEqual([o["reading"] for o in first["options"] if o.get("base")], ["بالصاد الخالصة"])
        self.assertTrue(all(e["status"] == "checked" for e in f.values()))

class AlImran(unittest.TestCase):
    """Milestone 4, first batch: al-Budūr pp. 58-75 (2026-11-27)."""

    def places(self):
        return {e["place"][0]: e for e in yamlio.safe_load((DATA / "farsh" / "003.yaml").read_text(encoding="utf-8"))}

    def test_no_place_flagged(self):
        self.assertEqual([p for p, e in self.places().items() if "review" in e], [])

    def test_two_aspects_of_one_word(self):
        """تحسبن 3:169: tāʾ or yāʾ, then the sīn's vowel: each rāwī once per aspect."""
        e = self.places()["3:169:2"]
        self.assertEqual({o.get("aspect", 0) for o in e["options"]}, {0, 1})

    def test_a_restatement_is_the_base(self):
        """فنادته 3:39: al-Budūr p. 64 restates Warsh reading as Ḥafṣ."""
        e = self.places()["3:39:1"]
        self.assertTrue(all(o.get("base") for o in e["options"] if o["readers"] == ["warsh"]))

    @needs.sources
    def test_against_kfgqpc(self):
        from checks import farsh
        r = farsh.check(3)
        self.assertGreaterEqual(len(r["both"]), 307)
        self.assertEqual((r["kfgqpc_only"], r["table_only"]), ([], []))
