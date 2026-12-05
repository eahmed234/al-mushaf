"""The uṣūl freeze (Eisa, 2026-12-02): a farsh batch does not change the uṣūl; an uṣūl problem it meets becomes an entry of
data/usul_problems.yaml instead of a fix.

    python3 -m pipeline.usul_freeze [--base HEAD]          # which frozen files differ from the base (exit 1 if any)

`pipeline.batch` (both halves) runs the three checks below and stops when one fails; `--thaw "reason"` is the only way past
(for the orchestrator's audited fixes; it is printed loudly and recorded in the batch report).

1. **Frozen files** (`FROZEN`, below): any of them that differs from the base revision (`--base`, default HEAD: the audited
   state), tracked or new, stops the batch before it does anything. Byte for byte, by git.
2. **Frozen sūrahs** (guard 1 of `pipeline.usul_guard`): any word of the sūrahs before the batch whose text, other texts or
   rules changed. When no frozen file changed, the cause can only be the farsh (data/farsh_books, data/farsh_text, the
   rows), so the per-file attribution (613 s in batch 2) is skipped.
3. **Uṣūl-only differences** (`checks.usul_debt` on the batch's sūrahs): an open uṣūl-only row (rāwī, slot) stops the batch
   unless data/usul_problems.yaml has an open or ruled entry naming that slot and rāwī; after the writers (`--after`) an
   unread row (a word found on a farsh page by a search only) does too, since the batch has read its pages by then; and
   so does an open finding of guard 3 (farsh against uṣūl: restates, contradicts, double) without an entry or an
   explanation in data/farsh_usul_explained.yaml (optional: not created until a first finding is read and found right).
4. **KFGQPC on the batch** (after the writers; the blind spot of 3, closed 2026-12-02): every open row of `checks.api` in the
   batch's sūrahs (a word KFGQPC's print reads otherwise, not in data/kfgqpc_explained.yaml) that no open or ruled entry of
   data/usul_problems.yaml covers. `checks.usul_debt` counts a difference that changes a letter as farsh-like, so an uṣūl
   rule that changes a letter (Warsh's الذيب, al-Sūsī's رويا) hid there in batch 3; this check sees every row.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Everything that decides an uṣūl reading (2026-12-02). Directories end in "/".
FROZEN = [
    # the tables and what the engine reads beside them
    "data/usul/",              # one table per category: wujūh, cases per rāwī, listed entries and their places
    "data/categories.yaml",    # the 37 categories the tables are keyed by (usul_tables reads it)
    "data/profiles.yaml",      # the reviewed profiles: which categories exist, the wujūh order (usul_tables, profiles)
    "data/place_wujuh.yaml",   # wujūh fixed at named places (the API reads it)
    "data/constraints.yaml",   # which wujūh go together (taḥrīr pairs: Warsh's badal with dhawāt al-yāʾ, سوءات)
    "data/tahrir/",            # al-Budūr's and al-Ḍabbāʿ's taḥrīr tables (the API reads them)
    "data/counts.yaml",        # the verse ends per count: the ruʾūs al-āy (imālah) are read from them
    "data/spine/",             # the slots of Ḥafṣ's text every rule is anchored to
    # how the tables are made (rerunning these rewrites data/usul)
    "pipeline/unified/", "pipeline/open_sort.yaml",
    "pipeline/unify.py", "pipeline/unify_answers.py", "pipeline/unify_fill.py", "pipeline/unify_gaps.py",
    "pipeline/unify_merge.py", "pipeline/unify_profiles.py",
    "pipeline/anchor.py",      # places the listed entries (PINS): a wrong place is an uṣūl problem, not a farsh fix
    # the engine
    "mushaf_data/usul.py", "mushaf_data/usul_tables.py", "mushaf_data/cases.py", "mushaf_data/generate.py",
    "mushaf_data/occurrences.py", "mushaf_data/waqf.py", "mushaf_data/constraints.py", "mushaf_data/profiles.py",
    "mushaf_data/counts.py", "mushaf_data/ruwat.py", "mushaf_data/spine.py", "mushaf_data/text.py",
    "mushaf_data/api.py",      # applies the uṣūl to every text, farsh texts included, and picks the wujūh at a place
    "mushaf_data/switches.py",  # a switched choice's text, from the default reading's recorded walk (Mushaf.switches)
]
# Not frozen, on purpose: the farsh (data/farsh_books, data/farsh_text, data/farsh, pipeline/farsh_*.py, pipeline/out), what
# the checks count as explained (data/kfgqpc_explained.yaml, data/coverage_explained.yaml, data/farsh_usul_explained.yaml),
# mushaf_data/farsh_features.py (the farsh's own features), mushaf_data/diff.py (a check's helper), the checks and the guards
# themselves (checks/, pipeline/usul_guard.py, this file), and data/usul_problems.yaml (a batch writes it).

THAW_BANNER = "!" * 100


def _git(*args: str, root: Path = ROOT) -> str:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout


def changed(base: str = "HEAD", root: Path = ROOT, frozen: list[str] = FROZEN) -> list[str]:
    """Frozen files that differ from `base` in the working tree: changed, deleted or staged (git diff against the base) and
    new (untracked, not ignored)."""
    specs = [f.rstrip("/") for f in frozen]
    tracked = _git("diff", "--name-only", base, "--", *specs, root=root).split()
    new = _git("ls-files", "--others", "--exclude-standard", "--", *specs, root=root).split()
    return sorted(set(tracked) | set(new))


def refuse_message(files: list[str], base: str) -> str:
    return ("\nSTOPPED by the uṣūl freeze (Eisa, 2026-12-02): frozen files differ from " + base + ":\n"
            + "".join(f"  - {f}\n" for f in files)
            + "A farsh batch does not change the uṣūl. Put the change back (git diff " + base + " -- <file>) and write the problem in\n"
              "data/usul_problems.yaml instead (python3 -m pipeline.usul_problems). Only the orchestrator's audited fix may pass, with\n"
              "--thaw \"reason\".\n")


def thaw_message(reason: str, files: list[str]) -> str:
    return (f"\n{THAW_BANNER}\n!!! THAW: the uṣūl freeze is overridden (--thaw): {reason}\n"
            + (f"!!! frozen files changed: {', '.join(files)}\n" if files else "!!! no frozen file changed\n")
            + "!!! Every stop of the freeze is reported but does not stop this run. For the orchestrator's audited fixes only.\n"
            + f"{THAW_BANNER}\n")


def debt_rows(suras: list[int], jobs: int | None = None) -> list[dict]:
    """`checks.usul_debt`'s rows for the sūrahs (every rāwī KFGQPC prints)."""
    import os

    from checks import usul_debt
    from checks.kfgqpc import FILES
    return usul_debt.run(suras, list(FILES), jobs or os.cpu_count() or 1)


