"""The facade (docs/usul-model.md §8, stage 1): mushaf_model/api.py answers the calls render/ and the pack build make: `read`,
`prepare`, `choices`, `stop_word`, `farsh_texts`, `switches`, `places`. Each check has a broken input it catches: a key hidden
and shown, a seam condition widened, the farsh texts reversed, a sūrah's end joined to the next sūrah. No Arabic is typed here.
"""
import unittest
from functools import lru_cache
from unittest import mock

from mushaf_model.sources import SPINE

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


def _new():
    from mushaf_model.api import Mushaf
    return Mushaf()


@lru_cache(maxsize=1)
def _shared_new():
    return _new()


@spine
class Choices(unittest.TestCase):
    """`choices`, `stop_word`, `farsh_texts`."""

    def test_waqf_labels(self):
        """Khallad stopping on the last word of 2:14 is offered three forms, the tashīl first (the default)."""
        F = _shared_new()
        self.assertEqual(list(F.choices("khallad", "2:14")["waqf"]), ["tashil", "ibdal_ya", "hadhf"])
        self.assertNotIn("waqf", F.choices("khallad", "2:14", stop=False))
        # a key the facade lists no stop form for: Warsh's stop changes no hamzah
        self.assertNotIn("waqf", F.choices("warsh", "2:9"))

    def test_stop_word(self):
        from mushaf_core.spine import words
        F = _shared_new()
        want = words()["2:14:16"]   # (the last word of 2:14: the default reading leaves its hamzah as Ḥafṣ writes it)
        self.assertEqual(F.choices_of("khallad", "2:14").span.stop_word, "2:14:16")
        self.assertEqual(F.stop_word("khallad", "2:14"), want)
        self.assertEqual(F.stop_word("khallad", "2:14", True), want)
        self.assertIsNone(F.stop_word("khallad", "2:14", False))   # read on, not stopped
        self.assertIsNone(F.stop_word("warsh", "2:9"))   # Warsh chooses no stop form

    def test_farsh_texts(self):
        """The facade's farsh texts at a slot are the groups `choices` offers there, in the same order; a reader of
        `span.texts` that lists them in another order is told apart by that comparison."""
        from mushaf_model import span
        from mushaf_model.choices import of
        rawi, ref = "warsh", "39:38"
        slots = [k[6:] for k in of(rawi, ref).farsh]
        self.assertEqual(slots, ["39:38:10"])
        F = _new()
        for s in slots:
            texts = list(F.farsh_texts(rawi, s))
            self.assertEqual(len(texts), 2, s)
            self.assertEqual(texts, list(F.choices(rawi, ref)[f"farsh:{s}"]), s)
        real = span.texts
        reversed_ = lambda r, s: dict(reversed(list(real(r, s).items())))  # noqa: E731
        with mock.patch.object(span, "texts", reversed_):   # broken: the facade's source lists them in another order
            for s in slots:
                self.assertNotEqual(list(F.farsh_texts(rawi, s)), list(F.choices(rawi, ref)[f"farsh:{s}"]), s)


