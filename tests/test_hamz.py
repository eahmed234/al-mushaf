"""The hamzah: two in a word, two across words, the single hamzah (sākin and vowelled), its dropping and the naql. The
Arabic patterns below are Qurʾānic words as selectors. The stop on a hamzah: test_waqf_hamz."""
import re
import unicodedata
import unittest
from pathlib import Path

from checks.kfgqpc import key
from mushaf_core import yamlio
from mushaf_core.spine import words as spine_words
from mushaf_model import sources
from mushaf_model.api import Mushaf
from mushaf_model.text import DAGGER, TASHIL

from . import needs
from .shared import (ABU_JAFAR, KHALAF, YAQUB, assert_kfgqpc, cached_word, joined_word, kfgqpc_word, mushaf, nfd,
                     nfd_text, planted, rule, rule_wujuh, rules_at, same_as_kfgqpc, sorted_wujuh, stopped, value_at,
                     word, word_of, words, wujuh_by_cat)


TATWEEL, YA, WAW, ALIF = "ـ", "ي", "و", "ا"
PRINTED = {("bazzi", "7:81:1"): TATWEEL, ("bazzi", "13:5:5"): TATWEEL, ("bazzi", "13:5:8"): TATWEEL,
           ("bazzi", "27:60:21"): TATWEEL, ("bazzi", "37:52:2"): TATWEEL, ("warsh", "38:8:1"): TATWEEL,
           ("qalun", "38:8:1"): TATWEEL, ("ibn_wardan", "38:8:1"): TATWEEL, ("warsh", "54:25:1"): TATWEEL,
           ("warsh", "6:19:19"): YA, ("qalun", "28:5:10"): YA, ("warsh", "3:15:2"): WAW, ("bazzi", "3:15:2"): WAW,
           ("ibn_wardan", "36:19:4"): ALIF}


def seat(text: str) -> str:
    """The letter the first tas-hīl dot of a word stands on."""
    return next((c for c in reversed(text[:text.index(TASHIL)]) if c in (TATWEEL, YA, WAW, ALIF, "ى")), "")


SEATS = {YA: "ئيى", WAW: "ؤو"}   # the seat → the Ḥafṣ letters that are that letter of the rasm


def added(slot: str, text: str) -> bool:
    """The word's dot stands on a yāʾ or wāw that Ḥafṣ's word, so the rasm, does not have."""
    s = seat(text) if TASHIL in text else ""
    return s in SEATS and not any(c in sources.words()[slot] for c in SEATS[s])


WITH = [(r, s) for r in ("ibn_wardan", "ibn_jammaz") for s in ("43:19:8", "46:20:7", "68:14:1")] + \
       [("hisham", "46:20:7"), ("hisham", "68:14:1")]


def shape(text: str) -> tuple[bool, bool]:
    """(an alif between the two hamzahs, the second eased), from the word's first letters."""
    head = text[:7]
    return DAGGER in head[:3], TASHIL in head


WITHOUT = [("warsh", "43:19:8"), ("ruways", "46:20:7"), ("ruways", "68:14:1"), ("ibn_dhakwan", "68:14:1"), ("bazzi", "46:20:7")]


def _mid_stop(rawi, slot):
    """The word read with a stop on it inside its āyah, and the choices there."""
    return stopped(rawi, slot), mushaf().choices(rawi, f"{slot.rpartition(':')[0]}:1-{slot}", stop=True)


def differ(listed_places, scanned):
    """(left out of the list, in the list but not found): empty both when the list is the scan."""
    return sorted(scanned - listed_places), sorted(listed_places - scanned)


ROOT = Path(__file__).resolve().parent.parent


def statements(name):
    return yamlio.safe_load((ROOT / "data/statements" / f"{name}.yaml").read_text(encoding="utf-8"))


def listed(name, **values):
    """The places of the listed statements of `name` whose values include `values` (rāwī → list)."""
    out = set()
    for s in statements(name):
        v = s.get("values") or {}
        if s.get("kind") == "listed" and all(v.get(r) == want for r, want in values.items()):
            out |= set((s.get("where") or {}).get("place") or [])
    return out


MARKS = re.compile("[ً-ٰٟۖ-ۭـ]")


def scan(pattern):
    """Slots of the spine whose bare letters (marks out, the hamzah on an alif read as the alif) match `pattern`."""
    from mushaf_core.spine import words
    rx = re.compile(pattern)
    return {s for s, t in words().items() if rx.search(MARKS.sub("", t).replace("أ", "ا"))}


HAMZAH = set("\u0621\u0654\u0623\u0625\u0624\u0626")


def no_hamzah(t):
    return not set(t) & HAMZAH


def hafs(slot):
    from mushaf_core.spine import words
    return words()[slot]


LOW_DOT, MADDAH = "\u065c", "\u0653"


def as_kfgqpc(test, rawi, slot):
    """The default reading of the slot is KFGQPC's printed word for the rāwī (vowel-aware key)."""
    from .shared import kfgqpc_word, same_as_kfgqpc
    t = joined_word(rawi, slot).text
    test.assertTrue(same_as_kfgqpc(t, rawi, slot), (rawi, slot, t, kfgqpc_word(rawi, slot)))


