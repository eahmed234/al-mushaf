"""The rulings of 2026-12-05 on the farsh text: 4:34:21 (budur 79; Yaʿqūb's and Khalaf's prints p84) read with rafʿ by
Yaʿqūb's and Khalaf al-ʿĀshir's ruwāt; the rasm's open slots spelt as the rāwī's own print (build/eisa_questions/13a-13f).
Fails on b83028b."""
import unittest

import yaml

from mushaf_core.paths import DATA
from mushaf_core.spine import words
from mushaf_model.api import Mushaf
from pipeline import farsh_rasm

DAMMA, FATHA = "ُ", "َ"


def text(slot: str, rawi: str) -> str:
    d = yaml.safe_load((DATA / "farsh_text" / f"{int(slot.split(':')[0]):03d}.yaml").read_text(encoding="utf-8"))
    return next(g["text"] for g in d[slot]["groups"] if rawi in g["readers"])


HA, SMALL_JEEM = "\u0647", "\u06da"   # the word ends with the hāʾ, its vowel and the pause sign (U+06DA) the print writes there


class HafizaAllah(unittest.TestCase):
    def tail(self, rawi: str) -> str:
        w = next(w for w in Mushaf().read(rawi, "4:34") if w.slot == "4:34:21")
        return w.text[-3:]

    def test_raf_for_yaqub_and_khalaf(self):
        for r, vowel in (("ruways", DAMMA), ("rawh", DAMMA), ("ishaq", DAMMA), ("idris", DAMMA), ("ibn_wardan", FATHA)):
            self.assertEqual(self.tail(r), HA + vowel + SMALL_JEEM, r)


class RasmSettled(unittest.TestCase):
    # slot → (rāwī, the new text's marks that must be there, the text as it was: a broken input the rasm check refuses now)
    CASES = {
        "1:6:2": ("qunbul", "صۜ", "ٱلسِّرَٰطَ"),
        "16:121:6": ("ruways", "صۜ", "سِرَٰطٖ"),
        "5:89:10": ("ibn_dhakwan", "عَٰ", "عَاقَدتُّمُ"),
        "10:16:8": ("qunbul", "اْ", "وَلَ"),
        "8:42:29": ("qalun", "ـۧ", "حَيِيَ"),
        "19:19:6": ("warsh", "اَۧ", "لِيَهَبَ"),  # the alif kept, the small yāʾ on it (2026-12-12)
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
        for slot in ("9:19:2", "9:19:4"):  # settled too (ruled, the rasm's marks, 2026-12-05)
            self.assertNotIn(slot, farsh_rasm.OPEN)


def open_problems(table: dict) -> list:
    """What OPEN is for: a farsh place whose rasm needs a ruling, so each entry is a real slot (on the spine and a
    place of a built data/farsh_books file), not settled in RASM, with the question put to him."""
    h, out = words(), []
    for slot, q in table.items():
        if slot not in h:
            out.append((slot, "not a slot"))
            continue
        f = DATA / "farsh_books" / f"{int(slot.split(':')[0]):03d}.yaml"
        places = {str(p) for e in (yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else []) for p in e["place"]}
        if slot not in places:
            out.append((slot, "not a farsh place"))
        if slot in farsh_rasm.RASM:
            out.append((slot, "settled in RASM"))
        if not isinstance(q, str) or "?" not in q:
            out.append((slot, "no question"))
    return out


class RasmOpen(unittest.TestCase):
    def test_every_open_slot_is_a_farsh_place_with_a_question(self):
        self.assertEqual(open_problems(farsh_rasm.OPEN), [])

    def test_a_bad_entry_is_caught(self):
        for bad, why in (({"99:99:99": "which?"}, "not a slot"), ({"1:1:1": "which?"}, "not a farsh place"),
                         ({"7:161:18": "which?"}, "settled in RASM"), ({"19:19:6": "the yāʾ"}, "no question")):
            self.assertIn(why, [w for _, w in open_problems(bad)], bad)


if __name__ == "__main__":
    unittest.main()
