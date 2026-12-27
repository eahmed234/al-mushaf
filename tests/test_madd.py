"""The madd letter and its length: where a madd before a hamzah is munfaṣil and what names it, the madd before a changed
hamzah, the līn, the lāzim, and the sign over each. No Arabic of the books is typed here."""
import re
import unicodedata
import unittest
from pathlib import Path

from mushaf_core.ruwat import RUWAT
from mushaf_model import relations
from mushaf_model.sources import RUWAT as QURRA_RUWAT
from render import madd_place as P

from . import needs, shared
from .needs import sources
from .shared import (chosen, joined_word, mushaf as m, mushaf, nfc, nfd, nfd_text, planted, rule, rules_at,
                     sorted_wujuh, word, word_nfc, word_of, words)


WARSH = ("2:186:9", "17:62:8", "20:93:2", "27:28:4", "35:26:7", "36:23:15", "50:14:9", "54:6:5", "54:18:6", "54:30:4", "67:18:8")
MADDAH, PAUSES = "\u0653", {chr(c) for c in range(0x06D6, 0x06DC)}
SURAHS = (5, 10, 11, 17, 20, 26, 27, 35, 36, 50, 54, 67)
MADD = "\u0627\u0648\u0649\u064a\u06e5\u06e6"   # alif, wāw, yāʾ, the small two (not an opening's letter)
HAMZAHS = tuple("\u0621\u0622\u0623\u0625")
NAMES = {"munfasil", "silah_mim_hamza"}


def unnamed(ws: list[tuple[str, str, set[str]]]) -> list[str]:
    """The words whose text ends with a madd letter under a maddah, a hamzah opening the next, and name no madd for it. `ws`: (slot,
    text, its rules' keys) of words read on, the last only for the one before it."""
    def lengthened(t: str) -> bool:
        t = t.rstrip("".join(PAUSES))
        base = next((c for c in reversed(t) if not unicodedata.combining(c)), "")
        return base in MADD and MADDAH in t[t.rindex(base):]
    return [s for (s, t, keys), (_, nxt, _) in zip(ws, ws[1:]) if lengthened(t) and nxt[:1] in HAMZAHS and not keys & NAMES]


def _keys(rawi, ref, stop=None, m=None) -> dict:
    return {k: list(v) for k, v in (m or mushaf()).choices(rawi, ref, stop).items()}


def ayah(slot):
    return slot.rsplit(":", 1)[0]


def choices(r, slot):
    return mushaf().choices(r, ayah(slot))


def text(r, slot, ch=None):
    return unicodedata.normalize("NFD", word(r, slot, **ch or {}).text)


MADDAH = "\u0653"


def short(t):
    """The word without its last maddah."""
    i = t.rindex(MADDAH)
    return t[:i] + t[i + 1:]


def stop_forms(r, slot, m=None):
    """The word's keys at a stop on it, and label → the word at each of its stop forms, the default first."""
    keys = (m or mushaf()).choices(r, slot, stop=True)
    forms = {x: words(r, slot, True, m, waqf=x)[slot] for x in keys.get("waqf", ())}
    if not forms:
        w = words(r, slot, True, m)[slot]
        forms = {w.waqf: w}
    return keys, {x: unicodedata.normalize("NFD", w.text) for x, w in forms.items()}


SUKUN = "\u06e1"
SHADDA = "\u0651"
M = shared.mushaf()


class YaTanbih(unittest.TestCase):
    """The yāʾ and hāʾ of tanbīh are munfaṣil only (wafi 73, budur 28, 65); هَٰٓؤُلَآءِ keeps the muttaṣil of its last alif."""

    def test_text_unchanged(self):
        from mushaf_core.spine import words

        from .shared import same_as_kfgqpc
        for rawi in ("qalun", "warsh", "khalaf_an_hamzah", "hafs"):
            w = word_of(rawi, "12:4:5", stop=False)
            self.assertIn("munfasil", chosen(w))
            self.assertNotIn("muttasil", chosen(w))
            if rawi == "khalaf_an_hamzah":   # (no KFGQPC print: his munfaṣil keeps Ḥafṣ's maddah, the text is Ḥafṣ's)
                self.assertEqual(w.text, words()["12:4:5"])
            else:                            # KFGQPC's word (Qālūn's qaṣr drops the maddah)
                self.assertTrue(same_as_kfgqpc(w.text, rawi, "12:4:5"), (rawi, w.text))

    def test_munfasil_only(self):
        """يَٰٓأَيُّهَا 2:21:1, يَٰٓأَبَتِ 12:4:5, هَٰٓأَنتُمۡ 3:66:1 carry the munfaṣil and no
        muttaṣil; هَٰٓؤُلَآءِ 2:31:12 both (the alif of أولاء, budur 28); جَآءَ a plain muttaṣil (6:160:2)."""
        for s in ("2:21:1", "12:4:5", "3:66:1"):
            c = chosen(word_of("hafs", s, stop=False))
            self.assertIn("munfasil", c, s)
            self.assertNotIn("muttasil", c, s)
        c = [r.cat for r in word_of("hafs", "2:31:12", stop=False).rules]
        self.assertEqual(c.count("muttasil"), 1)
        self.assertIn("munfasil", c)
        self.assertIn("muttasil", chosen(word_of("hafs", "6:160:2", stop=False)))


