"""Freeze: test files (and the freeze's own guards) whose content may not change without the maintainer.

The list is tests/frozen.lock (JSON, sorted: `{"version": 1, "files": {"<repo path>": "<sha256 of the bytes>"}}`);
tests/frozen.log is the tracked record of every thaw, one line each (date TAB paths TAB reason).

    python3 tools/frozen.py check                  # exit 0 if every listed file exists with its hash; 1 names each that does not
    python3 tools/frozen.py check --history        # also: against HEAD and HEAD^, no entry changed or removed without a new log line
    python3 tools/frozen.py freeze PATH...         # add files not yet listed; never changes an entry; allowed anywhere, any time
    python3 tools/frozen.py thaw PATH... --reason "why" [--remove]   # re-hash (or with --remove drop) entries; maintainer, in a terminal
    python3 tools/frozen.py list                   # the frozen paths

`check` also fails on a lock that is missing, not valid JSON, has a duplicate key, a version other than 1, a path
outside the repo (absolute, with `..`, backslashes, or a symlink leaving the repo) or a hash that is not 64 hex digits.

Adding protection is always easy and always allowed (`freeze`). Loosening it is not: `thaw` refuses unless stdin AND
stdout are a terminal, shows `git diff --stat HEAD` of each file, and asks for the word `thaw` and today's date typed
by a person, then appends the thaw to tests/frozen.log. No flag and no environment variable skips the terminal check;
that is on purpose. A script, a test run or an AI agent cannot thaw: it must ask the maintainer to run the command.

This is a tripwire, not a lock. Someone with a shell can still rewrite the lock by hand; that shows in git as a
change to tests/frozen.lock, and `check --history` (run by tests/test_frozen.py, so by the full test run and CI)
fails when an entry's hash changed or an entry went missing without a matching new line in tests/frozen.log.
tools/frozen_hook.py is the speed bump in front of an agent's editing tools (see docs/checks.md section 7).
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
LOCK_REL = "tests/frozen.lock"
LOG_REL = "tests/frozen.log"
VERSION = 1
# what an agent's editing tools may never touch, whatever the lock says (the hook reads the same list)
GUARDS = ("tests/frozen.lock", "tests/frozen.log", "tools/frozen.py", "tools/frozen_hook.py", ".claude/settings.json")
LOG_HEADER = "# date<TAB>paths (comma separated)<TAB>reason; a thaw appends one line; tools/frozen.py thaw is the only writer"
SHA = re.compile(r"[0-9a-f]{64}\Z")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _no_duplicates(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate key {k!r}")
        out[k] = v
    return out


def path_problem(root: Path, rel) -> str | None:
    """Why `rel` cannot be a frozen path (None if it can): must be a normal repo-relative posix path inside the repo."""
    if not isinstance(rel, str) or not rel:
        return "not a path"
    if "\\" in rel or rel.startswith("/") or re.match(r"[A-Za-z]:", rel):
        return "not repo-relative"
    if PurePosixPath(rel).as_posix() != rel or any(p in ("", ".", "..") for p in rel.split("/")):
        return "outside the repo or not normalised (no `..`, `.`, `//`)"
    try:
        inside = (root / rel).resolve().is_relative_to(root.resolve())
    except (OSError, RuntimeError):
        inside = False
    if not inside:
        return "outside the repo (a symlink leaves it)"
    if rel in (LOCK_REL, LOG_REL):
        return "the lock and its log cannot be frozen (they change by design)"
    return None


def read_lock(root: Path = ROOT) -> tuple[dict, list[str]]:
    """The lock's files map and the list of problems with the lock itself (empty map when it cannot be read)."""
    p = root / LOCK_REL
    try:
        text = p.read_text("utf-8")
    except OSError as e:
        return {}, [f"{LOCK_REL}: cannot be read ({e.strerror or e})"]
    try:
        data = json.loads(text, object_pairs_hook=_no_duplicates)
    except ValueError as e:
        return {}, [f"{LOCK_REL}: malformed ({e})"]
    if (not isinstance(data, dict) or set(data) != {"version", "files"} or data["version"] != VERSION
            or not isinstance(data["files"], dict)):
        return {}, [f'{LOCK_REL}: malformed (want {{"version": {VERSION}, "files": {{path: sha256}}}})']
    problems = []
    for rel, digest in data["files"].items():
        why = path_problem(root, rel)
        if why:
            problems.append(f"{LOCK_REL}: entry {rel!r}: {why}")
        if not isinstance(digest, str) or not SHA.match(digest):
            problems.append(f"{LOCK_REL}: entry {rel!r}: the hash is not 64 hex digits")
    return data["files"], problems


