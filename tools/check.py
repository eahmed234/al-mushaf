"""Check an edit to the farsh or the uṣūl: is the data well formed, and what does the edit
change in the readings?

    python3 tools/check.py                  # the working tree against HEAD (your uncommitted edits)
    python3 tools/check.py --base main      # everything since main, committed or not
    python3 tools/check.py --surah 18 19    # read these sūrahs, whatever the record says
    python3 tools/check.py --json           # print the JSON report instead of the text (for a program)
    python3 tools/check.py --ship           # tools/ship.py's: leave out what its own steps check (the statements and
                                            # relations: ./mushaf check; book quotes: checks.book_quotes), and
                                            # run ./mushaf audit with the record check, of one reading of the rows

The stages, in order:

1. **What changed.** The files that differ from the base (`git diff BASE` and untracked files), and the entries in them:
   farsh places, farsh texts.
2. **Well formed.** The farsh of the sūrahs in data/farsh_books and data/farsh_text (checks/farsh_written.py: slots, rāwī ids,
   cites, the twenty split once, the two files agreeing, the rasm, the marks a reading names), data/statements and
   data/relations (mushaf_model/validate.py: keys, values, ruwāt, slots, lemmas, tags, cites, two statements on one
   site), and long Arabic runs and a book's words in the changed files (the repo is public: no book text;
   `checks/book_quotes.py`). Each is asked of the base too, and only what the base did not already have is reported.
3. **What it changes in the readings.** The rows (rāwī, sūrah) `./mushaf record check` says moved, those the record
   was retaken for since the base, and those whose explained KFGQPC words changed: each read over the base's data and
   now, word by word: the text, the texts his other wujūh give, the rules and the farsh statements; KFGQPC's verdict on
   each word for the eight ruwāt it prints; and where a row's stops moved, the word stopped on. Where the engine's
   source changed, the base cannot be read with it: the report then gives the words the record names.

Problems (exit 1): a malformed file; a word that agreed with KFGQPC and now differs, unless data/kfgqpc_explained.yaml
explains it; a key that no row of the record has a rule of. To look at (exit 0): a long Arabic run.
The whole report is build/check/report.md, and build/check/report.json for a program.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT = ROOT / "build" / "check"
RECORD = "tests/recorded/model.json"
SHOW = 30  # lines per list on the terminal; the report has them all

# files no reading depends on
NO_READING = ("data/layout/", "data/ledger/", "data/matn/", "data/kfgqpc_explained.yaml")
ENGINE_SOURCE = ("engine/src/", "engine/Cargo.")
ARABIC_RUN = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿ]+(?:[\s،؛:.,()«»\"'\-]+[؀-ۿݐ-ݿࢠ-ࣿ]+)*")
QURAN_KEYS = re.compile(r"^\s*(?:-\s*)?(?:hafs|text|words|value)\s*:")  # YAML lines holding Ḥafṣ's or a reading's words
TEXT_SUFFIXES = (".py", ".md", ".yaml", ".yml", ".ts", ".mjs", ".txt", ".tsv", ".rs")


# --- 1. what changed --------------------------------------------------------------------------------------------------

def git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


def base_tree(rev: str = "HEAD") -> Path:
    """A folder with the base revision's data/, unpacked once for each data tree (build/check/base/)."""
    d = OUT / "base" / git("rev-parse", f"{rev}:data").strip()[:12]
    if not d.exists():
        tmp = d.with_name(d.name + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        arch = subprocess.run(["git", "archive", rev, "data"], cwd=ROOT, capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(tmp)], input=arch, check=True)
        tmp.rename(d)
    return d


def changed_files(base: str) -> list[str]:
    """Paths that differ between the base and the working tree, untracked files included (not ignored ones)."""
    tracked = git("diff", "--name-only", "-z", base, "--").split("\0")
    new = git("ls-files", "--others", "--exclude-standard", "-z").split("\0")
    return sorted({p for p in tracked + new if p})


def kind(path: str) -> str:
    if re.fullmatch(r"data/farsh_books/\d{3}\.yaml", path):
        return "farsh_books"
    if re.fullmatch(r"data/farsh_text/\d{3}\.yaml", path):
        return "farsh_text"
    if path.startswith(NO_READING):
        return "register"
    if path.startswith(("data/", *ENGINE_SOURCE)):
        return "engine"
    return "other"


def _load(path: Path):
    from mushaf_core import yamlio
    return yamlio.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None


def _sura(slot) -> int:
    return int(str(slot).split(":")[0])


