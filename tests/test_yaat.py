"""The yāʾāt: al-iḍāfah (opened or sākin) and al-zawāʾid (dropped or kept, in waṣl and at a stop)."""
import unittest

from mushaf_model.api import Mushaf

from . import needs
from .kfgqpc_case import KFGQPCCase, plant
from .needs import sources
from .shared import (ABU_JAFAR, KHALAF, YAQUB, cached_word, joined_word, mushaf as m, nfd, nfd_text, planted, rule,
                     sorted_wujuh, stopped, value_at, word, word_of, words)


YA_FATHA = "\u064a\u064e"  # the yāʾ opened
SIX = {"12:46:17", "20:10:10", "23:100:1", "28:29:18", "28:38:19", "40:36:7"}
TAWASSUT = {"munfasil": "tawassut"}
WAW, YA = "ۥ", "ۦ"   # the small wāw (ṣilah) and the small yāʾ


def hafs(slot):
    from mushaf_core.spine import words
    return words()[slot]


class Fussilat(unittest.TestCase):
    """The yāʾ al-iḍāfah of Fuṣṣilat 50 (idah 162, wafi 356) is read at 41:50:19, not at 41:50:18."""

    def test_opened_on_rabbi(self):
        for r in ("qalun", "warsh", "duri_abuamr", "susi", "ibn_wardan", "ibn_jammaz"):
            self.assertTrue(word_of(r, "41:50:19").text.endswith(YA_FATHA), r)
            self.assertFalse([x for x in word_of(r, "41:50:18").rules if x.table == "ya_idafa"], r)

    def test_sukun_readers_keep_the_yaa(self):
        for r in ("hafs", "shuba", "bazzi"):
            self.assertFalse(word_of(r, "41:50:19").text.endswith(YA_FATHA), r)


class Lalli(unittest.TestCase):
    """The لعلي row of ya_idafa (wafi 187: six places) is at its six places only."""

    def test_the_six_places_carry_the_rule(self):
        for r in ("qalun", "hafs"):
            for s in sorted(SIX):
                self.assertTrue([x for x in word_of(r, s).rules if x.table == "ya_idafa"], (r, s))

    def test_the_entry_has_the_six_places(self):
        """The statement that holds the six (wafi 187) names exactly them."""
        from mushaf_model.statements import read_dir
        e = [st for st in read_dir()[0] if "12:46:17" in ((st.get("where") or {}).get("place") or [])
             and st["rule"] == "table:ya_idafa" and st.get("kind") == "listed"]
        self.assertEqual([set(st["where"]["place"]) for st in e], [SIX])

    @staticmethod
    def folded():
        """Every spine word whose letters, alifs and a leading wāw or fāʾ dropped, fold to لعلي or للعلي: the words a skeleton
        folding would give the row (العلي، الأعلى، العلى، لعلى …), the six among them."""
        import re

        from checks.spine import letters
        from mushaf_core.spine import words
        return {s for s, w in words().items() if re.sub("^[وف]", "", letters(w).replace("ا", "")) in ("لعلي", "للعلي")}

    def test_no_yaa_rule_on_other_words(self):
        others = sorted(self.folded() - SIX)
        self.assertGreaterEqual(len(others), 21)
        for rawi in ("hisham", "qalun", "ibn_dhakwan", "hafs"):
            for slot in others:
                self.assertFalse([r for r in word_of(rawi, slot).rules if r.table == "ya_idafa"], (rawi, slot))


class MaiyaShuara(unittest.TestCase):
    """al-Shuʿarāʾ's two مَعِيَ (wafi 192): 26:62 is Ḥafṣ's alone, 26:118 Warsh's and Ḥafṣ's."""

    def test_the_two_places(self):
        self.assertTrue(word_of("hafs", "26:62:4").text.endswith(YA_FATHA))
        self.assertFalse(word_of("warsh", "26:62:4").text.endswith(YA_FATHA))
        self.assertTrue(word_of("warsh", "26:118:7").text.endswith(YA_FATHA))
        self.assertFalse(word_of("qalun", "26:118:7").text.endswith(YA_FATHA))


