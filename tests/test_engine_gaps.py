"""The engine's uṣūl gaps closed against KFGQPC's vowels (build/engine_gaps.md): naql across words
with the first word's vowel, ṣilah of the mīm al-jamʿ only on a plural pronoun, al-Sūsī's idghām
kabīr (the first letter without tanwīn or shadda), the hāʾ and mīm of the plural pronoun
(data/usul/ha_mim_jam.yaml), and the yāʾāt al-iḍāfah at the table's listed places.

Each rule has a unit test on a few words and a planted twin: the rule taken out, the KFGQPC check
(checks.api) must report differences at the words it closes.
"""
import copy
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


class IltiqaSakinayn(unittest.TestCase):
    """Iltiqāʾ al-sākinayn (data/usul/iltiqa_sakinayn.yaml, wafi 213-216, idah 206), 2026-12-01. The detector reads Ḥafṣ's text:
    a final sākin before a hamzat waṣl that opens with ḍamm, whose third letter has a lāzim ḍamm; its places in sūrahs 1-6
    are listed in build/iltiqa_mutaqarib.md."""
    # the places of sūrahs 1-6 (a letter: first word's slot → its category; the tanwīn ones)
    HAFS_1_6 = {"2:173:13": "iltiqa_sakinayn", "4:66:5": "iltiqa_sakinayn", "4:66:8": "iltiqa_sakinayn_aw",
                "5:3:51": "iltiqa_sakinayn", "5:49:1": "iltiqa_sakinayn", "5:117:8": "iltiqa_sakinayn", "6:10:1": "iltiqa_sakinayn",
                "6:145:30": "iltiqa_sakinayn", "4:49:14": "iltiqa_sakinayn_tanwin", "6:65:21": "iltiqa_sakinayn_tanwin",
                "6:99:32": "iltiqa_sakinayn_tanwin"}

    @staticmethod
    def found(first, second, a="x", b="y"):
        return [o.cat for o in usul.detect([(f"1:1:{a}", first), (f"1:1:{b}", second)]) if o.cat.startswith("iltiqa")]

    @sources
    def test_the_places_of_sura_1_to_6(self):
        from mushaf_data import spine
        ws = [(k, v) for k, v in spine.words().items() if int(k.split(":")[0]) <= 6]
        got = {o.word: o.cat for o in usul.detect(ws) if o.cat.startswith("iltiqa")}
        self.assertEqual(got, self.HAFS_1_6)

    def test_the_two_conditions(self):
        self.assertEqual(self.found("فَمَنِ", "ٱضۡطُرَّ"), ["iltiqa_sakinayn"])            # 2:173 (wafi 214)
        self.assertEqual(self.found("قُلِ", "ٱدۡعُواْ"), ["iltiqa_sakinayn_qul"])         # قل ادعوا
        self.assertEqual(self.found("أَوِ", "ٱنقُصۡ"), ["iltiqa_sakinayn_aw"])            # أو انقص (ن left bare in the print)
        self.assertEqual(self.found("وَلَقَدِ", "ٱسۡتُهۡزِئَ"), ["iltiqa_sakinayn"])
        self.assertEqual(self.found("مَحۡظُورًا", "ٱنظُرۡ"), ["iltiqa_sakinayn_tanwin"])   # a fatḥ tanwīn, on its alif
        self.assertEqual(self.found("مُّنِيبٖ", "ٱدۡخُلُوهَا"), ["iltiqa_sakinayn_tanwin"])
        # the first condition: a hamzat waṣl that opens with fatḥ (the article) is not one (wafi 215)
        self.assertEqual(self.found("قُلِ", "ٱلرُّوحُ"), [])
        self.assertEqual(self.found("إِنِ", "ٱلۡحُكۡمُ"), [])
        self.assertEqual(self.found("بَلَغَتِ", "ٱلۡحُلۡقُومَ"), [])

    def test_the_excluded_kinds_do_not_fire(self):
        # the second condition: an ʿāriḍ ḍamm (wafi 215): a dropped yāʾ (the table's words), the hamzah's own vowel, iʿrāb
        self.assertEqual(self.found("أَنِ", "ٱمۡشُواْ"), [])
        self.assertEqual(self.found("إِنِ", "ٱمۡرُؤٌاْ"), [])
        self.assertEqual(self.found("بِغُلَٰمٍ", "ٱسۡمُهُۥ"), [])
        self.assertEqual(self.found("عُزَيۡرٌ", "ٱبۡنُ"), [])
        self.assertEqual(self.found("أَنِ", "ٱتَّقُواْ"), [])
        self.assertEqual(self.found("يُذۡكَرِ", "ٱسۡمُ"), [])
        # a kasrah that is not a first sākin (a case ending, the pronoun's hāʾ) is left alone
        self.assertEqual(self.found("يَٰقَوۡمِ", "ٱعۡبُدُواْ"), [])
        self.assertEqual(self.found("لِلۡمَلَٰٓئِكَةِ", "ٱسۡجُدُواْ"), [])
        self.assertEqual(self.found("لِأَهۡلِهِ", "ٱمۡكُثُوٓاْ"), [])
        # a long vowel is no sākin letter, and a fatḥah ends no sākin
        self.assertEqual(self.found("قَالُواْ", "ٱدۡعُ"), [])
        self.assertEqual(self.found("ثُمَّ", "ٱقۡضُوٓاْ"), [])

    def test_the_transform_sets_the_vowel(self):
        up = lambda a, b, wj: read([("1:1:1", a), ("1:1:2", b)], {c: wj for c in usul.ILTIQA})["1:1:1"]  # noqa: E731
        self.assertEqual(up("فَمَنِ", "ٱضۡطُرَّ", "damm"), "فَمَنُ")
        self.assertEqual(up("فَمَنِ", "ٱضۡطُرَّ", "kasr"), "فَمَنِ")
        self.assertEqual(up("أَوِ", "ٱنقُصۡ", "damm"), "أَوُ")
        self.assertEqual(up("مَحۡظُورًا", "ٱنظُرۡ", "damm"), "مَحۡظُورًا")  # a tanwīn has no written ḍamm here

    def test_the_tables_rows(self):
        t = usul_tables.tables()["iltiqa_sakinayn"]
        self.assertEqual([usul_tables.where()[c][1] for c in usul.ILTIQA], [0, 1, 2, 3])
        p = usul_tables.profiles()
        who = lambda cat, wj: sorted(r for r in p if list(p[r][cat]["wujuh"]) == wj)  # noqa: E731
        # wafi 214: ḍamm for Nāfiʿ, Ibn Kathīr, Ibn ʿĀmir, al-Kisāʾī; kasr for Ḥamzah, ʿĀṣim, Abū ʿAmr (idah 206: Khalaf ḍamm,
        # Yaʿqūb kasr, Abū Jaʿfar ḍamm from his aṣl)
        self.assertEqual(who("iltiqa_sakinayn", ["kasr"]), sorted(["hafs", "shuba", "khalaf_an_hamzah", "khallad", "duri_abuamr",
                                                                    "susi", "ruways", "rawh"]))
        # wafi 216: Abū ʿAmr's ḍamm in أو and قل only; Ibn Dhakwān's kasr of the tanwīn; Yaʿqūb's ḍamm in أو, kasr in قل (idah 206)
        self.assertEqual(who("iltiqa_sakinayn_aw", ["damm"]).count("susi"), 1)
        self.assertEqual(list(p["ruways"]["iltiqa_sakinayn_aw"]["wujuh"]), ["damm"])
        self.assertEqual(list(p["ruways"]["iltiqa_sakinayn_qul"]["wujuh"]), ["kasr"])
        self.assertEqual(list(p["ibn_dhakwan"]["iltiqa_sakinayn_tanwin"]["wujuh"]), ["kasr"])
        self.assertEqual(list(p["hisham"]["iltiqa_sakinayn_tanwin"]["wujuh"]), ["damm"])
        # Ibn Dhakwān's two khulf places are listed entries (wafi 216); the tanwīn of other places is his kasr
        self.assertEqual(list(usul_tables.listed_wujuh("ibn_dhakwan", "iltiqa_sakinayn_tanwin", "7:49:7")), ["damm", "kasr"])
        self.assertEqual(list(usul_tables.listed_wujuh("ibn_dhakwan", "iltiqa_sakinayn_tanwin", "14:26:5")), ["damm", "kasr"])
        self.assertIsNone(usul_tables.listed_wujuh("ibn_dhakwan", "iltiqa_sakinayn_tanwin", "4:49:14"))
        for case in t["cases"]:
            for r, v in case["ruwat"].items():
                self.assertTrue(v["cite"], (case["case"], r))