def _changes(path: str, a: dict, b: dict) -> list[dict]:
    """The places (key: a tuple of slots) added, removed or changed between two maps of a file."""
    change = lambda k: "added" if k not in a else "removed" if k not in b else "changed"  # noqa: E731
    return [{"file": path, "place": list(k), "change": change(k)}
            for k in sorted(set(a) | set(b), key=lambda p: [_slot_key(x) for x in p]) if a.get(k) != b.get(k)]


def farsh_entry_changes(base_dir: Path, path: str) -> list[dict]:
    """The places of a data/farsh_books file whose entries were added, removed or changed."""
    def by_place(entries):
        d = defaultdict(list)
        for e in entries or []:
            if isinstance(e, dict):
                d[tuple(map(str, e.get("place") or []))].append(json.dumps(e, ensure_ascii=False, sort_keys=True))
        return d
    return _changes(path, by_place(_load(base_dir / path)), by_place(_load(ROOT / path)))


def farsh_text_changes(base_dir: Path, path: str) -> list[dict]:
    def by_slot(entries):
        return {(s,): e for s, e in (entries or {}).items()}
    return _changes(path, by_slot(_load(base_dir / path)), by_slot(_load(ROOT / path)))


# --- 2. well formed ---------------------------------------------------------------------------------------------------

def _finding(check: str, file: str, at: str, message: str) -> dict:
    return {"check": check, "where": f"{file} {at}".strip(), "message": message}


def farsh_findings(data: Path) -> list[dict]:
    """data/farsh_books and data/farsh_text (checks.farsh_written.sura), every sūrah in the folder `data`."""
    from checks import farsh_written
    from mushaf_core import farsh
    out = []
    for n in sorted({int(f.stem) for k in ("farsh_books", "farsh_text") for f in (data / k).glob("[0-9][0-9][0-9].yaml")}):
        try:
            entries, texts = farsh.books(n, data), farsh.texts(n, data)
        except Exception as ex:  # noqa: BLE001 (a YAML error, reported as such)
            out.append(_finding("farsh", f"sūrah {n}", "", f"does not load: {ex}"))
            continue
        out += [_finding("farsh", f"sūrah {n}", at, m) for at, m in farsh_written.sura(n, entries, texts, data)]
    return out


def statements_findings(data: Path) -> list[dict]:
    """data/statements and data/relations (mushaf_model.validate.problems)."""
    from mushaf_model.validate import problems
    return [_finding("statements", "data/statements", "", m) for m in problems(data / "statements", data / "relations")]


def arabic_runs(text: str, path: str) -> Counter:
    """Arabic runs long enough to be a book's sentence: 15 words or more in data/ (a farsh `reading` is the book's words
    for a reading, up to 14 in the files), 6 or more elsewhere. Lines holding Ḥafṣ's or a reading's words skipped."""
    least = 15 if path.startswith("data/") else 6
    out: Counter = Counter()
    for ln in text.splitlines():
        if QURAN_KEYS.match(ln):
            continue
        for m in ARABIC_RUN.finditer(ln):
            n = len(re.findall(r"[؀-ۿݐ-ݿࢠ-ࣿ]+", m.group()))
            if n >= least:
                out[m.group()] += 1
    return out


def book_text_findings(base: str, paths: list[str]) -> list[dict]:
    out = []
    for p in paths:
        f = ROOT / p
        if not f.is_file() or not p.endswith(TEXT_SUFFIXES) or p.startswith(("data/layout/", "data/spine/")):
            continue
        try:
            old = git("show", f"{base}:{p}")
        except subprocess.CalledProcessError:
            old = ""
        new_runs = arabic_runs(f.read_text(encoding="utf-8", errors="replace"), p) - arabic_runs(old, p)
        for run in new_runs:
            n = len(run.split())
            out.append(_finding("book text", p, "", f"an Arabic run of {n} words ({run[:40]}…): if it is a book's text, "
                                                    "put its page's cite here instead"))
    return out


def book_quote_findings(base: str, paths: list[str]) -> tuple[list[dict], str]:
    """(problems, why not run): a book's words (checks/book_quotes.py: five words or more found in a book and not the Qurʾān's,
    or a short phrase in quotation marks) that a changed file has and the base's file did not. Needs books/ and sources/."""
    from checks import book_quotes as BQ
    files = [p for p in paths if (ROOT / p).is_file() and not p.endswith(BQ.SKIP_SUFFIXES)]
    texts = {}
    for p in files:
        try:
            t = (ROOT / p).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if BQ.HAS_ARABIC.search(t):
            texts[p] = t
    if not texts:
        return [], ""
    why = BQ.inputs_present()
    if why:
        return [], why
    det, allow, out = BQ.detector(), BQ.load_allow(), []
    for p, t in texts.items():
        try:
            old = {h.sha for h in det.find(git("show", f"{base}:{p}"), p)}
        except subprocess.CalledProcessError:
            old = set()
        for h in det.find(t, p):
            if h.sha not in old and not BQ.allowed(h, allow):
                out.append(_finding("book quotes", p, f"line {h.line}", f"{h.words} words found in a book" +
                                    (" (a phrase in quotation marks)" if h.kind == "quoted" else "") +
                                    f" [{h.sha}]: the repo is public. Put its page's cite here instead"))
    return out, ""


