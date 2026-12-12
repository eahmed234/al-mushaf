"""KFGQPC's eight riwāyāt, word by word, for 1:1-2:20. (The profiles still come from the
al-Futūḥ check's merge, so this needs ../mushaf too.)"""
import unittest
from unittest import mock

from . import needs


@needs.sources
@needs.futuh
class KFGQPC(unittest.TestCase):
    def test_eight_riwayat(self):
        from checks import kfgqpc
        r = kfgqpc.run(out=lambda *a: None)
        self.assertEqual(r["all"], (2042, 2056))  # 2047 before the key saw vowels (2041 once it did; 2042 with the engine's uṣūl gaps closed, build/engine_gaps.md); the six are Warsh/Qālūn, Ibn Kathīr, al-Dūrī and al-Sūsī's uṣūl
        self.assertEqual(r["hafs"][0], r["hafs"][1])
        self.assertEqual(r["shuba"][0], r["shuba"][1])

    def test_planted_text_error_is_caught(self):
        from checks import kfgqpc
        real = kfgqpc.kwords

        def wrong(rawi):  # one maddah lost in Warsh's text
            ws = real(rawi)
            k = next(i for i, w in enumerate(ws) if "ٓ" in w)
            return ws[:k] + [ws[k].replace("ٓ", "", 1)] + ws[k + 1:]

        only_warsh = {"warsh": kfgqpc.FILES["warsh"]}
        with mock.patch.object(kfgqpc, "FILES", only_warsh):
            base = kfgqpc.run(out=lambda *a: None)["warsh"]
            with mock.patch.object(kfgqpc, "kwords", wrong):
                r = kfgqpc.run(out=lambda *a: None)["warsh"]
        self.assertEqual(r[0], base[0] - 1)


class VowelKey(unittest.TestCase):
    def test_a_vowel_is_a_difference(self):
        from checks.kfgqpc import key, kind
        self.assertNotEqual(key("وَٱلۡأَرۡحَامَ"), key("وَٱلۡأَرۡحَامِ"))
        self.assertEqual(kind(key("وَٱلۡأَرۡحَامَ"), key("وَٱلۡأَرۡحَامِ")), "vowels")
        self.assertNotEqual(key("يَحۡسَبُ"), key("يَحۡسِبُ"))
        self.assertNotEqual(key("عَهۡدِي"), key("عَهۡدِيَ"))  # a sukūn against a vowel
        self.assertNotEqual(key("كَلِمَٰتٗ"), key("كَلِمَٰتٞ"))  # fatḥ against ḍamm tanwīn

    def test_writing_conventions_are_not(self):
        from checks.kfgqpc import key
        self.assertEqual(key("مَرَضٗا"), key("مَرَضاٗ"))        # tanwīn on the alif
        self.assertEqual(key("بَغۡيَۢا"), key("بَغْياَۢ"))        # iqlāb tanwīn on the alif
        self.assertEqual(key("ٱلَّذِينَ"), key("اَ۬لذِينَ"))     # wasla seat and lām al-shamsiyyah
        self.assertEqual(key("وَٱلَّذِينَ"), key("وَاَلَّذِينَ"))
        self.assertEqual(key("لِلَّهِ"), key("لِلهِ"))
        self.assertEqual(key("طَعَامٖ"), key("طَعَامٍ"))        # open and stacked tanwīn
        from checks.kfgqpc import vowels
        self.assertEqual(vowels("ٱلۡهُدَىٰ"), vowels("الْهُد۪ىٰ"))  # the imālah mark stands for the fatḥah


class SmallMarks(unittest.TestCase):
    """The small wāw / yāʾ (a ṣilah, a yāʾ zāʾidah) are not in `key` but are counted by `small` (checks.api's guard 4)."""

    def test_small(self):
        from checks.kfgqpc import key, small
        self.assertEqual(key("مِنۡهُ"), key("مِنۡهُۥ"))  # the key never saw it
        self.assertNotEqual(small("مِنۡهُ"), small("مِنۡهُۥ"))
        self.assertEqual(small("ٱلدَّاعِۦ"), (0, 1))
