"""Where a madd's sign goes (render/madd_place.py): each kind's stated rule, checked against the maddah Ḥafṣ's text
already carries (muttaṣil, munfaṣil, lāzim), over passages of the spine, with broken rules it must catch. The check over every
pack of the twenty ruwāt: python3 -m render.madd_place."""
import unittest
from collections import Counter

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


if __name__ == "__main__":
    unittest.main()
