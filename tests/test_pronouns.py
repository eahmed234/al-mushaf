"""The pronouns: hāʾ al-kināyah and its ṣilah, and the hāʾ and mīm of the plural and the dual. A place a rule must not reach
is asserted too, so a rule that spreads to it fails."""
import unittest
from pathlib import Path

from mushaf_core import yamlio
from mushaf_core.spine import words as spine_words
from mushaf_model import relations as RL
from mushaf_model.api import Mushaf

from . import needs
from .needs import sources
from .shared import (ABU_JAFAR, KHALAF, assert_kfgqpc, cached_word, chosen, joined_word, kfgqpc_word, mushaf,
                     planted, rule, rules_at, same_as_kfgqpc, sorted_wujuh, value_at, word, word_of, words)


ROW = "tie:qalun_silah_mim"
REF = "2:6"
KEYS = ("silah_mim_hamza", "silah_mim")


def slots(rawi, m=None):
    """key → the words of 2:6 it is read at."""
    ws = words(rawi, REF, m=m).values()
    return {k: [w.slot for w in ws if any(r.cat == k for r in w.rules)] for k in KEYS}


def texts(m=None, **choice):
    return {s: w.text for s, w in words("qalun", REF, m=m, **choice).items()}


def cat_names(w):
    return [r.cat for r in w.rules]


WAW, YA = "ۥ", "ۦ"   # the small wāw (ṣilah) and the small yāʾ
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


SIX = ("ibn_wardan", "ibn_jammaz", "ruways", "rawh", "ishaq", "idris")


class YaqubHa(unittest.TestCase):
    """Yaʿqūb's hāʾ (idah 54-60): the mīm with no sukūn sign, the dual before a hamzat waṣl, Ruways' fifteen dropped-yāʾ places
    (idah 56)."""
    DAMM = "هُ"

    def test_bare_mim(self):
        # عَلَيۡهِم بِٱلۡإِثۡمِ 2:85, تَأۡتِيهِم مِّنۡ 6:4: no sukūn sign on the mīm
        for rawi in ("ruways", "rawh"):
            for s in ("2:85:12", "4:69:10", "6:4:2", "6:138:23", "9:103:6", "15:14:3"):
                self.assertIn(self.DAMM, joined_word(rawi, s).text, (rawi, s))

    def test_dual_before_wasl(self):
        self.assertIn(self.DAMM, joined_word("rawh", "5:23:8").text)

    def test_ruways_dropped_ya(self):
        fifteen = ["7:38:30", "7:169:15", "7:203:3", "9:14:5", "9:70:2", "10:39:8", "15:3:4", "20:133:8", "24:32:11", "29:51:2",
                   "33:68:2", "37:11:1", "37:149:1", "40:7:25", "40:9:1"]
        for s in fifteen:
            self.assertIn(self.DAMM, joined_word("ruways", s).text, s)
            self.assertNotIn(self.DAMM, joined_word("rawh", s).text, s)
            self.assertNotIn(self.DAMM, joined_word("ibn_wardan", s).text, s)
        self.assertTrue(joined_word("rawh", "15:3:4").text.endswith("مِ"))   # Rawḥ's mīm follows his kasr (idah 58-60)
        for rawi in ("ruways", "rawh", "hafs"):                                    # «ومن يولهم» 8:16: kasr (idah 56)
            self.assertEqual(joined_word(rawi, "8:16:2").text, spine_words()["8:16:2"])
        for rawi in ("hafs", "warsh", "khallad"):                                  # the anchoring noise is gone (فوقهم)
            self.assertEqual(joined_word(rawi, "5:66:13").text, spine_words()["5:66:13"])


