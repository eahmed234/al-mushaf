"""Where a madd's sign goes (engine/src/madd_place.rs, asked through render/madd_place.py): each kind's stated rule, checked against
the maddah Ḥafṣ's text already carries (muttaṣil, munfaṣil, lāzim), over passages of the spine, with broken rules it must catch.
Every pack of the twenty ruwāt is held to it by `./mushaf build`: no rule without its letter, no maddah without a length."""
import json
import unittest
from collections import Counter

from mushaf_core.spine import words
from mushaf_core.text import MADDAH, clusters, core
from mushaf_core.ruwat import RUWAT
from mushaf_model.api import Mushaf
from render import madd_place as M


# the passages read: the openings that take a madd lāzim (3:1, 29:1), and enough of the rest for muttaṣil and munfaṣil
REFS = ("3:1-2", "29:1-2", "1", "78:1-40", "36:1-40", "2:1-40")
_SPINE: dict = {}


def _spine():
    """Ḥafṣ's own reading of REFS through the model: the words that carry each rule, with the spine's next word."""
    if not _SPINE:
        ws = words()
        ids = list(ws)
        occ: dict[str, list[str]] = {}
        m = Mushaf()
        for ref in REFS:
            for w in m.read("hafs", ref, stop=False):
                for r in w.rules:
                    occ.setdefault(w.slot, []).append(r.cat)
        _SPINE.update(ws=ws, occ=occ, nxt={w: ws[ids[k + 1]] if k + 1 < len(ids) else None for k, w in enumerate(ids)})
    return _SPINE


def check_place(p: dict) -> str:
    """Does the letter a rule is placed on carry the text's maddah?"""
    if p["cp"] is None:
        return "unplaced"
    a, b = p["cp"]
    return "agree" if tuple(p["cp"]) in M.ranges(p["text"]) and MADDAH in p["text"][a:b] else "disagree"


def spine_places(cats=("muttasil", "munfasil", "madd_lazim_haraka"), rule=M.place):
    """Every occurrence of `cats` the model reads in Ḥafṣ's text, placed by `rule` and checked against the
    text's maddah."""
    sp = _spine()
    ws, nxt = sp["ws"], sp["nxt"]
    out = Counter()
    for w, cs in sp["occ"].items():
        for cat in set(cs) & set(cats):
            n = cs.count(cat)
            for i in range(n):
                cp, why = rule(ws[w], cat, nxt[w], i, n)
                p = {"cat": cat, "wajh": "x", "cp": list(cp) if cp else None, "text": ws[w], "why": why}
                out[(cat, check_place(p))] += 1
    return out


class MaddPlace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = spine_places()

    def test_the_passages_counts(self):
        """The six passages hold exactly these sites (pinned; a read of Ḥafṣ's whole spine takes
        about two minutes, so the passages are pinned instead)."""
        self.assertEqual(dict(self.res), {("madd_lazim_haraka", "agree"): 2, ("munfasil", "agree"): 63, ("muttasil", "agree"): 43})

    def test_every_hafs_place_lands_on_its_maddah(self):
        for cat in ("muttasil", "munfasil", "madd_lazim_haraka"):
            self.assertGreater(self.res[(cat, "agree")], 0, cat)
            self.assertEqual(self.res[(cat, "disagree")], 0, cat)
            self.assertEqual(self.res[(cat, "unplaced")], 0, cat)

    def test_broken_rule_one_letter_late_is_caught(self):
        def late(text, cat, nxt, nth=0, of=1):
            cp, why = M.place(text, cat, nxt, nth, of)
            if not cp:
                return cp, why
            rs = M.ranges(text)
            k = rs.index(cp)
            return (rs[k + 1] if k + 1 < len(rs) else None), why
        bad = spine_places(("muttasil",), late)
        n = self.res[("muttasil", "agree")]
        self.assertEqual(bad[("muttasil", "disagree")] + bad[("muttasil", "unplaced")], n)   # every one caught

    def test_broken_rule_at_the_hamzah_is_caught(self):
        """The sign on the hamzah after the madd letter (the muttaṣil's hamzah, not its madd)."""
        def at_hamzah(text, cat, nxt, nth=0, of=1):
            cls = M.ranges(text)
            letters = [text[a:b] for a, b in cls]
            for k, c in enumerate(letters):
                if M._hamzah(c) and k:
                    return cls[k], ""
            return None, "none"
        bad = spine_places(("muttasil",), at_hamzah)
        # (only where the hamzah itself carries the maddah, آ, does it agree: a handful)
        self.assertEqual(bad[("muttasil", "agree")], 0)   # (no آ in the passages' muttaṣil)
        self.assertEqual(sum(bad.values()), self.res[("muttasil", "agree")])

    def test_lengths_only_from_the_decision(self):
        self.assertEqual(M.ALIFS, {"qasr": 1, "tawassut": 2, "tul": 3, "ishba": 3})
        self.assertIsNone(M.form("badal", "qasr"))
        self.assertEqual(M.form("badal", "tawassut"), "A")
        self.assertEqual(M.form("badal", "tul"), "B")
        self.assertEqual(M.form("munfasil", "ishba"), "B")  # Ishbāʿ is ṭūl (ruled 2026-12-04)
        self.assertIs(M.form("silah_mim_hamza", "silah"), False)


