"""The uṣūl guards of 2026-12-02 (pipeline.usul_guard, checks.api's small wāw / yāʾ) and the engine fixes they found in 1-9.

Guard 1 (frozen sūrahs) and guard 2 (data/usul) are diffs: tested on small dicts. Guard 3 (farsh against uṣūl) is tested on
words the engine reads. Guard 4 found Ibn Kathīr's ṣilah after a sākin letter (wafi 68) and three yāʾāt al-zawāʾid placed
wrongly (wafi 194-196).
"""
import unittest

from mushaf_data import usul
from pipeline import usul_guard as ug


def read(words, choice):
    return usul.apply(words, usul.detect(words), choice)


class FrozenDiff(unittest.TestCase):
    def test_text_other_and_rules(self):
        old = {"warsh": {"2": {"2:1:1": ["a", [], "r"], "2:1:2": ["b", ["c"], "r"], "2:1:3": ["d", [], "x"]}}}
        new = {"warsh": {"2": {"2:1:1": ["A", [], "r"], "2:1:2": ["b", [], "r"], "2:1:3": ["d", [], "y"]}}}
        ch = {c["slot"]: c["what"] for c in ug.diff_words(old, new)}
        self.assertEqual(ch, {"2:1:1": "text", "2:1:2": "other texts", "2:1:3": "rules"})
        self.assertEqual(ug.diff_words(old, old), [])
        self.assertNotEqual(ug.hashes(old), ug.hashes(new))

    def test_slot_order(self):
        self.assertLess(ug._slot_key("2:9:6"), ug._slot_key("2:10:1"))
        self.assertLess(ug._slot_key("9:100:17"), ug._slot_key("9:100:17a"))


class UsulDiff(unittest.TestCase):
    def test_entries(self):
        a = {"category": "x", "wujuh": [{"id": "fath"}],
             "cases": [{"case": "c1", "ruwat": {"warsh": {"wujuh": ["fath"], "cite": ["wafi 1"]}}}],
             "listed": [{"case": "c1", "words": ["هدان"], "ruwat": {"susi": ["kept_wasl"]}, "cite": ["wafi 195"], "places": []}],
             "notes": ["ignored"]}
        b = {**a, "listed": [{**a["listed"][0], "places": ["6:80:8"]}], "notes": ["changed, still ignored"]}
        ea, eb = ug._entries(a), ug._entries(b)
        changed = sorted(k for k in set(ea) | set(eb) if ea.get(k) != eb.get(k))
        self.assertEqual(changed, ["listed:c1:هدان:(entry)"])  # a place added: the entry's line, not one per rāwī
        self.assertEqual(ug._cite(eb["listed:c1:هدان:susi"]), ["wafi 195"])
        c = {**b, "listed": [{**b["listed"][0], "ruwat": {"susi": ["dropped"]}}]}
        self.assertIn("listed:c1:هدان:susi", [k for k, v in ug._entries(c).items() if eb.get(k) != v])


class FarshAgainstUsul(unittest.TestCase):
    """classify() on the engine's own Words: a farsh text with Abū Jaʿfar's ṣilah of the mīm baked in (8:72:25 as al-Futūḥ's
    bracket wrote it) restates his uṣūl, contradicts Yaʿqūb's, and an unchanged word restates nothing."""

    @classmethod
    def setUpClass(cls):
        NoFarsh = ug._no_farsh_class()
        cls.nf = NoFarsh()
        cls.nf.skip = {"8:72:25"}

    def word(self, rawi, text=None):
        from unittest import mock
        from mushaf_data import api
        if text is None:
            return next(w for w in self.nf.read(rawi, "8:72", stop=False, marks=True) if w.slot == "8:72:25")
        sub = {"8:72:25": (text, "farsh_text", {"text": text, "readers": [rawi]})}
        with mock.patch.object(api.Mushaf, "_base_texts", lambda self, r, sl, ch: sub):
            return next(w for w in api.Mushaf().read(rawi, "8:72", stop=False, marks=True) if w.slot == "8:72:25")

    def test_baked_silah(self):
        hafs = "وَلَٰيَتِهِم"
        baked = "وَلَٰيَتِهِمُۥ"
        kinds = {k["kind"] for k in ug.classify(hafs, baked, self.word("ibn_wardan"), self.word("ibn_wardan", baked))}
        self.assertIn("restates", kinds)
        kinds = {k["kind"] for k in ug.classify(hafs, baked, self.word("ruways"), self.word("ruways", baked))}
        self.assertIn("contradicts", kinds)

    def test_real_farsh(self):
        hafs, kasr = "وَلَٰيَتِهِم", "وِلَٰيَتِهِم"
        self.assertEqual(ug.classify(hafs, kasr, self.word("khallad"), self.word("khallad", kasr)), [])


