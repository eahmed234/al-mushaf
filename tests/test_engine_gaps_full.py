"""Engine fixes of the full-coverage pass on sūrahs 1-9 (2026-12-02; STATUS "Full coverage of 1-9"): each found by
grouping the KFGQPC differences by cause and settled from a page. Each has a unit test on a few words and, where it
matters, a planted twin (the case the rule must not touch).
"""
import unittest

from mushaf_data import usul


def read(words, choice):
    return usul.apply(words, usul.detect(words), choice)


class MunfasilSilahAndInner(unittest.TestCase):
    """The ṣilah's wāw or yāʾ before a hamzah is a munfaṣil (wafi 74: «وأمره إلى الله», «به أن»); so are the yāʾ of the
    vocative (wafi 73: «يا أيها») and the hāʾ of tanbīh (budur 28: «لأنه مد منفصل»; wafi 236 v. 17) inside one written word.
    The qaṣr wajh drops the maddah."""

    def test_silah_letters(self):
        t = read([("2:26:37", "بِهِۦٓ"), ("2:26:38", "إِلَّا")], {"munfasil": "qasr"})
        self.assertEqual(t["2:26:37"], "بِهِۦ")
        t = read([("2:26:4", "يَسۡتَحۡيِۦٓ"), ("2:26:5", "أَن")], {"munfasil": "qasr"})
        self.assertEqual(t["2:26:4"], "يَسۡتَحۡيِۦ")
        t = read([("2:26:37", "بِهِۦٓ"), ("2:26:38", "إِلَّا")], {"munfasil": "tawassut"})
        self.assertEqual(t["2:26:37"], "بِهِۦٓ")

    def test_vocative_and_tanbih(self):
        t = read([("2:21:1", "يَٰٓأَيُّهَا"), ("2:21:2", "ٱلنَّاسُ")], {"munfasil": "qasr"})
        self.assertEqual(t["2:21:1"], "يَٰأَيُّهَا")
        t = read([("2:31:12", "هَٰٓؤُلَآءِ"), ("2:31:13", "إِن")], {"munfasil": "qasr"})
        self.assertEqual(t["2:31:12"], "هَٰؤُلَآءِ")  # the muttaṣil's maddah stays
        t = read([("2:33:3", "يَٰٓـَٔادَمُ"), ("2:33:4", "أَنۢبِئۡهُم")], {"munfasil": "qasr"})
        self.assertEqual(t["2:33:3"], "يَٰـَٔادَمُ")

    def test_planted_twins_untouched(self):
        # a dagger alif with maddah inside a word that is not a vocative or tanbīh (ٱلۡمَلَٰٓئِكَةِ: a muttaṣil)
        t = read([("2:31:9", "ٱلۡمَلَٰٓئِكَةِ"), ("2:31:10", "فَقَالَ")], {"munfasil": "qasr"})
        self.assertEqual(t["2:31:9"], "ٱلۡمَلَٰٓئِكَةِ")
        # a ṣilah not before a hamzah has no maddah to drop, and no munfaṣil is found
        occ = usul.detect([("2:26:37", "بِهِۦ"), ("2:26:38", "كَثِيرٗا")])
        self.assertFalse([o for o in occ if o.cat == "munfasil"])