class OpenedYaIdafa(unittest.TestCase):
    """No munfaṣil on a yāʾ al-iḍāfah the rāwī opens (wafi 74, 185)."""

    def test_opened_ya_has_no_munfasil(self):
        w = word_of("qalun", "6:161:4")
        self.assertNotIn("\u0653", w.text)  # opened: رَبِّيَ, no maddah
        self.assertIsNone(rule(w, "munfasil"))
        self.assertNotIn("munfasil", m().choices("qalun", "6:161"))
        self.assertIsNotNone(rule(word_of("hafs", "6:161:4"), "munfasil"))  # Ḥafṣ's sākin yāʾ keeps it

    def test_khulf_follows_the_choice(self):
        key = "ya_idafa_kasr@41:50:19"
        self.assertIsNone(rule(word_of("qalun", "41:50:19"), "munfasil"))
        self.assertIsNotNone(rule(word_of("qalun", "41:50:19", {key: "sukun"}), "munfasil"))


@needs.sources
class Named(unittest.TestCase):
    """The munfaṣil named on a letter the rāwī reads where Ḥafṣ does not: a hāʾ's ṣilah, a yāʾ of the muṣḥaf's margin kept, a
    yāʾ al-iḍāfah left sākin, before a hamzah that opens the next word (wafi 74, idah 83). The ṣilah of the plural mīm has a
    key of its own for that madd (`silah_mim_hamza`). No Arabic word is typed here: words come from the engine by slot."""

    def test_warsh(self):
        for s in WARSH:
            w = word("warsh", s, False)
            r = rule(w, "munfasil")
            self.assertEqual((r.chosen, r.wujuh), ("ishba", {"ishba": ["wafi 74"]}), s)
            self.assertIn(MADDAH, w.text, s)

    def test_each_his_own_length(self):
        for r, s, want in (("ibn_dhakwan", "27:28:4", "tawassut"), ("shuba", "10:72:8", "tawassut"), ("khallad", "67:28:7", "ishba"),
                           ("ruways", "67:18:8", "qasr"), ("hisham", "20:30:2", "tawassut"), ("bazzi", "2:37:7", "qasr")):
            self.assertEqual(rule(word(r, s, False), "munfasil").chosen, want, (r, s))
        got = {v: word("qalun", "17:62:8", False, munfasil=v) for v in ("qasr", "tawassut")}
        self.assertEqual([MADDAH in w.text for w in got.values()], [False, True])
        self.assertEqual([rule(w, "munfasil").chosen for w in got.values()], list(got))

    def test_none_where_he_opens_or_drops_it(self):
        for r, s in (("hafs", "10:72:8"), ("warsh", "10:72:8"), ("hafs", "67:18:8"), ("qalun", "27:28:4")):
            self.assertIsNone(rule(word(r, s, False), "munfasil"), (r, s))

    def test_the_mim_has_its_own(self):
        w = word("warsh", "2:6:6", False)
        self.assertIsNotNone(rule(w, "silah_mim_hamza"))
        self.assertIsNone(rule(w, "munfasil"))

    def test_no_sign_without_a_name(self):
        for r in RUWAT:
            for n in SURAHS:
                ws = [(w.slot, w.text or "", {x.cat for x in w.rules}) for w in mushaf().read(r, str(n), None, False)]
                self.assertEqual(unnamed(ws), [], (r, n))

    def test_a_sign_with_no_name_is_found(self):
        """The broken input: the rule off the word."""
        w = word("warsh", "67:18:8", False)
        keys = {x.cat for x in w.rules}
        nxt = ("67:19:1", word("warsh", "67:19:1", False).text, set())
        self.assertEqual(unnamed([(w.slot, w.text, keys), nxt]), [])
        self.assertEqual(unnamed([(w.slot, w.text, keys - {"munfasil"}), nxt]), [w.slot])


