"""tools/ship.py: its steps and what stops them; what holds back a push and what CI reads; and what `render.pack prove` proves."""
import contextlib
import io
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import yaml

from mushaf_core import reach
from render import pack as K
from tools import recorded as R
from tools import ship as S
from tools import test as T


class Steps(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = mock.patch.object(S, "LOGS", Path(d.name))
        p.start()
        self.addCleanup(p.stop)
        self.s = S.Steps()

    def cmd(self, code):
        return lambda _: (self.s.sh(f"c{id(code)}", [sys.executable, "-c", code])[0], "")

    def run_steps(self, steps):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.s.run(steps)

    def test_each_waits_for_what_it_needs(self):
        got = self.run_steps({"b": (("a",), lambda done: (done["a"] + 1, "")), "a": ((), lambda _: (1, "")), "c": (("a", "b"), lambda d: (d["b"], ""))})
        self.assertEqual((got, self.s.failed), ({"a": 1, "b": 2, "c": 2}, None))

    def test_a_failure_stops_the_run(self):
        t = time.time()
        got = self.run_steps({"long": ((), self.cmd("import time; time.sleep(60)")), "bad": ((), self.cmd("import sys; print('why'); sys.exit(3)")),
                              "next": (("bad",), lambda _: (1, ""))})
        self.assertLess(time.time() - t, 30)   # (the long one was killed)
        self.assertEqual(got, {})
        self.assertIn("why", self.s.failed)

    def test_a_fault_of_a_steps_own_stops_the_run(self):
        self.run_steps({"a": ((), lambda _: 1 / 0)})
        self.assertIn("ZeroDivisionError", self.s.failed)

    def test_a_step_that_can_never_run_fails(self):
        self.run_steps({"a": (("z",), lambda _: (1, ""))})
        self.assertIn("never ran: a", self.s.failed)

    def test_an_exit_status_that_is_expected(self):
        self.assertEqual(self.s.sh("x", [sys.executable, "-c", "raise SystemExit(1)"], ok=(0, 1))[0], 1)


class Priority(unittest.TestCase):
    """Under `--accept` the tests wait for the report and KFGQPC's check: those then share the cores with the packs."""

    def niced(self, steps, name):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "LOGS", Path(d)):
            return int(steps.sh(name, [sys.executable, "-c", "import os; print(os.nice(0))"])[1])

    def test_what_the_tests_wait_for_goes_first(self):
        self.assertGreater(self.niced(S.Steps(), "report"), self.niced(S.Steps(), "packs"))
        s = S.Steps(["report"])
        self.assertEqual(self.niced(s, "report"), self.niced(s, "packs"))

    def test_accept_asks_for_it(self):
        for argv, want in ((["--accept"], {"report", "kfgqpc"}), ([], set())):
            with mock.patch.object(S, "Steps", side_effect=RuntimeError) as made, self.assertRaises(RuntimeError), \
                    mock.patch.object(S.os, "sched_setaffinity", create=True):
                S.main(argv)
            self.assertEqual(set(made.call_args.args[0]), want)


class Parts(unittest.TestCase):
    """tools/recorded.py check --part: CI's jobs read every row between them, each once."""

    def test_the_parts_are_the_whole(self):
        pairs = [(f"r{i}", s) for i in range(20) for s in range(1, 115)]
        parts = [R.part_of(pairs, f"{n}/10", lambda p: 300 - p[1]) for n in range(1, 11)]
        self.assertEqual(sorted(p for x in parts for p in x), sorted(pairs))
        work = [sum(300 - s for _, s in x) for x in parts]
        self.assertLess(max(work), 1.1 * min(work))
        with self.assertRaises(SystemExit):
            R.part_of(pairs, "11/10", len)


