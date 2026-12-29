"""checks/book_quotes.py: a book's words in a tracked file are found, the Qurʾān's words and the allowed terms are not.

The detector is given a made-up corpus (words built from letters, no book's text is typed here); the last class plants a run
cut from the real books at run time and needs `books/` and `sources/` (it skips where they are not, as on GitHub)."""
import io
import random
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from checks import book_quotes as B
from tests import needs
from tools import check as C

POEMS = {"data/matn/shatibiyyah.yaml", "data/matn/durrah.yaml"}   # docs/decisions.md, "The two poems"
LETTERS = "بتثجحخدذرزسشصضطظعغفقكلمنهوي"


def words(n: int, seed: int) -> list[str]:
    """n made-up words of four letters, the same each run."""
    r = random.Random(seed)
    return ["".join(r.choice(LETTERS) for _ in range(4)) for _ in range(n)]


BOOK = words(60, 1)            # a made-up book
QURAN = words(40, 2) + BOOK[20:30] + words(10, 3)   # the made-up Qurʾān holds BOOK[20:30] as a stretch
LISTED = [BOOK[21], BOOK[27], BOOK[22], BOOK[28], BOOK[24], BOOK[26]]   # words the Qurʾān writes, in an order it does not
OTHER = "ضضضض"                # a word the made-up Qurʾān does not write
assert OTHER not in QURAN and OTHER not in BOOK
DET = B.Detector(B.Corpus([" ".join(BOOK), " ".join(LISTED + [OTHER])], [" ".join(QURAN)]),
                 terms=[" ".join(BOOK[40:46])], names=[" ".join(BOOK[50:56])])


def find(text: str, path: str = "docs/x.md") -> list:
    return DET.find(text, path)


class Runs(unittest.TestCase):
    def test_a_run_of_the_book_is_found_with_its_length(self):
        hits = find("# " + " ".join(BOOK[0:8]))
        self.assertEqual([(h.words, h.line) for h in hits], [(8, 1)])

    def test_five_words_is_a_quote_and_four_is_not(self):
        self.assertEqual([h.words for h in find(" ".join(BOOK[0:5]))], [5])
        self.assertEqual(find(" ".join(BOOK[0:4])), [])

    def test_words_that_are_not_a_stretch_of_the_book_are_not_found(self):
        self.assertEqual(find(" ".join(BOOK[0:4] + BOOK[10:14])), [])   # two pieces, each short, side by side

    def test_a_stretch_of_the_quran_is_not_a_quote(self):
        self.assertEqual(find(" ".join(BOOK[20:29])), [])

    def test_a_quran_stretch_with_the_books_words_beside_it_is_found_for_its_own_part(self):
        hits = find(" ".join(BOOK[14:34]))   # 14-19 and 30-33 are the book's only
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].words, 20)   # (the run is the stretch of the book; the Qurʾān's part cannot hide its edges)

    def test_a_list_of_words_the_quran_writes_in_another_order_is_not_a_quote(self):
        self.assertEqual(find(" ".join(LISTED)), [])
        self.assertEqual([h.words for h in find(" ".join(LISTED + [OTHER]))], [7])   # planted: one word the Qurʾān does not write

    def test_a_run_over_a_line_end_is_one_run_and_a_latin_word_ends_it(self):
        h = find(" ".join(BOOK[0:3]) + "\n" + " ".join(BOOK[3:7]))
        self.assertEqual([(x.words, x.line, x.last) for x in h], [(7, 1, 2)])
        self.assertEqual(find(" ".join(BOOK[0:3]) + " wafi 3 " + " ".join(BOOK[3:7])), [])

    def test_marks_and_letter_forms_do_not_hide_a_run(self):
        plain = " ".join(BOOK[0:6])
        marked = plain.replace("ب", "بَ").replace("ي", "ى")
        self.assertEqual([h.sha for h in find(marked)], [h.sha for h in find(plain)])
        self.assertTrue(find(marked))

    def test_the_farsh_files_allow_fourteen_words_and_no_more(self):
        self.assertEqual(find(" ".join(BOOK[0:14]), "data/farsh_books/002.yaml"), [])
        self.assertEqual([h.words for h in find(" ".join(BOOK[0:15]), "data/farsh_books/002.yaml")], [15])
        self.assertEqual(len(find(" ".join(BOOK[0:14]), "docs/x.md")), 1)   # (elsewhere the same fourteen are a quote)

    def test_a_title_a_label_or_a_list_of_readers_names_is_allowed(self):
        self.assertEqual(find(" ".join(BOOK[41:46])), [])   # inside a term
        self.assertEqual(find(" ".join(BOOK[50:56])), [])   # nothing but readers' names
        self.assertEqual(len(find(" ".join(BOOK[44:49]))), 1)   # a term and then others: a quote


