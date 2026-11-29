"""The written farsh text against al-Futūḥ's rows (checks.futuh.farsh_text): the independent check
for the twelve ruwāt KFGQPC has no text for. Needs ../mushaf and the written cases in
pipeline/out/farsh_text (the private al-mushaf-extractions repo)."""
import copy
import unittest

from mushaf_data.paths import ROOT

from . import needs

WRITTEN = (ROOT / "pipeline/work/farsh_text/keys.json").exists() and (ROOT / "pipeline/out/farsh_text").exists()


@needs.futuh
@unittest.skipUnless(WRITTEN, "the written farsh text (pipeline/out/farsh_text) isn't here")
class FarshText(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from checks.futuh import farsh_text
        from pipeline.farsh_text import entries
        cls.ft = farsh_text
        cls.entries = {1: entries()[1]}
        cls.res = farsh_text.check((1,), cls.entries)

    def kinds(self, res, slot):
        return {r["rawi"]: r["kind"] for r in res if r["slot"] == slot}

    def test_malik_all_twenty(self):
        """مالك / ملك (1:4:1): al-Futūḥ prints every rāwī, each with his written text."""
        k = self.kinds(self.res, "1:4:1")
        self.assertEqual(len(k), 20)
        self.assertEqual(set(k.values()), {"agree"})

    def test_planted_error_is_caught(self):
        """Isḥāq moved to the other text at 1:4:1: the check says he differs, and nobody else."""
        e = copy.deepcopy(self.entries)
        groups = e[1]["1:4:1"]["groups"]
        src = next(g for g in groups if "ishaq" in g["readers"])
        dst = next(g for g in groups if g is not src and g.get("text"))
        src["readers"].remove("ishaq")
        dst["readers"].append("ishaq")
        k = self.kinds(self.ft.check((1,), e), "1:4:1")
        self.assertEqual(k["ishaq"], "differ")
        self.assertEqual({r for r, v in k.items() if v != "agree"}, {"ishaq"})

    def test_judge(self):
        j = self.ft.judge
        self.assertEqual(j([], {("x", False)}), "no_text")
        self.assertEqual(j(["مَٰلِكِ"], set()), "no_row")
        self.assertEqual(j(["مَٰلِكِ"], {("مَٰلِكِ", False)}), "agree")
        self.assertEqual(j(["مَٰلِكِ"], {("مَلِكِ", False)}), "differ")
        self.assertEqual(j(["مَٰلِكِ"], {("مَٰلِكِ", False), ("مَلِكِ", False)}), "extra")
        self.assertEqual(j(["مَٰلِكِ", "مَلِكِ"], {("مَلِكِ", False)}), "khulf_unseen")

    def test_judge_inferred(self):
        """No row surely names him: the rows that may name him decide only when they all agree."""
        j, a, b = self.ft.judge, ("مَٰلِكِ", False), ("مَلِكِ", False)
        self.assertEqual(j(["مَٰلِكِ"], set(), {"r1": {a}, "r2": {a}}), "agree_inferred")
        self.assertEqual(j(["مَٰلِكِ"], set(), {"r1": {b}, "r2": {b}}), "differ_inferred")
        self.assertEqual(j(["مَٰلِكِ"], set(), {"r1": {a}, "r2": {b}}), "no_row")
        self.assertEqual(j(["مَٰلِكِ"], {b}, {"r1": {a}}), "differ")  # a sure row wins

    def test_unread_name_blocks_inference(self):
        """2:184 "قالون واندرج أبو عمر وأبو جعفر" misspells Abū ʿAmr. The extractor used to stop there
        and read the row as Qālūn's alone; it now reads the typo (readers.yaml), so فهو 2:184:23 is
        surely theirs. A head with a word it still can't read (planted: أبوعمر) makes the row's
        words blind: that row may hold anyone."""
        from pipeline.farsh_text import entries
        res = self.ft.check((2,), {2: {"2:184:23": entries()[2]["2:184:23"]}})
        k = self.kinds(res, "2:184:23")
        self.assertEqual((k["duri_abuamr"], k["ibn_wardan"]), ("agree", "agree"))
        unread = self.ft._unread()
        self.assertFalse(unread("قالون واندرج أبو عمر وأبو جعفر: بالقصر."))
        self.assertTrue(unread("قالون واندرج أبوعمر وأبو جعفر: بالقصر."))


@needs.futuh
@unittest.skipUnless(WRITTEN, "the written farsh text (pipeline/out/farsh_text) isn't here")
class JamiiRows(unittest.TestCase):
    """A "الجميع عدا من سيأتي" row surely holds only the ruwāt no other row of its box may name
    (2026-11-28). At 6:57 (vol. 2 p. 90) "أبو عمرو واندرج من اندرج: يقض" may hold anyone, so Ibn ʿĀmir
    (يقض, wafi 258) is not surely in the الجميع row's يقص: no longer a difference."""

    def test_al_anam_57(self):
        from checks.futuh import farsh_text
        from pipeline.farsh_text import entries
        e = {6: {k: v for k, v in entries()[6].items() if k == "6:57:18"}}
        k = {r["rawi"]: r["kind"] for r in farsh_text.check((6,), e)}
        self.assertNotIn(k["hisham"], ("differ", "agree"))
        self.assertEqual(k["susi"], "agree")          # named in his own row
        self.assertNotIn(k["qalun"], ("differ", "agree"))  # the اندرج row may hold him too: no sure row
