"""The badal's wāw and yāʾ (docs/decisions.md, «Badal after a hamzah with a wāw or a yāʾ», ruled 2026-12-09; wafi 75-77):
the model's badal rule finds a wāw or yāʾ of madd after a hamzah as it finds the alif (mushaf_model/rules.py,
`_badal_waw_ya`). Warsh is the one rāwī with more than one wajh (qaṣr, tawassuṭ, ṭūl; wafi 75), so his sites are the
choice `badal`. One word per class of the survey (build/badal/survey_warsh.txt: the hamzah kept, on a kashida, moved
by naql; the wāw, the yāʾ), and for each exception of wafi 76-77 a word that stays without the site (or, for the
listed إسرائيل, with Warsh's qaṣr alone). The broken input: the new detection planted out, every class test fails.
No Arabic is typed here: the words are named by their slots.
"""
import unittest
from pathlib import Path
from unittest import mock

from mushaf_model import rules as R

THREE = ["qasr", "tawassut", "tul"]
# (slot, class): one word of each class of the survey, Warsh's three wujūh at each
CLASSES = [
    ("20:48:3", "wāw after a hamzah moved into the word before by naql (the ruled word)"),
    ("2:14:16", "wāw after a hamzah kept"),
    ("2:255:46", "wāw after a hamzah kept, on a kashida"),
    ("2:93:24", "yāʾ after a hamzah kept"),
    ("2:65:12", "yāʾ after a hamzah kept, on a kashida"),
    ("20:21:7", "wāw after the article's naql"),
    ("2:108:14", "yāʾ after the article's naql"),
    ("10:53:5", "yāʾ after a naql across words (wafi 76's example)"),
]
# exceptions (wafi 76-77): no badal site for Warsh
NO_SITE = [
    ("7:18:4", "a hamzah after a sākin ṣaḥīḥ in its word, not listed (wafi 76)"),
    ("37:24:3", "a hamzah after a sākin ṣaḥīḥ in its word, on a kashida (wafi 76)"),
    ("17:34:17", "a hamzah after a sākin ṣaḥīḥ, the listed row's word (wafi 76)"),
    ("2:225:2", "يؤاخذ (wafi 76): Warsh's wāw is the hamzah itself"),
    ("10:15:11", "the madd after hamzat al-waṣl at a start (wafi 77): read joined, no madd after a hamzah"),
    ("18:56:18", "the alif of a tanwīn after a hamzah at the stop (wafi 77)"),
    ("12:16:1", "a wāw ending its word before a hamzah: the munfaṣil's, as for the alif"),
    ("14:40:9", "the yāʾ zāʾidah a rule writes: not stated on wafi 75-77, left (a question)"),
]
LISTED_QASR = "2:40:2"   # إسرائيل (wafi 76): the site, with Warsh's qaṣr alone (data/usul/badal.yaml listed[0])


def _badal(rawi: str, slot: str) -> dict:
    """{choice key: values} of the badal sites on the word, from the āyah's choices (choices.of)."""
    from mushaf_model.choices import of
    s, a, _ = slot.split(":")
    C = of(rawi, f"{s}:{a}")
    return {x.answer.key: list(x.answer.values) for x in C.sites
            if C.span.all[x.i] == slot and x.answer.base == "badal"}


def _records(rawi: str, slot: str, choice=None) -> tuple[str, list]:
    from mushaf_model.api import Mushaf
    s, a, _ = slot.split(":")
    w = next(w for w in Mushaf().read(rawi, f"{s}:{a}", choice) if w.slot == slot)
    return w.text, [r for r in w.rules if r.cat == "badal"]


class Classes(unittest.TestCase):
    def check_classes(self):
        for slot, what in CLASSES:
            with self.subTest(slot=slot, what=what):
                self.assertEqual(_badal("warsh", slot), {"badal": THREE})

    def test_classes(self):
        self.check_classes()

    def test_ruled_word_record(self):
        """20:48:3 for Warsh: the word card's badal row, its three wujūh cited wafi 75, qaṣr read by default; Ḥafṣ has
        the row with qaṣr alone."""
        _, rs = _records("warsh", "20:48:3")
        self.assertEqual(len(rs), 1)
        self.assertEqual((sorted(rs[0].wujuh), rs[0].chosen), (sorted(THREE), "qasr"))
        self.assertEqual(rs[0].wujuh["tul"], ["wafi 75"])
        _, rs = _records("hafs", "20:48:3")
        self.assertEqual([sorted(r.wujuh) for r in rs], [["qasr"]])

    def test_no_text_changes(self):
        """The badal is not drawn: the word reads the same under each of Warsh's wujūh (with the ʿāriḍ at the āyah's
        end at the same length: the relation refuses a ʿāriḍ shorter than the badal)."""
        for slot in ("20:48:3", "2:255:46", "10:53:5"):
            texts = {_records("warsh", slot, {"badal": v, "madd_arid": a})[0]
                     for v, a in zip(THREE, ("qasr", "tawassut", "ishba"))}
            self.assertEqual(len(texts), 1, slot)