@needs.sources
class EasedSeat(unittest.TestCase):
    """An eased second hamzah is written on a letter only where the rasm has one (docs/decisions.md, 2026-12-16): أَءِذَا and
    أَءُنزِلَ with a standing dot (the prints: al-Makkī p160, p249, p382; Nāfiʿ p453, p529), أَئِنَّكُمۡ and أَؤُنَبِّئُكُم on their own
    yāʾ and wāw (p130, p51), a maftūḥah on an alif (Abū Jaʿfar's 36:19, p441). The expected spellings are the prints', not the
    engine's."""
    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def read(self, rawi: str, slot: str) -> str:
        return next(w.text for w in self.m.read(rawi, slot.rsplit(":", 1)[0], stop=False) if w.slot == slot)

    def test_as_printed(self):
        for (rawi, slot), want in PRINTED.items():
            self.assertEqual(seat(self.read(rawi, slot)), want, (rawi, slot))

    def test_no_letter_added(self):
        for rawi in ("bazzi", "duri_abuamr", "qalun", "warsh", "ruways", "ibn_wardan"):
            for su in ("7", "13", "27", "37", "38", "54", "79"):
                self.assertEqual([w.slot for w in self.m.read(rawi, su, stop=False) if added(w.slot, w.text)], [], rawi)

    def test_an_added_letter_is_caught(self):
        for slot, letter in (("13:5:5", YA), ("38:8:1", WAW)):
            good = self.read("bazzi", slot)
            self.assertFalse(added(slot, good))
            self.assertTrue(added(slot, good.replace(TATWEEL, letter)), slot)   # what the model wrote before
        self.assertFalse(added("6:19:19", self.read("bazzi", "6:19:19")))


@needs.sources
class Idkhal(unittest.TestCase):
    """The alif between the two hamzahs (idkhāl) at the words Ḥafṣ reads with one or that the farsh writes: ءأذهبتم 46:20,
    ءأن 68:14, أءشهدوا 43:19. Abū Jaʿfar eases the second with the alif always (idah 88; budur 289, 295; his print p490,
    p504, p564); Hishām at 46:20 tas-hīl then taḥqīq, both with it (wafi 85; budur 295; his print p504 and its margin), at
    68:14 tas-hīl (his print p564); Warsh at 43:19 without it, Qālūn both ways (wafi 357); Ruways and Ibn Dhakwān never
    (idah 88, wafi 85). A word that takes no alif refuses it (idah 89): engine/tests/refusals.rs."""
    @staticmethod
    def read(rawi, slot, **choice):
        return word(rawi, slot, False, **choice).text

    def test_as_the_pages(self):
        for r, s in WITH:
            self.assertEqual(shape(self.read(r, s)), (True, True), (r, s))
        for r, s in WITHOUT:
            self.assertEqual(shape(self.read(r, s)), (False, True), (r, s))

    def test_the_two_wujuh(self):
        ch = mushaf().choices("hisham", "46:20", stop=False)
        key = next(k for k in ch if k.startswith("hamzatayn_listed"))
        self.assertEqual(list(ch[key]), ["tashil_idkhal", "tahqiq_idkhal"])
        self.assertEqual(shape(self.read("hisham", "46:20:7", **{key: "tahqiq_idkhal"})), (True, False))
        farsh = list(mushaf().choices("qalun", "43:19", stop=False)["farsh:43:19:8"])
        self.assertEqual([shape(self.read("qalun", "43:19:8", **{"farsh:43:19:8": t})) for t in farsh], [(True, True), (False, True)])

    def test_a_dropped_alif_is_caught(self):
        self.assertEqual(shape(self.read("ibn_wardan", "46:20:7").replace(DAGGER, "", 1)), (False, True))   # with the alif taken out


class NaqlAcrossWords(unittest.TestCase):
    """Warsh's naql across words: the sākin takes the hamzah's vowel; a tanwīn and the default are left alone."""

    def test_the_sakin_takes_the_hamzahs_vowel(self):
        self.assertEqual(cached_word("warsh", "2:33:9").text, "أَلَمَ")  # fatḥah of the hamzah
        assert_kfgqpc(self, "warsh", "2:33:10")  # (KFGQPC's Warsh: the hamzah gone)
        self.assertEqual(cached_word("warsh", "2:94:1").text, "قُلِ")  # kasrah of the hamzah

    def test_the_waw_of_the_plural_takes_it_over_the_silent_alif(self):
        self.assertEqual(cached_word("warsh", "2:14:8").text, "خَلَوِاْ")

    def test_hamzah_before_its_alif(self):
        self.assertEqual(cached_word("warsh", "2:62:8").text, "مَنَ")
        self.assertEqual(cached_word("warsh", "2:62:9").text, "اٰمَنَ")  # the alif stays, the hamzah goes

    def test_a_tanwin_and_the_default_are_left_alone(self):
        self.assertEqual(cached_word("warsh", "2:10:8").text, "عَذَابٌ")
        self.assertEqual(cached_word("hafs", "2:33:9").text, "أَلَمۡ")