def new_only(base: list[dict], now: list[dict]) -> tuple[list[dict], int]:
    """The findings of `now` the base did not have, and how many of the base's are gone."""
    key = lambda x: (x["check"], x["where"], x["message"])  # noqa: E731
    b, n = {key(x) for x in base}, {key(x) for x in now}
    return [x for x in now if key(x) not in b], len(b - n)


# --- 3. the readings, base and now ------------------------------------------------------------------------------------

PARTS = ("default", "options", "stops")   # the three hashes of a row of the record
MOVED = re.compile(r"^(\w+) (\d+): (?:([a-z, ]+) moved|not in the record)$", re.M)   # a row `mushaf record check` names


def record_check(surahs: list[int] | None = None, audit: bool = False) -> tuple[int, str]:
    """`./mushaf record check`: its status (1: a row moved, or the record misses a key) and what it printed. `audit`: with
    `./mushaf audit`'s verdict after it (3: only the audit is wrong, 4: both)."""
    cmd = [str(ROOT / "mushaf"), "record", "check", "--show", str(SHOW)]
    cmd += ["--surah", ",".join(map(str, surahs))] if surahs else []
    cmd += ["--audit"] if audit else []
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode not in ((0, 1, 3, 4) if audit else (0, 1)):
        raise SystemExit(f"./mushaf record check failed with status {r.returncode}:\n{r.stderr or r.stdout}")
    return r.returncode, r.stdout


UNCOVERED = ("no row of the record", "said not to be recorded")   # what a check of the whole record says of the keys


def audit_part(out: str) -> tuple[str, str]:
    """What `mushaf record check --audit` printed, as the record's lines and the audit's, which come after them."""
    lines = out.splitlines(keepends=True)
    n = next((i + 1 for i, ln in enumerate(lines) if re.match(r"\d+ rows read, ", ln)), len(lines))
    while n < len(lines) and lines[n].startswith(UNCOVERED):
        n += 1
    return "".join(lines[:n]), "".join(lines[n:])


def audit_findings(code: int, said: str) -> tuple[str, list[dict]]:
    """(its verdict's line, the problems) of the audit's lines and the status of the command. No verdict is a problem."""
    lines = [ln.strip() for ln in said.splitlines() if ln.strip()]
    verdict = next((ln for ln in lines if re.match(r"\d+ rows audited: ", ln)), "")
    found = [ln for ln in lines if ln != verdict]
    if not found and (code in (3, 4) or not verdict):
        found = [verdict or "./mushaf record check --audit gave no verdict of the audit"]
    return verdict, [_finding("audit", "", "", ln) for ln in found]


def moved_rows(out: str) -> dict[tuple[str, int], set[str]]:
    """(rāwī, sūrah) → the parts that moved, of what `mushaf record check` printed; a row the record lacks: all."""
    rows = {(m[1], int(m[2])): set(m[3].split(", ") if m[3] else PARTS) for m in MOVED.finditer(out)}
    said = re.search(r"^\d+ rows read, (\d+) not as recorded", out, re.M)
    if not said or int(said[1]) != len(rows):
        raise RuntimeError(f"cannot read what `mushaf record check` printed: {len(rows)} rows read out of it")
    return rows


def retaken(base: str) -> dict[tuple[str, int], set[str]]:
    """The rows the record was retaken for since the base: (rāwī, sūrah) → the parts whose hash is not the base's."""
    try:
        old = json.loads(git("show", f"{base}:{RECORD}"))["rows"]
    except (subprocess.CalledProcessError, ValueError, KeyError):
        return {}
    out = {}
    for name, now in json.loads((ROOT / RECORD).read_text(encoding="utf-8"))["rows"].items():
        was = old.get(name, [])
        if was != now:
            rawi, sura = name.split(":")
            out[rawi, int(sura)] = {p for i, p in enumerate(PARTS) if was[i:i + 1] != now[i:i + 1]}
    return out


def explained(data: Path) -> dict[tuple[str, str], str]:
    """(rāwī, slot) → the group of kfgqpc_explained.yaml in the folder `data`."""
    groups = _load(data / "kfgqpc_explained.yaml") or []
    return {(r, s): g["id"] for g in groups for r, ss in g["ruwat"].items() for s in ss}


