"""The runner computes each checks.api check once per run and hands it to the modules that read it (tools/test.py
`ahead_checks`, `run_forked`; tests/shared.py `kfgqpc_check`). Each check below is given the broken input it must catch:
a check nobody asked for, a planted run, a Mushaf that is not the default, a check job that died, a job forked before its
check was in."""
import contextlib
import io
import json
import os
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

from tests import shared
from tools import test as T

PKG = "fx_checks_pkg"


class Hand(unittest.TestCase):
    """shared.kfgqpc_check serves a result the runner computed, and only where that is the same computation."""

    def setUp(self):
        self.pre = mock.patch.dict(shared._pre, {("warsh", 2): {"hand": "pre"}}, clear=True)
        self.pre.start()
        self.addCleanup(self.pre.stop)
        shared._asked.clear()
        self.addCleanup(shared._asked.clear)   # these tests ask for checks the suite never reads: the runner must not record them

    def default(self):
        from mushaf_model.api import Mushaf
        return Mushaf()

    @staticmethod
    def unpatched():
        """kfgqpc_check as a run with no mock.patch active sees it, while this test patches checks.api.check to count calls."""
        return mock.patch.object(shared, "patched", return_value=False)

    def test_a_default_mushaf_is_served_the_computed_result(self):
        with self.unpatched(), mock.patch("checks.api.check", side_effect=AssertionError("computed it again")):
            self.assertEqual(shared.kfgqpc_check("warsh", 2, self.default()), {"hand": "pre"})
        self.assertEqual(shared.take_asked(), [["warsh", 2]])
        self.assertEqual(shared.take_asked(), [])   # taken: the next test starts from none

    def test_a_planted_run_always_recomputes(self):
        """Broken input: a mock.patch is active (a planted twin): the result computed before the patch must not stand in."""
        with mock.patch("checks.api.check", return_value={"hand": "planted"}):
            self.assertEqual(shared.kfgqpc_check("warsh", 2, self.default()), {"hand": "planted"})
        self.assertEqual(shared.take_asked(), [])

    def test_a_check_nobody_computed_is_computed_here(self):
        with self.unpatched(), mock.patch("checks.api.check", return_value={"hand": "here"}) as c:
            m = self.default()
            self.assertEqual(shared.kfgqpc_check("warsh", 3, m), {"hand": "here"})
            self.assertEqual(shared.kfgqpc_check("warsh", 3, m), {"hand": "here"})
        self.assertEqual(c.call_count, 1)   # once, as before

    def test_a_mushaf_that_is_not_the_default_is_never_served_it(self):
        """Broken input: a subclass (a test's own reading) and a Mushaf with other state read otherwise."""
        from mushaf_model.api import Mushaf

        class Mine(Mushaf):
            pass
        m = Mine()
        self.assertFalse(shared.plain(m))
        other = Mushaf()
        other.source = "elsewhere"
        self.assertFalse(shared.plain(other))
        self.assertTrue(shared.plain(self.default()))
        with self.unpatched(), mock.patch("checks.api.check", return_value={"hand": "mine"}):
            self.assertEqual(shared.kfgqpc_check("warsh", 2, m), {"hand": "mine"})