def api_rows(suras: list[int], jobs: int | None = None) -> list[dict]:
    """`checks.api`'s open rows for the sūrahs (every rāwī KFGQPC prints, explained words left out)."""
    import os
    from concurrent.futures import ProcessPoolExecutor

    from checks import api
    from checks.kfgqpc import FILES
    todo = [(r, s) for s in suras for r in FILES]
    jobs = jobs or os.cpu_count() or 1
    if jobs > 1 and len(todo) > 1:
        with ProcessPoolExecutor(min(jobs, len(todo)), initializer=api._init, initargs=("books",)) as ex:
            got = list(ex.map(api._job, todo))
    else:
        api._init("books")
        got = [api._job(t) for t in todo]
    return [{"rawi": x[0], "slot": x[1], "hafs": x[2], "engine": x[3], "kfgqpc": x[4]}
            for _, rows in got for x in rows if "[explained:" not in str(x[4])]


def verdict(*, frozen_changed: list[str], frozen_words: list[dict] | None, debt: dict | None, farsh: dict | None,
            after: bool, problems: list[dict], api: list[dict] | None = None) -> dict:
    """What stops the batch, from the guards' results. `debt` is `usul_debt.split`'s dict of the batch's rows; `farsh` is
    guard 3's result. A (rāwī, slot) a problem entry covers does not stop it."""
    from .usul_problems import covers
    cov = covers(problems)
    stop: list[str] = []
    out: dict = {"frozen_changed": frozen_changed, "documented": [], "undocumented": []}
    if frozen_changed:
        stop.append(f"frozen files changed: {', '.join(frozen_changed)}")
    if frozen_words:
        out["frozen_words"] = len(frozen_words)
        stop.append(f"{len(frozen_words)} words of the frozen sūrahs changed (guard 1)")
    kinds = [("open", "uṣūl-only open"), ("letter_no_farsh", "a letter differs, no farsh place")] + ([("unread", "unread")] if after else [])
    for k, name in kinds:
        for r in (debt or {}).get(k, []):
            row = {"rawi": r["rawi"], "slot": r["slot"], "hafs": r["hafs"], "engine": r.get("engine"), "kfgqpc": r["kfgqpc"],
                   "kind": name, "problem": cov.get((r["rawi"], r["slot"]))}
            (out["documented"] if row["problem"] else out["undocumented"]).append(row)
    seen = {(r["rawi"], r["slot"]) for r in out["documented"] + out["undocumented"]}
    for r in api or []:
        if (r["rawi"], r["slot"]) in seen:
            continue
        row = {**r, "kind": "KFGQPC open", "problem": cov.get((r["rawi"], r["slot"]))}
        (out["documented"] if row["problem"] else out["undocumented"]).append(row)
    if farsh:
        for x in farsh.get("items", []):
            if x["kind"] in ("restates", "contradicts", "contradicts_feature", "double", "error") and not x.get("explained"):
                row = {"rawi": x["rawi"], "slot": x["slot"], "hafs": x.get("hafs"), "engine": x.get("uf"), "kfgqpc": None,
                       "kind": f"guard 3 {x['kind']}", "detail": x.get("detail"), "problem": cov.get((x["rawi"], x["slot"]))}
                (out["documented"] if row["problem"] else out["undocumented"]).append(row)
    if out["undocumented"]:
        stop.append(f"{len(out['undocumented'])} uṣūl differences without an entry in data/usul_problems.yaml")
    out["stop"] = stop
    return out