class HamzahHa(unittest.TestCase):
    """ha_jam_hamzah_bare_mim (wafi 51): Ḥamzah ḍamms عليهم، إليهم، لديهم in both states; a mīm with no sukūn sign is sākin."""
    DAMM, KASR = "هُ", "هِ"
    SLOTS = ("2:85:12", "4:69:10", "5:66:8", "6:6:18")           # عليهم / إليهم before a bāʾ or a mīm: no sukūn sign

    def test_hamzah_damm_others_kasr(self):
        for s in self.SLOTS:
            for rawi in ("khalaf_an_hamzah", "khallad"):
                w = joined_word(rawi, s)
                self.assertIn(self.DAMM, w.text, (rawi, s))
                self.assertEqual(chosen(w).get("ha_jam_yaa"), "damm_ha")
            for rawi in ("hafs", "ishaq", "idris", "ibn_wardan", "duri_kisai"):     # Khalaf al-ʿĀshir kasr before a mutaḥarrik (idah 54)
                w = joined_word(rawi, s)
                self.assertIn(self.KASR, w.text, (rawi, s))                       # (Abū Jaʿfar's ṣilah of the mīm aside)
                self.assertNotIn(self.DAMM, w.text, (rawi, s))
                self.assertEqual(chosen(w).get("ha_jam_yaa"), "kasr_ha")
        self.assertIn(self.DAMM, joined_word("khallad", "1:7:4").text)                    # the sukūn-signed mīm, as before

    DUALS = ("2:229:31", "2:230:16", "2:233:43", "4:128:11", "5:23:8", "7:22:11", "20:121:8", "37:119:2")

    def test_dual_kasr(self):
        # ha_jam_hamzah_dual: wafi 51 names the three plural words only; Ḥamzah's print leaves عَلَيۡهِمَا 5:23 plain
        for s in self.DUALS:
            for rawi in ("khalaf_an_hamzah", "khallad"):
                w = joined_word(rawi, s)
                self.assertNotIn(self.DAMM, w.text, (rawi, s))
                self.assertEqual(chosen(w).get("ha_jam_yaqub"), "kasr_ha", (rawi, s))
            self.assertIn(self.DAMM, joined_word("ruways", s).text, s)                    # Yaʿqūb's ḍamm stays (idah 55)

    def test_entry_not_anchored_at_the_dual(self):
        """Ḥamzah's listed entry of عليهم، إليهم، لديهم (wafi 51) has its 263 places and none of the eight duals (a
        skeleton without the dual's alif takes all eight)."""
        from mushaf_model.statements import read_dir
        e = [st for st in read_dir()[0] if st["rule"] == "table:ha_mim_jam" and st.get("kind") == "listed"
             and set(st.get("values") or {}) >= {"khalaf_an_hamzah", "khallad"}]
        self.assertEqual(len(e), 1)
        places = set(e[0]["where"]["place"])
        self.assertEqual(len(places), 263)
        self.assertFalse(places & set(self.DUALS))

    def test_the_three_words_only(self):
        """The three words before a mutaḥarrik carry ha_jam_yaa (عَلَيۡهِم بِٱلۡإِثۡمِ 2:85,
        عَلَيۡهِمۡ غَيۡرِ 1:7); فِيهِمۡ (not one of the three, 2:129:3) and the dual عَلَيۡهِمَا (2:229:31) do not."""
        for s in ("2:85:12", "1:7:4"):
            self.assertIn("ha_jam_yaa", chosen(joined_word("khallad", s)), s)
        for s in ("2:129:3", "2:229:31"):
            self.assertNotIn("ha_jam_yaa", chosen(joined_word("khallad", s)), s)


