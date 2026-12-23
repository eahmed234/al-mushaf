"""Where two sākins meet (the first given a vowel), and what the join of two words keeps of the rasm (decisions.md, "The
same rule in waṣl", 2026-12-16)."""
import unittest

from mushaf_core.ruwat import RUWAT

from . import shared
from .kfgqpc_case import KFGQPCCase, plant
from .needs import sources
from .shared import cached_word, mushaf as m, mushaf, nfc, rule, word, word_nfc


SEAT = {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و",
        "ئ": "ي", "ى": "ي"}


def rasm(text: str) -> str:
    """The rasm letters of a text: seats as their letter, the hamzah on the line and every mark, small letter and kashida
    left out, a dotless yāʾ as ي."""
    return "".join(SEAT.get(c, c) for c in text if "ء" < c <= "ي" and c != "ـ" or c in SEAT)


HIGH_WAW, HIGH_YA, SMALL_WAW, SMALL_YA, SMALL_ALIF = "ࣳ", "ۧ", "ۥ", "ۦ", "ٰ"
# (rāwī, slot, choice or None, the small letter written for the hamzah): one of every kind
KINDS = [
    ("bazzi", "2:13:13", None, HIGH_WAW),          # a wāw on the alif (kinds 3: maḍmūmah then maftūḥah)
    ("susi", "12:76:5", None, HIGH_YA),            # a yāʾ on the alif (kind 4: maksūrah then maftūḥah)
    ("warsh", "2:31:13", {"hamzatayn_kal_kasr@2:31:12": "ibdal_thaniya_ya"}, HIGH_YA),   # a kasr yāʾ on the alif
    ("bazzi", "21:99:4", None, SMALL_YA),          # the second hamzah on the line
    ("susi", "12:5:5", None, SMALL_WAW),           # رؤيا: no seat
    ("susi", "12:43:20", None, SMALL_WAW),
    ("warsh", "9:44:2", None, SMALL_ALIF),         # a kashida: the alif small on it
    ("ibn_jammaz", "70:13:3", None, HIGH_WAW),     # a kashida: the wāw small on it
]


def read_word(rawi, slot, choice=None):
    return word(rawi, slot, False, **(choice or {}))


WHOLE = {HIGH_WAW: "و", SMALL_WAW: "و", HIGH_YA: "ي", SMALL_YA: "ي", SMALL_ALIF: "ا"}


def one_letter(a: str, b: str) -> bool:
    """b is a with one letter added or replaced (what a hamzah written as a letter does to the rasm)."""
    if len(b) == len(a):
        return sum(x != y for x, y in zip(a, b)) == 1
    return len(b) == len(a) + 1 and any(b[:k] + b[k + 1:] == a for k in range(len(b)))


FARSH = {"12:56:9", "12:76:28"}   # (farsh: the first letter, a yāʾ or a nūn, not the hamzah)


def unkept(rawi: str, ref: str) -> list[tuple[str, str]]:
    """(slot, text) of every text the rāwī reads (default and each switch: checks.api `candidates`) whose rasm is Ḥafṣ's with
    one letter added or replaced, where Ḥafṣ's word has a hamzah."""
    from checks.api import candidates
    hafs = {w.slot: w.hafs for w in mushaf().read(rawi, ref, stop=False)}
    out = []
    for slot, texts in candidates(mushaf(), rawi, ref).items():
        h = hafs.get(slot)
        if h and any(c in h for c in "\u0621\u0623\u0625\u0624\u0626\u0654\u0655") and slot not in FARSH:
            out += [(slot, t) for t in sorted(texts) if one_letter(rasm(h), rasm(t))]
    return out


MADDAH = "ٓ"


@sources
class DammAgainstKFGQPC(KFGQPCCase):
    """The first sākin's ḍamm before a hamzat waṣl, checked against KFGQPC over al-Baqarah and al-Nisāʾ
    (tests/kfgqpc_case.py), with the wrong vowel planted at the place."""

    def test_iltiqa_sakinayn_damm_before_hamzat_wasl(self):
        """2:173:13 فَمَنِ ٱضۡطُرَّ: Nāfiʿ and Ibn Kathīr give the first sākin ḍamm (wafi 214); 4:66:8 أَوِ: Abū ʿAmr too (wafi 216)."""
        for r in ("warsh", "qalun", "bazzi", "qunbul"):
            self.assertAgrees(r, "2:173:13")
        self.assertAgrees("duri_abuamr", "4:66:8")
        self.assertAgrees("susi", "4:66:8")
        self.assertAgrees("hafs", "2:173:13")

    def test_planted_twins(self):
        self.assertCaught("warsh", "2:173:13", plant("warsh", "2:173:13", "iltiqa_sakinayn", ["kasr"]))  # Warsh given kasr
        self.assertCaught("qalun", "2:173:13", plant("qalun", "2:173:13", "iltiqa_sakinayn", ["kasr"]))  # the rule's ḍamm out
        self.assertCaught("susi", "4:66:8", plant("susi", "4:66:8", "iltiqa_sakinayn_aw", ["kasr"]))
        self.assertCaught("hafs", "2:173:13", plant("hafs", "2:173:13", "iltiqa_sakinayn", ["damm"]))


