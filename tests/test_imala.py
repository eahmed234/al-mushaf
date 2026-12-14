"""Imālah: the alif before a sākin in waṣl (wafi 155-156, usul_problems imala_ruya_wasl_sakin) and the
word-list imālah verbs with a ṣilah (wafi 150-151, imala_zad_silah). The second thaw of 2026-12-04;
each test fails on 414c561."""
import unittest

from mushaf_model.api import Mushaf

M = Mushaf()
DOT = "ٜ"  # the engine's taqlīl / imālah mark


def word(rawi, slot, stop=False):
    su, ay = slot.split(":")[:2]
    return next(w for w in M.read(rawi, f"{su}:{ay}", stop=stop) if w.slot == slot)


def rule(w, cat):
    return next((r for r in w.rules if r.cat == cat), None)


class WaslSakin(unittest.TestCase):
    """wafi 155: the alif before a sākin of the next word is dropped in waṣl, so no fatḥ, taqlīl or imālah; at the stop each
    reader's aṣl. A listed entry's own wujūh (the word's stop) do not reach the waṣl case."""

    def test_ruya_17_60(self):
        for r in ("duri_abuamr", "susi", "warsh", "abul_harith", "duri_kisai", "ishaq", "idris"):
            w = word(r, "17:60:10")
            self.assertNotIn(DOT, w.text, r)
            self.assertEqual(list(rule(w, "imala_wasl_sakin").wujuh), ["fath"], r)

    def test_other_listed_words(self):
        for r, s in (("khallad", "11:110:3"), ("duri_kisai", "2:87:10"), ("abul_harith", "4:84:11"), ("duri_kisai", "3:151:18"),
                     ("warsh", "12:83:9")):
            w = word(r, s)
            self.assertNotIn(DOT, w.text, (r, s))
            self.assertEqual(list(rule(w, "imala_wasl_sakin").wujuh), ["fath"], (r, s))

    def test_listed_only_word(self):  # أَحۡيَا ٱلنَّاسَ 5:32 (al-Kisāʾī's listed أحيا, wafi 144-145): its alif goes too
        w = word("duri_kisai", "5:32:25")
        self.assertNotIn(DOT, w.text)
        self.assertEqual(list(rule(w, "imala_wasl_sakin").wujuh), ["fath"])
        self.assertIn(DOT, word("duri_kisai", "5:32:23").text)  # أَحۡيَاهَا, not before a sākin: imālah as before

    def test_what_the_pages_keep(self):
        self.assertIn(DOT, word("khallad", "26:61:2").text)  # تَرَٰٓءَا: Ḥamzah's rāʾ in waṣl (wafi 146)
        w = word("susi", "2:55:8")  # نَرَى ٱللَّهَ: al-Sūsī's khulf on the rāʾ (wafi 156)
        self.assertEqual(sorted(rule(w, "imala_wasl_sakin_ra").wujuh), ["fath", "imala"])


class SilahWordList(unittest.TestCase):
    """wafi 150-151: Ḥamzah's زاد and جاء «كيف وقعت», «وزاده بسطة» among the examples; the ṣilah's small wāw is no letter."""

    def test_zad_2_247(self):
        w = word("khallad", "2:247:31")
        self.assertEqual(rule(w, "imala_zad").chosen, "imala")
        self.assertIn(DOT, w.text)
        self.assertEqual(sorted(rule(word("ibn_dhakwan", "2:247:31"), "imala_zad").wujuh), ["fath", "imala"])  # not the first
        self.assertEqual(list(rule(word("ishaq", "2:247:31"), "imala_zad").wujuh), ["fath"])  # Khalaf opens it (idah 141)

    def test_jaa_with_silah(self):
        for r in ("khalaf_an_hamzah", "ibn_dhakwan"):
            w = word(r, "2:275:27")
            self.assertEqual(rule(w, "imala_jaa_shaa").chosen, "imala", r)
            self.assertIn(DOT, w.text, r)
        self.assertNotIn(DOT, word("hafs", "2:275:27").text)


if __name__ == "__main__":
    unittest.main()


class FawatihLetters(unittest.TestCase):
    """The openings' letters (usul_problems imala_fawatih_letters; wafi 284-285, idah 141, 144): each rāwī's fatḥ, taqlīl or
    imālah of the letters of كهيعص, طه, طسم/طس, يس and حم. The uṣūl pass of 2026-12-07; fails on 419c3f0."""

    def wujuh(self, rawi, slot, cat):
        return rule(word(rawi, slot), cat)

    def test_maryam(self):
        w = word("warsh", "19:1:1")                                      # Warsh: taqlīl in hā and yā
        self.assertEqual(w.text.count(DOT), 2, w.text)
        self.assertEqual(rule(w, "imala_fawatih_ha_maryam").chosen, "taqlil")
        self.assertEqual(rule(word("susi", "19:1:1"), "imala_fawatih_ha_maryam").chosen, "imala")  # Abū ʿAmr: the hā
        self.assertEqual(rule(word("susi", "19:1:1"), "imala_fawatih_ya_maryam").chosen, "fath")
        self.assertEqual(rule(word("khalaf_an_hamzah", "19:1:1"), "imala_fawatih_ha_maryam").chosen, "fath")
        self.assertEqual(rule(word("ishaq", "19:1:1"), "imala_fawatih_ya_maryam").chosen, "imala")  # Khalaf al-ʿĀshir: his aṣl
        self.assertNotIn(DOT, word("hafs", "19:1:1").text)

    def test_the_other_openings(self):
        self.assertEqual(word("shuba", "20:1:1").text.count(DOT), 2)                  # طه
        # (the dot cannot tell taqlīl from imālah: wafi 284 states the imālah of the ṭāʾ of طه and طسم for Shuʿbah, Ḥamzah and
        # al-Kisāʾī; wafi 285 the hāʾ of طه for Shuʿbah among others)
        self.assertEqual(rule(word("shuba", "20:1:1"), "imala_fawatih_ta").chosen, "imala")
        self.assertEqual(rule(word("shuba", "20:1:1"), "imala_fawatih_ha_taha").chosen, "imala")
        self.assertEqual(rule(word("duri_abuamr", "20:1:1"), "imala_fawatih_ta").chosen, "fath")
        self.assertIn(DOT, word("khalaf_an_hamzah", "26:1:1").text)                     # طسم
        self.assertEqual(rule(word("khalaf_an_hamzah", "26:1:1"), "imala_fawatih_ta").chosen, "imala")
        self.assertEqual(rule(word("rawh", "36:1:1"), "imala_fawatih_ya_yasin").chosen, "imala")  # يس
        self.assertEqual(rule(word("duri_abuamr", "40:1:1"), "imala_fawatih_ha_mim").chosen, "taqlil")  # حم
        for r in ("hafs", "ibn_wardan", "ruways"):
            self.assertNotIn(DOT, word(r, "40:1:1").text, r)


