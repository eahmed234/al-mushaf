"""تراءا 26:61:2 (decisions.md, 2026-12-17; budur 232, wafi 146-148): the rāʾ's imālah is read in both states by Ḥamzah
and Khalaf al-ʿĀshir (`imala_listed`), the hamzah's only at a stop, a key of its own (`imala_listed_stop`): Ḥamzah,
al-Kisāʾī and Khalaf al-ʿĀshir tilt it, Warsh reads fatḥ or taqlīl of it, tied to his badal as in dhawāt al-yāʾ (budur
232: qaṣr with fatḥ, tawassuṭ with taqlīl, ṭūl with both). In waṣl Warsh and al-Kisāʾī read fatḥ alone. No Arabic is
typed here: the word comes from the spine.
"""
import unittest

from mushaf_model.text import IMALA, letters
from tests.test_listed_entries import rule, word

SLOT = "26:61:2"
RAA, HAMZAH = 1, 2   # (the clusters of the spine's word: tāʾ, rāʾ with the dagger alif, hamzah, alif)
TILT_RAA = ("khalaf_an_hamzah", "khallad", "ishaq", "idris")
TILT_HAMZAH_AT_STOP = TILT_RAA + ("abul_harith", "duri_kisai")


def tilted(text: str) -> list[int]:
    return [k for k, c in enumerate(letters(text)) if IMALA in c]


def stopped(rawi: str, choice: dict | None = None):
    """(the word's text at a stop on it, before the stop form; the imālah keys asked with their values)."""
    from mushaf_model.rules import RULES, Passage, run
    from mushaf_model.statements import Params
    from mushaf_model.write import write
    from tests.test_model_waqf import _rawi_word
    w = _rawi_word(rawi, SLOT)
    p = Params(rawi, [SLOT], choice or {}, words=[w])
    run(Passage([w], {0}), p, [r for r in RULES if r.stratum != "f"])
    return write(w), {k: v for _, k, v, _ in p.asked if k.startswith("imala")}


class Taraa(unittest.TestCase):
    def test_the_clusters(self):
        cls = letters(word("hafs", SLOT).hafs)
        self.assertEqual((cls[RAA][0], cls[HAMZAH][0]), ("ر", "ء"))

    def test_wasl(self):
        """The rāʾ in waṣl: Ḥamzah and Khalaf; Warsh and al-Kisāʾī fatḥ alone (budur 232), no hamzah tilted."""
        from mushaf_model.sources import RUWAT
        for r in RUWAT:
            w = word(r, SLOT)
            want = [RAA] if r in TILT_RAA else []
            self.assertEqual(tilted(w.text), want, r)
            self.assertIsNone(rule(w, "imala_listed_stop"), r)
        self.assertEqual(list(rule(word("warsh", SLOT), "imala_listed").wujuh), ["fath"])

    def test_at_a_stop(self):
        from mushaf_model.sources import RUWAT
        for r in RUWAT:
            text, asked = stopped(r)
            want = ([RAA] if r in TILT_RAA else []) + ([HAMZAH] if r in TILT_HAMZAH_AT_STOP else [])
            self.assertEqual(tilted(text), want, r)
            self.assertIn("imala_listed_stop", asked, r)

    def test_warsh_at_a_stop(self):
        """fatḥ first, taqlīl of the hamzah alone (wafi 148; budur 232); his rāʾ is not tilted."""
        from mushaf_model.statements import load
        self.assertEqual(load().values("warsh", "imala_listed_stop", SLOT), ["fath", "taqlil"])
        text, _ = stopped("warsh", {"imala_listed_stop": "taqlil"})
        self.assertEqual(tilted(text), [HAMZAH])
        text, _ = stopped("warsh", {"imala_listed": "taqlil"})   # (not a value of his: ignored)
        self.assertEqual(tilted(text), [])

    def test_warsh_badal_tie(self):
        """budur 232's four wujūh: qaṣr with fatḥ, tawassuṭ with taqlīl, ṭūl with fatḥ and taqlīl."""
        from mushaf_model import relations as RL
        R = RL.load()
        ok = {(b, i): R.valid("warsh", {"badal": b, "imala_listed_stop": i})
              for b in ("qasr", "tawassut", "tul") for i in ("fath", "taqlil")}
        self.assertEqual({k for k, v in ok.items() if v},
                         {("qasr", "fath"), ("tawassut", "taqlil"), ("tul", "fath"), ("tul", "taqlil")})


if __name__ == "__main__":
    unittest.main()