@sources
class TanwinAgainstKFGQPC(KFGQPCCase):
    """The tanwīn's vowel, a checked feature (al-Nisāʾ), against KFGQPC, with the other vowel planted at the tanwīn."""

    def test_iltiqa_sakinayn_tanwin_is_a_checked_feature(self):
        """4:49:14 فَتِيلًا ٱنظُرۡ: the tanwīn's ḍamm (Nāfiʿ, wafi 216) is a feature, the text unchanged; KFGQPC's Warsh prints it on the
        next word's alif (اُ۟نظُرْ), and the check reads it there (ruled 2026-12-01). Ḥafṣ and al-Bazzī print no vowel: not compared."""
        from .shared import kfgqpc_check as check  # checks.api.check, once per process while nothing is patched
        w = self.m.read("warsh", "4:49", stop=False)[13]
        self.assertEqual((w.slot, w.text), ("4:49:14", w.hafs))
        self.assertEqual([(r.cat, r.chosen, r.text_visible) for r in w.rules], [("iltiqa_sakinayn_tanwin", "damm", False)])
        tested = {r: [(t[1], t[4]) for t in check(r, 4, self.m)["tanwin"] if t[1] == "4:49:14"] for r in ("warsh", "qalun", "susi", "hafs", "bazzi")}
        self.assertEqual(tested, {"warsh": [("4:49:14", "damm")], "qalun": [("4:49:14", "damm")], "susi": [("4:49:14", "kasr")],
                                  "hafs": [], "bazzi": []})
        self.assertNotIn("4:50:1", self.diffs("warsh", 4))
        # the default wajh is the vowel KFGQPC prints on the next word's alif (not only one of the wujūh)
        from checks.kfgqpc import wasl_vowel

        from .shared import kfgqpc_word
        for r in ("warsh", "qalun", "susi", "duri_abuamr"):
            w = next(w for w in self.m.read(r, "4:49", stop=False) if w.slot == "4:49:14")
            self.assertEqual([x.chosen for x in w.rules if x.cat == "iltiqa_sakinayn_tanwin"],
                             [wasl_vowel(kfgqpc_word(r, "4:50:1"))], r)

    def test_planted_twins(self):
        """Warsh given kasr, al-Sūsī given ḍamm at 4:49:14: the wujūh checks.api compares with KFGQPC's vowel no longer hold it."""
        from checks.api import tanwin_features
        from checks.kfgqpc import wasl_vowel

        from .shared import kfgqpc_word
        for r, wrong in (("warsh", "kasr"), ("susi", "damm")):
            want = wasl_vowel(kfgqpc_word(r, "4:50:1"))
            self.assertIn(want, tanwin_features(self.m, r, "4:49")["4:49:14"], r)
            with plant(r, "4:49:14", "iltiqa_sakinayn_tanwin", [wrong]) as m:
                self.assertNotIn(want, tanwin_features(m, r, "4:49")["4:49:14"], r)


class BeforeAFarshWasl(unittest.TestCase):
    """A sākin before a hamzat waṣl that only the farsh makes (wafi 292): the nūn of أَنۡ 20:77 and 26:52 takes kasr for those
    who read the next word with a hamzat waṣl, and stays sākin for those who read a hamzat qaṭʿ."""

    def test_kasr(self):
        from mushaf_model.api import Mushaf
        m = Mushaf()

        def text(rawi, slot):
            su, ay = slot.split(":")[:2]
            return next(w for w in m.read(rawi, f"{su}:{ay}") if w.slot == slot).text
        for s in ("20:77:5", "26:52:4"):
            for r in ("qalun", "bazzi", "ibn_wardan"):
                self.assertTrue(text(r, s).endswith("\u0650"), (r, s))
            for r in ("hafs", "susi"):
                self.assertTrue(text(r, s).endswith("\u06e1"), (r, s))
        self.assertTrue(text("ibn_wardan", "5:32:1").endswith("\u0650"))  # Abū Jaʿfar's من اجل (idah 239)
        self.assertTrue(text("rawh", "5:32:1").endswith("\u06e1"))