class YaIbadi(unittest.TestCase):
    """يَٰعِبَادِ لَا خَوۡفٌ 43:68 (wafi 192, idah 164-169): the muṣḥaf has no yāʾ, so a rāwī who keeps it, opened or sākin, gets the
    letter."""

    def test_the_letter(self):
        self.assertTrue(word_of("shuba", "43:68:1").text.endswith(YA_FATHA))
        for r in ("qalun", "susi", "ibn_wardan"):
            t = word_of(r, "43:68:1").text
            self.assertTrue(t.endswith("\u064a") and not t.endswith(YA_FATHA), (r, t))
        for r in ("hafs", "bazzi", "rawh"):
            self.assertTrue(word_of(r, "43:68:1").text.endswith("\u062f\u0650"), r)


class YaIdafaRows(unittest.TestCase):
    """The rows of data/statements/ya_idafa.yaml, read from their pages (wafi 185-192, idah 161, 167)."""

    def test_listed_entries_name_who_opens(self):
        """wafi 188: Nāfiʿ alone opens بناتي إن … ستجدني إن (3:52:8 أنصاري إلى); Abū ʿAmr leaves his rule."""
        at = lambda r, s="3:52:8": list(next(x for x in cached_word(r, s).rules if x.cat.startswith("ya_idafa")).wujuh)  # noqa: E731
        self.assertEqual(at("qalun"), ["opened"])
        self.assertEqual(at("warsh"), ["opened"])
        self.assertEqual(at("duri_abuamr"), ["sukun"])
        self.assertEqual(at("hafs"), ["sukun"])
        self.assertEqual(at("ibn_wardan"), ["opened"])  # = Qālūn (idah 161, 167)
        # wafi 188: Ibn Kathīr, Shuʿbah, Ḥamzah and al-Kisāʾī are sākin at وأمي إلهين (5:116:11); everyone else opens
        self.assertEqual(at("hafs", "5:116:11"), ["opened"])
        self.assertEqual(at("bazzi", "5:116:11"), ["sukun"])

    # one place of each class that no listed or place statement names (the class's own rule reaches it)
    KASR, FATH, LAM = "2:249:19", "2:30:24", "2:258:16"   # مِنِّيٓ إِلَّا, إِنِّيٓ أَعۡلَمُ, رَبِّيَ ٱلَّذِي

    def test_the_classes_rows(self):
        """The rows of each class (wafi 185-192, idah 161, 167), read at a place of the class's own rule."""
        at = lambda r, s, cat: list(rule(cached_word(r, s), cat).wujuh)  # noqa: E731
        # before hamzat al-qaṭʿ maksūrah (wafi 188): Nāfiʿ and Abū ʿAmr open, the others are sākin
        self.assertEqual(at("warsh", self.KASR, "ya_idafa_kasr"), ["opened"])
        self.assertEqual(at("duri_abuamr", self.KASR, "ya_idafa_kasr"), ["opened"])
        self.assertEqual(at("hafs", self.KASR, "ya_idafa_kasr"), ["sukun"])
        self.assertEqual(at("bazzi", self.KASR, "ya_idafa_kasr"), ["sukun"])
        # before hamzat al-qaṭʿ maftūḥah (wafi 185): Nāfiʿ, Ibn Kathīr, Abū ʿAmr open
        self.assertEqual(at("bazzi", self.FATH, "ya_idafa_fath"), ["opened"])
        self.assertEqual(at("shuba", self.FATH, "ya_idafa_fath"), ["sukun"])
        # before hamzat waṣl with the lām (wafi 189): Ḥamzah sākin, the rest open
        self.assertEqual(at("shuba", self.LAM, "ya_idafa_lam"), ["opened"])
        self.assertEqual(at("khallad", self.LAM, "ya_idafa_lam"), ["sukun"])

    def test_abu_jafar_other_class(self):
        """Abū Jaʿfar reads like Qālūn in every class (idah 161, 167): sākin in the class before other letters. (Every place of
        that class in the sūrahs looked at is a listed one, so the class's own statement is read.)"""
        from mushaf_model.statements import read_dir
        case = next(st for st in read_dir()[0] if st["rule"] == "ya_idafa_other" and st.get("kind") == "case")
        self.assertEqual(case["values"]["ibn_wardan"], ["sukun"])

    def test_every_row_cites_a_page(self):
        """No ya_idafa statement leaves a rāwī it names without a cite, and none cites `as_hafs` (ruled 2026-12-01)."""
        from mushaf_model.statements import read_dir
        bad = []
        for st in read_dir()[0]:
            if not (st["rule"].startswith("ya_idafa") or st["rule"] == "table:ya_idafa"):
                continue
            c = st.get("cite")
            for r in st.get("values") or {}:
                if r == "default":
                    continue
                cs = c.get(r) if isinstance(c, dict) else c
                if not cs or "as_hafs" in cs:
                    bad.append((st["id"], st["rule"], r, cs))
        self.assertEqual(bad, [])

    def test_a_listed_run_starts_at_its_first_word(self):
        """نعمتي التي: the yāʾ word is the first; ٱلَّتِيٓ is not the pronoun's yāʾ."""
        self.assertIsNotNone(rule(cached_word("warsh", "2:40:4"), "ya_idafa_lam"))
        self.assertEqual(cached_word("warsh", "2:40:4").text, "نِعۡمَتِيَ")
        self.assertFalse([r for r in cached_word("warsh", "2:40:5").rules if r.cat.startswith("ya_idafa")])

    def test_rows_are_read_from_the_page_and_as_hafs_is_not_a_wajh(self):
        """Ruled 2026-12-01: every row's wajh is the page's (wafi 185-192); never a wajh `spine`."""
        for rawi in ("warsh", "hafs", "bazzi", "shuba", "khallad", "ibn_wardan"):
            for w in m().read(rawi, "2:40", stop=False):
                for r in w.rules:
                    self.assertNotIn("spine", r.wujuh, (rawi, w.slot, r.cat))

    def test_ya_idafa_opened_or_sukun_at_a_place(self):
        # بَيۡتِي 2:125:18: al-Bazzī's sukūn against Ḥafṣ's opened yāʾ; عَهۡدِي 2:124:18: Shuʿbah opens it (wafi 189), Ḥafṣ is sākin
        self.assertEqual(cached_word("bazzi", "2:125:18").text, "بَيۡتِي")
        self.assertEqual(cached_word("hafs", "2:125:18").text, "بَيۡتِيَ")
        self.assertEqual(list(rule(cached_word("shuba", "2:124:18"), "ya_idafa_lam").wujuh), ["opened"])
        self.assertEqual(cached_word("shuba", "2:124:18").text, "عَهۡدِيَ")
        self.assertEqual(cached_word("hafs", "2:124:18").text, "عَهۡدِي")


