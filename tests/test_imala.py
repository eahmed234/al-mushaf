"""The imālah and the taqlīl: the classes, the listed words, the openings' letters and the sign that writes them. The words a
rāwī tilts at a stop: test_imala_waqf."""
import copy
import re
import unittest

from mushaf_core.farsh_features import check_feature
from mushaf_core.text import clusters
from mushaf_model import sources as S, sources
from mushaf_model.api import FARSH_FEATURE, Mushaf, hafs_text
from mushaf_model.text import DAGGER, FATHA, IMALA, SMALL_WAW, SMALL_YEH, letters

from .needs import sources as built
from .shared import (joined_word, kfgqpc_word, mushaf, nfd, nfd_text, planted, rule, rules_at, same_as_kfgqpc,
                     stopped, values, word as read_word, word, word_of, words, wujuh_by_cat)


DOT = "ٜ"  # the engine's taqlīl / imālah mark


def sign_word(m, rawi, ref, slot, choice=None):
    return next(w for w in m.read(rawi, ref, choice, marks=True) if w.slot == slot)


SIGNS = ("ٜ", "۪")


def sign_at(text: str) -> int:
    """The cluster of the text's imālah sign."""
    return next(k for k, c in enumerate(clusters(text)) if set(SIGNS) & set(c))


def skel(w: str) -> str:
    return "".join(c[0] for c in letters(w) if c[0] not in (SMALL_WAW, SMALL_YEH))


def spelt(pattern: str) -> list[str]:
    """The words of the spine whose letters are these."""
    return [s for s, w in sources.words().items() if re.fullmatch(pattern, skel(w))]


HAMZAH = ("khalaf_an_hamzah", "khallad")


def tilted(text: str) -> list[int]:
    """The clusters of a word that carry the imālah sign."""
    return [k for k, c in enumerate(letters(text)) if IMALA in c]


TILTERS = ("khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ishaq", "idris")


def imala_rules(w):
    return [r for r in w.rules if r.table == "imala" or r.cat.startswith("imala")]


KISAI = ("abul_harith", "duri_kisai")
LOW_DOT, MADDAH = "\u065c", "\u0653"


def as_kfgqpc(test, rawi, slot):
    """The default reading of the slot is KFGQPC's printed word for the rāwī (vowel-aware key)."""
    from .shared import kfgqpc_word, same_as_kfgqpc
    t = joined_word(rawi, slot).text
    test.assertTrue(same_as_kfgqpc(t, rawi, slot), (rawi, slot, t, kfgqpc_word(rawi, slot)))


class WaslSakin(unittest.TestCase):
    """wafi 155-156: the alif before a sākin of the next word is dropped in waṣl, so no fatḥ, taqlīl or imālah; at the stop each
    reader's aṣl. A listed entry's own wujūh (the word's stop) do not reach the waṣl case."""

    def test_ruya_17_60(self):
        for r in ("duri_abuamr", "susi", "warsh", "abul_harith", "duri_kisai", "ishaq", "idris"):
            w = joined_word(r, "17:60:10")
            self.assertNotIn(DOT, w.text, r)
            self.assertEqual(list(rule(w, "imala_wasl_sakin").wujuh), ["fath"], r)

    def test_other_listed_words(self):
        for r, s in (("khallad", "11:110:3"), ("duri_kisai", "2:87:10"), ("abul_harith", "4:84:11"), ("duri_kisai", "3:151:18"),
                     ("warsh", "12:83:9")):
            w = joined_word(r, s)
            self.assertNotIn(DOT, w.text, (r, s))
            self.assertEqual(list(rule(w, "imala_wasl_sakin").wujuh), ["fath"], (r, s))

    def test_listed_only_word(self):  # أَحۡيَا ٱلنَّاسَ 5:32 (al-Kisāʾī's listed أحيا, wafi 144-145): its alif goes too
        w = joined_word("duri_kisai", "5:32:25")
        self.assertNotIn(DOT, w.text)
        self.assertEqual(list(rule(w, "imala_wasl_sakin").wujuh), ["fath"])
        self.assertIn(DOT, joined_word("duri_kisai", "5:32:23").text)  # أَحۡيَاهَا, not before a sākin: imālah as before

    def test_what_the_pages_keep(self):
        self.assertIn(DOT, joined_word("khallad", "26:61:2").text)  # تَرَٰٓءَا: Ḥamzah's rāʾ in waṣl (wafi 146)
        w = joined_word("susi", "2:55:8")  # نَرَى ٱللَّهَ: al-Sūsī's khulf on the rāʾ (wafi 156)
        self.assertEqual(sorted(rule(w, "imala_wasl_sakin_ra").wujuh), ["fath", "imala"])


class SilahWordList(unittest.TestCase):
    """wafi 150-151: Ḥamzah's زاد and جاء «كيف وقعت», «وزاده بسطة» among the examples; the ṣilah's small wāw is no letter."""

    def test_zad_2_247(self):
        w = joined_word("khallad", "2:247:31")
        self.assertEqual(rule(w, "imala_zad").chosen, "imala")
        self.assertIn(DOT, w.text)
        self.assertEqual(sorted(rule(joined_word("ibn_dhakwan", "2:247:31"), "imala_zad").wujuh), ["fath", "imala"])  # not the first
        self.assertEqual(list(rule(joined_word("ishaq", "2:247:31"), "imala_zad").wujuh), ["fath"])  # Khalaf opens it (idah 141)

    def test_jaa_with_silah(self):
        for r in ("khalaf_an_hamzah", "ibn_dhakwan"):
            w = joined_word(r, "2:275:27")
            self.assertEqual(rule(w, "imala_jaa_shaa").chosen, "imala", r)
            self.assertIn(DOT, w.text, r)
        self.assertNotIn(DOT, joined_word("hafs", "2:275:27").text)


