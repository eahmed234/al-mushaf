"""The engine's uṣūl gaps closed against KFGQPC's vowels (build/engine_gaps.md): naql across words
with the first word's vowel, ṣilah of the mīm al-jamʿ only on a plural pronoun, al-Sūsī's idghām
kabīr (the first letter without tanwīn or shadda), the hāʾ and mīm of the plural pronoun
(data/usul/ha_mim_jam.yaml), and the yāʾāt al-iḍāfah at the table's listed places.

Each rule has a unit test on a few words and a planted twin: the rule taken out, the KFGQPC check
(checks.api) must report differences at the words it closes.
"""
import unittest
from unittest import mock

from mushaf_data import api, usul, usul_tables

from .needs import sources


def without(cat):
    """The engine as it was before a category existed: its occurrences dropped before the transforms."""
    real = api.apply
    return mock.patch.object(api, "apply", lambda ws, occs, ch: real(ws, [o for o in occs if o.cat != cat], ch))


def read(words, choice):
    return usul.apply(words, usul.detect(words), choice)


class NaqlAcrossWords(unittest.TestCase):
    def test_the_sakin_takes_the_hamzahs_vowel(self):
        t = read([("2:33:9", "أَلَمۡ"), ("2:33:10", "أَقُل")], {"naql_word": "naql"})
        self.assertEqual(t["2:33:9"], "أَلَمَ")  # fatḥah of the hamzah
        self.assertNotIn("أ", t["2:33:10"])
        t = read([("2:94:1", "قُلۡ"), ("2:94:2", "إِن")], {"naql_word": "naql"})
        self.assertEqual(t["2:94:1"], "قُلِ")  # kasrah of the hamzah

    def test_the_waw_of_the_plural_takes_it_over_the_silent_alif(self):
        t = read([("2:14:8", "خَلَوۡاْ"), ("2:14:9", "إِلَىٰ")], {"naql_word": "naql"})
        self.assertEqual(t["2:14:8"], "خَلَوِاْ")

    def test_hamzah_before_its_alif(self):
        t = read([("2:62:8", "مَنۡ"), ("2:62:9", "ءَامَنَ")], {"naql_word": "naql"})
        self.assertEqual(t["2:62:8"], "مَنَ")
        self.assertEqual(t["2:62:9"], "اٰمَنَ")  # the alif stays, the hamzah goes

    def test_a_tanwin_and_the_default_are_left_alone(self):
        t = read([("2:10:8", "عَذَابٌ"), ("2:10:9", "أَلِيمُۢ")], {"naql_word": "naql"})
        self.assertEqual(t["2:10:8"], "عَذَابٌ")
        t = read([("2:33:9", "أَلَمۡ"), ("2:33:10", "أَقُل")], {"naql_word": "none"})
        self.assertEqual(t["2:33:9"], "أَلَمۡ")


class FutuhPrint(unittest.TestCase):
    def test_naql_vowel_is_not_a_difference_from_al_futuhs_print(self):
        """al-Futūḥ prints Ḥafṣ's first word of a naql (خَلَوۡاْ); only the sākin's vowel may differ."""
        from checks.futuh.readings import naql_vowel_only
        self.assertTrue(naql_vowel_only("خَلَوِاْ", "خَلَوۡاْ"))
        self.assertTrue(naql_vowel_only("أَلَمَ", "أَلَمۡ"))
        self.assertFalse(naql_vowel_only("خَلَوۡاْ", "خَلَوۡاْ"))   # no difference at all
        self.assertFalse(naql_vowel_only("خَلَقِاْ", "خَلَوۡاْ"))   # planted: a letter differs too
        self.assertFalse(naql_vowel_only("خَلِوۡاْ", "خَلَوۡاْ"))   # planted: a vowel that isn't the sākin's


class SilahMim(unittest.TestCase):
    def test_kam_is_not_a_plural_mim(self):
        W = [("2:211:4", "كَمۡ"), ("2:211:5", "ءَاتَيۡنَٰهُم")]
        self.assertNotIn("silah_mim", [o.cat for o in usul.detect(W)])
        W = [("2:3:1", "أَنفُسَكُمۡ"), ("2:3:2", "بِهِ")]
        self.assertIn("silah_mim", [o.cat for o in usul.detect(W)])