def _rules(w) -> list:
    return sorted(([r.cat, r.table, r.case, r.chosen, sorted(r.wujuh), list(r.wujuh.get(r.chosen) or [])]
                   for r in w.rules), key=json.dumps)


@cache
def _mushaf(root: Path):
    from mushaf_model.api import Mushaf
    return Mushaf(root=root)


def read_row(root: Path, rawi: str, sura: int, known: dict) -> dict:
    """slot → [text, other texts, rules, farsh, KFGQPC] of the rāwī's sūrah over the data under `root`; `known`: that
    data's explained KFGQPC words."""
    import checks.api as A
    from checks.kfgqpc import FILES
    m, ref = _mushaf(root), str(sura)
    others = m.candidates(rawi, ref, stop=False)
    verdicts = {}
    if rawi in FILES:
        verdicts = {s: [st, k, known.get((rawi, s))] for s, (st, k) in A.check(rawi, sura, m)["status"].items()}
    return {w.slot: [w.text, sorted(t for t in others.get(w.slot, ()) if t != w.text), _rules(w),
                     sorted(f"{o.get('cite')}: {o.get('reading')}" for o in w.farsh), verdicts.get(w.slot)]
            for w in m.read(rawi, ref, stop=False)}


def _each(fn, pairs: list) -> list:
    """`fn(rāwī, sūrah)` of every pair, side by side (the engine's calls run in parallel)."""
    with ThreadPoolExecutor(len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else 4) as ex:
        return list(ex.map(lambda p: fn(*p), pairs))


def read_rows(root: Path, pairs: list[tuple[str, int]]) -> dict:
    """{rāwī: {sūrah: {slot: record}}} over the data under `root`."""
    import checks.api  # noqa: F401 - imported once, before the threads
    known = explained(root / "data")
    res: dict = {}
    for (r, s), words in zip(pairs, _each(lambda r, s: read_row(root, r, s, known), pairs)):
        res.setdefault(r, {})[str(s)] = words
    return res


def stops_of(root: Path, rawi: str, sura: int) -> dict[tuple[str, str], list]:
    """(slot, "stop" or "stop, LABEL") → [text, rules] of the word stopped on, at every āyah's end of the sūrah."""
    from mushaf_model.api import Mushaf
    m = Mushaf(root=root)
    ends = {s.rsplit(":", 1)[0]: s for s in m.span(rawi, str(sura))}   # āyah → its last slot
    out = {}
    for ref, slot in ends.items():
        for label in [None, *m.choices(rawi, ref, stop=True).get("waqf", {})]:
            try:
                w = m.read(rawi, ref, {"waqf": label} if label else None, True)[-1]
                got = [w.text, _rules(w)]
            except ValueError as e:
                got = [f"refused: {e}", []]
            out[slot, f"stop, {label}" if label else "stop"] = got
    return out


def stop_changes(old: dict, new: dict) -> list[tuple[str, str]]:
    """[(slot, what changed)] between two `stops_of`."""
    out = []
    for k in [*new, *(k for k in old if k not in new)]:
        p, q = old.get(k), new.get(k)
        if p == q:
            continue
        if p is None or q is None:
            what = f"{k[1]}: {'now' if p is None else 'no longer'} read {(q or p)[0]}"
        elif p[0] != q[0]:
            what = f"{k[1]}: {p[0]} → {q[0]}"
        else:
            what = f"{k[1]}: same text, its rules changed"
        out.append((k[0], what))
    return out


def moved_stops(base_dir: Path, pairs: list[tuple[str, int]]) -> dict:
    """{groups: the changes at the stops of these rows, the ruwāt of one change together; silent: the rows with none
    (their stops moved in what is not read on the word stopped on)}."""
    groups, silent = {}, []
    changed = _each(lambda r, s: stop_changes(stops_of(base_dir, r, s), stops_of(ROOT, r, s)), pairs)
    for (r, s), found in zip(pairs, changed):
        for k in found:
            groups.setdefault(k, []).append(r)
        if not found:
            silent.append(f"{r}:{s}")
    return {"groups": [{"slot": k[0], "what": k[1], "ruwat": rs}
                       for k, rs in sorted(groups.items(), key=lambda x: (_slot_key(x[0][0]), x[0][1]))],
            "silent": sorted(silent)}


def _slot_key(s: str):
    return tuple(int(re.match(r"\d+", x).group()) if re.match(r"\d+", x) else 0 for x in str(s).split(":")) + (str(s),)