class FawatihLetters(unittest.TestCase):
    """The openings' letters (wafi 284-285, idah 141, 144): each rāwī's fatḥ, taqlīl or imālah of the letters of كهيعص, طه,
    طسم/طس, يس and حم."""

    def wujuh(self, rawi, slot, cat):
        return rule(joined_word(rawi, slot), cat)

    def test_maryam(self):
        w = joined_word("warsh", "19:1:1")                                      # Warsh: taqlīl in hā and yā
        self.assertEqual(w.text.count(DOT), 2, w.text)
        self.assertEqual(rule(w, "imala_fawatih_ha_maryam").chosen, "taqlil")
        self.assertEqual(rule(joined_word("susi", "19:1:1"), "imala_fawatih_ha_maryam").chosen, "imala")  # Abū ʿAmr: the hā
        self.assertEqual(rule(joined_word("susi", "19:1:1"), "imala_fawatih_ya_maryam").chosen, "fath")
        self.assertEqual(rule(joined_word("khalaf_an_hamzah", "19:1:1"), "imala_fawatih_ha_maryam").chosen, "fath")
        self.assertEqual(rule(joined_word("ishaq", "19:1:1"), "imala_fawatih_ya_maryam").chosen, "imala")  # Khalaf al-ʿĀshir: his aṣl
        self.assertNotIn(DOT, joined_word("hafs", "19:1:1").text)

    def test_the_other_openings(self):
        self.assertEqual(joined_word("shuba", "20:1:1").text.count(DOT), 2)                  # طه
        # (the dot cannot tell taqlīl from imālah: wafi 284 states the imālah of the ṭāʾ of طه and طسم for Shuʿbah, Ḥamzah and
        # al-Kisāʾī; wafi 285 the hāʾ of طه for Shuʿbah among others)
        self.assertEqual(rule(joined_word("shuba", "20:1:1"), "imala_fawatih_ta").chosen, "imala")
        self.assertEqual(rule(joined_word("shuba", "20:1:1"), "imala_fawatih_ha_taha").chosen, "imala")
        self.assertEqual(rule(joined_word("duri_abuamr", "20:1:1"), "imala_fawatih_ta").chosen, "fath")
        self.assertIn(DOT, joined_word("khalaf_an_hamzah", "26:1:1").text)                     # طسم
        self.assertEqual(rule(joined_word("khalaf_an_hamzah", "26:1:1"), "imala_fawatih_ta").chosen, "imala")
        self.assertEqual(rule(joined_word("rawh", "36:1:1"), "imala_fawatih_ya_yasin").chosen, "imala")  # يس
        self.assertEqual(rule(joined_word("duri_abuamr", "40:1:1"), "imala_fawatih_ha_mim").chosen, "taqlil")  # حم
        for r in ("hafs", "ibn_wardan", "ruways"):
            self.assertNotIn(DOT, joined_word(r, "40:1:1").text, r)


class KisaiAloneAndYaAlif(unittest.TestCase):
    """Listed imālah words: al-Kisāʾī's alone at four more places (wafi 144-145, 148), the yāʾ-spelt words with an alif in the
    muṣḥaf (wafi 140-141, 148-149), the second أحيا at a ra's āyah (wafi 148-149, budur 309). The suffix after the alif is no
    part of the word's mark."""

    def test_kisai_alone(self):
        for s in ("18:63:11", "20:73:6", "26:51:7", "29:12:14"):
            self.assertIn(DOT, joined_word("duri_kisai", s).text, s)
            # wafi 144-145: al-Kisāʾī alone tilts these (خطايا and أنسانيه among his words), and the page calls it imālah
            self.assertEqual(rule(joined_word("duri_kisai", s), "imala_listed").chosen, "imala", s)
            self.assertNotIn(DOT, joined_word("khalaf_an_hamzah", s).text, s)

    def test_ya_alif_words(self):
        for s in ("20:122:2", "22:4:5", "23:37:7", "45:24:8", "68:50:1", "91:15:3"):
            self.assertEqual(rule(joined_word("khallad", s), "imala_listed").chosen, "imala", s)
        self.assertNotIn(DOT, joined_word("hafs", "20:122:2").text)
        self.assertEqual(rule(joined_word("susi", "48:29:19"), "imala_listed").chosen, "taqlil")
        t = joined_word("duri_abuamr", "91:15:3").text                          # the mark on the bāʾ, not on the suffix's hāʾ
        self.assertTrue(t.endswith("هَا") and DOT in t, t)
        self.assertIn(DOT, joined_word("duri_kisai", "22:66:3").text)
        for r, sl, end in (("khallad", "17:23:15", "\u0645\u064e\u0627"), ("duri_kisai", "5:32:23", "\u0647\u064e\u0627")):
            t = joined_word(r, sl).text                                         # كلاهما (wafi 148), أحياها: the mark before the suffix
            self.assertTrue(t.endswith(end) and DOT in t, (sl, t))
        self.assertNotIn(DOT, joined_word("khalaf_an_hamzah", "22:66:3").text)

    def test_ahya_ras_ay(self):
        for r in ("warsh", "duri_abuamr", "susi"):
            self.assertEqual(rule(joined_word(r, "53:44:4"), "imala_listed").chosen, "taqlil", r)


class ZakaAlNur(unittest.TestCase):
    """wafi 142-143: زَكَىٰ at al-Nūr 21 is spelt with a yāʾ but not mumāl (its alif is from a wāw); the doubled زَكَّىٰ is (91:9
    زَكَّىٰهَا, the only other word of those letters in the spine). For Ḥamzah's and al-Kisāʾī's ruwāt."""

    def test_excluded_only_at_al_nur_21(self):
        for r in ("khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai"):
            w = joined_word(r, "24:21:22")
            self.assertNotIn(DOT, w.text, r)
            self.assertFalse([x for x in w.rules if x.table == "imala" and x.chosen != "fath"], r)
            self.assertIn(DOT, joined_word(r, "91:9:4").text, r)