class Phrases(unittest.TestCase):
    def test_a_short_phrase_in_marks_is_found_and_two_words_are_a_term(self):
        self.assertEqual([(h.words, h.kind) for h in find("see «%s» there" % " ".join(BOOK[0:3]))], [(3, "quoted")])
        self.assertEqual(find("see «%s» there" % " ".join(BOOK[0:2])), [])

    def test_the_same_phrase_outside_marks_is_not_a_quote(self):
        self.assertEqual(find("see %s there" % " ".join(BOOK[0:3])), [])

    def test_a_quranic_phrase_in_marks_is_not_found(self):
        self.assertEqual(find("«%s»" % " ".join(BOOK[22:25])), [])

    def test_the_yaml_quotes_that_make_a_string_are_not_marks(self):
        self.assertEqual(find('note: "%s"\n' % " ".join(BOOK[0:3]), "data/x.yaml"), [])
        self.assertEqual(len(find('note: "see "%s" here"\n' % " ".join(BOOK[0:3]), "data/x.yaml")), 1)

    def test_a_yaml_list_items_own_quotes_are_not_marks(self):
        three = " ".join(BOOK[0:3])
        self.assertEqual(find('  - "%s"\n' % three, "data/x.yaml"), [])
        self.assertEqual(len(find('  - "%s"\n' % three, "docs/x.md")), 1)              # (a bullet's quotes are marks)
        self.assertEqual(len(find('  - "see «%s» there"\n' % three, "data/x.yaml")), 1)
        self.assertEqual(len(find('  - "see \\"%s\\" there"\n' % three, "data/x.yaml")), 1)   # (marks inside the string)
        self.assertEqual(len(find('  - "%s" and "x"\n' % three, "data/x.yaml")), 1)    # (not one string)
        self.assertEqual([h.words for h in find('  - "%s"\n' % " ".join(BOOK[0:6]), "data/x.yaml")], [6])

    def test_in_code_only_the_french_and_curly_marks_count(self):
        self.assertEqual(find('x = "%s"\n' % " ".join(BOOK[0:3]), "tools/x.py"), [])
        self.assertEqual(len(find("# «%s»\n" % " ".join(BOOK[0:3]), "tools/x.py")), 1)

    def test_farsh_files_have_no_phrase_rule(self):
        self.assertEqual(find("«%s»" % " ".join(BOOK[0:3]), "data/farsh_text/002.yaml"), [])