class IltiqaSakinayn(unittest.TestCase):
    """Iltiqāʾ al-sākinayn (wafi 213-216, idah 206): a final sākin before a hamzat waṣl that opens with ḍamm, whose third
    letter has a lāzim ḍamm; at the places of sūrahs 1-6."""
    HAFS = {"2:173:13": "iltiqa_sakinayn", "4:66:5": "iltiqa_sakinayn", "4:66:8": "iltiqa_sakinayn_aw",
            "5:3:51": "iltiqa_sakinayn", "5:49:1": "iltiqa_sakinayn", "5:117:8": "iltiqa_sakinayn", "6:10:1": "iltiqa_sakinayn",
            "6:145:30": "iltiqa_sakinayn", "6:65:21": "iltiqa_sakinayn_tanwin", "6:99:32": "iltiqa_sakinayn_tanwin"}

    HAFS_1_6 = {**HAFS, "4:49:14": "iltiqa_sakinayn_tanwin"}

    def test_the_places_of_sura_1_to_6(self):
        for slot, cat in self.HAFS.items():
            self.assertIsNotNone(rule(cached_word("hafs", slot), cat), (slot, cat))
        # exactly these: no other word of sūrahs 1-6 carries an iltiqāʾ rule for Ḥafṣ
        got = {w.slot: r.cat for s in range(1, 7) for w in m().read("hafs", str(s), stop=False) for r in w.rules
               if r.cat.startswith("iltiqa")}
        self.assertEqual(got, self.HAFS_1_6)
        w = cached_word("hafs", "4:66:5")
        self.assertEqual([r.cat for r in w.rules if r.cat.startswith("iltiqa")], ["iltiqa_sakinayn"])

    def test_the_excluded_kinds_do_not_fire(self):
        # the first condition: a hamzat waṣl that opens with fatḥ (the article) is not one (wafi 215): قل الروح 17:85
        self.assertFalse([r for r in cached_word("hafs", "17:85:4").rules if r.cat.startswith("iltiqa")])
        # an ʿāriḍ ḍamm (wafi 215): أَنِ ٱمۡشُواْ 38:6
        self.assertFalse([r for r in cached_word("hafs", "38:6:4").rules if r.cat.startswith("iltiqa")])

    def test_the_transform_sets_the_vowel(self):
        # wafi 214: ḍamm for Nāfiʿ, Ibn Kathīr, Ibn ʿĀmir, al-Kisāʾī; kasr for Ḥamzah, ʿĀṣim, Abū ʿAmr
        self.assertEqual(cached_word("qalun", "2:173:13").text, "فَمَنُ")
        self.assertEqual(cached_word("hafs", "2:173:13").text, "فَمَنِ")
        self.assertEqual(cached_word("susi", "4:66:8").text, "أَوُ")  # Abū ʿAmr's ḍamm in أو (wafi 216)
        self.assertEqual(cached_word("hafs", "4:66:8").text, "أَوِ")

    def test_the_tables_rows(self):
        from mushaf_core.ruwat import RUWAT
        # wafi 214: kasr for Ḥamzah, ʿĀṣim, Abū ʿAmr; idah 206: Yaʿqūb kasr. Exactly these eight read kasr alone at 2:173:13
        kasr = sorted(r for r in RUWAT if (x := rule(cached_word(r, "2:173:13"), "iltiqa_sakinayn")) and list(x.wujuh) == ["kasr"])
        self.assertEqual(kasr, sorted(["hafs", "shuba", "khalaf_an_hamzah", "khallad", "duri_abuamr", "susi", "ruways", "rawh"]))
        # idah 206: Yaʿqūb's kasr in قل (قُلِ ٱدۡعُواْ 17:110, 7:195)
        for s in ("17:110:1", "7:195:20"):
            self.assertEqual(list(rule(cached_word("ruways", s), "iltiqa_sakinayn_qul").wujuh), ["kasr"], s)
        self.assertEqual(list(rule(cached_word("ruways", "4:66:8"), "iltiqa_sakinayn_aw").wujuh), ["damm"])
        self.assertEqual(list(rule(cached_word("ibn_dhakwan", "6:65:21"), "iltiqa_sakinayn_tanwin").wujuh), ["kasr"])
        self.assertEqual(list(rule(cached_word("hisham", "6:65:21"), "iltiqa_sakinayn_tanwin").wujuh), ["damm"])
        # Ibn Dhakwān's two khulf places are listed entries (wafi 216); the tanwīn of other places is his kasr
        self.assertEqual(list(rule(cached_word("ibn_dhakwan", "7:49:7"), "iltiqa_sakinayn_tanwin").wujuh), ["damm", "kasr"])
        self.assertEqual(list(rule(cached_word("ibn_dhakwan", "14:26:5"), "iltiqa_sakinayn_tanwin").wujuh), ["damm", "kasr"])


