"""data/layout/pause_indopak13.json (render.pause_signs): the 13-line Indo-Pak muṣḥaf's pause signs by spine word id.

Runs from the committed files alone."""
import copy
import json
import unittest

from render import lines13
from render import pause_signs as P


class PauseSigns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.layout = (json.loads(f.read_text(encoding="utf-8")) for f in (P.OUT, lines13.OUT))

    def broken(self, edit) -> str:
        d = copy.deepcopy(self.d)
        edit(d)
        return "\n".join(P.problems(d, self.layout))

    def test_the_file_holds(self):
        self.assertEqual(P.problems(self.d, self.layout), [])

    def test_no_text_of_the_scan(self):
        raw = P.OUT.read_text(encoding="utf-8")
        self.assertFalse([c for c in raw if "؀" <= c <= "ۿ" or "ݐ" <= c <= "ࣿ"])

    def test_places_read_from_the_scan(self):
        """2:2 (page 3) has its two pairs of dots; 18:1's sakt is a reading's, not here; 47:4 (page 704) has four signs."""
        self.assertEqual([self.d["words"][w] for w in ("2:2:4", "2:2:5", "47:4:20")],
                         ["jim sala three", "jim three", "zay jim qif three"])
        self.assertEqual(self.d["ends"]["18:1:11"], "ta")

    def test_a_sign_moved_to_the_next_word(self):
        def move(d):
            d["words"]["2:2:6"] = d["words"].pop("2:2:5")
        self.assertIn("2:2:6: ", self.broken(move))

    def test_a_sign_at_an_ayah_end_listed_as_between_words(self):
        self.assertIn("1:2:4: an āyah ends there", self.broken(lambda d: d["words"].update({"1:2:4": "la"})))

    def test_an_unknown_sign_and_a_sign_twice(self):
        self.assertIn("signs 'taa'", self.broken(lambda d: d["ends"].update({"1:4:3": "taa"})))
        self.assertIn("signs 'ta ta'", self.broken(lambda d: d["ends"].update({"1:4:3": "ta ta"})))

    def test_a_sign_of_hafs_alone_that_the_file_has_not(self):
        self.assertEqual(self.d["hafs_only"], ["sakta"])
        self.assertIn("hafs_only: 'saktah'", self.broken(lambda d: d["hafs_only"].append("saktah")))

    def test_three_dots_alone(self):
        self.assertIn("2:2:4: three dots without their pair", self.broken(lambda d: d["words"].update({"2:2:5": "jim"})))

    def test_another_counts_end_where_none_is(self):
        self.assertIn("no other count", self.broken(lambda d: d["words"].update({"2:5:5": "five"})))

    def test_a_correction_undone(self):
        """2:279:13: the scan has ط (page 64), the other print's text ج."""
        self.assertIn("differs 2:279:13", self.broken(lambda d: d["words"].update({"2:279:13": "jim"})))


if __name__ == "__main__":
    unittest.main()