class HamzataynAcrossWords(unittest.TestCase):
    """Two hamzahs across words (wafi 92-96)."""

    def test_kinds_and_the_stop(self):
        """ٱلسُّفَهَآءُ أَلَآ 2:13:12-13 read joined: the third kind (a maḍmūmah, then a maftūḥah). A tanwīn between is not two
        hamzahs meeting (سَوَآءٌ أَنذَرۡتَ 2:6:4). (The stop on 2:13:12 (wafi 97) cannot be
        asked: the engine stops only at the end of a reference of whole āyāt.)"""
        for r in ("hafs", "qalun"):
            self.assertIn("hamzatayn_kal_d3", [x.cat for x in rules_at(r, "2:13:12")], r)
            self.assertFalse([x for x in rules_at(r, "2:6:4") if x.cat.startswith("hamzatayn_kal")], r)

    def test_isqat_and_the_munfasil_madd(self):
        self.assertEqual(nfd_text("qalun", "4:43:27", {"munfasil": "qasr"}), nfd("جَا"))
        self.assertEqual(nfd_text("qalun", "4:43:27", {"munfasil": "tawassut"}), nfd("جَآ"))

    def test_second_eased_or_madd_letter(self):
        self.assertEqual(nfd_text("warsh", "4:43:28", {"hamzatayn_kal_fath": "tashil_thaniya"}), nfd("ا۬حَدٞ"))
        self.assertEqual(nfd_text("warsh", "4:43:28", {"hamzatayn_kal_fath": "ibdal_thaniya"}), nfd("احَدٞ"))


class HishamIdkhal(unittest.TestCase):
    """Hishām's idkhāl with no khulf at the seven places of wafi 89; 41:9:2 keeps its tas-hīl beside taḥqīq."""
    SEVEN = ("19:66:3", "7:81:1", "7:113:5", "26:41:6", "37:52:2", "37:86:1")

    def test_no_khulf(self):
        for s in self.SEVEN:
            self.assertEqual(sorted_wujuh("hisham", s, "hamzatayn_maksurah"), ["tahqiq_idkhal"], s)
        self.assertEqual(sorted_wujuh("hisham", "41:9:2", "hamzatayn_maksurah"), ["tahqiq_idkhal", "tashil_idkhal"])
        # the check bites: a maksūrah pair off the list keeps his khulf (27:55:1, not of the repeated question, wafi 300)
        self.assertEqual(sorted_wujuh("hisham", "27:55:1", "hamzatayn_maksurah"), ["tahqiq", "tahqiq_idkhal"])


class HishamRepeatedQuestion(unittest.TestCase):
    """Hishām's idkhāl with no khulf at every place of the repeated question where he asks (wafi 301, as at the seven of wafi
    89); the places and who asks where, wafi 298-300. His default stays."""
    ASKS = ("13:5:8", "17:49:6", "17:98:11", "23:82:7", "27:67:4", "29:29:1", "32:10:6", "37:16:6", "37:53:6",
            "56:47:3", "56:47:8", "79:10:2")

    def test_one_wajh(self):
        for s in self.ASKS:
            self.assertEqual(sorted_wujuh("hisham", s, "hamzatayn_maksurah"), ["tahqiq_idkhal"], s)
            self.assertEqual(rule(word_of("hisham", s), "hamzatayn_maksurah").chosen, "tahqiq_idkhal", s)

    def test_where_he_does_not_ask(self):
        # the khabar of the bab (13:5:5, 27:67:8, 79:11:1) carries no pair for him
        for s in ("13:5:5", "27:67:8", "79:11:1"):
            self.assertIsNone(rule(word_of("hisham", s), "hamzatayn_maksurah"), s)

    def test_broken_input(self):
        # a question with two hamzahs outside the bab (27:55:1, wafi 300) keeps his khulf
        self.assertEqual(sorted_wujuh("hisham", "27:55:1", "hamzatayn_maksurah"), ["tahqiq", "tahqiq_idkhal"])
        # and Ibn Dhakwān, at a place of the bab, is not touched
        self.assertEqual(sorted_wujuh("ibn_dhakwan", "13:5:8", "hamzatayn_maksurah"), ["tahqiq"])


class IbdalThaniya(unittest.TestCase):
    """Warsh and Qunbul, the ibdāl of the second of two like hamzahs across words (wafi 93-94): the madd letter of the first
    hamzah's vowel (alif, yāʾ, wāw); before a sākin its ishbāʿ (the lāzim's), before a letter that took a vowel none. The
    default stays tas-hīl."""
    FATH = {"hamzatayn_kal_fath": "ibdal_thaniya"}
    KASR = {"hamzatayn_kal_kasr": "ibdal_thaniya"}

    def test_the_letter_and_its_length(self):
        for r in ("warsh", "qunbul"):
            t = word_of(r, "43:84:5", self.KASR).text          # before a mutaḥarrik: the yāʾ, no maddah
            self.assertIn("\u06e7", t, r)
            self.assertNotIn("\u0653", t, r)
            t = word_of(r, "26:187:6", self.KASR).text         # before a sākin: the yāʾ with the maddah
            self.assertIn("\u06e7", t, r)
            self.assertIn("\u0653", t, r)
            self.assertIn("\u08f3", word_of(r, "46:32:15", self.KASR).text, r)   # after a ḍammah: the wāw
            for s in ("22:65:17", "47:18:10"):              # an alif, before a sākin: the maddah
                self.assertTrue(word_of(r, s, self.FATH).text.startswith("\u0627\u0653"), (r, s))
            for s in ("43:84:5", "22:65:17"):               # the default unchanged: tas-hīl
                self.assertIn("\u06ec", word_of(r, s).text, (r, s))
        # after the naql the nūn has a vowel: Warsh's ibdāl there is qaṣr (its own wajh, the ishbāʿ, beside it)
        t = word_of("warsh", "24:33:33", {"hamzatayn_kal_kasr@24:33:32": "ibdal_thaniya"}).text
        self.assertNotIn("\u0653", t)
        t = word_of("qunbul", "24:33:33", self.KASR).text      # Qunbul has no naql: ishbāʿ (wafi 94)
        self.assertIn("\u0653", t)