class QalunTie(unittest.TestCase):
    """Qālūn's ṣilah of the mīm al-jamʿ is one choice (docs/decisions.md, 2026-12-09; wafi 51: his two wujūh, ṣilah and sukūn,
    in every mīm al-jamʿ before a mutaḥarrik, hamzah or not): the row `tie:qalun_silah_mim` of
    data/relations/equalities.yaml ties silah_mim_hamza to silah_mim for him alone. Warsh keeps the two keys (wafi 52's split
    is his). Al-Baqarah 2:6 has both for Qālūn: a mīm al-jamʿ before a hamzat al-qaṭʿ and one before another mutaḥarrik.
    Broken input: the row removed (no tie, the hamzah's mīm left unread). That the row refuses the two read apart:
    engine/tests/silah_tie.rs. No Arabic is typed here."""

    def test_row(self):
        row = next(r for r in RL.load().equalities if r["id"] == ROW)
        self.assertEqual((row["keys"], row["ruwat"], row["when"], row["cite"]),
                         (["silah_mim_hamza", "silah_mim"], ["qalun"], "same_values", ["wafi 51"]))

    def test_one_choice_moves_both(self):
        """Qālūn is offered silah_mim alone; choosing its ṣilah writes the mīm before the hamzah and before the other
        mutaḥarrik; the default (sukūn, the first of both keys) is the reading with no choice."""
        by = slots("qalun")
        self.assertTrue(by["silah_mim_hamza"] and by["silah_mim"], by)
        for w in words("qalun", REF).values():
            for r in w.rules:
                if r.cat in KEYS:
                    self.assertEqual(list(r.wujuh), ["sukun", "silah"], (w.slot, r.cat))
        offered = mushaf().choices("qalun", REF)
        self.assertEqual(list(offered["silah_mim"]), ["sukun", "silah"])
        self.assertNotIn("silah_mim_hamza", offered)
        base, silah = texts(), texts(silah_mim="silah")
        self.assertEqual(base, texts(silah_mim="sukun"))
        for k in KEYS:
            for slot in by[k]:
                self.assertNotEqual(base[slot], silah[slot], (k, slot))

    def test_the_two_are_not_read_apart(self):
        self.assertEqual(texts(silah_mim="silah", silah_mim_hamza="sukun"), texts(silah_mim="silah"))

    def test_broken_row_removed(self):
        """With the row gone: no tie, the two read apart, and silah_mim's ṣilah leaves the hamzah's mīm."""
        with planted({"relations/equalities.yaml": lambda rows: [r for r in rows if r["id"] != ROW]}) as m:
            self.assertIn("silah_mim_hamza", m.choices("qalun", REF))
            base, silah, by = texts(m), texts(m, silah_mim="silah"), slots("qalun", m)
            both = texts(m, silah_mim="silah", silah_mim_hamza="silah")
        self.assertTrue(by["silah_mim_hamza"])
        for s in by["silah_mim_hamza"]:
            self.assertEqual(base[s], silah[s], s)
            self.assertNotEqual(both[s], silah[s], s)

    def test_warsh_keeps_two_keys(self):
        by = slots("warsh")
        self.assertTrue(by["silah_mim_hamza"] and by["silah_mim"], by)
        self.assertLessEqual(set(KEYS), set(mushaf().choices("warsh", REF)))
        self.assertEqual([r["id"] for r in RL.load().rows("warsh")[1] if r["id"].startswith("tie:")], [])


class SilahMim(unittest.TestCase):
    """The ṣilah of the mīm al-jamʿ is only on a plural pronoun."""

    def test_kam_is_not_a_plural_mim(self):
        self.assertIsNone(rule(cached_word("bazzi", "2:211:4"), "silah_mim"))
        self.assertEqual(cached_word("bazzi", "2:211:4").text, cached_word("hafs", "2:211:4").text)
        assert_kfgqpc(self, "bazzi", "2:211:4")

    def test_a_plural_mim_is(self):
        """The positive case: a plural mīm before a mutaḥarrik (عَلَيۡهِمۡ غَيۡرِ 1:7)."""
        self.assertEqual(rule(cached_word("bazzi", "1:7:4"), "silah_mim").chosen, "silah")
        assert_kfgqpc(self, "bazzi", "1:7:4")


