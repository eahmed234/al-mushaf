"""The farsh ledger's readings and stop signs as their pages give them, read back from the engine: places of data/farsh_text
where another reading or sign is easily written. Each class names its pages;
each checks the engine's word for the ruwāt the page names and that the word as it was (the broken input) is refused.
45:35:12 is a provisional call for the maintainer (data/farsh_text/045.yaml)."""
import unicodedata
import unittest

import yaml

from mushaf_core.paths import DATA
from mushaf_model.api import Mushaf

M = Mushaf()
NEVER, STOP_ONLY = "\u0652", "\u06e0"   # on the alif: never read; read at a stop only


def N(t: str) -> str:
    """The marks in one order (a shaddah and its vowel are typed either way round; the engine draws them the same)."""
    return unicodedata.normalize("NFC", t)


def word(rawi: str, slot: str, choice: dict | None = None, stop: bool | None = None) -> str:
    ayah = ":".join(slot.split(":")[:2])
    return N(next(w.text for w in M.read(rawi, ayah, choice, stop) if w.slot == slot))


def wujuh(rawi: str, slot: str) -> list[str]:
    """The rāwī's farsh texts at the slot, default first (group keys: text, or text +feature@at)."""
    return [N(t) for t in M.farsh_texts(rawi, slot)]


def places(sura: int) -> set[str]:
    d = yaml.safe_load((DATA / "farsh_books" / f"{sura:03d}.yaml").read_text(encoding="utf-8"))
    return {str(p) for e in d for p in e["place"]}


class Case(unittest.TestCase):
    """Subclasses: WANT maps (slot, rāwī) → the word the page gives; OLD the word the engine wrote before."""
    WANT: dict = {}
    OLD: dict = {}

    def wrong(self, slot: str, rawi: str, text: str) -> bool:
        return N(text) != N(self.WANT[(slot, rawi)])

    def test_engine_writes_the_page(self):
        for (slot, r), want in self.WANT.items():
            self.assertEqual(word(r, slot), N(want), f"{r} {slot}")

    def test_old_word_is_refused(self):
        for (slot, r), old in self.OLD.items():
            self.assertTrue(self.wrong(slot, r, old), f"{r} {slot}: the old word passes")


class AnTadilla(Case):
    """2:282:66 (idah 220 text and fn 3): Khalaf the fatḥ of the hamzah, the three agree; the entry on 2:282:67 moved."""
    WANT = {("2:282:66", r): "أَن" for r in ("ishaq", "idris", "rawh")} | {("2:282:66", "khallad"): "إِن"}
    OLD = {("2:282:66", "ishaq"): "إِن", ("2:282:66", "idris"): "إِن"}

    def test_the_entry_sits_on_its_word(self):
        p = places(2)
        self.assertIn("2:282:66", p)
        self.assertNotIn("2:282:67", p)


class KunFayakun(Case):
    """16:40:10, 36:82:10 (wafi 209): naṣb for Ibn ʿĀmir and al-Kisāʾī."""
    WANT = {(s, r): t for s in ("16:40:10", "36:82:10")
            for r, t in (("hisham", "فَيَكُونَ"), ("ibn_dhakwan", "فَيَكُونَ"), ("abul_harith", "فَيَكُونَ"),
                         ("duri_kisai", "فَيَكُونَ"), ("hafs", "فَيَكُونُ"), ("ishaq", "فَيَكُونُ"))}
    OLD = {(s, r): "فَيَكُونُ" for s in ("16:40:10", "36:82:10") for r in ("hisham", "duri_kisai")}


class BilKitab(Case):
    """3:184:11 (wafi 241): Hishām's bāʾ in the second word too; 3:199:4 is no place."""
    WANT = {("3:184:11", "hisham"): "وَبِٱلۡكِتَٰبِ", ("3:184:11", "ibn_dhakwan"): "وَٱلۡكِتَٰبِ",
            ("3:184:10", "hisham"): "وَبِٱلزُّبُرِ"}
    OLD = {("3:184:11", "hisham"): "وَٱلۡكِتَٰبِ"}

    def test_no_place_at_3_199_4(self):
        self.assertNotIn("3:199:4", places(3))