class WarshAntaStop(unittest.TestCase):
    """Warsh at a stop on 5:116:7 and 21:62:2: tas-hīl only (wafi 85: the ibdāl forbidden there). The third word the page names
    carries a reported allowance and is left."""

    def test_tashil_only(self):
        for s in ("5:116:7", "21:62:2"):
            w, ch = _mid_stop("warsh", s)
            self.assertEqual([r.chosen for r in w.rules if r.cat == "hamzatayn_waqf"], ["tashil"], s)
            self.assertEqual([list(v) for k, v in ch.items() if k.startswith("hamzatayn_waqf")], [["tashil"]], s)

    def test_the_check_bites(self):
        # another word opening with two hamzahs keeps at a stop the two wujūh it has joined, by the same choice
        w, ch = _mid_stop("warsh", "2:6:6")
        self.assertEqual({tuple(sorted(v)) for k, v in ch.items() if k.startswith("hamzatayn@") or k == "hamzatayn"}, {("ibdal", "tashil")})


class ScanHelper(unittest.TestCase):
    """The comparison of a list with a scan of the spine reports a missing and an extra place."""

    def test_differ_catches_a_missing_and_an_extra_place(self):
        found = {"1:1:1", "1:1:2"}
        self.assertEqual(differ(found, found), ([], []))
        self.assertEqual(differ({"1:1:1", "1:2:1"}, found), (["1:1:2"], ["1:2:1"]))


class IbdalSakin(unittest.TestCase):
    """Abū Jaʿfar changes every sākin hamzah of original sukūn (idah 102); taḥqīq only where the hamzah is vowelled for a
    following sākin (6:39:9, 42:24:8) and at 2:33, 15:51, 54:28 (idah 102-103); the first hamzah of luʾluʾ is changed at all
    six places (idah 103: the page's luʾluʾ is the final hamzah at a stop)."""
    MAJZUM = ("4:133:2", "6:39:13", "6:133:6", "14:19:10", "17:54:5", "17:54:9", "35:16:2", "42:33:2")
    VOWELLED = ("6:39:9", "42:24:8")
    LULU = ("22:23:19", "35:33:10", "52:24:6", "55:22:3", "56:23:2", "76:19:8")

    def test_majzum_changed(self):
        for s in self.MAJZUM:
            for r in ABU_JAFAR:
                self.assertEqual(value_at(r, s, "ibdal_sakin_lam"), "ibdal", (r, s))
                self.assertNotEqual(word_of(r, s).text, word_of("qalun", s).text, (r, s))
            # the word in no list (26:4:2) and these read alike for him
            self.assertEqual(value_at("ibn_wardan", "26:4:2", "ibdal_sakin_lam"), "ibdal")
            self.assertEqual(value_at("susi", s, "ibdal_sakin_lam"), "tahqiq", s)

    def test_vowelled_for_a_sakin_keeps_the_hamzah(self):
        for s in self.VOWELLED:
            for r in ABU_JAFAR:
                self.assertIsNone(value_at(r, s, "ibdal_sakin_lam"), (r, s))
                self.assertEqual(word_of(r, s).text, word_of("qalun", s).text, (r, s))
        self.assertEqual(listed("ibdal_sakin", ibn_wardan=["tahqiq"], ibn_jammaz=["tahqiq"]) & set(self.MAJZUM), set())

    def test_a_stop_on_those_two_changes_it(self):
        """idah 103: at the stop the hamzah has its own sukūn again and is an alif; Qālūn keeps it."""
        for s in self.VOWELLED:
            for r in ABU_JAFAR:
                w = stopped(r, s)
                self.assertEqual((w.waqf, w.text[-1]), ("ibdal_alif", "\u0627"), (r, s))
                self.assertFalse([c for c in unicodedata.normalize("NFD", w.text) if c in "\u0621\u0654\u0655"], (r, s))
            self.assertIsNone(stopped("qalun", s).waqf)
            self.assertIn("\u0655", unicodedata.normalize("NFD", stopped("qalun", s).text), s)

    def test_first_hamzah_of_lulu_changed(self):
        for s in self.LULU:
            for r in ABU_JAFAR:
                self.assertEqual(value_at(r, s, "ibdal_sakin_ayn"), "ibdal", (r, s))
                self.assertEqual(word_of(r, s).text.count("ؤ"), word_of("hafs", s).text.count("ؤ") - 1, (r, s))
            self.assertEqual(value_at("ruways", s, "ibdal_sakin_ayn"), "tahqiq", s)