class HaMimJam(unittest.TestCase):
    """The hāʾ and mīm of the plural before a mutaḥarrik and before a sākin."""

    def test_the_ha_after_a_yaa_before_a_mutaharrik(self):
        self.assertEqual(rule(cached_word("khallad", "1:7:4"), "ha_jam_yaa").chosen, "damm_ha")
        self.assertEqual(cached_word("khallad", "1:7:4").text, "عَلَيۡهُمۡ")
        self.assertIsNone(rule(cached_word("khallad", "2:2:5"), "ha_jam_yaa"))  # فِيهِ: only the three words (wafi 51)

    def test_before_a_sakin_the_ha_and_the_mim(self):
        w = cached_word("duri_abuamr", "2:61:38")  # عَلَيۡهِمُ ٱلذِّلَّةُ
        self.assertEqual([r.cat for r in w.rules], ["ha_jam_sakin_yaa", "mim_jam_sakin"])
        self.assertEqual(w.text, "عَلَيۡهِمِ")  # his kasr of the mīm
        self.assertEqual(cached_word("hafs", "2:61:38").text, "عَلَيۡهِمُ")

    def test_the_mim_follows_the_ha(self):
        """itbāʿ: the mīm takes the hāʾ's vowel. Ruways and Rawḥ (mim_jam_sakin itbāʿ): ḍamm of the hāʾ after a yāʾ (2:61:38),
        kasr after a kasrah (2:93:17)."""
        for r in ("ruways", "rawh"):
            w = cached_word(r, "2:61:38")
            self.assertEqual((rule(w, "ha_jam_sakin_yaa").chosen, rule(w, "mim_jam_sakin").chosen), ("damm_ha", "itbaa"), r)
            self.assertEqual(w.text, "عَلَيۡهُمُ", r)
            w = cached_word(r, "2:93:17")
            self.assertEqual(rule(w, "mim_jam_sakin").chosen, "itbaa", r)
            self.assertEqual(w.text, "قُلُوبِهِمِ", r)
        w = cached_word("duri_abuamr", "2:93:17")
        self.assertEqual(cat_names(w), ["ha_jam_sakin_kasra", "mim_jam_sakin"])
        assert_kfgqpc(self, "duri_abuamr", "2:93:17", "2:61:38")


class HaMimJamYaqub(unittest.TestCase):
    """Ḥamzah's three words (wafi 51) and Yaʿqūb's rule (idah 54-55): two cases of one key."""
    # idah 55's examples: a plural (فيهم، يزكيهم، فيوفيهم، مثليهم، صياصيهم، جنتيهم), a feminine plural (عليهن، إليهن، فيهن،
    # أيديهن), a dual (فيهما، عليهما), each after a sākin yāʾ
    YES = ["2:129:3", "3:164:15", "3:57:6", "3:13:16", "33:26:8", "34:16:7", "2:228:33", "12:31:5", "4:127:7", "60:12:25",
           "34:22:19", "2:229:31"]
    # the limits: the singular (عليه، إليه، فيه، نصليه، لديه، نؤتيه), a moving yāʾ (أيديَهم), no yāʾ (بهم، لهم، أرجلهم، أبوهما)
    NO = ["2:158:14", "2:28:12", "2:19:5", "4:30:7", "18:91:5", "4:74:19", "4:91:22", "5:38:4", "2:15:3", "2:11:3", "29:55:8",
          "18:82:13", "2:102:36", "24:2:11"]

    def test_the_rule_takes_the_pages_scope(self):
        for rawi in ("ruways", "rawh"):
            for slot in self.YES:
                w = cached_word(rawi, slot)
                self.assertEqual(rule(w, "ha_jam_yaqub").chosen, "damm_ha", (rawi, slot))
                self.assertIn("\u0647\u064f", w.text, (rawi, slot))  # (Rawḥ's farsh نُوَفِّيهِمۡ at 3:57 is a farsh reading)
                self.assertNotIn("\u0647\u0650", w.text, (rawi, slot))

    def test_the_rule_leaves_the_stated_exclusions(self):
        for slot in self.NO:
            for rawi in ("ruways", "rawh"):
                w = cached_word(rawi, slot)
                self.assertIsNone(rule(w, "ha_jam_yaqub"), (rawi, slot))
                self.assertEqual(w.text, cached_word("hafs", slot).text, (rawi, slot))
        # Ḥamzah's three words are the first case's, not this one's
        self.assertIsNone(rule(cached_word("ruways", "1:7:4"), "ha_jam_yaqub"))
        self.assertIsNotNone(rule(cached_word("ruways", "1:7:4"), "ha_jam_yaa"))
        # before a hamzat waṣl the plural is the sākin-case's (cases 4, 5)
        self.assertIsNone(rule(cached_word("ruways", "2:246:21"), "ha_jam_yaqub"))

    def test_the_damm_on_each_form_and_who_reads_it(self):
        for r in ("hafs", "khallad", "ishaq"):
            self.assertEqual(cached_word(r, "2:129:3").text, "فِيهِمۡ")
        for r in ("khallad", "khalaf_an_hamzah"):  # Ḥamzah: kasr in the others (idah 57)
            self.assertEqual(rule(cached_word(r, "2:129:3"), "ha_jam_yaqub").chosen, "kasr_ha")
        for r in ("ibn_wardan", "ibn_jammaz", "ishaq", "idris"):  # idah 57: kasr in everything Yaʿqūb damms
            self.assertIn("\u0647\u0650", cached_word(r, "2:129:3").text, r)

    @unittest.expectedFailure  # ibn_wardan, ibn_jammaz at 2:129:3: no ha_jam_yaqub record (expected chosen kasr_ha, as Ishāq and Idrīs have)
    def test_abu_jafars_kasr_is_recorded(self):
        for r in ("ibn_wardan", "ibn_jammaz"):
            self.assertEqual(rule(cached_word(r, "2:129:3"), "ha_jam_yaqub").chosen, "kasr_ha", r)

    def test_the_singular_keeps_its_kasrah(self):
        for r in ("ruways", "rawh"):
            self.assertEqual(cached_word(r, "2:158:14").text, "عَلَيۡهِ")


