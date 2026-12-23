"""The idghām kabīr: al-Sūsī's and the others', its places, its exceptions and its ways, with Ḥamzah's and Yaʿqūb's merges
of two vowelled letters."""
import unicodedata
import unittest

from mushaf_model.api import hafs_text

from . import needs, shared
from .kfgqpc_case import KFGQPCCase, plant
from .needs import sources
from .shared import (ABU_JAFAR, KHALAF, YAQUB, assert_kfgqpc, cached_word, mushaf, nfc, rule, rule_wujuh,
                     sorted_wujuh, value_at, values, word, word_nfc, word_of, words)


KEYS = {   # key → (a place: the merged word, its ways)
    "kabir_damm": ("2:255:23", ["idgham", "idgham_ishmam", "rawm"]),
    "kabir_kasr": ("2:120:13", ["idgham", "rawm"]),
    "kabir_sakin": ("2:52:5", ["idgham", "ikhfa_rawm"]),
    "kabir_sakin_damm": ("2:30:18", ["idgham", "idgham_ishmam", "ikhfa_rawm"]),
    "kabir_madd": ("2:11:2", ["ishba", "tawassut", "qasr"]),
    "kabir_madd_kasr": ("2:92:4", ["ishba", "tawassut", "qasr", "rawm+qasr"]),
    "kabir_madd_damm": ("2:58:8", ["ishba", "tawassut", "qasr", "ishba+idgham_ishmam", "tawassut+idgham_ishmam",
                                   "qasr+idgham_ishmam", "rawm+qasr"]),
}


def kabir(w):
    return {r.cat: list(r.wujuh) for r in w.rules if r.cat in KEYS}


M = mushaf()


def at(rawi, slot, **kw):
    ref = slot.rsplit(":", 1)[0]
    return next(w for w in M.read(rawi, ref, stop=False, **kw) if w.slot == slot)


class KabirPlaces(unittest.TestCase):
    """al-Sūsī merges the dāl of 41:50:6 into 41:50:7 (wafi 62's merged example, budur 286); wafi 62's iẓhār exception is Hūd
    11:10:4-5 only (a fatḥah after a sākin)."""

    def test_fussilat_merged(self):
        r = next(x for x in word_of("susi", "41:50:6").rules if x.table == "idgham_kabir")
        self.assertEqual(r.chosen, "idgham")
        self.assertIn("\u0651", word_of("susi", "41:50:7").text[:3])  # the ḍād doubled

    def test_hud_kept(self):
        self.assertFalse([x for x in word_of("susi", "11:10:4").rules if x.table == "idgham_kabir" and x.chosen == "idgham"])
        self.assertNotIn("\u0651", word_of("susi", "11:10:5").text[:3])


class NearLetters(unittest.TestCase):
    """His merge of two near letters carries the mutaqāribayn case (wafi 53, 62)."""

    def test_mutaqarib_case(self):
        self.assertTrue(rule(word_of("susi", "41:50:6"), "idgham_kabir").case.startswith("mutaqāribayn"))
        self.assertTrue(rule(word_of("susi", "10:21:6"), "idgham_kabir").case.startswith("mutaqāribayn"))
        self.assertTrue(rule(word_of("susi", "2:255:27"), "idgham_kabir").case.startswith("mithlayn"))  # يَعۡلَمُ مَا


class YaZaidaBetween(unittest.TestCase):
    """A yāʾ zāʾidah kept in waṣl stands between the two letters (wafi 194): al-Sūsī does not merge 18:24:12 يَهۡدِيَنِۦ."""

    def test_kept_yaa(self):
        for r in ("susi", "duri_abuamr"):
            w = word_of(r, "18:24:12")
            self.assertIsNone(rule(w, "idgham_kabir"), r)
            self.assertTrue(w.text.endswith("\u06e6"), (r, w.text))


class HamzahSaffat(unittest.TestCase):
    """Ḥamzah's idghām of the tāʾ (wafi 350, idah 68): والصافات صفا and its three fellows for both his ruwāt; فالملقيات ذكرا
    and فالمغيرات صبحا Khallād's khulf. Khalaf al-ʿĀshir shows all."""

    def test_the_four(self):
        for s in ("37:1:1", "37:2:1", "37:3:1", "51:1:1"):
            for r in ("khalaf_an_hamzah", "khallad"):
                self.assertEqual(rule(word_of(r, s), "idgham_kabir").chosen, "idgham", (r, s))
            self.assertEqual(rule(word_of("ishaq", s), "idgham_kabir").chosen, "izhar", s)
        self.assertTrue(word_of("khallad", "37:1:2").text.startswith("\u0635\u0651"))

    def test_khallad_khulf(self):
        for s in ("77:5:1", "100:3:1"):
            self.assertEqual(list(rule(word_of("khallad", s), "idgham_kabir").wujuh), ["idgham", "izhar"], s)
            self.assertEqual(list(rule(word_of("khalaf_an_hamzah", s), "idgham_kabir").wujuh), ["izhar"], s)


