"""What the test_engine_gaps_* modules share (not a test module itself): the engine with a category
taken out, and the KFGQPC check over a sūrah. The KFGQPC tests were one class of test_engine_gaps;
they are split by the (rāwī, sūrah) checks they read, so the parallel runner can spread them
(build/fast_tests.md)."""
import unittest
from unittest import mock

from mushaf_data import api


def without(cat):
    """The engine as it was before a category existed: its occurrences dropped before the transforms."""
    real = api.apply
    return mock.patch.object(api, "apply", lambda ws, occs, ch: real(ws, [o for o in occs if o.cat != cat], ch))


class KFGQPCCase(unittest.TestCase):
    """The KFGQPC check over a sūrah for a rāwī: the slots where the engine's reading differs."""

    @classmethod
    def setUpClass(cls):
        from mushaf_data.api import Mushaf
        cls.m = Mushaf(farsh="books")

    def diffs(self, rawi, surah=2):
        from .shared import kfgqpc_check  # checks.api.check, once per process while nothing is patched
        r = kfgqpc_check(rawi, surah, self.m)
        return {x[1] for x in r["rows"]}