@sources
class SilahIbnKathir(unittest.TestCase):
    """The pronoun hāʾ after a sākin and before a mutaḥarrik has Ibn Kathīr's ṣilah (2:249:12, 6:92:3), and only his (wafi
    68)."""
    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def text(self, rawi, ref, slot):
        return next(w.text for w in self.m.read(rawi, ref, stop=False) if w.slot == slot)

    def test_ibn_kathir_only(self):
        for slot, ref in (("2:249:12", "2:249"), ("6:92:3", "6:92")):
            for rawi in ("bazzi", "qunbul"):
                self.assertIn(WAW, self.text(rawi, ref, slot), (rawi, slot))
            for rawi in ("hafs", "warsh"):
                self.assertNotIn(WAW, self.text(rawi, ref, slot), (rawi, slot))


class SilahHa(unittest.TestCase):
    """Rawḥ reads 24:52:7 and 39:7:13 as Ruways, with qaṣr (idah 72, 74, 78)."""

    def test_rawh_as_ruways(self):
        for s in ("24:52:7", "39:7:13"):
            self.assertEqual(value_at("rawh", s, "silah_ha_listed"), "none", s)
            self.assertEqual(word_of("rawh", s).text, word_of("ruways", s).text, s)
            # the check bites: Ibn Jammāz's ṣilah or sukūn is another text here
            self.assertNotEqual(word_of("ibn_jammaz", s).text, word_of("ruways", s).text, s)


class HaBeforeSakin(unittest.TestCase):
    """Of Ruways's fifteen (idah 56), the three before a sākin: Khalaf al-ʿĀshir's hāʾ as his aṣl's in waṣl (idah 59)."""
    FIFTEEN = ("7:38:30", "7:169:15", "7:203:3", "9:14:5", "9:70:2", "10:39:8", "15:3:4", "20:133:8", "24:32:11", "29:51:2",
               "33:68:2", "37:11:1", "37:149:1", "40:7:25", "40:9:1")

    @staticmethod
    def before_sakin(places):
        from mushaf_core.spine import words
        h = words()
        order = list(h)
        return {s for s in places if h[order[order.index(s) + 1]].startswith("ٱ")}

    def test_the_three_are_the_scan(self):
        three = self.before_sakin(self.FIFTEEN)
        self.assertEqual(three, {"15:3:4", "24:32:11", "40:9:1"})
        kasr = listed("ha_mim_jam", ishaq=["kasr_ha"], idris=["kasr_ha"])
        self.assertEqual(kasr & three, set())
        self.assertLessEqual(set(self.FIFTEEN) - three, kasr)
        # the check bites on a statement with all fifteen kasr for Khalaf: the three are found in it
        self.assertEqual(set(self.FIFTEEN) & three, three)

    def test_engine_reads_as_khalaf_an_hamzah(self):
        for s in sorted(self.before_sakin(self.FIFTEEN)):
            for r in KHALAF:
                self.assertEqual(value_at(r, s, "ha_jam_sakin_kasra"), "damm_ha", (r, s))
                self.assertEqual(word_of(r, s).text, word_of("khalaf_an_hamzah", s).text, (r, s))
            for r in ABU_JAFAR + ("rawh",):
                self.assertEqual(value_at(r, s, "ha_jam_sakin_kasra"), "kasr_ha", (r, s))
                self.assertNotEqual(word_of(r, s).text, word_of("khalaf_an_hamzah", s).text, (r, s))
            self.assertEqual(value_at("ruways", s, "ha_jam_sakin_kasra"), "damm_ha", s)
        for s in sorted(set(self.FIFTEEN) - self.before_sakin(self.FIFTEEN)):
            for r in KHALAF:
                self.assertEqual(value_at(r, s, "ha_jam_dropped"), "kasr_ha", (r, s))
            self.assertEqual(value_at("ruways", s, "ha_jam_dropped"), "damm_ha", s)


