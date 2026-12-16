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


# KFGQPC's eight riwāyāt word by word over 1:1-2:20 (the old tests/test_kfgqpc.py's span). The old engine's run (tag
# old-engine-final's checks/kfgqpc.py, 4f5ce98~1) differed at 14 of 2056 words, Ḥafṣ and Shuʿbah at none:
OLD = {"hafs": set(), "shuba": set(), "warsh": {"2:1:1", "2:4:10", "2:13:13"}, "qalun": {"2:1:1", "2:13:13"},
       "bazzi": {"2:5:5", "2:13:13", "2:20:4"}, "qunbul": {"2:5:5", "2:13:13", "2:20:4"}, "duri_abuamr": {"2:13:13"},
       "susi": {"1:3:2", "2:13:13"}}
# the model's, today: each a subset of the old set (2:1:1 and 2:13:13 are in data/kfgqpc_explained.yaml)
NOW = {"hafs": set(), "shuba": set(), "warsh": {"2:1:1", "2:13:13"}, "qalun": {"2:1:1", "2:13:13"}, "bazzi": {"2:13:13"},
       "qunbul": {"2:13:13"}, "duri_abuamr": {"2:13:13"}, "susi": {"2:13:13"}}


def range_diffs(m, rawi: str, kw: dict) -> tuple[set, int]:
    """The slots of 1:1-2:20 where no text the rāwī's reading gives (default, or one switch: checks.api.candidates) is KFGQPC's
    word under the key, or the small wāw / yāʾ differ (checks.api's guard 4); and how many words were compared. `kw`: sūrah →
    {slot: KFGQPC's word} (tests/shared.kfgqpc_words)."""
    from checks.api import candidates
    from checks.kfgqpc import key, keys, small
    out, n = set(), 0
    for ref, su in (("1", 1), ("2:1-20", 2)):
        for s, c in candidates(m, rawi, ref).items():
            k = kw[su].get(s)
            if k is None or not c:
                continue
            n += 1
            hit = [x for x in c if key(x) in keys(k)]
            if not hit or small(k) not in {small(x) for x in hit}:
                out.add(s)
    return out, n


class EightRiwayat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def test_eight_riwayat(self):
        from checks.kfgqpc import FILES

        from .shared import kfgqpc_words
        got, n = {}, 0
        for rawi in FILES:
            got[rawi], k = range_diffs(self.m, rawi, {1: kfgqpc_words(rawi, 1), 2: kfgqpc_words(rawi, 2)})
            n += k
        self.assertEqual(n, 2056)
        self.assertEqual(got, NOW)
        for rawi in FILES:
            self.assertLessEqual(NOW[rawi], OLD[rawi], rawi)

    def test_planted_text_error_is_caught(self):
        """One maddah lost in KFGQPC's Warsh (the old twin): that word now differs."""
        from .shared import kfgqpc_words
        kw = {1: kfgqpc_words("warsh", 1), 2: dict(kfgqpc_words("warsh", 2))}
        s = next(s for s, w in kw[2].items() if "ٓ" in w and s not in NOW["warsh"] and int(s.split(":")[1]) <= 20)
        kw[2][s] = kw[2][s].replace("ٓ", "", 1)
        self.assertEqual(range_diffs(self.m, "warsh", kw)[0], NOW["warsh"] | {s})