# Warsh's muttaṣil places whose hamzah is written as a mark on a yāʾ or a tatweel (U+0655), not as a hamzah letter
MARKED = ("10:15:24", "16:90:6", "20:130:14", "30:8:20", "30:16:6", "39:69:8", "42:51:11")


class MaddPlaceHamzahMark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        m = Mushaf()
        cls.at = {}
        for slot in MARKED:
            ref = ":".join(slot.split(":")[:2])
            ws = m.read("warsh", ref, stop=False)
            k = next(i for i, w in enumerate(ws) if w.slot == slot)
            cls.at[slot] = (ws[k].text, ws[k + 1].text if k + 1 < len(ws) else None,
                            [r.cat for r in ws[k].rules])

    def test_a_hamzah_written_as_a_mark_has_its_madd_letter_placed(self):
        for slot, (text, nxt, cats) in self.at.items():
            self.assertIn("muttasil", cats, slot)
            cp, why = M.place(text, "muttasil", nxt, 0, cats.count("muttasil"))
            self.assertIsNotNone(cp, f"{slot}: {why}")
            self.assertEqual(check_place({"cat": "muttasil", "wajh": "ishba", "cp": list(cp), "text": text}), "agree", slot)

    def test_without_the_marks_the_seven_have_no_letter(self):
        """The broken input: the hamzah test of before (a hamzah letter, or a tatweel carrying the mark above)."""
        with M.without("marked_hamzah"):
            for slot, (text, nxt, cats) in self.at.items():
                cp, why = M.place(text, "muttasil", nxt, 0, cats.count("muttasil"))
                self.assertIsNone(cp, slot)
                self.assertIn("hamzah", why, slot)

    def test_the_badal_keeps_its_letter_where_the_only_hamzah_is_such_a_mark(self):
        text, nxt, cats = self.at["20:130:14"]
        cp, _ = M.place(text, "badal", nxt, 0, cats.count("badal"))
        self.assertIsNotNone(cp)


# --- the badal, held to the engine's own sites ------------------------------------------------------------------------
# Passages with every shape of the badal's place in Warsh's text: kept hamzah (2:49-62), naql (اٰمَنَ، ٱلَاخِرَةِ، ٱلِايمَٰنِ،
# اُوتِيَ، اِۦلَٰفِ after the āyah before), a hamzah carrying the small yāʾ (2:61:52), the hamzah written as a mark (20:130:14, 39:69:8), a madd
# letter that is also the muttaṣil's or munfaṣil's word (4:54:11, 17:1:17, 21:51:2, 30:10:5, 53:31:10), the eased
# hamzah (15:61:3), the hamzah made a yāʾ (21:99:4), the second hamzah (37:17:1), the alif on a yāʾ (53:18:2), the listed words (10:51:7, 12:51:20).
BADAL_REFS = ("2:31", "2:49-62", "2:71", "3:21", "4:54", "5:5", "9:32", "10:51", "12:51", "15:61", "17:1", "20:21",
              "20:130", "21:51", "21:99", "30:10", "37:17", "39:69", "53:18", "53:31", "106:1-2")
