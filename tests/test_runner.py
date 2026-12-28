"""The test runner (tools/test.py) tells "ran" from "skipped" and from "ran nothing".

Each check is run against a tiny throwaway package of test modules written to a temp dir (never the real suite), with
the broken input the check must catch: a module whose tests all skip, a module with no test, a skip tests/ci_skips.txt
does not list, an @expectedFailure test that passes, a module that dies, a `-k` that matches nothing, a test over its time.
"""
import contextlib
import importlib
import io
import shutil
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

from tools import test as T

PKG = "fx_runner_pkg"
MODULES = {
    "test_slow": """
        import time, unittest
        def burn(s):
            t = time.process_time() + s
            while time.process_time() < t: pass
        class A(unittest.TestCase):
            @classmethod
            def setUpClass(cls): burn(0.08)
            def test_burns(self): burn(0.08)
            def test_quick(self): pass
    """,
    "test_ok": """
        import unittest
        class A(unittest.TestCase):
            def test_a(self): pass
            def test_b(self): pass
    """,
    "test_mixed": """
        import unittest
        class A(unittest.TestCase):
            def test_a(self): pass
            @unittest.skip("no books")
            def test_b(self): pass
    """,
    "test_allskip": """
        import unittest
        @unittest.skip("no books")
        class A(unittest.TestCase):
            def test_a(self): pass
            def test_b(self): pass
    """,
    "test_fixtureskip": """
        import unittest
        class A(unittest.TestCase):
            @classmethod
            def setUpClass(cls): raise unittest.SkipTest("no rows")
            def test_a(self): pass
    """,
    "test_empty": """
        import unittest
        def helper(): pass
    """,
    "test_xpass": """
        import unittest
        class A(unittest.TestCase):
            def test_a(self): pass
            @unittest.expectedFailure
            def test_b(self): pass
    """,
    "test_xfail": """
        import unittest
        class A(unittest.TestCase):
            def test_a(self): pass
            @unittest.expectedFailure
            def test_b(self): self.fail("known")
    """,
    "test_dies": """
        import os, unittest
        class A(unittest.TestCase):
            def test_a(self): os._exit(7)
    """,
    "test_fails": """
        import unittest
        class A(unittest.TestCase):
            def test_a(self): self.fail("broken on purpose")
    """,
}