class BeforePush(unittest.TestCase):
    """What holds back a push, and that CI runs the rest."""
    ALL = ["test_a", "test_b", "test_c", "test_d"]

    def pick(self, changed, frozen=(), private=(), secs=None, closure=lambda n: set(), source=lambda n, _='': _):
        return T.select_before_push(self.ALL, secs or {}, changed, set(frozen), set(private), closure,
                                    lambda n: source(n, ""))

    def test_frozen_within_the_budget_shortest_first(self):
        self.assertEqual(self.pick([], frozen=["test_a", "test_b"], secs={"test_a": 59.0, "test_b": 2.0}), ["test_b"])

    def test_what_the_edit_touches(self):
        imports = {"test_c": {"render.page"}}.get
        self.assertEqual(self.pick(["render/page.py", "tests/test_d.py"], closure=lambda n: imports(n, set())), ["test_c", "test_d"])
        self.assertEqual(self.pick(["tools/check.py"], source={"test_b": "from tools import book, check as C\n", "test_c": "check\n"}.get), ["test_b"])
        self.assertEqual(self.pick(["data/farsh_text/002.yaml"], private=["test_a"]), ["test_a"])
        self.assertEqual(self.pick(["mushaf_model/hamz.py"], private=["test_a"]), [])

    def test_ci_runs_every_test_and_the_whole_record(self):
        ci = yaml.safe_load((S.ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))["jobs"]
        runs = {k: [s.get("run", "") for s in j["steps"]] for k, j in ci.items()}
        self.assertIn("python tools/test.py -j 4 --strict", runs["python"])
        parts = ci["record"]["strategy"]["matrix"]["part"]
        self.assertEqual(parts, list(range(1, len(parts) + 1)))
        self.assertTrue(any(f"recorded.py check --part ${{{{ matrix.part }}}}/{len(parts)} " in r for r in runs["record"]))


class PageViews(unittest.TestCase):
    def test_every_changed_view_is_written(self):
        changed = [[r, p] for p in range(1, 24) for r in ("hafs", "warsh")[:1 + p % 2]]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "ROOT", Path(d)):
            (Path(d) / "build/page/madinah15").mkdir(parents=True)
            for r, p in changed[:-1]:   # (the last one has no view: not written)
                (Path(d) / f"build/page/madinah15/{r}_p{p:03}.json").touch()
            cs = S.page_views(changed)
            self.assertEqual(S.page_views([]), [])
        self.assertLessEqual(len(cs), 5)
        written = {(r, p) for c in cs for r in c[c.index("--ruwat") + 1:-1] for p in c[c.index("--page") + 1:c.index("--ruwat")]}
        self.assertLessEqual({tuple(x) for x in changed[:-1]}, written)
        self.assertEqual(len([p for c in cs for p in c[c.index("--page") + 1:c.index("--ruwat")]]), 23)


class Called(unittest.TestCase):
    """What is hashed to say the proof or the vectors are out of date holds every helper, at any depth."""

    def test_a_change_to_a_helper_is_seen(self):
        def other(*_):
            return None
        for name in ("wajh_index", "_first_diff", "violated"):
            proof, vec = K._proof_code(), K._sources("vectors")
            other.__module__, other.__name__ = K.__name__, name
            with mock.patch.object(K, name, other):
                self.assertNotEqual(K._proof_code(), proof, name)
                if name != "_first_diff":   # (the vectors do not compare)
                    self.assertNotEqual(K._sources("vectors"), vec, name)
            self.assertEqual(K._proof_code(), proof)

    def test_the_build_is_not_the_proof(self):
        for fns in ((K.vectors,), (K._prove_job,)):
            self.assertNotIn(K.build_page, K._called(*fns))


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

    def test_draws(self):
        """Fewer draws only for a page that came back as it was proved, and none spared when the proof itself changed."""
        units = {f"hafs:{p}": {"lines": set(), "got": g} for p, g in (
            (1, {"proved": True, "same": True}), (2, {"proved": False, "same": True}), (3, {"proved": False, "same": False}), (4, {"proved": False}))}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(K, "OUT", Path(d)):
            def draws(code):
                (Path(d) / "made.json").write_text(json.dumps({"prove": code}))
                return {p: n for ps, n in K.split_draws(reach.State({}, {}, units), "hafs", [1, 2, 3, 4], 20) for p in ps}
            self.assertEqual(draws(K._proof_code()), {1: 20, 2: 5, 3: 20, 4: 20})
            self.assertEqual(draws("another"), {1: 20, 2: 20, 3: 20, 4: 20})


if __name__ == "__main__":
    unittest.main()