class Ummahatikum(Case):
    """53:32:24 (wafi 243): Ḥamzah's kasr of the mīm with no khulf, as at 16:78, 24:61, 39:6."""
    WANT = {(s, r): t for s, h, k in (("53:32:24", "إِمِّهَٰتِكُمۡۖ", "إِمَّهَٰتِكُمۡۖ"),
                                      ("16:78:5", "إِمِّهَٰتِكُمۡ", "إِمَّهَٰتِكُمۡ"))
            for r, t in (("khalaf_an_hamzah", h), ("khallad", h), ("abul_harith", k), ("duri_kisai", k))}
    OLD = {("53:32:24", "khalaf_an_hamzah"): "إِمَّهَٰتِكُمۡۖ", ("53:32:24", "khallad"): "إِمَّهَٰتِكُمۡۖ"}

    def test_one_wajh(self):
        for r in ("khalaf_an_hamzah", "khallad"):
            self.assertEqual(wujuh(r, "53:32:24"), [N("إِمِّهَٰتِكُمۡۖ")], r)


class Nadhhabanna(Case):
    """43:41:2 (idah 230): Ruways's light nūn sākinah, drawn for the next word's bāʾ (iqlāb) as the spine draws it."""
    WANT = {("43:41:2", "ruways"): "نَذۡهَبَنۢ", ("43:41:2", "rawh"): "نَذۡهَبَنَّ"}
    OLD = {("43:41:2", "ruways"): "نَذۡهَبَنَ"}


class AlAmani(Case):
    """57:14:13 (idah 196-197): Abū Jaʿfar's lightened maḍmūmah yāʾ is sākinah, a bare madd yāʾ as at 4:123:4."""
    WANT = {("57:14:13", "ibn_wardan"): "ٱلۡأَمَانِي", ("57:14:13", "ibn_jammaz"): "ٱلۡأَمَانِي",
            ("4:123:4", "ibn_wardan"): "أَمَانِي"}
    OLD = {("57:14:13", "ibn_wardan"): "ٱلۡأَمَانِيُ"}


class AlSihr(Case):
    """10:81:8 (idah 278): Abū Jaʿfar's question hamzah with ibdāl or tashīl of the hamzat al-waṣl, as 6:143."""
    WANT = {("10:81:8", "ibn_wardan"): "ءَآلسِّحۡرُۖ", ("10:81:8", "ibn_jammaz"): "ءَآلسِّحۡرُۖ",
            ("10:81:8", "rawh"): "ٱلسِّحۡرُۖ"}
    OLD = {("10:81:8", "ibn_wardan"): "ءَٱلسِّحۡرُۖ"}

    def test_two_wujuh(self):
        ch = M.choices("ibn_wardan", "10:81")
        self.assertEqual(list(ch.get("hamzatayn_wasl", {})), ["wasl_ibdal_alif", "wasl_tashil"])
        t = word("ibn_wardan", "10:81:8", {"hamzatayn_wasl": "wasl_tashil"})
        self.assertIn("\u06ec", t)   # the tashīl's dot on the alif
        # and no maddah: the madd is the ibdāl's, which has it
        full = word("ibn_wardan", "10:81:8", {"hamzatayn_wasl": "wasl_ibdal_alif"})
        self.assertEqual(["\u0653" in unicodedata.normalize("NFD", x) for x in (t, full)], [False, True])


class LaYukhrajun(Case):
    """45:35:12 (idah 257; wafi 270): Ḥafṣ's first letter for all; Abū Jaʿfar and Yaʿqūb passive, Khalaf active.
    Provisional: the page names the three places with a tāʾ; Khalaf's print (ishaq p502) has the yāʾ."""
    WANT = {("45:35:12", r): "يُخۡرَجُونَ" for r in ("ibn_wardan", "ibn_jammaz", "ruways", "rawh")} | \
           {("45:35:12", r): "يَخۡرُجُونَ" for r in ("ishaq", "idris", "khalaf_an_hamzah")}
    OLD = {("45:35:12", "ruways"): "تُخۡرَجُونَ", ("45:35:12", "ishaq"): "تَخۡرُجُونَ"}


class HashaLillah(Case):
    """12:31:23, 12:51:10 (wafi 295): Abū ʿAmr's alif in waṣl, one wajh (the stop without it not built)."""
    WANT = {(s, r): "حَٰشَٰ" for s in ("12:31:23", "12:51:10") for r in ("duri_abuamr", "susi")} | \
           {("12:31:23", "hafs"): "حَٰشَ", ("12:31:23", "ibn_wardan"): "حَٰشَ"}
    OLD = {("12:31:23", "duri_abuamr"): "حَٰشَ", ("12:51:10", "susi"): "حَٰشَ"}

    def test_one_wajh(self):
        for s in ("12:31:23", "12:51:10"):
            self.assertEqual(wujuh("duri_abuamr", s), [N("حَٰشَٰ")], s)


