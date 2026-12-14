"""Findings that are open: each test states what a ruling or a page says and fails on the engine or data today, so it is
an expected failure, listed by name on every run of tools/test.py. When one is fixed the run fails on the unexpected
success: move the test to the module it belongs to. Nothing here is frozen. Others marked in place:
tests/test_api_choices.py (Warsh's third wajh at 2:31:12, 24:33:32), tests/test_data.py (case statements that do not name
the twenty), and the three left by the engine switch (tests/test_api.py, tests/test_engine_gaps.py, tests/test_page.py)."""
import unittest

from .test_rulings import feature_names, options, spine


@spine
class Rulings(unittest.TestCase):

    @unittest.expectedFailure   # the engine offers no farsh choice at 2:128:10 for al-Dūrī; data/farsh_books/002.yaml gives him ikhtilās alone
    def test_duri_arina_iskan_first(self):
        """al-Dūrī's word at 2:128:10 stays iskān first (docs/decisions.md, 2026-12-01, with 2:54:9 and its sisters; the
        pages the ruling cites, wafi 202-203, do not name this word: needs a ruling)."""
        keys = options("duri_abuamr", "2:128", "farsh:2:128:10")
        self.assertEqual(feature_names(keys), [None, "ikhtilas"])


if __name__ == "__main__":
    unittest.main()