class KabirWays(unittest.TestCase):
    """The ways of al-Sūsī's merged letter (data/statements/kabir_ends.yaml): what is left of its vowel and the length before
    it, at words of each kind the pages name (wafi 65-67, 80), for him alone; the text is the pure idghām's under every way,
    and no sign is drawn for them (engine/tests/page_keys.rs). Ḥamzah's merged tāʾ: one way, signed."""

    def test_each_kind(self):
        for k, (slot, want) in KEYS.items():
            self.assertEqual(kabir(at("susi", slot)), {k: want}, slot)
            self.assertEqual(list(M.choices("susi", slot.rsplit(":", 1)[0], stop=False)[k]), want)

    def test_the_four_meetings_of_the_lips(self):
        """wafi 65-66: neither ishmām nor rawm for a mīm before a mīm: the lengths alone (1:3), or, after a sākin ṣaḥīḥ,
        the second madhhab of every letter there (2:120, wafi 67)."""
        self.assertEqual(list(kabir(at("susi", "1:3:2"))), ["kabir_madd"])
        self.assertEqual(list(kabir(at("susi", "2:120:23"))), ["kabir_sakin"])
        # the contrast: with another letter the kasrah and the ḍammah have their ways beside the lengths
        for slot, key in (("2:92:4", "kabir_madd_kasr"), ("2:58:8", "kabir_madd_damm")):
            self.assertIn("rawm+qasr", kabir(at("susi", slot))[key], slot)

    def test_a_fathah_after_a_vowel_has_one_way(self):
        self.assertEqual(kabir(at("susi", "2:22:4")), {})

    def test_the_text_is_the_same_under_every_way(self):
        for k, (slot, want) in KEYS.items():
            texts = {at("susi", slot, choice={k: v}).text for v in want}
            self.assertEqual(len(texts), 1, k)
            self.assertEqual([r.chosen for r in at("susi", slot, choice={k: want[-1]}).rules if r.cat == k], [want[-1]])

    def test_hamzahs_merged_ta(self):
        """wafi 350, 79: a full madd and no rawm, one way and so no choice, where he merges: Khalaf not at 77:5 and 100:3. Its
        sign is on the alif before the tāʾ; al-Sūsī's lengths have none."""
        def signed(w):
            return "\u0653" in unicodedata.normalize("NFD", w.text)[-4:]

        for slot in ("37:1:1", "37:2:1", "37:3:1", "51:1:1", "77:5:1", "100:3:1"):
            for r in ("khalaf_an_hamzah", "khallad"):
                merges = r == "khallad" or slot not in ("77:5:1", "100:3:1")
                self.assertEqual(kabir(at(r, slot)), {"kabir_madd_kasr": ["idgham_ishba"]} if merges else {}, (r, slot))
                self.assertEqual(signed(at(r, slot)), merges, (r, slot))
            self.assertEqual(kabir(at("susi", slot)), {"kabir_madd_kasr": KEYS["kabir_madd_kasr"][1]}, slot)
            self.assertFalse(signed(at("susi", slot)), slot)
        izhar = at("khallad", "77:5:1", choice={"idgham_kabir@77:5:1": "izhar"})
        self.assertEqual(kabir(izhar), {})
        self.assertFalse(signed(izhar))

    def test_no_other_rawi_has_them(self):
        """Yaʿqūb's and Ruways's merges: no page read gives their ways, so no key and no record."""
        for r, ref in (("rawh", "4:36"), ("ruways", "23:101"), ("ruways", "20:33-35"), ("duri_abuamr", "2:30")):
            self.assertFalse(set(M.choices(r, ref, stop=False)) & set(KEYS), (r, ref))
            self.assertFalse([w.slot for w in M.read(r, ref, stop=False) if kabir(w)], (r, ref))