class KisaiAloneAndYaAlif(unittest.TestCase):
    """Listed imālah words: al-Kisāʾī's alone at four more places (usul_problems imala_kisai_alone_unanchored; wafi 144-145, 148), the
    yāʾ-spelt words with an alif in the muṣḥaf (imala_ya_alif_spelling; wafi 140-141, 148-149), the second أحيا at a ra's āyah
    (imala_listed_ahya_ras_ay; wafi 148-149, budur 309). The suffix after the alif is no part of the word's mark. Fails on 419c3f0."""

    def test_kisai_alone(self):
        for s in ("18:63:11", "20:73:6", "26:51:7", "29:12:14"):
            self.assertIn(DOT, word("duri_kisai", s).text, s)
            # wafi 144-145: al-Kisāʾī alone tilts these (خطايا and أنسانيه among his words), and the page calls it imālah
            self.assertEqual(rule(word("duri_kisai", s), "imala_listed").chosen, "imala", s)
            self.assertNotIn(DOT, word("khalaf_an_hamzah", s).text, s)

    def test_ya_alif_words(self):
        for s in ("20:122:2", "22:4:5", "23:37:7", "45:24:8", "68:50:1", "91:15:3"):
            self.assertEqual(rule(word("khallad", s), "imala_listed").chosen, "imala", s)
        self.assertNotIn(DOT, word("hafs", "20:122:2").text)
        self.assertEqual(rule(word("susi", "48:29:19"), "imala_listed").chosen, "taqlil")
        t = word("duri_abuamr", "91:15:3").text                          # the mark on the bāʾ, not on the suffix's hāʾ
        self.assertTrue(t.endswith("هَا") and DOT in t, t)
        self.assertIn(DOT, word("duri_kisai", "22:66:3").text)
        for r, sl, end in (("khallad", "17:23:15", "\u0645\u064e\u0627"), ("duri_kisai", "5:32:23", "\u0647\u064e\u0627")):
            t = word(r, sl).text                                         # كلاهما (wafi 148), أحياها: the mark before the suffix
            self.assertTrue(t.endswith(end) and DOT in t, (sl, t))
        self.assertNotIn(DOT, word("khalaf_an_hamzah", "22:66:3").text)

    def test_ahya_ras_ay(self):
        for r in ("warsh", "duri_abuamr", "susi"):
            self.assertEqual(rule(word(r, "53:44:4"), "imala_listed").chosen, "taqlil", r)


class ZakaAlNur(unittest.TestCase):
    """wafi 142-143: زَكَىٰ at al-Nūr 21 is spelt with a yāʾ but not mumāl (its alif is from a wāw); the doubled زَكَّىٰ is (91:9
    زَكَّىٰهَا, the only other word of those letters in the spine). For Ḥamzah's and al-Kisāʾī's ruwāt."""

    def test_excluded_only_at_al_nur_21(self):
        for r in ("khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai"):
            w = word(r, "24:21:22")
            self.assertNotIn(DOT, w.text, r)
            self.assertFalse([x for x in w.rules if x.table == "imala" and x.chosen != "fath"], r)
            self.assertIn(DOT, word(r, "91:9:4").text, r)


class WaslSakinAcrossSuraEnd(unittest.TestCase):
    """20:135:11 ends Ṭā Hā: the next sūrah's opening sākin drops no alif (usul_problems imala_wasl_sakin_across_sura_end; wafi 155).
    Fails on 419c3f0."""

    def test_taha_end(self):
        w = word("duri_abuamr", "20:135:11")
        self.assertIsNone(rule(w, "imala_wasl_sakin"))
        self.assertEqual(rule(w, "imala_ras_ay").chosen, "taqlil")


class RaaYaNajm(unittest.TestCase):
    """رأى spelt with a yāʾ in al-Najm, 53:11 at the end of its āyah (usul_problems imala_raa_ya_spelling_najm; wafi 260, budur 307). Fails on
    419c3f0."""

    def test_najm(self):
        for s in ("53:11:5", "53:18:2"):
            self.assertEqual(rule(word("khalaf_an_hamzah", s), "imala_raa").chosen, "imala_both", s)
            self.assertEqual(rule(word("susi", s), "imala_raa").chosen, "imala_hamza", s)
            self.assertEqual(rule(word("warsh", s), "imala_raa").chosen, "taqlil_both", s)
