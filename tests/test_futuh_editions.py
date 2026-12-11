"""al-Futūḥ's rows for 1:1-2:20 read with the unified uṣūl tables and the kubrā edition (split from test_futuh,
build/fast_tests.md; needs ../mushaf). A drop below these numbers is a regression; a rise means something was fixed,
and the number here should be raised with it."""
import unittest
from unittest import mock

from mushaf_data import profiles

from . import needs


@needs.futuh
class Rows(unittest.TestCase):
    """The sughrā leaves out Idrīs's sakt from al-Mubhij, which al-Futūḥ prints (8 rows); the kubrā
    edition has it (ruled 2026-11-26: other ṭuruq go to the kubrā). These two read the rows afresh
    (test_futuh's Rows holds the plain run the others compare with)."""

    @classmethod
    def setUpClass(cls):
        from checks.futuh import readings
        cls.readings = readings

    def test_unified_usul_tables_give_the_same(self):
        """data/usul/ in place of the profile table: the same rows reproduced."""
        from mushaf_data import usul_tables
        with mock.patch.object(profiles, "load", usul_tables.profiles):
            r = self.readings.check(20, book=True)
        self.assertEqual((r["reproduced"], r["pairs"]), (669, 679))

    def test_kubra_edition_has_al_futuhs_sakt(self):
        from mushaf_data import usul_tables
        with mock.patch.object(profiles, "load", lambda *a, **k: usul_tables.profiles("kubra")):
            r = self.readings.check(20, book=True)
            b = self.readings.check(0, book=True, test=(1, 20))
        # 661 → 664 from the books alone once naql across words reached the engine (usul_tables.ENGINE_ONLY)
        self.assertEqual((r["reproduced"], r["pairs"], b["reproduced"], b["pairs"]), (677, 679, 667, 669))
        self.assertEqual(r["conflicts"], [])


if __name__ == "__main__":
    unittest.main()