class KabirNotAfterTanwin(unittest.TestCase):
    """The first letter of a kabīr pair has no tanwīn and no shaddah."""

    def test_not_after_a_tanwin_or_a_shadda(self):
        self.assertIsNone(rule(cached_word("susi", "2:79:1"), "idgham_kabir"))  # فويل للذين: wafi 54-55
        self.assertEqual(rule(cached_word("susi", "2:255:27"), "idgham_kabir").chosen, "idgham")  # يعلم ما
        self.assertIsNone(rule(cached_word("susi", "18:37:11"), "idgham_kabir"))  # ثُمَّ مِن: a shaddah (wafi 54-55)
        assert_kfgqpc(self, "susi", "2:79:1", "2:255:27", "18:37:11")


class MutaqaribaynSusi(unittest.TestCase):
    """al-Sūsī's idghām of the mutaqāribayn across two words (wafi 59-65)."""

    def test_pairs_from_the_pages(self):
        for slot in ("2:200:14", "2:35:10"):  # ل into ر; ث into ش (wafi 63): the first word loses its last vowel
            self.assertEqual(cached_word("susi", slot).text, cached_word("hafs", slot).text.rstrip("\u064f"), slot)
        for slot in ("2:200:14", "2:35:10", "2:30:22"):
            self.assertEqual(rule(cached_word("susi", slot), "idgham_kabir").chosen, "idgham", slot)

    def test_a_letter_with_a_place_list_only_at_its_places(self):
        # ح into ع only at 3:185 (wafi 61); ذبح على النصب (5:3) is iẓhār
        self.assertEqual(rule(cached_word("susi", "3:185:11"), "idgham_kabir").chosen, "idgham")
        self.assertIsNone(rule(cached_word("susi", "5:3:40"), "idgham_kabir"))

    def test_a_hāʾs_silah_is_not_counted(self):
        """wafi 53, ghayth-1 40, budur 53: جاوزه هو is merged and the ṣilah goes."""
        self.assertEqual(cached_word("susi", "2:249:31").text, "جَاوَزَه")
        self.assertEqual(cached_word("duri_abuamr", "2:249:31").text, "جَاوَزَهُۥ")  # al-Dūrī: iẓhār, the ṣilah stays

    def test_a_taa_marbutah_before_a_taa(self):
        """ruled 2026-12-01 (budur 130-337): ٱلنَّخۡلَةِ تُسَٰقِطۡ merges."""
        self.assertEqual(cached_word("susi", "19:25:4").text, cached_word("hafs", "19:25:4").text.rstrip("\u0650"))  # the tāʾ's kasrah goes
        self.assertEqual(rule(cached_word("susi", "19:25:4"), "idgham_kabir").chosen, "idgham")

    def test_the_hamzah_is_left_out(self):
        """ruled 2026-12-01: two hamzahs across words follow the two-hamzahs tables, never the idghām kabīr (جَآءَ ءَالَ 15:61)."""
        self.assertIsNone(rule(cached_word("susi", "15:61:2"), "idgham_kabir"))

    def test_19_27_idgham_first(self):
        """Ruled 2026-12-01: at 19:27 جِئۡتِ شَيۡـٔٗا al-Sūsī's khulf has idghām first (the default)."""
        self.assertEqual(list(rule(cached_word("susi", "19:27:8"), "idgham_kabir").wujuh), ["idgham", "izhar"])
        # (and his ibdāl of the sākin hamzah; the jīm's shaddah is the dāl of لقد merged into it, the idghām ṣaghīr
        # of قد before ج, wafi 131; KFGQPC's al-Sūsī prints لَقَد جِّيت)
        self.assertEqual(cached_word("susi", "19:27:8").text, "\u062c\u0651\u0650\u064a\u062a")   # جِّيت
        self.assertEqual(cached_word("susi", "19:27:8", {"idgham_kabir@19:27:8": "izhar"}).text, "\u062c\u0651\u0650\u064a\u062a\u0650")

    def test_the_tables_row(self):
        self.assertEqual(list(rule(cached_word("susi", "2:255:27"), "idgham_kabir").wujuh), ["idgham"])
        self.assertEqual(list(rule(cached_word("duri_abuamr", "2:255:27"), "idgham_kabir").wujuh), ["izhar"])
        self.assertEqual(list(rule(cached_word("susi", "3:36:9"), "idgham_kabir_mim").wujuh), ["ikhfa_mim"])

    # Pairs at real places: each is the rule present or absent, and both words as KFGQPC's al-Sūsī prints them.
    def merged(self, a, b, cat="idgham_kabir", chosen="idgham"):
        self.assertEqual(rule(cached_word("susi", a), cat).chosen, chosen, a)
        assert_kfgqpc(self, "susi", a, b)

    def kept(self, a):
        self.assertFalse([r for r in cached_word("susi", a).rules if r.cat.startswith("idgham_kabir")], a)
        assert_kfgqpc(self, "susi", a)

    def test_pairs_from_the_old_unit_cases(self):
        self.merged("24:45:2", "24:45:3")    # خَلَقَ كُلَّ: ق into ك (wafi 61)
        self.merged("2:200:14", "2:200:15")  # يَقُولُ رَبَّنَآ: ل into ر
        self.merged("3:36:9", "3:36:10", "idgham_kabir_mim", "ikhfa_mim")  # أَعۡلَمُ بِمَا: م before ب hidden, no shaddah
        self.merged("2:35:10", "2:35:11")    # حَيۡثُ شِئۡتُمَا: ث into ش (wafi 63)
        self.merged("2:52:5", "2:52:6")      # بَعۡدِ ذَٰلِكَ: د into ذ, kasrah after a sākin (wafi 62)
        self.merged("3:14:1", "3:14:2")      # زُيِّنَ لِلنَّاسِ: ن into ل after a vowelled letter

    def test_stops_and_conditions(self):
        """wafi 57-64: the stops (tanwīn, shaddah, the addressee's tāʾ) and the conditions on each letter."""
        self.kept("34:46:19")                # نَذِيرٞ لَّكُم: tanwīn (wafi 60)
        self.kept("2:200:9")                 # أَشَدَّ ذِكۡرٗا: shaddah
        self.kept("28:45:8")                 # كُنتَ ثَاوِيٗا: the addressee's tāʾ (wafi 60)
        self.kept("62:11:8")                 # وَتَرَكُوكَ قَآئِمٗا: ك into ق only after a mutaḥarrik (wafi 61)
        self.kept("38:30:2")                 # لِدَاوُۥدَ سُلَيۡمَٰنَ: a fatḥah dāl after a sākin (wafi 62)
        self.kept("2:178:33")                # بَعۡدَ ذَٰلِكَ
        self.merged("16:91:9", "16:91:10")   # بَعۡدَ تَوۡكِيدِهَا: except into tāʾ (wafi 62)
        self.kept("16:50:1")                 # يَخَافُونَ رَبَّهُم: ن after a sākin (wafi 64)
        self.merged("2:133:25", "2:133:26")  # وَنَحۡنُ لَهُۥ: except نحن
        self.kept("3:35:4")                  # عِمۡرَٰنَ رَبِّ: after a dagger alif (a sākin)
        self.merged("3:38:5", "3:38:6")      # قَالَ رَبِّ: a fatḥah lām after a sākin, except قال (wafi 64)
        self.merged("19:24:7", "19:24:8")    # جَعَلَ رَبُّكِ

    def test_the_waw_and_yaa_of_a_mithlayn(self):
        self.merged("2:249:32", "2:249:33")  # هُوَ وَٱلَّذِينَ (wafi 57)
        self.merged("2:254:10", "2:254:11")  # يَأۡتِيَ يَوۡمٞ (wafi 58)

    def test_inside_one_word(self):
        self.merged("2:21:6", "2:21:6", "idgham_kabir_word")    # خَلَقَكُمۡ (wafi 59)
        self.kept("2:63:3")                                      # مِيثَٰقَكُمۡ: a sākin before the qāf
        self.kept("20:132:10")                                   # نَرۡزُقُكَ: no mīm
        self.merged("2:200:3", "2:200:3", "idgham_kabir_word")  # مَّنَٰسِكَكُمۡ

    def test_a_silah_before_another_letter(self):
        self.merged("19:65:8", "19:65:9")    # لِعِبَٰدَتِهِۦ هَلۡ: merged, the ṣilah goes
        self.kept("10:68:8")                 # لَهُۥ مَا: a ṣilah before another letter, nothing
        self.kept("26:22:2")                 # نِعۡمَةٞ تَمُنُّهَا: a tanwīn still stops a tāʾ marbūṭah


