"""data/layout/pause_indopak13.json and pause_darussalam16.json (render.pause_signs): the 13-line Indo-Pak muṣḥaf's pause signs
by spine word id, and where Darussalam's 16-line one has another sign than the text.

Runs from the committed files alone."""
import copy
import json
import unittest

from render import lines13, lines16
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

    def test_the_other_prints_sign_where_the_scan_has_none(self):
        """15 places (decisions.md, "Both sets of pause signs"): the file has the other print's sign and `differs` still says the
        scan has none; 52:33:6 (page 731) is an āyah's end."""
        taken = [r for r in self.d["differs"] if r.get("taken")]
        self.assertEqual((len(taken), {r["here"] for r in taken}), (15, {""}))
        self.assertEqual((self.d["words"]["5:4:17"], self.d["ends"]["52:33:6"]), ("zay", "jim"))

    def test_a_taken_sign_left_out_not_marked_or_marked_over_the_scans(self):
        def entry(d, w):
            return next(r for r in d["differs"] if r["word"] == w)
        self.assertIn("differs 5:4:17: the file has ''", self.broken(lambda d: d["words"].pop("5:4:17")))
        self.assertIn("differs 5:4:17: the other print's sign is taken", self.broken(lambda d: entry(d, "5:4:17").pop("taken")))

        def over(d):
            entry(d, "2:279:13")["taken"] = True
            d["words"]["2:279:13"] = "jim"
        self.assertIn("differs 2:279:13: the other print's sign is taken", self.broken(over))

    def test_a_correction_undone(self):
        """2:279:13: the scan has ط (page 64), the other print's text ج."""
        self.assertIn("differs 2:279:13", self.broken(lambda d: d["words"].update({"2:279:13": "jim"})))


class PauseSigns16(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.layout = (json.loads(f.read_text(encoding="utf-8")) for f in (P.OUT16, lines16.OUT))

    def broken(self, edit) -> str:
        d = copy.deepcopy(self.d)
        edit(d)
        return "\n".join(P.problems16(d, self.layout))

    def test_the_file_holds(self):
        self.assertEqual(P.problems16(self.d, self.layout), [])
        self.assertEqual((len(self.d["words"]), len(self.d["ends"]), len(self.d["pages"])), (215, 14, 229))
        self.assertEqual(set(self.d["ends"].values()), {"mim"})

    def test_no_text_of_the_print(self):
        raw = P.OUT16.read_text(encoding="utf-8")
        self.assertFalse([c for c in raw if "\u0600" <= c <= "\u06ff" or "\u0750" <= c <= "\u08ff"])

    def test_an_entry_equal_to_the_spines_sign(self):
        # 2:2:4 has the three dots in the text, and 1:1:1 no sign
        self.assertIn("words 2:2:4: the spine has that already", self.broken(lambda d: d["words"].update({"2:2:4": "three"})))
        self.assertIn("words 1:1:1: the spine has that already", self.broken(lambda d: d["words"].update({"1:1:1": ""})))

    def test_a_wrong_page(self):
        self.assertIn("pages 28:35:11: on page 352, not 353", self.broken(lambda d: d["pages"].update({"28:35:11": 353})))

    def test_a_word_that_is_none_and_one_left_out(self):
        self.assertIn("words 28:35:99: no such word", self.broken(lambda d: d["words"].update({"28:35:99": "jim"})))
        self.assertIn("pages 28:35:11: no place of the file", self.broken(lambda d: d["words"].pop("28:35:11")))

    def test_the_parts(self):
        def over(d):
            d["ends"]["28:35:11"] = "mim"
        self.assertIn("ends 28:35:11: no āyah ends there", self.broken(over))
        self.assertIn("28:35:11: in words and in ends", self.broken(over))
        self.assertIn("words 1:1:4: an āyah ends there", self.broken(lambda d: d["words"].update({"1:1:4": "jim"})))
        self.assertIn("ends 2:274:17: sign ''", self.broken(lambda d: d["ends"].update({"2:274:17": ""})))
        self.assertIn("out of order", self.broken(lambda d: d["words"].update({"1:1:1": d["words"].pop("2:61:44")})))

    def test_an_unknown_name(self):
        self.assertIn("words 28:35:11: sign 'jeem'", self.broken(lambda d: d["words"].update({"28:35:11": "jeem"})))
        self.assertIn("signs: 'mim' is not U+06DC", self.broken(lambda d: d["signs"].update({"mim": "U+06DC"})))


if __name__ == "__main__":
    unittest.main()