@sources
class MaddKeySites(unittest.TestCase):
    """The three madd keys that change no text: madd_arid (at a stop), lin_hamz and madd_lazim_haraka, read through `choices`.
    For each a passage that does not have it."""

    def test_arid_at_the_stop(self):
        for rawi in ("warsh", "qalun"):
            self.assertEqual(_keys(rawi, "1")["madd_arid"], ["ishba", "tawassut", "qasr"], rawi)
        self.assertNotIn("madd_arid", _keys("warsh", "1", stop=False))   # (a passage read on has no stop)
        self.assertNotIn("madd_arid", _keys("hafs", "1:2-3", stop=False))

    ARID = ["ishba", "tawassut", "qasr"]
    YA, WAD = "ya_idafa_other@6:162:5", "ya_zaida_listed@89:9:5"

    def arid(self, rawi, slot, nth=None, m=None, **ch):
        """The word stopped on has the rule of the ʿāriḍ. `nth`: the rāwī's farsh reading there, the default first."""
        m = m or mushaf()
        if nth is not None:
            ch[f"farsh:{slot}"] = list(m.farsh_texts(rawi, slot))[nth]
        return "madd_arid" in chosen(words(rawi, slot, True, m, **ch)[slot])

    def test_no_arid_before_a_letter_always_sakin(self):
        """A last letter sākin joined too: the madd is lāzim, the full length alone (wafi 79, budur 113, ghayth-2 16, on 6:162:5;
        idah 353 on 39:56:4). With a fatḥah that only the stop takes off, the three lengths."""
        for r in ("qalun", "ibn_wardan", "ibn_jammaz"):
            self.assertNotIn("madd_arid", _keys(r, "6:162:5", True), r)
        for r in ("hafs", "bazzi", "ishaq", "rawh"):
            self.assertEqual(_keys(r, "6:162:5", True)["madd_arid"], self.ARID, r)
        self.assertEqual(_keys("ibn_jammaz", "39:56:4", True)["madd_arid"], self.ARID)
        # one word with both ways: the way read says
        self.assertEqual([self.arid("warsh", "6:162:5", **{self.YA: v}) for v in ("sukun", "opened")], [False, True])
        self.assertEqual([self.arid("ibn_wardan", "39:56:4", n) for n in (0, 1)], [True, False])

    def test_no_arid_where_no_madd_letter_is_before_a_vowelled_last(self):
        """The same condition elsewhere: Abū Jaʿfar's rāʾ sākin and light, its madd lāzim (idah 215, budur 50, 57); the nūn of
        3:144:10 and 21:34:7, sākin for all twenty; the yāʾ kept sākin at 43:68:1, itself the madd letter the word ends in. The
        ʿāriḍ is of a vowelled letter the stop makes sākin (wafi 79)."""
        for r, slot in (("ibn_wardan", "2:233:23"), ("ibn_jammaz", "2:282:112"), ("hafs", "3:144:10"), ("warsh", "21:34:7"),
                        ("qalun", "43:68:1"), ("ruways", "43:68:1")):
            self.assertNotIn("madd_arid", _keys(r, slot, True), (r, slot))
        for r in ("hafs", "bazzi"):     # (the yāʾ dropped: the dāl has a kasrah)
            self.assertEqual(_keys(r, "43:68:1", True)["madd_arid"], self.ARID, r)

    def test_planted_the_ya_with_a_fathah(self):
        """The planted fault: Qālūn's yāʾ opened, and Ibn Wardān's second yāʾ typed with a fatḥah, are stops with three."""
        def opened(rows):
            row, = (x for x in rows if x["where"].get("place") == ["6:162:5"] and "qalun" in x["values"])
            row["values"]["qalun"] = ["opened"]

        def fathah(t):
            g = t["39:56:4"]["groups"][1]
            g["text"] = g["text"][:-1] + "\u064e"
        with planted({"statements/ya_idafa.yaml": opened, "farsh_text/039.yaml": fathah}) as m:
            self.assertEqual(_keys("qalun", "6:162:5", True, m)["madd_arid"], self.ARID)
            self.assertTrue(self.arid("ibn_wardan", "39:56:4", 1, m))

    ZAIDA = [("bazzi", "13:9:5"), ("rawh", "13:9:5"), ("ruways", "2:40:13"), ("rawh", "13:30:28"), ("qunbul", "12:66:6"),
             ("hisham", "7:195:24"), ("duri_kisai", "27:18:5"), ("abul_harith", "30:53:3")]

    def test_no_arid_where_the_ya_zaidah_is_kept(self):
        """The yāʾ kept at the stop is the word's last letter, a madd letter: the stop makes no letter sākin (wafi 79-80). Ḥafṣ drops
        it: his last letter is the one before, with a kasrah, and he has the three lengths."""
        for r, slot in self.ZAIDA:
            self.assertNotIn("madd_arid", _keys(r, slot, True), (r, slot))
            self.assertEqual(_keys("hafs", slot, True)["madd_arid"], self.ARID, slot)

    def test_each_stop_of_the_ya_zaidah_has_its_own(self):
        """Qunbul's two stops at 89:9:5: kept, no ʿāriḍ; dropped, the three, and the ways of the stop name them."""
        def ways(v):
            w = mushaf().stop_ways("qunbul", "89:9:5", {self.WAD: v})
            return w and [length for end, length in w.ways if end == "sukun"]
        self.assertEqual([self.arid("qunbul", "89:9:5", **{self.WAD: v}) for v in ("kept_both", "kept_wasl")], [False, True])
        self.assertEqual([ways(v) for v in ("kept_both", "kept_wasl")], [None, self.ARID])
        for v in self.ARID:
            w = words("qunbul", "89:9:5", True, **{self.WAD: "kept_wasl", "madd_arid": v})["89:9:5"]
            self.assertEqual(chosen(w)["madd_arid"], v)

    def test_a_word_that_ends_in_an_alif_not_read_is_as_it_was(self):
        """An alif written for a tanwīn has no ʿāriḍ before it."""
        for r in ("hafs", "warsh", "khallad"):
            self.assertNotIn("madd_arid", _keys(r, "4:1:28", True), r)

    def test_planted_the_ya_zaidah_dropped(self):
        """The planted fault: al-Bazzī's yāʾ dropped at 13:9:5 is a stop with three."""
        def dropped(rows):
            for x in rows:
                if "13:9:5" in x["where"].get("place", []) and "bazzi" in x["values"]:
                    x["values"]["bazzi"] = ["dropped"]
        with planted({"statements/ya_zaida.yaml": dropped}) as m:
            self.assertEqual(_keys("bazzi", "13:9:5", True, m)["madd_arid"], self.ARID)

    def test_no_arid_where_the_waw_before_a_silent_alif_ends_the_word(self):
        """The last letter read is the madd letter, the alif after it silent: the stop makes nothing sākin (wafi 79-80). A plural's
        wāw, a verb's own, and the small alif of 2:275:3."""
        for r in RUWAT:
            for slot in ("2:14:5", "2:13:4", "18:110:14", "12:86:3", "2:275:3"):
                self.assertNotIn("madd_arid", _keys(r, slot, True), (r, slot))
        self.assertFalse(self.arid("qalun", "30:39:5"))     # (his farsh: the wāw sākin)

    # a vowelled letter before a silent alif, a madd letter before it
    SILENT = [("hafs", "11:68:7"), ("hafs", "25:38:2"), ("khallad", "33:66:11"), ("khallad", "33:10:16"), ("khallad", "76:15:8"),
              ("hafs", "76:16:1")]

    def lengths(self, rawi, slot, m=None):
        w = (m or mushaf()).stop_ways(rawi, slot)
        return w and [length for end, length in w.ways if end == "sukun"]

    def test_a_vowelled_letter_before_a_silent_alif_keeps_the_three(self):
        """The stop takes that letter's vowel, and the ways of the stop name the three lengths before it."""
        for r, slot in self.SILENT:
            self.assertEqual(self.lengths(r, slot), self.ARID, (r, slot))

    def test_planted_the_letter_after_the_waw(self):
        """The planted faults: Qālūn's 30:39:5 typed with a vowelled nūn for the silent alif has the three; Khallād's 33:66:11
        typed without its last lām, a word that ends in the wāw and the silent alif, has none."""
        def nun(t):
            g = t["30:39:5"]["groups"][0]
            g["text"] = g["text"][:-2] + "\u0646\u064e"

        def waw(t):
            g, = (g for g in t["33:66:11"]["groups"] if "khallad" in g["readers"])
            g["text"] = g["text"].replace("\u0644\u064e\u0627", "\u0627")
        with planted({"farsh_text/030.yaml": nun, "farsh_text/033.yaml": waw}) as m:
            self.assertTrue(self.arid("qalun", "30:39:5", m=m))
            self.assertIsNone(self.lengths("khallad", "33:66:11", m))

    def test_a_listed_place(self):
        """Warsh's listed līn is a key of its own with two values, by its row of the data (wafi 83)."""
        self.assertEqual(_keys("warsh", "7:20")["lin_hamz@7:20:10"], ["qasr", "tawassut"])

        def unlisted(rows):
            return [r for r in rows if "7:20:10" not in r["where"].get("place", [])]
        with planted({"statements/lin_hamz.yaml": unlisted}) as m:
            self.assertNotIn("lin_hamz@7:20:10", _keys("warsh", "7:20", m=m))

    def test_lazim_haraka_in_the_openings_and_not_at_a_stop(self):
        self.assertEqual(_keys("ibn_wardan", "29:1-2")["madd_lazim_haraka"], ["ishba"])
        self.assertIn("madd_lazim_haraka", _keys("hafs", "3:1", False))
        self.assertNotIn("madd_lazim_haraka", _keys("hafs", "3:1", True))