@sources
class AgainstKFGQPC(KFGQPCCase):
    """The yāʾāt al-iḍāfah, naql across words and the ṣilah of the mīm, checked against KFGQPC over whole sūrahs
    (tests/kfgqpc_case.py), with the wrong wajh planted at each place."""

    def test_naql_word_vowel(self):
        self.assertAgrees("warsh", "2:33:9")
        self.assertAgrees("warsh", "2:33:10")

    def test_silah_mim_not_on_kam(self):
        """No twin: the engine has no site on كَمۡ to plant a wajh on."""
        self.assertAgrees("bazzi", "2:211:4")

    def test_ya_idafa_opened_before_a_hamzah_waslah(self):
        self.assertAgrees("bazzi", "2:125:18")  # بَيۡتِي: sukūn, against Ḥafṣ's opened yāʾ

    def test_ya_idafa_rows_before_hamzat_waṣl_with_lam(self):
        """2:124:18 عَهۡدِي: Shuʿbah opens the yāʾ (wafi 189); his is not Ḥafṣ's sukūn."""
        self.assertAgrees("shuba", "2:124:18")

    def test_ya_idafa_nafi_alone_opens_before_hamzat_qat_maksurah(self):
        """3:52:8 أَنصَارِيٓ إِلَى: Nāfiʿ alone opens it (wafi 188); Abū ʿAmr is sākin."""
        self.assertAgrees("duri_abuamr", "3:52:8", besides=TAWASSUT)  # (KFGQPC's al-Dūrī reads the munfaṣil's tawassuṭ)
        self.assertAgrees("warsh", "3:52:8")

    def test_ya_idafa_ibn_amr_and_hafs_open_at_the_listed_places(self):
        """5:28:9 يَدِيَ إِلَيۡكَ: Ḥafṣ opens it (wafi 188) and his yāʾ comes from the listed entry, not from a spine reading."""
        self.assertAgrees("hafs", "5:28:9")

    def test_planted_twins(self):
        self.assertCaught("warsh", "2:33:9", plant("warsh", "2:33:10", "naql_word", ["none"]))   # the vowel never moves
        self.assertCaught("bazzi", "2:125:18", plant("bazzi", "2:125:18", "ya_idafa_other", ["opened"]))
        self.assertCaught("shuba", "2:124:18", plant("shuba", "2:124:18", "ya_idafa_lam", ["sukun"]))  # Ḥafṣ's sukūn
        self.assertCaught("duri_abuamr", "3:52:8", plant("duri_abuamr", "3:52:8", "ya_idafa_kasr", ["opened"]),
                          besides=TAWASSUT)
        self.assertCaught("warsh", "3:52:8", plant("warsh", "3:52:8", "ya_idafa_kasr", ["sukun"]))
        self.assertCaught("hafs", "5:28:9", plant("hafs", "5:28:9", "ya_idafa_kasr", ["sukun"]))


