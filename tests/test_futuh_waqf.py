"""al-Futūḥ's six volumes and the waqf forms they print (split from test_futuh, build/fast_tests.md; needs ../mushaf).
A drop below these numbers is a regression; a rise means something was fixed, and the number here should be raised with it."""
import unittest
from unittest import mock

from . import needs


@needs.futuh
class Volumes(unittest.TestCase):
    """checks.futuh.rows reads all six volumes: a sūrah split over two (al-Māʾidah: vol. 1 to
    5:51, vol. 2 from there) comes from both, and a row anchored outside its volume's sūrahs (an
    extractor slip) is left out."""

    def test_split_surah_and_strays(self):
        from checks.futuh.rows import VOLUMES, load_rows
        maidah = load_rows(lambda s, a: s == 5)
        vols = {r.id.split("-")[0] for r in maidah}
        self.assertEqual(vols, {"v1", "v2"})
        late = load_rows(lambda s, a: s == 114)
        self.assertTrue(late and all(r.id.startswith("v6-") for r in late))
        # vol. 3 has rows anchored "at" sūrah 4, vol. 1 "at" 6 and 37: none is read
        self.assertFalse([r.id for r in load_rows(lambda s, a: s == 4) if not r.id.startswith("v1-")])
        self.assertFalse([r.id for r in load_rows(lambda s, a: s == 37) if r.id.startswith("v1-")])
        self.assertEqual(sorted(VOLUMES), [1, 2, 3, 4, 5, 6])


@needs.futuh
class Waqf(unittest.TestCase):
    def test_printed_forms(self):
        from checks import waqf
        r = waqf.run()
        self.assertEqual((r["covered"], r["rows"]), (806, 871))

    def test_planted_rule_error_is_caught(self):
        from checks import waqf
        real = waqf.forms
        with mock.patch.object(waqf, "forms", lambda w, r: [f for f in real(w, r) if not f[0].startswith("naql")]):
            r = waqf.run()
        self.assertLess(r["covered"], 806 - 100)



if __name__ == "__main__":
    unittest.main()
