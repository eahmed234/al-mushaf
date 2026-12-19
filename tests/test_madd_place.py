"""Where a madd's sign goes (render/madd_place.py): each kind's stated rule, checked against the maddah Ḥafṣ's text
already carries (muttaṣil, munfaṣil, lāzim), over passages of the spine, with broken rules it must catch. The check over every
pack of the twenty ruwāt: python3 -m render.madd_place."""
import json
import unittest
from collections import Counter
from unittest import mock

from mushaf_core.spine import words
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
                out[(cat, M.check_place(p))] += 1
    return out


class MaddPlace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = spine_places()

    def test_the_passages_counts(self):
        """The six passages hold exactly these sites (pinned 2026-12-14; the old test read the whole spine through the old
        detector in seconds, the model's whole-spine read of Ḥafṣ takes about two minutes, so the passages are pinned instead)."""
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
            self.assertEqual(M.check_place({"cat": "muttasil", "wajh": "ishba", "cp": list(cp), "text": text}), "agree", slot)

    def test_without_the_marks_the_seven_have_no_letter(self):
        """The broken input: the hamzah test of before (a hamzah letter, or a tatweel carrying the mark above)."""
        with mock.patch.object(M, "_hamzah_after_madd", M._hamzah):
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
# hamzah (15:61:3), the hamzah made a yāʾ (21:99:4), the second hamzah (37:17:1), the listed words (10:51:7, 12:51:20).
BADAL_REFS = ("2:31", "2:49-62", "2:71", "3:21", "4:54", "5:5", "9:32", "10:51", "12:51", "15:61", "17:1", "20:21",
              "20:130", "21:51", "21:99", "30:10", "37:17", "39:69", "53:31", "106:1-2")
# the old rule's faults (the first hamzah's next letter, else the first alif with a maddah): the six on another rule's
# letter and a sample of the words it left with none
OLD_WRONG = ("4:54:11", "17:1:17", "20:130:14", "21:51:2", "30:10:5", "53:31:10")
OLD_NONE = ("2:31:10", "2:49:4", "2:53:2", "2:61:52", "2:62:9", "2:71:18", "3:21:7", "15:61:3", "37:17:1", "106:2:1")
_BADAL: dict = {}


def _engine_letter(text: str, ci: int) -> int:
    """The cluster the sign of the engine's badal site goes on: the site's own cluster where it carries the madd (آ، أٓ،
    a dagger alif, the small yāʾ, or a bare madd letter after a naql), else the next (the site is the hamzah's)."""
    from mushaf_core.text import clusters
    c = clusters(text)[ci]
    marks = set(c[1:])
    own = (M.DAGGER in c or M.MADDAH in c or M.HIGH_YEH in c
           or (c[0] in "\u0627\u0648\u064a\u0649\u06e5\u06e6" and not marks & (M.VOWELS | M.SUKUNS))) and M.TASHIL not in c
    return ci if own else ci + 1


def engine_badal(rawi: str = "warsh", choice: dict | None = None) -> list[tuple[str, str, str | None, tuple[int, int]]]:
    """(slot, text, next word's text, [start, end) of the letter) for every badal site the engine finds in BADAL_REFS."""
    key = (rawi, json.dumps(choice, sort_keys=True))
    if key not in _BADAL:
        from mushaf_core.text import clusters
        from mushaf_model.write import clusters as seg_clusters
        m = Mushaf()
        out = []
        for ref in BADAL_REFS:
            R = m.run(rawi, ref, choice, False, marks=False)
            for h in R.hits:
                if h.rule != "badal" or h.word >= len(R.words):
                    continue
                w = R.before[h.word]
                ci = next(k for k, g in enumerate(seg_clusters(list(w))) if any(x is w[h.seg] for x in g))
                text = R.words[h.word].text
                cl = clusters(text)
                k = _engine_letter(text, ci)
                a = sum(len(x) for x in cl[:k])
                nxt = R.words[h.word + 1].text if h.word + 1 < len(R.words) else None
                out.append((R.words[h.word].slot, text, nxt, (a, a + len(cl[k]))))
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
    """The rule before 2026-12-19 (the broken input): the first hamzah letter's next madd letter, else the first alif
    carrying a maddah."""
    from mushaf_core.text import clusters
    cls = [c for c in (M._core(c) for c in clusters(text)) if c]
    for k, c in enumerate(cls):
        if M._hamzah(c):
            if M._carries_alif(c):
                return [k]
            if k + 1 < len(cls) and M.madd_letter(cls, k + 1):
                return [k + 1]
            return "no madd letter after the first hamzah"
    al = [k for k, c in enumerate(cls) if c[0] == "\u0627" and M.MADDAH in c]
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
        """The broken input: the listed words (ءَآلۡـَٰٔنَ) read as any word: the alif before the sākin is the lāzim's."""
        sites = engine_badal("bazzi")
        with mock.patch.object(M, "badal_listed", lambda: frozenset()):
            faults = badal_faults(sites)
        self.assertIn("10:51:7", faults)

    def test_a_madd_letter_ending_its_word_before_a_hamzah_is_not_the_badal(self):
        """The munfaṣil's (جَآءُوٓ أَبَاهُمۡ): no badal letter there, and it is there without the next word."""
        text = "\u062c\u064e\u0627\u0653\u0621\u064f\u0648\u0653"   # جَآءُوٓ (the alif and its maddah apart, as the print's text)
        self.assertIsInstance(M.candidates(text, "badal", "أَبَاهُمۡ"), str)
        self.assertEqual(M.candidates(text, "badal", "عِشَآءٗ"), [3])


if __name__ == "__main__":
    unittest.main()