@spine
class Hide(unittest.TestCase):
    """HIDE: a multi-valued key the model asks and no page shows is out of choices() and prepare, a choice of it ignored."""

    REF = ("qalun", "93:5")   # (the āyah alone: a munfaṣil on its last word read at the stop)

    def test_hidden(self):
        from mushaf_model.api import hidden
        F = _new()
        rawi, ref = self.REF
        self.assertEqual(hidden(F.choices_of(rawi, ref)), {"munfasil": "munfasil:stop"})
        self.assertNotIn("munfasil", F.choices(rawi, ref))
        self.assertNotIn("munfasil", F.prepare(rawi, ref).avail)
        self.assertIn("munfasil", F.choices_of(rawi, ref).avail)   # (the model still asks it)
        # a choice of it is ignored, as a key the span lacks is
        F.read(rawi, ref, {"munfasil": "not a value"})

    def test_unhidden(self):
        """With HIDE empty the key is shown."""
        from mushaf_model import api
        rawi, ref = self.REF
        with mock.patch.dict(api.HIDE, clear=True):
            F = _new()
            self.assertIn("munfasil", F.choices(rawi, ref))
        self.assertNotIn("munfasil", _new().choices(rawi, ref))   # (restored with the patch)

    def test_seam_is_the_touched_letter(self):
        """munfasil:hamzatayn_kal hides only a munfaṣil on the letter hamzatayn_kal touched (7:34:5), not the inner
        munfaṣil of the hāʾ al-tanbīh on the seam's word (25:17:12), which the old engine shows; broken input: the
        condition widened back to any hamzatayn_kal hit on the word or the next hides it."""
        from mushaf_model import api
        F = _new()
        self.assertEqual(api.hidden(F.choices_of("qalun", "7:34")), {"munfasil": "munfasil:hamzatayn_kal"})
        self.assertIn("munfasil", F.prepare("qalun", "25:17").avail)
        wide = [("munfasil:hamzatayn_kal", lambda C, s: api._hits_on(C, s.i, ("hamzatayn_kal",), near=(0, 1),
                                                                      touched=True))]
        with mock.patch.dict(api.HIDE, {"munfasil": wide}):
            F = _new()
            self.assertNotIn("munfasil", F.prepare("qalun", "25:17").avail)

@spine
class SuraEndUnjoined(unittest.TestCase):
    """Stage 4 (docs/history-usul-model.md, "Stage 4", part 1): a sūrah's last word read on into the next sūrah (`stop=False`,
    checks.api's mode) is not joined to it (rules.Ctx.sura_end; decisions.md, «no connection» between two sūrahs):
    20:135:11 keeps the imālah of the ruʾūs as at its end (the alif drops before the next sūrah's sākin only in waṣl,
    wafi 155), and Warsh's ṣilah of 47:38:29, which only a hamzah calls (wafi 52), does not come; the ṣilah before a
    mutaḥarrik stays (al-Bazzī). Broken input: `Ctx.sura_end` never true brings back the imālah's drop and Warsh's
    ṣilah without its madd, a form no wajh reads."""

    @staticmethod
    def _word(m, rawi, ref, slot, stop):
        return next(w for w in m.read(rawi, ref, stop=stop) if w.slot == slot)

    def _check(self, m):
        for rawi in ("duri_abuamr", "susi", "warsh"):
            on, end = (self._word(m, rawi, "20:135", "20:135:11", s) for s in (False, True))
            self.assertEqual(on.text, end.text, rawi)
            self.assertEqual([r.cat for r in on.rules], ["imala_ras_ay"], rawi)
        on, end = (self._word(m, "warsh", "47:38", "47:38:29", s) for s in (False, True))
        self.assertEqual(on.text, end.text)
        self.assertNotIn("silah_mim_hamza", [r.cat for r in on.rules])
        bazzi = self._word(m, "bazzi", "47:38", "47:38:29", False)
        self.assertEqual([r.cat for r in bazzi.rules], ["silah_mim"])
        self.assertNotEqual(bazzi.text, self._word(m, "bazzi", "47:38", "47:38:29", True).text)   # (the ṣilah stays)

    def test_unjoined(self):
        self._check(_new())

    def test_broken(self):
        from mushaf_model import records, rules
        with mock.patch.object(rules.Ctx, "sura_end", property(lambda self: False)), records.fresh():
            with self.assertRaises(AssertionError):
                self._check(_new())
            m = _new()
            self.assertEqual([r.cat for r in self._word(m, "susi", "20:135", "20:135:11", False).rules],
                             ["imala_wasl_sakin"])
            self.assertIn("silah_mim_hamza", [r.cat for r in self._word(m, "warsh", "47:38", "47:38:29", False).rules])


class Unmodelled(unittest.TestCase):
    """The facade refuses what it does not model."""

    def test_unmodelled(self):
        from mushaf_model.api import Mushaf
        for kw in ({"edition": "kubra"}, {"farsh": "budur"}, {"options": ("x",)}):
            with self.assertRaises(ValueError):
                Mushaf(**kw)


if __name__ == "__main__":
    unittest.main()
