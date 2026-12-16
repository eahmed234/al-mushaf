"""The freeze (tools/frozen.py, tools/frozen_hook.py, tests/frozen.lock, tests/frozen.log, .claude/settings.json).

Each check is run against a throwaway copy of the tools in a temp dir with the broken input it must catch: a changed
byte, a deleted file, a lock naming a path outside the repo, a lock edited to match a tampered file (found through git
history and the log), a thaw without a terminal or with the wrong word, a freeze of a file that already changed, a hook
event that edits a frozen file or writes one from the shell. The repo's own lock, settings and (when git has one) its
history are checked at the end.
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import frozen as F
from tools import frozen_hook as H

REPO = Path(__file__).resolve().parent.parent
CHILD = [sys.executable, "-I"]


def sh(root, *args, stdin=subprocess.DEVNULL, env=None):
    return subprocess.run(list(args), cwd=root, stdin=stdin, capture_output=True, text=True, env=env, timeout=60)


def frozen_cli(root, *args, **kw):
    return sh(root, *CHILD, str(Path(root) / "tools" / "frozen.py"), *args, **kw)


class Project(unittest.TestCase):
    """A temp repo with copies of the two tools, two test files and a lock freezing test_a.py."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        (self.root / "tools").mkdir()
        (self.root / "tests").mkdir()
        for n in ("frozen.py", "frozen_hook.py"):
            shutil.copy(REPO / "tools" / n, self.root / "tools" / n)
        (self.root / "tests" / "test_a.py").write_text("def test():\n    assert 1 == 1\n")
        (self.root / "tests" / "test_b.py").write_text("def test():\n    assert 2 == 2\n")
        (self.root / "tests" / "frozen.log").write_text(F.LOG_HEADER + "\n")
        r = frozen_cli(self.root, "freeze", "tests/test_a.py")
        self.assertEqual(r.returncode, 0, r.stderr)

    def lock_bytes(self):
        return (self.root / "tests" / "frozen.lock").read_bytes()

    def log_bytes(self):
        return (self.root / "tests" / "frozen.log").read_bytes()

    def set_lock(self, files, **extra):
        data = {"version": 1, "files": files}
        data.update(extra)
        (self.root / "tests" / "frozen.lock").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


