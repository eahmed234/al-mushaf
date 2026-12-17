"""Readings fixed by the full-coverage pass on sūrahs 1-9 (2026-12-02; each found by grouping the KFGQPC differences by
cause and settled from a page), read through the model at the real places, and the KFGQPC check's own key conventions."""
import unicodedata
import unittest

from mushaf_model.api import Mushaf

M = None


def m() -> Mushaf:
    global M
    if M is None:
        M = Mushaf()
    return M


def text(rawi, slot, choice=None):
    """The word as read, its marks in canonical order (the model writes them in the spine's order)."""
    su, ay = slot.split(":")[:2]
    return unicodedata.normalize("NFD", next(w for w in m().read(rawi, f"{su}:{ay}", choice=choice, stop=False)
                                             if w.slot == slot).text)


def nfd(s):
    return unicodedata.normalize("NFD", s)


def rules(rawi, slot):
    su, ay = slot.split(":")[:2]
    return next(w for w in m().read(rawi, f"{su}:{ay}", stop=False) if w.slot == slot).rules


class MunfasilSilahAndInner(unittest.TestCase):
    """The ṣilah's wāw or yāʾ before a hamzah is a munfaṣil (wafi 74: «وأمره إلى الله», «به أن»); so are the yāʾ of the
    vocative (wafi 73: «يا أيها») inside one written word. The qaṣr wajh drops the maddah."""

    def test_silah_letters(self):
        self.assertEqual(text("qalun", "2:26:37", {"munfasil": "qasr"}), nfd("بِهِۦ"))
        self.assertEqual(text("qalun", "2:26:4", {"munfasil": "qasr"}), nfd("يَسۡتَحۡيِۦ"))
        self.assertEqual(text("qalun", "2:26:37", {"munfasil": "tawassut"}), nfd("بِهِۦٓ"))

    def test_vocative(self):
        self.assertEqual(text("qalun", "2:21:1", {"munfasil": "qasr"}), nfd("يَٰأَيُّهَا"))
        self.assertEqual(text("hafs", "2:21:1"), nfd("يَٰٓأَيُّهَا"))

    def test_vocative_and_tanbih(self):
        """The yāʾ of the vocative and the hāʾ of tanbīh inside one word (budur 28: a munfaṣil): the qaṣr drops their maddah.
        The old unit test's words at their real places: يَٰٓـَٔادَمُ is 2:33:2. At هَٰٓؤُلَآءِ 2:31:12 every rāwī with the munfaṣil's
        qaṣr also changes the hamzah before إِن (two hamzahs across words), so only the old expectation's part before that hamzah
        is asserted: the munfaṣil's maddah gone, the muttaṣil's kept."""
        self.assertEqual(text("qalun", "2:33:2", {"munfasil": "qasr"}), nfd("يَٰـَٔادَمُ"))
        for r in ("qalun", "bazzi"):
            self.assertTrue(text(r, "2:31:12", {"munfasil": "qasr"} if r == "qalun" else None).startswith(nfd("هَٰؤُلَآ")), r)

    def test_planted_twins_untouched(self):
        """A dagger alif with a maddah inside a word that is not a vocative or tanbīh (ٱلۡمَلَٰٓئِكَةِ 2:31:8: a muttaṣil) keeps it
        under the qaṣr; so do the words around (فَقَالَ 2:31:9)."""
        self.assertEqual(text("qalun", "2:31:8", {"munfasil": "qasr"}), nfd("ٱلۡمَلَٰٓئِكَةِ"))
        self.assertEqual(text("qalun", "2:31:9", {"munfasil": "qasr"}), nfd("فَقَالَ"))
        self.assertNotIn("munfasil", [r.cat for r in rules("qalun", "2:31:8")])

    def test_a_silah_not_before_a_hamzah_has_no_munfasil(self):
        self.assertIn("munfasil", [r.cat for r in rules("qalun", "2:26:37")])    # بِهِۦٓ إِلَّا
        self.assertNotIn("munfasil", [r.cat for r in rules("qalun", "2:26:30")])  # بِهِۦ كَثِيرٗا


class HamzataynAcrossWords(unittest.TestCase):
    """wafi 92-96: two hamzahs across words (the engine had none)."""

    def test_kinds_and_the_stop(self):
        """ٱلسُّفَهَآءُ أَلَآ 2:13:12-13 read joined: the third kind (a maḍmūmah, then a maftūḥah). A tanwīn between is not two
        hamzahs meeting (سَوَآءٌ أَنذَرۡتَ 2:6:4). (The old test's other half, none when stopping on 2:13:12 (wafi 97), cannot be
        read: the API stops only at the end of a reference, and a reference is whole āyāt.)"""
        for r in ("hafs", "qalun"):
            self.assertIn("hamzatayn_kal_d3", [x.cat for x in rules(r, "2:13:12")], r)
            self.assertFalse([x for x in rules(r, "2:6:4") if x.cat.startswith("hamzatayn_kal")], r)

    def test_isqat_and_the_munfasil_madd(self):
        self.assertEqual(text("qalun", "4:43:27", {"munfasil": "qasr"}), nfd("جَا"))
        self.assertEqual(text("qalun", "4:43:27", {"munfasil": "tawassut"}), nfd("جَآ"))

    def test_second_eased_or_madd_letter(self):
        self.assertEqual(text("warsh", "4:43:28", {"hamzatayn_kal_fath": "tashil_thaniya"}), nfd("ا۬حَدٞ"))
        self.assertEqual(text("warsh", "4:43:28", {"hamzatayn_kal_fath": "ibdal_thaniya"}), nfd("احَدٞ"))


