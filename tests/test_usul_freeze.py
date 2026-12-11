"""The uṣūl freeze (pipeline.usul_freeze, ruled 2026-12-02): `pipeline.batch` refuses to run when a frozen file differs from the
base, stops at the end of a half on a changed frozen word or an undocumented uṣūl-only difference, and lets `--thaw "reason"`
past both, loudly; data/usul_problems.yaml documents a difference so that it no longer stops the batch."""
import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline import batch, usul_freeze as uf, usul_problems as up


def git(root, *a):
    subprocess.run(["git", *a], cwd=root, check=True, capture_output=True)


class ChangedFiles(unittest.TestCase):
    """`changed` on a scratch repository: a frozen file edited, a new file in a frozen directory, a file outside the set."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        r = self.root = Path(self.tmp.name)
        (r / "data/usul").mkdir(parents=True)
        (r / "data/farsh_books").mkdir(parents=True)
        (r / "data/usul/imala.yaml").write_text("a: 1\n")
        (r / "data/counts.yaml").write_text("x\n")
        (r / "data/farsh_books/012.yaml").write_text("[]\n")
        git(r, "init", "-q")
        git(r, "-c", "user.email=t@t", "-c", "user.name=t", "add", ".")
        git(r, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base")
        self.frozen = ["data/usul/", "data/counts.yaml"]

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_tree(self):
        self.assertEqual(uf.changed("HEAD", self.root, self.frozen), [])

    def test_farsh_is_not_frozen(self):
        (self.root / "data/farsh_books/012.yaml").write_text("[1]\n")
        self.assertEqual(uf.changed("HEAD", self.root, self.frozen), [])

    def test_edited_new_and_deleted(self):
        (self.root / "data/usul/imala.yaml").write_text("a: 2\n")
        (self.root / "data/usul/new.yaml").write_text("b: 1\n")
        (self.root / "data/counts.yaml").unlink()
        self.assertEqual(uf.changed("HEAD", self.root, self.frozen),
                         ["data/counts.yaml", "data/usul/imala.yaml", "data/usul/new.yaml"])

    def test_staged_counts_too(self):
        (self.root / "data/usul/imala.yaml").write_text("a: 3\n")
        git(self.root, "add", ".")
        self.assertEqual(uf.changed("HEAD", self.root, self.frozen), ["data/usul/imala.yaml"])

    def test_the_real_set_names_existing_paths(self):
        root = Path(uf.__file__).resolve().parents[1]
        self.assertEqual([f for f in uf.FROZEN if not (root / f.rstrip("/")).exists()], [])
        for f in ("data/usul/", "mushaf_data/usul.py", "mushaf_data/usul_tables.py", "mushaf_data/cases.py", "pipeline/anchor.py",
                  "data/counts.yaml", "data/constraints.yaml"):
            self.assertIn(f, uf.FROZEN)
        for f in ("data/farsh_books/", "data/farsh_text/", "data/usul_problems.yaml", "pipeline/farsh_books.py"):
            self.assertNotIn(f, uf.FROZEN)


def row(rawi, slot, **kw):
    return {"rawi": rawi, "slot": slot, "hafs": "ح", "engine": "e", "kfgqpc": "k", **kw}


PROB = [{"id": "p1", "status": "open", "category": "imala", "slots": ["12:1:1"], "ruwat": ["warsh"], "engine": "e", "page": "p",
         "cite": ["wafi 1"], "found": "test"},
        {"id": "p2", "status": "fixed", "commit": "abc", "category": "imala", "slots": ["12:2:1"], "ruwat": ["all"], "engine": "e",
         "page": "p", "cite": ["wafi 1"], "found": "test"},
        {"id": "p3", "status": "ruled", "ruling": "maintainer", "category": "imala", "slots": ["12:3:1"], "ruwat": ["all"], "engine": "e",
         "page": "p", "cite": ["wafi 1"], "found": "test"}]


class Verdict(unittest.TestCase):
    def v(self, **kw):
        args = dict(frozen_changed=[], frozen_words=[], debt={}, farsh=None, after=False, problems=PROB)
        args.update(kw)
        return uf.verdict(**args)

    def test_clean_passes(self):
        self.assertEqual(self.v()["stop"], [])

    def test_frozen_file_and_word_stop(self):
        self.assertTrue(self.v(frozen_changed=["data/usul/imala.yaml"])["stop"])
        self.assertTrue(self.v(frozen_words=[{"rawi": "warsh", "slot": "1:1:1"}])["stop"])

    def test_documented_difference_does_not_stop(self):
        v = self.v(debt={"open": [row("warsh", "12:1:1"), row("qalun", "12:3:1")]})
        self.assertEqual(v["stop"], [])
        self.assertEqual([r["problem"] for r in v["documented"]], ["p1", "p3"])

    def test_undocumented_or_fixed_or_other_rawi_stops(self):
        for r in (row("qalun", "12:1:1"), row("warsh", "12:2:1"), row("warsh", "12:9:9")):
            v = self.v(debt={"open": [r]})
            self.assertEqual(len(v["undocumented"]), 1, r)
            self.assertTrue(v["stop"])

    def test_unread_stops_only_after_the_writers(self):
        d = {"unread": [row("warsh", "12:9:9")]}
        self.assertEqual(self.v(debt=d)["stop"], [])
        self.assertTrue(self.v(debt=d, after=True)["stop"])

    def test_guard_3_open_finding_stops_unless_explained_or_documented(self):
        f = lambda **k: {"items": [{"slot": "12:9:9", "rawi": "warsh", "kind": "contradicts", "detail": "d", "explained": None, **k}]}
        self.assertTrue(self.v(farsh=f())["stop"])
        self.assertEqual(self.v(farsh=f(explained="x (wafi 1)"))["stop"], [])
        self.assertEqual(self.v(farsh=f(slot="12:1:1"))["stop"], [])
        self.assertEqual(self.v(farsh=f(kind="masked"))["stop"], [])


class ProblemsFile(unittest.TestCase):
    def test_the_file_is_well_formed(self):
        es = up.load()
        self.assertTrue(es)
        self.assertEqual(up.validate(es), [])

    def test_validate_catches(self):
        bad = [{**PROB[0], "status": "maybe"}, {**PROB[0], "id": "x", "ruwat": ["nobody"]}, {**PROB[0], "id": "y", "slots": ["999:1:1"]},
               {**PROB[1], "id": "z", "commit": None}, {**PROB[0], "id": "w", "cite": ["memory"]}, {**PROB[0], "id": "v", "page": ""}]
        out = " | ".join(up.validate(bad))
        for s in ("not one of", "unknown rāwī", "not a word of the spine", "fixed without `commit`", "names no page", "no `page`"):
            self.assertIn(s, out)

    def test_covers_open_and_ruled_only(self):
        c = up.covers(PROB)
        self.assertEqual(c[("warsh", "12:1:1")], "p1")
        self.assertNotIn(("qalun", "12:1:1"), c)
        self.assertNotIn(("warsh", "12:2:1"), c)          # fixed
        self.assertEqual(c[("idris", "12:3:1")], "p3")    # all


class BatchRefuses(unittest.TestCase):
    """pipeline.batch's main(): a frozen file changed → exit 2 before any stage runs; --thaw → runs, with the banner; a stop at
    the end of the half → exit 3, unless thawed. The stale stage (farsh_books.stale over every other built sūrah, minutes
    once 18-114 were built) is mocked: the test checks that it runs, not what it finds (tests/test_farsh_rebuild.py)."""

    def run_main(self, argv, changed=(), stop=()):
        calls = []
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)

        def fake_freeze(suras, base, rep, after, thaw):
            rep["freeze"] = {"stop": list(stop), "documented": [], "undocumented": [], "frozen_changed": list(changed), "thaw": thaw}

        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(uf, "changed", lambda base="HEAD", *a, **k: list(changed)), \
                mock.patch.object(batch, "before", lambda *a: calls.append("before")), \
                mock.patch.object(batch, "guards", lambda *a, **k: calls.append("guards")), \
                mock.patch.object(batch, "freeze", fake_freeze), \
                mock.patch.object(batch, "report", lambda rep: "report\n"), \
                mock.patch("pipeline.farsh_books.stale", lambda ss: calls.append("stale") or []), \
                mock.patch.object(batch, "BUILD", Path(tmp.name)), \
                mock.patch("pipeline.gate.chapter_pages", lambda s: ([293], [283])), \
                mock.patch.object(sys, "argv", ["batch", "--surah", "12", "13", *argv]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = 0
            try:
                batch.main()
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else 1
                err.write(str(e.code) if not isinstance(e.code, int) else "")
        return code, calls, out.getvalue(), err.getvalue()

    def test_refuses_on_a_frozen_file(self):
        code, calls, out, err = self.run_main([], changed=["data/usul/imala.yaml"])
        self.assertEqual(code, 2)
        self.assertEqual(calls, [])
        self.assertIn("data/usul/imala.yaml", err)
        self.assertIn("--thaw", err)

    def test_thaw_goes_on_loudly(self):
        code, calls, out, err = self.run_main(["--thaw", "audited fix of wafi 94"], changed=["data/usul/imala.yaml"])
        self.assertEqual(code, 0)
        self.assertEqual(calls, ["before", "guards", "stale"])
        self.assertIn("THAW", out)
        self.assertIn("audited fix of wafi 94", out)

    def test_thaw_needs_a_reason(self):
        code, calls, out, err = self.run_main(["--thaw", " "])
        self.assertNotEqual(code, 0)
        self.assertEqual(calls, [])

    def test_clean_run(self):
        code, calls, out, err = self.run_main([])
        self.assertEqual((code, calls), (0, ["before", "guards", "stale"]))
        self.assertNotIn("THAW", out)

    def test_stop_at_the_end(self):
        code, calls, out, err = self.run_main([], stop=["2 uṣūl differences without an entry"])
        self.assertEqual(code, 3)
        self.assertIn("STOPPED by the uṣūl freeze", err)
        code, calls, out, err = self.run_main(["--thaw", "audited"], stop=["2 uṣūl differences without an entry"])
        self.assertEqual(code, 0)
        self.assertIn("would have stopped", out)

    def test_no_guards_still_runs_the_freeze(self):
        code, calls, out, err = self.run_main(["--no-guards"], stop=["x"])
        self.assertEqual((code, calls), (3, ["before"]))


class BlindSpot(unittest.TestCase):
    """2026-12-02 (after batch 3): an open checks.api row of the batch stops it unless an entry documents it; checks.usul_debt
    reports a letter-changing difference at a word of a built sūrah with no farsh place apart from farsh-like."""

    def test_api_rows_stop_unless_documented(self):
        v = uf.verdict(frozen_changed=[], frozen_words=[], debt={}, farsh=None, after=True, problems=PROB,
                       api=[row("warsh", "12:9:9"), row("warsh", "12:1:1")])
        self.assertEqual([r["slot"] for r in v["undocumented"]], ["12:9:9"])
        self.assertEqual([r["problem"] for r in v["documented"]], ["p1"])
        self.assertTrue(v["stop"])

    def test_a_row_is_counted_once(self):
        v = uf.verdict(frozen_changed=[], frozen_words=[], debt={"open": [row("warsh", "12:9:9")]}, farsh=None, after=True,
                       problems=PROB, api=[row("warsh", "12:9:9")])
        self.assertEqual(len(v["undocumented"]), 1)

    def test_letter_no_farsh(self):
        from checks import usul_debt as ud
        base = {"explained": None, "farsh_row": None, "farsh_page": None, "farsh_read": None}
        rows = [{**base, "rawi": "warsh", "slot": "12:13:10", "surah": 12, "usul_only": False},   # built, no farsh place
                {**base, "rawi": "warsh", "slot": "12:19:8", "surah": 12, "usul_only": False},    # built, a farsh place
                {**base, "rawi": "warsh", "slot": "40:1:1", "surah": 40, "usul_only": False}]     # not built
        with mock.patch.object(ud, "built", lambda: {12}), mock.patch.object(ud, "farsh_slots", lambda: frozenset({"12:19:8"})):
            sp = ud.split(rows)
        self.assertEqual([r["slot"] for r in sp["letter_no_farsh"]], ["12:13:10"])
        self.assertEqual([r["slot"] for r in sp["farsh_like"]], ["12:19:8", "40:1:1"])
        v = uf.verdict(frozen_changed=[], frozen_words=[], debt={"letter_no_farsh": [{**rows[0], "hafs": "x", "kfgqpc": "y"}]},
                       farsh=None, after=False, problems=PROB)
        self.assertTrue(v["stop"])


if __name__ == "__main__":
    unittest.main()