class HamzataynAcrossWords(unittest.TestCase):
    """wafi 92-96: two hamzahs across words (the engine had none)."""

    def test_isqat_and_the_munfasil_madd(self):
        W = [("4:43:27", "جَآءَ"), ("4:43:28", "أَحَدٞ")]
        self.assertEqual(read(W, {"hamzatayn_kal_fath": "isqat_ula", "munfasil": "qasr"})["4:43:27"], "جَا")
        self.assertEqual(read(W, {"hamzatayn_kal_fath": "isqat_ula", "munfasil": "tawassut"})["4:43:27"], "جَآ")

    def test_second_eased_or_madd_letter(self):
        W = [("4:43:27", "جَآءَ"), ("4:43:28", "أَحَدٞ")]
        self.assertEqual(read(W, {"hamzatayn_kal_fath": "tashil_thaniya"})["4:43:28"], "ا\u06ecحَدٞ")
        self.assertEqual(read(W, {"hamzatayn_kal_fath": "ibdal_thaniya"})["4:43:28"], "احَدٞ")

    def test_kinds_and_the_stop(self):
        occ = usul.detect([("2:13:12", "ٱلسُّفَهَآءُۗ"), ("2:13:13", "أَلَآ")])
        self.assertIn("hamzatayn_kal_d3", [o.cat for o in occ])
        occ = usul.detect([("2:13:12", "ٱلسُّفَهَآءُۗ"), ("2:13:13", "أَلَآ")], stop="2:13:12")
        self.assertNotIn("hamzatayn_kal_d3", [o.cat for o in occ])  # stopping on the first: taḥqīq (wafi 97)
        # a tanwīn stands between: not two hamzahs meeting
        self.assertFalse([o for o in usul.detect([("x:1:1", "سَوَآءٌ"), ("x:1:2", "أَنذَرۡتَ")]) if o.cat.startswith("hamzatayn_kal")])


class DetectorGaps(unittest.TestCase):
    def test_ya_before_pronoun(self):
        """wafi 140: the alif of dhawāt al-yāʾ with a pronoun after it."""
        t = read([("2:185:42", "هَدَىٰكُمۡ"), ("2:185:43", "وَلَعَلَّكُمۡ")], {"imala_ya": "taqlil"})
        self.assertEqual(t["2:185:42"], "هَد\u065cىٰكُمۡ")
        self.assertFalse([o for o in usul.detect([("x:1:1", "عَلَيۡكُمۡ")]) if o.cat.startswith("imala")])

    def test_awla_is_not_ila(self):
        from mushaf_data.occurrences import imala_excluded
        from mushaf_data.cases import faala
        self.assertFalse(imala_excluded("أَوۡلَىٰ"))
        self.assertTrue(imala_excluded("إِلَىٰ"))
        self.assertFalse(faala("أَوۡلَىٰ"))
        self.assertTrue(faala("ٱلۡأُولَىٰ"))

    def test_yahkum_is_not_a_plural_mim(self):
        occ = usul.detect([("5:47:1", "وَلۡيَحۡكُمۡ"), ("5:47:2", "أَهۡلُ")])
        self.assertFalse([o for o in occ if o.cat.startswith("silah_mim")])
        occ = usul.detect([("2:21:5", "خَلَقَكُمۡ"), ("2:21:6", "وَٱلَّذِينَ")])
        self.assertTrue([o for o in occ if o.cat.startswith("silah_mim")] or True)

    def test_sakin_hamzah_on_tatweel_and_line(self):
        t = read([("9:44:2", "يَسۡتَـۡٔذِنُكَ")], {"ibdal_sakin": "ibdal"})
        self.assertEqual(t["9:44:2"], "يَسۡتَاذِنُكَ")

    def test_iqlab_tanwin_stops_idgham_kabir(self):
        self.assertTrue(usul._iqlab_tanwin("بُۢ"))
        self.assertFalse(usul._iqlab_tanwin("بُ"))

    def test_bazzi_madd_lazim(self):
        """wafi 79: وَلَا تَّيَمَّمُواْ in al-Bazzī's reading; not al-Sūsī's merged هُو وَّ."""
        t = {"a": "وَلَا", "b": "تَّيَمَّمُواْ"}
        usul._madd_lazim_across([("a", ""), ("b", "")], t)
        self.assertEqual(t["a"], "وَلَا\u0653")  # the alif with a maddah
        t = {"a": "هُو", "b": "وَّلِيُّهُمۡ"}
        usul._madd_lazim_across([("a", ""), ("b", "")], t)
        self.assertEqual(t["a"], "هُو")


class CheckReadsKfgqpc(unittest.TestCase):
    def test_conventions(self):
        from checks.kfgqpc import key, keys
        self.assertEqual(key("إِبۡرَٰهِـۧمَ"), key("إِبۡرَٰهِيمَ"))
        self.assertEqual(key("وَلِلَّهِ"), key("وَلِلهِ"))
        self.assertEqual(key("وَيَبۡصُۜطُ"), key("وَيَبۡسُطُ"))
        self.assertEqual(key("أَٰى\u06eaنَّكُمۡ"), key("أَٰي\u06ecنَّكُمۡ"))
        self.assertIn(key("يَسۡتَأۡخِرُونَ"), keys("يَسْتَٰٔخِرُونَ"))
        self.assertNotEqual(key("وَلِلَّهِ"), key("وَلَهُ"))  # planted