# slot → the letter (cluster) of the word the badal's sign goes on, for every badal word of BADAL_REFS, as Warsh writes it
BADAL_LETTERS = {
    "2:31:2": 1, "2:31:10": 4, "2:49:4": 0, "2:50:7": 1, "2:53:2": 0, "2:61:41": 4, "2:61:49": 2, "2:61:52": 5,
    "2:62:3": 1, "2:62:7": 6, "2:62:9": 0, "2:62:12": 2, "2:71:18": 1, "3:21:4": 2, "3:21:7": 5, "4:54:6": 1,
    "4:54:11": 0, "4:54:12": 1, "4:54:16": 2, "5:5:7": 1, "5:5:20": 1, "5:5:25": 1, "5:5:35": 4, "5:5:41": 2,
    "9:32:3": 4, "10:51:5": 1, "10:51:7": 2, "12:51:20": 1, "15:61:3": 1, "17:1:17": 0, "20:21:7": 3,
    "20:130:14": 0, "21:51:2": 0, "21:99:4": 1, "30:10:5": 3, "30:10:9": 2, "30:10:13": 6, "37:17:1": 3,
    "39:69:8": 6, "53:18:2": 2, "53:18:4": 0, "53:31:10": 3, "106:1:1": 2, "106:2:1": 1
}
# the words the others write with a letter more before it (no naql): their number
# (آلآن 10:51:7: the lām's letter, budur 146-147, and where the hamzah is kept the one after it; the first alif is no badal, wafi 77)
UNMOVED_LETTERS = {"10:51:7": 3, "2:49:4": 1, "2:53:2": 1, "2:62:9": 1, "2:71:18": 2, "4:54:11": 1, "12:51:20": 2, "17:1:17": 1,
                   "20:130:14": 1, "21:51:2": 1, "53:18:4": 1}
# the faults of an earlier rule (the first hamzah's next letter, else the first alif with a maddah): the six on another rule's
# letter and a sample of the words it left with none
OLD_WRONG = ("4:54:11", "17:1:17", "20:130:14", "21:51:2", "30:10:5", "53:31:10")
OLD_NONE = ("2:31:10", "2:49:4", "2:53:2", "2:61:52", "2:62:9", "2:71:18", "3:21:7", "15:61:3", "37:17:1", "106:2:1")
_BADAL: dict = {}


def engine_badal(rawi: str = "warsh", choice: dict | None = None) -> list[tuple[str, str, str | None, tuple[int, int]]]:
    """(slot, text, next word's text, [start, end) of the letter) for every word of BADAL_REFS the engine reads a badal
    in; the letter is the table's."""
    key = (rawi, json.dumps(choice, sort_keys=True))
    if key not in _BADAL:
        m = Mushaf()
        letters = BADAL_LETTERS if rawi == "warsh" else BADAL_LETTERS | UNMOVED_LETTERS
        if rawi == "qalun":   # (his naql at this one word)
            letters = letters | {"10:51:7": BADAL_LETTERS["10:51:7"]}
        out = []
        for ref in BADAL_REFS:
            read = m.read(rawi, ref, choice, stop=False, marks=True)
            for i, w in enumerate(read):
                if not any(r.cat == "badal" for r in w.rules):
                    continue
                cl = clusters(w.text)
                k = letters[w.slot]
                a = sum(len(x) for x in cl[:k])
                out.append((w.slot, w.text, read[i + 1].text if i + 1 < len(read) else None, (a, a + len(cl[k]))))
        _BADAL[key] = out
    return _BADAL[key]


