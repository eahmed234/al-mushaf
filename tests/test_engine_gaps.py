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


class HaMimJamYaqub(unittest.TestCase):
    """ha_mim_jam's case 0 (Ḥamzah's three words, wafi 51) and case 1 (Yaʿqūb's rule, idah 54-55), split 2026-12-01.
    The detector is built from what idah 55 states; its examples are words of the spine (no KFGQPC text of Yaʿqūb)."""
    # idah 55's examples: a plural (فيهم، يزكيهم، فيوفيهم، مثليهم، صياصيهم، جنتيهم), a feminine plural (عليهن، إليهن، فيهن،
    # أيديهن), a dual (فيهما، عليهما), each after a sākin yāʾ
    YES = {"2:129:3": "فِيهِمۡ", "3:164:15": "وَيُزَكِّيهِمۡ", "3:57:6": "فَيُوَفِّيهِمۡ", "3:13:16": "مِّثۡلَيۡهِمۡ",
           "33:26:8": "صَيَاصِيهِمۡ", "34:16:7": "بِجَنَّتَيۡهِمۡ", "2:228:33": "عَلَيۡهِنَّ", "12:31:5": "إِلَيۡهِنَّ",
           "4:127:7": "فِيهِنَّ", "60:12:25": "أَيۡدِيهِنَّ", "34:22:19": "فِيهِمَا", "2:229:31": "عَلَيۡهِمَا"}
    # the limits: the singular (عليه، إليه، فيه، نصليه، لديه، نؤتيه), a moving yāʾ (أيديَهم), no yāʾ (بهم، لهم، أرجلهم، أبوهما)
    NO = {"2:158:14": "عَلَيۡهِ", "2:28:12": "إِلَيۡهِ", "2:19:5": "فِيهِ", "4:30:7": "نُصۡلِيهِ", "18:91:5": "لَدَيۡهِ",
          "4:74:19": "نُؤۡتِيهِ", "4:91:22": "أَيۡدِيَهُمۡ", "5:38:4": "أَيۡدِيَهُمَا", "2:15:3": "بِهِمۡ", "2:11:3": "لَهُمۡ",
          "29:55:8": "أَرۡجُلِهِمۡ", "18:82:13": "أَبُوهُمَا", "2:102:36": "مِنۡهُمَا", "24:2:11": "بِهِمَا"}

    @staticmethod
    def cats(slot, text):
        return [o.cat for o in usul.detect([(slot, text), ("9:9:9", "وَ")]) if o.word == slot]

    def test_the_detector_takes_the_pages_scope(self):
        for slot, w in self.YES.items():
            self.assertIn("ha_jam_yaqub", self.cats(slot, w), w)

    def test_the_detector_leaves_the_stated_exclusions(self):
        for slot, w in self.NO.items():
            self.assertNotIn("ha_jam_yaqub", self.cats(slot, w), w)
        # Ḥamzah's three words are the first case's, not this one's
        self.assertEqual(self.cats("1:7:4", "عَلَيۡهِمۡ").count("ha_jam_yaqub"), 0)
        self.assertIn("ha_jam_yaa", self.cats("1:7:4", "عَلَيۡهِمۡ"))
        # before a hamzat waṣl the plural is the sākin-case's (cases 4, 5)
        self.assertNotIn("ha_jam_yaqub", [o.cat for o in usul.detect([("2:246:21", "عَلَيۡهِمُ"), ("2:246:22", "ٱلۡقِتَالُ")])])

    def test_the_damm_on_each_form(self):
        up = lambda w: read([("2:1:1", w), ("2:1:2", "وَ")], {"ha_jam_yaqub": "damm_ha"})["2:1:1"]  # noqa: E731
        self.assertEqual(up("فِيهِمۡ"), "فِيهُمۡ")
        self.assertEqual(up("عَلَيۡهِنَّ"), "عَلَيۡهُنَّ")
        self.assertEqual(up("فِيهِمَا"), "فِيهُمَا")
        self.assertEqual(up("مِّثۡلَيۡهِمۡ"), "مِّثۡلَيۡهُمۡ")

    def test_two_cases_two_scopes(self):
        cs = usul_tables.tables()["ha_mim_jam"]["cases"]
        self.assertIn("عليهم، إليهم، لديهم", cs[0]["case"])
        self.assertIn("Yaʿqūb", cs[1]["case"])
        self.assertEqual(usul_tables.where()["ha_jam_yaa"], ("ha_mim_jam", 0))
        self.assertEqual(usul_tables.where()["ha_jam_yaqub"], ("ha_mim_jam", 1))
        p = usul_tables.profiles()
        for r in ("khalaf_an_hamzah", "khallad"):  # Ḥamzah: the three words only (wafi 51)
            self.assertEqual(list(p[r]["ha_jam_yaa"]["wujuh"]), ["damm_ha"])
            self.assertEqual(list(p[r]["ha_jam_yaqub"]["wujuh"]), ["kasr_ha"])
        for r in ("ruways", "rawh"):  # Yaʿqūb: every plural / feminine plural / dual after a sākin yāʾ (idah 55)
            self.assertEqual(list(p[r]["ha_jam_yaa"]["wujuh"]), ["damm_ha"])
            self.assertEqual(list(p[r]["ha_jam_yaqub"]["wujuh"]), ["damm_ha"])
        for r in ("ibn_wardan", "ibn_jammaz", "ishaq", "idris"):  # idah 57: kasr in everything Yaʿqūb damms
            self.assertEqual(list(p[r]["ha_jam_yaqub"]["wujuh"]), ["kasr_ha"])

    def test_the_engine_reads_it_for_ruways_and_rawh_only(self):
        from mushaf_data.api import Mushaf
        m = Mushaf(farsh="books")
        at = lambda r, slot: next(w.text for w in m.read(r, slot.rsplit(":", 1)[0].replace(":", ":", 1), stop=False)  # noqa: E731
                                  if w.slot == slot)
        for r in ("ruways", "rawh"):
            for slot in ("2:129:3", "2:228:33"):  # the hāʾ's kasrah is a ḍammah, nothing else changes
                self.assertEqual(at(r, slot), at("hafs", slot).replace("\u0647\u0650", "\u0647\u064f"))
                self.assertNotEqual(at(r, slot), at("hafs", slot))
            self.assertEqual(at(r, "2:158:14"), "عَلَيۡهِ")  # the singular keeps its kasrah
        for r in ("hafs", "khallad", "ishaq"):
            self.assertEqual(at(r, "2:129:3"), "فِيهِمۡ")
        # planted twin: with the category gone, Ruways reads Ḥafṣ's kasrah at فيهم again
        with without("ha_jam_yaqub"):
            self.assertEqual(at("ruways", "2:129:3"), "فِيهِمۡ")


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

    def test_rows_are_read_from_the_page_and_as_hafs_is_not_a_wajh(self):
        """Eisa 2026-12-01: no row of ya_idafa.yaml says `as_hafs`; every row's wajh is the page's (wafi 185-192)."""
        self.assertNotIn("spine", usul.WUJUH["ya_idafa_kasr"])
        for case in usul_tables.tables()["ya_idafa"]["cases"]:
            for r, v in case["ruwat"].items():
                self.assertNotEqual((v or {}).get("via"), "as_hafs", (case["case"], r))
                self.assertTrue(v and v.get("cite"), (case["case"], r))
        p = usul_tables.profiles()
        # before hamzat al-qaṭʿ maksūrah (wafi 188): Nāfiʿ and Abū ʿAmr open, the others are sākin
        self.assertEqual(list(p["warsh"]["ya_idafa_kasr"]["wujuh"]), ["opened"])
        self.assertEqual(list(p["duri_abuamr"]["ya_idafa_kasr"]["wujuh"]), ["opened"])
        self.assertEqual(list(p["hafs"]["ya_idafa_kasr"]["wujuh"]), ["sukun"])
        self.assertEqual(list(p["bazzi"]["ya_idafa_kasr"]["wujuh"]), ["sukun"])
        # before hamzat al-qaṭʿ maftūḥah (wafi 185): Nāfiʿ, Ibn Kathīr, Abū ʿAmr open
        self.assertEqual(list(p["bazzi"]["ya_idafa_fath"]["wujuh"]), ["opened"])
        self.assertEqual(list(p["shuba"]["ya_idafa_fath"]["wujuh"]), ["sukun"])
        # before hamzat waṣl with the lām (wafi 189): Ḥamzah sākin, the rest open; Ḥafṣ's exception is a listed entry
        self.assertEqual(list(p["shuba"]["ya_idafa_lam"]["wujuh"]), ["opened"])
        self.assertEqual(list(p["khallad"]["ya_idafa_lam"]["wujuh"]), ["sukun"])
        # Abū Jaʿfar reads like Qālūn in every class (idah 161, 167)
        self.assertEqual(list(p["ibn_wardan"]["ya_idafa_other"]["wujuh"]), ["sukun"])

    def test_listed_entries_name_who_opens(self):
        """wafi 188: Nāfiʿ alone opens بناتي إن … ستجدني إن (3:52:8 أنصاري إلى); Abū ʿAmr leaves his rule."""
        at = lambda r, slot, cat: usul_tables.listed_wujuh(r, cat, slot)  # noqa: E731
        self.assertEqual(list(at("qalun", "3:52:8", "ya_idafa_kasr")), ["opened"])
        self.assertEqual(list(at("warsh", "3:52:8", "ya_idafa_kasr")), ["opened"])
        self.assertEqual(list(at("duri_abuamr", "3:52:8", "ya_idafa_kasr")), ["sukun"])
        self.assertEqual(list(at("hafs", "3:52:8", "ya_idafa_kasr")), ["sukun"])
        self.assertEqual(list(at("ibn_wardan", "3:52:8", "ya_idafa_kasr")), ["opened"])  # = Qālūn (idah 161, 167)
        # wafi 188: Ibn Kathīr, Shuʿbah, Ḥamzah and al-Kisāʾī are sākin at أمي إلهين; everyone else opens
        e = next(x for x in usul_tables.tables()["ya_idafa"]["listed"] if x["words"][0] == "وأمي إلهين")
        self.assertEqual(e["ruwat"]["hafs"], ["opened"])
        self.assertEqual(e["ruwat"]["bazzi"], ["sukun"])