def report(v: dict, thaw: str | None) -> str:
    L = ["### The uṣūl freeze", ""]
    if thaw:
        L += [f"**THAW used: {thaw}** (the stops below were reported, not enforced)", ""]
    L.append("**Stopped:** " + "; ".join(v["stop"]) if v["stop"] else "Passed: no frozen file changed, no frozen word changed, "
             "every uṣūl difference of the batch's sūrahs documented.")
    if v.get("complete") is False:
        L.append("(guards skipped with --no-guards: not a clean run)")
    L.append("")
    for k, title in (("undocumented", "Uṣūl differences without an entry (each needs one in data/usul_problems.yaml, or a farsh fix)"),
                     ("documented", "Uṣūl differences documented in data/usul_problems.yaml (do not stop the batch)")):
        rows = v.get(k) or []
        L += [f"#### {title}: {len(rows)}", ""]
        L += [f"- {r['kind']}: {r['rawi']} {r['slot']} {r['hafs'] or ''} · engine {r['engine'] or '-'} · KFGQPC {r['kfgqpc'] or '-'}"
              + (f" · {r['detail']}" if r.get("detail") else "") + (f" → **{r['problem']}**" if r.get("problem") else "") for r in rows]
        L.append("")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", default="HEAD")
    a = ap.parse_args()
    ch = changed(a.base)
    if ch:
        print(refuse_message(ch, a.base))
        sys.exit(1)
    print(f"frozen files as at {a.base}: {len(FROZEN)} paths, none changed")


if __name__ == "__main__":
    main()
