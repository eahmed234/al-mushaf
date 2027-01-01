"""tools/ship.py: its steps and what stops them, the ledger's verdict, and where a run ends: at a moved
reading that is not accepted, at a lost ruling or a problem of the report, or after every step."""
import contextlib
import io
import json
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from mushaf_core.paths import ROOT
from render import madd_data as D
from tools import ship as S


def logs(test):
    """S.LOGS in a folder of the test's own."""
    d = tempfile.TemporaryDirectory()
    test.addCleanup(d.cleanup)
    p = mock.patch.object(S, "LOGS", Path(d.name))
    p.start()
    test.addCleanup(p.stop)
    return Path(d.name)


class Steps(unittest.TestCase):
    def setUp(self):
        logs(self)
        self.s = S.Steps()

    def cmd(self, name, code):
        return lambda: self.s.sh(name, [sys.executable, "-c", code])[1]

    def run_steps(self, steps):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.s.run(steps)

    def test_each_waits_for_what_it_needs(self):
        order = []
        step = lambda n, wait=0.0: lambda: (time.sleep(wait), order.append(n))[0]  # noqa: E731
        ok = self.run_steps({"c": (("a", "b"), step("c")), "b": (("a",), step("b")), "a": ((), step("a", 0.05))})
        self.assertEqual((ok, order, self.s.failed), (True, ["a", "b", "c"], None))

    def test_a_failure_stops_the_run(self):
        after = []
        t = time.time()
        ok = self.run_steps({"long": ((), self.cmd("long", "import time; time.sleep(60)")),
                             "bad": ((), self.cmd("bad", "import sys; print('why'); sys.exit(3)")),
                             "next": (("bad",), lambda: after.append(1))})
        self.assertLess(time.time() - t, 30)   # (the long one was killed)
        self.assertEqual((ok, after), (False, []))
        self.assertIn("why", self.s.failed)

    def test_a_fault_of_a_steps_own_stops_the_run(self):
        self.assertFalse(self.run_steps({"a": ((), lambda: 1 / 0)}))
        self.assertIn("ZeroDivisionError", self.s.failed)

    def test_a_step_that_can_never_run_fails(self):
        self.assertFalse(self.run_steps({"a": (("z",), lambda: None)}))
        self.assertIn("never ran: a", self.s.failed)

    def test_an_exit_status_that_is_expected(self):
        self.assertEqual(self.s.sh("x", [sys.executable, "-c", "raise SystemExit(1)"], ok=(0, 1))[0], 1)


class Ledger(unittest.TestCase):
    """A ruling read off a page that no longer holds stops the run, or is shown where moved readings wait to be accepted."""
    LOST = "LOST idah 141 n1: was holds, now differs\nchecks.ledger: FAILED: 1 difference(s) from data/ledger (2280 rulings hold)\n"

    def test_all_hold(self):
        why, line = S.ledger_verdict(0, "idah: 484 rulings\nchecks.ledger: OK: 3320 rulings, 2281 hold, as data/ledger has them\n", False)
        self.assertEqual((why, line), (None, "checks.ledger: OK: 3320 rulings, 2281 hold, as data/ledger has them"))

    def test_a_lost_ruling_stops_the_run(self):
        why, _ = S.ledger_verdict(1, self.LOST, False)
        self.assertIn("LOST idah 141 n1", why)

    def test_a_lost_ruling_is_shown_with_the_words_that_moved(self):
        why, line = S.ledger_verdict(1, self.LOST, True)
        self.assertIsNone(why)
        self.assertIn("LOST idah 141 n1", line)

    def test_any_other_failure_stops_the_run_even_then(self):
        for out in ("Traceback (most recent call last):\nKeyError: 'x'\n",
                    "checks.ledger: FAILED: 1 difference(s) from data/ledger (2281 rulings hold)\n",
                    "LOST idah 141 n1: was holds, now differs\nTraceback (most recent call last):\n"):
            self.assertIsNotNone(S.ledger_verdict(1, out, True)[0], out)


