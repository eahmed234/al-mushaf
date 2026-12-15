"""Words the Ḥamzah print reads with imālah or sakt that the patterns missed:

- جاء and زاد with the pronoun wāw written without its alif (جَآءُو، جَآءُوكَ، زَادُوهُمۡ): Ḥamzah tilts these verbs whatever
  is attached to them (wafi 150-151), Ibn Dhakwān جاء wherever it comes and زاد with khulf after its first place (wafi 151),
  Khalaf al-ʿĀshir جاء (idah 141). Not فأجاءها, four letters (wafi 150), nor a present (يشاءون).
- الربا, however it comes: Ḥamzah and al-Kisāʾī (wafi 145), al-Aṣḥāb with Khalaf al-ʿĀshir (budur 11, 57, 87), Warsh fatḥ
  only (wafi 148). The sign goes under the bāʾ, the letter before the alif written as a dagger on the rasm wāw (the print,
  p47, 2:275).
- شيء after a one-letter prefix (بِشَيۡءٍ، لَشَيۡءٌ، وَشَيۡءٍ): Khalaf's sakt on the word شيء in every case (wafi 105-106;
  budur 38); the print marks it (p24, 2:155).
- لۡـَٔيۡكَةِ (26:176, 38:13), read with the article by the Kūfiyyūn and Abū ʿAmr (wafi 332; budur 232-233), "Ḥamzah on his
  aṣl in waṣl and waqf": the article's sakt in waṣl, and at a stop the taḥqīq beside the naql; the print marks the sakt
  (p374, p453).

Each class has a broken input it must catch: the old pattern, a list missing a place, a word of the same shape that
must stay as it is.
"""
import re
import unittest

from mushaf_model import patterns, sources
from mushaf_model import waqf as Q
from mushaf_model.base import base
from mushaf_model.base_tags import places
from mushaf_model.text import DAGGER, FATHA, IMALA, SMALL_WAW, SMALL_YEH, letters

from tests.test_listed_entries import rule, word


def skel(w: str) -> str:
    return "".join(c[0] for c in letters(w) if c[0] not in (SMALL_WAW, SMALL_YEH))


def untagged(rx_by_cat: dict[str, str], verb: str) -> list[str]:
    """Spine slots of the past `verb` with the pronoun wāw (and an object pronoun) that `rx_by_cat` does not find."""
    rxs = [re.compile(p) for p in rx_by_cat.values()]
    return [s for s, w in sources.words().items()
            if re.fullmatch(f"[وف]?{verb}و(?:ا|هم|كم|ها|ك)?", skel(w)) and not any(r.match(skel(w)) for r in rxs)]


def riba_slots() -> list[str]:
    return [s for s, w in sources.words().items() if re.fullmatch("[وفب]?ٱلربوا", skel(w))]


class PronounWaw(unittest.TestCase):
    def patterns(self) -> dict[str, str]:
        return {c: r.pattern for c, r in patterns.word_imala() if c in ("imala_jaa_shaa", "imala_zad")}

    def test_every_jaa_and_zad_with_the_wau_is_found(self):
        self.assertEqual(untagged(self.patterns(), "جاء"), [])
        self.assertEqual(untagged(self.patterns(), "زاد"), [])

    def test_the_old_pattern_is_caught(self):
        broken = {c: p.replace("(?:وا?|ت|تا)", "(?:وا|ت|تا)") for c, p in self.patterns().items()}
        self.assertEqual(len(untagged(broken, "جاء")), 22)
        self.assertEqual(sorted(untagged(broken, "زاد")), ["11:101:22", "72:6:10", "9:47:5"])

    def test_readings(self):
        for rawi in ("khalaf_an_hamzah", "khallad", "ibn_dhakwan", "ishaq", "idris"):
            w = word(rawi, "3:184:8")
            self.assertEqual(rule(w, "imala_jaa_shaa").chosen, "imala", rawi)
            self.assertEqual(letters(w.text)[0][-1], IMALA, rawi)          # the sign under the jīm
        for rawi in ("hafs", "hisham", "abul_harith", "warsh"):
            self.assertEqual(rule(word(rawi, "4:62:9"), "imala_jaa_shaa").chosen, "fath", rawi)
        self.assertEqual(rule(word("khalaf_an_hamzah", "72:6:10"), "imala_zad").chosen, "imala")
        self.assertEqual(sorted(rule(word("ibn_dhakwan", "11:101:22"), "imala_zad").wujuh), ["fath", "imala"])
        self.assertEqual(rule(word("ishaq", "11:101:22"), "imala_zad").chosen, "fath")   # (idah 140)

    def test_same_shape_left_alone(self):
        for slot in ("19:23:1", "76:30:2", "16:31:11", "3:175:8"):      # فأجاءها, تشاءون, يشاءون, وخافون
            w = word("khalaf_an_hamzah", slot)
            self.assertFalse([r for r in w.rules if r.cat.startswith("imala")], slot)