class TestCheck(Project):
    def test_clean_passes(self):
        r = frozen_cli(self.root, "check")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "frozen check OK: 1 file(s)"))

    def test_changed_byte_fails_and_names_it(self):
        p = self.root / "tests" / "test_a.py"
        p.write_text(p.read_text().replace("1 == 1", "1 == 2"))
        r = frozen_cli(self.root, "check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("CHANGED tests/test_a.py", r.stderr)
        self.assertNotIn("test_b", r.stderr)

    def test_deleted_file_fails_and_names_it(self):
        (self.root / "tests" / "test_a.py").unlink()
        r = frozen_cli(self.root, "check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("MISSING tests/test_a.py", r.stderr)

    def test_each_problem_is_named(self):
        frozen_cli(self.root, "freeze", "tests/test_b.py")
        (self.root / "tests" / "test_a.py").unlink()
        (self.root / "tests" / "test_b.py").write_text("changed\n")
        err = frozen_cli(self.root, "check").stderr
        self.assertIn("MISSING tests/test_a.py", err)
        self.assertIn("CHANGED tests/test_b.py", err)

    def test_unfrozen_file_may_change(self):
        (self.root / "tests" / "test_b.py").write_text("anything\n")
        self.assertEqual(frozen_cli(self.root, "check").returncode, 0)

    def test_bad_locks_fail(self):
        good = F.sha256(self.root / "tests" / "test_a.py")
        cases = {
            "path with ..": {"../outside.py": good},
            "absolute path": {"/etc/passwd": good},
            "not normalised": {"tests/../tests/test_a.py": good},
            "backslash": {"tests\\test_a.py": good},
            "the lock itself": {"tests/frozen.lock": good},
            "hash too short": {"tests/test_a.py": good[:10]},
            "hash not a string": {"tests/test_a.py": 5},
        }
        for name, files in cases.items():
            with self.subTest(name):
                self.set_lock(files)
                r = frozen_cli(self.root, "check")
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertIn("frozen.lock", r.stderr)

    def test_symlink_out_of_repo_fails(self):
        outside = self.root.parent / (self.root.name + "_outside.py")
        outside.write_text("x\n")
        self.addCleanup(outside.unlink)
        (self.root / "tests" / "link.py").symlink_to(outside)
        self.set_lock({"tests/link.py": F.sha256(outside)})
        r = frozen_cli(self.root, "check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("outside the repo", r.stderr)

    def test_malformed_locks_fail(self):
        lock = self.root / "tests" / "frozen.lock"
        for name, text in {
            "not json": "{nope",
            "empty": "",
            "a list": "[]",
            "wrong version": '{"version": 2, "files": {}}',
            "no files": '{"version": 1}',
            "extra key": '{"version": 1, "files": {}, "more": 1}',
            "duplicate key": '{"version": 1, "files": {"tests/test_a.py": "%s", "tests/test_a.py": "%s"}}' % ("0" * 64, "1" * 64),
        }.items():
            with self.subTest(name):
                lock.write_text(text)
                r = frozen_cli(self.root, "check")
                self.assertEqual(r.returncode, 1)
                self.assertIn("malformed", r.stderr)

    def test_missing_lock_fails(self):
        (self.root / "tests" / "frozen.lock").unlink()
        r = frozen_cli(self.root, "check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("cannot be read", r.stderr)

    def test_list(self):
        self.assertEqual(frozen_cli(self.root, "list").stdout.split(), ["tests/test_a.py"])


class TestFreeze(Project):
    def test_adds_without_changing_the_old_entry(self):
        old = json.loads(self.lock_bytes())["files"]["tests/test_a.py"]
        r = frozen_cli(self.root, "freeze", "tests/test_b.py")
        self.assertEqual(r.returncode, 0)
        files = json.loads(self.lock_bytes())["files"]
        self.assertEqual(sorted(files), ["tests/test_a.py", "tests/test_b.py"])
        self.assertEqual(files["tests/test_a.py"], old)
        self.assertEqual(frozen_cli(self.root, "check").returncode, 0)

    def test_lock_is_sorted_json(self):
        frozen_cli(self.root, "freeze", "tests/test_b.py", "tests/test_a.py")
        text = self.lock_bytes().decode()
        self.assertEqual(text, json.dumps(json.loads(text), indent=2, sort_keys=True) + "\n")

    def test_already_frozen_unchanged_is_fine_and_changes_nothing(self):
        before = self.lock_bytes()
        r = frozen_cli(self.root, "freeze", "tests/test_a.py")
        self.assertEqual(r.returncode, 0)
        self.assertIn("already frozen", r.stdout)
        self.assertEqual(self.lock_bytes(), before)

    def test_already_frozen_but_changed_refuses_and_keeps_the_hash(self):
        (self.root / "tests" / "test_a.py").write_text("tampered\n")
        before = self.lock_bytes()
        r = frozen_cli(self.root, "freeze", "tests/test_a.py")
        self.assertEqual(r.returncode, 1)
        self.assertIn("has changed since", r.stderr)
        self.assertEqual(self.lock_bytes(), before)

    def test_refuses_outside_missing_and_the_lock(self):
        before = self.lock_bytes()
        for arg in ("../x.py", "/etc/hostname", "tests/nothing.py", "tests/frozen.lock", "tests/frozen.log", "tests"):
            with self.subTest(arg):
                r = frozen_cli(self.root, "freeze", arg)
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertEqual(self.lock_bytes(), before)

    def test_one_bad_path_does_not_stop_the_good_one(self):
        r = frozen_cli(self.root, "freeze", "tests/nothing.py", "tests/test_b.py")
        self.assertEqual(r.returncode, 1)
        self.assertIn("tests/test_b.py", self.lock_bytes().decode())

    def test_works_from_a_subdirectory_and_with_an_absolute_path(self):
        (self.root / "tests" / "test_c.py").write_text("c\n")
        r = sh(self.root / "tests", *CHILD, str(self.root / "tools" / "frozen.py"), "freeze", "test_c.py", str(self.root / "tests" / "test_b.py"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(json.loads(self.lock_bytes())["files"]), ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py"])

    def test_creates_the_lock_when_there_is_none(self):
        (self.root / "tests" / "frozen.lock").unlink()
        self.assertEqual(frozen_cli(self.root, "freeze", "tests/test_b.py").returncode, 0)
        self.assertEqual(list(json.loads(self.lock_bytes())["files"]), ["tests/test_b.py"])


def run_on_tty(root, args, typed):
    """Run frozen.py with a pseudo-terminal as stdin and stdout, answering the prompt with `typed`. (exit code, output)"""
    import pty
    import select
    master, slave = pty.openpty()
    try:
        os.write(master, (typed + "\n").encode())
        p = subprocess.Popen(CHILD + [str(Path(root) / "tools" / "frozen.py"), *args], cwd=root, stdin=slave, stdout=slave,
                             stderr=slave, close_fds=True)
        rc = p.wait(timeout=60)
        out = b""
        while select.select([master], [], [], 0.2)[0]:
            try:
                chunk = os.read(master, 65536)
            except OSError:
                break
            if not chunk:
                break
            out += chunk
        return rc, out.decode(errors="replace")
    finally:
        os.close(master)
        os.close(slave)


class TestThaw(Project):
    def tamper(self):
        (self.root / "tests" / "test_a.py").write_text("def test():\n    assert 1 == 2\n")

    def test_refuses_without_a_terminal(self):
        self.tamper()
        lock, log = self.lock_bytes(), self.log_bytes()
        r = frozen_cli(self.root, "thaw", "tests/test_a.py", "--reason", "x", stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 1)
        self.assertIn("terminal", r.stderr)
        self.assertEqual((self.lock_bytes(), self.log_bytes()), (lock, log))
        self.assertEqual(frozen_cli(self.root, "check").returncode, 1)

    def test_no_environment_variable_or_piped_answer_gets_round_the_terminal_check(self):
        self.tamper()
        lock = self.lock_bytes()
        env = dict(os.environ, FORCE_TTY="1", CI="", FROZEN_THAW="1", FROZEN_ALLOW="1")
        r = subprocess.run(CHILD + [str(self.root / "tools" / "frozen.py"), "thaw", "tests/test_a.py", "--reason", "x"],
                           cwd=self.root, input=f"thaw {datetime.date.today()}\n", capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.lock_bytes(), lock)

    def test_one_terminal_end_is_not_enough(self):
        import pty
        self.tamper()
        lock = self.lock_bytes()
        argv = CHILD + [str(self.root / "tools" / "frozen.py"), "thaw", "tests/test_a.py", "--reason", "x"]
        today = datetime.date.today().isoformat()
        for which in ("stdout only", "stdin only"):
            with self.subTest(which):
                master, slave = pty.openpty()
                try:
                    if which == "stdout only":
                        r = subprocess.run(argv, cwd=self.root, stdin=subprocess.DEVNULL, stdout=slave, stderr=subprocess.PIPE)
                    else:
                        os.write(master, f"thaw {today}\n".encode())
                        r = subprocess.run(argv, cwd=self.root, stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                finally:
                    os.close(master)
                    os.close(slave)
                self.assertEqual(r.returncode, 1)
                self.assertEqual(self.lock_bytes(), lock)

    def test_reason_is_required(self):
        r = frozen_cli(self.root, "thaw", "tests/test_a.py")
        self.assertEqual(r.returncode, 2)

    def test_wrong_word_changes_nothing(self):
        self.tamper()
        lock, log = self.lock_bytes(), self.log_bytes()
        for typed in ("thaw", "yes", "thaw 2000-01-01", ""):
            with self.subTest(typed):
                rc, out = run_on_tty(self.root, ["thaw", "tests/test_a.py", "--reason", "x"], typed)
                self.assertEqual(rc, 1, out)
                self.assertEqual((self.lock_bytes(), self.log_bytes()), (lock, log))

    def test_right_word_rehashes_and_logs(self):
        self.tamper()
        today = datetime.date.today().isoformat()
        rc, out = run_on_tty(self.root, ["thaw", "tests/test_a.py", "--reason", "the  rule\nchanged"], f"thaw {today}")
        self.assertEqual(rc, 0, out)
        self.assertEqual(frozen_cli(self.root, "check").returncode, 0)
        lines = [ln for ln in self.log_bytes().decode().splitlines() if not ln.startswith("#")]
        self.assertEqual(lines, [f"{today}\ttests/test_a.py\tthe rule changed"])

    def test_nothing_to_thaw_when_unchanged(self):
        today = datetime.date.today().isoformat()
        lock = self.lock_bytes()
        rc, out = run_on_tty(self.root, ["thaw", "tests/test_a.py", "--reason", "x"], f"thaw {today}")
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.lock_bytes(), lock)

    def test_remove_drops_the_entry_and_logs(self):
        today = datetime.date.today().isoformat()
        rc, out = run_on_tty(self.root, ["thaw", "tests/test_a.py", "--remove", "--reason", "retired"], f"thaw {today}")
        self.assertEqual(rc, 0, out)
        self.assertEqual(json.loads(self.lock_bytes())["files"], {})
        self.assertIn(f"{today}\ttests/test_a.py\tremoved: retired", self.log_bytes().decode())

    def test_unlisted_path_refused(self):
        today = datetime.date.today().isoformat()
        lock = self.lock_bytes()
        rc, out = run_on_tty(self.root, ["thaw", "tests/test_b.py", "--reason", "x"], f"thaw {today}")
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.lock_bytes(), lock)


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                           *args], capture_output=True, text=True, check=True)


HAVE_GIT = shutil.which("git") is not None


@unittest.skipUnless(HAVE_GIT, "git is not installed")
class TestHistory(Project):
    """The lock edited to match a tampered file cannot be seen by hash; the lock against git and the log can."""

    def setUp(self):
        super().setUp()
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "c1")

    def problems(self, refs=("HEAD",)):
        return F.history_problems(self.root, refs)

    def tamper_with_lock(self):
        p = self.root / "tests" / "test_a.py"
        p.write_text("def test():\n    assert 1 == 2\n")
        self.set_lock({"tests/test_a.py": F.sha256(p)})

    def test_untouched_is_clean(self):
        self.assertEqual(self.problems(), ([], []))

    def test_hash_rewritten_in_the_lock_without_a_log_line_is_found(self):
        self.tamper_with_lock()
        self.assertEqual(frozen_cli(self.root, "check").returncode, 0)         # the hash alone cannot see it
        problems, _ = self.problems()
        self.assertEqual(len(problems), 1)
        self.assertIn("tests/test_a.py", problems[0])
        self.assertIn("hash changed", problems[0])
        r = frozen_cli(self.root, "check", "--history")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no new line in tests/frozen.log", r.stderr)

    def test_a_log_line_naming_the_path_allows_it(self):
        self.tamper_with_lock()
        with open(self.root / "tests" / "frozen.log", "a") as f:
            f.write("2026-01-01\ttests/test_a.py\twhy\n")
        self.assertEqual(self.problems(), ([], []))

    def test_a_log_line_naming_another_path_does_not(self):
        self.tamper_with_lock()
        with open(self.root / "tests" / "frozen.log", "a") as f:
            f.write("2026-01-01\ttests/test_b.py\twhy\n")
        self.assertEqual(len(self.problems()[0]), 1)

    def test_entry_removed_without_a_log_line_is_found(self):
        self.set_lock({})
        problems, _ = self.problems()
        self.assertEqual(len(problems), 1)
        self.assertIn("removed from the lock", problems[0])

    def test_entry_removed_with_a_log_line_is_allowed(self):
        self.set_lock({})
        with open(self.root / "tests" / "frozen.log", "a") as f:
            f.write("2026-01-01\ttests/test_a.py\tremoved: why\n")
        self.assertEqual(self.problems(), ([], []))

    def test_additions_are_fine(self):
        r = frozen_cli(self.root, "freeze", "tests/test_b.py")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.problems(), ([], []))

    def test_a_log_line_taken_away_is_found(self):
        with open(self.root / "tests" / "frozen.log", "a") as f:
            f.write("2026-01-01\ttests/test_a.py\twhy\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "c2")
        (self.root / "tests" / "frozen.log").write_text(F.LOG_HEADER + "\n")
        problems, _ = self.problems()
        self.assertEqual(len(problems), 1)
        self.assertIn("is gone or changed", problems[0])

    def test_a_committed_tamper_is_found_against_the_commit_before(self):
        self.tamper_with_lock()
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "c2")
        self.assertEqual(self.problems(("HEAD",)), ([], []))                   # HEAD alone sees nothing
        problems, _ = self.problems(("HEAD", "HEAD^"))
        self.assertEqual(len(problems), 1)
        self.assertIn("HEAD^", problems[0])

    def test_a_committed_thaw_with_its_log_line_is_clean(self):
        self.tamper_with_lock()
        with open(self.root / "tests" / "frozen.log", "a") as f:
            f.write("2026-01-01\ttests/test_a.py\twhy\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "c2")
        self.assertEqual(self.problems(("HEAD", "HEAD^"))[0], [])

    def test_no_git_history_says_so(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "tests").mkdir()
            shutil.copy(self.root / "tests" / "frozen.lock", d / "tests" / "frozen.lock")
            problems, notes = F.history_problems(d, ("HEAD", "HEAD^"))
        self.assertEqual(problems, [])
        self.assertEqual(len(notes), 2)
        self.assertIn("no tests/frozen.lock to compare", notes[0])

    def test_a_broken_lock_is_a_problem_not_a_pass(self):
        (self.root / "tests" / "frozen.lock").write_text("{nope")
        self.assertEqual(len(self.problems()[0]), 1)


class TestHook(Project):
    def setUp(self):
        super().setUp()
        frozen_cli(self.root, "freeze", "tests/test_b.py")

    def run_hook(self, event, raw=None):
        data = raw if raw is not None else json.dumps(event)
        return subprocess.run(CHILD + [str(self.root / "tools" / "frozen_hook.py")], input=data, capture_output=True, text=True,
                              cwd=self.root, timeout=30)

    def refused(self, event, **kw):
        r = self.run_hook(event, **kw)
        self.assertEqual(r.returncode, 2, (event, r.stdout, r.stderr))
        self.assertIn("frozen", r.stderr)
        return r

    def allowed(self, event, **kw):
        r = self.run_hook(event, **kw)
        self.assertEqual(r.returncode, 0, (event, r.stderr))
        self.assertEqual(r.stderr, "")

    def bash(self, cmd):
        return {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(self.root)}

    def file_event(self, tool, path, key="file_path", cwd=None):
        return {"tool_name": tool, "tool_input": {key: path}, "cwd": cwd or str(self.root)}

    def test_file_tools_refused_on_frozen_and_guard_paths(self):
        for rel in ("tests/test_a.py", "tests/test_b.py", "tests/frozen.lock", "tests/frozen.log", "tools/frozen.py",
                    "tools/frozen_hook.py", ".claude/settings.json"):
            for tool in ("Edit", "Write"):
                with self.subTest(tool=tool, path=rel):
                    r = self.refused(self.file_event(tool, str(self.root / rel)))
                    self.assertIn(rel, r.stderr)
                    self.assertIn("thaw", r.stderr)
                    self.assertIn("--reason", r.stderr)

    def test_notebook_edit_and_other_path_keys(self):
        self.refused(self.file_event("NotebookEdit", str(self.root / "tests/test_a.py"), key="notebook_path"))
        self.refused(self.file_event("MultiEdit", str(self.root / "tests/test_a.py")))

    def test_paths_are_resolved(self):
        self.refused(self.file_event("Edit", "tests/test_a.py"))                                    # relative, from cwd
        self.refused(self.file_event("Edit", "../tests/test_a.py", cwd=str(self.root / "tools")))    # with ..
        self.refused(self.file_event("Edit", str(self.root / "tests" / ".." / "tests" / "test_a.py")))
        (self.root / "alias.py").symlink_to(self.root / "tests" / "test_a.py")
        self.refused(self.file_event("Write", str(self.root / "alias.py")))                         # through a symlink

    def test_other_files_pass(self):
        self.allowed(self.file_event("Edit", str(self.root / "tests" / "test_c.py")))
        self.allowed(self.file_event("Write", str(self.root / "docs" / "x.md")))
        self.allowed(self.file_event("Edit", "/etc/hostname"))
        self.allowed({"tool_name": "Read", "tool_input": {"file_path": str(self.root / "tests/test_a.py")}})
        self.allowed({"tool_name": "Grep", "tool_input": {"pattern": "x", "path": str(self.root / "tests")}})

    def test_guards_hold_when_the_lock_is_missing_or_broken(self):
        for text in (None, "{nope"):
            with self.subTest(text):
                lock = self.root / "tests" / "frozen.lock"
                if text is None:
                    lock.unlink()
                else:
                    lock.write_text(text)
                self.refused(self.file_event("Edit", str(self.root / "tests/frozen.lock")))
                self.refused(self.file_event("Edit", str(self.root / "tools/frozen.py")))
                self.allowed(self.file_event("Edit", str(self.root / "tests/test_a.py")))     # not listed any more: only the guards

    def test_bash_thaw_refused(self):
        for cmd in ("python3 tools/frozen.py thaw tests/test_a.py --reason x",
                    "cd tools && python3 frozen.py thaw tests/test_a.py --reason x --remove",
                    "python3 \"$PWD/tools/frozen.py\"   thaw tests/test_a.py --reason x"):
            with self.subTest(cmd):
                self.refused(self.bash(cmd))

    def test_bash_writes_to_frozen_files_refused(self):
        for cmd in ("sed -i 's/1/2/' tests/test_a.py",
                    "sed -i.bak -e s/a/b/ tests/test_b.py",
                    "echo hi > tests/test_a.py",
                    "echo hi >> tests/test_a.py",
                    "printf x >tests/frozen.lock",
                    "echo x | tee tests/frozen.log",
                    "rm tests/test_a.py",
                    "mv tests/test_a.py /tmp/x",
                    "mv /tmp/x tests/test_a.py",
                    "cp /tmp/x tests/test_a.py",
                    "cd tests && cp /tmp/x test_a.py",
                    "truncate -s 0 tests/test_a.py",
                    "perl -pi -e 's/1/2/' tests/test_a.py",
                    "git checkout HEAD~3 -- tests/test_a.py",
                    "git restore --source=HEAD~2 tests/test_a.py",
                    "git apply tests/test_a.py.patch",
                    "python3 -c \"open('tests/test_a.py','w').write('x')\"",
                    "python3 - <<'EOF'\nopen('tests/test_a.py','w').write('x')\nEOF",
                    "python3 -I -c \"import pathlib; pathlib.Path('tools/frozen.py').write_text('')\"",
                    "cat <<EOF > .claude/settings.json\n{}\nEOF",
                    "rm .claude/settings.json",
                    "sed -i s/x/y/ tools/frozen_hook.py"):
            with self.subTest(cmd):
                self.refused(self.bash(cmd))

    def test_bash_reading_and_running_passes(self):
        for cmd in ("cat tests/test_a.py",
                    "grep -n assert tests/test_a.py tests/frozen.lock",
                    "git diff tests/test_a.py",
                    "git diff HEAD -- tests/test_a.py | head -30",
                    "git log --oneline -- tests/frozen.lock",
                    "git show HEAD:tests/frozen.lock",
                    "python3 -m unittest tests.test_a",
                    "python3 tools/test.py --changed 2>&1 | tail -5",
                    "python3 tools/test.py test_frozen > /tmp/out.txt 2>&1",
                    "python3 tools/frozen.py check",
                    "python3 tools/frozen.py check --history 2>&1 | tail",
                    "python3 tools/frozen.py list",
                    "python3 tools/frozen.py freeze tests/test_c.py",
                    "nice taskset -c 0-6 python3 -m unittest tests.test_a 2>&1 | tail",
                    "python3 -I tools/frozen.py check > /dev/null",
                    "ls -l tests/frozen.lock tests/frozen.log",
                    "sed -n 1,20p tests/test_a.py",
                    "sed -i s/a/b/ docs/x.md",
                    "echo hi > /tmp/x.txt",
                    "rm -rf build/tmp",
                    "git status --short"):
            with self.subTest(cmd):
                self.allowed(self.bash(cmd))

    def test_unreadable_events_pass(self):
        for raw in ("", "not json", "[]", "null", "5", '{"tool_name": "Edit"}', '{"tool_name": "Edit", "tool_input": []}',
                    '{"tool_name": "Bash", "tool_input": {"command": 5}}', '{"tool_name": "Edit", "tool_input": {"file_path": 5}}'):
            with self.subTest(raw):
                self.allowed(None, raw=raw)

    def test_hook_and_tool_agree_on_the_guards(self):
        self.assertEqual(H.GUARDS, F.GUARDS)
        self.assertEqual(H.LOCK, F.LOCK_REL)


# ---- the repo itself ----------------------------------------------------------------------------------------------

REQUIRED = ("tools/frozen.py", "tools/frozen_hook.py", "tests/test_frozen.py", ".claude/settings.json")


def unguarded(files):
    """The freeze's own files a lock fails to list."""
    return [p for p in REQUIRED if p not in files]


def settings_problems(settings):
    """What .claude/settings.json lacks of the freeze: the hook on the four tools and a deny rule for each guard."""
    problems = []
    found = False
    for entry in (settings.get("hooks") or {}).get("PreToolUse") or []:
        tools = set(str(entry.get("matcher", "")).split("|"))
        for h in entry.get("hooks") or []:
            if "tools/frozen_hook.py" in str(h.get("command", "")) and h.get("type") == "command":
                found = True
                if not {"Edit", "Write", "NotebookEdit", "Bash"} <= tools:
                    problems.append(f"the hook's matcher lacks a tool: {entry.get('matcher')!r}")
    if not found:
        problems.append("no PreToolUse hook runs tools/frozen_hook.py")
    deny = (settings.get("permissions") or {}).get("deny") or []
    for g in F.GUARDS:
        if f"Edit(/{g})" not in deny:
            problems.append(f"permissions.deny lacks Edit(/{g})")
    return problems


GOOD_SETTINGS = {
    "hooks": {"PreToolUse": [{"matcher": "Edit|Write|NotebookEdit|Bash", "hooks": [
        {"type": "command", "command": 'python3 "${CLAUDE_PROJECT_DIR}/tools/frozen_hook.py"', "timeout": 5}]}]},
    "permissions": {"deny": [f"Edit(/{g})" for g in F.GUARDS]},
}


class TestRepo(unittest.TestCase):
    def test_the_repo_freeze_holds(self):
        self.assertEqual(F.check(REPO), [])

    def test_the_lock_lists_the_freezes_own_files(self):
        files, bad = F.read_lock(REPO)
        self.assertEqual(bad, [])
        self.assertEqual(unguarded(files), [])

    def test_unguarded_names_what_is_missing(self):
        self.assertEqual(unguarded({"tools/frozen.py": "x"}), ["tools/frozen_hook.py", "tests/test_frozen.py", ".claude/settings.json"])

    def test_the_lock_matches_git_history_and_log(self):
        if not HAVE_GIT:
            self.skipTest("git is not installed: the lock was not compared with history")
        problems, notes = F.history_problems(REPO)
        if len(notes) == 2:
            self.skipTest("the lock was not compared with history: " + "; ".join(notes))
        self.assertEqual(problems, [])

    def test_settings_register_the_hook_and_deny_the_guards(self):
        self.assertEqual(settings_problems(json.loads((REPO / ".claude" / "settings.json").read_text())), [])

    def test_settings_problems_catches_a_missing_hook_or_deny(self):
        self.assertEqual(settings_problems(GOOD_SETTINGS), [])
        self.assertEqual(len(settings_problems({})), 1 + len(F.GUARDS))
        no_bash = json.loads(json.dumps(GOOD_SETTINGS))
        no_bash["hooks"]["PreToolUse"][0]["matcher"] = "Edit|Write"
        self.assertTrue(any("matcher" in p for p in settings_problems(no_bash)))
        no_deny = json.loads(json.dumps(GOOD_SETTINGS))
        no_deny["permissions"]["deny"].remove("Edit(/tests/frozen.lock)")
        self.assertEqual(settings_problems(no_deny), ["permissions.deny lacks Edit(/tests/frozen.lock)"])


if __name__ == "__main__":
    unittest.main()