@sources
class YaZaidaPlaces(unittest.TestCase):
    """Three yāʾāt al-zawāʾid (wafi 194-196): ahl samā's is al-Qamar's, not al-Baqarah's; Abū ʿAmr's is at 6:80 and 5:44, not
    5:3."""
    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def text(self, rawi, ref, slot):
        return next(w.text for w in self.m.read(rawi, ref, stop=False) if w.slot == slot)

    def test_ya_zaida_places(self):
        self.assertTrue(self.text("susi", "6:80", "6:80:8").replace("ۚ", "").endswith(YA))
        self.assertNotIn(YA, self.text("susi", "5:3", "5:3:39"))
        self.assertIn(YA, "".join(self.text("susi", "5:44", f"5:44:{i}") for i in (27, 28, 29)))
        self.assertNotIn(YA, self.text("qalun", "2:186", "2:186:9"))
        self.assertNotIn(YA, self.text("bazzi", "2:186", "2:186:9"))
        self.assertIn(YA, self.text("warsh", "2:186", "2:186:9"))


class AbuJafarYaIdafa(unittest.TestCase):
    """Abū Jaʿfar reads 36:22:1 as Qālūn (idah 161, 167)."""

    def test_abu_jafar_as_qalun(self):
        s = "36:22:1"
        for r in ABU_JAFAR:
            self.assertEqual(value_at(r, s, "ya_idafa_other"), value_at("qalun", s, "ya_idafa_other"), r)
            self.assertEqual(word_of(r, s).text, word_of("qalun", s).text, r)
        self.assertNotEqual(word_of("ruways", s).text, word_of("qalun", s).text)


class AbuJafarYaZaida(unittest.TestCase):
    """Abū Jaʿfar keeps the yāʾ of 27:36:5 in waṣl as Qālūn (idah 182)."""

    def test_abu_jafar_keeps_in_wasl(self):
        s = "27:36:5"
        for r in ABU_JAFAR:
            self.assertEqual(value_at(r, s, "ya_zaida_listed"), "kept_wasl", r)
            self.assertEqual(word_of(r, s).text, word_of("qalun", s).text, r)
        for r in KHALAF:
            self.assertEqual(value_at(r, s, "ya_zaida_listed"), "dropped", r)
            self.assertNotEqual(word_of(r, s).text, word_of("qalun", s).text, r)


class YaZaidaOpened(unittest.TestCase):
    """Abū Jaʿfar keeps the yāʾ of 36:23:6 and 20:93:2 in both states, opened in waṣl and sākinah at a stop (idah 183); Yaʿqūb
    drops the first in waṣl and keeps it at a stop, keeps the second sākinah in both."""
    PLACES = ("36:23:6", "20:93:2")
    YA, FATHA = "\u06e6", "\u064e"

    def test_values_and_waṣl_text(self):
        for s in self.PLACES:
            for r in ABU_JAFAR:
                self.assertEqual(value_at(r, s, "ya_zaida_listed"), "kept_both_fath", (r, s))
                self.assertIn(self.YA + self.FATHA, word_of(r, s).text, (r, s))
            for r in KHALAF:
                self.assertNotIn(self.YA, word_of(r, s).text, (r, s))
        self.assertEqual(value_at("ruways", "36:23:6", "ya_zaida_listed"), "kept_waqf")
        self.assertEqual(value_at("rawh", "20:93:2", "ya_zaida_listed"), "kept_both")
        for r in YAQUB:
            self.assertNotIn(self.YA, word_of(r, "36:23:6").text, r)
            self.assertIn(self.YA, word_of(r, "20:93:2").text, r)
            self.assertNotIn(self.YA + self.FATHA, word_of(r, "20:93:2").text, r)

    def test_stop_is_sakinah(self):
        def end(w):
            return "".join(c for c in w.text if c in self.YA + self.FATHA)[-2:]
        for s in self.PLACES:
            for r in ABU_JAFAR:
                self.assertEqual(end(word_of(r, s, stop=False)), self.YA + self.FATHA, (r, s))
                self.assertTrue(end(stopped(r, s)).endswith(self.YA), (r, s))

        # broken input: kept_both writes no fatḥah in waṣl
        def both(rows):
            for x in rows:
                for r, v in (x.get("values") or {}).items():
                    if v == ["kept_both_fath"]:
                        x["values"][r] = ["kept_both"]
        with planted({"statements/ya_zaida.yaml": both}) as m:
            for s in self.PLACES:
                self.assertTrue(end(words("ibn_wardan", s, False, m)[s]).endswith(self.YA), s)