class Web(unittest.TestCase):
    """Web's tests leave to CI what their cache does not answer, and the step's line says what."""

    OUT = "web pages: 17 units from cache, 1 with a few pages drawn here (3 items), 2 left to CI: views, madd\nℹ tests 600\nℹ fail 0\n"

    def run_web(self, pages, out):
        s, got = S.Steps(), []
        web = S.other_steps(s, "py", False, True, pages)["web"][1]
        with mock.patch.dict(S.os.environ, {S.PAGES_ENV: "cached"}), \
                mock.patch.object(s, "sh", lambda name, cmd, cwd=None, ok=(0,), env=None: (got.append(env.get(S.PAGES_ENV)), (0, out))[1]):
            try:
                return got, web()
            except S.Failed:
                return got, s.failed

    def test_the_switch_and_the_line(self):
        logs(self)
        got, line = self.run_web(False, self.OUT)
        self.assertEqual(got, ["cached"])
        self.assertIn("2 left to CI: views, madd", line)
        got, line = self.run_web(True, self.OUT)
        self.assertEqual(got, [None])   # (the variable of the shell that ran ship is not passed on)
        self.assertIn("no page left to CI", line)
        # broken input: a run that does not say what it left
        logs(self)
        self.assertIn("no `web pages:` line", self.run_web(False, "ℹ fail 0\n")[1])

    def test_the_variable_is_the_one_webs_tests_read(self):
        ts = (ROOT / "web/test/corpus.ts").read_text(encoding="utf-8")
        self.assertIn(f'env.{S.PAGES_ENV} === "cached"', ts)


class Build(unittest.TestCase):
    """`./mushaf build`'s lines: every page layout's, and a wrong reading, a stop's fault or a problem of the madd data in any
    stops the run."""

    @staticmethod
    def output(layout, wrong=0, faults=0, madd=0, detail=()):
        return "\n".join([f"{layout}: 20 ruwāt, 604 pages each, in 90 s",
                          f"proof: 100 readings and row combinations compared, 2 refused by both, {wrong} wrong", *detail,
                          f"stops: 4 pages of each rāwī read again from whole passages, {faults} faults",
                          f"madd: 12080 pages placed again, {madd} problems"]) + "\n"

    def test_every_layout_is_shown(self):
        why, line = S.build_verdict(0, "".join(map(self.output, S.LAYOUTS)))
        self.assertIsNone(why)
        self.assertEqual([x.strip().split(" ")[0:2] for x in line.splitlines()],
                         [[f"{name}:", f"{k}:"] for name in S.LAYOUTS for k in ("proof", "stops", "madd")])

    def test_any_layout_stops_the_run(self):
        rest = self.output("indopak15")
        good = self.output("madinah15") + self.output("indopak16") + rest
        for code, out, said in (
                (1, good + self.output("indopak13", wrong=1, detail=["  warsh p9: wrong"]), "indopak13: proof:"),
                (1, self.output("madinah15", faults=3) + self.output("indopak13") + self.output("indopak16") + rest, "madinah15: stops:"),
                (1, self.output("madinah15", madd=2) + self.output("indopak13") + self.output("indopak16") + rest, "madinah15: madd: 12080 pages placed again, 2 problems"),
                (0, good + self.output("indopak13").replace("madd:", "map:"), "indopak13: no madd: line"),
                (0, good, "indopak13: no proof: line"),
                (0, self.output("madinah15") + self.output("indopak13") + rest, "indopak16: no proof: line"),
                (0, self.output("madinah15") + self.output("indopak13") + self.output("indopak16"), "indopak15: no proof: line"),
                (0, good + "indopak13: 20 ruwāt, 847 pages each, in 90 s\n", "indopak13: no stops: line"),
                (1, good + self.output("indopak13") + "panicked\n", "status 1")):
            why, _ = S.build_verdict(code, out)
            self.assertIsNotNone(why, out)
            self.assertIn(said, why)
        self.assertIn("warsh p9: wrong", S.build_verdict(1, good + self.output("indopak13", wrong=1, detail=["  warsh p9: wrong"]))[0])

    def test_the_layouts_are_the_engines(self):
        rs = (ROOT / "engine/src/layout.rs").read_text(encoding="utf-8")
        engine = re.findall(r'"(\w+)"', re.search(r"pub const LAYOUTS: \[&str; \d+\] = \[(.*)\];", rs)[1])
        ts = (ROOT / "web/scripts/site_files.ts").read_text(encoding="utf-8")
        web = re.findall(r'"(\w+)"', re.search(r"export const LAYOUTS = \[(.*)\] as const;", ts)[1])
        for name, got in (("tools/ship.py", S.LAYOUTS), ("render/madd_data.py", D.LAYOUTS), ("web/scripts/site_files.ts", web)):
            self.assertEqual(list(got), engine, name)