class WaslSakinAcrossSuraEnd(unittest.TestCase):
    """20:135:11 ends Ṭā Hā: the next sūrah's opening sākin drops no alif (wafi 155)."""

    def test_taha_end(self):
        w = joined_word("duri_abuamr", "20:135:11")
        self.assertIsNone(rule(w, "imala_wasl_sakin"))
        self.assertEqual(rule(w, "imala_ras_ay").chosen, "taqlil")


class RaaYaNajm(unittest.TestCase):
    """رأى spelt with a yāʾ in al-Najm, 53:11 at the end of its āyah (wafi 260, budur 307)."""

    def test_najm(self):
        for s in ("53:11:5", "53:18:2"):
            self.assertEqual(rule(joined_word("khalaf_an_hamzah", s), "imala_raa").chosen, "imala_both", s)
            self.assertEqual(rule(joined_word("susi", s), "imala_raa").chosen, "imala_hamza", s)
            self.assertEqual(rule(joined_word("warsh", s), "imala_raa").chosen, "taqlil_both", s)


@built
class HafsMajraha(unittest.TestCase):
    """11:41:6: Ḥafṣ reads the imālah the spine writes (wafi 147, budur 155), his word as written."""

    @classmethod
    def setUpClass(cls):
        cls.m = mushaf()

    def test_value_is_imala_and_text_as_written(self):
        w = sign_word(self.m, "hafs", "11:41", "11:41:6")
        self.assertEqual([r.chosen for r in w.rules if r.cat == "imala_ya_ra"], ["imala"])
        self.assertEqual(w.text, hafs_text("11:41:6"))
        self.assertIn("۪", w.text)

    def test_broken_input_without_the_statement(self):
        """data/statements gives the value: without its place statement Ḥafṣ reads the class's fatḥ there."""
        from mushaf_model import statements as ST
        a = ST.load().resolve("hafs", "imala_ya_ra", "11:41:6")
        self.assertEqual((a.values, a.key), (["imala"], "imala_ya_ra@11:41:6"))

        def edit(rows):
            place = [x for x in rows if x["rule"] == "imala_ya_ra" and "11:41:6" in ((x.get("where") or {}).get("place") or [])]
            self.assertEqual(len(place), 1)
            rows.remove(place[0])
        with planted({"statements/imala.yaml": edit}) as m:
            self.assertEqual(values(sign_word(m, "hafs", "11:41", "11:41:6"), "imala_ya_ra"), ["fath"])

    def test_a_rule_writing_the_sign_keeps_the_lozenge_the_text_has(self):
        """A letter that already writes U+06EA keeps it; a letter without it gets the dot (U+065C)."""
        for r in ("hafs", "khallad"):
            self.assertIn("۪", read_word(r, "11:41:6").text, r)
        w = read_word("khallad", "69:8:2")
        self.assertEqual(values(w, "imala_ya_ra"), ["imala"])
        self.assertNotIn("۪", w.text)
        self.assertIn("ٜ", w.text)


@built
class Bushraya(unittest.TestCase):
    """12:19:8: the farsh features name the degree of the sign the letters write."""

    @classmethod
    def setUpClass(cls):
        cls.m = mushaf()

    def feature(self, w):
        return [(r.chosen, r.at) for r in w.rules if r.cat == FARSH_FEATURE]

    def test_warsh_taqlil_marks_the_sign(self):
        w = sign_word(self.m, "warsh", "12:19", "12:19:8")
        self.assertEqual(self.feature(w), [("taqlil", [{"slot": "12:19:8", "clusters": [sign_at(w.text)]}])])

    def test_abu_amr_three_wujuh_in_order(self):
        """fatḥ first and the default, then imālah, then taqlīl (budur 162; wafi 295: fatḥ preferred), for both ruwāt."""
        for r in ("duri_abuamr", "susi"):
            ks = list(self.m.choices(r, "12")["farsh:12:19:8"])
            self.assertEqual(len(ks), 3, r)
            got = [self.feature(sign_word(self.m, r, "12:19", "12:19:8", {"farsh:12:19:8": k})) for k in ks]
            self.assertEqual([[c for c, _ in g] for g in got], [[], ["imala"], ["taqlil"]], r)
            self.assertEqual(self.feature(sign_word(self.m, r, "12:19", "12:19:8")), [], r)   # the default: fatḥ
            d = sign_word(self.m, r, "12:19", "12:19:8")
            self.assertFalse(set(SIGNS) & set(d.text), r)

    def test_a_choice_saved_as_the_bare_text_reads_imala(self):
        ks = list(self.m.choices("duri_abuamr", "12")["farsh:12:19:8"])
        bare = ks[1].split(" +")[0]
        self.assertNotIn(bare, ks)
        self.assertEqual(self.feature(sign_word(self.m, "duri_abuamr", "12:19", "12:19:8", {"farsh:12:19:8": bare}))[0][0], "imala")
        # broken input: a text he does not read
        with self.assertRaises(ValueError):
            self.m.read("duri_abuamr", "12:19", {"farsh:12:19:8": bare + "َ"})

    def test_the_feature_needs_the_sign_on_its_letter(self):
        g = next(g for g in S.farsh_texts()["12:19:8"]["groups"] if "warsh" in g["readers"])
        self.assertEqual(check_feature(g["text"], g["feature"]), [])
        broken = copy.deepcopy(g["feature"])
        broken["at"] = 1   # (a letter with no imālah sign)
        self.assertTrue(check_feature(g["text"], broken))
        no_sign = g["text"].replace("۪", "َ")
        self.assertTrue(check_feature(no_sign, g["feature"]))


