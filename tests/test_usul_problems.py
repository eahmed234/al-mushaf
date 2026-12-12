"""pipeline.usul_problems: data/usul_problems.yaml is well formed, and the validator names what is not."""
import unittest

from pipeline import usul_problems as up

PROB = {"id": "p1", "status": "open", "category": "imala", "slots": ["12:1:1"], "ruwat": ["warsh"], "engine": "e", "page": "p",
        "cite": ["wafi 1"], "found": "test"}
FIXED = {**PROB, "id": "p2", "status": "fixed", "commit": "abc"}


class ProblemsFile(unittest.TestCase):
    def test_the_file_is_well_formed(self):
        es = up.load()
        self.assertTrue(es)
        self.assertEqual(up.validate(es), [])

    def test_a_good_entry_has_no_problem(self):
        self.assertEqual(up.validate([PROB, FIXED]), [])

    def test_validate_catches(self):
        bad = [{**PROB, "status": "maybe"}, {**PROB, "id": "x", "ruwat": ["nobody"]}, {**PROB, "id": "y", "slots": ["999:1:1"]},
               {**FIXED, "id": "z", "commit": None}, {**PROB, "id": "w", "cite": ["memory"]}, {**PROB, "id": "v", "page": ""}]
        out = " | ".join(up.validate(bad))
        for s in ("not one of", "unknown rāwī", "not a word of the spine", "fixed without `commit`", "names no page", "no `page`"):
            self.assertIn(s, out)


if __name__ == "__main__":
    unittest.main()
