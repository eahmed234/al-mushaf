"""KFGQPC's key: what a difference is, and what only a writing convention is (checks/kfgqpc.py). The word-by-word comparison with
the model is checks.api's (tests/test_check_api.py)."""
import unittest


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
