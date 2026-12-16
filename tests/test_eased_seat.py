"""An eased second hamzah is written on a letter only where the rasm has one (docs/decisions.md, 2026-12-16): أَءِذَا and أَءُنزِلَ with
a standing dot (the prints: al-Makkī p160, p249, p382; Nāfiʿ p453, p529), أَئِنَّكُمۡ and أَؤُنَبِّئُكُم on their own yāʾ and wāw (p130, p51), a
maftūḥah on an alif (Abū Jaʿfar's 36:19, p441). The expected spellings are the prints', not the model's."""
import unittest

from mushaf_model import sources
from mushaf_model.text import TASHIL

from . import needs

TATWEEL, YA, WAW, ALIF = "ـ", "ي", "و", "ا"
SEATS = {YA: "ئيى", WAW: "ؤو"}   # the seat → the Ḥafṣ letters that are that letter of the rasm
PRINTED = {("bazzi", "7:81:1"): TATWEEL, ("bazzi", "13:5:5"): TATWEEL, ("bazzi", "13:5:8"): TATWEEL,
           ("bazzi", "27:60:21"): TATWEEL, ("bazzi", "37:52:2"): TATWEEL, ("warsh", "38:8:1"): TATWEEL,
           ("qalun", "38:8:1"): TATWEEL, ("ibn_wardan", "38:8:1"): TATWEEL, ("warsh", "54:25:1"): TATWEEL,
           ("warsh", "6:19:19"): YA, ("qalun", "28:5:10"): YA, ("warsh", "3:15:2"): WAW, ("bazzi", "3:15:2"): WAW,
           ("ibn_wardan", "36:19:4"): ALIF}


def seat(text: str) -> str:
    """The letter the first tas-hīl dot of a word stands on."""
    return next((c for c in reversed(text[:text.index(TASHIL)]) if c in (TATWEEL, YA, WAW, ALIF, "ى")), "")


def added(slot: str, text: str) -> bool:
    """The word's dot stands on a yāʾ or wāw that Ḥafṣ's word, so the rasm, does not have."""
    s = seat(text) if TASHIL in text else ""
    return s in SEATS and not any(c in sources.words()[slot] for c in SEATS[s])


@needs.sources
class EasedSeat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def read(self, rawi: str, slot: str) -> str:
        return next(w.text for w in self.m.read(rawi, slot.rsplit(":", 1)[0], stop=False) if w.slot == slot)

    def test_as_printed(self):
        for (rawi, slot), want in PRINTED.items():
            self.assertEqual(seat(self.read(rawi, slot)), want, (rawi, slot))

    def test_no_letter_added(self):
        for rawi in ("bazzi", "duri_abuamr", "qalun", "warsh", "ruways", "ibn_wardan"):
            for su in ("7", "13", "27", "37", "38", "54", "79"):
                self.assertEqual([w.slot for w in self.m.read(rawi, su, stop=False) if added(w.slot, w.text)], [], rawi)

    def test_an_added_letter_is_caught(self):
        for slot, letter in (("13:5:5", YA), ("38:8:1", WAW)):
            good = self.read("bazzi", slot)
            self.assertFalse(added(slot, good))
            self.assertTrue(added(slot, good.replace(TATWEEL, letter)), slot)   # what the model wrote before
        self.assertFalse(added("6:19:19", self.read("bazzi", "6:19:19")))


if __name__ == "__main__":
    unittest.main()