class AyyuhIbnAmir(unittest.TestCase):
    """Ibn ʿĀmir's ḍamm of the hāʾ of ayyuh in waṣl at 24:31:75, 43:49:2, 55:31:3 (wafi 182)."""
    PLACES = ("24:31:75", "43:49:2", "55:31:3")

    def test_damm_in_wasl(self):
        from mushaf_model.text import DAMMA, FATHA, letters
        for s in self.PLACES:
            for r in ("hisham", "ibn_dhakwan"):
                ha = letters(word_of(r, s).text)[-1]
                self.assertEqual(ha[0], "ه", (r, s))
                self.assertIn(DAMMA, ha, (r, s))
            # the check bites: the others read the fatḥah
            for r in ("hafs", "qalun", "duri_abuamr"):
                self.assertIn(FATHA, letters(word_of(r, s).text)[-1], (r, s))


class AliyhimHamzah(unittest.TestCase):
    """Ḥamzah's two ruwāt at 76:21:1: kasr of the hāʾ (wafi 376, with Nāfiʿ); his ḍamm is of the three words only (wafi 51), and
    this word is not one of them once its dagger alif is read. Qālūn and Warsh read the same text."""
    S = "76:21:1"

    def test_kasr(self):
        for r in ("khalaf_an_hamzah", "khallad"):
            self.assertEqual(word_of(r, self.S).text, word_of("qalun", self.S).text, r)
        self.assertEqual(word_of("qalun", self.S).text, word_of("warsh", self.S).text)
        # the check bites: one of the three keeps his ḍamm
        self.assertNotEqual(word_of("khallad", "1:7:4").text.count("\u064f"), word_of("qalun", "1:7:4").text.count("\u064f"))


class HishamYardahu(unittest.TestCase):
    """Hishām's two wujūh in 39:7:13, the ḍammah without ṣilah and the sukūn (wafi 70-71), the first preferred (budur 274);
    al-Dūrī's sukūn and ṣilah."""

    def test_two_wujuh(self):
        self.assertEqual(sorted_wujuh("hisham", "39:7:13", "silah_ha_listed"), ["none", "sukun"])
        self.assertEqual(sorted_wujuh("duri_abuamr", "39:7:13", "silah_ha_listed"), ["silah", "sukun"])
        self.assertEqual(rule(word_of("hisham", "39:7:13"), "silah_ha_listed").chosen, "none")
        self.assertEqual(rule(word_of("duri_abuamr", "39:7:13"), "silah_ha_listed").chosen, "sukun")


