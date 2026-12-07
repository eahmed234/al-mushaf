"""Where a yāʾ al-iḍāfah is read (each test fails on 71b6ffe).

Fussilat (usul_problems ya_idafa_fussilat_rabbi_on_ila): the yāʾ al-iḍāfah of Fuṣṣilat 50 (idah 162, wafi 356) is read at
41:50:19, not at 41:50:18.
Lalli (ya_idafa_lalli_wrong_places): the لعلي row of ya_idafa (wafi 187: six places) is placed at its six places only, not
at the 21 other words the anchor's skeleton folding gave it."""
import unittest

from mushaf_data import usul_tables
from mushaf_data.api import Mushaf


M = None


def m() -> Mushaf:
    global M
    if M is None:
        M = Mushaf()
    return M


def word(rawi, slot, choice=None, stop=None):
    su, ay = slot.split(":")[:2]
    return next(w for w in m().read(rawi, f"{su}:{ay}", choice=choice, stop=stop) if w.slot == slot)


YA_FATHA = "\u064a\u064e"  # the yāʾ opened
SIX = {"12:46:17", "20:10:10", "23:100:1", "28:29:18", "28:38:19", "40:36:7"}


class Fussilat(unittest.TestCase):
    def test_opened_on_rabbi(self):
        for r in ("qalun", "warsh", "duri_abuamr", "susi", "ibn_wardan", "ibn_jammaz"):
            self.assertTrue(word(r, "41:50:19").text.endswith(YA_FATHA), r)
            self.assertFalse([x for x in word(r, "41:50:18").rules if x.table == "ya_idafa"], r)

    def test_sukun_readers_keep_the_yaa(self):
        for r in ("hafs", "shuba", "bazzi"):
            self.assertFalse(word(r, "41:50:19").text.endswith(YA_FATHA), r)


class Lalli(unittest.TestCase):
    def test_the_entry_has_the_six_places(self):
        e = next(x for x in usul_tables.tables()["ya_idafa"]["listed"] if (x.get("words") or [""])[0] == "لعلي")
        self.assertEqual(set(e["places"]), SIX)

    def test_no_yaa_rule_on_other_words(self):
        m = Mushaf()
        for rawi, slot in (("hisham", "2:255:49"), ("qalun", "16:60:9"), ("ibn_dhakwan", "16:60:9")):
            su, ay = slot.split(":")[:2]
            w = next(w for w in m.read(rawi, f"{su}:{ay}") if w.slot == slot)
            self.assertFalse([r for r in w.rules if r.table == "ya_idafa"], (rawi, slot))


class MaiyaShuara(unittest.TestCase):
    """al-Shuʿarāʾ's two مَعِيَ (usul_problems ya_idafa_maiya_shuara_misplaced; wafi 192): 26:62 is Ḥafṣ's alone, 26:118 Warsh's
    and Ḥafṣ's. The uṣūl pass of 2026-12-07; fails on 419c3f0."""

    def test_the_two_places(self):
        self.assertTrue(word("hafs", "26:62:4").text.endswith(YA_FATHA))
        self.assertFalse(word("warsh", "26:62:4").text.endswith(YA_FATHA))
        self.assertTrue(word("warsh", "26:118:7").text.endswith(YA_FATHA))
        self.assertFalse(word("qalun", "26:118:7").text.endswith(YA_FATHA))


class YaIbadi(unittest.TestCase):
    """يَٰعِبَادِ لَا خَوۡفٌ 43:68 (usul_problems ya_idafa_ya_ibadi_no_letter; wafi 192, idah 164-169): the muṣḥaf has no yāʾ, so a
    rāwī who keeps it, opened or sākin, gets the letter. Fails on 419c3f0."""

    def test_the_letter(self):
        self.assertTrue(word("shuba", "43:68:1").text.endswith(YA_FATHA))
        for r in ("qalun", "susi", "ibn_wardan"):
            t = word(r, "43:68:1").text
            self.assertTrue(t.endswith("\u064a") and not t.endswith(YA_FATHA), (r, t))
        for r in ("hafs", "bazzi", "rawh"):
            self.assertTrue(word(r, "43:68:1").text.endswith("\u062f\u0650"), r)


if __name__ == "__main__":
    unittest.main()
