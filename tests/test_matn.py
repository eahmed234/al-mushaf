"""The two poems (data/matn) and what holds their text: the count and the metre (checks/matn.py)."""
import random
import unittest

from checks import matn as M
from checks.matn import SHADDA, SUKUN, TANWIN, VOWELS, unmarked, verse_scans


def poem(slug: str) -> dict[int, list[str]]:
    return M.read(slug)["verses"]


class Poems(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.poems = {slug: poem(slug) for slug in M.POEMS}

    def test_every_verse_is_there_and_whole(self):
        for slug, n in M.POEMS.items():
            self.assertEqual(list(self.poems[slug]), list(range(1, n + 1)))
            self.assertEqual([v for v, hs in self.poems[slug].items() if len(hs) != 2 or not all(h.strip() for h in hs)], [])

    def test_every_half_scans_and_no_letter_lacks_its_mark(self):
        off = {(slug, n, h) for slug, vs in self.poems.items() for n, hs in vs.items() for h, ok in zip("ab", verse_scans(*hs)) if not ok}
        self.assertEqual(off, M.IRREGULAR)
        self.assertEqual([(slug, n) for slug, vs in self.poems.items() for n, hs in vs.items() if any(map(unmarked, hs))], [])

    def test_nothing_of_the_editor_is_in_it(self):
        """No digits, brackets or Latin letters."""
        for slug, vs in self.poems.items():
            self.assertEqual([n for n, hs in vs.items() for h in hs if any(c.isdigit() or c.isascii() and c != " " or c in "⟦⟧«»﴿﴾،؛" for c in h)], [], slug)

    def test_planted_faults_do_not_scan(self):
        """What the metre and the marks catch of a slip in the text, over 150 verses each: a vowel put for another is not heard by the
        metre; a word lost or written twice, a sukūn voweled, a tanwīn or a shaddah lost is."""
        rng = random.Random(1)
        verses = [(n, hs) for n, hs in self.poems["shatibiyyah"].items() if n != 930]

        def caught(slip) -> float:
            hit = tried = 0
            for _, (a, b) in rng.sample(verses, 150):
                bad = slip(a)
                if bad is not None and bad != a:
                    tried += 1
                    hit += not verse_scans(bad, b)[0] or bool(unmarked(bad))
            self.assertGreater(tried, 60)
            return hit / tried

        def at(chars, new):
            def slip(a):
                # (inside the half: its last letters stand at the pause)
                where = [i for i, c in enumerate(a[:-6]) if c in chars]
                return (lambda i: a[:i] + new + a[i + 1:])(rng.choice(where)) if where else None
            return slip

        def word(new):
            def slip(a):
                ws = a.split()
                i = rng.randrange(len(ws))
                return " ".join(ws[:i] + new(ws[i]) + ws[i + 1:])
            return slip

        # (over every place of both poems: 99.6 %, 99.9 %, 99.9 %, 67 %)
        self.assertGreater(caught(word(lambda w: [])), 0.97, "a word lost")
        self.assertGreater(caught(word(lambda w: [w, w])), 0.97, "a word twice")
        self.assertGreater(caught(at(SUKUN, VOWELS[0])), 0.97, "a sukūn voweled")
        self.assertGreater(caught(at(TANWIN, "")), 0.97, "a tanwīn lost")
        self.assertGreater(caught(at(SHADDA, "")), 0.5, "a shaddah lost")


class Count(unittest.TestCase):
    """The count check catches a verse lost, a gap in the numbers, a half lost and a chapter out of order."""

    def made(self):
        verses = {i: ["x", "y"] for i in range(1, M.POEMS["durrah"] + 1)}
        return {"chapters": [{"first": 10, "name": "x"}, {"first": 62, "name": "y"}, {"first": 62, "name": "z"}], "verses": verses}

    def test_right(self):
        self.assertEqual(M.count_problems("durrah", self.made()), [])

    def test_planted(self):
        p = self.made()
        del p["verses"][241]
        self.assertEqual(M.count_problems("durrah", p), ["durrah: 240 verses, not 241"])
        p = self.made()
        p["verses"][242] = p["verses"].pop(7)
        self.assertEqual(len(M.count_problems("durrah", p)), 1, "a number skipped")
        p = self.made()
        p["verses"][7] = ["x", ""]
        self.assertEqual(M.count_problems("durrah", p), ["durrah 7: not two halves"])
        p = self.made()
        p["chapters"].reverse()
        self.assertEqual(len(M.count_problems("durrah", p)), 1, "chapters out of order")


class Metre(unittest.TestCase):
    """The metre check over a poem names a half that does not scan, and a listed half that does."""

    def test_planted(self):
        verses = M.read("durrah")["verses"]
        a, b = verses[1]
        self.assertEqual(M.metre_problems("durrah", {1: [a, b]}), [])
        self.assertIn("durrah 1a: does not scan", M.metre_problems("durrah", {1: [a + " " + a, b]}))
        self.assertIn("durrah 194a: listed as irregular, and scans", M.metre_problems("durrah", {194: [a, b]}))


if __name__ == "__main__":
    unittest.main()