class DetectorGaps(unittest.TestCase):
    DOT = "ٜ"

    def test_ya_before_pronoun(self):
        """wafi 140: the alif of dhawāt al-yāʾ with a pronoun after it (هَدَىٰكُمۡ 2:185); a pronoun on a non-yāʾ word is no site."""
        self.assertIn(self.DOT, text("khallad", "2:185:42"))
        self.assertNotIn(self.DOT, text("hafs", "2:185:42"))

    def test_yahkum_is_not_a_plural_mim(self):
        self.assertFalse([r for r in rules("bazzi", "5:47:1") if r.cat.startswith("silah_mim")])

    def test_sakin_hamzah_on_tatweel_and_line(self):
        self.assertEqual(text("warsh", "9:44:2"), nfd("يَسۡتَـٰذِنُكَ"))
        self.assertEqual(text("hafs", "9:44:2"), nfd("يَسۡتَـۡٔذِنُكَ"))

    def test_bazzi_madd_lazim(self):
        """wafi 79: وَلَا تَّيَمَّمُواْ in al-Bazzī's reading; not al-Sūsī's merged هُو وَّ."""
        self.assertEqual(unicodedata.normalize("NFC", text("bazzi", "2:267:14")), unicodedata.normalize("NFC", "وَلَآ"))
        self.assertEqual(text("susi", "2:267:14"), nfd("وَلَا"))
        self.assertEqual(text("hafs", "2:267:14"), nfd("وَلَا"))


class CheckReadsKfgqpc(unittest.TestCase):
    def test_conventions(self):
        from checks.kfgqpc import key, keys
        self.assertEqual(key("إِبۡرَٰهِـۧمَ"), key("إِبۡرَٰهِيمَ"))
        self.assertEqual(key("وَلِلَّهِ"), key("وَلِلهِ"))
        self.assertEqual(key("وَيَبۡصُۜطُ"), key("وَيَبۡسُطُ"))
        self.assertEqual(key("أَٰى۪نَّكُمۡ"), key("أَٰي۬نَّكُمۡ"))
        self.assertIn(key("يَسۡتَأۡخِرُونَ"), keys("يَسْتَٰٔخِرُونَ"))
        self.assertNotEqual(key("وَلِلَّهِ"), key("وَلَهُ"))  # planted


class Round2(unittest.TestCase):
    """Round 2 of the full-coverage pass (2026-12-02): each piece settled from its page."""

    DOT = "ٜ"

    def test_raa(self):
        """wafi 259-260: رأى before a moving letter / a sākin."""
        self.assertNotIn(self.DOT, text("qalun", "6:76:5"))
        self.assertEqual([r.chosen for r in rules("susi", "6:76:5") if r.cat == "imala_raa"], ["imala_hamza"])
        self.assertEqual([r.chosen for r in rules("khalaf_an_hamzah", "6:76:5") if r.cat == "imala_raa"], ["imala_both"])
        self.assertEqual(text("khalaf_an_hamzah", "6:77:2"), nfd("رٜءَا"))

    def test_hamzatayn_listed(self):
        """wafi 85-87: ءَامَنتُم read with two hamzahs; أَن يُؤۡتَىٰٓ for Ibn Kathīr."""
        self.assertEqual(text("qalun", "7:123:3"), nfd("ءَاٰ۬مَنتُم"))
        self.assertEqual(text("hafs", "7:123:3"), nfd("ءَامَنتُم"))
        self.assertEqual(text("bazzi", "3:73:12"), nfd("ءَا۬ن"))

    def test_ya_zaida_and_naql_inside(self):
        self.assertEqual(text("warsh", "2:186:9"), nfd("ٱلدَّاعِۦٓ"))
        self.assertEqual(text("qalun", "2:186:9"), nfd("ٱلدَّاعِ"))
        self.assertEqual(text("warsh", "7:98:1"), nfd("أَوَامِنَ"))
        self.assertEqual(text("qalun", "7:98:1"), nfd("أَوۡأَمِنَ"))

    def test_check_keys(self):
        from checks.kfgqpc import key
        self.assertEqual(key("اِلّٗا"), key("اِلّاٗ"))  # 9:10: KFGQPC's tanwīn on the alif; not an article's lām
        self.assertEqual(key("وَٱلَّذِينَ"), key("وَاَلَّذِينَ"))  # the article's still is
        self.assertEqual(key("ءَآلذَّكَرَيۡنِ"), key("ءَآلذَّكَرَيۡنِ"))  # آ precomposed


if __name__ == "__main__":
    unittest.main()
