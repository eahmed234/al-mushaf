"""The table case is picked per word and reaches the reading (2026-11-28), read through the model; KFGQPC's imālah mark."""
import unittest

from mushaf_model.api import Mushaf

from .needs import sources


class KfgqpcMarks(unittest.TestCase):
    def test_taqlil_mark(self):
        from checks.kfgqpc import norm
        self.assertEqual(norm("مُوسۭيٰ").count("\u065c"), 1)     # KFGQPC's taqlīl mark for Abū ʿAmr
        self.assertEqual(norm("بِسِيمٰۭهُمۡ").count("\u065c"), 1)
        self.assertEqual(norm("عَلِيمُۢ").count("\u065c"), 0)    # (U+06E2 iqlāb untouched)


@sources
class InTheReading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def word(self, rawi, ref, slot, m=None):
        return next(w for w in (m or self.m).read(rawi, ref) if w.slot == slot)

    def test_hisham_madmumah(self):
        # wafi 90-91: Hishām, the second hamzah maḍmūmah, idkhāl with a khulf (not the maftūḥah's tas-hīl)
        w = self.word("hisham", "3:15", "3:15:2")
        r = next(r for r in w.rules if r.cat == "hamzatayn_madmumah")
        self.assertEqual(list(r.wujuh), ["tahqiq_idkhal", "tahqiq"])
        self.assertIn("maḍmūmah", r.case)

    def test_abu_amr_faala_taqlil(self):
        # wafi 150: al-Dūrī ʿan Abī ʿAmr's taqlīl on the faʿlā words (مُوسَى at a stop: the āyah's end 2:92)
        w = self.word("duri_abuamr", "2:51", "2:51:3")
        self.assertIn("imala_alif_tanith", {r.cat for r in w.rules})

    def test_a_case_tied_to_its_category(self):
        # one wajh per span: Warsh's taqlīl on ذوات الياء and on the faʿlā words is one choice
        cats = {r.cat for w in self.m.read("warsh", "2:83") for r in w.rules}
        self.assertTrue({"imala_ya", "imala_alif_tanith"} <= cats)  # ٱلۡقُرۡبَىٰ (faʿlā) and وَٱلۡيَتَٰمَىٰ
        ch = self.m.choices("warsh", "2:83")
        self.assertIn("imala_ya", ch)
        self.assertNotIn("imala_alif_tanith", ch)
        w = self.m.read("warsh", "2:83", choice={"imala_ya": "taqlil", "badal": "tul", "madd_arid": "ishba"})  # (taḥrīr)
        self.assertEqual({r.chosen for x in w for r in x.rules if r.cat in ("imala_ya", "imala_alif_tanith")}, {"taqlil"})

    def test_the_excepted_words_everywhere(self):
        # wafi 142-143: إِلَىٰ is never mumāl, outside the spike's passage too (2:54:12)
        w = self.word("warsh", "2:54", "2:54:12")
        self.assertEqual([r for r in w.rules if r.cat.startswith("imala")], [])


@sources
class ListedInTheReading(unittest.TestCase):
    """A listed entry reaches the reading as its own choice at that word."""

    def test_warsh_bi_sa(self):
        # wafi 102: Warsh's ibdāl in بئس "حيث جاء وكيف أتى" (the table's ʿayn case: taḥqīq)
        w = next(w for w in Mushaf().read("warsh", "2:90") if w.slot == "2:90:1")
        r = next(r for r in w.rules if r.cat == "ibdal_sakin_ayn")
        self.assertEqual(list(r.wujuh), ["ibdal"])
        self.assertIn("wafi 102", r.wujuh["ibdal"])
        # ٱلذِّئۡبُ is Warsh's too: wafi 102 v. 9 «وفي الذئب ورش والكسائي فأبدلا» (it had been left out: usul_problems, 2026-12-02)
        w = next(w for w in Mushaf().read("warsh", "12:13") if w.slot == "12:13:10")  # ٱلذِّئۡبُ
        self.assertEqual([list(r.wujuh) for r in w.rules if r.cat.startswith("ibdal")], [["ibdal"]])

    def test_a_listed_place_is_its_own_choice(self):
        ch = Mushaf().choices("warsh", "2:90")
        self.assertIn("ibdal_sakin_ayn@2:90:1", ch)


if __name__ == "__main__":
    unittest.main()
