"""Where a madd before a hamzah counts as munfaṣil.

YaTanbih: the yāʾ and hāʾ of tanbīh are munfaṣil only (wafi 73, budur 28, 65); هَٰٓؤُلَآءِ keeps the muttaṣil of its last
alif (usul_problems ya_tanbih_muttasil, the thaw of 2026-12-04).
OpenedYaIdafa: no munfaṣil on a yāʾ al-iḍāfah the rāwī opens (wafi 74, 185; usul_problems munfasil_on_opened_ya_idafa,
the third thaw of 2026-12-05, fails on 27360a5)."""
import unittest

from mushaf_model.api import Mushaf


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


class YaTanbih(unittest.TestCase):
    def test_text_unchanged(self):
        from mushaf_core.spine import words

        from .shared import same_as_kfgqpc
        for rawi in ("qalun", "warsh", "khalaf_an_hamzah", "hafs"):
            w = word(rawi, "12:4:5", stop=False)
            self.assertIn("munfasil", cats(w))
            self.assertNotIn("muttasil", cats(w))
            if rawi == "khalaf_an_hamzah":   # (no KFGQPC print: his munfaṣil keeps Ḥafṣ's maddah, the text is Ḥafṣ's)
                self.assertEqual(w.text, words()["12:4:5"])
            else:                            # KFGQPC's word (Qālūn's qaṣr drops the maddah)
                self.assertTrue(same_as_kfgqpc(w.text, rawi, "12:4:5"), (rawi, w.text))

    def test_munfasil_only(self):
        """The old unit test's words at real places: يَٰٓأَيُّهَا 2:21:1, يَٰٓأَبَتِ 12:4:5, هَٰٓأَنتُمۡ 3:66:1 carry the munfaṣil and no
        muttaṣil; هَٰٓؤُلَآءِ 2:31:12 both (the alif of أولاء, budur 28); جَآءَ a plain muttaṣil (6:160:2)."""
        for s in ("2:21:1", "12:4:5", "3:66:1"):
            c = cats(word("hafs", s, stop=False))
            self.assertIn("munfasil", c, s)
            self.assertNotIn("muttasil", c, s)
        c = [r.cat for r in word("hafs", "2:31:12", stop=False).rules]
        self.assertEqual(c.count("muttasil"), 1)
        self.assertIn("munfasil", c)
        self.assertIn("muttasil", cats(word("hafs", "6:160:2", stop=False)))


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
