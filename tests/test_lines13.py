"""data/layout/indopak13.json (render.lines13): the 13-line Indo-Pak muṣḥaf's line breaks as spine word ids.

Runs from the committed files and the spine alone."""
import copy
import json
import unittest

from render import lines13 as L


class Lines13(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.ruku = (json.loads(f.read_text(encoding="utf-8")) for f in (L.OUT, L.RUKU))

    def broken(self, edit) -> str:
        d = copy.deepcopy(self.d)
        edit(d)
        return "\n".join(L.problems(d, self.ruku))

    def line(self, d, page, n):
        return d["pages"][page - L.FIRST]["lines"][n - 1]

    def test_the_file_holds(self):
        self.assertEqual(L.problems(self.d, self.ruku), [])

    def test_no_text_of_the_scan(self):
        raw = L.OUT.read_text(encoding="utf-8")
        self.assertFalse([c for c in raw if "؀" <= c <= "ۿ" or "ݐ" <= c <= "ࣿ"])

    def test_a_word_on_two_lines_or_none(self):
        def lose(d):
            self.line(d, 4, 1)["last"] = "2:5:1"
        self.assertIn("p4 row 2: begins at", self.broken(lose))

    def test_a_break_moved_by_one_word_beside_a_ruku(self):
        """19:40's rukūʿ ends on p.429 row 6: its last word put on row 5."""
        def move(d):
            self.line(d, 429, 5)["last"] = "19:40:8"
            self.line(d, 429, 6)["first"] = "19:41:1"
        self.assertIn("rukūʿ 19:40", self.broken(move))

    def test_a_page_lost(self):
        self.assertIn("the pages are not 2 to 848", self.broken(lambda d: d["pages"].pop(400)))

    def test_a_basmalah_lost(self):
        def lose(d):
            p = next(p for p in d["pages"] if p["page"] == 848)
            p["lines"] = [r for r in p["lines"] if r["type"] != "basmalah"]
        got = self.broken(lose)
        self.assertIn("no basmalah under the header of sūrah 114", got)
        self.assertIn("p848: 6 lines, not 7", got)

    def test_a_narrow_line_inside_a_surah(self):
        self.assertIn("p10 row 3: narrower than the page", self.broken(lambda d: self.line(d, 10, 3).update(width=0.5)))

    def test_a_broken_word_named_wrongly(self):
        self.assertIn("broken 2:8:7", self.broken(lambda d: d["broken"][0].update(row=6)))


if __name__ == "__main__":
    unittest.main()