class MunfasilSilahAndInner(unittest.TestCase):
    """The ṣilah's wāw or yāʾ before a hamzah is a munfaṣil (wafi 74: «وأمره إلى الله», «به أن»); so are the yāʾ of the
    vocative (wafi 73: «يا أيها») inside one written word. The qaṣr wajh drops the maddah."""

    def test_silah_letters(self):
        self.assertEqual(nfd_text("qalun", "2:26:37", {"munfasil": "qasr"}), nfd("بِهِۦ"))
        self.assertEqual(nfd_text("qalun", "2:26:4", {"munfasil": "qasr"}), nfd("يَسۡتَحۡيِۦ"))
        self.assertEqual(nfd_text("qalun", "2:26:37", {"munfasil": "tawassut"}), nfd("بِهِۦٓ"))

    def test_vocative(self):
        self.assertEqual(nfd_text("qalun", "2:21:1", {"munfasil": "qasr"}), nfd("يَٰأَيُّهَا"))
        self.assertEqual(nfd_text("hafs", "2:21:1"), nfd("يَٰٓأَيُّهَا"))

    def test_vocative_and_tanbih(self):
        """The yāʾ of the vocative and the hāʾ of tanbīh inside one word (budur 28: a munfaṣil): the qaṣr drops their maddah.
        يَٰٓـَٔادَمُ is 2:33:2. At هَٰٓؤُلَآءِ 2:31:12 every rāwī with the munfaṣil's
        qaṣr also changes the hamzah before إِن (two hamzahs across words), so only the part before that hamzah
        is asserted: the munfaṣil's maddah gone, the muttaṣil's kept."""
        self.assertEqual(nfd_text("qalun", "2:33:2", {"munfasil": "qasr"}), nfd("يَٰـَٔادَمُ"))
        for r in ("qalun", "bazzi"):
            self.assertTrue(nfd_text(r, "2:31:12", {"munfasil": "qasr"} if r == "qalun" else None).startswith(nfd("هَٰؤُلَآ")), r)

    def test_planted_twins_untouched(self):
        """A dagger alif with a maddah inside a word that is not a vocative or tanbīh (ٱلۡمَلَٰٓئِكَةِ 2:31:8: a muttaṣil) keeps it
        under the qaṣr; so do the words around (فَقَالَ 2:31:9)."""
        self.assertEqual(nfd_text("qalun", "2:31:8", {"munfasil": "qasr"}), nfd("ٱلۡمَلَٰٓئِكَةِ"))
        self.assertEqual(nfd_text("qalun", "2:31:9", {"munfasil": "qasr"}), nfd("فَقَالَ"))
        self.assertNotIn("munfasil", [r.cat for r in rules_at("qalun", "2:31:8")])

    def test_a_silah_not_before_a_hamzah_has_no_munfasil(self):
        self.assertIn("munfasil", [r.cat for r in rules_at("qalun", "2:26:37")])    # بِهِۦٓ إِلَّا
        self.assertNotIn("munfasil", [r.cat for r in rules_at("qalun", "2:26:30")])  # بِهِۦ كَثِيرٗا


