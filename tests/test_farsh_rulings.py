"""Eisa's rulings of 2026-12-05 on the farsh text: 4:34:21 (budur 79; Yaʿqūb's and Khalaf's prints p84) read with rafʿ by
Yaʿqūb's and Khalaf al-ʿĀshir's ruwāt; the rasm's open slots spelt as the rāwī's own print (build/eisa_questions/13a-13f).
Fails on b83028b."""
import unittest

import yaml

from mushaf_data.api import Mushaf
from mushaf_data.paths import DATA
from mushaf_data.spine import words
from pipeline import farsh_rasm

DAMMA, FATHA = "ُ", "َ"


def text(slot: str, rawi: str) -> str:
    d = yaml.safe_load((DATA / "farsh_text" / f"{int(slot.split(':')[0]):03d}.yaml").read_text(encoding="utf-8"))
    return next(g["text"] for g in d[slot]["groups"] if rawi in g["readers"])


class HafizaAllah(unittest.TestCase):
    def test_raf_for_yaqub_and_khalaf(self):
        m = Mushaf()
        for r, vowel in (("ruways", DAMMA), ("rawh", DAMMA), ("ishaq", DAMMA), ("idris", DAMMA), ("ibn_wardan", FATHA)):
            w = next(w for w in m.read(r, "4:34") if w.slot == "4:34:21")
            self.assertIn(vowel, w.text[-3:], r)


class RasmSettled(unittest.TestCase):
    # slot → (rāwī, the new text's marks that must be there, the text as it was: a broken input the rasm check refuses now)
    CASES = {
        "1:6:2": ("qunbul", "صۜ", "ٱلسِّرَٰطَ"),
        "16:121:6": ("ruways", "صۜ", "سِرَٰطٖ"),
        "5:89:10": ("ibn_dhakwan", "عَٰ", "عَاقَدتُّمُ"),
        "10:16:8": ("qunbul", "اْ", "وَلَ"),
        "8:42:29": ("qalun", "ـۧ", "حَيِيَ"),
    }

    def test_written_as_the_prints(self):
        for slot, (r, marks, _) in self.CASES.items():
            self.assertIn(marks, text(slot, r), slot)

    def test_settled_slots_left_open_and_the_old_spelling_is_refused(self):
        h = words()
        for slot, (r, _, old) in self.CASES.items():
            self.assertNotIn(slot, farsh_rasm.OPEN)
            self.assertEqual(farsh_rasm.problems(slot, h[slot], text(slot, r)), [], slot)
            self.assertTrue(farsh_rasm.problems(slot, h[slot], old), slot)
        self.assertIn("7:161:18", farsh_rasm.RASM)
        self.assertEqual(set(farsh_rasm.OPEN), set())  # 9:19:2, 9:19:4 settled too (Eisa, the rasm's marks, 2026-12-05)


if __name__ == "__main__":
    unittest.main()