class KeptLetter(unittest.TestCase):
    """Where a hamzah read in waṣl as a wāw, a yāʾ or an alif has no such letter in the rasm, the written letter stays and the
    small letter goes on it, as the stop forms write it:

      - two hamzahs across words, the second made a wāw or yāʾ (wafi 96; and Warsh's yāʾ of 2:31, 24:33, wafi 93-94): its
        alif kept with U+08F3 / U+06E7 over it, the vowel on the alif; a second hamzah on the line (ءَالِهَةٗ 21:99, ءَايَةٗ
        26:4) a small own-base yāʾ (U+06E6) with its vowel;
      - a sākin hamzah with no seat made a madd letter (al-Sūsī's رؤيا, wafi 99-100; Abū Jaʿfar merges it: test_idgham_saghir):
        a small wāw (U+06E5); on a kashida (يستأذن, تؤوي: Warsh, al-Sūsī, Abū Jaʿfar) a small alif or high wāw on the kashida.

    The reading does not change: only how it is written. No Arabic is typed here: words come from the spine and the engine."""

    def test_rasm_of_a_word(self):
        """The helper: the alif of أ and the seat of ؤ are letters, the hamzah on the line none."""
        self.assertEqual(rasm(word("hafs", "2:13:13").hafs), "الا")
        self.assertEqual(rasm(word("hafs", "21:99:4").hafs), "الهة")

    def test_each_kind(self):
        for rawi, slot, choice, small in KINDS:
            w = read_word(rawi, slot, choice)
            self.assertEqual(rasm(w.text), rasm(w.hafs), (rawi, slot))
            self.assertIn(small, w.text, (rawi, slot))

    def test_the_whole_letter_is_caught(self):
        """The broken input: the hamzah written as the whole letter, a rasm letter added or replaced."""
        for rawi, slot, choice, small in KINDS:
            w = read_word(rawi, slot, choice)
            old = w.text.replace(small, WHOLE[small])
            self.assertTrue(one_letter(rasm(w.hafs), rasm(old)), (rawi, slot, old))


class EveryReading(unittest.TestCase):
    """Every text the twenty ruwāt read at the hamzah words of these passages keeps the rasm."""
    REFS = ("12", "21:99", "26:4", "9:44", "70:13", "2:13", "2:31")

    def test_kept(self):
        bad = [(r, *x) for r in RUWAT for ref in self.REFS for x in unkept(r, ref)]
        self.assertEqual(bad, [])


class NoMaddOnTheSmallLetter(unittest.TestCase):
    """The small letter over a kept seat writes the seat's reading, its vowel on the seat: it is no madd letter, so no madd
    rule puts a maddah on it. al-Dūrī's 2:235:10, a yāʾ on the alif before a sākin wāw."""

    def test_no_maddah(self):
        for rawi, slot in (("duri_abuamr", "2:235:10"), ("susi", "12:76:5"), ("bazzi", "2:13:13")):
            w = read_word(rawi, slot)
            self.assertNotIn(MADDAH, w.text, (rawi, slot))

    def test_a_madd_letter_takes_it(self):
        """The contrast: the small yāʾ that is a madd letter, Warsh's ibdāl before a sākin (wafi 93-94), has its maddah."""
        w = read_word("warsh", "26:187:6", {"hamzatayn_kal_kasr": "ibdal_thaniya"})
        self.assertIn(HIGH_YA, w.text)
        self.assertIn(MADDAH, w.text)


class FamanudtirraNun(unittest.TestCase):
    """2:173:13, 5:3:51, 6:145:30, 16:115:13 (idah 206 fn 3, budur 44): Abū Jaʿfar's ḍamm of the nūn stays before the ṭāʾ he
    reads with kasr, whose ḍamm is the lāzim one."""
    PLACES = ("2:173:13", "5:3:51", "6:145:30", "16:115:13")
    WANT = {(s, r): t for s in PLACES for r, t in (("ibn_wardan", "فَمَنُ"), ("ibn_jammaz", "فَمَنُ"), ("ishaq", "فَمَنُ"),
                                                   ("rawh", "فَمَنِ"), ("hafs", "فَمَنِ"))}

    def test_the_engine_writes_the_page(self):
        for (s, r), want in self.WANT.items():
            self.assertEqual(word_nfc(r, s), nfc(want), f"{r} {s}")

    def test_without_the_listed_word_the_letters_give_kasr(self):
        """The planted fault: the ʿāriḍ kasr not listed, his word asks no ḍamm and the nūn keeps its kasr."""
        with shared.planted({"statements/lexicon.yaml": lambda t: t["iltiqa_arid_kasr"].update(words=[])}) as m:
            for s in self.PLACES:
                self.assertEqual(word_nfc("ibn_wardan", s, m), nfc("فَمَنِ"), s)
                self.assertEqual(word_nfc("ishaq", s, m), word_nfc("ishaq", s), s)   # (his ḍamm is the word's own)


if __name__ == "__main__":
    unittest.main()
