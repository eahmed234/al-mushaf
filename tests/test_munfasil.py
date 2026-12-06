"""Where a madd before a hamzah counts as munfaṣil.

YaTanbih: the yāʾ and hāʾ of tanbīh are munfaṣil only (wafi 73, budur 28, 65); هَٰٓؤُلَآءِ keeps the muttaṣil of its last
alif (usul_problems ya_tanbih_muttasil, the thaw of 2026-12-04).
OpenedYaIdafa: no munfaṣil on a yāʾ al-iḍāfah the rāwī opens (wafi 74, 185; usul_problems munfasil_on_opened_ya_idafa,
the third thaw of 2026-12-05, fails on 27360a5)."""
import unittest

from mushaf_data import usul
from mushaf_data.api import Mushaf
from mushaf_data.spine import words


M = None


def m() -> Mushaf:
    global M
    if M is None:
        M = Mushaf()
    return M


def word(rawi, slot, choice=None, stop=None):
    su, ay = slot.split(":")[:2]
    return next(w for w in m().read(rawi, f"{su}:{ay}", choice=choice, stop=stop) if w.slot == slot)


def rule(w, cat):
    return next((r for r in w.rules if r.cat == cat), None)


def cats(w):
    return {r.cat: r.chosen for r in w.rules}


def occs(pairs):
    return {(o.cat, o.word) for o in usul._detect(pairs)}


class YaTanbih(unittest.TestCase):
    def test_munfasil_only(self):
        for w_ in ("يَٰٓأَيُّهَا", "يَٰٓأَبَتِ", "هَٰٓأَنتُمۡ", "وَيَٰٓأَيُّهَا"):
            o = {c for c, _ in occs([("x:1:1", w_), ("x:1:2", "ٱلنَّاسُ")])}
            self.assertIn("munfasil", o, w_)
            self.assertNotIn("muttasil", o, w_)
        o = [c for c, _ in occs([("x:1:1", words()["2:31:12"]), ("x:1:2", "قَوۡمُنَا")]) if c == "muttasil"]
        self.assertEqual(o, ["muttasil"])                                         # the alif of أولاء (budur 28)
        self.assertIn("muttasil", {c for c, _ in occs([("x:1:1", "\u062c\u064e\u0627\u0653\u0621\u064e")])})  # جَآءَ: a plain muttaṣil

    def test_text_unchanged(self):
        for rawi in ("qalun", "warsh", "khalaf_an_hamzah", "hafs"):
            w = word(rawi, "12:4:5", stop=False)
            self.assertIn("munfasil", cats(w))
            self.assertNotIn("muttasil", cats(w))


class OpenedYaIdafa(unittest.TestCase):
    def test_opened_ya_has_no_munfasil(self):
        w = word("qalun", "6:161:4")
        self.assertNotIn("\u0653", w.text)  # opened: رَبِّيَ, no maddah
        self.assertIsNone(rule(w, "munfasil"))
        self.assertNotIn("munfasil", m().choices("qalun", "6:161"))
        self.assertIsNotNone(rule(word("hafs", "6:161:4"), "munfasil"))  # Ḥafṣ's sākin yāʾ keeps it

    def test_khulf_follows_the_choice(self):
        key = "ya_idafa_kasr@41:50:19"
        self.assertIsNone(rule(word("qalun", "41:50:19"), "munfasil"))
        self.assertIsNotNone(rule(word("qalun", "41:50:19", {key: "sukun"}), "munfasil"))


if __name__ == "__main__":
    unittest.main()
