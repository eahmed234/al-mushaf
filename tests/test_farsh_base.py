"""Two farsh build rules (2026-12-07), each with the broken input it catches.

1. `base` where Ḥafṣ has a khulf (pipeline.farsh_books.mark_base): only his first wajh in the book's order reads his word;
   the other readers of his second wajh read its own text (ضعف 30:54, wafi 281; المصيطرون 52:37, wafi 364).
2. The sukūn-before-a-sākin check (pipeline.farsh_text.check) reads the rāwī's own farsh text of the next slot (بل 27:66:1
   before أَدۡرَكَ for Ibn Kathīr, Abū ʿAmr, Yaʿqūb: wafi 336), not Ḥafṣ's next word."""
import unittest
from unittest import mock

from mushaf_data import yamlio
from mushaf_data.paths import DATA

FATH = ["shuba", "hafs", "khalaf_an_hamzah", "khallad"]
DAMM = ["qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi", "hisham", "ibn_dhakwan", "hafs", "abul_harith",
        "duri_kisai"]


def old_rule(opts):
    """combine's rule before 2026-12-07: every option holding Ḥafṣ is base."""
    for o in opts:
        if "hafs" in o["readers"]:
            o["base"] = True
    return opts


def daf():
    """30:54:5 as wafi 281 gives it: Ḥafṣ in both, his ḍamm «الوجه الثاني»."""
    return [{"readers": list(FATH), "khulf": ["hafs"], "reading": "بفتح الضاد"},
            {"readers": list(DAMM), "khulf": ["hafs"], "reading": "بضم الضاد"}]


def ta_manna():
    """12:11:6: every reader has both, so nobody reads the second alone."""
    every = ["qalun", "warsh", "hafs", "shuba"]
    return [{"readers": every, "khulf": list(every), "reading": "اختلاس"},
            {"readers": every, "khulf": list(every), "reading": "إدغام مع الإشمام"}]


class Base(unittest.TestCase):
    def test_second_wajh_is_not_base(self):
        from pipeline.farsh_books import mark_base
        got = mark_base(daf())
        self.assertTrue(got[0].get("base"))
        self.assertFalse(got[1].get("base"))  # Qālūn reads the ḍamm, not Ḥafṣ's word

    def test_old_rule_is_caught(self):
        """The broken input: both options base, so Qālūn's options are all base and he reads Ḥafṣ's fatḥ."""
        from pipeline.farsh_books import mark_base
        got = old_rule(daf())
        self.assertTrue(all(o.get("base") for o in got if "qalun" in o["readers"]))
        self.assertTrue(problems([{"place": ["30:54:5"], "options": got}]))
        self.assertFalse(problems([{"place": ["30:54:5"], "options": mark_base(daf())}]))

    def test_everyone_has_both_stays_base(self):
        from pipeline.farsh_books import mark_base
        self.assertTrue(all(o.get("base") for o in mark_base(ta_manna())))

    def test_no_khulf_aspects_stay_base(self):
        """Ḥafṣ in two options of different things (the nūn, then the jazm: 2:271) without khulf: both base."""
        from pipeline.farsh_books import mark_base
        got = mark_base([{"readers": ["hafs", "qalun"], "khulf": [], "reading": "a"},
                         {"readers": ["hafs", "warsh"], "khulf": [], "reading": "b"}])
        self.assertTrue(all(o.get("base") for o in got))

    def test_built_books(self):
        out = []
        for f in sorted((DATA / "farsh_books").glob("*.yaml")):
            out += problems(yamlio.safe_load(f.read_text(encoding="utf-8")) or [])
        self.assertEqual(out, [])


def problems(entries):
    """Places where a reader of a base option holding Ḥafṣ by khulf reads none of Ḥafṣ's other base wajh: he is given
    Ḥafṣ's word though his option is another text."""
    out = []
    for e in entries:
        ks = [o for o in e["options"] if o.get("base") and "hafs" in (o.get("khulf") or [])]
        for o in ks[1:]:
            if not set(o["readers"]) <= set(ks[0]["readers"]):
                out.append((e["place"][0], o["reading"]))
    return out


BAL = "بَلِ"
NEXT = {"27:66:2": {r: ["أَدۡرَكَ"] for r in ["bazzi", "qunbul", "duri_abuamr", "susi", "ruways", "rawh"]}}


def bal_case():
    return {"hafs": BAL, "slots": ["27:66:1"], "before_sakin": True,
            "options": [{"reading": "بكسر لام بل", "cite": "wafi 336", "readers": ["hafs"]},
                        {"reading": "بسكون لام بل", "cite": "wafi 336", "readers": ["bazzi"]}]}


def bal_groups(sakin_readers):
    from mushaf_data.ruwat import RUWAT
    return {"groups": [{"readers": [r for r in RUWAT if r not in sakin_readers], "text": BAL, "base": True, "options": [1]},
                       {"readers": sakin_readers, "text": BAL[:-1] + "ۡ", "options": [2]}]}


class SakinAfter(unittest.TestCase):
    MSG = "ends in a sukūn before a sākin"

    def errs(self, sakin_readers):
        from pipeline import farsh_text as F
        with mock.patch.object(F, "_slot_texts", lambda: NEXT):
            return [e for e in F.check(bal_case(), bal_groups(sakin_readers)) if self.MSG in e]

    def test_own_next_word_opens_on_a_hamzah(self):
        self.assertEqual(self.errs(["bazzi", "qunbul", "duri_abuamr", "susi", "ruways", "rawh"]), [])

    def test_hafs_next_word_still_caught(self):
        """The broken input: Qālūn's next word is Ḥafṣ's ٱدَّٰرَكَ (no farsh text of his there), so his sukūn is refused."""
        self.assertTrue(self.errs(["bazzi", "qalun"]))

    def test_no_slots_reads_the_flag(self):
        from pipeline import farsh_text as F
        self.assertTrue(F.sakin_after({"before_sakin": True}, ["bazzi"]))
        self.assertFalse(F.sakin_after({"before_sakin": False}, ["bazzi"]))


if __name__ == "__main__":
    unittest.main()
