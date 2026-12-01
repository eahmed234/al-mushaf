"""The pilot of 2026-12-01 (checks.futuh.footnote_pilot): al-Futūḥ's footnotes against the books' farsh
per (place, rāwī). The comparison and the judging are tested on made-up groups; the acceptance test
(Shuʿbah's شنآن at 5:2:29 and 5:8:11, al-Wāfī p. 250, which the books' table lost) on the data, with
the books' text planted right as its twin. Each test has a planted error it must catch."""
import copy
import unittest

from . import needs

SUKUN, FATH = "شَنۡـَٔانُ", "شَنَـَٔانُ"


class Same(unittest.TestCase):
    def test_vowel_next_to_a_hamzah(self):
        """strict_same folds a vowel next to a hamzah as uṣūl; the pilot's comparison doesn't."""
        from checks.futuh.farsh_text import strict_same
        from checks.futuh.footnote_pilot import same
        self.assertTrue(strict_same(SUKUN, FATH, False))  # why the pilot can't use it alone
        self.assertFalse(same(SUKUN, FATH))
        self.assertTrue(same(FATH, FATH))

    def test_uşul_marks_and_a_clipped_end(self):
        """A madd mark and a last letter printed without its vowel are not farsh; another last vowel is."""
        from checks.futuh.footnote_pilot import same
        self.assertTrue(same("تُرجَع", "تُرۡجَعُ"))
        self.assertTrue(same("ٱلۡمَلَٰٓئِكَةُ", "ٱلۡمَلَٰئِكَةُ"))
        self.assertFalse(same("وَٱلۡكُفَّارِ", "وَٱلۡكُفَّارَ"))   # planted: jarr against naṣb
        self.assertFalse(same("يَحۡسِبَنَّ", "تَحۡسَبَنَّ"))


def claim(*groups, source="footnote"):
    return {"cite": "v1-p1-fn1", "source": source, "head": "", "unstated": set(), "problem": False,
            "groups": [{"readers": set(r), "maybe": set(m), "khulf": set(), "word": w, "implied": False, "via_usul": set()}
                       for r, w, m in groups]}


class Judge(unittest.TestCase):
    def setUp(self):
        from checks.futuh.footnote_pilot import judge_claim
        self.judge = judge_claim
        # a described group of three (sukūn), "والباقون" with its word (fatḥ), one rāwī maybe
        self.c = claim((["hisham", "ibn_dhakwan", "shuba"], None, []), (["qalun", "warsh", "hafs"], FATH, ["ishaq"]))
        self.texts = {"hisham": [SUKUN], "ibn_dhakwan": [SUKUN], "shuba": [SUKUN], "qalun": [FATH], "warsh": [FATH],
                      "hafs": [FATH], "ishaq": [FATH]}

    def test_agree(self):
        out = self.judge(self.c, self.texts)
        self.assertEqual(out["shuba"][0], "agree_inferred")
        self.assertEqual(out["qalun"][0], "agree")
        self.assertEqual(out["ishaq"][0], "maybe")  # never counted as agreement

    def test_planted_books_lose_a_rawi(self):
        """The books give Shuʿbah the rest's word (the 5:2:29 case): he differs, joined to the rest; the
        other two of his group still agree."""
        texts = dict(self.texts, shuba=[FATH])
        out = self.judge(self.c, texts)
        self.assertEqual(out["shuba"][0], "differ")
        self.assertIn("hafs", out["shuba"][2])
        self.assertEqual(out["hisham"][0], "agree_inferred")

    def test_planted_whole_group_joined(self):
        """The books give the whole described group the rest's text: every one of them differs."""
        texts = dict(self.texts, hisham=[FATH], ibn_dhakwan=[FATH], shuba=[FATH])
        out = self.judge(self.c, texts)
        self.assertEqual({out[r][0] for r in ("hisham", "ibn_dhakwan", "shuba")}, {"differ"})
        self.assertEqual(out["qalun"][0], "agree")

    def test_aspect(self):
        """A stated word one member doesn't have, while he has no other group's text either: the bracket
        differs on another point (يحسب's sīn), not on the footnote's."""
        c = claim((["qalun", "hafs"], "تَحۡسَبَنَّ", []), (["hisham"], "يَحۡسَبَنَّ", []))
        out = self.judge(c, {"qalun": ["تَحۡسِبَنَّ"], "hafs": ["تَحۡسَبَنَّ"], "hisham": ["يَحۡسَبَنَّ"]})
        self.assertEqual(out["qalun"][0], "aspect")
        out = self.judge(c, {"qalun": ["يَحۡسَبَنَّ"], "hafs": ["تَحۡسَبَنَّ"], "hisham": ["يَحۡسَبَنَّ"]})
        self.assertEqual(out["qalun"][0], "differ")  # planted: the other group's word

    def test_options_apart(self):
        """The text joins him to another group, one book's options don't: the text can't show it."""
        from checks.futuh.footnote_pilot import options_apart
        opts = [[{"qalun", "duri_abuamr"}, {"bazzi", "hafs", "warsh"}]]
        self.assertTrue(options_apart(opts, "qalun", {"bazzi", "hafs", "warsh"}))
        self.assertFalse(options_apart(opts, "qalun", {"duri_abuamr"}))
        # a book that doesn't name most of the others says nothing
        self.assertFalse(options_apart([[{"ibn_wardan"}, {"rawh"}]], "ibn_wardan", {"bazzi", "hafs", "rawh"}))


@needs.futuh
class Acceptance(unittest.TestCase):
    """Shuʿbah's شنآن (5:2:29, 5:8:11): al-Futūḥ's footnote (v1 p536) and its row (v1 p545) sukūn. The books'
    table had fatḥ until 2026-12-01 (al-Wāfī p. 250's statement placed nowhere by farsh_books' alif filter); it
    now has wafi 250's sukūn, and the pilot agrees. The planted twin is the table as it was."""

    @classmethod
    def setUpClass(cls):
        from checks.futuh import footnote_pilot as P
        cls.P = P
        cls.books = P.book_texts([5])

    def kinds(self, books):
        res = self.P.run([5], books=books)
        return {(p["slot"], p["rawi"]): p["kind"] for p in res["pairs"]}

    def test_agrees(self):
        k = self.kinds(self.books)
        for slot in ("5:2:29", "5:8:11"):
            for r in ("shuba", "hisham", "ibn_dhakwan"):
                self.assertIn(k[(slot, r)], ("agree", "agree_inferred"), (slot, r))
        self.assertIn(k[("5:2:29", "ibn_wardan")], ("agree", "agree_inferred"))

    def test_planted_books_as_they_were(self):
        """With the books' text for Shuʿbah, Hishām and Ibn Dhakwān planted as fatḥ (the lost statement), it differs."""
        books = copy.deepcopy(self.books)
        for slot in ("5:2:29", "5:8:11"):
            for r in ("shuba", "hisham", "ibn_dhakwan"):
                books[slot]["texts"][r] = [FATH]
        k = self.kinds(books)
        for slot in ("5:2:29", "5:8:11"):
            self.assertEqual(k[(slot, "shuba")], "differ", slot)


if __name__ == "__main__":
    unittest.main()
