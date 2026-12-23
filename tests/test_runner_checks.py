"""What the runner and the tests' shared helpers do once: a module's process is forked from a runner that has not loaded
the engine (tools/test.py `warm`), and tests/shared.py `kfgqpc_check` computes a check once where nothing is patched."""
import subprocess
import sys
import unittest
from unittest import mock

from mushaf_core.paths import ROOT
from tests import shared


class Once(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(shared._checks, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def check(self, patched: bool) -> int:
        """How often checks.api.check runs for two askings of one check, with a mock.patch seen as active or not."""
        m = object()
        with mock.patch.object(shared, "patched", return_value=patched), \
                mock.patch("checks.api.check", return_value={"status": {}}) as c:
            shared.kfgqpc_check("warsh", 2, m)
            shared.kfgqpc_check("warsh", 2, m)
        return c.call_count

    def test_computed_once(self):
        self.assertEqual(self.check(patched=False), 1)

    def test_a_planted_run_always_recomputes(self):
        """Broken input: a patch is active, so a result computed before it must not stand in."""
        self.assertEqual(self.check(patched=True), 2)


class Warm(unittest.TestCase):
    """The engine's threads do not survive a fork: what the runner reads before it forks must not load the library."""

    def test_warm_does_not_load_the_engine(self):
        # after the warm-up, then after a read through the engine: what a warm-up that loaded it would leave
        code = ("from tools import test as T\nT.warm()\nprint(T.engine_loaded())\n"
                "from mushaf_model.api import hafs_text\nhafs_text('1:1:1')\nprint(T.engine_loaded())")
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout.split()[-2:], ["False", "True"])


if __name__ == "__main__":
    unittest.main()
