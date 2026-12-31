"""The verses of the rulings held to the pages cited (checks/shawahid_pages.py): that a verse away from its page is found,
that an exception has to be needed, and that the committed farsh holds. The uṣūl half reads what ./mushaf build made and
is run by tools/ship.py --site and CI; here it is shown on a made-up build."""
import json
import tempfile
import unittest
from pathlib import Path

from checks import shawahid_pages as P
from mushaf_core import yamlio
from render import shawahid_data as S

PAGES = {"shatibiyyah": {1: (10, 11), 2: (12, 12)}, "durrah": {1: (20, 21)}}


def pair(verse, *cited, at="farsh 2:1:1", poem="shatibiyyah"):
    return (at, poem, verse, frozenset(cited))


def row(verses, why="x", at=("farsh 2:1:1",)):
    return {"poem": "shatibiyyah", "verses": verses, "why": why, "at": list(at)}


class Holding(unittest.TestCase):
    def test_a_cite_in_the_commentary_fits(self):
        self.assertEqual(P.held([pair(1, 11), pair(1, 3, 10), pair(1, 20, 21, poem="durrah")], PAGES, []), [])

    def test_a_verse_three_pages_from_its_cite(self):
        self.assertEqual(P.held([pair(1, 14)], PAGES, []), ["farsh 2:1:1: shatibiyyah 1 is on wafi 10-11; cited: 14"])

    def test_no_cite_of_the_book(self):
        self.assertIn("no cite of that book", P.held([pair(2)], PAGES, [])[0])

    def test_an_exception(self):
        self.assertEqual(P.held([pair(1, 14)], PAGES, [row([1])]), [])
        self.assertIn("is not needed", P.held([pair(1, 11)], PAGES, [row([1])])[0], "the cite fits")
        self.assertIn("is not needed", P.held([pair(1, 14)], PAGES, [row([1, 2])])[0], "one verse of the row is not there")
        self.assertIn("wants", P.held([pair(1, 14)], PAGES, [row([1], why="")])[0])
        self.assertEqual(len(P.held([pair(1, 14)], PAGES, [row([1], at=["farsh 2:1:2"])])), 2, "of another word")

    def test_a_verse_missing_from_the_pages(self):
        pages = {poem: {v: (v, v) for v in range(1, n + 1)} for poem, n in S.VERSES.items()}
        self.assertEqual(P.pages_problems(pages), [])
        del pages["durrah"][7]
        self.assertEqual(P.pages_problems(pages), ["pages.yaml: no page for durrah 7"])
        pages["durrah"][7] = (3, 3)
        self.assertEqual(P.pages_problems(pages), ["pages.yaml: the pages of durrah do not go forward"])

    def test_pages_against_the_books(self):
        self.assertEqual(P.stale(PAGES, {"durrah": {1: (20, 21)}}), [])
        self.assertIn("the book gives [22, 23]", P.stale(PAGES, {"durrah": {1: (22, 23)}})[0])


class Index(unittest.TestCase):
    """Made-up verses and pages: two printed together, their commentary running on, then a third."""

    def test_blocks(self):
        one, two, three = "ابتثجحخدذرزسشصضطظعغ", "فقكلمنهويابجدهوزحطي", "قرشتثخذضظغابتجحدرسص"
        talk = "وهذا شرح طويل جدا " * 9
        pages = ["", f"مقدمة\n{one}\n{two}\n{talk}\n", f"{talk}\n(١) حاشية {three}\n", f"{talk}\n{three}\n{talk}"]
        self.assertEqual(P.spans([P.letters(v) for v in (one, two, three)], pages), [(1, 3), (1, 3), (3, 3)])
        pages[3] = f"{three}\n{talk}"                    # nothing of the first two above the third: they end on the page before
        self.assertEqual(P.spans([P.letters(v) for v in (one, two, three)], pages), [(1, 2), (1, 2), (3, 3)])


class Cites(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(P.parse("wafi 75-76, 80 (al-Akhfash)"), ("wafi", {75, 76, 80}))
        self.assertEqual(P.parse("as_hafs"), ("", set()))

    def test_a_build_and_the_entries(self):
        usul = {"naql": {"shatibiyyah": [{"verses": [1], "readers": ["warsh"]}, {"verses": [2], "words": ["2:1:1"]}]},
                "form:naql": {"shatibiyyah": [{"verses": [2]}]}}
        stop = {"ends": {}, "ways": [], "pages": {"1": {"stops": {"2:1:2": {"f": [["naql", ["wafi 12"], {}]]}}}}}
        key = {"kind": "usul", "key": "naql", "wujuh": [{"wajh": "naql", "cites": ["wafi 10", "idah 90"]}]}
        at = {"kind": "usul", "key": "naql@2:1:1", "wujuh": [{"wajh": "naql", "cites": ["wafi 12"]}]}
        with tempfile.TemporaryDirectory() as d:
            build = Path(d)
            (build / "pack/options").mkdir(parents=True)
            (build / "stop" / P.LAYOUT / "warsh").mkdir(parents=True)
            (build / "pack/options/warsh.json").write_text(json.dumps({"keys": [key, at]}))
            (build / "stop" / P.LAYOUT / "warsh/p1.json").write_text(json.dumps(stop))
            cites = P.usul_cites(P.named(usul), build)
        got = {(w, v): c for w, _, v, c in P.usul_pairs(usul, cites)}
        self.assertEqual(got, {("usul naql", 1): {10, 12}, ("usul naql", 2): {10, 12}, ("usul form:naql", 2): {12}})
        self.assertEqual(P.held(P.usul_pairs(usul, cites), PAGES, []), [])
        self.assertIn("usul naql: shatibiyyah 2", P.held(P.usul_pairs(usul, cites), {"shatibiyyah": {1: (10, 10), 2: (30, 30)}}, [])[0])


class Committed(unittest.TestCase):

    def test_the_farsh(self):
        pages = P.load_pages()
        self.assertEqual(P.pages_problems(pages), [])
        excepted = yamlio.safe_load(P.EXCEPT.read_text(encoding="utf-8"))
        farsh = [{**x, "at": at} for x in excepted if (at := [a for a in x["at"] if a.startswith("farsh ")])]
        got = P.held(P.farsh_pairs(S.load()["farsh"], S.farsh_places()), pages, farsh)
        self.assertEqual(got, [])


if __name__ == "__main__":
    unittest.main()
