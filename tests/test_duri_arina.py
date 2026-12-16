"""al-Dūrī ʿan Abī ʿAmr reads the rāʾ of أرنا / أرني with ikhtilās alone, no khulf, at its five places (wafi 211; budur 40;
docs/decisions.md, 2026-12-15, correcting the line of 2026-12-01)."""
import unittest

from mushaf_model.api import Mushaf

from . import needs

PLACES = ("2:128:10", "2:260:5", "4:153:17", "7:143:9", "41:29:5")


def faults(m, rawi: str) -> list[str]:
    """The places where `rawi` does not read ikhtilās, or is offered another farsh reading."""
    out = []
    for slot in PLACES:
        ref = slot.rsplit(":", 1)[0]
        w = next(w for w in m.read(rawi, ref, stop=False) if w.slot == slot)
        names = [r.feature["name"] for r in w.rules if r.cat == "farsh_feature" and r.feature]
        if names != ["ikhtilas"] or f"farsh:{slot}" in m.choices(rawi, ref):
            out.append(slot)
    return out


@needs.sources
class DuriArina(unittest.TestCase):

    def test_ikhtilas_alone(self):
        self.assertEqual(faults(Mushaf(), "duri_abuamr"), [])

    def test_another_reading_is_caught(self):
        self.assertEqual(faults(Mushaf(), "susi"), list(PLACES))   # al-Sūsī: sukūn (wafi 211)


if __name__ == "__main__":
    unittest.main()
