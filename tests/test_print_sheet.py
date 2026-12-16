"""tools/print_sheet.py and its map tools/print_books.json: every rāwī has a printed book, the offsets, a clear error
for a missing PDF (no traceback)."""
import io
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

from mushaf_core.ruwat import RUWAT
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

    def cli(self, argv, books_dir=None, pymupdf=True):
        """PS.main(argv) with stderr caught; `books_dir` replaces books/ for the PDFs; `pymupdf` False makes it unimportable
        (True: a stand-in module, for none of the paths below reaches the PDF library). Returns (status, stderr)."""
        orig = PS.open_pdf
        err = io.StringIO()
        with mock.patch.dict(sys.modules, {"pymupdf": types.ModuleType("pymupdf") if pymupdf else None}), \
                mock.patch.object(PS, "open_pdf", lambda book: orig(book, books_dir) if books_dir else orig(book)), \
                redirect_stderr(err):
            rc = PS.main(argv)
        return rc, err.getvalue()

    def test_missing_pdf_is_a_message_from_the_command_line(self):
        """A real rāwī whose book is not under books_dir: one line naming the PDF, status 1, no traceback."""
        book = self.books[PS.book_of("warsh", self.books)]
        with tempfile.TemporaryDirectory() as d:
            rc, err = self.cli(["warsh", "3"], Path(d))
        self.assertEqual(rc, 1)
        self.assertEqual(err, f"print_sheet: missing {Path(d) / book['file']}: put the PDF there (books/ is gitignored)\n")

    def test_unknown_rawi_is_a_message(self):
        rc, err = self.cli(["nobody", "3"])
        self.assertEqual(rc, 1)
        self.assertEqual(err, f"print_sheet: no printed book for rāwī 'nobody' in {PS.MAP.relative_to(PS.ROOT)}\n")

    def test_no_pymupdf_is_a_message(self):
        rc, err = self.cli(["warsh", "3"], pymupdf=False)
        self.assertEqual(rc, 2)
        self.assertTrue(err.startswith("needs pymupdf: run it as "), err)
        self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
