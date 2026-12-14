"""Reading facts the old engine's tests asserted that have no other home, read through the model at their real places.

Warsh2_8: al-Budūr pp. 21-22: Warsh at 2:8, stopping at its end, has six wujūh of badal × madd ʿāriḍ (the old
tests/test_engine.py); the other three are refused. The planted twin: the relation row left out, more than six read."""
import itertools
import unittest
from unittest import mock

from mushaf_model.api import Mushaf

from .needs import sources

SIX = {("qasr", "qasr"), ("qasr", "tawassut"), ("qasr", "ishba"), ("tawassut", "tawassut"), ("tawassut", "ishba"),
       ("tul", "ishba")}


def allowed(m: Mushaf) -> set:
    out = set()
    for b, a in itertools.product(("qasr", "tawassut", "tul"), ("qasr", "tawassut", "ishba")):
        try:
            m.read("warsh", "2:8", choice={"badal": b, "madd_arid": a}, stop=True)
        except ValueError:
            continue
        out.add((b, a))
    return out


@sources
class Warsh2_8(unittest.TestCase):
    def test_six_wujuh(self):
        m = Mushaf()
        ch = m.choices("warsh", "2:8", stop=True)
        self.assertEqual((list(ch["badal"]), list(ch["madd_arid"])), (["qasr", "tawassut", "tul"], ["qasr", "tawassut", "ishba"]))
        self.assertEqual(allowed(m), SIX)

    def test_planted_missing_relation_is_caught(self):
        from mushaf_model import choices, records
        from mushaf_model import relations as RL
        imp, eq, src = RL.read_dir()
        less = RL.Relations([r for r in imp if r.get("id") != "warsh_badal_arid"], eq, src)
        with mock.patch.object(choices, "relations", lambda: less), records.fresh():
            self.assertGreater(len(allowed(Mushaf())), 6)


if __name__ == "__main__":
    unittest.main()