class TasalniYaZaida(unittest.TestCase):
    """The yāʾ of 18:70:5, written in every muṣḥaf: the seven keep it in both states, Ibn Dhakwān with khulf, keeping first
    (wafi 197)."""
    S = "18:70:5"

    def test_seven_keep_it(self):
        for r in ("qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi", "hisham", "shuba", "hafs",
                  "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai"):
            self.assertEqual(sorted_wujuh(r, self.S, "ya_zaida_listed"), ["kept_both"], r)
            self.assertTrue(word_of(r, self.S).text.endswith("ي"), r)
        self.assertEqual(word_of("warsh", self.S).text, word_of("hisham", self.S).text)

    def test_ibn_dhakwan_khulf(self):
        w = word_of("ibn_dhakwan", self.S)
        self.assertEqual(rule(w, "ya_zaida_listed").chosen, "kept_both")
        self.assertEqual(sorted(rule(w, "ya_zaida_listed").wujuh), ["dropped", "kept_both"])
        self.assertEqual(w.text, word_of("hisham", self.S).text)
        dropped = word_of("ibn_dhakwan", self.S, choice={f"ya_zaida_listed@{self.S}": "dropped"}).text
        # the check bites: dropping takes the written yāʾ away, and adds none
        self.assertEqual(dropped + "ي", w.text)


@needs.sources
class YaqubZawaid(unittest.TestCase):
    """Yaʿqūb's yāʾāt zawāʾid: the yāʾ dropped in waṣl before a sākin is kept at a stop (idah 155-156), 2:269's with the
    kasrah of the tāʾ (idah 155, budur 55), 22:54 and 50:41 over al-Wāfī's rows (decisions.md, 2026-12-17); the āyah-end yāʾāt
    (idah 176-178); يا عباد فاتقون 39:16 (idah 178, 184)."""
    AT_STOP = ("4:146:14", "6:57:18", "10:103:9", "20:12:7", "27:18:5", "28:30:6", "30:53:3", "37:163:4", "54:5:4",
               "55:24:2", "79:16:4", "81:16:1", "5:3:39", "36:23:6",
               # idah 156 over the farsh rows of wafi 301 and 363, which gave the six the seven's dropping
               # (decisions.md, 2026-12-17: for the three, the Durrah with al-Īḍāḥ is final)
               "22:54:16", "50:41:3")

    def test_kept_at_a_stop_only(self):
        for s in self.AT_STOP:
            for r in YAQUB:
                self.assertEqual(value_at(r, s, "ya_zaida_listed"), "kept_waqf", (r, s))
                self.assertEqual(word(r, s).text.count("ۦ"), word("hafs", s).text.count("ۦ"), (r, s))
                self.assertEqual(stopped(r, s).text.count("ۦ"), 1, (r, s))
            self.assertEqual(stopped("hafs", s).text.count("ۦ"), 0, s)

    def test_yuti_of_al_baqarah(self):
        """2:269 (idah 155, budur 55): Yaʿqūb reads the tāʾ with kasrah in waṣl and keeps the yāʾ at a stop; the rest
        read Ḥafṣ's fatḥah, with no yāʾ at a stop."""
        s = "2:269:6"
        hafs = word("hafs", s).text
        self.assertEqual(hafs.count("َ"), 1)
        for r in YAQUB:
            self.assertEqual(word(r, s).text, hafs.replace("َ", "ِ"), r)
            self.assertEqual(value_at(r, s, "ya_zaida_listed"), "kept_waqf", r)
            self.assertEqual(stopped(r, s).text.count("ۦ"), 1, r)
        for r in ("hafs", "duri_abuamr", "ibn_wardan", "ishaq"):
            self.assertNotIn("ِ", word(r, s).text, r)
            self.assertEqual(stopped(r, s).text.count("ۦ"), 0, r)

    def test_ayah_ends(self):
        for s in ("10:71:33", "12:94:12", "23:98:5", "26:81:4", "39:16:16"):
            for r in YAQUB:
                self.assertEqual(value_at(r, s, "ya_zaida_listed"), "kept_both", (r, s))

    def test_ya_ibadi_of_al_zumar(self):
        """idah 184: Ruways keeps the yāʾ of يا عباد in both states, Rawḥ drops it."""
        self.assertEqual(value_at("ruways", "39:16:15", "ya_zaida_listed"), "kept_both")
        self.assertEqual(value_at("rawh", "39:16:15", "ya_zaida_listed"), "dropped")

    def test_not_the_word_before(self):
        for r in YAQUB:
            self.assertIsNone(rule(word(r, "13:30:27"), "ya_zaida_listed"), r)
            self.assertEqual(value_at(r, "13:30:28", "ya_zaida_listed"), "kept_both", r)