class Riba(unittest.TestCase):
    def test_every_place_is_listed(self):
        slots = riba_slots()
        self.assertEqual(len(slots), 7)
        self.assertEqual([s for s in slots if s not in places("imala_listed")], [])

    def test_a_missing_place_is_caught(self):
        broken = places("imala_listed") - {"3:130:6"}
        self.assertEqual([s for s in riba_slots() if s not in broken], ["3:130:6"])

    def test_readings(self):
        for slot in riba_slots():
            for rawi in ("khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ishaq", "idris"):
                self.assertEqual(rule(word(rawi, slot), "imala_listed").chosen, "imala", (rawi, slot))
            self.assertEqual(rule(word("warsh", slot), "imala_listed").wujuh.keys(), {"fath"}, slot)
            for rawi in ("hafs", "duri_abuamr", "ibn_dhakwan"):
                self.assertEqual(rule(word(rawi, slot), "imala_listed").chosen, "fath", (rawi, slot))

    def test_the_sign_is_under_the_ba(self):
        cls = letters(word("khalaf_an_hamzah", "2:275:3").text)
        k = next(k for k, c in enumerate(cls) if c[0] == "ب")
        self.assertIn(IMALA, cls[k])
        self.assertNotIn(FATHA, cls[k])
        self.assertNotIn(IMALA, cls[k + 1])                       # not on the rasm wāw
        # a dagger on a letter that has its own fatḥah still marks that letter (the broken case of the rule)
        cls = letters("ٱلۡكِتَٰبَ")
        self.assertIn(DAGGER, cls[3])
        self.assertIn(IMALA, patterns.imala_mark("imala_listed", list(cls))[3])
        self.assertNotIn(IMALA, patterns.imala_mark("imala_listed", list(cls))[2])

    def test_same_shape_left_alone(self):
        for slot in ("30:39:5", "30:39:10", "2:265:13", "23:50:8"):   # ليربوا, يربوا, بربوة, ربوة
            self.assertIsNone(rule(word("khalaf_an_hamzah", slot), "imala_listed"), slot)


class ShayWithPrefix(unittest.TestCase):
    PREFIXED = ("2:155:2", "11:72:11", "16:40:3", "34:16:13", "38:6:11", "40:20:10")

    def test_khalaf_sakt(self):
        for slot in self.PREFIXED + ("2:20:24",):
            self.assertEqual(rule(word("khalaf_an_hamzah", slot), "sakt_al").chosen, "sakt", slot)
            self.assertEqual(sorted(rule(word("khallad", slot), "sakt_al").wujuh), ["none", "sakt"], slot)
            self.assertEqual(rule(word("hafs", slot), "sakt_al").chosen, "none", slot)

    def test_same_shape_left_alone(self):
        # a prefix before a shīn with no sākin yāʾ and hamzah after it
        for slot in ("16:7:9", "2:249:25", "27:7:13"):                # بِشِقِّ, فَشَرِبُواْ, بِشِهَابٖ
            self.assertIsNone(rule(word("khalaf_an_hamzah", slot), "sakt_al"), slot)


class AykaWithArticle(unittest.TestCase):
    def test_sakt_in_wasl(self):
        for slot in ("26:176:3", "38:13:5"):
            self.assertEqual(rule(word("khalaf_an_hamzah", slot), "sakt_al").chosen, "sakt", slot)
            self.assertEqual(sorted(rule(word("khallad", slot), "sakt_al").wujuh), ["none", "sakt"], slot)
            self.assertIsNone(rule(word("warsh", slot), "sakt_al"), slot)    # ليكة (wafi 332)

    def test_stop_hamzah_after_the_article(self):
        hz = Q.spots(base("26:176:3"), "all")
        self.assertEqual([(h.position, h.zaid) for h in hz], [("mid", True)])

    def test_same_shape_left_alone(self):
        # a word-initial sākin lām with no hamzah after it (the lām of the imperative after ثُمَّ)
        for slot in ("22:15:16", "22:29:2"):
            w = word("khalaf_an_hamzah", slot)
            self.assertFalse([r for r in w.rules if r.cat in ("sakt_al", "naql")], slot)
            self.assertFalse([h for h in Q.spots(base(slot), "all") if h.zaid], slot)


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
        from tests.test_listed_entries import m
        for su in self.SURAHS:
            a = {w.slot: w for w in m().read("khalaf_an_hamzah", str(su), stop=False)}
            for w in m().read(rawi, str(su), stop=False):
                if w.slot in a:
                    yield w.slot, a[w.slot], w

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