class IdghamKabir(unittest.TestCase):
    def test_not_after_a_tanwin_or_a_shadda(self):
        W = [("2:79:1", "فَوَيۡلٞ"), ("2:79:2", "لِّلَّذِينَ")]  # واسع عليم (wafi 54-55)
        self.assertNotIn("idgham_kabir", [o.cat for o in usul.detect(W)])
        W = [("2:51:1", "ثُمَّ"), ("2:51:2", "مَّنۡ")]
        self.assertNotIn("idgham_kabir", [o.cat for o in usul.detect(W)])
        W = [("2:1:1", "يَعۡلَمُ"), ("2:1:2", "مَا")]
        self.assertIn("idgham_kabir", [o.cat for o in usul.detect(W)])


class HaMimJam(unittest.TestCase):
    def test_the_ha_after_a_yaa_before_a_mutaharrik(self):
        W = [("1:7:1", "عَلَيۡهِمۡ"), ("1:7:2", "غَيۡرِ")]
        self.assertIn("ha_jam_yaa", [o.cat for o in usul.detect(W)])
        self.assertEqual(usul.apply(W, usul.detect(W), {"ha_jam_yaa": "damm_ha"})["1:7:1"], "عَلَيۡهُمۡ")
        W = [("1:7:1", "فِيهِمۡ"), ("1:7:2", "غَيۡرِ")]  # only the three words (wafi 51)
        self.assertNotIn("ha_jam_yaa", [o.cat for o in usul.detect(W)])

    def test_before_a_sakin_the_ha_and_the_mim(self):
        W = [("2:61:38", "عَلَيۡهِمُ"), ("2:61:39", "ٱلذِّلَّةُ")]
        self.assertEqual([o.cat for o in usul.detect(W)], ["ha_jam_sakin_yaa", "mim_jam_sakin"])
        self.assertEqual(usul.apply(W, usul.detect(W), {"mim_jam_sakin": "kasr_mim"})["2:61:38"], "عَلَيۡهِمِ")
        both = {"ha_jam_sakin_yaa": "damm_ha", "mim_jam_sakin": "itbaa"}
        self.assertEqual(usul.apply(W, usul.detect(W), both)["2:61:38"], "عَلَيۡهُمُ")  # the mīm follows the hāʾ
        W = [("2:93:17", "قُلُوبِهِمُ"), ("2:93:18", "ٱلۡعِجۡلَ")]
        self.assertEqual([o.cat for o in usul.detect(W)], ["ha_jam_sakin_kasra", "mim_jam_sakin"])
        self.assertEqual(usul.apply(W, usul.detect(W), {"mim_jam_sakin": "itbaa"})["2:93:17"], "قُلُوبِهِمِ")

    def test_the_tables_cases(self):
        """ENGINE_ONLY points each category at the table case it reads (the tests above name them)."""
        cases = [c["case"] for c in usul_tables.tables()["ha_mim_jam"]["cases"]]
        self.assertIn("hāʾ after a sākin yāʾ", cases[usul_tables.where()["ha_jam_yaa"][1]])
        self.assertIn("before a sākin", cases[usul_tables.where()["ha_jam_sakin_yaa"][1]])
        self.assertIn("after a kasrah", cases[usul_tables.where()["ha_jam_sakin_kasra"][1]])
        self.assertIn("mīm after a hāʾ", cases[usul_tables.where()["mim_jam_sakin"][1]])
        # Ḥamzah's ḍamm and al-Dūrī's kasr of the mīm come from the table's rows
        self.assertEqual(list(usul_tables.profiles()["khalaf_an_hamzah"]["ha_jam_yaa"]["wujuh"]), ["damm_ha"])
        self.assertEqual(list(usul_tables.profiles()["duri_abuamr"]["mim_jam_sakin"]["wujuh"]), ["kasr_mim"])