class PronounWaw(unittest.TestCase):
    """جاء and زاد with the pronoun wāw written without its alif (جَآءُو، جَآءُوكَ، زَادُوهُمۡ): Ḥamzah tilts these verbs whatever is
    attached to them (wafi 150-151), Ibn Dhakwān جاء wherever it comes and زاد with khulf after its first place (wafi 151),
    Khalaf al-ʿĀshir جاء (idah 141). Not فأجاءها, four letters (wafi 150), nor a present (يشاءون)."""

    def test_every_jaa_and_zad_with_the_waw_is_tilted(self):
        """The past verb with the pronoun wāw, and an object pronoun after it: none of them has the wāw's alif."""
        jaa, zad = spelt("[وف]?جاءو(?:ا|هم|كم|ها|ك)?"), spelt("[وف]?زادو(?:ا|هم|كم|ها|ك)?")
        self.assertEqual((len(jaa), sorted(zad)), (22, ["11:101:22", "72:6:10", "9:47:5"]))
        for slots, key in ((jaa, "imala_jaa_shaa"), (zad, "imala_zad")):
            for s in slots:
                for rawi in HAMZAH:
                    self.assertEqual(values(word(rawi, s), key), ["imala"], (rawi, s))

    def test_readings(self):
        for rawi in ("khalaf_an_hamzah", "khallad", "ibn_dhakwan", "ishaq", "idris"):
            w = word(rawi, "3:184:8")
            self.assertEqual(rule(w, "imala_jaa_shaa").chosen, "imala", rawi)
            self.assertEqual(letters(w.text)[0][-1], IMALA, rawi)          # the sign under the jīm
        for rawi in ("hafs", "hisham", "abul_harith", "warsh"):
            self.assertEqual(rule(word(rawi, "4:62:9"), "imala_jaa_shaa").chosen, "fath", rawi)
        self.assertEqual(rule(word("khalaf_an_hamzah", "72:6:10"), "imala_zad").chosen, "imala")
        self.assertEqual(sorted(values(word("ibn_dhakwan", "11:101:22"), "imala_zad")), ["fath", "imala"])
        self.assertEqual(rule(word("ishaq", "11:101:22"), "imala_zad").chosen, "fath")   # (idah 140)

    def test_same_shape_left_alone(self):
        for slot in ("19:23:1", "76:30:2", "16:31:11", "3:175:8"):      # فأجاءها, تشاءون, يشاءون, وخافون
            w = word("khalaf_an_hamzah", slot)
            self.assertFalse([r for r in w.rules if r.cat.startswith("imala")], slot)


class Riba(unittest.TestCase):
    """الربا, however it comes: Ḥamzah and al-Kisāʾī (wafi 145), al-Aṣḥāb with Khalaf al-ʿĀshir (budur 11, 57, 87), Warsh fatḥ
    only (wafi 148). The sign goes under the bāʾ, the letter before the alif written as a dagger on the rasm wāw (the print,
    p47, 2:275)."""
    SLOTS = spelt("[وفب]?ٱلربوا")

    def test_readings(self):
        """Every place, and it is a listed one."""
        self.assertEqual(len(self.SLOTS), 7)
        for slot in self.SLOTS:
            for rawi in ("khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ishaq", "idris"):
                self.assertEqual(rule(word(rawi, slot), "imala_listed").chosen, "imala", (rawi, slot))
            self.assertEqual(values(word("warsh", slot), "imala_listed"), ["fath"], slot)
            for rawi in ("hafs", "duri_abuamr", "ibn_dhakwan"):
                self.assertEqual(rule(word(rawi, slot), "imala_listed").chosen, "fath", (rawi, slot))

    def test_a_missing_place_is_caught(self):
        with planted({"statements/tags.yaml": lambda t: t["imala_listed"].remove("3:130:6")}) as m:
            left = [s for s in self.SLOTS if rule(word("khalaf_an_hamzah", s, m=m), "imala_listed") is None]
        self.assertEqual(left, ["3:130:6"])

    def test_the_sign_is_under_the_ba(self):
        cls = letters(word("khalaf_an_hamzah", "2:275:3").text)
        k = next(k for k, c in enumerate(cls) if c[0] == "ب")
        self.assertIn(IMALA, cls[k])
        self.assertNotIn(FATHA, cls[k])
        self.assertNotIn(IMALA, cls[k + 1])                       # not on the rasm wāw
        # a dagger on a letter that has its own fatḥah still marks that letter (26:61:2, the rāʾ)
        cls = letters(word("hafs", "26:61:2").text)
        self.assertTrue(DAGGER in cls[1] and FATHA in cls[1])
        self.assertEqual(tilted(word("khalaf_an_hamzah", "26:61:2").text), [1])

    def test_same_shape_left_alone(self):
        for slot in ("30:39:5", "30:39:10", "2:265:13", "23:50:8"):   # ليربوا, يربوا, بربوة, ربوة
            self.assertIsNone(rule(word("khalaf_an_hamzah", slot), "imala_listed"), slot)