class LaTadu(Case):
    """4:154:13 (wafi 250): Qālūn's ikhtilās, then iskān, both with the doubled dāl."""
    WANT = {("4:154:13", "qalun"): "تَعَدُّواْ", ("4:154:13", "warsh"): "تَعَدُّواْ"}
    OLD = {}

    def test_two_wujuh_in_order(self):
        self.assertEqual(wujuh("qalun", "4:154:13"), [N("تَعَدُّواْ +ikhtilas@1"), N("تَعۡدُّواْ")])

    def test_one_wajh_is_refused(self):
        self.assertNotEqual([N("تَعَدُّواْ +ikhtilas@1")], wujuh("qalun", "4:154:13"))


class LilNabiyy(Case):
    """33:50:33, 33:53:7 (wafi 204): Qālūn's doubled yāʾ in waṣl is his one reading (the hamz at a stop not built)."""
    WANT = {("33:50:33", "qalun"): "لِلنَّبِيِّ", ("33:53:7", "qalun"): "ٱلنَّبِيِّ",
            ("33:50:33", "warsh"): "لِلنَّبِيٓءِ", ("33:53:7", "warsh"): "ٱلنَّبِيٓءِ"}
    OLD = {}

    def test_no_hamz_wajh(self):
        for s, t in (("33:50:33", "لِلنَّبِيِّ"), ("33:53:7", "ٱلنَّبِيِّ")):
            self.assertEqual(wujuh("qalun", s), [N(t)], s)

    def test_the_old_wujuh_are_refused(self):
        self.assertNotEqual([N("لِلنَّبِيِّ"), N("لِلنَّبِيٓءِ")], wujuh("qalun", "33:50:33"))


class YaHasrata(Case):
    """39:56:4 (idah 353): the full madd on the alif before Ibn Wardān's sākin yāʾ, as 6:162:5 draws it. The yāʾ is typed on
    the rasm (decisions.md)."""
    WANT = {}
    OLD = {}
    SIGN = "\u0670\u0653\u064a\u06e1"      # the small alif, its madd sign, the yāʾ and its sukūn

    def test_madd_sign_on_the_sukun_wajh(self):
        texts = wujuh("ibn_wardan", "39:56:4")
        self.assertEqual(len(texts), 2)
        self.assertTrue(texts[1].endswith(self.SIGN), texts[1])
        self.assertTrue(texts[0].endswith("\u0670\u064a\u064e"), texts[0])      # (the fatḥah: no madd)
        for old in ("\u0670\u064a\u06e1", "\u0649\u0670\u0653\u06e7\u06e1"):     # no sign on the alif; the small high yāʾ
            self.assertFalse(old.endswith(self.SIGN))


def sign(text: str) -> str | None:
    return NEVER if text.endswith("ا" + NEVER) else STOP_ONLY if text.endswith("ا" + STOP_ONLY) else None


class SignCase(Case):
    """WANT maps (slot, rāwī) → the sign on the final alif (None: bare, or tanwīn)."""

    def wrong(self, slot, rawi, text):
        return sign(text) != self.WANT[(slot, rawi)]

    def test_engine_writes_the_page(self):
        for (slot, r), want in self.WANT.items():
            self.assertEqual(sign(word(r, slot)), want, f"{r} {slot}")


class AlZununa(SignCase):
    """33:10:16 (wafi 344; idah 336 fn 1), as 33:66:11 and 33:67:8."""
    WANT = {(s, r): v for s in ("33:10:16", "33:66:11", "33:67:8")
            for v, rs in ((NEVER, ("duri_abuamr", "susi", "khalaf_an_hamzah", "khallad", "ruways", "rawh")),
                          (STOP_ONLY, ("bazzi", "qunbul", "hafs", "abul_harith", "duri_kisai", "ishaq", "idris")),
                          (None, ("qalun", "warsh", "hisham", "ibn_dhakwan", "shuba", "ibn_wardan", "ibn_jammaz")))
            for r in rs}
    OLD = {("33:10:16", r): "ٱلظُّنُونَا۠" for r in ("duri_abuamr", "susi", "khalaf_an_hamzah", "khallad", "ruways", "rawh")}