class HamzMufradYa(unittest.TestCase):
    """Abū Jaʿfar's yāʾ in al-khāṭiʾah, miʾah and fiʾah in every form (idah 106-107), the list held equal to a scan of the
    spine; 18:18:20 is not one of the page's words (idah 106 names al-Jinn's only)."""
    # al-khāṭiʾah, miʾah (and miʾatayn), fiʾah (and fiʾatayn, al-fiʾatān, fiʾatukum), with any prefix
    WORDS = "^(?:[وفبل]?(?:ٱل)?)(?:خاطئة|مائة|مائتين|فئة|فئتين|فئتان|فئتكم)$"

    def test_list_is_the_scan(self):
        found = scan(self.WORDS)
        self.assertEqual(len(found), 23)
        mine = listed("hamz_mufrad", ibn_wardan=["ibdal_ya"], ibn_jammaz=["ibdal_ya"])
        self.assertEqual(differ(mine, found), ([], []))
        # the check bites: a list with seven places left out
        before = mine - {"96:16:3", "8:65:13", "8:66:15", "3:13:6", "8:48:18", "4:88:5", "8:19:17"}
        self.assertEqual(len(differ(before, found)[0]), 7)

    def test_engine_reads_the_yaa(self):
        for s in sorted(scan(self.WORDS)):
            for r in ABU_JAFAR:
                self.assertEqual(value_at(r, s, "hamz_mufrad_listed"), "ibdal_ya", (r, s))
                self.assertNotIn("ئ", word_of(r, s).text, (r, s))
            self.assertIn("ئ", word_of("qalun", s).text, s)

    def test_mulita_of_al_kahf_is_not_a_listed_word(self):
        self.assertNotIn("18:18:20", listed("hamz_mufrad", ibn_wardan=["ibdal_ya_maftuha"]))
        self.assertIn("72:8:5", listed("hamz_mufrad", ibn_wardan=["ibdal_ya_maftuha"]))
        for r in ABU_JAFAR:
            self.assertIsNone(rule(word_of(r, "18:18:20"), "hamz_mufrad_listed"), r)
            self.assertEqual(value_at(r, "18:18:20", "ibdal_sakin_lam"), "ibdal", r)


class Naql(unittest.TestCase):
    """Ibn Wardān's declarative al-ʾān wherever it comes (idah 118), held equal to a scan; 53:50 for Abū Jaʿfar and Yaʿqūb on
    their aṣl in waṣl (idah 117 n. 2): Abū Jaʿfar's hamzah a wāw, so his text is Warsh's letters."""
    AAN = "^(?:ف?ٱ)لا?ن$"  # the declarative al-ʾān; Yūnus's two have the hamzah of the question

    def test_ibn_wardan_aan_is_the_scan(self):
        found = scan(self.AAN)
        self.assertEqual(len(found), 6)
        mine = listed("naql", ibn_wardan=["naql"], ibn_jammaz=["none"]) - {"10:51:7", "10:91:1"}
        self.assertEqual(differ(mine, found), ([], []))
        self.assertEqual(differ(mine - {"72:9:9"}, found), (["72:9:9"], []))
        for s in sorted(found):
            self.assertEqual(value_at("ibn_wardan", s, "naql"), "naql", s)
            self.assertEqual(value_at("ibn_jammaz", s, "naql"), "none", s)
            self.assertNotEqual(word_of("ibn_wardan", s).text, word_of("ibn_jammaz", s).text, s)

    def test_ad_al_ula_on_the_asl(self):
        s = "53:50:4"
        for r in ABU_JAFAR + YAQUB:
            self.assertEqual(value_at(r, s, "naql"), "naql", r)
        # Abū Jaʿfar as Qālūn with the hamzah a wāw: Warsh's letters, without Warsh's taqlīl
        self.assertEqual(MARKS.sub("", word_of("ibn_wardan", s).text), MARKS.sub("", word_of("warsh", s).text))
        self.assertNotEqual(MARKS.sub("", word_of("ibn_wardan", s).text), MARKS.sub("", word_of("qalun", s).text))
        for r in ("ibn_jammaz", "ruways", "rawh"):
            self.assertEqual(word_of(r, s).text, word_of("ibn_wardan", s).text, r)
        for r in KHALAF:
            self.assertEqual(value_at(r, s, "naql"), "none", r)
            self.assertNotEqual(MARKS.sub("", word_of(r, s).text), MARKS.sub("", word_of("ibn_wardan", s).text), r)