def word_changes(old: dict, new: dict) -> list[dict]:
    """Every (rāwī, slot) whose reading differs (text, other texts, rules, farsh statements), with its KFGQPC verdicts."""
    out = []
    for r in old.keys() | new.keys():
        for s in old.get(r, {}).keys() | new.get(r, {}).keys():
            a, b = old.get(r, {}).get(s, {}), new.get(r, {}).get(s, {})
            for slot in a.keys() | b.keys():
                x, y = a.get(slot), b.get(slot)
                if (x or [None] * 4)[:4] != (y or [None] * 4)[:4]:
                    out.append({"rawi": r, "slot": slot, "old": x[:4] if x else None, "new": y[:4] if y else None,
                                "kfgqpc": [(x or [None] * 5)[4], (y or [None] * 5)[4]]})
    from mushaf_core.ruwat import RUWAT
    order = {r: i for i, r in enumerate(RUWAT)}
    return sorted(out, key=lambda c: (_slot_key(c["slot"]), order.get(c["rawi"], 99)))


def _open(k) -> bool:
    """A KFGQPC verdict that is an open difference: differs, and data/kfgqpc_explained.yaml does not explain it."""
    return bool(k) and k[0] == "differ" and not k[2]


def kfgqpc_changes(old: dict, new: dict) -> tuple[list[dict], list[dict]]:
    """Open KFGQPC differences that are new, and those that are gone, over every word read (an edit can shift the
    alignment, so not only the changed words)."""
    new_open, fixed = [], []
    for r in new.keys() | old.keys():
        for s in new.get(r, {}).keys() | old.get(r, {}).keys():
            a, b = old.get(r, {}).get(s, {}), new.get(r, {}).get(s, {})
            for slot in a.keys() | b.keys():
                kx, ky = (a.get(slot) or [None] * 5)[4], (b.get(slot) or [None] * 5)[4]
                if _open(ky) and not _open(kx):
                    before = ("had no verdict" if not kx else "agreed" if kx[0] == "agree" else f"differed, explained as {kx[2]}")
                    new_open.append({"rawi": r, "slot": slot, "ours": (b.get(slot) or [None])[0], "kfgqpc": ky[1],
                                     "before": before})
                elif _open(kx) and not _open(ky):
                    fixed.append({"rawi": r, "slot": slot, "ours": (b.get(slot) or [None])[0], "kfgqpc": kx[1],
                                  "now": (ky[0] + (" (explained: " + ky[2] + ")" if ky[2] else "")) if ky else "not compared"})
    key = lambda c: (_slot_key(c["slot"]), c["rawi"])  # noqa: E731
    return sorted(new_open, key=key), sorted(fixed, key=key)


def _rule_changes(x: list, y: list) -> list[str]:
    """What changed in each rule of a word's two records."""
    rb, ra = {r[0]: r for r in x[2]}, {r[0]: r for r in y[2]}
    out = []
    for c in sorted(rb.keys() | ra.keys()):
        p, q = rb.get(c), ra.get(c)
        if p == q:
            continue
        cite = f" ({', '.join(q[5])})" if q and q[5] else ""
        if not p:
            out.append(f"{c} now applies: {q[3]}{cite}")
        elif not q:
            out.append(f"{c} no longer applies (was {p[3]})")
        elif p[3] != q[3]:
            out.append(f"{c} {p[3]} → {q[3]}{cite}")
        elif p[4] != q[4]:
            out.append(f"{c} wujūh {'/'.join(p[4])} → {'/'.join(q[4])}{cite}")
        else:
            out.append(f"{c}: its table or case changed ({q[1]}: {q[2][:40]})")
    return out


def describe(x: list | None, y: list | None) -> str:
    """What changed in one word's reading, in words: the text, the other wujūh's texts, each rule, the farsh statements."""
    if not x:
        return "the word is new in his reading"
    if not y:
        return "the word is no longer in his reading"
    parts = []
    if x[0] != y[0]:
        parts.append(f"{x[0]} → {y[0]}" + (f" (his farsh: {'; '.join(y[3])})" if y[3] and x[3] == y[3] else ""))
    if x[1] != y[1]:
        parts.append(f"texts of his other wujūh: {'، '.join(x[1]) or 'none'} → {'، '.join(y[1]) or 'none'}")
    parts += _rule_changes(x, y)
    if x[3] != y[3]:
        parts.append("farsh: " + ("; ".join(y[3]) or "none") + (" (was " + ("; ".join(x[3]) or "none") + ")"))
    return "; ".join(parts) or "no visible change"


def kind_of(x: list | None, y: list | None) -> str:
    """What changed on a word without its texts, to count one kind of change over many words (one edit of a rule changes hundreds)."""
    if not x or not y:
        return describe(x, y)
    parts = _rule_changes(x, y)
    parts += ["farsh statements changed"] if x[3] != y[3] else []
    parts += ["texts of his other wujūh changed"] if x[1] != y[1] else []
    return "; ".join([*parts, "text changed" if x[0] != y[0] else "text same"])