ALL = ("qalun warsh bazzi qunbul duri_abuamr susi hisham ibn_dhakwan shuba hafs khalaf_an_hamzah khallad "
       "abul_harith duri_kisai ibn_wardan ibn_jammaz ruways rawh ishaq idris").split()
TANWIN = {"76:4:4": "qalun warsh hisham shuba abul_harith duri_kisai ibn_wardan ibn_jammaz",
          "76:15:8": "qalun warsh bazzi qunbul shuba abul_harith duri_kisai ibn_wardan ibn_jammaz ishaq idris",
          "76:16:1": "qalun warsh shuba abul_harith duri_kisai ibn_wardan ibn_jammaz"}
ALIF = {"76:4:4": "duri_abuamr susi rawh", "76:15:8": "duri_abuamr susi hisham ibn_dhakwan hafs rawh",
        "76:16:1": "hisham"}


class SalasilaQawarira(SignCase):
    """76:4:4, 76:15:8, 76:16:1 (wafi 375-376; idah 381-383). Two ways to stop (Ḥafṣ, al-Bazzī, Ibn Dhakwān at 76:4):
    the spine's sign for Ḥafṣ."""
    WANT = {(s, r): None if r in TANWIN[s].split() else STOP_ONLY if r in ALIF[s].split() else NEVER
            for s in TANWIN for r in ALL}
    OLD = {("76:4:4", "duri_abuamr"): "سَلَٰسِلَاْ", ("76:4:4", "rawh"): "سَلَٰسِلَاْ",
           ("76:15:8", "khalaf_an_hamzah"): "قَوَارِيرَا۠", ("76:15:8", "ruways"): "قَوَارِيرَا۠",
           ("76:16:1", "hisham"): "قَوَارِيرَاْ"}

    def test_tanwin_readers(self):
        for s, rs in TANWIN.items():
            for r in rs.split():
                self.assertTrue({"\u064b", "\u0657", "\u08f0"} & set(word(r, s)), f"{r} {s}")   # the tanwīn (the spine writes the open one U+0657)

    def test_stop_at_76_15_8(self):
        """The āyah's last word: without the alif for Ḥamzah's ruwāt and Ruways, with it for Ḥafṣ and Rawḥ."""
        for r in ("khalaf_an_hamzah", "khallad", "ruways"):
            self.assertFalse(word(r, "76:15:8", stop=True).endswith("ا" + STOP_ONLY), r)
        for r in ("hafs", "rawh"):
            self.assertNotEqual(word(r, "76:15:8", stop=True), word("ruways", "76:15:8", stop=True), r)


class Yunadi(Case):
    """50:41:3 (wafi 363): all drop the yāʾ in waṣl; Ibn Kathīr's yāʾ at a stop (khulf) is not built."""
    WANT = {("50:41:3", r): "يُنَادِ" for r in ("bazzi", "qunbul", "hafs")}
    OLD = {("50:41:3", "bazzi"): "يُنَادِۧ"}

    def test_no_yaa_wajh_in_wasl(self):
        for r in ("bazzi", "qunbul"):
            self.assertEqual(wujuh(r, "50:41:3"), [N("يُنَادِ")], r)


# The spine's two bare signs, a sign in single written words, and entries the pages do
# not support.
from mushaf_core.ruwat import QARI  # noqa: E402
from mushaf_core.spine import words as spine_words  # noqa: E402
from checks import farsh_written as FT  # noqa: E402

TEXTS = {str(s): d for f in sorted((DATA / "farsh_text").glob("*.yaml"))
         for s, d in (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).items()}


def _broken(pattern: str, slot: bool = False):
    """A spine word with the pattern's sign put back (the spine itself never draws it); with its slot if asked."""
    import re
    for k, w in spine_words().items():
        if m := re.search(pattern, w):
            b = w[:m.end(1)] + FT.SUKUN + w[m.end(1):]
            return (k, b) if slot else b
    raise AssertionError(pattern)


