"""data/farsh_books is built, never edited by hand: each built sūrah's file is what `combine` makes from today's rows
and fixes (`python3 -m pipeline.farsh_books stale`; a batch checks the other built sūrahs too). A remark on a place
goes in `farsh_fixes.NOTES`, which the builder writes above the entry.

Found 2026-12-05: sūrah 5 had drifted. A rebuild gave wafi 224's row on الأكل the verb أَكَلَ at 5:3:17; the page's
examples are the noun (wafi 224), as idah 209-210 say for theirs.
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from mushaf_core.paths import DATA
from pipeline import farsh_books as fb
from pipeline import farsh_fixes
from tests import needs


def ukul_row():
    return next(r for r in fb.rows("wafi", [224]) if fb._key(str(r["words"])) == "لكل")


@needs.sources
@needs.rows
class Rebuild(unittest.TestCase):
    def test_a_built_surah_is_as_combine_makes_it(self):
        self.assertEqual(fb.stale([13]), [])

    def test_planted_hand_edit_is_caught(self):
        d = Path(tempfile.mkdtemp())
        try:
            (d / "farsh_books").mkdir()
            f = d / "farsh_books" / "013.yaml"
            shutil.copy(DATA / "farsh_books" / "013.yaml", f)
            f.write_text(f.read_text(encoding="utf-8").replace("cite: wafi", "cite:  wafi", 1), encoding="utf-8")
            self.assertEqual(fb.stale([13], data=d), [13])
        finally:
            shutil.rmtree(d)

    def test_wafi_224_takes_the_noun_not_the_verb(self):
        self.assertIn("13:4:21", fb.anchor(ukul_row(), 13))       # ٱلۡأُكُلِ
        self.assertNotIn("5:3:17", fb.anchor(ukul_row(), 5))      # أَكَلَ

    def test_planted_without_its_form_the_verb_comes_back(self):
        key = ("wafi", 224, "لكل")
        form = farsh_fixes.FORMS.pop(key)
        try:
            self.assertIn("5:3:17", fb.anchor(ukul_row(), 5))
        finally:
            farsh_fixes.FORMS[key] = form


class Notes(unittest.TestCase):
    def test_a_note_is_written_above_its_place(self):
        places = [{"place": ["4:34:20"], "options": []}, {"place": ["4:34:21"], "options": []}]
        lines = fb.text(4, places).splitlines()
        i = lines.index("- place: ['4:34:21']")
        self.assertTrue(lines[i - 1].startswith("# ") and "p232.json" in lines[i - 1])
        self.assertEqual(sum(x.startswith("# ") for x in lines), 1 + len(farsh_fixes.NOTES["4:34:21"]))  # header + note


if __name__ == "__main__":
    unittest.main()