class Anbiya(unittest.TestCase):
    """Abū Jaʿfar's الأنبياء and the sister words (idah 115): the yāʾ is the hamzah after the bāʾ, not the article's hamzah;
    the singular, the two plurals and al-nubuwwah as Ḥafṣ (the yāʾ or wāw merged)."""
    THREE = ("3:112:28", "3:181:16", "4:155:8")
    FAMILY = "^(?:[وفبل]?(?:ٱل|لل)?)(?:انبيا|نبي|نبيا|نبيون|نبوة)(?:ء|هم)?$|^[وب]?ٱلنبين$"  # bare نبين is a verb

    def test_three_with_the_article(self):
        for s in self.THREE:
            for r in ABU_JAFAR:
                self.assertEqual(value_at(r, s, "hamz_mufrad_listed"), "ibdal_ya_maftuha", (r, s))
                self.assertEqual(word_of(r, s).text, word_of("hafs", s).text, (r, s))
            self.assertNotEqual(word_of("qalun", s).text, word_of("hafs", s).text, s)

    def test_every_place_of_the_family(self):
        found = scan(self.FAMILY)
        self.assertEqual(len(found), 80)
        self.assertLessEqual(set(self.THREE) | {"2:91:24", "5:20:13", "3:79:9", "2:61:52", "3:68:8"}, found)
        for s in sorted(found):
            # Qālūn reads the hamzah at each but the two of al-Aḥzāb (wafi 204): the scan finds the family
            self.assertEqual(word_of("qalun", s).text == word_of("hafs", s).text, s in ("33:50:33", "33:53:7"), s)
            hamzahs = [c for c in word_of("hafs", s).text if c in "أءئؤٔ"]
            for r in ABU_JAFAR:  # Ḥafṣ's hamzahs and no other (his ṣilah of the mīm aside)
                self.assertEqual([c for c in word_of(r, s).text if c in "أءئؤٔ"], hamzahs, (r, s))

    def test_the_hamzah_after_a_kasrah_is_the_one_changed(self):
        def hamzahs(r, s):
            return [c for c in word_of(r, s).text if c in "أءئؤٔ"]
        for r in ABU_JAFAR:   # Nāfiʿ's three but the middle one: the article's stays
            self.assertEqual(hamzahs(r, "3:112:28"), [hamzahs("qalun", "3:112:28")[k] for k in (0, 2)], r)
            for s in ("2:264:12", "72:8:5", "16:41:9"):   # (of the thirteen words: there it is the first)
                self.assertEqual(hamzahs(r, s), hamzahs("qalun", s)[1:], (r, s))

        # the change on Nāfiʿ's own word: Ḥafṣ's comes of it (broken input: with no change, or the article's hamzah, it does not)
        def to_qalun(rows):
            for x in rows:
                if x["rule"] == "table:hamz_mufrad" and "3:112:28" in ((x.get("where") or {}).get("place") or []):
                    x["values"]["qalun"] = ["ibdal_ya_maftuha"]
        with planted({"statements/hamz_mufrad.yaml": to_qalun}) as m:
            for s in self.THREE:
                self.assertEqual(words("qalun", s.rpartition(":")[0], m=m)[s].text, word_of("hafs", s).text, s)
                self.assertNotEqual(word_of("qalun", s).text, word_of("hafs", s).text, s)


class ListedNaql(unittest.TestCase):
    """Listed naql: the hamzah inside the word (idah 120, wafi 109). A stop inside an āyah cannot be asked: the engine stops at
    the end of a reference of whole āyāt."""

    def test_mil_ibn_wardan(self):
        # idah 120: Ibn Wardān's naql in ملء 3:91; Ibn Jammāz keeps the hamzah
        self.assertEqual(word_of("ibn_wardan", "3:91:11").text, "مِلُ")
        self.assertEqual(word_of("ibn_jammaz", "3:91:11").text, "مِلۡءُ")

    def test_rida_as_kfgqpc(self):
        # wafi 109: Nāfiʿ's naql in ردءا 28:34; KFGQPC's Warsh and Qālūn print رِداٗ
        self.assertEqual(word_of("warsh", "28:34:9").text, "رِدٗا")
        self.assertEqual(word_of("hafs", "28:34:9").text, "رِدۡءٗا")


class AwAmina(unittest.TestCase):
    """7:98:1 (wafi 82, 273; budur 120): the wāw and the hamzah are of two words, so Warsh has the naql and no līn madd."""

    def test_the_naql_alone(self):
        self.assertEqual(rule_wujuh("warsh", "7:98:1", "naql_word"), ["naql"])
        for r in ("warsh", "qalun", "hisham"):
            self.assertEqual(rule_wujuh(r, "7:98:1", "lin_hamz"), [], r)

    def test_a_lin_letter_in_its_word_is_found(self):
        self.assertEqual(rule_wujuh("warsh", "12:87:8", "lin_hamz"), ["tawassut", "tul"])


class HadhfDamm(unittest.TestCase):
    """Abū Jaʿfar's ḥadhf (idah 108-110): the listed words, the hamzah on a tatweel included, at a stop too."""

    def test_the_listed_words(self):
        t = joined_word("ibn_wardan", "12:31:8").text                                      # maftūḥah after a fatḥah: مُتَّكًا
        self.assertTrue(no_hamzah(t) and t.endswith("\u0643\u0657\u0627"), t)
        t = joined_word("ibn_jammaz", "9:120:32").text                                     # idah 108: like يَرَوْنَ, the fatḥah stays
        self.assertTrue(no_hamzah(t) and "\u0637\u064e\u0648\u06e1" in t, t)
        t = joined_word("ibn_wardan", "12:29:10").text                                     # maksūrah after a kasrah
        self.assertTrue(no_hamzah(t) and "\u0637\u0650\u064a" in t, t)
        t = joined_word("ibn_jammaz", "56:72:6").text                                      # the tatweel seat: the ḍamm moves back
        self.assertTrue(no_hamzah(t) and "\u0634\u064f\u0648" in t, t)
        self.assertEqual(wujuh_by_cat(joined_word("ibn_wardan", "56:72:6"))["hadhf_damm"], ["hadhf", "tahqiq"])  # Ibn Wardān's khulf, idah 110

    def test_at_a_stop_and_once(self):
        w = joined_word("ibn_wardan", "12:91:9", stop=True)
        self.assertTrue(no_hamzah(w.text), w.text)
        self.assertEqual(sum(1 for r in joined_word("ibn_jammaz", "56:72:6").rules if r.cat == "hadhf_damm"), 1)

    def test_the_others_keep_it(self):
        self.assertEqual(joined_word("warsh", "12:31:8").text, hafs("12:31:8"))
        self.assertEqual(joined_word("ruways", "12:29:10").text, hafs("12:29:10"))


