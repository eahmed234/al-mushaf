"""tools/ship.py: a step that fails stops the run; and what `render.pack prove` proves."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mushaf_core import reach
from render import pack as K
from tools import ship as S


class Steps(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(dir=S.ROOT / "build") if (S.ROOT / "build").is_dir() else tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        for k, v in (("LOGS", self.dir), ("ROOT", self.dir)):
            p = mock.patch.object(S, k, v)
            p.start()
            self.addCleanup(p.stop)

    def step(self, *codes, **kw):
        cmds = [[sys.executable, "-c", f"import sys; print('out'); sys.exit({c})"] for c in codes]
        with contextlib.redirect_stdout(io.StringIO()):
            return S.step("x", *cmds, cwd=self.dir, **kw)

    def test_a_failing_step_stops(self):
        self.assertEqual(self.step(0), (0, "out\n"))
        self.assertEqual(self.step(1, ok=(0, 1))[0], 1)   # (the record: a reading moved)
        for codes in ((1,), (0, 2), (2, 0)):              # one of two side by side is enough
            with self.assertRaises(SystemExit) as e:
                self.step(*codes)
            self.assertEqual(e.exception.code, 1)


class ToProve(unittest.TestCase):
    """Every page built since it was last proved is proved; a change to the proof or the resolver proves the whole choice."""

    def test_pages(self):
        pages = list(range(1, 101))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(K, "OUT", Path(d)), \
                mock.patch.object(K, "built_pages", lambda r: pages), mock.patch.object(K, "prove_pages", lambda rs: {r: list(range(1, 43)) for r in rs}):
            def state(unproved, code=None):
                reach.State({}, {}, {f"hafs:{p}": {"lines": set(), "got": {"read": 0, "proved": p not in unproved}} for p in pages}).save(K._state_file())
                (Path(d) / "made.json").write_text(json.dumps({"prove": code or K._proof_code()}))
                return K.to_prove(["hafs"], 1)[0]["hafs"]
            got = state({77, 90})
            self.assertLessEqual({77, 90}, set(got))
            self.assertEqual(len(got), 2 + K.SAMPLE)
            whole = list(range(1, 43))
            self.assertEqual(state(set(pages)), whole)
            self.assertEqual(state({77}, code="another"), whole)
            self.assertEqual(K.to_prove(["hafs"], 1, True)[0]["hafs"], whole)


if __name__ == "__main__":
    unittest.main()
