"""Imālah: the alif before a sākin in waṣl (wafi 155-156, usul_problems imala_ruya_wasl_sakin) and the
word-list imālah verbs with a ṣilah (wafi 150-151, imala_zad_silah). The second thaw of 2026-12-04;
each test fails on 414c561."""
import unittest

from mushaf_data import usul_tables
from mushaf_data.api import Mushaf
from mushaf_data.spine import words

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

    def test_listed_wujuh_never_for_the_wasl_case(self):
        self.assertIsNone(usul_tables.listed_wujuh("susi", "imala_wasl_sakin", "17:60:10"))
        self.assertIsNotNone(usul_tables.listed_wujuh("susi", "imala_alif_tanith", "17:60:10"))

    def test_the_stop_keeps_the_asl(self):
        ws = [("17:60:10", words()["17:60:10"])]
        for r, wj in (("susi", "taqlil"), ("ishaq", "imala"), ("duri_kisai", "imala")):
            occ = [o for o in M._occs(r, ws, "17:60:10") if o.cat.startswith("imala")]
            self.assertEqual([o.cat for o in occ], ["imala_alif_tanith"], r)
            self.assertEqual(list(M._wujuh(r, occ[0].cat, "17:60:10")), [wj], r)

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


class ListedCheckAtTheStop(unittest.TestCase):
    """checks.usul_listed reads an imālah entry at a waṣl-before-a-sākin place at the stop, where its wujūh are read."""

    def test_stop_reading(self):
        from checks import usul_listed as ul
        ul._init()
        x = {"table": "imala", "case": "", "words": "", "cite": [], "slot": "17:60:10", "rawi": "susi"}
        self.assertEqual(ul._job([{**x, "wujuh": ["taqlil"]}])[0]["kind"], "applied")
        self.assertEqual(ul._job([{**x, "wujuh": ["imala"]}])[0]["kind"], "other")  # a wajh the stop does not give


if __name__ == "__main__":
    unittest.main()