def badal_faults(sites, cands=M.candidates) -> dict[str, str]:
    """slot → what is wrong, where the text rule `cands` does not put the badal on the engine's letter."""
    out = {}
    for slot, text, nxt, want in sites:
        c = cands(text, "badal", nxt, slot in M.badal_listed())
        if isinstance(c, str):
            out[slot] = f"none ({c})"
        elif M.ranges(text)[c[0]] != want:
            out[slot] = f"{M.ranges(text)[c[0]]} not {want}"
    return out


def _old_badal(text, cat, nxt, listed=False):
    """An earlier rule (the broken input): the first hamzah letter's next madd letter, else the first alif
    carrying a maddah."""
    cls = [c for c in (core(c) for c in clusters(text)) if c]
    for k, c in enumerate(cls):
        if M._hamzah(c):
            if M._carries_alif(c):
                return [k]
            if k + 1 < len(cls) and M.madd_letter(cls, k + 1):
                return [k + 1]
            return "no madd letter after the first hamzah"
    al = [k for k, c in enumerate(cls) if c[0] == "\u0627" and MADDAH in c]
    return [al[0]] if al else "no hamzah and no alif with maddah"


class MaddPlaceBadal(unittest.TestCase):
    def test_every_badal_site_of_the_engine_has_its_letter(self):
        for rawi, choice in (("warsh", None), ("warsh", {"badal": "tul"}), ("hafs", None), ("qalun", None), ("bazzi", None)):
            sites = engine_badal(rawi, choice)
            self.assertGreater(len(sites), 30, rawi)
            self.assertEqual(badal_faults(sites), {}, (rawi, choice))

    def test_the_old_rule_is_caught(self):
        faults = badal_faults(engine_badal(), _old_badal)
        for slot in OLD_WRONG:
            self.assertIn(slot, faults)
            self.assertNotIn("none", faults[slot], slot)
        for slot in OLD_NONE:
            self.assertIn(slot, faults)
            self.assertIn("none", faults[slot], slot)

    def test_without_the_listed_words_their_letter_is_lost(self):
        """The broken input: the listed words (ءَآلَٰنَ) read as any word: the istifhām's alif is taken for the badal."""
        sites = engine_badal()
        faults = badal_faults(sites, lambda text, cat, nxt, _: M.candidates(text, cat, nxt))
        self.assertIn("10:51:7", faults)

    def test_the_alif_on_a_yaa_is_the_letter(self):
        """raʾā 53:18: the sign sits on the yāʾ carrying the dagger alif; none before a hamzah (53:11, the munfaṣil's)."""
        text = "\u0631\u065c\u0623\u065c\u0649\u0670"
        self.assertEqual(M.candidates(text, "badal", "مِنۡ"), [2])
        self.assertIsInstance(M.candidates(text, "badal", "أَفَتُمَٰرُونَهُۥ"), str)
        with M.without("dagger_ya"):   # broken: the bare letter alone
            self.assertIn("53:18:2", badal_faults(engine_badal()))

    def test_the_lin_letter_after_an_alif_not_read(self):
        """لِشَاْيۡءٍ 18:23: the alif written and not read is passed over; one that is read is not."""
        text = "\u0644\u0650\u0634\u064e\u0627{}\u064a\u06e1\u0621\u064d"
        self.assertEqual(M.candidates(text.format("\u0652"), "lin_hamz", None), [3])
        self.assertIsInstance(M.candidates(text.format(""), "lin_hamz", None), str)

    def test_the_letter_before_a_merged_one(self):
        """The idghām kabīr's lengths: on the madd letter or the līn letter before the merged letter (wafi 66-67, budur 31)."""
        for text, cat in (("\u0642\u064e\u0627\u0644", "kabir_madd"), ("\u062d\u064e\u064a\u06e1\u062b", "kabir_madd_damm")):
            self.assertEqual(M.candidates(text, cat, None), [1])
        self.assertIsInstance(M.candidates("\u0628\u064e\u0639\u06e1\u062f", "kabir_madd", None), str)   # (planted: a sākin that is neither)
        self.assertIsInstance(M.candidates("\u0642\u064e\u0627\u0644\u064e", "kabir_madd", None), str)   # (planted: not merged)

    def test_a_length_named_with_its_ending(self):
        self.assertEqual([M.form("kabir_madd_damm", w) for w in ("ishba+idgham_ishmam", "tawassut+idgham_ishmam", "rawm+qasr")], ["B", "A", None])
        self.assertIs(M.form("kabir_madd_kasr", "rawm"), False)

    def test_a_madd_letter_ending_its_word_before_a_hamzah_is_not_the_badal(self):
        """The munfaṣil's (جَآءُوٓ أَبَاهُمۡ): no badal letter there, and it is there without the next word."""
        text = "\u062c\u064e\u0627\u0653\u0621\u064f\u0648\u0653"   # جَآءُوٓ (the alif and its maddah apart, as the print's text)
        self.assertIsInstance(M.candidates(text, "badal", "أَبَاهُمۡ"), str)
        self.assertEqual(M.candidates(text, "badal", "عِشَآءٗ"), [3])