def write_lock(root: Path, files: dict) -> None:
    text = json.dumps({"version": VERSION, "files": dict(sorted(files.items()))}, indent=2, sort_keys=True) + "\n"
    (root / LOCK_REL).write_text(text, "utf-8")


def check(root: Path = ROOT) -> list[str]:
    """One line per problem: a bad lock, then each CHANGED / MISSING file. Empty when the freeze holds."""
    files, problems = read_lock(root)
    for rel, digest in files.items():
        p = root / rel
        if path_problem(root, rel) or not isinstance(digest, str):
            continue                                  # already reported
        if not p.is_file():
            problems.append(f"MISSING {rel}")
        elif sha256(p) != digest:
            problems.append(f"CHANGED {rel}")
    return problems


# ---- the lock against git history -----------------------------------------------------------------------------

def _git_show(root: Path, ref: str, rel: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(root), "show", f"{ref}:{rel}"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _log_lines(text: str) -> list[str]:
    return [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]


def _log_paths(lines) -> set[str]:
    out = set()
    for ln in lines:
        parts = ln.split("\t")
        if len(parts) >= 2:
            out.update(x.strip() for x in parts[1].split(","))
    return out


def history_problems(root: Path = ROOT, refs=("HEAD", "HEAD^")) -> tuple[list[str], list[str]]:
    """(problems, notes). Against each ref that has a lock: an entry whose hash changed or that was removed needs a log
    line gained since that ref naming its path, and no log line of the ref may be gone. Additions are fine. `notes` says
    which refs could not be compared and why (no git, no commit, no lock there), so a skip is never silent."""
    problems, notes = [], []
    now_files, bad = read_lock(root)
    if bad:
        return [f"cannot compare: {b}" for b in bad], notes
    try:
        now_log = (root / LOG_REL).read_text("utf-8")
    except OSError:
        now_log = ""
    for ref in refs:
        old_text = _git_show(root, ref, LOCK_REL)
        if old_text is None:
            notes.append(f"{ref}: no {LOCK_REL} to compare with (no git, no such commit, or the lock is not committed yet)")
            continue
        try:
            old = json.loads(old_text, object_pairs_hook=_no_duplicates)["files"]
        except (ValueError, KeyError, TypeError):
            notes.append(f"{ref}: its {LOCK_REL} is not readable")
            continue
        old_log = _log_lines(_git_show(root, ref, LOG_REL) or "")
        cur = _log_lines(now_log)
        gained = _log_paths(l for l in cur if l not in old_log)
        for ln in old_log:
            if ln not in cur:
                problems.append(f"{LOG_REL}: a line present at {ref} is gone or changed: {ln[:80]!r}")
        for rel, digest in sorted(old.items()):
            if rel not in now_files:
                what = "removed from the lock"
            elif now_files[rel] != digest:
                what = "hash changed in the lock"
            else:
                continue
            if rel not in gained:
                problems.append(f"{rel}: {what} since {ref} with no new line in {LOG_REL} naming it")
    return problems, notes


# ---- commands ---------------------------------------------------------------------------------------------------

def _rel(root: Path, arg: str) -> tuple[str | None, str | None]:
    """(repo-relative posix path, error) of a command-line path, taken from the current directory."""
    p = Path(os.path.abspath(arg))
    for base in (root, root.resolve()):
        try:
            rel = p.relative_to(base).as_posix()
            break
        except ValueError:
            continue
    else:
        return None, f"{arg}: outside the repo"
    return rel, path_problem(root, rel)


def cmd_freeze(root: Path, paths: list[str]) -> int:
    files, bad = read_lock(root) if (root / LOCK_REL).exists() else ({}, [])
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 1
    rc, added = 0, 0
    for arg in paths:
        rel, why = _rel(root, arg)
        if why:
            print(f"refused {arg}: {why}", file=sys.stderr)
            rc = 1
        elif not (root / rel).is_file():
            print(f"refused {rel}: not a file", file=sys.stderr)
            rc = 1
        elif rel in files:
            if files[rel] == sha256(root / rel):
                print(f"already frozen: {rel}")
            else:
                print(f"refused {rel}: already frozen and it has changed since; freeze never changes an entry "
                      f"(the maintainer thaws it)", file=sys.stderr)
                rc = 1
        else:
            files[rel] = sha256(root / rel)
            added += 1
            print(f"frozen: {rel}")
    if added:
        write_lock(root, files)
    return rc


def _diff_stat(root: Path, rel: str) -> str:
    try:
        r = subprocess.run(["git", "-C", str(root), "diff", "--stat", "HEAD", "--", rel],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return "(git is not available)"
    if r.returncode != 0:
        return "(no git diff: " + (r.stderr.strip().splitlines() or ["git failed"])[-1] + ")"
    return r.stdout.strip() or "(no difference from HEAD)"


def cmd_thaw(root: Path, paths: list[str], reason: str, remove: bool) -> int:
    # The terminal check comes first and has no way round it, on purpose: an agent must ask the maintainer.
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("refused: thaw needs a person at a terminal (stdin and stdout must both be a TTY). A script or an agent "
              "cannot thaw; ask the maintainer to run this command in a terminal.", file=sys.stderr)
        return 1
    reason = " ".join(reason.split())
    if not reason:
        print("refused: --reason must say why", file=sys.stderr)
        return 1
    files, bad = read_lock(root)
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 1
    rels = []
    for arg in paths:
        rel, why = _rel(root, arg)
        if why or rel not in files:
            print(f"refused {arg}: {why or 'not frozen'}", file=sys.stderr)
            return 1
        if rel not in rels:
            rels.append(rel)
    for rel in rels:
        state = "MISSING" if not (root / rel).is_file() else ("changed" if sha256(root / rel) != files[rel] else "unchanged")
        print(f"== {rel} ({state}) ==\n{_diff_stat(root, rel)}")
        if state == "MISSING" and not remove:
            print(f"refused {rel}: the file is missing; thaw it with --remove to drop the entry", file=sys.stderr)
            return 1
        if state == "unchanged" and not remove:
            print(f"refused {rel}: unchanged, nothing to thaw", file=sys.stderr)
            return 1
    today = datetime.date.today().isoformat()
    want = f"thaw {today}"
    try:
        answer = input(f"{'Drop' if remove else 'Re-hash'} {len(rels)} frozen file(s). Type `{want}` to confirm: ")
    except EOFError:
        answer = ""
    if answer.strip() != want:
        print("not confirmed; nothing changed", file=sys.stderr)
        return 1
    for rel in rels:
        if remove:
            del files[rel]
        else:
            files[rel] = sha256(root / rel)
    write_lock(root, files)
    log = root / LOG_REL
    old = log.read_text("utf-8") if log.exists() else LOG_HEADER + "\n"
    if old and not old.endswith("\n"):
        old += "\n"
    log.write_text(f"{old}{today}\t{', '.join(rels)}\t{'removed: ' if remove else ''}{reason}\n", "utf-8")
    print(f"{'dropped' if remove else 're-hashed'}: {', '.join(rels)}; logged in {LOG_REL}")
    return 0


def main(argv=None, root: Path = ROOT) -> int:
    ap = argparse.ArgumentParser(prog="frozen.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="every listed file exists with its hash")
    c.add_argument("--history", action="store_true", help="also compare the lock with HEAD and HEAD^ and the log")
    f = sub.add_parser("freeze", help="add files to the lock (never changes an entry)")
    f.add_argument("paths", nargs="+")
    t = sub.add_parser("thaw", help="re-hash or drop entries; maintainer, in a terminal only")
    t.add_argument("paths", nargs="+")
    t.add_argument("--reason", required=True)
    t.add_argument("--remove", action="store_true", help="drop the entries instead of re-hashing them")
    sub.add_parser("list", help="the frozen paths")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        problems = check(root)
        if a.history:
            more, notes = history_problems(root)
            problems += more
            for n in notes:
                print(f"note: {n}")
        if problems:
            print("\n".join(problems), file=sys.stderr)
            print(f"frozen check FAILED: {len(problems)} problem(s). A frozen file is not edited to make a change pass; "
                  f"if the change is intended the maintainer runs `python3 tools/frozen.py thaw PATH --reason ...` "
                  f"in a terminal.", file=sys.stderr)
            return 1
        print(f"frozen check OK: {len(read_lock(root)[0])} file(s)")
        return 0
    if a.cmd == "freeze":
        return cmd_freeze(root, a.paths)
    if a.cmd == "thaw":
        return cmd_thaw(root, a.paths, a.reason, a.remove)
    files, bad = read_lock(root)
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 1
    print("\n".join(sorted(files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