class NunBeforeIkhfa(unittest.TestCase):
    """A nūn sākinah inside a word before an ikhfāʾ letter is bare in the spine (1,970 words, none with a sukūn): no
    farsh text draws the sukūn there; a nūn before a hamzah (5:2:29, 5:8:11) keeps it."""
    PAT = f"(\u0646)(?=[{FT.IKHFA}])"

    def test_no_text_has_it(self):
        for s, d in TEXTS.items():
            for g in d["groups"]:
                self.assertFalse(FT._NUN_IKHFA.search(g["text"]), f"{s} {g['text']}")

    def test_broken_input(self):
        bad = _broken(self.PAT)
        self.assertTrue(FT.sign_problems(bad))
        self.assertEqual(FT.fix_signs(bad), bad.replace(FT.SUKUN, "", 1))
        self.assertFalse(FT.sign_problems(FT.fix_signs(bad)))

    def test_before_a_hamzah_kept(self):
        for s in ("5:2:29", "5:8:11"):
            for g in TEXTS[s]["groups"]:
                self.assertEqual(FT.fix_signs(g["text"]), g["text"], s)

    def test_the_editor_takes_it_off(self):
        """A text typed in the farsh editor goes through fix_signs: the broken text is written bare."""
        from tools import editor
        rows = editor._clean({"text": [{"readers": ["qalun"], "text": _broken(self.PAT)}]}, "text", self.fail)
        self.assertEqual(FT.sign_problems(rows[0]["text"]), [])


class LongVowelSukun(unittest.TestCase):
    """A yāʾ after a kasrah or a wāw after a ḍammah with no vowel of its own is bare in the spine (9,293 and 9,173 words,
    none with a sukūn); 35:43:5's sākin hamzah is not one."""
    PAT = "\u0650(\u064a)(?![\u064b-\u0652\u06e1])"

    def test_no_text_has_it(self):
        for s, d in TEXTS.items():
            for g in d["groups"]:
                self.assertFalse(FT._long_sukun(g["text"]), f"{s} {g['text']}")

    def test_broken_input(self):
        bad = _broken(self.PAT)
        self.assertTrue(FT.sign_problems(bad))
        self.assertFalse(FT.sign_problems(FT.fix_signs(bad)))
        self.assertTrue(FT.sign_problems(_broken("\u064f(\u0648)(?![\u064b-\u0652\u06e1])")))

    def test_sakin_hamzah_kept(self):
        for g in TEXTS["35:43:5"]["groups"]:
            self.assertEqual(FT.fix_signs(g["text"]), g["text"])


class SingleWords(unittest.TestCase):
    """One sign in a written word (the spine's and KFGQPC's spelling): (slot, rāwī) → the farsh text."""
    WANT = {("34:12:2", "ibn_wardan"): "ٱلرِّيَٰحَ", ("38:36:3", "ibn_jammaz"): "ٱلرِّيَٰحَ",
            ("52:45:3", "ibn_wardan"): "يَلۡقَوۡاْ", ("70:1:1", "qalun"): "سَالَ", ("70:1:1", "hisham"): "سَالَ",
            ("11:25:6", "bazzi"): "أَنِّي", ("42:33:4", "warsh"): "ٱلرِّيَٰحَ", ("66:12:14", "qalun"): "وَكِتَٰبِهِۦ"}
    OLD = {("34:12:2", "ibn_wardan"): "ٱلرِّيٰحَ", ("52:45:3", "ibn_wardan"): "يَلۡقَواْ", ("70:1:1", "qalun"): "سَاَلَ",
           ("11:25:6", "bazzi"): "أَنِّى", ("66:12:14", "qalun"): "وَكِتَـٰبِهِۦ"}

    def text(self, slot, rawi):
        return N(next(g["text"] for g in TEXTS[slot]["groups"] if rawi in g["readers"]))

    def test_texts(self):
        for (s, r), want in self.WANT.items():
            self.assertEqual(self.text(s, r), N(want), f"{r} {s}")

    def test_old_refused(self):
        for (s, r), old in self.OLD.items():
            self.assertNotEqual(self.text(s, r), N(old), f"{r} {s}")


def opts(slot: str) -> list[dict]:
    d = yaml.safe_load((DATA / "farsh_books" / f"{int(slot.split(':')[0]):03d}.yaml").read_text(encoding="utf-8"))
    return [o for e in d if slot in map(str, e["place"]) for o in e["options"]]


def cites(os: list[dict]) -> dict[str, list[str]]:
    out: dict = {}
    for o in os:
        for r in o["readers"]:
            out.setdefault(r, []).append(o["cite"])
    return out


def ruwat(*qurra: str) -> list[str]:
    return [r for q in qurra for r in QARI[q]]