class KhalafAshirListed(unittest.TestCase):
    """Khalaf al-ʿĀshir tilts what Ḥamzah tilts but for his own exceptions (idah 140-141): the past thulāthī verbs but
    رَانَ، شَاءَ، جَاءَ, القهار, البوار, ضعافا. Listed places that gave him no value fell to fatḥ: تقاة 3:28 (budur 62),
    كلاهما 17:23 (budur 186), ونأى 17:83 and 41:51 (budur 189, 286), تترى 23:44 (budur 219), وأحيا 53:44 (budur 309);
    al-Aṣḥāb are Ḥamzah, al-Kisāʾī and Khalaf (budur 11). His print tilts each."""
    SIX = ("3:28:21", "17:23:15", "17:83:6", "23:44:4", "41:51:6", "53:44:4")
    SURAHS = (3, 4, 6, 14, 17, 23, 41, 53)
    OWN = ("14:28:12", "14:48:10", "4:9:8")                # البوار, القهار, ضعافا (idah 140)
    FARSH = ("6:61:13", "6:71:19")                         # توفاه, استهواه: Ḥamzah alone reads the alif (budur 105)

    @staticmethod
    def tilted(w) -> bool:
        return any(r.cat.startswith("imala") and r.chosen not in ("fath", None) for r in w.rules)

    def unexplained(self, pairs) -> list[str]:
        """(slot, Ḥamzah's word, Khalaf al-ʿĀshir's word) that one tilts and the other not, less his stated exceptions."""
        out = []
        for slot, a, b in pairs:
            if self.tilted(a) == self.tilted(b):
                continue
            cats = {r.cat for r in a.rules}
            if self.tilted(a) and (cats & {"imala_zad", "imala_fiil"} or slot in self.OWN + self.FARSH):
                continue
            out.append(slot)
        return out

    def pairs(self, rawi="ishaq"):
        for su in self.SURAHS:
            a = words("khalaf_an_hamzah", str(su), stop=False)
            for slot, w in words(rawi, str(su), stop=False).items():
                if slot in a:
                    yield slot, a[slot], w

    def test_only_his_exceptions_differ(self):
        for rawi in ("ishaq", "idris"):
            self.assertEqual(self.unexplained(self.pairs(rawi)), [], rawi)

    def test_the_six(self):
        for slot in self.SIX:
            for rawi in ("ishaq", "idris"):
                want = "imala_both" if slot in ("17:83:6", "41:51:6") else "imala"   # (ونأى: the nūn too, budur 189, 286)
                self.assertEqual(rule(word(rawi, slot, stop=False), "imala_listed").chosen, want, (rawi, slot))

    def test_a_place_left_at_fath_is_caught(self):
        a = word("khalaf_an_hamzah", "23:44:4", stop=False)
        broken = word("hafs", "23:44:4", stop=False)          # the fatḥ ishaq read before
        self.assertEqual(self.unexplained([("23:44:4", a, broken)]), ["23:44:4"])
        self.assertEqual(self.unexplained([("4:9:8", word("khalaf_an_hamzah", "4:9:8"), word("hafs", "4:9:8"))]), [])


class NaaWithTwoLetters(unittest.TestCase):
    """ونأى 17:83, 41:51 (wafi 147; budur 189, 286): Khalaf ʿan Ḥamzah, al-Kisāʾī and Khalaf al-ʿĀshir tilt the nūn and the
    hamzah at both places; Khallād the hamzah only at both; Shuʿbah the hamzah only, at 17:83 alone; Warsh's taqlīl the
    hamzah only; al-Sūsī fatḥ (the Shāṭibiyyah's khulf is not read). The prints of Ḥamzah, al-Kisāʾī and Khalaf al-ʿĀshir
    mark both letters (p290, p482). (Both need a letter with a fatḥah before the hamzah: engine/tests/refusals.rs.)"""
    NUN, HAMZAH = 1, 2

    def test_who_tilts_what(self):
        both, hamzah = [self.NUN, self.HAMZAH], [self.HAMZAH]
        for slot in ("17:83:6", "41:51:6"):
            for rawi in ("khalaf_an_hamzah", "abul_harith", "duri_kisai", "ishaq", "idris"):
                self.assertEqual(tilted(word(rawi, slot, stop=False).text), both, (rawi, slot))
            self.assertEqual(tilted(word("khallad", slot, stop=False).text), hamzah, slot)
            self.assertEqual(tilted(word("susi", slot, stop=False).text), [], slot)
            self.assertEqual(sorted(values(word("warsh", slot, stop=False), "imala_listed")), ["fath", "taqlil"])
            taqlil = word("warsh", slot, stop=False, **{f"imala_listed@{slot}": "taqlil"})
            self.assertEqual(tilted(taqlil.text), hamzah, slot)
        self.assertEqual(tilted(word("shuba", "17:83:6", stop=False).text), [self.HAMZAH])
        self.assertEqual(tilted(word("shuba", "41:51:6", stop=False).text), [])


class NeverTiltedBehindLam(unittest.TestCase):
    """The five words never tilted (wafi 142-143) behind the lām of emphasis: لعلى 22:67, 34:24, 68:4 and لإلى 3:158, 37:68 are
    no imālah site for anyone."""
    # breaks if the lexicon's never_mumal takes a wāw or fāʾ only before the five words (the lām not stripped); and not a word
    # ending in a yāʾ, 12:46:17 (engine/tests/patterns.rs)
    PLACES = ("22:67:15", "34:24:12", "68:4:2", "3:158:5", "37:68:4")

    def test_no_site(self):
        for s in self.PLACES:
            for r in TILTERS + ("warsh",):
                w = word_of(r, s)
                self.assertEqual(imala_rules(w), [], (r, s))
                self.assertEqual(w.text, word_of("hafs", s).text, (r, s))


class Mardat(unittest.TestCase):
    """مرضات (2:207, 2:265, 4:114, 66:1) and مرضاتي (60:1): al-Kisāʾī's two ruwāt alone tilt it (wafi 144-145; budur 86), Warsh
    fatḥ only (wafi 148; budur 49)."""
    # breaks if the listed entry for al-Kisāʾī's two ruwāt (data/statements/imala.yaml) or a slot of tags.yaml
    # imala_listed is taken out, or 60:1:32 out of Warsh's fatḥ entry
    PLACES = ("2:207:7", "2:265:6", "4:114:21", "60:1:32", "66:1:10")

    def test_kisai_alone(self):
        for s in self.PLACES:
            for r in KISAI:
                self.assertEqual(list(rule(word_of(r, s), "imala_listed").wujuh), ["imala"], (r, s))
                self.assertNotEqual(word_of(r, s).text, word_of("hafs", s).text, (r, s))
            for r in ("hafs", "khallad", "khalaf_an_hamzah", "susi", "ishaq"):
                self.assertEqual(word_of(r, s).text, word_of("hafs", s).text, (r, s))
            self.assertEqual(list(rule(word_of("warsh", s), "imala_listed").wujuh), ["fath"], s)