class Run(unittest.TestCase):
    """Where `main` ends, with the report and the ledger of a run given (no command is run)."""

    def go(self, *argv, moved=(), problems=(), ledger=(0, "checks.ledger: OK\n"), changed=()):
        """(exit status, what it printed, whether moved readings were to be taken: None where the rest was not run).
        `self.site`, `self.pages`: whether the site was to be built, and every page of it drawn. `changed`: the files of
        what the site is made of that the change touches (`unbuilt`)."""
        changed = None if changed is None else list(changed)
        d = logs(self)
        (d / "report.log").write_text("THE REPORT\n", encoding="utf-8")
        ran = []

        def first(steps, py, found):
            found["report"] = {"record": {"moved": list(moved)}, "problems": list(problems)}
            found["ledger"] = ledger
            return {"report": ((), lambda: None)}

        def other(steps, py, take, site, pages):
            ran.append((take, site, pages))
            return {"rest": ((), lambda: None)}
        out = io.StringIO()
        with mock.patch.object(S, "first_steps", first), mock.patch.object(S, "other_steps", other), \
                mock.patch.object(S, "unbuilt", lambda: changed), \
                mock.patch.object(S.os, "sched_setaffinity", create=True), contextlib.redirect_stdout(out):
            code = S.main(list(argv))
        take, self.site, self.pages = ran[0] if ran else (None, None, None)
        return code, out.getvalue(), take

    def test_nothing_moved(self):
        code, out, take = self.go()
        self.assertEqual((code, take, self.site), (0, False, False), out)

    def test_without_the_site_a_change_it_reads_is_named(self):
        code, out, _ = self.go(changed=["data/statements/stop_ends.yaml"])
        self.assertEqual(code, 0, out)
        self.assertIn("Not run (no --site)", out)
        self.assertIn("data/statements/stop_ends.yaml", out)
        self.assertNotIn("Not run", self.go()[1])                   # nothing the site reads changed
        self.assertNotIn("Not run", self.go("--site", changed=["web/src/paint.ts"])[1])   # they ran
        self.assertIn("Not run (no --site)", self.go(changed=None)[1])   # git cannot say: it is said anyway

    def test_the_notice_names_three_files_and_counts_the_rest(self):
        note = S.site_notice([f"data/statements/{n}.yaml" for n in "abcde"])
        self.assertIn("a.yaml, data/statements/b.yaml, data/statements/c.yaml and 2 more", note)
        self.assertEqual(S.site_notice([]), "")

    def test_the_site_when_it_is_asked_for(self):
        code, out, take = self.go("--site")
        self.assertEqual((code, take, self.site, self.pages), (0, False, True, False), out)
        code, out, take = self.go("--site", "--pages")
        self.assertEqual((code, self.site, self.pages), (0, True, True), out)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.go("--pages")   # (broken input: no site to draw the pages of)

    def test_a_moved_reading_is_shown_and_the_run_ends(self):
        code, out, take = self.go(moved=["qalun:108"], ledger=(1, Ledger.LOST))
        self.assertEqual((code, take), (2, None), out)
        for words in ("THE REPORT", "LOST idah 141 n1", "--accept"):
            self.assertIn(words, out)

    def test_accepted_it_is_taken(self):
        code, out, take = self.go("--accept", moved=["qalun:108"])
        self.assertEqual((code, take), (0, True), out)

    def test_a_lost_ruling_stops_an_accepted_run_before_the_record_is_taken(self):
        code, out, take = self.go("--accept", moved=["qalun:108"], ledger=(1, Ledger.LOST))
        self.assertEqual((code, take), (1, None), out)
        self.assertIn("LOST idah 141 n1", out)

    def test_a_problem_of_the_report_stops_the_run(self):
        for argv, moved in (((), []), (("--accept",), ["qalun:108"])):
            code, out, take = self.go(*argv, moved=moved, problems=[{"check": "farsh_text"}])
            self.assertEqual((code, take), (1, None), out)