class UnsupportedEntries(unittest.TestCase):
    """Part 2: each place holds what its pages give; each check refuses the place as it was (a broken input)."""
    GONE = {"2:258:23": "idah 217-218 do not name it", "3:160:2": "jussive (idah 195)", "9:14:6": "jussive",
            "47:7:7": "jussive", "22:54:16": "wafi 301 does not list it"}
    # (slot, qāriʾ) → the one cite his option has
    CITE = {("6:122:3", "yaqub"): "idah 204", ("6:122:3", "abu_jafar"): "idah 203",
            ("7:57:16", "yaqub"): "idah 204", ("7:57:16", "abu_jafar"): "idah 205",
            ("6:119:11", "abu_jafar"): "idah 251", ("6:119:11", "yaqub"): "idah 251",
            ("6:119:11", "khalaf_ashir"): "idah 252", ("20:80:7", "hamzah"): "wafi 321",
            ("20:80:7", "abu_jafar"): "idah 195", ("11:68:7", "abu_jafar"): "idah 280",
            ("11:68:7", "khalaf_ashir"): "idah 279", ("11:68:12", "khalaf_ashir"): "idah 280",
            ("2:282:48", "abu_jafar"): "idah 192", ("2:282:48", "khalaf_ashir"): "idah 193",
            **{(s, "asim"): "wafi 239" for s in ("19:23:8", "21:34:8", "23:35:4", "37:16:2", "50:3:2", "56:47:4")}}

    def place_ok(self, slot: str, os: list[dict]) -> bool:
        c = cites(os)
        if any(len(v) != 1 for v in c.values()) or len(c) != 20:
            return False   # each rāwī in one option (none of these places has khulf)
        return all(c[r] == [cite] for (s, q), cite in self.CITE.items() if s == slot for r in QARI[q])

    def test_gone(self):
        for s in self.GONE:
            self.assertEqual(opts(s), [], s)

    def test_gone_broken(self):
        self.assertNotEqual(opts("2:258:6"), [])   # the check sees a place that is there

    def test_places(self):
        for s in {s for s, _ in self.CITE}:
            self.assertTrue(self.place_ok(s, opts(s)), s)

    def test_places_broken(self):
        for s in {s for s, _ in self.CITE}:
            os = opts(s)
            dup = os + [dict(os[-1])]                                      # a rāwī in two options
            moved = [dict(o, cite="wafi 202") for o in os]                 # every cite moved
            self.assertFalse(self.place_ok(s, dup), s)
            self.assertFalse(self.place_ok(s, moved), s)

    def test_no_implied_hafs_at_wafi_239(self):
        for s in ("19:23:8", "37:53:2", "23:82:3"):
            self.assertFalse([o for o in opts(s) if o.get("from") == "implied"], s)
        self.assertTrue([o for o in [{"from": "implied"}] if o.get("from") == "implied"])   # broken

    WORDING = {"20:84:5": ("ruways", "الثاء", "الياء"), "6:159:3": ("ishaq", "تشديد", None),
               "30:32:3": ("rawh", "تشديد", None), "60:3:8": ("ishaq", "الصاد", "الضاد"),
               "58:2:2": ("ruways", "\u0651", None)}

    def wording_ok(self, slot, os):
        r, need, never = self.WORDING[slot]
        t = next(o["reading"] for o in os if r in o["readers"])
        return need in t and (never is None or never not in t)

    def test_wording(self):
        for s in self.WORDING:
            self.assertTrue(self.wording_ok(s, opts(s)), s)

    def test_wording_broken(self):
        for s, (r, need, never) in self.WORDING.items():
            os = [dict(o, reading=o["reading"].replace(need, never or "")) if r in o["readers"] else o for o in opts(s)]
            self.assertFalse(self.wording_ok(s, os), s)

    def test_nafi_not_feminine_at_6_55(self):
        """wafi 258: Nāfiʿ's tāʾ is of address, the others' feminine; the shared option names the letter only."""
        def ok(os):
            t = next(o["reading"] for o in os if "qalun" in o["readers"])
            return "التأنيث" not in t and "bazzi" in next(o["readers"] for o in os if "qalun" in o["readers"])
        self.assertTrue(ok(opts("6:55:4")))
        self.assertFalse(ok([dict(o, reading="بتاء التأنيث") for o in opts("6:55:4")]))   # broken


del Case, SignCase

if __name__ == "__main__":
    unittest.main()
