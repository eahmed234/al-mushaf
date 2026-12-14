"""What the test_engine_gaps_* modules share (not a test module itself): the KFGQPC check over a sūrah. The KFGQPC tests
were one class of test_engine_gaps; they are split by the (rāwī, sūrah) checks they read, so the parallel runner can spread
them (build/fast_tests.md).

`assertAgrees` is stricter than "checks.api lists no difference at the slot": checks.api never lists a slot it could not
align, a slot with no text, or a slot where any one switch of the rāwī's wujūh gives KFGQPC's form, so a wrong default
passed. Here the slot must be aligned, its status `agree`, and the DEFAULT reading's key KFGQPC's word's key.
`assertCaught` is the planted twin: with a wrong wajh planted at the slot (`plant`), the default reading is no longer
KFGQPC's word."""
import unittest
from unittest import mock


def plant(rawi: str, slot: str, key: str, values: list[str]):
    """The statements as if they gave the rāwī `values` for `key` at the slot (a wrong wajh planted, or the rule's own
    wajh planted out). A patch: tests/shared.py caches nothing while it is active."""
    from mushaf_model import statements as ST
    real = ST.Statements.resolve

    def resolve(self, r, k, s, **kw):
        a = real(self, r, k, s, **kw)
        if (r, s) == (rawi, slot) and a.base == key:
            return ST.Answer(list(values), a.key, a.base, a.statement)
        return a
    return mock.patch.object(ST.Statements, "resolve", resolve)


def default_text(m, rawi: str, slot: str, besides: dict | None = None):
    """The rāwī's default reading of the slot, read joined to the next word (as checks.api reads a sūrah). `besides`: another
    category set to the wajh KFGQPC reads throughout (its munfaṣil, say), where that is not the rule under test."""
    su, ay = slot.split(":")[:2]
    return next(w.text for w in m.read(rawi, f"{su}:{ay}", choice=besides, stop=False) if w.slot == slot)


class KFGQPCCase(unittest.TestCase):
    """The KFGQPC check over a sūrah for a rāwī: the slots where the model's reading differs."""

    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def diffs(self, rawi, surah=2):
        from .shared import kfgqpc_check  # checks.api.check, once per process
        r = kfgqpc_check(rawi, surah, self.m)
        return {x[1] for x in r["rows"]}

    def assertAgrees(self, rawi, slot, besides=None):
        """checks.api aligned the slot, gave it status `agree`, and the default reading is KFGQPC's word (vowel-aware key);
        `besides` as in default_text."""
        from checks.kfgqpc import key, keys

        from .shared import kfgqpc_check
        st = kfgqpc_check(rawi, int(slot.split(":")[0]), self.m)["status"].get(slot)
        self.assertIsNotNone(st, f"{rawi} {slot}: not aligned with KFGQPC, or no text")
        self.assertEqual(st[0], "agree", (rawi, slot, st))
        t = default_text(self.m, rawi, slot, besides)
        self.assertIn(key(t or ""), keys(st[1]), f"{rawi} {slot}: default {t} against KFGQPC's {st[1]}")

    def assertCaught(self, rawi, slot, planted, besides=None):
        """With the planted statement in place, the default reading of the slot is no longer KFGQPC's word."""
        from mushaf_model import records
        from mushaf_model.api import Mushaf

        from .shared import same_as_kfgqpc
        with planted, records.fresh():
            t = default_text(Mushaf(), rawi, slot, besides)
            self.assertFalse(same_as_kfgqpc(t, rawi, slot), f"{rawi} {slot}: the plant left {t}")