def summary(changes: list[dict]) -> list[dict]:
    """The changes counted by kind: [{what, words, per_rawi, example}], most words first."""
    by: dict = {}
    for c in changes:
        k = kind_of(c["old"], c["new"])
        s = by.setdefault(k, {"what": k, "words": set(), "per_rawi": Counter(), "example": c["slot"]})
        s["words"].add(c["slot"])
        s["per_rawi"][c["rawi"]] += 1
    out = [{**s, "words": len(s["words"]), "per_rawi": dict(s["per_rawi"])} for s in by.values()]
    return sorted(out, key=lambda s: (-s["words"], s["what"]))


def group_changes(changes: list[dict], hafs: dict) -> list[dict]:
    """Changes grouped by slot and by what changed, ruwāt together: [{slot, hafs, what, ruwat, kfgqpc}]."""
    groups: dict = {}
    for c in changes:
        k = (c["slot"], describe(c["old"], c["new"]))
        g = groups.setdefault(k, {"slot": c["slot"], "hafs": hafs.get(c["slot"], ""), "what": k[1], "ruwat": [], "kfgqpc": {}})
        g["ruwat"].append(c["rawi"])
        kx, ky = c["kfgqpc"]
        a, b = (kx or ["–"])[0], (ky or ["–"])[0]
        if a != b or b == "differ":  # (an unchanged agreement is not shown)
            g["kfgqpc"][c["rawi"]] = [a, b]
    return list(groups.values())


# --- the run ----------------------------------------------------------------------------------------------------------

def compare_readings(rep: dict, base_dir: Path, pairs: list, rows: dict, source_changed: bool, log, stage) -> None:
    """Stage 3: the words and the stops of `pairs` at the base and now, and KFGQPC's verdicts. `rows`: pair → the parts
    of its row that moved."""
    from mushaf_core.spine import words
    log(f"reading {len(pairs)} (rāwī, sūrah) pairs …")
    new = read_rows(ROOT, pairs)
    unread, old = "the engine's source changed" if source_changed else "", {}
    if not unread:
        try:
            old = read_rows(base_dir, pairs)
        except ValueError as e:
            unread = f"the engine cannot read the base's data ({e})"
    changes = [] if unread else word_changes(old, new)
    new_open, fixed = kfgqpc_changes(old, new)
    hafs = words()
    rep["readings"] = {"unread": unread, "words": len({c["slot"] for c in changes}), "pairs": len(changes),
                       "per_rawi": dict(Counter(c["rawi"] for c in changes)), "summary": summary(changes),
                       "groups": group_changes(changes, hafs)}
    rep["kfgqpc"] = {"new_open": new_open, "fixed": fixed}
    before = lambda c: "" if unread else f" (it {c['before']} at the base)"  # noqa: E731
    rep["problems"] += [_finding("KFGQPC", c["slot"], c["rawi"],
                                 f"now reads {c['ours']}, KFGQPC prints {c['kfgqpc']}{before(c)}. If the page is "
                                 "right, explain it in data/kfgqpc_explained.yaml") for c in new_open]
    read = f"{len(rep['surahs'])} sūrahs, {len(pairs)} rows"
    if unread:
        stage("readings", f"{read} read now only, {unread}: KFGQPC {len(new_open)} open differences")
        stage("stops", f"not compared, {unread}")
        return
    stage("readings", f"{read}: {len(changes)} (rāwī, word) changed; KFGQPC {len(new_open)} new differences, "
                      f"{len(fixed)} fixed")
    st = rep["stops"] = moved_stops(base_dir, [p for p in pairs if "stops" in rows.get(p, ())])
    st["silent"] = sorted(set(st["silent"]) - {f"{c['rawi']}:{_sura(c['slot'])}" for c in changes})
    stage("stops", f"{len(st['groups'])} changed ({sum(len(g['ruwat']) for g in st['groups'])} rāwī-word pairs)")