# --- the lengths no rule of the word names: the lāzim's, and the munfaṣil's on the ṣilah of the plural mīm --------------------
def signs(rawi: str, ref: str, choice: dict | None = None, munfasil: str | None = "ishba") -> dict[str, list[tuple[str, str | None]]]:
    """Per word of a reading with a maddah or a badal in it: (the letter, the sign its length gives) of its side rows."""
    ws = Mushaf().read(rawi, ref, choice or {}, stop=False)
    items = [{"t": "word", "slot": w.slot, "text": w.text, "hafs": w.hafs, "rules": [{"cat": r.cat, "wajh": r.chosen} for r in w.rules]}
             for w in ws]
    out: dict[str, list] = {}
    for slot, texts in M.page_side({"view": {"lines": [{"items": items}]}, "var": {}}, munfasil).items():
        for text, rows in texts.items():
            out[slot] = sorted({(text[r["cp"][0]:r["cp"][1]], M.form(r["cat"], r["wajh"])) for r in rows
                                if r["cp"] and M.form(r["cat"], r["wajh"]) is not False})
            for a, b in M.unread_maddahs(text, rows):
                out[slot].append((text[a:b], "unread"))
    return out


class MaddPlaceText(unittest.TestCase):
    """Warsh's ṣilah of the plural mīm before a hamzah (budur 20) and the second hamzah made a madd letter before a sākin (wafi 84,
    93) are ṭūl: both had the ordinary maddah, the tawassuṭ's sign, and so had every lāzim."""

    def test_silah_and_ibdal_at_2_6(self):
        d = signs("warsh", "2:6")
        self.assertEqual(d["2:6:5"], [("\u06e5\u0653", "B")])
        self.assertEqual(d["2:6:6"], [("\u06e5\u0653", "B")])   # tas-hīl: no madd before the nūn
        self.assertEqual(signs("warsh", "2:6", {"hamzatayn": "ibdal"})["2:6:6"], [("\u0627\u0653", "B"), ("\u06e5\u0653", "B")])

    def test_ibdal_before_a_vowelled_letter_has_no_sign(self):
        """wafi 85, 93: two ḥarakahs; ءَالِدُ and جَآءَ احَدٞ against فَقَدۡ جَآءَ اشۡرَاطُهَا."""
        self.assertEqual(signs("warsh", "11:72", {"hamzatayn": "ibdal"}).get("11:72:3", []), [])
        self.assertEqual(signs("warsh", "4:43", {"hamzatayn_kal_fath": "ibdal_thaniya"}).get("4:43:28", []), [])
        self.assertEqual(signs("warsh", "4:5", {"hamzatayn_kal_fath": "ibdal_thaniya"})["4:5:4"], [("\u0627\u0653", "B")])

    def test_the_lazim(self):
        self.assertEqual([f for _, f in signs("warsh", "1:7")["1:7:9"]], ["B"])
        self.assertEqual([f for _, f in signs("warsh", "2:1")["2:1:1"]], ["B", "B"])
        self.assertEqual([f for _, f in signs("warsh", "19:1")["19:1:1"]], ["B"] * 3)   # kāf, ʿayn, ṣād
        self.assertIn(("\u0639\u0653", "A"), signs("warsh", "19:1", {"madd_lazim_lin": "tawassut"})["19:1:1"])

    def test_alan(self):
        """wafi 77, 87: the istifhām's alif is no badal; with ishbāʿ it is ṭūl, with qaṣr it has no sign. The badal is the lām's."""
        self.assertEqual(signs("warsh", "10:51")["10:51:7"], [("\u0627\u0653", "B"), ("\u0644\u064e\u0670", None)])
        self.assertEqual(signs("warsh", "10:51", {"hamzatayn_wasl@10:51:7": "wasl_ibdal_qasr"})["10:51:7"], [("\u0644\u064e\u0670", None)])

    def test_no_maddah_without_a_length(self):
        for ref in ("1", "2:1-40", "10:51-59", "15:61", "17:62", "27:28-59", "33:30-52", "42:1-4", "54:1-41"):
            bad = {s: v for s, v in signs("warsh", ref).items() if any(f == "unread" for _, f in v)}
            self.assertEqual(bad, {}, ref)

    def test_a_madd_before_a_doubled_letter_of_the_next_word(self):
        """Ṭūl: wafi 226, which names 80:10; idah 348 (37:25), budur 135 (9:36), idah 353 (39:56, before Ibn
        Wardān's sākin yāʾ)."""
        for rawi, ref, slot in (("bazzi", "80:10", "80:10:2"), ("bazzi", "3:103", "3:103:5"), ("bazzi", "37:25", "37:25:3"),
                                ("ibn_wardan", "37:25", "37:25:3"), ("ibn_jammaz", "9:36", "9:36:6")):
            self.assertEqual([f for _, f in signs(rawi, ref, munfasil=None)[slot]], ["B"], (rawi, ref))
        self.assertNotIn("37:25:3", signs("hafs", "37:25", munfasil=None))
        hasrata = "\u064a\u064e\u0670\u062d\u064e\u0633\u06e1\u0631\u064e\u062a\u064e\u0670\u0653\u064a\u06e1"
        self.assertEqual({k: len(v) for k, v in M.text_places(hasrata, "\u0639\u064e\u0644\u064e\u0649\u0670", set()).items()}, {"madd_lazim": 1, "munfasil": 0})
        # broken input: a maddah at the end of a word before a letter that is neither is given no length, and is named
        lam = "\u0648\u064e\u0644\u064e\u0622"
        self.assertEqual([[len(v) for v in M.text_places(lam, n, set()).values()] for n in ("\u062a\u0651\u064e\u0628", "\u062a\u064e\u0628")], [[1, 0], [0, 0]])
        # and the places without the rule, the word still there to be named
        with M.without("text_places"):
            self.assertEqual([f for _, f in signs("bazzi", "80:10", munfasil=None)["80:10:2"]], ["unread"])

    def test_the_lazim_is_tul_for_all_twenty(self):
        """wafi 79, idah 85: ishbāʿ for every one of them."""
        for rawi in RUWAT:
            self.assertEqual([f for _, f in signs(rawi, "1:7", munfasil=None)["1:7:9"]], ["B"], rawi)
            self.assertEqual([f for _, f in signs(rawi, "69:1", munfasil=None)["69:1:1"]], ["B"], rawi)

    def test_the_munfasil_and_the_muttasil_by_rawi(self):
        """2:4: بِمَآ أُنزِلَ and 2:5: أُوْلَٰٓئِكَ, by default: ṭūl for Warsh and Ḥamzah's two alone (wafi 74); at 2:4 no sign with qaṣr."""
        tul = {"warsh", "khalaf_an_hamzah", "khallad"}
        for rawi in RUWAT:
            d = signs(rawi, "2:4-5", munfasil=None)
            self.assertEqual([f for _, f in d["2:5:1"]], ["B" if rawi in tul else "A"], rawi)
            length = next(r.chosen for w in Mushaf().read(rawi, "2:4", stop=False) if w.slot == "2:4:3" for r in w.rules if r.cat == "munfasil")
            self.assertEqual([f for _, f in d["2:4:3"]], [M.form("munfasil", length)], rawi)
            self.assertEqual(M.form("munfasil", length) == "B", rawi in tul, rawi)

    def test_ibn_kathirs_doubled_nun_follows_the_choice(self):
        """wafi 81: 28:27:8 and 41:29:6, the full madd or the tawassuṭ."""
        for ref, slot in (("28:27", "28:27:8"), ("41:29", "41:29:6")):
            self.assertEqual([f for _, f in signs("bazzi", ref, munfasil=None)[slot]], ["B"])
            self.assertEqual([f for _, f in signs("qunbul", ref, {"madd_lazim_lin": "tawassut"}, None)[slot]], ["A"])

    def test_two_hamzahs_the_first_dropped(self):
        """2:31:12 for Abū ʿAmr: the munfaṣil's place is the hāʾ, the word's end has the muttaṣil's own length."""
        choice = {"munfasil": "qasr", "muttasil_isqat": "tawassut"}
        d = signs("duri_abuamr", "2:31", choice, None)["2:31:12"]
        self.assertEqual(sorted(str(f) for _, f in d), ["A", "None"])
        self.assertEqual([c[0] for c, f in d if f == "A"], ["\u0627" if d[0][0][0] == "\u0627" else "\u0622"])
        text = "\u0647\u064e\u0670\u0624\u064f\u0644\u064e\u0627\u0653"
        self.assertEqual(M.candidates(text, "munfasil", "\u0625\u0650\u0646", isqat=True), [0])
        self.assertEqual(M.candidates(text, "munfasil", "\u0625\u0650\u0646"), [len(M.ranges(text)) - 1, 0])   # (without it: two for one rule)

    def test_the_silah_of_the_plural_mim_where_the_munfasil_is_a_choice(self):
        """Qālūn: his munfaṣil's length besides qaṣr, for which the text has a maddah; with qaṣr it has none."""
        pages = [{"keys": [["munfasil", ["qasr", "tawassut"]]]}]
        self.assertEqual(M.munfasil_of(pages), "tawassut")
        self.assertEqual((M.munfasil_of([{"keys": [["munfasil", ["qasr"]]]}]), M.munfasil_of([{"keys": [["munfasil", ["ishba", "tawassut"]]]}])), (None, None))
        c = {"silah_mim": "silah", "silah_mim_hamza": "silah"}
        long = signs("qalun", "2:14", {**c, "munfasil": "tawassut"}, "tawassut")["2:14:13"]
        self.assertEqual([f for _, f in long], ["A"])
        self.assertNotIn("A", [f for _, f in signs("qalun", "2:14", {**c, "munfasil": "qasr"}, "tawassut").get("2:14:13", [])])

    def test_a_lin_letter_whose_hamzah_is_gone(self):
        """Abū Jaʿfar's كَهَيَّةِ: no row with qaṣr; a length to be drawn there would still ask for its letter."""
        word = lambda t, w: {"t": "word", "slot": "3:49:16", "text": t, "rules": [{"cat": "lin_hamz", "wajh": w}]}
        self.assertEqual(M.word_places(word("كَهَيَّةِ", "qasr"), None), [])
        self.assertEqual([r["cp"] for r in M.word_places(word("كَهَيَّةِ", "tul"), None)], [None])
        self.assertEqual(len([r for r in M.word_places(word("كَهَيۡـَٔةِ", "qasr"), None) if r["cp"]]), 1)

    def test_the_names_lam_has_no_square(self):
        """al-Sūsī's 2:55:9 (his choice after the rāʾ with imālah): no row, heavy or light; the lām of another word has one."""
        words = [{"t": "word", "slot": "2:55:9", "text": t, "rules": [{"cat": "taghliz_lam", "wajh": "taghliz"}]} for t in ("ٱللَّهَ", "ٱلصَّلَوٰةَ")]
        self.assertEqual([len(M.word_places(w, None)) for w in words], [0, 1])

    def test_without_the_rule_the_old_fault_is_named(self):
        """The broken input: the places without the rule."""
        with M.without("text_places"):
            d = signs("warsh", "2:6", {"hamzatayn": "ibdal"})
        self.assertEqual([f for _, f in d["2:6:5"]], ["unread"])
        self.assertEqual([f for _, f in d["2:6:6"]], ["unread", "unread"])