@needs.sources
class BeforeAnEasedHamzah(unittest.TestCase):
    """Before a hamzah eased, the madd then the qaṣr (`muttasil_tashil`; wafi 94-95, idah 112-113)."""
    PLACES = {"ibn_wardan": ("2:40:2", "3:146:1", "33:4:12"), "ibn_jammaz": ("2:40:2", "65:4:1"),
              "qalun": ("2:31:12", "46:32:14"),
              "bazzi": ("4:22:7", "11:71:7"), "warsh": ("33:4:12", "65:4:12")}

    def test_the_madd_then_the_qasr_by_one_key(self):
        for r, slots in self.PLACES.items():
            for s in slots:
                full = "ishba" if r == "warsh" else "tawassut"
                self.assertEqual(list(choices(r, s)["muttasil_tashil"]), [full, "qasr"], (r, s))
                self.assertEqual(text(r, s, {"muttasil_tashil": "qasr"}), short(text(r, s)), (r, s))

    def test_no_key_where_the_hamzah_is_kept(self):
        """A muttaṣil with its hamzah has its one length; so has the hāʾ of tanbīh before an eased hamzah (wafi 236-237:
        a munfaṣil), and the alif put between two hamzahs."""
        for r, s in (("ibn_wardan", "2:5:1"), ("qalun", "3:66:1"), ("duri_abuamr", "3:66:1"), ("qalun", "2:6:4"),
                     ("qunbul", "33:4:12")):
            self.assertNotIn("muttasil_tashil", choices(r, s), (r, s))

    def test_its_rule_is_a_muttasil_with_a_choice_of_its_own(self):
        """The category stays the muttaṣil's; a choice of the muttaṣil's own key does not reach it (the planted fault:
        read by the category it would, and the qaṣr be lost)."""
        for ch, v in ((None, "tawassut"), ({"muttasil": "tawassut", "muttasil_tashil": "qasr"}, "qasr")):
            w = word("ibn_wardan", "2:40:2", **ch or {})
            self.assertEqual([(r.cat, r.chosen) for r in w.rules if r.table == "madd_mughayyar"], [("muttasil", v)])

    def test_the_same_word_with_its_hamzah(self):
        """The contrast: Ḥafṣ keeps the hamzah of the first place, and has the muttaṣil's one length."""
        self.assertNotIn("muttasil_tashil", choices("hafs", "2:40:2"))