class YaIdafa(unittest.TestCase):
    def test_the_transform(self):
        up = lambda w, wj: "".join(usul._ya_idafa(usul.clusters(w), wj))  # noqa: E731
        self.assertEqual(up("عَهۡدِي", "opened"), "عَهۡدِيَ")
        self.assertEqual(up("بَيۡتِيَ", "sukun"), "بَيۡتِي")
        self.assertEqual(up("إِنِّيٓ", "opened"), "إِنِّيَ")     # the sākin yāʾ's maddah goes
        self.assertEqual(up("فَٱذۡكُرُونِيٓ", "sukun"), "فَٱذۡكُرُونِيٓ")  # its madd stays
        self.assertEqual(up("إِلَيَّ", "sukun"), "إِلَيَّ")      # a shadda yāʾ is opened already
        self.assertEqual(up("ٱلدَّاعِ", "opened"), "ٱلدَّاعِ")    # not a yāʾ
        self.assertEqual(up("يَٰعِبَادِي", "dropped"), "يَٰعِبَادِ")

    def test_a_listed_run_starts_at_its_first_word(self):
        """pipeline.anchor stores both words of نعمتي التي; the yāʾ word is the first."""
        self.assertEqual(usul_tables.listed_cats("2:40:4"), ["ya_idafa_lam"])
        self.assertEqual(usul_tables.listed_cats("2:40:5"), [])  # ٱلَّتِيٓ is not the pronoun's yāʾ

    def test_as_hafs_reads_the_spine(self):
        """The table's `as_hafs` rows say 'opened' (its first wajh), not what Ḥafṣ's yāʾ is."""
        self.assertEqual(list(usul_tables.profiles()["hafs"]["ya_idafa_kasr"]["wujuh"]), ["spine"])
        self.assertEqual(list(usul_tables.profiles()["warsh"]["ya_idafa_kasr"]["wujuh"]), ["opened"])


@sources
class AgainstKFGQPC(unittest.TestCase):
    """The KFGQPC check over al-Baqarah for the rāwīs each rule closes, with the rule planted out."""

    @classmethod
    def setUpClass(cls):
        from mushaf_data.api import Mushaf
        cls.m = Mushaf(farsh="books")

    def diffs(self, rawi):
        from checks.api import check
        r = check(rawi, 2, self.m)
        return {x[1] for x in r["rows"]}

    def test_naql_word_vowel(self):
        self.assertNotIn("2:33:9", self.diffs("warsh"))
        with mock.patch.object(usul, "_sakin_takes", lambda w, v: w):  # planted: the vowel never moves
            self.assertIn("2:33:9", self.diffs("warsh"))

    def test_silah_mim_not_on_kam(self):
        self.assertNotIn("2:211:4", self.diffs("bazzi"))
        real = api.detect

        def old(ws, stop=None):  # planted: the old detector took any mīm after a kāf
            return real(ws, stop) + [usul.Occ("silah_mim", "2:211:4", "2:211:5")]
        with mock.patch.object(api, "detect", old):
            self.assertIn("2:211:4", self.diffs("bazzi"))

    def test_ha_mim_jam_kasr_of_the_mim(self):
        self.assertNotIn("2:61:38", self.diffs("duri_abuamr"))
        with without("mim_jam_sakin"):  # planted: the engine has no such category
            self.assertIn("2:61:38", self.diffs("duri_abuamr"))

    def test_idgham_kabir_keeps_the_tanwin(self):
        self.assertNotIn("2:79:1", self.diffs("susi"))
        real = api.detect

        def old(ws, stop=None):  # planted: the old detector took a tanwīn's letter for a mudgham
            return real(ws, stop) + [usul.Occ("idgham_kabir", "2:79:1", "2:79:2")]
        with mock.patch.object(api, "detect", old):
            self.assertIn("2:79:1", self.diffs("susi"))

    def test_ya_idafa_opened_before_a_hamzah_waslah(self):
        self.assertNotIn("2:125:18", self.diffs("bazzi"))  # بَيۡتِي: sukūn, against Ḥafṣ's opened yāʾ
        with mock.patch.object(usul_tables, "listed_cats", lambda s: []):  # planted: no listed places
            self.assertIn("2:125:18", self.diffs("bazzi"))


if __name__ == "__main__":
    unittest.main()