class MutaqaribaynSusi(unittest.TestCase):
    """al-Sūsī's idghām of the mutaqāribayn across two words (data/usul/idgham_kabir.yaml `mutaqaribayn`, wafi 59-65), 2026-12-01.
    The detector reads the letters, the conditions and the places from the table."""

    @staticmethod
    def found(first, second, a="2:1:1", b="2:1:2"):
        return [o.cat for o in usul.detect([(a, first), (b, second)]) if o.cat.startswith("idgham_kabir")]

    @staticmethod
    def sh(w):
        """The word with a shaddah on its first letter (the engine puts it right after the letter)."""
        return w[0] + usul.SHADDA + w[1:]

    @staticmethod
    def merged(first, second, a="2:1:1", b="2:1:2"):
        W = [(a, first), (b, second)]
        t = usul.apply(W, usul.detect(W), {"idgham_kabir": "idgham", "idgham_kabir_mim": "ikhfa_mim", "idgham_kabir_word": "idgham"})
        return t[a], t[b]

    def test_the_table_holds_the_sixteen_letters_and_four_stops(self):
        m = usul_tables.tables()["idgham_kabir"]["mutaqaribayn"]
        self.assertEqual(sorted(r["first"] for r in {r["first"]: r for r in m["letters"]}.values()),
                         sorted("شلتنبردضثكذحسمقج"))  # wafi 60: the sixteen
        self.assertEqual({x["id"] for x in m["stops"]}, {"tanwin", "taa_mukhatab", "jazm", "shadda"})
        for r in m["letters"]:
            self.assertTrue(r["cite"] and r["into"], r)

    def test_pairs_from_the_pages(self):
        self.assertEqual(self.merged("خَلَقَ", "كُلَّ"), ("خَلَق", self.sh("كُلَّ")))               # ق into ك (wafi 61)
        self.assertEqual(self.merged("يَقُولُ", "رَبَّنَآ"), ("يَقُول", self.sh("رَبَّنَآ")))     # ل into ر
        self.assertEqual(self.merged("أَعۡلَمُ", "بِمَا"), ("أَعۡلَم", "بِمَا"))        # م before ب: hidden, no shaddah
        self.assertEqual(self.found("حَيۡثُ", "شِئۡتُمَا"), ["idgham_kabir"])            # ث into ش (wafi 63)
        self.assertEqual(self.found("بَعۡدِ", "ذَٰلِكَ"), ["idgham_kabir"])               # د into ذ, kasrah after a sākin (wafi 62)
        self.assertEqual(self.found("زُيِّنَ", "لِلنَّاسِ"), ["idgham_kabir"])           # ن into ل after a vowelled letter

    def test_stops_and_conditions(self):
        self.assertEqual(self.found("نَذِيرٖ", "لَكُم"), [])                              # tanwīn (wafi 60)
        self.assertEqual(self.found("أَشَدَّ", "ذِكۡرٗا"), [])                            # shaddah
        self.assertEqual(self.found("وَمَا كُنتَ", "ثَاوِيٗا"), [])                      # the addressee's tāʾ (wafi 60)
        self.assertEqual(self.found("وَتَرَكُوكَ", "قَآئِمٗا"), [])                       # ك into ق not after a sākin (wafi 61)
        self.assertEqual(self.found("لِدَاوُۥدَ", "سُلَيۡمَٰنَ"), [])                     # a fatḥah dāl after a sākin (wafi 62)
        self.assertEqual(self.found("بَعۡدَ", "ذَٰلِكَ"), [])
        self.assertEqual(self.found("بَعۡدَ", "تَوۡكِيدِهَا"), ["idgham_kabir"])           # except into tāʾ (wafi 62)
        self.assertEqual(self.found("يَخَافُونَ", "رَبَّهُم"), [])                        # ن after a sākin (wafi 64)
        self.assertEqual(self.found("وَنَحۡنُ", "لَهُۥ"), ["idgham_kabir"])               # except نحن
        self.assertEqual(self.found("عِمۡرَٰنَ", "رَبِّ"), [])                            # after a dagger alif (a sākin)
        self.assertEqual(self.found("قَالَ", "رَبِّ"), ["idgham_kabir"])                  # ل fatḥah after a sākin: except قال (wafi 64)
        self.assertEqual(self.found("جَعَلَ", "رَبُّكَ"), ["idgham_kabir"])
        self.assertEqual(self.found("وَٱلۡفِعۡلَ", "رَبُّكَ"), [])                        # a fatḥah lām after a sākin, not قال

    def test_a_letter_with_a_place_list_only_at_its_places(self):
        # ح into ع only at 3:185 (wafi 61); ذبح على النصب (5:3) is iẓhār
        self.assertEqual(self.found("زُحۡزِحَ", "عَنِ", "3:185:11", "3:185:12"), ["idgham_kabir"])
        self.assertEqual(self.found("ذُبِحَ", "عَلَى", "5:3:40", "5:3:41"), [])

    def test_the_wawand_yaa_of_a_mithlayn(self):
        self.assertEqual(self.merged("هُوَ", "وَٱلَّذِينَ"), ("هُو", self.sh("وَٱلَّذِينَ")))       # wafi 57
        self.assertEqual(self.found("يَأۡتِيَ", "يَوۡمٞ"), ["idgham_kabir"])               # wafi 58

    def test_inside_one_word(self):
        self.assertEqual(self.merged("خَلَقَكُمۡ", "و")[0], "خَلَق" + self.sh("كُمۡ"))              # wafi 59
        self.assertEqual(self.found("مِيثَٰقَكُمۡ", "و"), [])                              # a sākin before the qāf
        self.assertEqual(self.found("نَرۡزُقَكَ", "و"), [])                                # no mīm
        self.assertEqual(self.found("مَّنَٰسِكَكُمۡ", "و", "2:200:3", "2:200:4"), ["idgham_kabir_word"])

    def test_a_hāʾs_silah_is_not_counted(self):
        """wafi 53, ghayth-1 40, budur 53: جاوزه هو is merged and the ṣilah goes."""
        self.assertEqual(self.merged("جَاوَزَهُۥ", "هُوَ"), ("جَاوَزَه", self.sh("هُوَ")))
        self.assertEqual(self.merged("لِعِبَٰدَتِهِۦ", "هَلۡ")[0], "لِعِبَٰدَتِه")
        self.assertEqual(self.found("لَهُۥ", "مَا"), [])                                  # a ṣilah before another letter: nothing

    @staticmethod
    def without_rule(key):
        t = copy.deepcopy(usul_tables.tables())
        t["idgham_kabir"]["mithlayn"].pop(key)
        return mock.patch.object(usul_tables, "tables", lambda: t)

    def test_a_taa_marbutah_before_a_taa(self):
        """Eisa 2026-12-01 (budur 130-337): ٱلنَّخۡلَةِ تُسَٰقِطۡ merges; a tanwīn still stops it."""
        self.assertEqual(self.merged("ٱلنَّخۡلَةِ", "تُسَٰقِطۡ", "19:25:4", "19:25:5"), ("ٱلنَّخۡلَة", self.sh("تُسَٰقِطۡ")))
        self.assertEqual(self.found("نِعۡمَةٞ", "تَمُنُّهَا"), [])
        with self.without_rule("taa_marbutah"):  # planted: the ruling cut from the table
            self.assertEqual(self.found("ٱلنَّخۡلَةِ", "تُسَٰقِطۡ", "19:25:4", "19:25:5"), [])

    def test_the_hamzah_is_left_out(self):
        """Eisa 2026-12-01: two hamzahs across words follow the two-hamzahs tables, never the idghām kabīr (جَآءَ ءَالَ 15:61)."""
        self.assertNotIn("idgham_kabir", self.found("جَآءَ", "ءَالَ", "15:61:2", "15:61:3"))
        with self.without_rule("hamzah"):  # planted: the ruling cut from the table
            self.assertIn("idgham_kabir", self.found("جَآءَ", "ءَالَ", "15:61:2", "15:61:3"))

    def test_19_27_idgham_first(self):
        """Eisa 2026-12-01: at 19:27 جِئۡتِ شَيۡـٔٗا al-Sūsī's khulf has idghām first (the default)."""
        self.assertEqual(list(usul_tables.listed_wujuh("susi", "idgham_kabir", "19:27:8")), ["idgham", "izhar"])
        from mushaf_data.api import Mushaf
        m = Mushaf(farsh="books")
        self.assertEqual(m.read("susi", "19:27", stop=False)[7].text, "جِيت")  # (and his ibdāl of the sākin hamzah)
        real = usul_tables.listed_wujuh
        plant = lambda r, c, s: {"izhar": ["x"], "idgham": ["x"]} if (r, c, s) == ("susi", "idgham_kabir", "19:27:8") else real(r, c, s)  # noqa: E731
        with mock.patch.object(usul_tables, "listed_wujuh", plant):  # planted: iẓhār first
            self.assertEqual(Mushaf(farsh="books").read("susi", "19:27", stop=False)[7].text, "جِيتِ")

    def test_the_tables_row(self):
        p = usul_tables.profiles()
        self.assertEqual(list(p["susi"]["idgham_kabir"]["wujuh"]), ["idgham"])
        self.assertEqual(list(p["susi"]["idgham_kabir_mim"]["wujuh"]), ["ikhfa_mim"])
        self.assertEqual(list(p["duri_abuamr"]["idgham_kabir"]["wujuh"]), ["izhar"])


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

    def test_iltiqa_sakinayn_damm_before_hamzat_wasl(self):
        """2:173:13 فَمَنِ ٱضۡطُرَّ: Nāfiʿ and Ibn Kathīr give the first sākin ḍamm (wafi 214); 4:66:8 أَوِ: Abū ʿAmr too (wafi 216)."""
        for r in ("warsh", "qalun", "bazzi", "qunbul"):
            self.assertNotIn("2:173:13", self.diffs(r))
        self.assertNotIn("4:66:8", self.diffs("duri_abuamr", 4))
        self.assertNotIn("4:66:8", self.diffs("susi", 4))
        self.assertNotIn("2:173:13", self.diffs("hafs"))
        real = usul_tables.listed_wujuh
        plant = lambda r, c, s: {"kasr": ["planted"]} if (r, s) == ("warsh", "2:173:13") else real(r, c, s)  # noqa: E731
        with mock.patch.object(usul_tables, "listed_wujuh", plant):  # planted: Warsh given the wrong vowel
            self.assertIn("2:173:13", self.diffs("warsh"))
        with without("iltiqa_sakinayn"):  # planted: no such category
            self.assertIn("2:173:13", self.diffs("qalun"))
        with without("iltiqa_sakinayn_aw"):
            self.assertIn("4:66:8", self.diffs("susi", 4))

    def test_iltiqa_sakinayn_tanwin_is_a_checked_feature(self):
        """4:49:14 فَتِيلًا ٱنظُرۡ: the tanwīn's ḍamm (Nāfiʿ, wafi 216) is a feature, the text unchanged; KFGQPC's Warsh prints it on the
        next word's alif (اُ۟نظُرْ), and the check reads it there (Eisa 2026-12-01). Ḥafṣ and al-Bazzī print no vowel: not compared."""
        from checks.api import check
        w = self.m.read("warsh", "4:49", stop=False)[13]
        self.assertEqual((w.slot, w.text), ("4:49:14", w.hafs))
        self.assertEqual([(r.cat, r.chosen, r.text_visible) for r in w.rules], [("iltiqa_sakinayn_tanwin", "damm", False)])
        tested = {r: [(t[1], t[4]) for t in check(r, 4, self.m)["tanwin"] if t[1] == "4:49:14"] for r in ("warsh", "qalun", "susi", "hafs", "bazzi")}
        self.assertEqual(tested, {"warsh": [("4:49:14", "damm")], "qalun": [("4:49:14", "damm")], "susi": [("4:49:14", "kasr")],
                                  "hafs": [], "bazzi": []})
        self.assertNotIn("4:50:1", self.diffs("warsh", 4))
        real = usul_tables.listed_wujuh
        plant = lambda r, c, s: {"kasr": ["planted"]} if (r, s) == ("warsh", "4:49:14") else real(r, c, s)  # noqa: E731
        with mock.patch.object(usul_tables, "listed_wujuh", plant):  # planted: Warsh given kasr
            self.assertIn("4:50:1", self.diffs("warsh", 4))
        plant = lambda r, c, s: {"damm": ["planted"]} if (r, s) == ("susi", "4:49:14") else real(r, c, s)  # noqa: E731
        with mock.patch.object(usul_tables, "listed_wujuh", plant):  # planted: al-Sūsī given ḍamm
            self.assertIn("4:50:1", self.diffs("susi", 4))

    def test_mutaqaribayn_across_two_words(self):
        """2:30:22 لَكَ قَالَ ... al-Sūsī's pairs from wafi 61-64 (3:185:11 زُحۡزِحَ عَنِ, 2:35:10 حَيۡثُ شِئۡتُمَا, 2:200:14 يَقُولُ رَبَّنَآ)."""
        for slot, s in (("3:185:11", 3), ("2:35:10", 2), ("2:200:14", 2), ("2:30:22", 2)):
            self.assertNotIn(slot, self.diffs("susi", s))
        real = api.detect

        def old(ws, stop=None):  # planted: the engine without the table's pairs (only the same-letter rule)
            return [o for o in real(ws, stop) if o.word not in ("3:185:11", "2:35:10", "2:200:14", "2:30:22")]
        with mock.patch.object(api, "detect", old):
            self.assertIn("2:35:10", self.diffs("susi", 2))
            self.assertIn("3:185:11", self.diffs("susi", 3))

    def test_mutaqaribayn_pairs_come_from_the_table(self):
        self.assertNotIn("2:35:10", self.diffs("susi", 2))
        t = copy.deepcopy(usul_tables.tables())
        t["idgham_kabir"]["mutaqaribayn"]["letters"] = [r for r in t["idgham_kabir"]["mutaqaribayn"]["letters"] if r["first"] != "ث"]
        with mock.patch.object(usul_tables, "tables", lambda: t):  # planted: ث's row cut from the table
            self.assertIn("2:35:10", self.diffs("susi", 2))

    def test_silah_before_an_idgham(self):
        """2:249:31 جَاوَزَهُۥ هُوَ: KFGQPC's al-Sūsī prints جَاوَزَه (the table's `silah`: wafi 53, ghayth-1 40, budur 53)."""
        self.assertNotIn("2:249:31", self.diffs("susi", 2))
        self.assertNotIn("2:249:31", self.diffs("duri_abuamr", 2))  # al-Dūrī: iẓhār, the ṣilah stays (جَاوَزَهُۥ)
        t = copy.deepcopy(usul_tables.tables())
        t["idgham_kabir"].pop("silah")
        with mock.patch.object(usul_tables, "tables", lambda: t):  # planted: the rule cut from the table
            self.assertIn("2:249:31", self.diffs("susi", 2))

    def test_mutaqaribayn_stops(self):
        """The shaddah stop (wafi 60: أشد ذكرا) and the addressee's tāʾ stop come from the table (a tanwīn is no vowel, so it stops by itself)."""
        def with_stops(drop):
            t = copy.deepcopy(usul_tables.tables())
            m = t["idgham_kabir"]["mutaqaribayn"]
            m["stops"] = [x for x in m["stops"] if x["id"] != drop]
            return mock.patch.object(usul_tables, "tables", lambda: t)
        W = [("2:1:1", "أَشَدَّ"), ("2:1:2", "ذِكۡرٗا")]
        self.assertEqual([o.cat for o in usul.detect(W)], [])
        with with_stops("shadda"):  # planted: the shaddah stop cut from the table
            self.assertIn("idgham_kabir", [o.cat for o in usul.detect(W)])
        W = [("2:1:1", "كُنتَ"), ("2:1:2", "ثَاوِيٗا")]
        self.assertEqual([o.cat for o in usul.detect(W)], [])
        with with_stops("taa_mukhatab"):
            self.assertIn("idgham_kabir", [o.cat for o in usul.detect(W)])


if __name__ == "__main__":
    unittest.main()