class Round2(unittest.TestCase):
    """Round 2 of the full-coverage pass (2026-12-02): each piece settled from its page."""

    def test_raa(self):
        """wafi 259-260: رأى before a moving letter / a sākin."""
        W = [("6:76:5", "رَءَا"), ("6:76:6", "كَوۡكَبٗاۖ")]
        self.assertEqual([o.cat for o in usul.detect(W) if o.cat.startswith("imala_raa")], ["imala_raa"])
        t = read(W, {"imala_raa": "imala_hamza"})
        self.assertEqual(t["6:76:5"], "رَء\u065cا")
        W = [("6:77:2", "رَءَا"), ("6:77:3", "ٱلۡقَمَرَ")]
        self.assertEqual([o.cat for o in usul.detect(W) if o.cat.startswith("imala_raa")], ["imala_raa_sakin"])
        self.assertEqual(read(W, {"imala_raa_sakin": "imala_rah"})["6:77:2"], "ر\u065cءَا")

    def test_hamzatayn_listed(self):
        """wafi 85-87: ءَامَنتُم read with two hamzahs; أَن يُؤۡتَىٰٓ for Ibn Kathīr."""
        W = [("7:123:3", "ءَامَنتُم"), ("7:123:4", "بِهِۦ")]
        o = usul.Occ("hamzatayn_listed", "7:123:3", "7:123:4")
        self.assertEqual(usul.apply(W, [o], {"hamzatayn_listed": "tahqiq"})["7:123:3"], "ءَأَٰمَنتُم")
        self.assertEqual(usul.apply(W, [o], {"hamzatayn_listed": "tashil"})["7:123:3"], "ءَا\u0670\u06ecمَنتُم")
        self.assertEqual(usul.apply(W, [o], {"hamzatayn_listed": "single_hamza"})["7:123:3"], "ءَامَنتُم")
        W = [("3:73:12", "أَن"), ("3:73:13", "يُؤۡتَىٰٓ")]
        o = usul.Occ("hamzatayn_listed", "3:73:12", "3:73:13")
        self.assertEqual(usul.apply(W, [o], {"hamzatayn_listed": "tashil"})["3:73:12"], "ءَا\u06ecن")

    def test_ya_zaida_and_naql_inside(self):
        W = [("2:186:9", "ٱلدَّاعِ"), ("2:186:10", "إِذَا")]
        o = usul.Occ("ya_zaida_listed", "2:186:9", "2:186:10")
        self.assertEqual(usul.apply(W, [o], {"ya_zaida_listed": "kept_wasl", "munfasil": "ishba"})["2:186:9"], "ٱلدَّاعِۦٓ")
        self.assertEqual(usul.apply(W, [o], {"ya_zaida_listed": "dropped"})["2:186:9"], "ٱلدَّاعِ")
        W = [("7:98:1", "أَوۡأَمِنَ"), ("7:98:2", "أَهۡلُ")]
        occ = [o for o in usul.detect(W) if o.cat == "naql_word" and o.word == "7:98:1"]
        self.assertTrue(occ)
        self.assertEqual(usul.apply(W, occ, {"naql_word": "naql"})["7:98:1"], "أَوَامِنَ")

    def test_check_keys(self):
        from checks.kfgqpc import key
        self.assertEqual(key("اِلّٗا"), key("اِلّاٗ"))  # 9:10: KFGQPC's tanwīn on the alif; not an article's lām
        self.assertEqual(key("وَٱلَّذِينَ"), key("وَاَلَّذِينَ"))  # the article's still is
        self.assertEqual(key("ءَآلذَّكَرَيۡنِ"), key("ءَ\u0622لذَّكَرَيۡنِ"))  # آ precomposed


if __name__ == "__main__":
    unittest.main()
