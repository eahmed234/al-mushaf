"""Stage 4, the switch (docs/history-usul-model.md, "Stage 4"): one place picks the engine (render/engine.py), the model by
default and the old engine by name; checks.api reads either, keeps each engine's rows apart in its result cache, and
catches a planted error on the model as it does on the old engine. Each check has a broken input it catches. No
Arabic is typed here."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from render import engine

from .needs import sources


class Factory(unittest.TestCase):
    def test_default_is_the_model(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(engine.VAR, None)
            self.assertEqual(engine.name(), "model")
            self.assertEqual(engine.api().__name__, "mushaf_model.api")
            os.environ[engine.VAR] = "old"
            self.assertEqual(engine.name(), "old")
            self.assertEqual(engine.api().__name__, "mushaf_data.api")
            os.environ[engine.VAR] = "neither"
            with self.assertRaises(ValueError):
                engine.name()

    def test_use_sets_the_workers_engine(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            self.assertEqual(engine.use("old"), "old")
            self.assertEqual(os.environ[engine.VAR], "old")
            self.assertEqual(engine.use(None), "old")    # (None leaves it)
            with self.assertRaises(ValueError):
                engine.use("neither")

    def test_of(self):
        from mushaf_data.api import Mushaf as Old
        from mushaf_model.api import Mushaf as New
        self.assertEqual(engine.of(New()), "model")
        self.assertEqual(engine.of(Old()), "old")

        class Patched(Old):   # a test's subclass reads otherwise: no engine name, never cached
            pass
        self.assertIsNone(engine.of(Patched()))
        self.assertIsNone(engine.of(object()))


class CheckCache(unittest.TestCase):
    """checks.api.check_rows: the cache key names the engine, so the old engine's rows are never served for the model's.
    Broken input: a key without the engine (every object named alike) serves the first engine's rows to the second."""

    def _rows(self, of=None):
        from checks import api as A
        from mushaf_data import cache
        from mushaf_data.api import Mushaf as Old
        from mushaf_model.api import Mushaf as New

        def fake(rawi, surah, m):
            return {"agree": 1 if isinstance(m, Old) else 2, "rows": [], "status": {}, "tanwin": []}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(cache, "CACHE", Path(d)), \
                mock.patch.object(cache, "_on", True), mock.patch.object(A, "check", fake), \
                mock.patch.object(engine, "of", of or engine.of):
            return A.check_rows("warsh", 1, Old())["agree"], A.check_rows("warsh", 1, New())["agree"]

    def test_apart(self):
        self.assertEqual(self._rows(), (1, 2))

    def test_broken_key(self):
        self.assertEqual(self._rows(of=lambda m: "same"), (1, 1))


@sources
class OnTheModel(unittest.TestCase):
    """checks.api's own check run on the model's facade: the planted-error twin of tests.test_api's (one final vowel of
    KFGQPC's Ḥafṣ changed is reported), and `_occs_once`, which patches only what the engine has."""

    def test_planted_vowel(self):
        from checks import api as A
        from mushaf_model.api import Mushaf
        m = Mushaf()
        base = A.check("hafs", 1, m)
        real = A.kwords("hafs")
        self.assertEqual(base.get("differ", 0), 0)

        def planted(rawi):
            kw = {s: list(ws) for s, ws in real.items()}
            # a word whose final vowel is a fatḥah (pause signs aside) → a kasrah (the key reads the final vowel)
            pause = "\u06d6\u06d7\u06d8\u06d9\u06da\u06db\u06dc"
            i = next(i for i, w in enumerate(kw[1]) if w.rstrip(pause).endswith("\u064e"))
            j = kw[1][i].rindex("\u064e")
            kw[1][i] = kw[1][i][:j] + "\u0650" + kw[1][i][j + 1:]
            return kw
        with mock.patch.object(A, "kwords", planted):
            r = A.check("hafs", 1, m)
        self.assertEqual(r.get("differ", 0), 1)
        self.assertEqual(r["agree"], base["agree"] - 1)

    def test_occs_once(self):
        from checks import api as A
        from mushaf_model.api import Mushaf
        m = Mushaf()
        with A._occs_once(m):
            self.assertFalse(hasattr(m, "_occs"))
            a = m.read("hafs", "1:1", stop=False)
            self.assertIs(a, m.read("hafs", "1:1", stop=False))   # (the default reading read once)
        self.assertNotIn("read", vars(m))


if __name__ == "__main__":
    unittest.main()