class Graph(unittest.TestCase):
    """What the steps wait for."""

    SITE = {"built tests", "build", "shawahid", "reconciled", "shapes", "typecheck", "assets", "web"}

    def needs(self, take, site):
        return {n: set(needs) for n, (needs, _) in S.other_steps(S.Steps(), sys.executable, take, site).items()}

    def test_every_need_is_a_step(self):
        for take in (False, True):
            for site in (False, True):
                g = self.needs(take, site)
                self.assertEqual({n for needs in g.values() for n in needs} - set(g), set(), (take, site))

    def test_the_tests_read_the_record_after_it_is_taken(self):
        for site in (False, True):
            self.assertIn("take", self.needs(True, site)["tests"])
            self.assertNotIn("take", self.needs(False, site))

    def test_the_site(self):
        with_it, without = self.needs(False, True), self.needs(False, False)
        self.assertEqual(set(with_it) - set(without), self.SITE)
        self.assertEqual(with_it["assets"], {"build", "shawahid"})

    @staticmethod
    def wrong(g):
        """What a graph of the site's steps (name → needs) waits for wrongly."""
        out = []
        if "shapes" not in g["web"]:
            out.append("web's tests read the shapes")
        if "build" not in g["built tests"]:
            out.append("the built tests read the build")
        if g["tests"] - {"take"}:
            out.append("the other tests start at once")
        if "take" in g and "data" not in g["take"]:
            out.append("the record is taken of data that is checked")
        if "take" in g and not ("take" in g["tests"] and "take" in g["built tests"]):
            out.append("the tests read the record")
        return out

    def test_what_waits_for_what(self):
        for take in (False, True):
            self.assertEqual(self.wrong(self.needs(take, True)), [])
        g = self.needs(True, True)
        for step, less, more in (("web", "shapes", None), ("built tests", "build", None), ("tests", None, "build"),
                                 ("take", "data", None), ("tests", "take", None), ("built tests", "take", None)):
            bad = {**g, step: (g[step] - {less}) | ({more} if more else set())}
            self.assertTrue(self.wrong(bad), (step, less, more))

    def commands(self, site):
        """name → the command words of each step that runs one command."""
        got = {}
        s = S.Steps()
        steps = S.other_steps(s, "py", False, site)
        with mock.patch.object(s, "sh", lambda name, cmd, cwd=None, ok=(0,): (got.setdefault(n, list(map(str, cmd))), (0, ""))[1]):
            for n in ("tests", "built tests", "data", "quotes", "kfgqpc"):
                if n in steps:
                    steps[n][1]()
        return got

    def test_the_report_has_the_audit(self):
        """`report` runs tools/check.py --ship, which audits what the record check reads, and its line gives the verdict."""
        s, found, ran = S.Steps(), {}, []
        rep = {"record": {"moved": []}, "problems": [], "audit": "2280 rows audited: none"}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "REPORT", Path(d) / "report.json"), \
                mock.patch.object(s, "sh", lambda name, cmd, cwd=None, ok=(0,): (ran.append(cmd), S.REPORT.write_text(json.dumps(rep)), (0, ""))[2]):
            line = S.first_steps(s, "py", found)["report"][1]()
        self.assertEqual((ran, found["report"]), ([["py", "tools/check.py", "--ship"]], rep))
        self.assertIn("2280 rows audited: none", line)

    def test_what_the_report_leaves_out_has_its_step(self):
        for site in (False, True):
            got = self.commands(site)
            self.assertEqual(got["data"][-1], "check")
            self.assertEqual(got["quotes"], ["py", "-m", "checks.book_quotes"])
            self.assertEqual(got["kfgqpc"], ["py", "-m", "checks.api", "--all", "--jobs", str(S.CORES)])

    def test_a_failed_kfgqpc_says_how_to_read_it(self):
        logs(self)
        s = S.Steps()
        kfgqpc = S.other_steps(s, "py", False, False)["kfgqpc"][1]
        with mock.patch.object(s, "sh", return_value=(1, "checks.api failed: 1 open, 0 stale\n")), self.assertRaises(S.Failed):
            kfgqpc()
        for words in ("1 open", "checks.usul_debt", "build/usul_debt.md"):
            self.assertIn(words, s.failed)

    def test_every_module_runs_once_and_those_of_the_build_after_it(self):
        got = self.commands(True)
        early, late = got["tests"][2:], got["built tests"][2:]
        every = sorted(p.stem for p in (ROOT / "tests").glob("test_*.py"))
        self.assertEqual(sorted(early + late), every)
        self.assertEqual(self.commands(False)["tests"], ["py", "tools/test.py"])
        skips = (ROOT / "tests/ci_skips.txt").read_text(encoding="utf-8")
        self.assertEqual(built_too_early(skips, early), [])
        self.assertEqual(built_too_early(skips, early + ["test_madd_data"]), ["test_madd_data"])


def built_too_early(skips: str, early: list) -> list:
    """The modules of `early` that tests/ci_skips.txt lists under a heading naming build/: they read the build."""
    out, build, heading = set(), False, True
    for line in skips.splitlines():
        if line.startswith("#"):
            build, heading = (build and heading) or "build/" in line, True
        elif line.strip():
            heading = False
            if build and line.split(".")[0] in early:
                out.add(line.split(".")[0])
    return sorted(out)


if __name__ == "__main__":
    unittest.main()