# --- the lām with taghlīẓ and the rāʾ with tarqīq, held to the engine's own letters ---------------------------------------
SOUND_LETTER = {"tarqiq_ra": "\u0631", "taghliz_lam": "\u0644"}
# how many places Warsh's default reading of the whole Qurʾān has, going on (counted)
SOUND_PLACES = {"tarqiq_ra": 1646, "taghliz_lam": 275}
_SOUND: list = []


def engine_sound() -> list[tuple[str, str, str, int, int]]:
    """(slot, text, rule, how many of its letters the word has, which of them is the engine's) for every place of the two rules in Warsh's
    114 sūrahs: `Mushaf.letters` lists each rāʾ and lām of a word in order, `own` where the engine reads it by a rule of Warsh's."""
    if not _SOUND:
        m = Mushaf()
        for s in range(1, 115):
            own: dict[tuple[str, str], list[bool]] = {}
            for x in m.letters("warsh", str(s), stop=False):
                own.setdefault((x["slot"], x["letter"]), []).append(bool(x["own"]))
            for w in m.read("warsh", str(s), stop=False):
                for cat, ch in SOUND_LETTER.items():
                    if any(r.cat == cat for r in w.rules):
                        o = own.get((w.slot, ch), [])
                        _SOUND.append((w.slot, w.text, cat, len(o), o.index(True) if o.count(True) == 1 else -1))
    return _SOUND