class KisaiAloneOverADetector(unittest.TestCase):
    """wafi 144-145: قد هدان 6:80, آتاني 19:30 and 27:36, الرؤيا with the article are al-Kisāʾī's alone; a detector
    (imala_ya, imala_alif_tanith) marks them, so the place statement must name Ḥamzah's ruwāt; Khalaf al-ʿĀshir reads as
    his aṣl but الرؤيا with the article (idah 139-142); Warsh fatḥ and taqlīl (wafi 148)."""
    # breaks if the two place entries naming Ḥamzah's ruwāt (and Khalaf al-ʿĀshir's) at these slots leave imala.yaml:
    # the detector's case then gives them imala
    WANT = {"6:80:8": "fath", "19:30:5": "fath", "27:36:8": "fath", "12:43:23": "imala", "37:105:3": "imala",
            "48:27:5": "imala"}   # (Khalaf al-ʿĀshir's)

    def wujuh(self, r, s):
        rs = imala_rules(word_of(r, s))
        self.assertEqual(len(rs), 1, (r, s))
        return list(rs[0].wujuh)

    def test_wasl(self):
        for s, khalaf in self.WANT.items():
            for r in ("khalaf_an_hamzah", "khallad"):
                self.assertEqual(self.wujuh(r, s), ["fath"], (r, s))
            for r in ("ishaq", "idris"):
                self.assertEqual(self.wujuh(r, s), [khalaf], (r, s))
            for r in KISAI:
                self.assertEqual(self.wujuh(r, s), ["imala"], (r, s))
            self.assertEqual(self.wujuh("warsh", s), ["fath", "taqlil"], s)

    def test_stop_before_a_sakin(self):
        # 17:60:10 is read in waṣl before a sākin (fatḥ for all); stopped on, Ḥamzah's ruwāt keep fatḥ
        for r, tilted in (("khallad", False), ("khalaf_an_hamzah", False), ("ishaq", True), ("duri_kisai", True)):
            self.assertEqual("ٜ" in stopped(r, "17:60:10").text, tilted, r)


class Mishkat(unittest.TestCase):
    """24:35:7: al-Dūrī ʿan al-Kisāʾī alone tilts it (wafi 145; budur 225), Warsh fatḥ only (wafi 148; budur 49, 225)."""
    # breaks if the 24:35:7 entry leaves imala.yaml or the slot leaves tags.yaml imala_listed (no site at all)

    def test_duri_alone(self):
        s = "24:35:7"
        self.assertEqual(list(rule(word_of("duri_kisai", s), "imala_listed").wujuh), ["imala"])
        self.assertNotEqual(word_of("duri_kisai", s).text, word_of("hafs", s).text)
        for r in ("abul_harith", "warsh", "khalaf_an_hamzah", "khallad", "ishaq", "idris", "hafs"):
            self.assertEqual(list(rule(word_of(r, s), "imala_listed").wujuh), ["fath"], r)
            self.assertEqual(word_of(r, s).text, word_of("hafs", s).text, r)


class TwoRaas(unittest.TestCase):
    """The alif between two rāʾs, the second final and maksūr, also with a kasr tanwīn (wafi 153; idah 141-142; budur 173, 218,
    219, 334): imālah for Abū ʿAmr, al-Kisāʾī and Khalaf al-ʿĀshir, taqlīl for Warsh and Ḥamzah."""
    # breaks if a place of that shape is missing from the two-rāʾ entry (the tanwīn forms: 14:26, 23:13, 23:50, 77:21)
    WANT = {"duri_abuamr": "imala", "susi": "imala", "abul_harith": "imala", "duri_kisai": "imala", "ishaq": "imala",
            "idris": "imala", "warsh": "taqlil", "khalaf_an_hamzah": "taqlil", "khallad": "taqlil", "hafs": "fath",
            "qalun": "fath", "shuba": "fath"}

    def _entry(self):
        from mushaf_model.statements import read_dir
        e = [st for st in read_dir()[0] if st["rule"] == "table:imala" and "40:39:11" in ((st.get("where") or {}).get("place") or [])]
        self.assertEqual(len(e), 1)
        return set(e[0]["where"]["place"])

    def test_every_word_of_the_shape_is_a_place(self):
        from mushaf_model import sources
        shape = re.compile("رَ(?:ا|ٰ)ر[ٍِٖ]")   # (an alif between two rāʾs, the second with kasrah or kasr tanwīn)
        found = {s for s, w in sources.words().items() if shape.search(re.sub("[ۖ-ۭ]", "", w))}
        self.assertGreaterEqual(len(found), 9)
        self.assertLessEqual(found, self._entry())

    def test_values(self):
        for s in ("14:26:13", "23:13:5", "23:50:10", "77:21:3", "40:39:11"):
            for r, v in self.WANT.items():
                self.assertEqual(rule(word_of(r, s), "imala_ra").chosen, v, (r, s))

    def test_marfu_untouched(self):
        # breaks if the shape is taken without the kasrah: بئس القرار has ḍamm (wafi 153)
        for s in ("14:29:4", "38:60:11"):
            self.assertEqual(imala_rules(word_of("duri_kisai", s)), [], s)