class AyatiAlladhina(unittest.TestCase):
    """Ibn ʿĀmir and Ḥamzah keep the yāʾ of «آياتي الذين» 7:146 sākin; Qālūn opens it (wafi 190)."""
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def text(self, rawi, ref, slot, choice=None):
        return next(w.text for w in self.m.read(rawi, ref, stop=False, choice=choice) if w.slot == slot)

    def test_ayati_alladhina(self):
        """wafi 190: Ibn ʿĀmir and Ḥamzah keep the yāʾ of «آياتي الذين يتكبرون» (7:146) sākin; Qālūn opens it."""
        self.assertFalse(self.text("hisham", "7:146", "7:146:3").endswith("\u064e"))
        self.assertTrue(self.text("qalun", "7:146", "7:146:3").endswith("\u064e"))


class YaZaidaAndNaql(unittest.TestCase):
    """Warsh's kept yāʾ of 2:186 and his naql inside 7:98."""

    def test_ya_zaida_and_naql_inside(self):
        self.assertEqual(nfd_text("warsh", "2:186:9"), nfd("ٱلدَّاعِۦٓ"))
        self.assertEqual(nfd_text("qalun", "2:186:9"), nfd("ٱلدَّاعِ"))
        self.assertEqual(nfd_text("warsh", "7:98:1"), nfd("أَوَامِنَ"))
        self.assertEqual(nfd_text("qalun", "7:98:1"), nfd("أَوۡأَمِنَ"))


class YaZaidaAtStop(unittest.TestCase):
    """Yaʿqūb's مآب 13:36 (idah 176, 179, budur 171), and a yāʾ zāʾidah kept in both states, at the stop."""

    def test_yaqub_maab(self):  # idah 176, 179, budur 171
        self.assertEqual(joined_word("ruways", "13:36:25").text, hafs("13:36:25") + "\u06e6")
        self.assertEqual(joined_word("warsh", "13:36:25").text, hafs("13:36:25"))

    def test_a_zaidah_kept_in_both_states_at_the_stop(self):
        self.assertTrue(joined_word("bazzi", "13:9:5", stop=True).text.endswith("\u06e6"))
        self.assertTrue(joined_word("ruways", "2:40:13", stop=True).text.endswith("\u06e6"))
        self.assertFalse(joined_word("warsh", "13:9:5", stop=True).text.endswith("\u06e6"))


class YaZaidaListedPlaces(unittest.TestCase):
    """The listed yāʾāt zawāʾid (wafi 194-195): 27:36 and 54:8."""

    def test_ya_zaida_places(self):  # ya_zaida_places_not_applied, wafi 194-195
        self.assertIn("\u06e6", joined_word("qalun", "27:36:8").text)
        for r in ("hisham", "rawh"):  # dropped; Rawḥ's at the stop only
            self.assertNotIn("\u06e6", joined_word(r, "27:36:8").text, r)
        self.assertEqual(rule(joined_word("qalun", "54:8:3"), "ya_zaida_listed").chosen, "kept_wasl")
        self.assertIn("\u06e6", joined_word("qalun", "54:8:3").text)
        self.assertNotIn("\u06e6", joined_word("hafs", "54:8:3").text)


if __name__ == "__main__":
    unittest.main()
