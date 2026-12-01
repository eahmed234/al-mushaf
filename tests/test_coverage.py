"""The books' coverage check (pipeline.coverage): matn units and "قرأ" statements whose commentary produced
no kept row, or rows pipeline.farsh_books places nowhere. On the two known losses: al-Wāfī p. 213's
iltiqāʾ al-sākinayn verses (no rows; the rules were added by hand later) and p. 250's شنآن (rows
extracted, then placed nowhere). Each test has a planted twin. Needs books/ and pipeline/out/."""
import unittest

from . import needs

try:
    from pipeline.coverage import OUT
    HAVE_OUT = (OUT / "farsh" / "wafi" / "p250.json").exists()
except Exception:  # noqa: BLE001
    HAVE_OUT = False
out = unittest.skipUnless(HAVE_OUT, "pipeline/out/ (the private extraction repo) not here")


@needs.books
class Verses(unittest.TestCase):
    def test_wafi_numbers_and_runs(self):
        """p. 213: verse 49, then 51-54 printed together with their commentary after 54: joined into units."""
        from pipeline.coverage import units, wafi_verses
        nums = [v["number"] for v in wafi_verses(213)]
        self.assertIn(49, nums)
        self.assertTrue({51, 52, 53, 54} <= set(nums), nums)
        us = [u for u in units("wafi", [213]) if u["page"] == 213]
        joined = {n for u in us for n in u.get("joined", [])}
        self.assertTrue({52, 54} <= joined, us)

    def test_idah_half_lines(self):
        """p. 239: al-Māʾidah's two verses, four half-lines, one unit above the commentary; the
        Shāṭibiyyah verses quoted in the footnotes are not matn."""
        from pipeline.coverage import idah_verses
        vs = idah_verses(239)
        self.assertEqual(sum(v["lines"] for v in vs if v["page"] == 239 and v["words"].startswith("وَشَنَآنُ")), 4)
        self.assertFalse(any("وَسَكَّنْ" in v["words"] for v in vs))


@needs.books
@out
class Losses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pipeline import coverage as C
        cls.C = C

    def unit(self, res, page, number):
        return next(u for u in res["units"] if u["page"] == page and u["number"] == number)

    def test_iltiqa_213_uncovered(self):
        res = self.C.coverage("wafi", [212, 213, 214])
        self.assertEqual(self.unit(res, 213, 51)["rows"], 0)

    def test_planted_row_covers_213(self):
        """A row whose quote falls in the unit's text covers it."""
        res0 = self.C.coverage("wafi", [212, 213, 214])
        u = self.unit(res0, 213, 51)
        loc = self.C.located("farsh", "wafi", [212, 213, 214]) + [([213, u["at"] + 5, u["at"] + 20], {"sura": None})]
        res = self.C.coverage("wafi", [212, 213, 214], loc=loc)
        self.assertEqual(self.unit(res, 213, 51)["rows"], 1)

    def test_shanaan_250_placed(self):
        """p. 250's first statement under al-Māʾidah's verse 1 has rows, and farsh_books places them (until
        2026-12-01 it placed none: the alif filter judged شنآن by يجرمنكم)."""
        res = self.C.coverage("wafi", [250])
        st = self.unit(res, 250, 1)["statements"][0]
        self.assertGreater(st["rows"], 0)
        self.assertGreater(st["placed"], 0)
        # its neighbour (أن صدوكم) is placed
        self.assertGreater(self.unit(res, 250, 1)["statements"][1]["placed"], 0)

    def test_planted_rows_lost_at_extraction(self):
        """Without the two شنآن rows (the extraction losing them) the same statement is reported as having no row at all."""
        loc = [(sp, r) for sp, r in self.C.located("farsh", "wafi", [250]) if r.get("word") != "شنآن"]
        res = self.C.coverage("wafi", [250], loc=loc)
        self.assertEqual(self.unit(res, 250, 1)["statements"][0]["rows"], 0)


if __name__ == "__main__":
    unittest.main()