def go(names, allowed=None, jobs=2, times=None, slow=None):
    """(exit status, what the runner printed) for the throwaway modules `names`."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), mock.patch.object(T, "warm"):
        code = T.execute(names, jobs, allowed=allowed, pkg=PKG, times={} if times is None else times, slow=slow)
    return code, out.getvalue()


class Runner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        pkg = cls.tmp / PKG
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        for name, src in MODULES.items():
            (pkg / f"{name}.py").write_text(textwrap.dedent(src))
        sys.path.insert(0, str(cls.tmp))
        importlib.invalidate_caches()

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(str(cls.tmp))
        for m in [m for m in sys.modules if m == PKG or m.startswith(PKG + ".")]:
            del sys.modules[m]
        shutil.rmtree(cls.tmp)

    def test_a_passing_module_is_ok(self):
        code, out = go(["test_ok"])
        self.assertEqual(code, 0, out)
        self.assertIn("total: 2 tests ran, 0 skipped, 0 expected failures", out)

    def test_a_failing_module_fails_and_its_output_is_shown(self):
        code, out = go(["test_ok", "test_fails"])
        self.assertEqual(code, 1, out)
        self.assertIn("broken on purpose", out)
        self.assertIn("FAILED: test_fails", out)

    def test_a_module_that_dies_fails(self):
        code, out = go(["test_dies"])
        self.assertEqual(code, 1, out)
        self.assertIn("DIED with no result (exit status 7)", out)

    def test_module_where_every_test_skips_fails(self):
        code, out = go(["test_allskip"])
        self.assertEqual(code, 1, out)
        self.assertIn("NOTHING RAN", out)
        self.assertIn("(2 skipped, 0 expected failures)", out)
        self.assertIn("total: 0 tests ran, 2 skipped", out)

    def test_module_with_no_test_fails(self):
        code, out = go(["test_empty"])
        self.assertEqual(code, 1, out)
        self.assertIn("NOTHING RAN: the module selects no test", out)

    def test_a_skipped_fixture_counts_as_nothing_ran(self):
        code, out = go(["test_fixtureskip"])
        self.assertEqual(code, 1, out)
        self.assertIn("NOTHING RAN", out)
        self.assertIn("test_fixtureskip.A: setUpClass", out)

    def test_a_skip_in_a_module_that_ran_is_reported_not_failed(self):
        code, out = go(["test_mixed"])
        self.assertEqual(code, 0, out)
        self.assertIn("   1 tests (1 skipped, 0 expected failures)", out)
        self.assertIn("total: 1 tests ran, 1 skipped, 0 expected failures", out)
        self.assertIn("no books (1)", out)           # the reason, its count,
        self.assertIn("test_mixed.A: test_b", out)   # then the test

    def test_strict_fails_an_unlisted_skip(self):
        code, out = go(["test_mixed"], allowed=set())
        self.assertEqual(code, 1, out)
        self.assertIn("UNLISTED SKIP", out)
        self.assertIn("test_mixed.A.test_b", out)
        self.assertIn("FAILED: test_mixed", out)

    def test_strict_passes_a_listed_skip(self):
        code, out = go(["test_mixed"], allowed={"test_mixed.A.test_b"})
        self.assertEqual(code, 0, out)

    def test_strict_lets_a_module_that_only_skips_listed_tests_pass(self):
        allowed = {"test_allskip.A.test_a", "test_allskip.A.test_b"}
        code, out = go(["test_allskip"], allowed=allowed)
        self.assertEqual(code, 0, out)
        self.assertIn("NOTHING RAN (skips listed)", out)
        code, out = go(["test_fixtureskip"], allowed={"test_fixtureskip.A.setUpClass"})
        self.assertEqual(code, 0, out)

    def test_strict_still_fails_a_module_with_no_test_though_a_skip_is_listed_elsewhere(self):
        code, out = go(["test_empty"], allowed={"test_allskip.A.test_a"})
        self.assertEqual(code, 1, out)
        self.assertIn("NOTHING RAN", out)

    def test_a_listed_test_that_did_not_skip_is_only_a_note(self):
        code, out = go(["test_ok"], allowed={"test_ok.A.test_a"})
        self.assertEqual(code, 0, out)
        self.assertIn("note: 1 tests listed in tests/ci_skips.txt did not skip", out)

    def test_an_unexpected_success_fails(self):
        code, out = go(["test_xpass"])
        self.assertEqual(code, 1, out)
        self.assertIn("UNEXPECTED SUCCESS", out)
        self.assertIn("test_xpass.A.test_b", out)

    def test_an_expected_failure_passes_and_is_listed_by_name(self):
        code, out = go(["test_xfail"])
        self.assertEqual(code, 0, out)
        self.assertIn("(0 skipped, 1 expected failures)", out)
        self.assertIn("total: 2 tests ran, 0 skipped, 1 expected failures", out)
        self.assertIn("test_xfail.A.test_b", out)

    def test_the_longest_of_last_time_starts_first(self):
        _, out = go(["test_ok", "test_mixed"], jobs=1, times={"test_ok": 1.0, "test_mixed": 9.0})
        self.assertLess(out.index("test_mixed"), out.index("test_ok"), out)
        _, out = go(["test_ok", "test_mixed"], jobs=1, times={"test_ok": 9.0, "test_mixed": 1.0})
        self.assertLess(out.index("test_ok"), out.index("test_mixed"), out)


    def test_a_test_over_its_time_fails_and_is_named(self):
        with mock.patch.object(T, "LIMIT", 0.05):
            code, out = go(["test_ok", "test_slow"])
            self.assertEqual(code, 1, out)
            self.assertIn("TOO SLOW", out)
            for of in ("test_slow.A.test_burns 0.", "test_slow.A.setUpClass 0."):
                self.assertIn(of, out)
            self.assertNotIn("test_slow.A.test_quick", out)   # (what came before a test is not the test's)
            self.assertIn("FAILED: test_slow", out)
            may = {"test_slow.A.test_burns": 60.0, "test_slow.A.setUpClass": 60.0}
            self.assertEqual(go(["test_slow"], slow=may)[0], 0)
            code, out = go(["test_slow"], slow=may | {"test_slow.A.test_burns": 0.05})   # listed, and grown past its line
            self.assertEqual(code, 1, out)
            self.assertNotIn("setUpClass", out)


class Selection(unittest.TestCase):
    def run_main(self, *argv):
        out, ran = io.StringIO(), []
        with contextlib.redirect_stdout(out), mock.patch.object(T, "execute", lambda names, *a, **k: ran.extend(names) or 0):
            return T.main(list(argv)), out.getvalue(), ran

    def test_k_that_matches_nothing_exits_1(self):
        code, out, ran = self.run_main("-k", "zz_no_such_module")
        self.assertEqual((code, ran), (1, []), out)
        self.assertIn("0 modules", out)

    def test_a_module_name_that_does_not_exist_exits_1(self):
        code, out, ran = self.run_main("test_zz_no_such_module")
        self.assertEqual((code, ran), (1, []), out)
        self.assertIn("no such test module", out)

    def test_names_and_k_select(self):
        self.assertEqual(self.run_main("test_runner")[2], ["test_runner"])
        self.assertEqual(self.run_main("-k", "test_runner")[2], ["test_runner", "test_runner_checks"])


class SlowList(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(T.read_slow_list("# a\n4 mod.A.test_x  # why\n\n2.5  mod.import\n"),
                         {"mod.A.test_x": 4 * T.SLACK, "mod.import": 2.5 * T.SLACK})
        for broken in ("mod.A.test_x", "0 mod.A.test_x", "x mod.A.test_x", "4 mod.A.test_x y", "4 a.B.c\n5 a.B.c", "4"):
            with self.assertRaises(ValueError, msg=broken):
                T.read_slow_list(broken)

    def test_slow_names_tests_that_exist(self):
        every = {p.stem for p in (T.ROOT / "tests").glob("test_*.py")}
        gone = lambda ids: [i for i in SkipList.problems({i for i in ids if i.rpartition(".")[2] not in ("import", "setUpClass")})
                            ] + [i for i in ids if i.split(".")[0] not in every]
        self.assertEqual(gone(T.read_slow_list(T.SLOW.read_text(encoding="utf-8"))), [])
        self.assertEqual(gone(["test_runner.SlowList.test_pars"]), ["test_runner.SlowList.test_pars"])
        self.assertEqual(gone(["test_no_module.import"]), ["test_no_module.import"])


class SkipList(unittest.TestCase):
    def test_parse(self):
        text = "# books/ is absent\nmod.A.test_x\n\n  mod.A.test_y   # trailing\n#mod.B.test_z\n"
        self.assertEqual(T.read_skip_list(text), {"mod.A.test_x", "mod.A.test_y"})

    @staticmethod
    def problems(ids):
        """Each id that is not `module.Class.test` of a test module (or `module.Class.setUpClass`) in tests/."""
        import ast
        bad = []
        for i in sorted(ids):
            parts = i.split(".")
            path = T.ROOT / "tests" / f"{parts[0]}.py"
            if len(parts) != 3 or not path.exists():
                bad.append(i)
                continue
            classes = {n.name: n for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(n, ast.ClassDef)}
            cls = classes.get(parts[1])
            if cls is None or parts[2] not in {n.name for n in cls.body if isinstance(n, ast.FunctionDef)}:
                bad.append(i)
        return bad

    def test_ci_skips_names_tests_that_exist(self):
        ids = T.read_skip_list(T.CI_SKIPS.read_text(encoding="utf-8"))
        self.assertTrue(ids, "tests/ci_skips.txt lists nothing")
        self.assertEqual(self.problems(ids), [])

    def test_a_misspelt_id_is_caught(self):
        real = "test_runner.SkipList.test_parse"
        self.assertEqual(self.problems({real}), [])
        for broken in ("test_runner.SkipList.test_pars", "test_runner.NoClass.test_parse", "test_no_module.A.test_x",
                       "test_runner.test_parse"):
            self.assertEqual(self.problems({broken}), [broken], broken)


if __name__ == "__main__":
    unittest.main()
