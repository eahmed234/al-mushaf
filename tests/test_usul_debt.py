"""checks.usul_debt: the uṣūl-only split and its grouping (usul debt, 2026-12-02)."""
import unittest
from unittest import mock

from checks import usul_debt as ud


class Split(unittest.TestCase):
    def test_usul_only(self):
        # Warsh's wāw for the hamzah (wafi 99): uṣūl only
        self.assertTrue(ud.usul_only("مُوَ۬ذِّنٌ", "مُؤَذِّنٌ"))
        # a vowel against another vowel on the same letters is farsh (وَأَنَّكَ / وَإِنَّكَ 20:119), not uṣūl
        self.assertFalse(ud.usul_only("وَإِنَّكَ", "وَأَنَّكَ"))
        # a shaddah more is farsh (تُفۡتَحُ / تُفَتَّحُ: strict_same's own example)
        self.assertFalse(ud.usul_only("تُفَتَّحُ", "تُفۡتَحُ"))

    def test_group_key_abstracts_consonants(self):
        a = {"kinds": ["imala"], "seg": ud.segments("يَخۡشَىٰ", "يَخۡشۭيٰ")}
        b = {"kinds": ["imala"], "seg": ud.segments("ٱلۡهُدَىٰ", "اَ۬لۡهُدۭيٰ")}
        self.assertEqual(ud.group_key(a), ud.group_key(b))

    def test_farsh_seen(self):
        self.assertEqual(ud.farsh_seen("12:82:1", "وَسۡـَٔلِ"), "wafi 245")
        self.assertEqual(ud.farsh_seen("26:75:2", "أَفَرَءَيۡتُم"), "wafi 257")
        self.assertEqual(ud.farsh_seen("40:26:14", "أَن"), "wafi 354")
        self.assertIsNone(ud.farsh_seen("2:2:1", "ذَٰلِكَ"))


class SplitFarsh(unittest.TestCase):
    """A letter-changing difference at a word of a built sūrah with no farsh place is apart from the farsh-like ones."""

    def test_letter_no_farsh(self):
        base = {"explained": None, "farsh_row": None, "farsh_page": None, "farsh_read": None}
        rows = [{**base, "rawi": "warsh", "slot": "12:13:10", "surah": 12, "usul_only": False},   # built, no farsh place
                {**base, "rawi": "warsh", "slot": "12:19:8", "surah": 12, "usul_only": False},    # built, a farsh place
                {**base, "rawi": "warsh", "slot": "40:1:1", "surah": 40, "usul_only": False}]     # not built
        with mock.patch.object(ud, "built", lambda: {12}), mock.patch.object(ud, "farsh_slots", lambda: frozenset({"12:19:8"})):
            sp = ud.split(rows)
        self.assertEqual([r["slot"] for r in sp["letter_no_farsh"]], ["12:13:10"])
        self.assertEqual([r["slot"] for r in sp["farsh_like"]], ["12:19:8", "40:1:1"])


def open_rows(rows):
    """The uṣūl-only rows that nothing explains: not in data/kfgqpc_explained.yaml, no farsh row of the books, not seen on a
    farsh page."""
    return [r for r in rows if not r["explained"] and r["usul_only"] and not ud.farsh_cite(r["rawi"], r["slot"], r["hafs"])
            and not (ud.farsh_seen(r["slot"], r["hafs"]) or ud.farsh_page(r["slot"], r["hafs"]))]


class Run(unittest.TestCase):
    def test_taha_ruus_closed(self):
        """Ṭāhā's ruʾūs al-āy for al-Dūrī (wafi 149): no uṣūl-only word left open. Every word of the sūrah is checked and
        agrees with KFGQPC, so there are no rows to be open at all (a row appearing here is a difference to read)."""
        from checks import api
        from mushaf_core.spine import words
        rows = ud.run([20], ["duri_abuamr"], 1)
        got = api.check_rows("duri_abuamr", 20, api._M)
        self.assertEqual(got["agree"], sum(k.startswith("20:") for k in words()))   # (all of the sūrah's words were compared)
        self.assertEqual(got["agree"], 1335)   # pinned 2026-12-14 (the spine's words of sūrah 20); may only change with a reason
        self.assertEqual(rows, [])
        self.assertEqual(open_rows(rows), [])

    def test_planted_open_row_is_found(self):
        """A broken input: an uṣūl-only difference with no explanation, no farsh row and no farsh page is open; the same row
        explained is not; a row that is not uṣūl-only is not."""
        base = {"rawi": "duri_abuamr", "slot": "20:1:1", "hafs": "x", "explained": None, "usul_only": True}
        with mock.patch.object(ud, "farsh_cite", lambda *a: None), mock.patch.object(ud, "farsh_seen", lambda *a: None), \
                mock.patch.object(ud, "farsh_page", lambda *a: None):
            self.assertEqual(open_rows([base]), [base])
            self.assertEqual(open_rows([{**base, "explained": "some_group"}]), [])
            self.assertEqual(open_rows([{**base, "usul_only": False}]), [])
        with mock.patch.object(ud, "farsh_cite", lambda *a: "wafi 149"), mock.patch.object(ud, "farsh_seen", lambda *a: None), \
                mock.patch.object(ud, "farsh_page", lambda *a: None):
            self.assertEqual(open_rows([base]), [])   # (a farsh row of the books reaches it)


if __name__ == "__main__":
    unittest.main()