class ListedImala(unittest.TestCase):
    """A listed entry that tilts the word for any rāwī (wafi 153-157) applies at the places its pins keep, whether or not a
    detector reaches them."""

    def test_ibn_dhakwan_mihrab_imran(self):
        # wafi 155: imālah only in the majrūr المحراب (3:39); wafi 154-155: fatḥ and imālah in the manṣūb (3:37) and in عمران
        self.assertEqual(sorted(rule(word_of("ibn_dhakwan", "3:39:7"), "imala_listed").wujuh), ["imala"])
        for s in ("3:37:14", "3:33:9", "3:35:4"):
            self.assertEqual(sorted(rule(word_of("ibn_dhakwan", s), "imala_listed").wujuh), ["fath", "imala"], s)
        self.assertEqual(word_of("ibn_dhakwan", "3:39:7").text, "ٱلۡمِحۡرٜابِ")

    def test_ibn_dhakwan_ten_words(self):
        """The ten words of wafi 154-155 are read both ways; which way is first is the ruling of 2026-12-26: imālah at four,
        fatḥ at six (rawd 341, 366, 486-487)."""
        first = {**dict.fromkeys(("2:259:45", "3:37:14", "38:21:7", "62:5:9"), "imala"),
                 **dict.fromkeys(("3:33:9", "3:35:4", "24:33:46", "55:27:6", "55:78:6", "66:12:3"), "fath")}
        for s, way in first.items():
            got = [r for r in word_of("ibn_dhakwan", s).rules if r.table == "imala" or r.cat == "imala_listed"]
            self.assertEqual([(sorted(r.wujuh), r.chosen) for r in got], [(["fath", "imala"], way)], s)

    def test_duri_kisai_ansari_and_its_context(self):
        # wafi 154: al-Dūrī ʿan al-Kisāʾī's أنصاري in Āl ʿImrān; the phrase's إلى is context (no imālah rule there)
        self.assertEqual(word_of("duri_kisai", "3:52:8").text, "أَنصٜارِيٓ")
        self.assertIsNone(rule(word_of("duri_kisai", "3:52:9"), "imala_listed"))

    def test_pins_keep_misanchors_out(self):
        # idah 140, wafi 152-153: Ḥamzah's taqlīl of القهار is the majrūr's; wafi 156: al-Sūsī's khulf is ترى's, not الملائكة's
        self.assertEqual(word_of("khallad", "12:39:9").text, word_of("hafs", "12:39:9").text)
        self.assertIsNone(rule(word_of("khallad", "12:39:9"), "imala_listed"))
        self.assertIsNone(rule(word_of("susi", "39:75:2"), "imala_listed"))
        self.assertIsNone(rule(word_of("duri_kisai", "42:51:18"), "imala_listed"))

    def test_the_qahhar_entry_has_its_three_places(self):
        """idah 140, wafi 153: Ḥamzah's taqlīl of القهار, the majrūr: the entry's places exactly 14:48:10, 40:16:15 and 14:28:12
        and the rule on each of them."""
        from mushaf_model.statements import read_dir
        e = [st for st in read_dir()[0] if st["rule"] == "table:imala" and "40:16:15" in ((st.get("where") or {}).get("place") or [])]
        self.assertEqual(len(e), 1)
        self.assertEqual(set(e[0]["where"]["place"]), {"14:28:12", "14:48:10", "40:16:15"})
        for s in ("14:28:12", "14:48:10", "40:16:15"):   # (read under its own key there, imala_ra)
            self.assertTrue([r for r in word_of("khallad", s).rules if r.table == "imala"], s)

    def test_admission_names_any_rawi(self):
        """An entry no detector reaches becomes an occurrence whatever rāwī it names: four places carry the
        listed imālah for a rāwī the entry names."""
        for r, s in (("ibn_dhakwan", "3:37:14"), ("ibn_dhakwan", "3:33:9"), ("duri_kisai", "3:52:8"), ("duri_kisai", "23:44:4")):
            self.assertIsNotNone(rule(word_of(r, s), "imala_listed"), (r, s))


class JaaWithPronoun(unittest.TestCase):
    """جاء with an attached pronoun before a hamzat waṣl (36:13:7) is the verb's imālah, not the alif before a sākin: Ḥamzah's
    two and Ibn Dhakwān tilt it (wafi 150-151), as at 7:4:5 and 27:8:2."""

    def test_tilted(self):
        s = "36:13:7"
        for r in ("khalaf_an_hamzah", "khallad", "ibn_dhakwan"):
            self.assertEqual(rule(word_of(r, s), "imala_jaa_shaa").chosen, "imala", r)
            self.assertIsNone(rule(word_of(r, s), "imala_wasl_sakin"), r)
            self.assertNotEqual(word_of(r, s).text, word_of("hafs", s).text, r)
        self.assertEqual(word_of("hafs", s).text, word_of("qalun", s).text)

    def test_broken_input(self):
        # a word that ends in its own alif before a hamzat waṣl is the alif before a sākin
        w = word_of("khallad", "2:53:3")
        self.assertEqual(rule(w, "imala_wasl_sakin").chosen, "fath")
        self.assertEqual([r.cat for r in w.rules if r.cat.startswith("imala")], ["imala_wasl_sakin"])


class DuriKisaiList(unittest.TestCase):
    """al-Dūrī ʿan al-Kisāʾī's words of wafi 154: al-bāriʾ 59:24:4 (as bāriʾikum 2:54); ādhāninā 41:5:9 tilts the alif after
    the dhāl (as ādhānihim 2:19:12), not the pronoun's."""

    def test_al_bari(self):
        for s in ("59:24:4", "2:54:13", "2:54:20"):
            self.assertEqual(rule(word_of("duri_kisai", s), "imala_duri_kisai").chosen, "imala", s)
        self.assertNotEqual(word_of("duri_kisai", "59:24:4").text, word_of("hafs", "59:24:4").text)
        # the check bites: al-Sūsī does not tilt it
        self.assertEqual(word_of("susi", "59:24:4").text, word_of("hafs", "59:24:4").text)

    def test_adhanina_the_alif_after_the_dhal(self):
        from mushaf_model.text import IMALA, letters
        for s in ("41:5:9", "2:19:12"):
            cls = letters(word_of("duri_kisai", s).text)
            marked = [c[0] for c in cls if IMALA in c]
            self.assertEqual(marked, ["ذ"], s)
        cls = letters(word_of("hafs", "41:5:9").text)
        # broken input: a rule of the word's last alif marks the nūn of -nā
        last = [k for k in range(len(cls) - 1) if cls[k + 1] == "ا"][-1]
        self.assertEqual(cls[last][0], "ن")


