"""data/layout/indopak16.json (render.lines16): the 16-line Indo-Pak muṣḥaf's line breaks as spine word ids.

Runs from the committed files and the spine alone."""
import copy
import json
import unittest

from render import lines16 as L


class Lines16(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.ruku, cls.margin = (json.loads(f.read_text(encoding="utf-8")) for f in (L.OUT, L.RUKU, L.MARGIN))

    def broken(self, edit) -> str:
        d = copy.deepcopy(self.d)
        edit(d)
        return "\n".join(L.problems(d, self.ruku, self.margin))

    def line(self, d, page, n):
        return d["pages"][page - L.FIRST]["lines"][n - 1]

    def test_the_files_hold(self):
        self.assertEqual(L.problems(self.d, self.ruku, self.margin), [])

    def test_no_text_of_the_print(self):
        for f in (L.OUT, L.MARGIN):
            self.assertFalse([c for c in f.read_text(encoding="utf-8") if "\u0600" <= c <= "\u06ff" or "\u0750" <= c <= "\u08ff"])

    def test_the_two_kinds_of_opening(self):
        heads = [r for p in self.d["pages"] for r in p["lines"] if r["type"] == "surah_header"]
        self.assertEqual((sum("basmalah" in r for r in heads), len(heads)), (80, 114))

    def test_a_word_on_two_lines_or_none(self):
        def lose(d):
            self.line(d, 334, 1)["last"] = "26:59:3"
        self.assertIn("p334 row 2: begins at 26:60:1, not at 26:59:4", self.broken(lose))

    def test_a_ruku_on_the_row_before(self):
        """26:68's rukūʿ ends on p.334 row 8, its first word."""
        def move(d):
            self.line(d, 334, 7)["last"] = "26:68:5"
            self.line(d, 334, 8)["first"] = "26:69:1"
        self.assertIn("rukūʿ 26:68: 26:68:5 stands at (334, 7), and the margin has no tab there", self.broken(move))

    def test_a_page_lost(self):
        self.assertIn("the pages are not 2 to 549", self.broken(lambda d: d["pages"].pop(400)))

    def test_a_basmalah_lost(self):
        def lose(d):
            for r in d["pages"][46 - L.FIRST]["lines"]:
                r.pop("basmalah", None)
        got = self.broken(lose)
        self.assertIn("p46 row 4: no basmalah under the header of sūrah 3", got)
        self.assertIn("not 112 basmalahs", got)

    def test_a_basmalah_too_many(self):
        def add(d):
            next(r for p in d["pages"] for r in p["lines"] if r["type"] == "surah_header" and r["surah"] == 9)["basmalah"] = True
        self.assertIn("a basmalah in the header of sūrah 9", self.broken(add))

    def test_a_narrow_line_inside_a_surah(self):
        self.assertIn("p10 row 3: narrower than the page", self.broken(lambda d: self.line(d, 10, 3).update(width=0.5)))


if __name__ == "__main__":
    unittest.main()
