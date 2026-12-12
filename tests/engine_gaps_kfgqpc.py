"""What the test_engine_gaps_* modules share (not a test module itself): the KFGQPC check over a sūrah. The KFGQPC tests
were one class of test_engine_gaps; they are split by the (rāwī, sūrah) checks they read, so the parallel runner can spread
them (build/fast_tests.md)."""
import unittest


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