def run(base: str = "HEAD", surahs: list[int] | None = None, log=print, ship: bool = False) -> dict:
    """`ship`: tools/ship.py runs `./mushaf check` and checks.book_quotes over the whole tree beside this, so the
    validator and the book quotes are left to them; and it has the audit from here."""
    os.chdir(ROOT)
    from mushaf_core.ruwat import RUWAT
    t0 = time.time()
    rep: dict = {"base": base, "files": [], "record": None, "surahs": [], "changed": [], "problems": [], "look_at": [],
                 "readings": None, "stops": None, "kfgqpc": None, "stages": []}

    def stage(name, note=""):
        rep["stages"].append(f"{name}{': ' + note if note else ''}")

    # 1. what changed
    paths = changed_files(base)
    base_dir = base_tree(base)
    for p in paths:
        f = {"path": p, "kind": kind(p)}
        if f["kind"] == "farsh_books":
            ch = farsh_entry_changes(base_dir, p)
        elif f["kind"] == "farsh_text":
            ch = farsh_text_changes(base_dir, p)
        else:
            ch = []
        f["surahs"] = sorted({_sura(s) for c in ch for s in c["place"]})
        rep["changed"] += ch
        rep["files"].append(f)
    kinds = {f["kind"] for f in rep["files"]}
    stage("what changed", f"{len(paths)} files")

    # 2. well formed
    checks = []
    if kinds & {"farsh_books", "farsh_text"} or any(p.startswith(("checks/farsh_", "mushaf_core/farsh")) for p in paths):
        checks.append(farsh_findings)
    if any(p.startswith(("data/statements/", "data/relations/", "engine/src/validate")) for p in paths):
        if ship:
            stage("statements", "left to ./mushaf check")
        else:
            checks.append(statements_findings)
    for fn in checks:
        found, gone = new_only(fn(base_dir / "data"), fn(ROOT / "data"))
        rep["problems"] += found
        stage(fn.__name__.replace("_findings", ""), f"{len(found)} new problems" + (f", {gone} of the base's gone" if gone else ""))
    found = book_text_findings(base, paths)
    rep["look_at"] += found
    stage("book text", f"{len(found)} long Arabic runs added")
    if ship:
        stage("book quotes", "left to checks.book_quotes")
    else:
        found, why = book_quote_findings(base, paths)
        rep["problems"] += found
        stage("book quotes", f"skipped: {why}" if why else f"{len(found)} new")

    # 3. the readings
    log("./mushaf record check …")
    code, out = record_check(surahs, audit=ship)
    if ship:
        out, said = audit_part(out)
        rep["audit"], found = audit_findings(code, said)
        rep["problems"] += found
        stage("audit", rep["audit"] or "no verdict")
        code = {3: 0, 4: 1}.get(code, code)   # (the record's own)
    rows = moved_rows(out)
    rep["record"] = {"moved": [f"{r}:{s}" for r, s in rows], "out": out.strip()}
    uncovered = [ln for ln in out.splitlines() if ln.startswith(UNCOVERED)]
    rep["problems"] += [_finding("record", "tests/recorded/model.json", "", ln) for ln in uncovered]
    if code and not rows and not uncovered:
        rep["problems"].append(_finding("record", "tests/recorded/model.json", "", out.strip()[-500:]))
    stage("record", f"{len(rows)} rows not as recorded")
    for p, parts in retaken(base).items():
        rows.setdefault(p, set()).update(parts)
    moved = explained(base_dir / "data").items() ^ explained(ROOT / "data").items()
    pairs = set(rows) | {(r, _sura(s)) for (r, s), _ in moved}
    if surahs:
        pairs = {(r, s) for r in RUWAT for s in surahs}
    rep["surahs"] = sorted({s for _, s in pairs})
    if pairs:
        from mushaf_core.spine import words
        size = Counter(_sura(s) for s in words())
        compare_readings(rep, base_dir, sorted(pairs, key=lambda p: (-size[p[1]], p)), rows,
                         any(p.startswith(ENGINE_SOURCE) for p in paths), log, stage)
    else:
        stage("readings", "no row moved")

    rep["seconds"] = round(time.time() - t0)
    rep["ok"] = not rep["problems"]
    return rep


def _ranges(xs: list[int]) -> str:
    out, i = [], 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1:
            j += 1
        out.append(str(xs[i]) if i == j else f"{xs[i]}-{xs[j]}")
        i = j + 1
    return ", ".join(out)