@needs.sources
class Ahlihi(unittest.TestCase):
    """The three read kasr only in أهله before امكثوا (20:10, 28:29, farsh), the other places as Ḥafṣ (idah 77, 79); بيده's
    places are four (idah 76); 90:7's يره has ḍamm and ṣilah for all seven (wafi 71)."""
    PLACES = ("2:126:10", "2:196:63", "2:217:20", "4:35:8", "4:92:19", "4:92:44", "7:83:2", "19:55:3", "21:76:9",
              "21:84:9", "26:170:2", "27:49:5", "27:49:12", "27:57:2", "29:32:11", "37:76:2", "37:134:3", "38:43:3",
              "51:26:3", "75:33:4", "84:9:3", "84:13:4", "27:7:4", "28:29:6")

    def test_the_six_read_hafs_vowel_and_silah(self):
        for s in self.PLACES:
            for r in SIX:
                self.assertNotEqual(value_at(r, s, "silah_ha_listed"), "kasr_ha", (r, s))
                self.assertEqual(value_at(r, s, "silah_ha_listed"), value_at("hafs", s, "silah_ha_listed"), (r, s))

    def test_hamzah_before_umkuthu_unchanged(self):
        """Ḥamzah's ḍamm (wafi; idah 77 n. 1) is his farsh text; the three read Ḥafṣ's kasr."""
        for s in ("20:10:5", "28:29:13"):
            self.assertNotEqual(word("khallad", s).text, word("hafs", s).text, s)
            for r in SIX:
                self.assertEqual(word(r, s).text, word("hafs", s).text, (r, s))

    def test_yarahu_of_al_balad(self):
        """wafi 71: Hishām's sukūn is in al-Zalzalah only; 90:7 has the ṣilah for all."""
        self.assertEqual(value_at("hisham", "90:7:4", "silah_ha_listed"), "silah")
        self.assertEqual(value_at("hisham", "99:7:6", "silah_ha_listed"), "sukun")


class SilahAfterFarsh(unittest.TestCase):
    """The ṣilah where the farsh makes the next letter move (wafi 68): بِهِ before Abū ʿAmr's ءآلسحر stands between two
    mutaḥarriks."""
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def text(self, rawi, ref, slot, choice=None):
        return next(w.text for w in self.m.read(rawi, ref, stop=False, choice=choice) if w.slot == slot)

    def kfgqpc(self, rawi, ref, slot, choice=None):
        """The word as read (under `choice`: the wujūh KFGQPC's print reads) is KFGQPC's printed word (vowel-aware key)."""
        t = self.text(rawi, ref, slot, choice)
        self.assertTrue(same_as_kfgqpc(t, rawi, slot), (rawi, slot, t, kfgqpc_word(rawi, slot)))

    def test_silah_after_farsh(self):
        """wafi 68 (the third state, every qāriʾ): بِهِ before Abū ʿAmr's ءآلسحر stands between two mutaḥarriks (KFGQPC's al-Dūrī بِهِۦٓ)."""
        self.assertTrue(self.text("duri_abuamr", "10:81", "10:81:7").startswith("بِهِۦ"))
        self.kfgqpc("duri_abuamr", "10:81", "10:81:7", {"munfasil": "tawassut"})  # (his print's munfaṣil: tawassuṭ)
        self.assertEqual(self.text("hafs", "10:81", "10:81:7"), "بِهِ")


class YahkumIsNotAPluralMim(unittest.TestCase):
    """The mīm of يحكم before its pronoun is no plural mīm (5:47)."""

    def test_yahkum_is_not_a_plural_mim(self):
        self.assertFalse([r for r in rules_at("bazzi", "5:47:1") if r.cat.startswith("silah_mim")])


class MimBeforeAFarshHamzah(unittest.TestCase):
    """The farsh's وَأَن at 40:26 is a hamzah the mīm before it sees or not (wafi 52, 354)."""

    def test_farsh_wa_an_40_26(self):  # silah_mim_hamza_next_word_farsh, wafi 52, 354: the farsh's وَأَن
        self.assertTrue(joined_word("duri_abuamr", "40:26:14").text.startswith("\u0648"))
        self.assertFalse(joined_word("hafs", "40:26:14").text.startswith("\u0648"))
        self.assertIsNone(rule(joined_word("warsh", "40:26:12"), "silah_mim_hamza"))
        self.assertIsNotNone(rule(joined_word("hafs", "40:26:12"), "silah_mim_hamza"))


if __name__ == "__main__":
    unittest.main()