class Plan(unittest.TestCase):
    """`ahead_checks`: one job per check asked for, shared by the jobs that read it, nothing for a check nobody asked for."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "test_checks.json"
        p = mock.patch.object(T, "CHECKS", self.file)
        p.start()
        self.addCleanup(p.stop)

    def asks(self, asks, seconds=None):
        self.file.write_text(json.dumps({"asks": asks, "seconds": seconds or {}}), encoding="utf-8")

    def test_each_check_is_one_job_whoever_reads_it(self):
        self.asks({"tests.test_a.A.t1": [["warsh", 2], ["susi", 2]], "tests.test_b.B.t1": [["warsh", 2]],
                   "tests.test_b.B.t2": [["qalun", 4]]}, {"warsh:2": 6.0, "susi:2": 5.0, "qalun:4": 4.0})
        todo = [T.Job("test_a", None, 1.0), T.Job("test_b", ["tests.test_b.B.t2"], 1.0), T.Job("test_c", None, 1.0)]
        on_check = T.ahead_checks(todo, "tests", 4, [0, 0.0, 0.0], {})
        self.assertTrue(callable(on_check))
        keys = sorted(k for j in todo if j.check for k in j.check)
        self.assertEqual(keys, [("qalun", 4), ("susi", 2), ("warsh", 2)])   # warsh 2 once, though two modules read it
        by = {j.module: j.needs for j in todo if not j.check}
        self.assertEqual(by["test_a"], {("warsh", 2), ("susi", 2)})
        self.assertEqual(by["test_b"], {("qalun", 4)})   # a shard reads only what its own tests asked for
        self.assertEqual(by["test_c"], frozenset())     # a module that asked for none waits for none
        self.assertTrue(all(j.weight > 100 for j in todo if j.check))   # the checks go first

    def test_no_record_no_check_jobs(self):
        """Broken input: no CHECKS file (a first run), a package that is not tests/, a record nothing in the run reads."""
        todo = [T.Job("test_a", None, 1.0)]
        self.assertIsNone(T.ahead_checks(todo, "tests", 4, [0, 0.0, 0.0], {}))
        self.asks({"tests.test_x.X.t": [["warsh", 2]]})
        self.assertIsNone(T.ahead_checks(todo, "tests", 4, [0, 0.0, 0.0], {}))   # test_x is not in this run
        self.assertIsNone(T.ahead_checks(todo, PKG, 4, [0, 0.0, 0.0], {}))
        self.assertEqual(todo[0].needs, frozenset())
        self.assertEqual(len(todo), 1)

    def test_the_record_keeps_what_ran_and_drops_what_no_longer_asks(self):
        self.asks({"tests.test_a.A.t1": [["warsh", 2]], "tests.test_a.A.t2": [["susi", 2]], "tests.test_z.Z.t": [["hafs", 1]]},
                  {"warsh:2": 5.0})
        T.save_checks({"tests.test_a.A.t1": [("warsh", 3)], "tests.test_a.A.t2": []}, {"warsh:3": 4.0},
                      {"tests.test_a.A.t1", "tests.test_a.A.t2"})
        asks, secs = T.load_checks()
        self.assertEqual(asks, {"tests.test_a.A.t1": [("warsh", 3)], "tests.test_z.Z.t": [("hafs", 1)]})
        self.assertEqual(secs, {"warsh:2": 5.0, "warsh:3": 4.0})


class Fork(unittest.TestCase):
    """The checks computed in forked children reach the jobs forked after them, and a dead check does not hold a job back."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        pkg = cls.tmp / PKG
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        (pkg / "test_reads.py").write_text(textwrap.dedent("""
            import unittest
            from tests import shared
            class R(unittest.TestCase):
                def test_has_it(self):
                    self.assertEqual(shared._pre.get(("fx", 1)), {"v": 1})
                def test_lacks_it(self):
                    self.assertNotIn(("fx", 2), shared._pre)
        """))
        sys.path.insert(0, str(cls.tmp))
        os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, [str(cls.tmp), os.environ.get("PYTHONPATH", "")]))

    @classmethod
    def tearDownClass(cls):
        import shutil
        sys.path.remove(str(cls.tmp))
        os.environ["PYTHONPATH"] = os.pathsep.join(os.environ["PYTHONPATH"].split(os.pathsep)[1:])
        for m in [m for m in sys.modules if m == PKG or m.startswith(PKG + ".")]:
            del sys.modules[m]
        shutil.rmtree(cls.tmp)

    def go(self, jobs, compute):
        """run_forked over `jobs` with `shared.compute_check` replaced by `compute` (the children inherit the patch); the
        modules' results by job, and what the parent kept."""
        got, info = [], {}
        mock.patch.dict(shared._pre, clear=True).start()
        self.addCleanup(mock.patch.stopall)

        def done(job, i, cpu, code, err):
            got.append((job.module, i["count"], code, err))

        def on_check(results, cpu):
            for key, r, secs in results:
                shared.preload(key, r)
        with mock.patch.object(shared, "compute_check", compute), contextlib.redirect_stdout(io.StringIO()):
            T.run_forked(jobs, 2, done, None, on_check)
        return got, dict(shared._pre)

    def test_a_job_forked_after_its_check_has_the_result(self):
        reads = T.Job("test_reads", [f"{PKG}.test_reads.R.test_has_it"], 1.0, PKG)
        reads.needs = frozenset({("fx", 1)})
        check = T.Job("", None, 1000.0, PKG, check=(("fx", 1),))
        got, pre = self.go([reads, check], lambda r, s: {"v": s})
        self.assertEqual(pre, {("fx", 1): {"v": 1}})
        self.assertEqual([(g[0], g[1], g[2]) for g in got], [("test_reads", 1, 0)], got)

    def test_a_job_forked_before_its_check_does_not(self):
        """Broken input: the same job with no `needs` is forked at once, with the check not in: the test sees none."""
        reads = T.Job("test_reads", [f"{PKG}.test_reads.R.test_has_it"], 5000.0, PKG)   # heavier: first in line
        check = T.Job("", None, 1000.0, PKG, check=(("fx", 1),))
        got, _ = self.go([reads, check], lambda r, s: {"v": s})
        self.assertEqual([g[2] for g in got], [1], got)   # it failed: the plain job had nothing to read

    def test_a_check_that_died_is_computed_by_nobody_and_holds_nobody(self):
        def dies(rawi, surah):
            raise RuntimeError("the check failed")
        reads = T.Job("test_reads", [f"{PKG}.test_reads.R.test_lacks_it"], 1.0, PKG)
        reads.needs = frozenset({("fx", 2)})
        check = T.Job("", None, 1000.0, PKG, check=(("fx", 2),))
        got, pre = self.go([reads, check], dies)
        self.assertEqual(pre, {})
        self.assertEqual([(g[0], g[1], g[2]) for g in got], [("test_reads", 1, 0)], got)


if __name__ == "__main__":
    unittest.main()