@needs.sources
class BeforeADroppedHamzah(unittest.TestCase):
    """Before a hamzah dropped, the munfaṣil's length then the madd (`muttasil_isqat`)."""

    def test_the_munfasils_length_then_the_madd(self):
        for r in ("qalun", "bazzi", "duri_abuamr", "susi"):
            self.assertEqual(list(mushaf().choices(r, "11:40")["muttasil_isqat"]), ["as_munfasil", "tawassut"], r)
            self.assertNotIn(MADDAH, text(r, "11:40:3",
                                           {"munfasil": "qasr"} if r in ("qalun", "duri_abuamr") else None), r)
            self.assertIn(MADDAH, text(r, "11:40:3", {"muttasil_isqat": "tawassut"}), r)

    def test_with_the_munfasils_tawassut_the_madd_alone(self):
        """wafi 95: Qālūn and al-Dūrī have three ways and not four."""
        for r in ("qalun", "duri_abuamr"):
            got = {text(r, "11:40:3", {"munfasil": "tawassut", "muttasil_isqat": v})
                   for v in ("as_munfasil", "tawassut")}
            self.assertEqual(len(got), 1, r)
            self.assertIn(MADDAH, got.pop(), r)


@needs.sources
class TheTieToTheMunfasil(unittest.TestCase):
    """هؤلاء إن (2:31:12): the two madds in one word. wafi 95: the qaṣr before the eased hamzah is not read with a
    tawassuṭ of the munfaṣil."""
    BAD = {"munfasil": "tawassut", "muttasil_tashil": "qasr"}

    def test_three_ways_and_not_the_fourth(self):
        for a, b in (("qasr", "tawassut"), ("qasr", "qasr"), ("tawassut", "tawassut")):
            mushaf().read("qalun", "2:31", choice={"munfasil": a, "muttasil_tashil": b})
        with self.assertRaisesRegex(ValueError, "not an allowed combination"):
            mushaf().read("qalun", "2:31", choice=self.BAD)

    def test_planted_the_row_taken_out(self):
        """The planted fault: without the row the fourth way passes."""
        R = relations.load()
        for r in ("qalun", "duri_abuamr"):
            self.assertEqual(R.check(r, self.BAD), ["munfasil_muttasil_tashil"], r)

        def without(rows):
            return [x for x in rows if x["id"] != "munfasil_muttasil_tashil"]
        with planted({"relations/implications.yaml": without}) as m:
            m.read("qalun", "2:31", choice=self.BAD)


@needs.sources
class TheStopOnAllai(unittest.TestCase):
    """The stop on al-lāʾī: three ways, each with its own length (wafi 342-343, idah 113)."""
    PLACES = ("33:4:12", "58:2:12", "65:4:1", "65:4:12")
    YA_FIRST = ["ya_sakinah_madd", "tashil_rawm_madd", "tashil_rawm_qasr"]
    WAYS = {"warsh": YA_FIRST, "bazzi": YA_FIRST,
            "duri_abuamr": YA_FIRST, "susi": YA_FIRST,
            "ibn_wardan": ["ya_sakinah_madd", "tashil_rawm_tawassut", "tashil_rawm_qasr"],
            "ibn_jammaz": ["ya_sakinah_madd", "tashil_rawm_tawassut", "tashil_rawm_qasr"]}
    EASED = {"warsh": 1, "ibn_wardan": 1, "ibn_jammaz": 1}   # (the hamzah eased in waṣl: the stop's second way)

    def test_three_ways_the_ya_first(self):
        """wafi 342-343, idah 113: the pages of the stop name the yāʾ sākin first for every one of them."""
        for r, ways in self.WAYS.items():
            for x in self.PLACES:
                s, t = stop_forms(r, x)
                self.assertEqual(list(t), ways, (r, x))
                self.assertEqual(words(r, x, True)[x].waqf, ways[0], (r, x))
                self.assertEqual(t[ways[self.EASED.get(r, 0)]].strip(), text(r, x).strip(), (r, x))
                self.assertTrue(t["ya_sakinah_madd"].endswith("ي" + SUKUN) and MADDAH in t["ya_sakinah_madd"], (r, x))
                self.assertNotIn(MADDAH, t["tashil_rawm_qasr"], (r, x))
                self.assertNotIn("madd_arid", s, (r, x))      # (each way names its length)
                self.assertNotIn("muttasil_tashil", s, (r, x))

    def test_the_others_stop_in_the_ordinary_way(self):
        for r in ("qalun", "qunbul", "hafs", "ruways"):
            self.assertEqual(list(stop_forms(r, "33:4:12")[1]), [None], r)

    def test_planted_a_form_that_leaves_its_length_open(self):
        """The planted fault: the yāʾ's form without `lengths: false` is a madd before a sākin of the stop, with
        three. (Warsh's: al-Bazzī's yāʾ is sākin joined too, and has no ʿāriḍ by that alone.)"""
        def unset(t):
            del t["write"]["ya_sakinah_madd"]["lengths"]
        with planted({"statements/waqf_rasm.yaml": unset}) as m:
            self.assertIn("madd_arid", stop_forms("warsh", "33:4:12", m)[0])
            self.assertNotIn("madd_arid", stop_forms("bazzi", "33:4:12", m)[0])

    def test_planted_the_sign_not_taken_off(self):
        """The planted fault: a form that leaves the sign as it finds it (`madd` unset) keeps the maddah under the
        qaṣr."""
        def unset(t):
            del t["write"]["tashil_rawm_qasr"]["madd"]
        with planted({"statements/waqf_rasm.yaml": unset}) as m:
            self.assertIn(MADDAH, stop_forms("bazzi", "33:4:12", m)[1]["tashil_rawm_qasr"])