class ImalaOfRa(unittest.TestCase):
    """The alif of الر and المر (wafi 284, idah 143-144); أدرى (wafi 285); no imālah in تَارِكُۢ 11:12, whose kāf with its tanwīn is
    no pronoun."""
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def text(self, rawi, ref, slot, choice=None):
        return next(w.text for w in self.m.read(rawi, ref, stop=False, choice=choice) if w.slot == slot)

    def kfgqpc(self, rawi, ref, slot, choice=None):
        """The word as read (under `choice`: the wujūh KFGQPC's print reads) is KFGQPC's printed word (vowel-aware key)."""
        t = self.text(rawi, ref, slot, choice)
        self.assertTrue(same_as_kfgqpc(t, rawi, slot), (rawi, slot, t, kfgqpc_word(rawi, slot)))

    def test_fawatih_ra(self):
        """wafi 284: the alif of الر / المر tilted for Abū ʿAmr, Ibn ʿĀmir, Shuʿbah, Ḥamzah, al-Kisāʾī; Warsh bayna bayna; idah 143-144:
        Yaʿqūb and Abū Jaʿfar open; Khalaf his aṣl."""
        for r in ("duri_abuamr", "shuba", "hisham", "khallad", "warsh", "ishaq"):
            self.assertIn(LOW_DOT, self.text(r, "10:1", "10:1:1"), r)
        for r in ("qalun", "bazzi", "hafs", "ibn_wardan", "ruways"):
            self.assertNotIn(LOW_DOT, self.text(r, "11:1", "11:1:1"), r)

    def test_adra(self):
        """wafi 285: أدرى «حيث ورد وكيف نزل» for Abū ʿAmr, Ibn Dhakwān (khulf), Shuʿbah, Ḥamzah, al-Kisāʾī (KFGQPC's Shuʿbah prints it)."""
        self.assertIn(LOW_DOT, self.text("shuba", "10:16", "10:16:9"))
        self.assertNotIn(LOW_DOT, self.text("hafs", "10:16", "10:16:9"))
        self.assertNotIn(LOW_DOT, self.text("ibn_dhakwan", "10:16", "10:16:9"))  # his first wajh, fatḥ
        self.assertIn(LOW_DOT, self.text("ibn_dhakwan", "10:16", "10:16:9", {"imala_adra": "imala"}))

    def test_tarik_not_imala(self):
        """تَارِكُۢ 11:12: the kāf with its tanwīn is not a pronoun after the rāʾ (KFGQPC's Warsh, al-Dūrī)."""
        self.assertNotIn(LOW_DOT, self.text("duri_abuamr", "11:12", "11:12:2"))
        for r in ("duri_abuamr", "warsh"):
            self.kfgqpc(r, "11:12", "11:12:2")


class RaaBeforeVowelOrSakin(unittest.TestCase):
    """رأى before a moving letter and before a sākin (wafi 259-260)."""
    DOT = "ٜ"

    def test_raa(self):
        """wafi 259-260: رأى before a moving letter / a sākin."""
        self.assertNotIn(self.DOT, nfd_text("qalun", "6:76:5"))
        self.assertEqual([r.chosen for r in rules_at("susi", "6:76:5") if r.cat == "imala_raa"], ["imala_hamza"])
        self.assertEqual([r.chosen for r in rules_at("khalaf_an_hamzah", "6:76:5") if r.cat == "imala_raa"], ["imala_both"])
        self.assertEqual(nfd_text("khalaf_an_hamzah", "6:77:2"), nfd("رٜءَا"))


class YaBeforePronoun(unittest.TestCase):
    """The alif of dhawāt al-yāʾ with a pronoun after it (wafi 140)."""
    DOT = "ٜ"

    def test_ya_before_pronoun(self):
        """wafi 140: the alif of dhawāt al-yāʾ with a pronoun after it (هَدَىٰكُمۡ 2:185); a pronoun on a non-yāʾ word is no site."""
        self.assertIn(self.DOT, nfd_text("khallad", "2:185:42"))
        self.assertNotIn(self.DOT, nfd_text("hafs", "2:185:42"))


class RuyaAndMizjah(unittest.TestCase):
    """Abū ʿAmr's taqlīl in رؤيا (wafi 149-150, budur 160-167); مزجاة (budur 167)."""

    def test_abu_amr_taqlil_in_ruya(self):  # wafi 149-150, budur 160-167
        for r in ("duri_abuamr", "susi"):
            self.assertIn("taqlil", sum((v for k, v in wujuh_by_cat(joined_word(r, "12:5:5")).items() if k.startswith("imala")), []))
        self.assertEqual(wujuh_by_cat(joined_word("warsh", "12:5:5"))["imala_listed"], ["fath", "taqlil"])
        # (al-Sūsī's 12:5:5 against KFGQPC is in data/kfgqpc_explained.yaml)
        as_kfgqpc(self, "duri_abuamr", "12:5:5")

    def test_mizjah(self):  # budur 167
        self.assertEqual(wujuh_by_cat(joined_word("warsh", "12:88:12"))["imala_listed"], ["fath", "taqlil"])
        self.assertEqual(wujuh_by_cat(joined_word("khallad", "12:88:12"))["imala_listed"], ["imala"])
        self.assertEqual(wujuh_by_cat(joined_word("qalun", "12:88:12")).get("imala_listed", ["fath"]), ["fath"])


if __name__ == "__main__":
    unittest.main()