class SilahAfterSakin(unittest.TestCase):
    """wafi 68: the pronoun hāʾ after a sākin and before a mutaḥarrik (the fourth state: فيه هدى، اجتباه وهداه، عقلوه; «منه
    اسمه» shows a sākin letter) has Ibn Kathīr's ṣilah; a hāʾ of the root (نفقه، ينته) is not the pronoun."""

    def test_sakin_letter_and_dagger(self):
        t = read([("2:249:12", "مِنۡهُ"), ("2:249:13", "فَلَيۡسَ")], {"silah_ha": "silah"})
        self.assertEqual(t["2:249:12"], "مِنۡهُۥ")
        t = read([("6:92:3", "أَنزَلۡنَٰهُ"), ("6:92:4", "مُبَارَكٞ")], {"silah_ha": "silah"})
        self.assertEqual(t["6:92:3"], "أَنزَلۡنَٰهُۥ")

    def test_not_before_sakin_nor_root(self):
        t = read([("2:249:12", "مِنۡهُ"), ("x", "ٱلۡمُلۡكُ")], {"silah_ha": "silah"})
        self.assertEqual(t["2:249:12"], "مِنۡهُ")
        for w in ("وَجۡهُ", "ٱلۡوُجُوهُ", "إِلَٰهُ", "ٱللَّهُ"):
            self.assertFalse(any(o.cat == "silah_ha" for o in usul.detect([("a", w), ("b", "رَبِّكَ")])), w)

    def test_default_none(self):
        t = read([("2:249:12", "مِنۡهُ"), ("2:249:13", "فَلَيۡسَ")], {"silah_ha": "none"})
        self.assertEqual(t["2:249:12"], "مِنۡهُ")


class YaZaidaPlaces(unittest.TestCase):
    """wafi 194: ahl samā's الداع is al-Qamar's (54:8), not al-Baqarah's; wafi 195: Abū ʿAmr's «قد هدان» (6:80); wafi 196:
    his «واخشون ولا تشتروا» (5:44), not 5:3."""

    @classmethod
    def setUpClass(cls):
        from mushaf_data.api import Mushaf
        cls.m = Mushaf()

    def text(self, rawi, ref, slot):
        return next(w.text for w in self.m.read(rawi, ref, stop=False) if w.slot == slot)

    def test_places(self):
        self.assertTrue(self.text("susi", "6:80", "6:80:8").replace("ۚ", "").endswith("ۦ"))
        self.assertNotIn("ۦ", self.text("susi", "5:3", "5:3:39"))
        self.assertIn("ۦ", self.text("susi", "5:44", "5:44:27") + self.text("susi", "5:44", "5:44:28")
                      + self.text("susi", "5:44", "5:44:29"))
        self.assertNotIn("ۦ", self.text("qalun", "2:186", "2:186:9"))
        self.assertNotIn("ۦ", self.text("bazzi", "2:186", "2:186:9"))
        self.assertIn("ۦ", self.text("warsh", "2:186", "2:186:9"))


class SmallMarks(unittest.TestCase):
    def test_small(self):
        from checks.kfgqpc import key, small
        self.assertEqual(key("مِنۡهُ"), key("مِنۡهُۥ"))  # the key never saw it
        self.assertNotEqual(small("مِنۡهُ"), small("مِنۡهُۥ"))
        self.assertEqual(small("ٱلدَّاعِۦ"), (0, 1))


if __name__ == "__main__":
    unittest.main()