@sources
class AgainstKFGQPC(KFGQPCCase):
    """al-Sūsī's idghām kabīr and the mīm of the plural, checked against KFGQPC over whole sūrahs (tests/kfgqpc_case.py), with
    the rule's wajh planted out at each place."""

    def test_ha_mim_jam_kasr_of_the_mim(self):
        self.assertAgrees("duri_abuamr", "2:61:38")

    def test_idgham_kabir_keeps_the_tanwin(self):
        self.assertAgrees("susi", "2:79:1")

    def test_mutaqaribayn_across_two_words(self):
        """2:30:22 لَكَ قَالَ ... al-Sūsī's pairs from wafi 61-64 (3:185:11 زُحۡزِحَ عَنِ, 2:35:10 حَيۡثُ شِئۡتُمَا, 2:200:14 يَقُولُ رَبَّنَآ)."""
        for slot in ("3:185:11", "2:35:10", "2:200:14", "2:30:22"):
            self.assertAgrees("susi", slot)

    def test_silah_before_an_idgham(self):
        """2:249:31 جَاوَزَهُۥ هُوَ: KFGQPC's al-Sūsī prints جَاوَزَه (wafi 53, ghayth-1 40, budur 53)."""
        self.assertAgrees("susi", "2:249:31")
        self.assertAgrees("duri_abuamr", "2:249:31")  # al-Dūrī: iẓhār, the ṣilah stays (جَاوَزَهُۥ)

    def test_planted_twins(self):
        """2:79:1 has no twin: the engine has no site there to plant a wajh on."""
        self.assertCaught("duri_abuamr", "2:61:38", plant("duri_abuamr", "2:61:38", "mim_jam_sakin", ["damm_mim"]))
        for slot in ("3:185:11", "2:35:10", "2:200:14", "2:30:22", "2:249:31"):
            self.assertCaught("susi", slot, plant("susi", slot, "idgham_kabir", ["izhar"]))