def markdown(rep: dict, limit: int | None = None) -> str:
    """The report as text; `limit`: at most that many lines per list (the terminal), with a count of the rest."""
    def cap(lines: list[str]) -> list[str]:
        if limit is None or len(lines) <= limit:
            return lines
        return lines[:limit] + [f"- … {len(lines) - limit} more in build/check/report.md"]
    L = [f"# Check against {rep['base']}", ""]
    record = rep.get("record") or {}
    if not rep["files"] and not record.get("moved") and not rep["problems"]:
        return "\n".join(L + [f"No changes against {rep['base']}.", ""])
    data = [f for f in rep["files"] if f["kind"] != "other"]
    rest = len(rep["files"]) - len(data)
    L += ["Changed: " + (", ".join(f"{f['path']} ({f['kind'].replace('_', ' ')})" for f in data) or "no data or engine file")
          + (f"; and {rest} other file{'s' if rest != 1 else ''}" if rest else ""), ""]
    L += [f"## Problems: {len(rep['problems'])}" if rep["problems"] else "## No problems", ""]
    item = lambda p: f"- **{p['check']}**" + (f" {p['where']}" if p["where"] else "") + f": {p['message']}"  # noqa: E731
    L += cap([item(p) for p in rep["problems"]])
    if rep["look_at"]:
        L += ["", f"## To look at: {len(rep['look_at'])}", ""]
        L += cap([item(p) for p in rep["look_at"]])
    if rep["changed"]:
        L += ["", "## What you changed", ""]
        L += cap([f"- {c['file']}: {c['change']} " + (", ".join(c["place"][:4]) + (" …" if len(c["place"]) > 4 else "")
                                                      if c["place"] else c.get("entry", ""))
                  + (f" ({', '.join(c['cite'])})" if c.get("cite") else "") for c in rep["changed"]])
    r = rep["readings"]
    said = [ln for ln in record.get("out", "").splitlines() if " rows read, " not in ln]
    unread = r and r.get("unread")
    if record.get("moved") and (unread or not (r and r["groups"])):
        L += ["", f"## What the record says moved: {len(record['moved'])} rows", ""]
        if unread:
            L += [f"The base's readings cannot be compared, since {unread}: the record's words are what there is.", ""]
        L += cap([f"    {ln.strip()}" if ln.startswith(" ") else f"- {ln}" for ln in said])
    if r is not None and not unread:
        L += ["", f"## What it changes in the readings (sūrahs {_ranges(rep['surahs'])}, base read at {rep['base']})", ""]
        if not r["groups"]:
            L.append("Nothing in the joined reading: every rāwī reads every word as before.")
        else:
            L.append(f"{r['words']} word{'s change' if r['words'] != 1 else ' changes'} ({r['pairs']} rāwī-word pair{'s' if r['pairs'] != 1 else ''}): "
                     + ", ".join(f"{k} {v}" for k, v in r["per_rawi"].items()))
            L += ["", "| change | words | per rāwī | e.g. |", "|---|---|---|---|"]
            L += cap([f"| {s['what']} | {s['words']} | " + ", ".join(f"{k} {v}" for k, v in s["per_rawi"].items())
                      + f" | {s['example']} |" for s in r["summary"]])
            L += ["", "Word by word:", ""]
            lines = []
            for g in r["groups"]:
                kf = "; ".join(f"{k} {a}→{b}" if a != b else f"{k} {b}" for k, (a, b) in g["kfgqpc"].items())
                lines.append(f"- {g['slot']} {g['hafs']} [{' '.join(g['ruwat'])}]: {g['what']}" + (f" (KFGQPC: {kf})" if kf else ""))
            L += cap(lines)
        st = rep["stops"]
        if st and any(st.values()):
            L += ["", f"## What it changes at the stops: {len(st['groups'])}", ""]
            L += cap([f"- {g['slot']} [{' '.join(g['ruwat'])}] {g['what']}" for g in st["groups"]])
            if st["silent"]:
                named = ", ".join(st["silent"][:20]) + (" …" if len(st["silent"]) > 20 else "")
                L += ["", f"{len(st['silent'])} rows moved at the stops in no āyah's last word (`./mushaf record check` "
                      f"names what): {named}"]
        fixed = rep["kfgqpc"]["fixed"]
        if fixed:
            L += ["", f"KFGQPC differences gone: {len(fixed)}", ""]
            L += cap([f"- {c['slot']} {c['rawi']}: {c['ours']} ({c['now']})" for c in fixed])
    L += ["", "## Checks run", ""] + [f"- {s}" for s in rep["stages"]] + ["", f"{rep.get('seconds', 0)} s.", ""]
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", default="HEAD", help="the revision to compare with (default HEAD: your uncommitted edits)")
    ap.add_argument("--surah", type=int, nargs="+", help="read these sūrahs, whatever the record says")
    ap.add_argument("--json", action="store_true", help="print the JSON report (build/check/report.json) instead of the text")
    ap.add_argument("--ship", action="store_true", help="as tools/ship.py runs it: without what its own steps check, and with the audit")
    a = ap.parse_args(argv)
    log = (lambda s: print(s, file=sys.stderr)) if a.json else print  # noqa: E731
    rep = run(a.base, a.surah, log=log, ship=a.ship)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "report.md").write_text(markdown(rep), encoding="utf-8")
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        print(markdown(rep, SHOW))
        print("Full report: build/check/report.md (JSON: build/check/report.json)")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
