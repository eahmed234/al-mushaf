"""The facade (docs/usul-model.md §8, stage 1): mushaf_model/api.py answers the calls render/ and the pack build make: `read`,
`prepare`, `choices`, `stop_word`, `farsh_texts`, `switches`, `places`. Each check has a broken input it catches: a key hidden
and shown, a seam condition widened, the farsh texts reversed, a sūrah's end joined to the next sūrah, the old engine
imported. No Arabic is typed here.
"""
import json
import subprocess
import sys
import unittest
from functools import lru_cache
from pathlib import Path
from unittest import mock

from mushaf_model.sources import SPINE

ROOT = Path(__file__).resolve().parents[1]
spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


def _new():
    from mushaf_model.api import Mushaf
    return Mushaf()


@lru_cache(maxsize=1)
def _shared_new():
    return _new()


def _stop_forms() -> tuple:
    from tests.test_model_choices import _stop_forms as sf
    return sf()


@spine
class Choices(unittest.TestCase):
    """`choices`, `stop_word`, `farsh_texts`."""

    def test_waqf_labels(self):
        rawi, ref = _stop_forms()
        F = _shared_new()
        self.assertGreater(len(F.choices(rawi, ref)["waqf"]), 1)
        self.assertNotIn("waqf", F.choices(rawi, ref, stop=False))

    def test_stop_word(self):
        rawi, ref = _stop_forms()
        F = _shared_new()
        self.assertTrue(F.stop_word(rawi, ref))
        self.assertTrue(F.stop_word(rawi, ref, True))
        self.assertIsNone(F.stop_word("warsh", "2:9"))   # Warsh chooses no stop form

    def test_farsh_texts(self):
        from mushaf_model.choices import of
        rawi, ref = "warsh", "39:38"
        slots = [k[6:] for k in of(rawi, ref).farsh]
        self.assertTrue(slots)
        F = _new()
        for s in slots:
            self.assertEqual(list(F.farsh_texts(rawi, s)), list(F.choices(rawi, ref)[f"farsh:{s}"]), s)
        real = F.farsh_texts
        reversed_ = lambda r, s: dict(reversed(list(real(r, s).items())))  # noqa: E731
        with mock.patch.object(F, "farsh_texts", reversed_):   # broken: the texts in another order
            self.assertTrue(any(list(F.farsh_texts(rawi, s)) != list(F.choices(rawi, ref)[f"farsh:{s}"]) for s in slots
                                if len(F.choices(rawi, ref)[f"farsh:{s}"]) > 1))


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


@spine
class Standalone(unittest.TestCase):
    """The facade reads with the old engine unimportable, and refuses what it does not model."""

    CODE = ("import json, sys; from tests.model_no_old_engine import NoOldEngine; sys.meta_path.insert(0, NoOldEngine());"
            " {extra} from mushaf_model.api import Mushaf; m = Mushaf();"
            " print(json.dumps([[w.slot, w.text, [r.cat for r in w.rules]] for w in m.read('warsh', '1:1-3', marks=True)]))")

    def _run(self, extra=""):
        return subprocess.run([sys.executable, "-c", self.CODE.format(extra=extra)], cwd=ROOT, capture_output=True,
                              text=True)

    def test_without_old_engine(self):
        r = self._run()
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        want = [[w.slot, w.text, [x.cat for x in w.rules]] for w in _new().read("warsh", "1:1-3", marks=True)]
        self.assertEqual(got, want)
        self.assertTrue(got and all(t for _, t, _ in got))
        # broken: a module that imports the old engine fails there
        r = self._run("import mushaf_data.spine;")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("the old engine is not importable here", r.stderr)

    def test_no_import_in_source(self):
        """No import of mushaf_data in api.py's code (tests/test_model_text.py's check, for the facade; a planted one
        is caught)."""
        import re

        def imports(src: str) -> list[str]:
            code = re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", src)
            return re.findall(r"^\s*(?:from|import)\s+mushaf_data\b.*$", code, re.M)
        self.assertEqual(imports((ROOT / "mushaf_model" / "api.py").read_text(encoding="utf-8")), [])
        self.assertTrue(imports('def f():\n    """x"""\n    from mushaf_data.spine import words\n'))

    def test_unmodelled(self):
        from mushaf_model.api import Mushaf
        for kw in ({"edition": "kubra"}, {"farsh": "budur"}, {"options": ("x",)}):
            with self.assertRaises(ValueError):
                Mushaf(**kw)


if __name__ == "__main__":
    unittest.main()