class Exceptions(unittest.TestCase):
    def test_no_site(self):
        for slot, what in NO_SITE:
            with self.subTest(slot=slot, what=what):
                self.assertEqual(_badal("warsh", slot), {})

    def test_israil_listed(self):
        self.assertEqual(_badal("warsh", LISTED_QASR), {f"badal@{LISTED_QASR}": ["qasr"]})

    def test_alif_sites_kept(self):
        """The alif's sites stand as before (2:8:5 kept, 2:4:10 after the article's naql)."""
        for slot in ("2:8:5", "2:4:10"):
            self.assertEqual(_badal("warsh", slot), {"badal": THREE}, slot)


class BrokenInput(unittest.TestCase):
    def test_planted_out(self):
        """The wāw and yāʾ detection removed: every class test fails (the alif's sites stay)."""
        with mock.patch.object(R, "_badal_waw_ya", lambda ctx: []):
            for slot, what in CLASSES:
                with self.subTest(slot=slot):
                    self.assertEqual(_badal("warsh", slot), {}, what)
            with self.assertRaises(AssertionError):
                Classes("test_classes").check_classes()
            self.assertEqual(_badal("warsh", "2:8:5"), {"badal": THREE})

    def test_sahih_dropped(self):
        """The ṣaḥīḥ condition removed: 7:18:4 gets Warsh's three wujūh (the exception test would fail)."""
        with mock.patch.object(R, "_after_sahih", lambda w, h: False):
            self.assertEqual(_badal("warsh", "7:18:4"), {"badal": THREE})


class ParityReason(unittest.TestCase):
    """The parity tools' `badal:waw_ya` (tools/model_parity.py `_waw_ya_slots`): it holds at the words whose site the
    wāw and yāʾ detection alone gives, not at an alif's; with the detection planted out it holds nowhere."""

    def test_holds_at_the_new_words_only(self):
        from mushaf_model.choices import of
        from tools import model_parity as P
        P._WY_LAST[:] = [None, None, set()]
        C = of("warsh", "20:48")
        self.assertEqual(P._waw_ya_slots(C.span, "warsh"), {"20:48:3"})
        C = of("warsh", "2:8")
        self.assertEqual(P._waw_ya_slots(C.span, "warsh"), set())   # 2:8:5, 2:8:8: the alif's
        with mock.patch.object(R, "_badal_waw_ya", lambda ctx: []):
            P._WY_LAST[:] = [None, None, set()]
            C = of("warsh", "20:48")
            self.assertEqual(P._waw_ya_slots(C.span, "warsh"), set())
        P._WY_LAST[:] = [None, None, set()]

    def test_refusal_named(self):
        """tools/facade_parity.py `refusal_reason`: in 2:61 the new words bring Warsh's badal rows, so the model
        refuses {badal: tawassut} and {imala_ya: taqlil} with the other keys' defaults while the old engine (no badal
        key there) reads them: named badal:waw_ya; with the condition planted out, not named."""
        import sys
        from collections import Counter
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
        import facade_parity as FP
        from mushaf_data.api import Mushaf as Old
        from mushaf_model.api import Mushaf as New
        from tools import model_parity as P
        m, F = Old(), New()
        for ch in ({"badal": "tawassut"}, {"imala_ya": "taqlil"}):
            d = FP.read_diff(m, F, "warsh", "2:61", None, ch, cnt=Counter())
            self.assertEqual([(x[0], x[2]) for x in d], [("badal:waw_ya", "refusal")], ch)
        with mock.patch.object(FP.MP, "_waw_ya_slots", lambda *a, **k: set()), \
                mock.patch.object(P, "_waw_ya_slots", lambda *a, **k: set()):
            d = FP.read_diff(m, F, "warsh", "2:61", None, {"badal": "tawassut"}, cnt=Counter())
        self.assertEqual([(x[0], x[2]) for x in d], [(None, "refusal")])


if __name__ == "__main__":
    unittest.main()