class Allowlist(unittest.TestCase):
    def setUp(self):
        self.hit = find(" ".join(BOOK[0:6]), "docs/x.md")[0]

    def test_an_entry_allows_its_path_and_run_only(self):
        e = [{"path": "docs/x.md", "sha": self.hit.sha, "reason": "r"}]
        self.assertTrue(B.allowed(self.hit, e))
        self.assertFalse(B.allowed(self.hit, [{"path": "docs/y.md", "sha": self.hit.sha, "reason": "r"}]))
        self.assertFalse(B.allowed(self.hit, [{"path": "docs/x.md", "sha": "0" * 12, "reason": "r"}]))

    def test_the_hash_is_of_the_normalised_words(self):
        marked = find(" ".join(BOOK[0:6]).replace("ب", "بَ"), "docs/x.md")[0]
        self.assertEqual(marked.sha, self.hit.sha)

    def test_the_report_names_file_line_and_length_and_never_the_text_unless_asked(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = B.report([self.hit], [], show=False, history=False, check_unused=True)
        self.assertEqual(code, 1)
        self.assertIn("docs/x.md:1: a run of 6 words", out.getvalue())
        self.assertNotIn(BOOK[0], out.getvalue())
        out = io.StringIO()
        with redirect_stdout(out):
            B.report([self.hit], [], show=True, history=False, check_unused=True)
        self.assertIn(BOOK[0], out.getvalue())

    def test_an_allowed_run_passes_and_an_entry_that_matches_nothing_fails(self):
        e = {"path": "docs/x.md", "sha": self.hit.sha, "reason": "r"}
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(B.report([self.hit], [e], False, False, True), 0)
            self.assertEqual(B.report([], [e], False, False, True), 1)   # planted: the entry's run is gone
            self.assertEqual(B.report([], [e], False, False, False), 0)   # (`--base` and `--history` do not ask)
        self.assertIn("matches nothing", out.getvalue())

    def test_the_shipped_allowlist_has_a_reason_for_each_entry_and_only_the_poems_are_whole(self):
        for e in B.load_allow():
            self.assertTrue(e.get("reason"), e)
            self.assertTrue(e.get("sha") or e["path"] in POEMS, e)
        self.assertEqual({e["path"] for e in B.load_allow() if not e.get("sha")}, POEMS)


class Repo(unittest.TestCase):
    """The tree scan and `--base`, in a throw-away git repository."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.org")
        self.git("config", "user.name", "t")
        (self.root / "a.md").write_text("# one\n" + " ".join(BOOK[0:6]) + "\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        patch = mock.patch.object(B, "ROOT", self.root)
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(self.tmp.cleanup)

    def git(self, *a):
        subprocess.run(["git", *a], cwd=self.root, check=True, capture_output=True)

    def test_the_tree_scan_finds_a_tracked_and_an_untracked_file(self):
        (self.root / "b.md").write_text(" ".join(BOOK[10:15]) + "\n", encoding="utf-8")   # untracked, not ignored
        got = sorted((h.path, h.line) for h in B.scan_tree(DET))
        self.assertEqual(got, [("a.md", 2), ("b.md", 1)])

    def test_an_ignored_file_is_not_scanned(self):
        (self.root / ".gitignore").write_text("c.md\n")
        (self.root / "c.md").write_text(" ".join(BOOK[10:15]) + "\n", encoding="utf-8")
        self.assertEqual([h.path for h in B.scan_tree(DET)], ["a.md"])

    def test_base_reports_only_what_was_added_since(self):
        self.assertEqual(B.scan_tree(DET, "HEAD"), [])   # the base's own quote is not new
        with (self.root / "a.md").open("a", encoding="utf-8") as f:
            f.write(" ".join(BOOK[10:16]) + "\n")
        (self.root / "b.md").write_text(" ".join(BOOK[10:15]) + "\n", encoding="utf-8")
        got = sorted((h.path, h.line) for h in B.scan_tree(DET, "HEAD"))
        self.assertEqual(got, [("a.md", 3), ("b.md", 1)])


class CheckPy(unittest.TestCase):
    """tools/check.py's stage: a quote the changed file has and the base's did not is a problem."""

    def test_a_planted_quote_is_a_problem_and_the_base_s_own_is_not(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            def git(*a):
                return subprocess.run(["git", *a], cwd=root, check=True, capture_output=True, text=True).stdout
            git("init", "-q")
            git("config", "user.email", "t@example.org")
            git("config", "user.name", "t")
            (root / "old.md").write_text(" ".join(BOOK[0:6]) + "\n", encoding="utf-8")
            git("add", "-A")
            git("commit", "-q", "-m", "base")
            (root / "old.md").write_text(" ".join(BOOK[0:6]) + "\nmore\n", encoding="utf-8")
            (root / "new.md").write_text("x\n" + " ".join(BOOK[10:16]) + "\n", encoding="utf-8")
            with mock.patch.object(C, "ROOT", root), mock.patch.object(C, "git", lambda *a, **k: git(*a)), \
                    mock.patch.object(B, "detector", lambda: DET), mock.patch.object(B, "inputs_present", lambda: ""), \
                    mock.patch.object(B, "load_allow", lambda: []):
                found, why = C.book_quote_findings("HEAD", ["old.md", "new.md"])
        self.assertEqual(why, "")
        self.assertEqual([f["where"] for f in found], ["new.md line 2"])

    def test_without_books_it_says_why_and_finds_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "n.md").write_text(" ".join(BOOK[0:6]) + "\n", encoding="utf-8")
            with mock.patch.object(C, "ROOT", root), mock.patch.object(B, "inputs_present", lambda: "books/ is not here"):
                found, why = C.book_quote_findings("HEAD", ["n.md"])
        self.assertEqual((found, why), ([], "books/ is not here"))


class Skips(unittest.TestCase):
    def test_without_books_the_check_skips_and_says_so(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(B, "BOOKS", Path(d)):
            out = io.StringIO()
            with redirect_stdout(out):
                code = B.main([])
        self.assertEqual(code, 0)
        self.assertIn("skipped: books/ is not here", out.getvalue())


@needs.books
@needs.sources
class RealBooks(unittest.TestCase):
    """A run cut from the real books, planted here at run time; the tracked tree holds none. The planted runs are looked
    for in the opening of every book, against Ḥafṣ's words alone: the whole corpus takes too long to build in a test."""

    @classmethod
    def setUpClass(cls):
        cls.openings = {f.name: f.read_text(encoding="utf-8", errors="replace")[:20000].rsplit(None, 1)[0]
                        for f in sorted(B.BOOKS.glob("*.txt"))}
        cls.det = B.detector(B.Corpus(list(cls.openings.values()), [B.hafs_text()]))
        # a title, a label or a list of readers' names is allowed, so no run to be found is cut from one
        cls.terms = " | ".join(" ".join(B.norm(ln)) for t in B.term_texts() for ln in t.split("\n"))
        cls.names = {w for n in B.reader_names() for w in B.norm(n)}

    def book_run(self, text: str, n: int, quranic: bool) -> str | None:
        """n consecutive words of a book's text that are (not) a stretch of the Qurʾān, found by looking."""
        w = B.norm(text)
        for i in range(0, len(w) - n, 7):
            piece = w[i:i + n]
            run = " ".join(piece)
            if not quranic and (run in self.terms or set(piece) <= self.names):
                continue
            inq = all(h in self.det.quran for h in B.windows(piece))
            if inq == quranic and all(x in self.det.vocab for x in piece) == quranic:
                return run
        return None

    def test_a_run_cut_from_a_book_is_found(self):
        for name, text in self.openings.items():
            with self.subTest(book=name):
                run = self.book_run(text, 9, quranic=False)
                self.assertIsNotNone(run)
                hits = self.det.find("# " + run + "\n", "docs/planted.md")
                self.assertEqual([h.words for h in hits], [9])

    def test_a_stretch_of_the_quran_cut_from_a_book_is_not_found(self):
        run = next(filter(None, (self.book_run(t, 9, quranic=True) for t in self.openings.values())), None)
        self.assertIsNotNone(run)
        self.assertEqual(self.det.find(run, "docs/planted.md"), [])

    def test_the_tracked_tree_holds_no_quote_outside_the_allowlist(self):
        corpus = B.cached()
        if corpus is None:   # (tools/ship.py runs the same check as its `quotes` step, which builds it)
            self.skipTest("the books' corpus is not built: python3 -m checks.book_quotes")
        det = B.detector(corpus)
        allow = B.load_allow()
        used: set = set()
        bad = [f"{h.path}:{h.line} ({h.words} words)" for h in B.scan_tree(det) if not B.allowed(h, allow, used)]
        self.assertEqual(bad, [])
        self.assertEqual([e["path"] for i, e in enumerate(allow) if i not in used], [])


if __name__ == "__main__":
    unittest.main()
