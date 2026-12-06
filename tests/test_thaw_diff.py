"""tools/thaw_diff.py: a thaw's changes are labelled by what changed, and any change outside the tables and slots the thaw
names is `other` (exit 1). Small hand-made snapshots, no engine."""
import contextlib
import gzip
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import thaw_diff  # noqa: E402


def rule(cat, wajh, case="c"):
    return [cat, cat, case, wajh, [wajh], []]


BEFORE = {"warsh": {"1:1:1": {"text": "a", "rules": []},
                    "1:1:2": {"text": "b", "rules": [rule("munfasil", "ishba")]},
                    "1:1:3": {"text": "c", "rules": [rule("idgham_kabir", "izhar", "mithlayn")]},
                    "1:1:4": {"text": "d", "rules": []},
                    "1:1:5": {"text": "e", "rules": [rule("madd_arid", "qasr")]}}}


class ThawDiff(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.dir)

    def snaps(self, after):
        for name, d in (("before", BEFORE), ("after", after)):
            with gzip.open(self.dir / f"{name}.json.gz", "wt") as f:
                json.dump(d, f, ensure_ascii=False)
        return str(self.dir / "before.json.gz"), str(self.dir / "after.json.gz")

    def run_diff(self, after, tables=(), slots=()):
        b, a = self.snaps(after)
        out = self.dir / "diff.md"
        with contextlib.redirect_stdout(io.StringIO()):
            code = thaw_diff.diff(b, a, list(tables), set(slots), str(out))
        return code, out.read_text(encoding="utf-8")

    def thawed(self):
        a = json.loads(json.dumps(BEFORE))
        w = a["warsh"]
        w["1:1:1"] = {"text": "a2", "rules": [rule("imala_listed", "taqlil")]}       # a listed entry now read
        w["1:1:2"]["rules"] = []                                                     # the munfaṣil dropped
        w["1:1:3"]["rules"] = [rule("idgham_kabir", "izhar", "mutaqaribayn")]        # the case relabelled
        w["1:1:4"]["text"] = "d2"                                                    # a text-only fix at a named slot
        return a

    def test_labels(self):
        code, text = self.run_diff(self.thawed())
        self.assertEqual(code, 0)                                   # no tables named: report only
        self.assertIn("| imala_listed added (taqlil); text changed | 1 | warsh 1 |", text)
        self.assertIn("| munfasil removed (ishba); text same | 1 | warsh 1 |", text)
        self.assertIn("| idgham_kabir case; text same | 1 | warsh 1 |", text)
        self.assertIn("| text changed | 1 | warsh 1 |", text)
        self.assertIn("changed: 4", text)
        self.assertNotIn("other:", text)

    def test_the_thaw_accounts_for_every_change(self):
        code, text = self.run_diff(self.thawed(), ["imala_*", "munfasil", "idgham_kabir"], ["1:1:4"])
        self.assertEqual(code, 0)
        self.assertIn("other: 0", text)

    def test_a_change_outside_the_thaw_is_caught(self):
        a = self.thawed()
        a["warsh"]["1:1:5"]["rules"] = [rule("madd_arid", "tul")]  # the planted error: a table the thaw does not name
        code, text = self.run_diff(a, ["imala_*", "munfasil", "idgham_kabir"], ["1:1:4"])
        self.assertEqual(code, 1)
        self.assertIn("other: 1", text)
        self.assertIn("- warsh 1:1:5:", text)

    def test_a_text_change_needs_its_slot(self):
        code, text = self.run_diff(self.thawed(), ["imala_*", "munfasil", "idgham_kabir"])  # 1:1:4 not named
        self.assertEqual(code, 1)
        self.assertIn("- warsh 1:1:4:", text)

    def test_a_lost_slot_is_caught(self):
        a = self.thawed()
        del a["warsh"]["1:1:5"]
        code, text = self.run_diff(a, ["*"], ["1:1:4"])               # even with every table allowed
        self.assertEqual(code, 1)
        self.assertIn("| slot removed | 1 | warsh 1 |", text)


if __name__ == "__main__":
    unittest.main()
