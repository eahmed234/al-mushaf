"""pipeline.usul_problems: data/usul_problems.yaml is well formed, and the validator names what is not."""
import unittest

from pipeline import usul_problems as up

PROB = {"id": "p1", "status": "open", "category": "imala", "slots": ["12:1:1"], "ruwat": ["warsh"], "engine": "e", "page": "p",
        "cite": ["wafi 1"], "found": "test"}
FIXED = {**PROB, "id": "p2", "status": "fixed", "commit": "abc"}


class ProblemsFile(unittest.TestCase):
    def test_the_file_is_well_formed(self):
        es = up.load()
        self.assertGreaterEqual(len(es), 54)   # pinned 2026-12-14; may only change with a reason in the commit (a fixed entry stays, marked fixed)
        self.assertEqual(up.validate(es), [])
        self.assertEqual(up.validate([]), [])   # (an empty file has nothing to name: the count above is what guards it)

    def test_a_good_entry_has_no_problem(self):
        self.assertEqual(up.validate([PROB, FIXED]), [])

    def test_validate_catches(self):
        """Each broken entry is named, by its own id, with its own problem (and no other entry is)."""
        bad = {"x": ({**PROB, "id": "x", "status": "maybe"}, "x: status 'maybe' is not one of open, ruled, fixed"),
               "y": ({**PROB, "id": "y", "ruwat": ["nobody"]}, "y: unknown rāwī 'nobody'"),
               "w": ({**PROB, "id": "w", "slots": ["999:1:1"]}, "w: slot 999:1:1 is not a word of the spine"),
               "z": ({**FIXED, "id": "z", "commit": None}, "z: fixed without `commit`"),
               "v": ({**PROB, "id": "v", "cite": ["memory"]}, "v: cite 'memory' names no page or source"),
               "u": ({**PROB, "id": "u", "page": ""}, "u: no `page`"),
               "t": ({**PROB, "id": "t", "status": "ruled"}, "t: ruled without `ruling`"),
               "r": ({**PROB, "id": "r", "cite": []}, "r: `cite` must be a non-empty list")}
        for k, (entry, want) in bad.items():
            got = up.validate([entry])
            self.assertEqual(got, [want], k)
        self.assertEqual(up.validate([PROB, {**PROB}]), ["p1: id used twice"])
        # all of them together: one message per broken entry, none for the good one
        out = up.validate([PROB] + [e for e, _ in bad.values()])
        self.assertEqual({m.split(":")[0] for m in out}, set(bad))


if __name__ == "__main__":
    unittest.main()