@sources
class AgainstKFGQPC(unittest.TestCase):
    """The KFGQPC check over al-Baqarah for the rāwīs each rule closes, with the rule planted out."""

    @classmethod
    def setUpClass(cls):
        from mushaf_data.api import Mushaf
        cls.m = Mushaf(farsh="books")

    def diffs(self, rawi, surah=2):
        from checks.api import check
        r = check(rawi, surah, self.m)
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

    def test_ya_idafa_rows_before_hamzat_waṣl_with_lam(self):
        """2:124:18 عَهۡدِي: Shuʿbah opens the yāʾ (wafi 189); his row once read as Ḥafṣ's own sukūn."""
        self.assertNotIn("2:124:18", self.diffs("shuba"))
        real = usul_tables.listed_wujuh
        plant = lambda r, c, s: {"sukun": ["planted"]} if (r, s) == ("shuba", "2:124:18") else real(r, c, s)  # noqa: E731
        with mock.patch.object(usul_tables, "listed_wujuh", plant):  # planted: Shuʿbah given Ḥafṣ's sukūn
            self.assertIn("2:124:18", self.diffs("shuba"))

    def test_ya_idafa_nafi_alone_opens_before_hamzat_qat_maksurah(self):
        """3:52:8 أَنصَارِيٓ إِلَى: Nāfiʿ alone opens it (wafi 188); Abū ʿAmr is sākin."""
        self.assertNotIn("3:52:8", self.diffs("duri_abuamr", 3))
        self.assertNotIn("3:52:8", self.diffs("warsh", 3))
        real = usul_tables.listed_wujuh
        plant = lambda r, c, s: {"opened": ["planted"]} if (r, s) == ("duri_abuamr", "3:52:8") else real(r, c, s)  # noqa: E731
        with mock.patch.object(usul_tables, "listed_wujuh", plant):  # planted: Abū ʿAmr given the fatḥ
            self.assertIn("3:52:8", self.diffs("duri_abuamr", 3))

    def test_ya_idafa_ibn_amr_and_hafs_open_at_the_listed_places(self):
        """5:28:9 يَدِيَ إِلَيۡكَ: Ḥafṣ opens it (wafi 188) and his yāʾ comes from the listed entry, not from a spine reading."""
        self.assertNotIn("5:28:9", self.diffs("hafs", 5))
        real = usul_tables.listed_wujuh
        plant = lambda r, c, s: {"sukun": ["planted"]} if (r, s) == ("hafs", "5:28:9") else real(r, c, s)  # noqa: E731
        with mock.patch.object(usul_tables, "listed_wujuh", plant):
            self.assertIn("5:28:9", self.diffs("hafs", 5))


if __name__ == "__main__":
    unittest.main()