@needs.sources
class RuwaysKabir(unittest.TestCase):
    """Ruways' idghām kabīr (idah 62-67): the khulf at 2:20, 2:79, 2:176 only, iẓhār at the other الكتاب بالحق (idah 64-65);
    إنك كنت 12:29 is al-Sūsī's alone (budur 26, 162; idah 63 names Ṭāhā's); تتمارى 53:55 (Yaʿqūb) and تتفكروا 34:46
    (Ruways) merge the first tāʾ in waṣl, both read starting on the word (idah 66-67, budur 262, 308)."""

    def test_khulf_places(self):
        for s in ("2:20:17", "2:79:4", "2:176:5"):
            self.assertEqual(values(word("ruways", s), "idgham_kabir"), ["idgham", "izhar"], s)

    def test_no_merge(self):
        for s in ("2:213:12", "3:3:3", "4:105:4", "5:48:3", "39:2:4", "42:17:4", "12:29:7"):
            self.assertEqual(value_at("ruways", s, "idgham_kabir"), "izhar", s)
            self.assertEqual(word("ruways", s).text, word("hafs", s).text, s)
        self.assertEqual(value_at("susi", "12:29:7", "idgham_kabir"), "idgham")

    def test_taa_taa_in_wasl(self):
        for s, ruwat in (("53:55:4", YAQUB), ("34:46:11", ("ruways",))):
            for r in ("hafs", "susi", "rawh", "ruways", "ibn_wardan"):
                want = "idgham" if r in ruwat else "izhar"
                self.assertEqual(value_at(r, s, "idgham_kabir_word"), want, (r, s))
            self.assertNotEqual(word(ruwat[0], s).text, word("hafs", s).text, s)
        self.assertEqual(word("rawh", "34:46:11").text, word("hafs", "34:46:11").text)

    def test_taa_taa_starting_on_the_word(self):
        """After a stop on the word before, both tāʾs are read (idah 66-67): the word as in waṣl without the merge."""
        for s, before, end in (("53:55:4", "53:55:3", "53:55:4"), ("34:46:11", "34:46:10", "34:46:12")):
            joined = words("ruways", f"{before}-{end}", True)[s].text
            started = words("ruways", f"{s}-{end}", True)[s].text
            self.assertNotEqual(joined, started, s)
            self.assertEqual(started, words("hafs", f"{s}-{end}", True)[s].text, s)


class SusiTaKhulf(unittest.TestCase):
    """al-Sūsī's khulf in the tāʾ at 2:83:22 and 62:5:4 (wafi 63): iẓhār is offered beside idghām."""

    def test_both_offered(self):
        for s in ("2:83:22", "62:5:4", "4:102:18", "17:26:1", "19:27:8", "30:38:1"):
            self.assertEqual(sorted_wujuh("susi", s, "idgham_kabir"), ["idgham", "izhar"], s)
        # the check bites: a tāʾ the page gives no khulf (11:114:2, wafi 63) has idghām only
        self.assertEqual(sorted_wujuh("susi", "11:114:2", "idgham_kabir"), ["idgham"])


