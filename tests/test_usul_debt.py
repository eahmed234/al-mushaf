"""checks.usul_debt: the uṣūl-only split and its grouping (usul debt, 2026-12-02)."""
import unittest

from checks import usul_debt as ud


class Split(unittest.TestCase):
    def test_usul_only(self):
        # Warsh's wāw for the hamzah (wafi 99): uṣūl only
        self.assertTrue(ud.usul_only("مُوَ۬ذِّنٌ", "مُؤَذِّنٌ"))
        # a vowel against another vowel on the same letters is farsh (وَأَنَّكَ / وَإِنَّكَ 20:119), not uṣūl
        self.assertFalse(ud.usul_only("وَإِنَّكَ", "وَأَنَّكَ"))
        # a shaddah more is farsh (تُفۡتَحُ / تُفَتَّحُ: strict_same's own example)
        self.assertFalse(ud.usul_only("تُفَتَّحُ", "تُفۡتَحُ"))

    def test_group_key_abstracts_consonants(self):
        a = {"kinds": ["imala"], "seg": ud.segments("يَخۡشَىٰ", "يَخۡشۭيٰ")}
        b = {"kinds": ["imala"], "seg": ud.segments("ٱلۡهُدَىٰ", "اَ۬لۡهُدۭيٰ")}
        self.assertEqual(ud.group_key(a), ud.group_key(b))

    def test_farsh_seen(self):
        self.assertEqual(ud.farsh_seen("12:82:1", "وَسۡـَٔلِ"), "wafi 245")
        self.assertEqual(ud.farsh_seen("26:75:2", "أَفَرَءَيۡتُم"), "wafi 257")
        self.assertEqual(ud.farsh_seen("40:26:14", "أَن"), "wafi 354")
        self.assertIsNone(ud.farsh_seen("2:2:1", "ذَٰلِكَ"))


class Run(unittest.TestCase):
    def test_taha_ruus_closed(self):
        """Ṭāhā's ruʾūs al-āy for al-Dūrī (wafi 149): no uṣūl-only word left open."""
        rows = ud.run([20], ["duri_abuamr"], 1)
        open_ = [r for r in rows if not r["explained"] and r["usul_only"] and not ud.farsh_cite(r["rawi"], r["slot"], r["hafs"])
                 and not (ud.farsh_seen(r["slot"], r["hafs"]) or ud.farsh_page(r["slot"], r["hafs"]))]
        self.assertEqual(open_, [], [(r["slot"], r["engine"], r["kfgqpc"]) for r in open_])


if __name__ == "__main__":
    unittest.main()
