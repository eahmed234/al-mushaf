#!/usr/bin/env python3
"""Claude Code PreToolUse hook: refuse an agent's edit of a frozen file (the speed bump in front of tools/frozen.py).

Registered in .claude/settings.json for Edit, Write, NotebookEdit and Bash. It reads the event JSON on stdin and
exits 2 with the reason on stderr to refuse; an event it cannot read, or a tool it does not watch, exits 0.

Refused:
  * Edit / Write / NotebookEdit of a path listed in tests/frozen.lock, of tests/frozen.lock, tests/frozen.log,
    tools/frozen.py, tools/frozen_hook.py or .claude/settings.json (the paths are resolved: `..`, symlinks, a
    relative path taken from the event's cwd);
  * a Bash command that mentions `frozen` together with `thaw`;
  * a Bash command that names one of those files (full path or file name) together with a writing form: a
    redirect into it, tee, sed -i, perl -pi, mv, rm, cp, install, ln, dd, truncate, git checkout / restore / apply /
    reset / stash / clean / mv / rm, or python run with -c, `-` or a heredoc.
Reading (cat, grep, git diff, running the tests, `frozen.py check`, `frozen.py freeze`) passes. False refusals are
accepted; the list is deliberately blunt. It cannot see a path built inside a script or a variable, a patch file given
to `git apply`, or a program that writes the file indirectly: the lock, the log and the check in tests/test_frozen.py
are the tripwire behind it.

The list of guards is repeated here so the hook still works if tools/frozen.py is broken (a test keeps them equal).
"""
import json
import os
import re
import sys

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
GUARDS = ("tests/frozen.lock", "tests/frozen.log", "tools/frozen.py", "tools/frozen_hook.py", ".claude/settings.json")
LOCK = "tests/frozen.lock"
FILE_TOOLS = ("Edit", "Write", "NotebookEdit", "MultiEdit")
PATH_KEYS = ("file_path", "notebook_path", "path")
WRITING = re.compile(
    r"(?<![\w-])(tee|mv|rm|cp|install|ln|dd|truncate|ed|ex)(?![\w-])"
    r"|(?<![\w-])sed\b[^|;&]*\s-[A-Za-z]*i"
    r"|(?<![\w-])perl\b[^|;&]*\s-[A-Za-z]*[pi]"
    r"|(?<![\w-])awk\b[^|;&]*inplace"
    r"|\bgit\s+(?:-\S+\s+)*(?:checkout|restore|apply|am|reset|stash|clean|mv|rm|rebase|cherry-pick|revert|merge)\b"
    r"|\bpython[\d.]*\s+(?:-\S+\s+)*(?:-\S*c\S*\s|-\s|-$|<)"
    r"|<<"
)


def frozen_paths():
    """The lock's paths; empty if the lock cannot be read (the fixed guards still apply)."""
    try:
        with open(os.path.join(ROOT, LOCK), encoding="utf-8") as f:
            files = json.load(f)["files"]
        return [p for p in files if isinstance(p, str)]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def protected(extra=None):
    """repo-relative path -> why it is protected."""
    out = {p: "listed in tests/frozen.lock" for p in (extra if extra is not None else frozen_paths())}
    for g in GUARDS:
        out[g] = "part of the freeze itself"
    return out


def refusal(path, why):
    return (f"{path} is frozen ({why}). A frozen file is not edited to make a change pass: a failing frozen test means "
            f"the change is wrong. If the change is intended, the maintainer runs "
            f"`python3 tools/frozen.py thaw {path} --reason ...` in a terminal (it cannot be done from here).")


def check_file(path, cwd, prot):
    base = cwd if isinstance(cwd, str) and os.path.isabs(cwd) else ROOT
    full = os.path.realpath(path if os.path.isabs(path) else os.path.join(base, path))
    for rel, why in prot.items():
        if full == os.path.realpath(os.path.join(ROOT, rel)):
            return refusal(rel, why)
    return None


def check_bash(cmd, prot):
    if re.search(r"frozen", cmd) and re.search(r"\bthaw\b", cmd):
        return ("thaw is for the maintainer's terminal only: a frozen file is not edited to make a change pass. If the "
                "change is intended, the maintainer runs `python3 tools/frozen.py thaw PATH --reason ...` there.")
    # `2>&1`, `>&2`, `> /dev/null` write nothing of ours
    plain = re.sub(r"\d*>&\d*-?|\d*>>?\s*/dev/null", " ", cmd)
    for rel, why in prot.items():
        names = {rel, os.path.basename(rel)}
        if not any(n in cmd for n in names):
            continue
        redirect = re.compile(r">>?\s*[\"']?[^\s;&|\"']*" + "(?:" + "|".join(re.escape(n) for n in names) + ")")
        if redirect.search(plain) or WRITING.search(plain):
            return refusal(rel, why)
    return None


def decide(event, prot=None):
    """The refusal text for an event, or None to let it through."""
    if not isinstance(event, dict):
        return None
    tool, inp = event.get("tool_name"), event.get("tool_input")
    if not isinstance(inp, dict):
        return None
    prot = protected() if prot is None else prot
    if tool in FILE_TOOLS:
        for key in PATH_KEYS:
            if isinstance(inp.get(key), str) and inp[key]:
                r = check_file(inp[key], event.get("cwd"), prot)
                if r:
                    return r
    elif tool == "Bash" and isinstance(inp.get("command"), str):
        return check_bash(inp["command"], prot)
    return None


def main():
    try:
        event = json.loads(sys.stdin.read())
        reason = decide(event)
    except Exception:           # unreadable event or an internal slip: fail open; the lock and the check still stand
        return 0
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