def tilted(text: str) -> list[int]:
    """The clusters of a word that carry the imālah sign."""
    return [k for k, c in enumerate(letters(text)) if IMALA in c]


class NaaWithTwoLetters(unittest.TestCase):
    """ونأى 17:83, 41:51 (wafi 147; budur 189, 286): Khalaf ʿan Ḥamzah, al-Kisāʾī and Khalaf al-ʿĀshir tilt the nūn and the
    hamzah at both places; Khallād the hamzah only at both; Shuʿbah the hamzah only, at 17:83 alone; Warsh's taqlīl the
    hamzah only; al-Sūsī fatḥ (the Shāṭibiyyah's khulf is not read). The prints of Ḥamzah, al-Kisāʾī and Khalaf al-ʿĀshir
    mark both letters (p290, p482)."""
    NUN, HAMZAH = 1, 2

    def test_who_tilts_what(self):
        both, hamzah = [self.NUN, self.HAMZAH], [self.HAMZAH]
        for slot in ("17:83:6", "41:51:6"):
            for rawi in ("khalaf_an_hamzah", "abul_harith", "duri_kisai", "ishaq", "idris"):
                self.assertEqual(tilted(word(rawi, slot, stop=False).text), both, (rawi, slot))
            self.assertEqual(tilted(word("khallad", slot, stop=False).text), hamzah, slot)
            self.assertEqual(tilted(word("susi", slot, stop=False).text), [], slot)
            self.assertEqual(sorted(rule(word("warsh", slot, stop=False), "imala_listed").wujuh), ["fath", "taqlil"])
            self.assertEqual(tilted(word("warsh", slot, {f"imala_listed@{slot}": "taqlil"}, stop=False).text), hamzah, slot)
        self.assertEqual(tilted(word("shuba", "17:83:6", stop=False).text), [self.HAMZAH])
        self.assertEqual(tilted(word("shuba", "41:51:6", stop=False).text), [])

    def test_one_letter_is_caught(self):
        # the old entry's one value (the hamzah only) for a reader of both letters: Khallād's word stands in for it
        old = word("khallad", "17:83:6", stop=False).text
        self.assertNotEqual(tilted(old), [self.NUN, self.HAMZAH])

    def test_both_needs_a_fatha_before(self):
        from mushaf_model.imala import act_imala
        from mushaf_model.rules import Site, Unsupported

        class Ctx:   # the hamzah first in the word: no letter with a fatḥah before it
            i = 0
            word = list(base("17:83:6"))[2:]
        with self.assertRaises(Unsupported):
            act_imala(Ctx, Site("imala_listed", 0), "imala_both")


class ListedAtAStop(unittest.TestCase):
    """A listed word keeps its imālah when stopped on: the stop's sukūn does not take away what is tilted in waṣl (wafi 155),
    every reader stops on his own aṣl (wafi 155-157), and the ruʾūs al-āy وأحيا, عقباها are listed tilted (budur 309,
    344). Before, the listed entry had no case at a stop: 22 (rāwī, place) pairs at 7 āyah-end places lost the sign."""
    LOST = {"53:44:4": ("warsh", "duri_abuamr", "susi", "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai",
                        "ishaq", "idris"),
            "91:15:3": ("duri_abuamr", "susi", "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ishaq", "idris"),
            "26:130:4": ("duri_kisai",), "38:21:7": ("ibn_dhakwan",), "55:27:6": ("ibn_dhakwan",),
            "55:78:6": ("ibn_dhakwan",), "88:5:4": ("hisham",)}

    @staticmethod
    def lost(wasl: str, stop: str) -> bool:
        return bool(tilted(wasl)) and not tilted(stop)

    def test_kept_at_a_stop(self):
        for slot, ruwat in self.LOST.items():
            for rawi in ruwat:
                choice = {f"imala_listed@{slot}": "taqlil"} if rawi == "warsh" else None
                a, b = word(rawi, slot, choice, stop=False), word(rawi, slot, choice, stop=True)
                self.assertTrue(tilted(a.text), (rawi, slot))
                self.assertFalse(self.lost(a.text, b.text), (rawi, slot))

    def test_at_the_surah_end(self):
        from tests.test_listed_entries import m
        for rawi in ("khalaf_an_hamzah", "abul_harith", "ishaq"):
            end = next(w for w in m().read(rawi, "91") if w.slot == "91:15:3")
            self.assertTrue(tilted(end.text), rawi)

    def test_a_lost_sign_is_caught(self):
        # the untilted word at the stop (Ḥafṣ's, as the old gate read it) against the tilted one in waṣl
        self.assertTrue(self.lost(word("ishaq", "53:44:4", stop=False).text, word("hafs", "53:44:4", stop=True).text))


if __name__ == "__main__":
    unittest.main()
