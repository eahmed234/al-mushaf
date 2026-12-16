"""The alif between the two hamzahs (idkhāl) at the words Ḥafṣ reads with one or that the farsh writes: ءأذهبتم 46:20, ءأن 68:14,
أءشهدوا 43:19. Abū Jaʿfar eases the second with the alif always (idah 88; budur 289, 295; his print p490, p504, p564); Hishām
at 46:20 tas-hīl then taḥqīq, both with it (wafi 85; budur 295; his print p504 and its margin), at 68:14 tas-hīl (his print
p564); Warsh at 43:19 without it, Qālūn both ways (wafi 357); Ruways and Ibn Dhakwān never (idah 88, wafi 85)."""
import unittest

from mushaf_model.text import DAGGER, TASHIL

from . import needs

WITH = [(r, s) for r in ("ibn_wardan", "ibn_jammaz") for s in ("43:19:8", "46:20:7", "68:14:1")] + \
       [("hisham", "46:20:7"), ("hisham", "68:14:1")]
WITHOUT = [("warsh", "43:19:8"), ("ruways", "46:20:7"), ("ruways", "68:14:1"), ("ibn_dhakwan", "68:14:1"), ("bazzi", "46:20:7")]


def shape(text: str) -> tuple[bool, bool]:
    """(an alif between the two hamzahs, the second eased), from the word's first letters."""
    head = text[:7]
    return DAGGER in head[:3], TASHIL in head


@needs.sources
class Idkhal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def read(self, rawi, slot, choice=None):
        return next(w.text for w in self.m.read(rawi, slot.rsplit(":", 1)[0], choice=choice, stop=False) if w.slot == slot)

    def test_as_the_pages(self):
        for r, s in WITH:
            self.assertEqual(shape(self.read(r, s)), (True, True), (r, s))
        for r, s in WITHOUT:
            self.assertEqual(shape(self.read(r, s)), (False, True), (r, s))

    def test_the_two_wujuh(self):
        ch = self.m.choices("hisham", "46:20", stop=False)
        key = next(k for k in ch if k.startswith("hamzatayn_listed"))
        self.assertEqual(list(ch[key]), ["tashil_idkhal", "tahqiq_idkhal"])
        self.assertEqual(shape(self.read("hisham", "46:20:7", {key: "tahqiq_idkhal"})), (True, False))
        farsh = list(self.m.choices("qalun", "43:19", stop=False)["farsh:43:19:8"])
        self.assertEqual([shape(self.read("qalun", "43:19:8", {"farsh:43:19:8": t})) for t in farsh], [(False, True), (True, True)])

    def test_a_dropped_alif_is_caught(self):
        self.assertEqual(shape(self.read("ibn_wardan", "46:20:7").replace(DAGGER, "", 1)), (False, True))   # as it was read before

    def test_no_value_is_dropped_in_silence(self):
        """ءَامَنتُم takes no alif (idah 89): the rule refuses the value rather than reading the word without it."""
        from types import SimpleNamespace

        from mushaf_model.base import base
        from mushaf_model.hamz import act_hamzatayn_listed
        from mushaf_model.rules import Unsupported
        for v in ("tashil_idkhal", "tahqiq_idkhal"):
            with self.assertRaises(Unsupported):
                act_hamzatayn_listed(SimpleNamespace(i=0, word=list(base("7:123:3"))), None, v)


if __name__ == "__main__":
    unittest.main()