class Tamanna(unittest.TestCase):
    """12:11:6: idghām with ishmām, then the ikhfāʾ, for the seven (wafi 294, budur 161); the ikhfāʾ first for Yaʿqūb and
    Khalaf (idah 66); Abū Jaʿfar's pure idghām alone (idah 65)."""
    S = "12:11:6"

    def order(self, r):
        return ["ikhtilas" if "+ikhtilas" in k else "ishmam" for k in M.farsh_texts(r, self.S)]

    def test_the_wujuh_and_their_order(self):
        for r in ("qalun", "warsh", "susi", "hisham", "hafs", "khallad", "duri_kisai"):
            self.assertEqual(self.order(r), ["ishmam", "ikhtilas"], r)
        for r in ("ruways", "rawh", "ishaq", "idris"):
            self.assertEqual(self.order(r), ["ikhtilas", "ishmam"], r)
        for r in ("ibn_wardan", "ibn_jammaz"):
            self.assertEqual(len(M.farsh_texts(r, self.S)), 1, r)

    def test_both_are_drawn_with_the_sign(self):
        for r in ("hafs", "rawh"):
            ts = {word_nfc(r, self.S, **{f"farsh:{self.S}": k}) for k in M.farsh_texts(r, self.S)}
            self.assertEqual(ts, {nfc(hafs_text(self.S))}, r)
        self.assertNotEqual(word_nfc("ibn_wardan", self.S), nfc(hafs_text(self.S)))

    def test_a_second_wajh_told_apart_by_its_feature_is_no_base(self):
        """`mark_base` of the farsh editor: with the feature Ḥafṣ's second wajh is not his word (else no choice is offered); the
        planted fault is the same option without it."""
        from tools.editor import mark_base

        def base(rows):
            rows = [{**o, "text": ""} for o in rows]
            mark_base(rows)
            return [o.get("base") for o in rows]
        opts = [{"readers": ["hafs"], "khulf": ["hafs"]},
                {"readers": ["hafs"], "khulf": ["hafs"], "feature": {"name": "ikhtilas", "at": 3}}]
        self.assertEqual(base(opts), [True, None])
        bare = [{k: v for k, v in o.items() if k in ("readers", "khulf")} for o in opts]
        self.assertEqual(base(bare), [True, True])


class AnsabBaynahum(unittest.TestCase):
    """23:101:6 (idah 63, budur 221): Ruways's merge with a madd mushbaʿ, the sign on the alif before the merged bāʾ (so his
    print, p. 348)."""

    def test_the_sign(self):
        self.assertEqual(rule_wujuh("ruways", "23:101:6", "idgham_kabir"), ["idgham_ishba"])
        self.assertIn("\u0653", unicodedata.normalize("NFD", word_nfc("ruways", "23:101:6")))

    def test_only_where_the_page_says_it(self):
        for r, s in (("susi", "23:101:6"), ("ruways", "2:79:4"), ("rawh", "23:101:6")):
            self.assertNotIn("\u0653", unicodedata.normalize("NFD", word_nfc(r, s)), (r, s))


class IzharAndTamanna(unittest.TestCase):
    """4:81:7 iẓhār for Yaʿqūb and Khalaf al-ʿĀshir (idah 69); 12:11:6 Abū Jaʿfar's pure idghām (idah 65)."""

    def test_bayyata_izhar(self):
        s = "4:81:7"
        for r in YAQUB + KHALAF + ABU_JAFAR:
            self.assertEqual(word_of(r, s).text, word_of("hafs", s).text, r)
        for r in ("duri_abuamr", "khalaf_an_hamzah"):
            self.assertNotEqual(word_of(r, s).text, word_of("hafs", s).text, r)

    def test_tamanna_pure_idgham(self):
        s = "12:11:6"
        sign = "۬"
        self.assertIn(sign, word_of("hafs", s).text)
        for r in ABU_JAFAR:
            self.assertNotIn(sign, word_of(r, s).text, r)
        for r in YAQUB + KHALAF + ("qalun",):
            self.assertIn(sign, word_of(r, s).text, r)


if __name__ == "__main__":
    unittest.main()
