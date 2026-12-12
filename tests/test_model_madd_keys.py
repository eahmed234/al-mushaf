"""The three madd keys that change no text (docs/history-usul-model.md, "Stage 0, part 1"): madd_arid (at a stop), lin_hamz and
madd_lazim_haraka, found by the model's rules (mushaf_model/rules.py MADD_KEY_RULES, the tags `arid` and `lin` of base.py
from patterns.py) and valued by the statements: read through `choices`. For each check a broken input it catches: a rule
that ignores the stop, a rule dropped. No Arabic and no place is typed here.
"""
import unittest
from unittest import mock

from tests.test_model_rules import spine


def _keys(rawi, ref, stop=None) -> dict:
    from mushaf_model.choices import of
    return {k: list(v) for k, v in of(rawi, ref, stop).choices().items()}


def _with_rules(rules):
    """The model with `rules` in place of RULES (choices.py names them at import)."""
    from mushaf_model import choices as CH
    from mushaf_model import records
    from contextlib import ExitStack
    st = ExitStack()
    st.enter_context(mock.patch.object(CH, "RULES", rules))
    st.enter_context(mock.patch.object(CH, "STRATA_BEFORE_STOP", tuple(r for r in rules if r.stratum != "f")))
    st.enter_context(records.fresh())
    return st


@spine
class Sites(unittest.TestCase):
    """The keys of each madd rule at a stop, at a listed place and at an opening."""

    def test_arid_at_the_stop(self):
        for rawi in ("warsh", "qalun"):
            self.assertEqual(_keys(rawi, "1")["madd_arid"], ["qasr", "tawassut", "ishba"], rawi)
        self.assertNotIn("madd_arid", _keys("warsh", "1", stop=False))   # (a span read on has no stop: no key)

    def test_a_listed_place_and_a_khulf(self):
        """Warsh's listed līn (its own key, two values) and Abū Jaʿfar's openings (one value)."""
        self.assertEqual(_keys("warsh", "7:20")["lin_hamz@7:20:10"], ["qasr", "tawassut"])
        self.assertEqual(_keys("ibn_wardan", "29:1-2")["madd_lazim_haraka"], ["ishba"])

    def test_lazim_haraka_not_at_a_stop(self):
        self.assertNotIn("madd_lazim_haraka", _keys("hafs", "3:1", True))
        self.assertIn("madd_lazim_haraka", _keys("hafs", "3:1", False))

    def test_a_rule_that_ignores_the_stop(self):
        from mushaf_model import rules as RU

        def arid_anywhere(ctx):
            return [RU.Site("madd_arid", j) for j, s in enumerate(ctx.word) if "arid" in s.tags][:1]

        def haraka_at_a_stop(ctx):
            w, n = ctx.word, ctx.nxt
            if not w or n is None or not all("fawatih" in s.tags for s in w):
                return []
            return [RU.Site("madd_lazim_haraka", len(w) - 1)] if (n.wasl or n.hamzah is not None) else []
        broken = tuple(RU.Rule(r.name, r.stratum, {"madd_arid": arid_anywhere, "lazim_haraka": haraka_at_a_stop}.get(
            r.name, r.find), r.act) for r in RU.RULES)
        with _with_rules(broken):
            self.assertIn("madd_lazim_haraka", _keys("hafs", "3:1", True))
            self.assertIn("madd_arid", _keys("hafs", "1:2-3", False))
        self.assertNotIn("madd_lazim_haraka", _keys("hafs", "3:1", True))   # (the real rules again)
        self.assertNotIn("madd_arid", _keys("hafs", "1:2-3", False))

    def test_a_rule_dropped(self):
        from mushaf_model import rules as RU
        self.assertIn("lin_hamz@7:20:10", _keys("warsh", "7:20"))
        with _with_rules(tuple(r for r in RU.RULES if r.name != "lin_hamz")):
            self.assertNotIn("lin_hamz@7:20:10", _keys("warsh", "7:20"))
        self.assertIn("lin_hamz@7:20:10", _keys("warsh", "7:20"))


if __name__ == "__main__":
    unittest.main()