class HamzahsAndNaql(unittest.TestCase):
    """One hamzah at 11:53 where al-Zukhruf has two (idah 89); Warsh's ibdāl takes no madd before a moving letter; two hamzahs
    across words with an alif of the rasm between them (11:87); Khalaf al-ʿĀshir's naql in the imperative of السؤال (idah
    120-121, budur 151)."""
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def text(self, rawi, ref, slot, choice=None):
        return next(w.text for w in self.m.read(rawi, ref, stop=False, choice=choice) if w.slot == slot)

    def kfgqpc(self, rawi, ref, slot, choice=None):
        """The word as read (under `choice`: the wujūh KFGQPC's print reads) is KFGQPC's printed word (vowel-aware key)."""
        t = self.text(rawi, ref, slot, choice)
        self.assertTrue(same_as_kfgqpc(t, rawi, slot), (rawi, slot, t, kfgqpc_word(rawi, slot)))

    def test_two_hamzahs_only_zukhruf(self):
        """idah 89: the istifhām's آلهتنا is al-Zukhruf's; 11:53 بتاركي آلهتنا has one hamzah."""
        self.assertEqual(self.text("ibn_wardan", "11:53", "11:53:9"), spine_words()["11:53:9"])

    def test_ibdal_no_madd_before_mutaharrik(self):
        """ءَأَلِدُ 11:72, Warsh's ibdāl: no lāzim madd before a mutaḥarrik (KFGQPC ءَالِدُ); ءَأَنذَرۡتَهُمۡ keeps it."""
        self.assertEqual(key(self.text("warsh", "11:72", "11:72:3", {"hamzatayn": "ibdal"})), key("ءَالِدُ"))
        self.assertIn(MADDAH, self.text("warsh", "2:6", "2:6:6", {"hamzatayn": "ibdal"})[:4])
        self.kfgqpc("warsh", "2:6", "2:6:6", {"hamzatayn": "ibdal"})

    def test_rasm_alif_before_second_hamzah(self):
        """نَشَٰٓؤُاْ إِنَّكَ 11:87: two hamzahs across words though an alif of the rasm stands between (KFGQPC eases the second)."""
        self.assertNotEqual(self.text("qalun", "11:87", "11:87:17"), spine_words()["11:87:17"])
        for r in ("qalun", "warsh", "duri_abuamr"):
            self.kfgqpc(r, "11:87", "11:87:17")
        self.assertEqual(self.text("hafs", "11:87", "11:87:17"), spine_words()["11:87:17"])

    def test_khalaf_naql_sal(self):
        """idah 120-121: Khalaf al-ʿĀshir's naql in the imperative of السؤال after a wāw or a fāʾ, wherever it comes; Abū Jaʿfar and
        Yaʿqūb keep the hamzah (budur 151 at 10:94)."""
        for ref, slot in (("4:32", "4:32:18"), ("7:163", "7:163:1"), ("10:94", "10:94:8")):
            self.assertEqual(self.text("ishaq", ref, slot), self.text("duri_kisai", ref, slot), slot)
            self.assertEqual(self.text("ruways", ref, slot), spine_words()[slot], slot)


class HamzataynListed(unittest.TestCase):
    """The listed words of two hamzahs: ءَامَنتُم, and Ibn Kathīr's أَن يُؤۡتَىٰٓ (wafi 85-87)."""

    def test_hamzatayn_listed(self):
        """wafi 85-87: ءَامَنتُم read with two hamzahs; أَن يُؤۡتَىٰٓ for Ibn Kathīr."""
        self.assertEqual(nfd_text("qalun", "7:123:3"), nfd("ءَاٰ۬مَنتُم"))
        self.assertEqual(nfd_text("hafs", "7:123:3"), nfd("ءَامَنتُم"))
        self.assertEqual(nfd_text("bazzi", "3:73:12"), nfd("ءَا۬ن"))


class SakinHamzahOnTatweel(unittest.TestCase):
    """Warsh's ibdāl of a sākin hamzah written on a tatweel over its line (9:44)."""

    def test_sakin_hamzah_on_tatweel_and_line(self):
        self.assertEqual(nfd_text("warsh", "9:44:2"), nfd("يَسۡتَـٰذِنُكَ"))
        self.assertEqual(nfd_text("hafs", "9:44:2"), nfd("يَسۡتَـۡٔذِنُكَ"))


