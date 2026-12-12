"""The farsh table (data/farsh_books) against KFGQPC where KFGQPC can show it. Numbers are al-Baqarah's as the books'
table has them; a drop is a regression."""
import unittest
from unittest import mock

from . import needs


@needs.sources
class AgainstKFGQPC(unittest.TestCase):
    def test_al_baqarah(self):
        """No place the table has that KFGQPC does not show differing; the places KFGQPC shows and the table leaves to the uṣūl
        (19 pairs, 6 words) are counted, not read."""
        from checks import farsh
        r = farsh.check(2)
        self.assertGreaterEqual(len(r["both"]), 397)
        self.assertEqual(r["table_only"], [])
        self.assertEqual(len({w for w, _ in r["kfgqpc_only"]}), 6)

    def test_al_fatiha(self):
        from checks import farsh
        r = farsh.check(1)
        self.assertEqual((len(r["both"]), r["kfgqpc_only"], r["table_only"]), (8, [], []))

    def test_recurring_farsh_reaches_later_places(self):
        """وهو at 2:85:19 is covered by the entry at 2:29:16 (wafi 201: وها هو بعد الواو والفا ولامها)."""
        from checks import farsh
        self.assertIn("qalun", farsh.table(2).get("2:85:19", set()))

    def test_planted_new_disagreement_is_unexplained(self):
        from checks import farsh
        real = farsh.table

        def plus_one(surah):
            t = real(surah)
            t["2:2:1"] = t.get("2:2:1", set()) | {"warsh"}  # ذَٰلِكَ: no farsh
            return t
        with mock.patch.object(farsh, "table", plus_one):
            r = farsh.check(2, 5)
        self.assertIn(("2:2:1", "warsh"), r["table_only"])

    def test_planted_missing_entry_is_caught(self):
        from checks import farsh
        real = farsh.table

        def without_yukadhdhibun(surah):
            t = real(surah)
            t.pop("2:10:12", None)  # يكذبون: the Kūfiyyūn's reading
            return t
        base = len(farsh.check(2, 25)["both"])
        with mock.patch.object(farsh, "table", without_yukadhdhibun):
            r = farsh.check(2, 25)
        self.assertLess(len(r["both"]), base)



if __name__ == "__main__":
    unittest.main()
