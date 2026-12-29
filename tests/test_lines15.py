"""data/layout/indopak15.json (render.lines15): the 15-line Indo-Pak muṣḥaf's line breaks as spine word ids.

Runs from the committed file and the spine alone."""
import copy
import json
import unittest

from render import lines15 as L


class Lines15(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(L.OUT.read_text(encoding="utf-8"))

    def broken(self, edit) -> str:
        d = copy.deepcopy(self.d)
        edit(d)
        return "\n".join(L.problems(d))

    def line(self, d, page, n):
        return d["pages"][page - L.FIRST]["lines"][n - 1]

    def test_the_file_holds(self):
        self.assertEqual(L.problems(self.d), [])

    def test_no_text_of_the_print(self):
        self.assertFalse([c for c in L.OUT.read_text(encoding="utf-8") if "\u0600" <= c <= "\u06ff" or "\u0750" <= c <= "\u08ff"])

    def test_the_basmalahs_have_lines_of_their_own(self):
        rows = [r for p in self.d["pages"] for r in p["lines"]]
        self.assertEqual((sum(r["type"] == "basmalah" for r in rows), sum("basmalah" in r for r in rows)), (112, 0))

    def test_a_word_on_two_lines_or_none(self):
        """Page 284 row 1 and the row under it."""
        def lose(d):
            a = self.line(d, 284, 1)
            s, v, w = a["last"].split(":")
            a["last"] = f"{s}:{v}:{int(w) - 1}"
        self.assertIn("p284 row 2: begins at", self.broken(lose))

    def test_a_page_that_ends_inside_an_ayah(self):
        def move(d):
            a, b = self.line(d, 284, 15), self.line(d, 285, 1)
            s, v, w = b["first"].split(":")
            a["last"], b["first"] = b["first"], f"{s}:{v}:{int(w) + 1}"
        self.assertRegex(self.broken(move), r"p284: ends on \S+, which ends no āyah")

    def test_a_page_lost(self):
        self.assertIn("the pages are not 2 to 611", self.broken(lambda d: d["pages"].pop(400)))

    def test_a_row_lost(self):
        def lose(d):
            rows = d["pages"][284 - L.FIRST]["lines"]
            rows[0]["last"] = rows.pop(1)["last"]
        self.assertEqual("p284: 14 lines, not 15", self.broken(lose))

    def test_a_basmalah_lost(self):
        def lose(d):
            for p in d["pages"]:
                p["lines"] = [r for r in p["lines"] if not (r["type"] == "basmalah" and r["surah"] == 3)]
        got = self.broken(lose)
        self.assertIn("no basmalah under the header of sūrah 3", got)
        self.assertIn("not 112 basmalahs", got)

    def test_a_narrow_line_inside_a_surah(self):
        self.assertIn("p284 row 3: narrower than the page", self.broken(lambda d: self.line(d, 284, 3).update(width=0.5)))


if __name__ == "__main__":
    unittest.main()