@needs.sources
class TheLinOfTheLazim(unittest.TestCase):
    """The līn letter of the madd lāzim, the full madd then the tawassuṭ (`madd_lazim_lin`; wafi 81, idah 85)."""

    def test_every_rawi_at_the_ayn(self):
        for r in QURRA_RUWAT:
            for ref in ("19:1", "42:1-2"):
                self.assertEqual(list(mushaf().choices(r, ref)["madd_lazim_lin"]), ["ishba", "tawassut"], (r, ref))

    def test_ibn_kathirs_two_words_and_his_alone(self):
        """With the shaddah of the nūn; the others read the words without it, and have no key."""
        for ref in ("28:27", "41:29"):
            for r in QURRA_RUWAT:
                self.assertEqual("madd_lazim_lin" in mushaf().choices(r, ref), r in ("bazzi", "qunbul"), (r, ref))

    def test_the_other_letters_have_one_length(self):
        for ref in ("2:1", "20:1", "50:1", "68:1"):
            self.assertNotIn("madd_lazim_lin", mushaf().choices("hafs", ref), ref)


@needs.sources
class TheOtherSecondWays(unittest.TestCase):
    """77:20's qāf merged whole or with its istiʿlāʾ (wafi 61, budur 335); Warsh's 8:43 (wafi 148); the hāʾ of the pronoun
    after Ḥamzah's ibdāl (wafi 118). That Warsh does not stop with the ibdāl of araʾayta (budur 194, 227, 345), and the rules on
    words no āyah has: engine/tests/madd_letters.rs."""

    def test_nakhluqkum(self):
        key = "idgham_saghir_word@77:20:2"
        for r in QURRA_RUWAT:
            got = mushaf().choices(r, "77:20").get(key)
            self.assertEqual(list(got or ["idgham"]), ["idgham"] if r == "susi" else ["idgham", "naqis"], r)
        full, part = text("hafs", "77:20:2"), text("hafs", "77:20:2", {key: "naqis"})
        self.assertEqual(part, full.replace(SHADDA, "", 1))
        self.assertIn("قك", part)

    def test_warsh_8_43(self):
        self.assertEqual(list(mushaf().choices("warsh", "8:43")["imala_ya_ra@8:43:8"]), ["fath", "taqlil"])
        self.assertNotEqual(text("warsh", "8:43:8"), text("warsh", "8:43:8", {"imala_ya_ra@8:43:8": "taqlil"}))

    def test_the_ha_after_hamzahs_ibdal(self):
        for r in ("khalaf_an_hamzah", "khallad"):
            for x in ("2:33:3", "15:51:1", "54:28:1"):
                s, t = stop_forms(r, x)
                self.assertEqual(list(t), ["ibdal", "ibdal_kasr_ha"], (r, x))
                self.assertIn("ه\u064f", t["ibdal"])
                self.assertEqual(t["ibdal_kasr_ha"], t["ibdal"].replace("ه\u064f", "ه\u0650"))
                self.assertEqual(s["waqf"]["ibdal_kasr_ha"], ["wafi 118"])

    def test_planted_a_word_with_no_pronoun(self):
        """The planted fault: the same hamzah before a letter that is not the pronoun's hāʾ gets the ibdāl alone."""
        self.assertEqual(list(stop_forms("khallad", "43:78:2")[1]), ["ibdal"])   # جِئۡنَٰكُم


