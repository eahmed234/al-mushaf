"""Qālūn's ṣilah of the mīm al-jamʿ is one choice (docs/decisions.md, 2026-12-09; wafi 51: his two wujūh, ṣilah and
sukūn, in every mīm al-jamʿ before a mutaḥarrik, hamzah or not): data/ties.yaml's row `qalun_silah_mim`, a tie
row of data/relations, ties silah_mim_hamza to silah_mim for him alone. Warsh keeps the two
keys (wafi 52's split is his). Al-Baqarah 2:6 has both for Qālūn: a mīm al-jamʿ before a hamzat al-qaṭʿ and one before
another mutaḥarrik. Broken inputs: the row removed (no tie, the mixed selection accepted, the hamzah's mīm left
unread). No Arabic is typed here.
"""
import copy
import unittest
from unittest import mock

from mushaf_model import relations as RL

REF = "2:6"
ROW = "tie:qalun_silah_mim"


def _without_row() -> RL.Relations:
    imp, eq, src = copy.deepcopy(RL.read_dir())
    return RL.Relations(imp, [r for r in eq if r["id"] != ROW], src)


def _sites(rawi):
    from mushaf_model.choices import of
    C = of(rawi, REF)
    by = {}
    for s in C.sites:
        by.setdefault(s.answer.key, []).append(C.span.all[s.i])
    return C, by


def _texts(choice):
    from mushaf_model.api import Mushaf
    return {w.slot: w.text for w in Mushaf().read("qalun", REF, choice)}


class QalunTie(unittest.TestCase):
    def test_row_generated(self):
        row = next(r for r in RL.load().equalities if r["id"] == ROW)
        self.assertEqual((row["keys"], row["ruwat"], row["when"], row["cite"], row["from"]),
                         (["silah_mim_hamza", "silah_mim"], ["qalun"], "same_values", ["wafi 51"], "data/ties.yaml"))

    def test_one_choice_moves_both(self):
        """Qālūn is offered silah_mim alone; choosing its ṣilah writes the mīm before the hamzah and before the other
        mutaḥarrik; the default (sukūn, the first of both keys) is the reading with no choice."""
        from mushaf_model.api import Mushaf
        C, by = _sites("qalun")
        self.assertTrue(by.get("silah_mim_hamza") and by.get("silah_mim"), by)
        self.assertEqual(list(C.avail["silah_mim_hamza"]), list(C.avail["silah_mim"]))
        self.assertEqual(list(C.avail["silah_mim"])[0], "sukun")
        self.assertEqual(C.tied, {"silah_mim_hamza": "silah_mim"})
        offered = Mushaf().choices("qalun", REF)
        self.assertIn("silah_mim", offered)
        self.assertNotIn("silah_mim_hamza", offered)
        base, silah = _texts(None), _texts({"silah_mim": "silah"})
        self.assertEqual(base, _texts({"silah_mim": "sukun"}))
        for k in ("silah_mim_hamza", "silah_mim"):
            for slot in by[k]:
                self.assertNotEqual(base[slot], silah[slot], (k, slot))

    def test_mixed_selection_refused(self):
        R = RL.load()
        span, offered = ["silah_mim_hamza", "silah_mim"], {"silah_mim_hamza": ["sukun", "silah"],
                                                          "silah_mim": ["sukun", "silah"]}
        mixed = {"silah_mim": "silah", "silah_mim_hamza": "sukun"}
        self.assertEqual([x.row for x in R.check("qalun", mixed, span=span, offered=offered)], [ROW])
        self.assertEqual(R.check("qalun", {"silah_mim": "silah", "silah_mim_hamza": "silah"}, span=span,
                                 offered=offered), [])

    def test_broken_row_removed(self):
        """With the row gone: no tie, the mixed selection accepted, and silah_mim's ṣilah leaves the hamzah's mīm."""
        B = _without_row()
        span, offered = ["silah_mim_hamza", "silah_mim"], {k: ["sukun", "silah"] for k in ("silah_mim_hamza", "silah_mim")}
        self.assertEqual(B.tied("qalun", span, offered), {})
        self.assertEqual(B.check("qalun", {"silah_mim": "silah", "silah_mim_hamza": "sukun"}, span=span,
                                 offered=offered), [])
        from mushaf_model.records import fresh
        with mock.patch("mushaf_model.choices.relations", lambda: B), fresh():
            C, by = _sites("qalun")
            self.assertEqual(C.tied, {})
            base, silah = _texts(None), _texts({"silah_mim": "silah"})
        self.assertTrue(all(base[s] == silah[s] for s in by["silah_mim_hamza"]))

    def test_warsh_keeps_two_keys(self):
        C, by = _sites("warsh")
        self.assertTrue(by.get("silah_mim_hamza") and by.get("silah_mim"), by)
        self.assertNotIn("silah_mim_hamza", C.tied)
        self.assertEqual([r["id"] for r in RL.load().rows("warsh")[1] if r.get("from") == "data/ties.yaml"], [])


if __name__ == "__main__":
    unittest.main()