class HamzahWords(unittest.TestCase):
    """Warsh's الذئب (wafi 102); Abū Jaʿfar's tas-hīl in إسرائيل and كائن (idah 112); the istifhām's hamzah the farsh holds at
    12:90."""

    def test_warsh_dhib(self):  # wafi 102
        self.assertTrue(no_hamzah(joined_word("warsh", "12:13:10").text))
        as_kfgqpc(self, "warsh", "12:13:10")
        self.assertEqual(joined_word("qalun", "12:13:10").text, hafs("12:13:10"))

    def test_abu_jafar_eases_israil_and_kain(self):  # idah 112 (the entry had a wajh the engine's vocabulary lacked)
        t = joined_word("ibn_jammaz", "2:40:2").text
        self.assertIn("\u06ec", t)
        self.assertNotIn("\u0621", t)
        self.assertIn("\u064a\u06ec", joined_word("ibn_wardan", "3:146:1").text)
        self.assertEqual(joined_word("ruways", "2:40:2").text, hafs("2:40:2"))

    def test_the_farsh_holds_the_retired_istifham(self):
        self.assertTrue(joined_word("ibn_wardan", "12:90:2").text.startswith("\u0625\u0650\u0646"))


class HamzahListedPlaces(unittest.TestCase):
    """Abū Jaʿfar's رِدَاً at 28:34 (idah 119, wafi 109); the two hamzahs of أأعجمي (wafi 85, 89); عادا الأولى (wafi 107-108);
    Shuʿbah's first hamzah of luʾluʾ (wafi 102); يألتكم (wafi 102-103, budur 302); two hamzahs across words after a farsh
    hamzah (wafi 95-96)."""

    def test_rid_abu_jafar(self):  # abu_jafar_rid_tanwin_alif, idah 119, wafi 109: the naql and an alif for the tanwīn
        for r in ("ibn_wardan", "ibn_jammaz"):
            t = joined_word(r, "28:34:9").text
            self.assertTrue(no_hamzah(t) and t.endswith("\u064e\u0627"), (r, t))
        self.assertTrue(joined_word("warsh", "28:34:9").text.endswith("\u0657\u0627"))  # Nāfiʿ keeps the tanwīn

    def test_aajami(self):  # hamzatayn_aajami_idkhal, wafi 85, 89
        for r in ("qalun", "duri_abuamr", "susi"):
            self.assertEqual(rule(joined_word(r, "41:44:9"), "hamzatayn_listed").chosen, "tashil_idkhal", r)
        t = joined_word("hisham", "41:44:9").text                               # Hishām drops the first hamzah
        self.assertEqual(rule(joined_word("hisham", "41:44:9"), "hamzatayn_listed").chosen, "isqat_ula")
        self.assertTrue(t.startswith("\u0623\u064e") and sum(c in HAMZAH for c in t) == 1, t)

    def test_ada_ula(self):  # naql_ada_ula_partial, wafi 107-108: the tanwīn merges into the lām; Qālūn's hamzah on the wāw
        w = joined_word("qalun", "53:50:4")
        self.assertEqual(rule(w, "hamz_mufrad_listed").chosen, "hamz_sakina_for_waw")
        self.assertIn("\u0624\u06e1", w.text)
        for r in ("warsh", "duri_abuamr"):
            t = joined_word(r, "53:50:4").text
            self.assertTrue(no_hamzah(t) and "\u0644\u0651" in t, (r, t))
        t = joined_word("warsh", "3:198:21").text  # after a tanwīn, an article inside its word takes no shaddah
        self.assertEqual(t.count("\u0651"), 1, t)

    def test_luluu_56_23(self):  # ibdal_sakin_luluu_56_23_unplaced, wafi 102: Shuʿbah's first hamzah, every occurrence
        t = joined_word("shuba", "56:23:2").text
        self.assertNotIn("\u0624", t)
        self.assertEqual(rule(joined_word("shuba", "56:23:2"), "ibdal_sakin_ayn").chosen, "ibdal")
        self.assertIn("\u0624", joined_word("hafs", "56:23:2").text)

    def test_yaltakum(self):  # hamz_mufrad_yaltakum_added_hamzah, wafi 102-103, budur 302
        for r in ("duri_abuamr", "ruways", "rawh"):
            self.assertFalse(no_hamzah(joined_word(r, "49:14:20").text), r)
        t = joined_word("susi", "49:14:20").text
        self.assertTrue(no_hamzah(t) and "\u064e\u0640\u0670" in t, t)   # the alif small on the kashida (decisions.md, "The same rule in waṣl")
        self.assertTrue(no_hamzah(joined_word("hafs", "49:14:20").text))
        for r in ("duri_abuamr", "susi"):
            as_kfgqpc(self, r, "49:14:20")
        self.assertEqual(joined_word("hafs", "49:14:20").text, hafs("49:14:20"))

    def test_kalimatayn_after_farsh_hamzah(self):  # hamzatayn_kalimatayn_after_farsh_hamzah, wafi 95-96
        self.assertNotIn("\u0625", joined_word("qalun", "19:7:2").text)
        as_kfgqpc(self, "qalun", "19:7:2")
        self.assertIn("\u0625", joined_word("hisham", "19:7:2").text)


if __name__ == "__main__":
    unittest.main()