class TheSign(unittest.TestCase):
    """The maddah of the new keys by its length (render/madd_place.py; web/src/madd.ts has the same kinds)."""

    def test_the_letter_and_the_form(self):
        self.assertEqual([P.form("muttasil", v) for v in ("ishba", "tawassut", "qasr")], ["B", "A", None])
        self.assertEqual([P.form("muttasil_isqat", v) for v in ("tawassut", "as_munfasil")], ["A", False])
        for t in ("إِسۡرَٰٓـِ۬يلَ", "إِسۡرَٰـِ۬يلَ"):   # (with the maddah and, on the qaṣr, without: the rāʾ and its alif)
            self.assertEqual(P.place(t, "muttasil", None)[0][0], 4, t)
        self.assertEqual(P.place("جَا" + MADDAH, "muttasil_isqat", "أَمۡرُنَا"), ((2, 4), ""))
        self.assertIsNone(P.place("جَ", "muttasil_isqat", "أَمۡرُنَا")[0])      # (the planted fault: no madd letter)

    def test_the_web_has_the_same_kinds(self):
        src = (Path(__file__).resolve().parents[1] / "web/src/madd.ts").read_text(encoding="utf-8")
        web = set(re.findall(r'"(\w+)"', re.search(r"GRADED: ReadonlySet<string> = new Set\(\[(.*?)\]", src).group(1)))
        self.assertEqual(web, set(P.GRADED) - {"madd_arid"})
        squares = re.search(r"SOUND_SIGNS\b.*?= \{\n(.*?)\n\};", src, re.S).group(1)
        self.assertEqual(set(re.findall(r"(\w+): \{ wajh", squares)), set(P.SOUND))


class WarshAllai(unittest.TestCase):
    """اللائي 33:4:12, 58:2:12, 65:4:1, 65:4:12 (wafi 342-343, budur 253): before Warsh's eased hamzah the madd, then qaṣr."""
    PLACES = ("33:4:12", "58:2:12", "65:4:1", "65:4:12")

    @staticmethod
    def options(r, s):
        return list(M.choices(r, s.rsplit(":", 1)[0]).get("muttasil_tashil", []))

    def test_the_madd_then_the_qasr(self):
        for s in self.PLACES:
            self.assertEqual(self.options("warsh", s), ["ishba", "qasr"], s)
            self.assertIn("\u0653", unicodedata.normalize("NFD", word_nfc("warsh", s)), s)
            short = next(w.text for w in M.read("warsh", s.rsplit(":", 1)[0], choice={"muttasil_tashil": "qasr"}) if w.slot == s)
            self.assertEqual(nfc(short), nfc(unicodedata.normalize("NFD", word_nfc("warsh", s)).replace("\u0653", "")), s)

    def test_his_other_madd_and_the_rest_have_one_length(self):
        self.assertEqual(list(M.choices("warsh", "58:2")["muttasil"]), ["ishba"])   # نِّسَآئِهِم, no changed hamzah
        for r in ("qalun", "qunbul", "hafs"):
            self.assertEqual(self.options(r, "58:2:12"), [], r)


class LinHamz(unittest.TestCase):
    """Warsh's qaṣr of the wāw of 81:8:2, as of 18:58:19 (wafi 83); the līn letter after a fatḥah and an alif that is never
    read (12:87:8, 12:87:14, 13:31:20, 18:23:3; wafi 82 names 12:87's word among its examples)."""

    def test_warsh_qasr_of_the_two_words(self):
        for s in ("81:8:2", "18:58:19"):
            self.assertEqual(sorted_wujuh("warsh", s, "lin_hamz"), ["qasr"], s)
        # the check bites: a līn word the page leaves to his aṣl keeps the two
        self.assertEqual(sorted_wujuh("warsh", "12:80:2", "lin_hamz"), ["tawassut", "tul"])

    def test_lin_after_an_alif_never_read(self):
        for s in ("12:87:8", "12:87:14", "13:31:20", "18:23:3"):
            self.assertEqual(sorted_wujuh("warsh", s, "lin_hamz"), ["tawassut", "tul"], s)
            self.assertEqual(sorted_wujuh("qalun", s, "lin_hamz"), ["qasr"], s)


class BazziMaddLazim(unittest.TestCase):
    """al-Bazzī's madd lāzim before the doubled tāʾ of 2:267 (wafi 79)."""

    def test_bazzi_madd_lazim(self):
        """wafi 79: وَلَا تَّيَمَّمُواْ in al-Bazzī's reading; not al-Sūsī's merged هُو وَّ."""
        self.assertEqual(unicodedata.normalize("NFC", nfd_text("bazzi", "2:267:14")), unicodedata.normalize("NFC", "وَلَآ"))
        self.assertEqual(nfd_text("susi", "2:267:14"), nfd("وَلَا"))
        self.assertEqual(nfd_text("hafs", "2:267:14"), nfd("وَلَا"))


class BazziSilahBeforeTashdid(unittest.TestCase):
    """al-Bazzī's ṣilah before a doubled letter takes the full madd (wafi 225-226)."""

    def test_bazzi_silah_before_tashdid(self):  # madd_lazim_silah_bazzi_tashdid, wafi 225-226
        self.assertTrue(joined_word("bazzi", "80:10:2").text.endswith("\u06e5\u0653"))


if __name__ == "__main__":
    unittest.main()
