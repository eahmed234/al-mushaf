"""tools/print_sheet.py and its map tools/print_books.json: every rāwī has a printed book, the offsets, a clear error
for a missing PDF (no traceback)."""
import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from mushaf_data.ruwat import RUWAT
from tools import print_sheet as PS


class PrintBooks(unittest.TestCase):
    def setUp(self):
        self.data = PS.load_map()
        self.books = self.data["books"]

    def test_every_rawi_has_a_book(self):
        for r in RUWAT:
            with self.subTest(rawi=r):
                self.assertTrue(PS.books_for(r, self.books))
        # the main-text rāwī comes first; a margin rāwī gets his qāriʾ's book
        self.assertEqual(PS.books_for("ibn_wardan", self.books), [("abu_jafar", "main")])
        self.assertEqual(PS.books_for("rawh", self.books), [("yaqub", "margin")])
        self.assertEqual(PS.books_for("idris", self.books), [("khalaf_ashir", "qiraah")])
        self.assertEqual([b for b, _ in PS.books_for("duri_kisai", self.books)], ["kisai", "kisai_2"])
        # broken input: a rāwī no book names
        self.assertEqual(PS.books_for("nobody", self.books), [])
        with self.assertRaises(PS.Missing):
            PS.book_of("nobody", self.books)

    def test_offsets(self):
        self.assertEqual(len(self.books), 12)
        for bid, b in self.books.items():
            self.assertEqual(PS.pdf_page(b, 1), 4, bid)        # muṣḥaf p1 is PDF page 5 (index 4)
            self.assertEqual(PS.pdf_page(b, 604), 607, bid)
        for bad in (0, 605):
            with self.assertRaises(PS.Missing):
                PS.pdf_page(self.books["warsh"], bad)

    def test_no_book_text(self):
        # file names, numbers and English notes only: no Arabic letter in the committed map
        text = PS.MAP.read_text(encoding="utf-8")
        self.assertFalse([c for c in text if "؀" <= c <= "ۿ"])

    def test_missing_pdf_is_a_message(self):
        book = {"file": "no-such-book-ED-6.pdf", "offset": 4}
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(PS.Missing) as e:
                PS.open_pdf(book, Path(d))
            self.assertIn("no-such-book-ED-6.pdf", str(e.exception))
        # the CLI turns it into one line and exit status 1 (pymupdf or not: 2 when it is absent)
        err = io.StringIO()
        with redirect_stderr(err):
            rc = PS.main(["nobody", "3"])
        self.assertIn(rc, (1, 2))
        self.assertNotIn("Traceback", err.getvalue())


if __name__ == "__main__":
    unittest.main()
