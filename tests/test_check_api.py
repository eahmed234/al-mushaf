"""checks.api on the model's facade: a planted error is reported, the default reading is read once per check, and the result
cache never serves a patched engine (a subclass) the rows of the real one. Each check has a broken input it catches. No
Arabic is typed here."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from .needs import sources


class CheckCache(unittest.TestCase):
    """checks.api.check_rows caches the model's own rows only. Broken input: a key that treats every object alike serves
    the cached rows of the model to a subclass, which reads otherwise."""

    def _rows(self):
        from checks import api as A
        from mushaf_data import cache
        from mushaf_model.api import Mushaf as New

        class Patched(New):
            pass

        def fake(rawi, surah, m):
            return {"agree": 2 if type(m) is New else 3, "rows": [], "status": {}, "tanwin": []}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(cache, "CACHE", Path(d)), \
                mock.patch.object(cache, "_on", True), mock.patch.object(A, "check", fake):
            return [A.check_rows("warsh", 1, New())["agree"], A.check_rows("warsh", 1, Patched())["agree"],
                    A.check_rows("warsh", 1, New())["agree"]]

    def test_a_subclass_is_never_cached(self):
        self.assertEqual(self._rows(), [2, 3, 2])


@sources
class OnTheModel(unittest.TestCase):
    """The planted-error check on the model's facade (one final vowel of KFGQPC's Ḥafṣ changed is reported), and
    `_occs_once`."""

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
            pause = "ۖۗۘۙۚۛۜ"
            i = next(i for i, w in enumerate(kw[1]) if w.rstrip(pause).endswith("َ"))
            j = kw[1][i].rindex("َ")
            kw[1][i] = kw[1][i][:j] + "ِ" + kw[1][i][j + 1:]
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
            a = m.read("hafs", "1:1", stop=False)
            self.assertIs(a, m.read("hafs", "1:1", stop=False))   # (the default reading read once)
        self.assertNotIn("read", vars(m))


if __name__ == "__main__":
    unittest.main()