def sound_faults(sites, cands=M.candidates) -> dict[tuple[str, str], str]:
    """(slot, rule) → what is wrong, where the text rule `cands` does not name the engine's own letter. The letters are counted from the
    word's end: the article's lām before a ṣād or a ṭāʾ is written and not read, so the text has one more at its start (68 words)."""
    out = {}
    for slot, text, cat, n, k in sites:
        if k < 0:
            out[slot, cat] = "the engine names no one letter"
            continue
        c = cands(text, cat, None)
        if isinstance(c, str):
            out[slot, cat] = f"none ({c})"
            continue
        a, b = M.ranges(text)[c[0]]
        after = sum(x[0] == SOUND_LETTER[cat] for x in clusters(text[b:]))
        if text[a] != SOUND_LETTER[cat] or after != n - 1 - k:
            out[slot, cat] = f"the letter at {a}, {after} after it, not {n - 1 - k}"
    return out


class SoundPlace(unittest.TestCase):
    def test_every_place_is_the_engines_letter(self):
        sites = engine_sound()
        self.assertEqual(Counter(s[2] for s in sites), SOUND_PLACES)
        self.assertEqual(sound_faults(sites), {})

    def test_the_first_letter_of_its_kind_is_caught(self):
        """The broken input: the word's first rāʾ or lām, whatever its vowel or the letter before it."""
        def first(text, cat, nxt):
            return [next(k for k, (a, _) in enumerate(M.ranges(text)) if text[a] == SOUND_LETTER[cat])]
        cats = {cat for _, cat in sound_faults(engine_sound(), first)}
        self.assertEqual(cats, set(SOUND_LETTER))

    def test_a_lam_after_an_alif_needs_the_alif_passed_over(self):
        """The broken input: the letter just before the lām must be the ṣād, the ṭāʾ or the ẓāʾ itself."""
        def strict(text, cat, nxt):
            c = M.candidates(text, cat, nxt)
            r = M.ranges(text)
            return "an alif between" if cat == "taghliz_lam" and text[r[c[0] - 1][0]] == "\u0627" else c
        self.assertTrue(any(cat == "taghliz_lam" for _, cat in sound_faults(engine_sound(), strict)))


if __name__ == "__main__":
    unittest.main()
