"""Check an edit to the farsh or the uṣūl, made by hand or by an agent: is the data well formed, and what does the edit
change in the readings?

    python3 tools/check.py                  # the working tree against HEAD (your uncommitted edits)
    python3 tools/check.py --base main      # everything since main, committed or not
    python3 tools/check.py --surah 18 19    # read these sūrahs, whatever the edit touched
    python3 tools/check.py --tests          # also run `tools/test.py --changed` (after a data edit: the whole suite, minutes)
    python3 tools/check.py --json           # print the JSON report instead of the text (for agents)

The stages, in order:

1. **What changed.** The files that differ from the base (`git diff BASE` and untracked files), and the entries in them:
   farsh places, farsh texts, farsh edits (data/farsh_edits).
2. **Well formed.** Each kind of data file the edit touched is checked whole, at the base and now, and only what the
   base did not already have is reported (the built files have shapes a stricter check would call wrong, so the base is
   the measure): data/farsh_books (fields, rāwī ids, cites, places on the spine), data/farsh_text (all twenty ruwāt, one
   base group holding Ḥafṣ's word, khulf, each `from` still naming its option: an entry inserted above shifts the
   indices), data/farsh_edits (names, slots, one kind per edit, cites; pipeline/farsh_edits.py), data/statements and
   data/relations (mushaf_model/validate.py: keys, values, ruwāt, slots, lemmas, tags, cites, two statements on one
   site), data/usul_problems.yaml, and long Arabic runs in the changed files (the repo is public: no book text).
3. **What it changes in the readings.** Every rāwī's reading of the sūrahs the edit can reach (a farsh file: its sūrah;
   the statements, the relations or the engine: all 114), read at the base and now, word by word: the text, the texts his other wujūh
   give, the rules and the farsh statements; and KFGQPC's verdict on each word for the eight ruwāt it prints. Only the
   (rāwī, sūrah) pairs whose reading is not the base's record are read for this (`moved_pairs`; `--surah` reads all asked).
4. **Witnesses.** al-Futūḥ on each farsh word whose text changed (needs ../mushaf); checks.farsh_written. Then **stale**: each built farsh file the edit can reach against what its
   rebuild makes now (data/farsh_books from the rows, fixes and edits; data/farsh_text from those and the written texts).
5. **Tests**, with `--tests`: `tools/test.py --changed`. Off by default: a data edit runs the whole suite, which with
   the result cache cold takes minutes; run `python3 tools/test.py` before you commit.

Problems (exit 1): a malformed file; a word that agreed with KFGQPC and now differs, unless data/kfgqpc_explained.yaml
explains it; a farsh_written finding; a built farsh file that is not what its rebuild makes (a hand edit there
is lost: make it in data/farsh_edits; or the edits want `python3 -m pipeline.farsh_edits apply`); an edit that does not
apply; a failing test (with `--tests`). To look at (exit 0): al-Futūḥ newly differing, a long Arabic run. The whole report is
build/check/report.md, and build/check/report.json for agents. Readings are cached per (tree, rāwī, sūrah) in
build/cache/check/, so a second run on the same base costs only the reading of the edited tree.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

# Only the standard library at the top: the reading workers put another tree (the base) first on sys.path before they
# import the engine, so nothing of the project may be imported before that.
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "check"
CACHE = ROOT / "build" / "cache" / "check"
ALL = list(range(1, 115))
SHOW = 30  # lines per list on the terminal; the report has them all

# files no reading depends on
NO_READING = ("data/layout/", "data/corrections/", "data/kfgqpc_explained.yaml", "data/usul_problems.yaml")
NOT_ENGINE = ("mushaf_core/cache.py", "mushaf_core/reach.py", "mushaf_core/diff.py", "mushaf_core/paths.py")  # helpers no reading goes through
ARABIC_RUN = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿ]+(?:[\s،؛:.,()«»\"'\-]+[؀-ۿݐ-ݿࢠ-ࣿ]+)*")
QURAN_KEYS = re.compile(r"^\s*(?:-\s*)?(?:hafs|text|words|value)\s*:")  # YAML lines holding Ḥafṣ's or a reading's words
TEXT_SUFFIXES = (".py", ".md", ".yaml", ".yml", ".ts", ".mjs", ".txt", ".tsv")
FARSH_FILES = ("farsh_books", "farsh_text", "farsh_edits")  # kinds whose file is one sūrah's (SSS.yaml)
TREES = ("data", "mushaf_core", "mushaf_model", "render", "checks", "tools")   # what a reading of a revision needs


# --- 1. what changed --------------------------------------------------------------------------------------------------

def git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


def base_tree(rev: str = "HEAD") -> tuple[Path, str]:
    """The base revision's TREES unpacked (cached by their tree ids in build/check/base/), sources/ and books/ linked."""
    ids = [git("rev-parse", f"{rev}:{x}").strip() for x in TREES]
    tid = hashlib.sha1("".join(ids).encode()).hexdigest()[:12]
    d = OUT / "base" / tid
    if not (d / "mushaf_core").exists():
        tmp = d.with_name(tid + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        arch = subprocess.run(["git", "archive", rev, *TREES], cwd=ROOT, capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(tmp)], input=arch, check=True)
        for ln in ("sources", "books"):
            (tmp / ln).symlink_to(ROOT / ln)
        shutil.rmtree(d, ignore_errors=True)
        tmp.rename(d)
    return d, tid


def changed_files(base: str) -> list[str]:
    """Paths that differ between the base and the working tree, untracked files included (not ignored ones)."""
    tracked = git("diff", "--name-only", "-z", base, "--").split("\0")
    new = git("ls-files", "--others", "--exclude-standard", "-z").split("\0")
    return sorted({p for p in tracked + new if p})


def rows_changed() -> list[str]:
    """Changed farsh rows in pipeline/out (the private rows repo, gitignored here): the built files may be stale."""
    out = ROOT / "pipeline" / "out"
    if not (out / ".git").exists():
        return []
    st = git("status", "--porcelain", "--", "farsh", cwd=out)
    return [f"pipeline/out/{ln[3:]}" for ln in st.splitlines() if ln.strip()]


def kind(path: str) -> str:
    if re.fullmatch(r"data/farsh_books/\d{3}\.yaml", path):
        return "farsh_books"
    if re.fullmatch(r"data/farsh_text/\d{3}\.yaml", path):
        return "farsh_text"
    if re.fullmatch(r"data/farsh_edits/\d{3}\.yaml", path):
        return "farsh_edits"
    if path.startswith("pipeline/out/"):
        return "farsh_rows"
    if path.startswith(NO_READING) or path in NOT_ENGINE:
        return "register"
    if path.startswith(("data/", "mushaf_core/", "mushaf_model/")):   # (the model: the engine since stage 4)
        return "engine"
    if re.match(r"pipeline/farsh\w*\.py$", path):
        return "farsh_code"
    return "other"


def surahs_to_read(files: list[dict]) -> list[int]:
    """The sūrahs whose readings the edit can change: all 114 for the engine and its data, else the farsh files' own."""
    kinds = {f["kind"] for f in files}
    if "engine" in kinds:
        return ALL
    out: set[int] = set()
    for f in files:
        if f["kind"] in FARSH_FILES:
            out.add(int(Path(f["path"]).stem))
            out |= set(f.get("surahs") or ())
    return sorted(out)


def _load(path: Path):
    from mushaf_core import yamlio
    return yamlio.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None


def _sura(slot) -> int:
    return int(str(slot).split(":")[0])


def farsh_entry_changes(base_dir: Path, path: str) -> list[dict]:
    """The places of a data/farsh_books file whose entries were added, removed or changed."""
    a, b = _load(base_dir / path) or [], _load(ROOT / path) or []

    def by_place(entries):
        d = defaultdict(list)
        for e in entries:
            if isinstance(e, dict):
                d[tuple(map(str, e.get("place") or []))].append(json.dumps(e, ensure_ascii=False, sort_keys=True))
        return d
    ka, kb = by_place(a), by_place(b)
    out = []
    for k in sorted(set(ka) | set(kb), key=lambda p: [_slot_key(x) for x in p]):
        if ka.get(k) != kb.get(k):
            out.append({"file": path, "place": list(k), "change": "added" if k not in ka else "removed" if k not in kb else "changed"})
    return out


def _text_entry(e):
    """A data/farsh_text entry without its bookkeeping: the case key, and the entry index in each `from` (an entry
    inserted above shifts it)."""
    if not isinstance(e, dict):
        return e
    groups = [{**g, "from": [re.sub(r"^(\d{3})#\d+ ", r"\1 ", str(r)) for r in g.get("from") or []]}
              if isinstance(g, dict) else g for g in e.get("groups") or []]
    return {**{k: v for k, v in e.items() if k != "case"}, "groups": groups}


def farsh_text_changes(base_dir: Path, path: str) -> list[dict]:
    a, b = _load(base_dir / path) or {}, _load(ROOT / path) or {}
    return [{"file": path, "place": [s], "change": "added" if s not in a else "removed" if s not in b else "changed"}
            for s in sorted(set(a) | set(b), key=_slot_key) if _text_entry(a.get(s)) != _text_entry(b.get(s))]


def farsh_edit_changes(base_dir: Path, path: str) -> list[dict]:
    """The edits of a data/farsh_edits file added, removed or changed, by the slots they are at."""
    from pipeline.farsh_edits import slot_id

    def by_at(raw):
        d = {}
        for e in raw if isinstance(raw, list) else []:
            if isinstance(e, dict):
                at = e.get("at")
                d[tuple(slot_id(x) for x in (at if isinstance(at, list) else [at]))] = json.dumps(e, ensure_ascii=False,
                                                                                               sort_keys=True, default=str)
        return d
    ka, kb = by_at(_load(base_dir / path)), by_at(_load(ROOT / path))
    return [{"file": path, "place": list(k), "change": "added" if k not in ka else "removed" if k not in kb else "changed"}
            for k in sorted(set(ka) | set(kb), key=lambda p: [_slot_key(x) for x in p]) if ka.get(k) != kb.get(k)]


# --- 2. well formed ---------------------------------------------------------------------------------------------------

class Ctx:
    """What the file checks look things up in: the spine's slots and words, the book slugs."""

    def __init__(self):
        from mushaf_core.spine import slots, words
        from mushaf_core.ruwat import RUWAT
        self.slots = set(slots())
        self.words = words()
        self.ruwat = list(RUWAT)
        self.books = {ln.split("\t")[0] for ln in (ROOT / "tools/books.tsv").read_text(encoding="utf-8").splitlines()[1:] if ln}


def _cite_ok(cite, books: set) -> bool:
    """`<book> <page…>`, several joined by "; " (wafi 116, 118; budur 22)."""
    parts = str(cite).split("; ")
    return all(re.match(r"([a-z0-9-]+) \d", p) and p.split()[0] in books for p in parts)


def _finding(check: str, file: str, at: str, message: str) -> dict:
    return {"check": check, "where": f"{file} {at}".strip(), "message": message}


def farsh_books_findings(data: Path, ctx: Ctx) -> list[dict]:
    out = []
    tables = {v["table"] for v in (_load(data / "statements" / "keys.yaml") or {}).values() if v.get("table")}
    for f in sorted((data / "farsh_books").glob("*.yaml")):
        name = f"data/farsh_books/{f.name}"
        try:
            entries = _load(f)
        except Exception as ex:  # noqa: BLE001 (a YAML error, reported as such)
            out.append(_finding("farsh_books", name, "", f"does not load: {ex}"))
            continue
        if entries is None:  # a sūrah with no farsh: combine writes its header comment only
            continue
        if not isinstance(entries, list):
            out.append(_finding("farsh_books", name, "", "is not a list of entries"))
            continue
        for i, e in enumerate(entries):
            if not isinstance(e, dict):
                out.append(_finding("farsh_books", name, f"entry {i + 1}", "is not a mapping"))
                continue
            places = e.get("place")
            at = ",".join(map(str, places[:3])) if isinstance(places, list) and places else f"entry {i + 1}"

            def bad(msg, at=at):
                out.append(_finding("farsh_books", name, at, msg))
            for k in ("place", "words", "where", "options"):
                if k not in e:
                    bad(f"no `{k}`")
            if not isinstance(places, list) or not places:
                bad("`place` must be a list of slot ids")
                places = []
            for p in places:
                if str(p) not in ctx.slots:
                    bad(f"place {p} is not a slot of the spine")
                elif _sura(p) != int(f.stem):
                    bad(f"place {p} is not in sūrah {int(f.stem)}")
            if e.get("where") not in ("here", "all", "listed"):
                bad(f"`where` is {e.get('where')!r}: here, all or listed")
            opts = e.get("options")
            if not isinstance(opts, list) or not opts:
                bad("`options` must be a non-empty list")
                continue
            for j, o in enumerate(opts, 1):
                if not isinstance(o, dict):
                    bad(f"option {j} is not a mapping")
                    continue
                readers = o.get("readers") or []
                if not readers:
                    bad(f"option {j} has no readers")
                unknown = [r for r in readers if r not in ctx.ruwat]
                if unknown:
                    bad(f"option {j}: unknown rāwī ids {unknown} (the ids are in mushaf_core/ruwat.py; a qāriʾ is his two ruwāt)")
                for k in ("khulf", "as_asl", "implied"):
                    extra = [r for r in o.get(k) or [] if r not in readers]
                    if extra:
                        bad(f"option {j}: `{k}` names {extra}, who are not among its readers")
                if not isinstance(o.get("reading"), str) or not o["reading"].strip():
                    bad(f"option {j} has no `reading`")
                if not _cite_ok(o.get("cite", ""), ctx.books):
                    bad(f"option {j}: cite {o.get('cite')!r} is not '<book> <page>' with a book of tools/books.tsv")
                if o.get("from") != "implied":
                    if o.get("book") not in ("wafi", "idah"):
                        bad(f"option {j}: `book` is {o.get('book')!r}: wafi or idah")
                    elif not str(o.get("cite", "")).startswith(o["book"] + " "):
                        bad(f"option {j}: `book` {o['book']} but cite {o.get('cite')!r}")
            for r, v in (e.get("usul") or {}).items():
                if r not in ctx.ruwat:
                    bad(f"`usul` names an unknown rāwī {r!r}")
                if str(v).split(":")[0] not in tables:
                    bad(f"`usul` {r}: {v!r} names no rule table (data/statements/keys.yaml `table`)")
    return out


def _from_option(books: dict, ref: str):
    """`"<SSS>#<entry index> <cite>: <reading>"` → the farsh_books entry and the options it names, or None."""
    m = re.match(r"(\d{3})#(\d+) (.+?): (.*)$", ref, re.S)
    if not m:
        return None
    entries = books.get(int(m[1])) or []
    i = int(m[2])
    if i >= len(entries) or not isinstance(entries[i], dict):
        return None
    opts = [o for o in entries[i].get("options") or [] if o.get("cite") == m[3] and o.get("reading") == m[4]]
    return (entries[i], opts) if opts else None


FEATURES = ("ishmam", "ikhtilas", "imala", "taqlil")   # mushaf_core/farsh_features.py FARSH_FEATURES (stdlib only here)


def farsh_text_findings(data: Path, ctx: Ctx) -> list[dict]:
    out = []
    books = {int(f.stem): (_load(f) or []) for f in (data / "farsh_books").glob("*.yaml")}
    twenty = set(ctx.ruwat)
    for f in sorted((data / "farsh_text").glob("*.yaml")):
        name = f"data/farsh_text/{f.name}"
        su = int(f.stem)
        try:
            d = _load(f)
        except Exception as ex:  # noqa: BLE001
            out.append(_finding("farsh_text", name, "", f"does not load: {ex}"))
            continue
        if not isinstance(d, dict):
            out.append(_finding("farsh_text", name, "", "is not a mapping slot → entry"))
            continue
        places = {str(p) for e in books.get(su, []) if isinstance(e, dict) for p in e.get("place") or []}
        for slot, e in d.items():
            slot = str(slot)

            def bad(msg, slot=slot):
                out.append(_finding("farsh_text", name, slot, msg))
            if slot not in ctx.slots:
                bad("is not a slot of the spine")
            elif _sura(slot) != su:
                bad(f"is not in sūrah {su}")
            elif slot in ctx.words and e.get("hafs") != ctx.words[slot]:
                bad("`hafs` is not the spine's word")
            if slot not in places:
                bad(f"is not a place of data/farsh_books/{f.name}")
            groups = e.get("groups") if isinstance(e, dict) else None
            if not isinstance(groups, list) or not groups:
                bad("no `groups`")
                continue
            seen = Counter(r for g in groups for r in g.get("readers") or [])
            unknown = sorted(set(seen) - twenty)
            if unknown:
                bad(f"unknown rāwī ids {unknown}")
            missing = [r for r in ctx.ruwat if r not in seen]
            if missing:
                bad(f"no group reads for {missing}: every rāwī needs a text here")
            bases = [g for g in groups if g.get("base")]
            if len(bases) != 1:
                bad(f"{len(bases)} groups are `base`: exactly one holds Ḥafṣ's reading")
            elif "hafs" not in bases[0].get("readers", []) or bases[0].get("text") != e.get("hafs"):
                bad("the `base` group must hold hafs and Ḥafṣ's word as its text")
            for gi, g in enumerate(groups, 1):
                readers = g.get("readers") or []
                khulf = g.get("khulf") or []
                if not readers:
                    bad(f"group {gi} has no readers")
                if [r for r in khulf if r not in readers]:
                    bad(f"group {gi}: `khulf` names ruwāt who are not its readers")
                for r in readers:
                    if (seen[r] > 1) != (r in khulf):
                        bad(f"group {gi}: {r} is in {seen[r]} group(s); `khulf` must name him exactly when he is in more than one")
                if not g.get("text") and not g.get("wanted"):
                    bad(f"group {gi} has no `text`")
                if g.get("feature") and (g["feature"] or {}).get("name") not in FEATURES:
                    bad(f"group {gi}: feature {g['feature'].get('name')!r}: one of {', '.join(FEATURES)}")
                named: set = set()
                for ref in g.get("from") or []:
                    hit = _from_option(books, str(ref))
                    if hit is None:
                        bad(f"group {gi}: `from` {str(ref)[:24]}… names no option of data/farsh_books "
                            "(an entry added or removed above it shifts the indices)")
                        continue
                    for o in hit[1]:
                        named |= set(o.get("readers") or [])
                lost = [r for r in readers if named and r not in named]
                if lost:
                    bad(f"group {gi} ({g.get('text')}): {' '.join(lost)} read this text, but data/farsh_books does not give "
                        "them the option its `from` names: the two files disagree on who reads what")
    return out


def farsh_edits_findings(data: Path, ctx: Ctx) -> list[dict]:
    """data/farsh_edits (pipeline.farsh_edits.problems): names, slots, one kind per edit, cites, the options' readers."""
    from pipeline.farsh_edits import problems
    out = []
    for where, msg in problems(data):
        file, _, at = where.partition(" ")
        out.append(_finding("farsh_edits", file, at, msg))
    return out


def statements_findings(data: Path, ctx: Ctx) -> list[dict]:
    """data/statements and data/relations (mushaf_model.validate.problems)."""
    from mushaf_model.validate import problems
    return [_finding("statements", "data/statements", "", m) for m in problems(data / "statements", data / "relations")]


def arabic_runs(text: str, path: str) -> Counter:
    """Arabic runs long enough to be a book's sentence: 15 words or more in data/ (a farsh `reading` is the book's words
    for a reading, up to 14 in the built files), 6 or more elsewhere. Lines holding Ḥafṣ's or a reading's words skipped."""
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
            out.append(_finding("book text", p, "", f"an Arabic run of {n} words ({run[:40]}…): if it is a book's text, it "
                                                    "belongs in pipeline/out (private), with a page cite here"))
    return out


def new_only(base: list[dict], now: list[dict]) -> tuple[list[dict], int]:
    """The findings of `now` the base did not have, and how many of the base's are gone."""
    key = lambda x: (x["check"], x["where"], x["message"])  # noqa: E731
    b, n = {key(x) for x in base}, {key(x) for x in now}
    return [x for x in now if key(x) not in b], len(b - n)


# --- 3. the readings, base and now ------------------------------------------------------------------------------------

_M = None


def _init(root: str) -> None:
    """The model of the tree at `root`. The readings use public calls only."""
    global _M
    sys.path.insert(0, root)
    os.chdir(root)
    from mushaf_model.api import Mushaf
    _M = Mushaf()


def _read_job(pair: tuple[str, int]):
    """One (rāwī, sūrah) of the tree this worker was started in: slot → [text, other texts, rules, farsh, KFGQPC]."""
    import checks.api as A
    from checks.kfgqpc import FILES
    rawi, sura = pair
    ref, m = str(sura), _M
    kf = {}
    with A._occs_once(m):
        cand = A.candidates(m, rawi, ref)
        words = m.read(rawi, ref, stop=False)
        if rawi in FILES:
            real = A.candidates  # (the check would compute the candidates again: hand it these)
            A.candidates = lambda mm, rr, ff: cand if (rr, ff) == (rawi, ref) else real(mm, rr, ff)
            try:
                res = A._check(rawi, sura, m)
            finally:
                A.candidates = real
            ex = A.explained()
            kf = {s: [st, k, ex.get((rawi, s))] for s, (st, k) in res["status"].items()}
    out = {}
    for w in words:
        rules = sorted(([r.cat, r.table, r.case, r.chosen, sorted(r.wujuh), list((r.wujuh or {}).get(r.chosen) or [])]
                        for r in w.rules), key=json.dumps)
        farsh = sorted(f"{o.get('cite')}: {o.get('reading')}" for o in w.farsh or [])
        out[w.slot] = [w.text, sorted(t for t in cand.get(w.slot, ()) if t != w.text), rules, farsh, kf.get(w.slot)]
    return rawi, sura, out


def _read_main(root: str, pairs: list[str], out: str, jobs: int) -> None:
    sys.path.insert(0, root)
    todo = [(p.split(":")[0], int(p.split(":")[1])) for p in pairs]
    with ProcessPoolExecutor(max(1, min(jobs, len(todo))), initializer=_init, initargs=(root,)) as ex:
        got = list(ex.map(_read_job, todo, chunksize=1))
    res: dict = {}
    for rawi, sura, words in got:
        res.setdefault(rawi, {})[str(sura)] = words
    with gzip.open(out, "wt", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False)


def _self_hash() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def read_tree(tree: Path, pairs: list[tuple[str, int]], label: str, jobs: int, use_cache: bool, log) -> dict:
    """{rāwī: {sūrah: {slot: record}}} of the tree at `tree`, each (rāwī, sūrah) from the cache when the tree's inputs and
    this file are as they were."""
    from mushaf_core import cache
    key = hashlib.sha256((cache.inputs_key(tree.resolve()) + _self_hash()).encode()).hexdigest()[:20]
    where = lambda r, s: CACHE / key / f"{r}_{s}.json"  # noqa: E731
    todo = [(r, s) for r, s in pairs if not (use_cache and where(r, s).exists())]
    res: dict = {}
    if todo:
        log(f"reading {len(todo)} (rāwī, sūrah) pairs {label} …")
        t0 = time.time()
        OUT.mkdir(parents=True, exist_ok=True)
        tmp = OUT / f"read_{label.split()[-1]}.json.gz"
        subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "_read", "--root", str(tree), "--out", str(tmp),
                        "--jobs", str(jobs), "--pairs", *[f"{r}:{s}" for r, s in todo]], cwd=str(tree), check=True)
        with gzip.open(tmp, "rt", encoding="utf-8") as f:
            got = json.load(f)
        for r, s in todo:
            p = where(r, s)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(got[r][str(s)], ensure_ascii=False), encoding="utf-8")
        log(f"  done in {time.time() - t0:.0f} s")
    for r, s in pairs:
        res.setdefault(r, {})[str(s)] = json.loads(where(r, s).read_text(encoding="utf-8"))
    return res


def moved_pairs(base: str, files: list[dict], pairs: list[tuple[str, int]], jobs: int) -> tuple[list[tuple[str, int]], dict]:
    """The pairs whose reading is not the one the base's record has (tools/recorded.py: only what the edit reaches is read
    for it), and those with a word whose explanation in data/kfgqpc_explained.yaml changed: the others read, and are judged,
    as at the base. All of them where the base has no such record, or the edit is to a check itself. And the rows moved:
    (rāwī, sūrah) → its hashes in the base's record and now."""
    paths = {f["path"] for f in files}
    from tools import recorded
    try:
        rec = json.loads(git("show", f"{base}:{recorded.RECORD.relative_to(ROOT)}"))
    except (subprocess.CalledProcessError, ValueError):
        return pairs, {}
    if rec.get("format") != recorded.FORMAT:
        return pairs, {}
    rows = {p: (rec["rows"].get(f"{p[0]}:{p[1]}"), h) for p, h in recorded.moved(pairs, jobs, rec).items()}
    if paths & {f"checks/{f}.py" for f in ("api", "candidates", "kfgqpc", "spine")}:   # (what `_read_job` judges with)
        return pairs, rows
    out = set(rows)
    if "data/kfgqpc_explained.yaml" in paths:
        import yaml

        def named(text):
            return {(r, s, g["id"]) for g in yaml.safe_load(text) or [] for r, ss in g["ruwat"].items() for s in ss}
        now = named((ROOT / "data/kfgqpc_explained.yaml").read_text(encoding="utf-8"))
        out |= {(r, _sura(s)) for r, s, _ in now ^ named(git("show", f"{base}:data/kfgqpc_explained.yaml"))}
    return [p for p in pairs if p in out], rows


def stop_changes(old: list[dict], new: list[dict]) -> list[tuple[str, str]]:
    """What changed at the stops of one row, from two captures' `stops` (tools/recorded.py capture_stops): [(slot, what)].
    Each āyah's last word as stopped on by default, and each word a `waqf` label gives; the words before the last are read
    joined, and `word_changes` has them."""
    def texts(a: dict | None) -> dict:
        if a is None:
            return {}
        last = a["words"][-1]
        out = {(last["slot"], "stop"): last}
        for lab, ws in a["waqf"].items():
            if "error" in ws:
                out[last["slot"], f"stop, {lab}"] = {"text": f"refused: {ws['error']}"}
                continue
            # (a label whose words are the default's has none of its own: it is the default stop's text)
            out |= {(s, f"stop, {lab}"): w for s, w in (ws or {last["slot"]: last}).items()}
        return out

    A, B = ({a["ayah"]: a for a in x} for x in (old, new))
    out = []
    for n in sorted(A.keys() | B.keys()):
        a, b = texts(A.get(n)), texts(B.get(n))
        for k in [*b, *(k for k in a if k not in b)]:
            p, q = a.get(k), b.get(k)
            if p == q:
                continue
            if p is None or q is None:
                what = f"{k[1]}: {'now' if p is None else 'no longer'} read {(q or p)['text']}"
            elif p["text"] != q["text"]:
                what = f"{k[1]}: {p['text']} → {q['text']}"
            else:
                what = f"{k[1]}: same text, its rules changed"
            out.append((k[0], what))
    return out


def moved_stops(rows: dict) -> dict:
    """{groups: the stop changes of the moved rows, the ruwāt of one change together; silent: the rows with none (their
    move is in the joined reading or in the options); unread: the rows whose two captures are not both here}."""
    from tools import recorded
    groups, silent, unread = {}, [], []
    for (r, s), (want, have) in rows.items():
        two = recorded.captures(r, s, want, have)
        if two is None:
            unread.append(f"{r}:{s}")
            continue
        found = stop_changes(two[0]["stops"], two[1]["stops"])
        for k in found:
            groups.setdefault(k, []).append(r)
        if not found:
            silent.append(f"{r}:{s}")
    return {"groups": [{"slot": k[0], "what": k[1], "ruwat": rs} for k, rs in sorted(groups.items(), key=lambda x: (_slot_key(x[0][0]), x[0][1]))],
            "silent": silent, "unread": unread}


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
    rb, ra = {r[0]: r for r in x[2]}, {r[0]: r for r in y[2]}
    for c in sorted(rb.keys() | ra.keys()):
        p, q = rb.get(c), ra.get(c)
        if p == q:
            continue
        cite = f" ({', '.join(q[5])})" if q and q[5] else ""
        if not p:
            parts.append(f"{c} now applies: {q[3]}{cite}")
        elif not q:
            parts.append(f"{c} no longer applies (was {p[3]})")
        elif p[3] != q[3]:
            parts.append(f"{c} {p[3]} → {q[3]}{cite}")
        elif p[4] != q[4]:
            parts.append(f"{c} wujūh {'/'.join(p[4])} → {'/'.join(q[4])}{cite}")
        else:
            parts.append(f"{c}: its table or case changed ({q[1]}: {q[2][:40]})")
    if x[3] != y[3]:
        parts.append("farsh: " + ("; ".join(y[3]) or "none") + (" (was " + ("; ".join(x[3]) or "none") + ")"))
    return "; ".join(parts) or "no visible change"


def kind_of(x: list | None, y: list | None) -> str:
    """What changed on a word without its texts, to count one kind of change over many words (a thaw changes hundreds)."""
    if not x or not y:
        return describe(x, y)
    parts = []
    rb, ra = {r[0]: r for r in x[2]}, {r[0]: r for r in y[2]}
    for c in sorted(rb.keys() | ra.keys()):
        p, q = rb.get(c), ra.get(c)
        if p == q:
            continue
        cite = f" ({', '.join(q[5])})" if q and q[5] else ""
        parts.append(f"{c} now applies: {q[3]}{cite}" if not p else f"{c} no longer applies (was {p[3]})" if not q
                     else f"{c} {p[3]} → {q[3]}{cite}" if p[3] != q[3] else f"{c} wujūh {'/'.join(p[4])} → {'/'.join(q[4])}{cite}"
                     if p[4] != q[4] else f"{c}: its table or case changed")
    if x[3] != y[3]:
        parts.append("farsh statements changed")
    if x[1] != y[1]:
        parts.append("texts of his other wujūh changed")
    parts.append("text changed" if x[0] != y[0] else "text same")
    return "; ".join(parts)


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


# --- 4. witnesses -----------------------------------------------------------------------------------------------------

def futuh_changes(base_dir: Path, suras: list[int]) -> list[dict] | None:
    """al-Futūḥ's verdict before and after on every (slot, rāwī) whose farsh text changed; None without ../mushaf."""
    if not (ROOT.parent / "mushaf").exists():
        return None
    from checks.futuh.farsh_text import check
    bad = {"differ", "differ_inferred", "extra"}
    out = []
    for s in suras:
        p = f"data/farsh_text/{s:03d}.yaml"
        eb, en = _load(base_dir / p) or {}, _load(ROOT / p) or {}
        slots = {x for x in eb.keys() | en.keys() if eb.get(x) != en.get(x)}
        if not slots:
            continue
        rb = {(x["slot"], x["rawi"]): x for x in check([s], entries={s: {k: eb[k] for k in slots if k in eb}})}
        rn = {(x["slot"], x["rawi"]): x for x in check([s], entries={s: {k: en[k] for k in slots if k in en}})}
        for k in sorted(rb.keys() | rn.keys(), key=lambda k: (_slot_key(k[0]), k[1])):
            before, after = (rb.get(k) or {}).get("kind", "–"), (rn.get(k) or {}).get("kind", "–")
            out.append({"slot": k[0], "rawi": k[1], "before": before, "after": after,
                        "texts": (rn.get(k) or {}).get("texts"), "forms": (rn.get(k) or {}).get("forms"),
                        "worse": after in bad and before not in bad})
    return out


WITNESS_CODE = ("pipeline/farsh_marks.py", "pipeline/farsh_rasm.py", "checks/farsh_written.py")


def _witness_main(root: str, out: str) -> None:
    """checks.farsh_written on the tree's data, run from this checkout's pipeline/ and checks/ (the base tree has none)."""
    sys.path[:0] = [root, str(ROOT)]
    os.chdir(root)
    from checks.farsh_written import run
    lines: list[str] = []
    run(out=lines.append)
    Path(out).write_text(json.dumps([_finding("farsh_written", "", "", ln.strip()) for ln in lines if ln.startswith("  ")],
                                    ensure_ascii=False), encoding="utf-8")


def witnesses(tree: Path, label: str, use_cache: bool, log) -> list[dict]:
    """checks.farsh_written on the tree's data (cached like the readings)."""
    from mushaf_core import cache
    code = "".join(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in WITNESS_CODE)
    key = hashlib.sha256((cache.inputs_key(tree.resolve()) + _self_hash() + code).encode()).hexdigest()[:20]
    where = CACHE / key / "witness_farsh_written.json"
    if not (use_cache and where.exists()):
        log(f"farsh_written {label} …")
        OUT.mkdir(parents=True, exist_ok=True)
        tmp = OUT / f"witness_{label.split()[-1]}.json"
        subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "_witness", "--root", str(tree), "--out", str(tmp)],
                       cwd=str(tree), check=True)
        where.parent.mkdir(parents=True, exist_ok=True)
        where.write_text(tmp.read_text(encoding="utf-8"), encoding="utf-8")
    return json.loads(where.read_text(encoding="utf-8"))


# --- the run ----------------------------------------------------------------------------------------------------------

def run(base: str = "HEAD", surahs: list[int] | None = None, tests: bool = False, jobs: int | None = None,
        use_cache: bool = True, log=print) -> dict:
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    from mushaf_core.ruwat import RUWAT
    jobs = jobs or os.cpu_count() or 1
    t0 = time.time()
    rep: dict = {"base": base, "files": [], "surahs": [], "changed": [], "problems": [], "look_at": [], "readings": None,
                 "stops": None, "kfgqpc": None, "futuh": None, "stages": []}

    def stage(name, note=""):
        rep["stages"].append(f"{name}{': ' + note if note else ''}")

    # 1. what changed
    paths = changed_files(base) + rows_changed()
    base_dir, _ = base_tree(base)
    for p in paths:
        f = {"path": p, "kind": kind(p)}
        if f["kind"] == "farsh_books":
            ch = farsh_entry_changes(base_dir, p)
        elif f["kind"] == "farsh_text":
            ch = farsh_text_changes(base_dir, p)
        elif f["kind"] == "farsh_edits":
            ch = farsh_edit_changes(base_dir, p)
        else:
            ch = []
        f["surahs"] = sorted({_sura(s) for c in ch for s in c["place"]})
        rep["changed"] += ch
        rep["files"].append(f)
    kinds = {f["kind"] for f in rep["files"]}
    rep["surahs"] = sorted(set(surahs)) if surahs else surahs_to_read(rep["files"])
    stage("what changed", f"{len(paths)} files")

    # 2. well formed
    ctx = Ctx()
    checks = []
    if kinds & {"farsh_books", "farsh_rows", "farsh_code"}:
        checks.append(farsh_books_findings)
    if kinds & {"farsh_books", "farsh_text", "farsh_rows", "farsh_code"}:
        checks.append(farsh_text_findings)
    if kinds & {"farsh_edits", "farsh_books", "farsh_code"}:
        checks.append(farsh_edits_findings)
    if any(f["path"].startswith(("data/statements/", "data/relations/", "mushaf_model/")) for f in rep["files"]):
        checks.append(statements_findings)
    for fn in checks:
        found, gone = new_only(fn(base_dir / "data", ctx), fn(ROOT / "data", ctx))
        rep["problems"] += found
        stage(fn.__name__.replace("_findings", ""), f"{len(found)} new problems" + (f", {gone} of the base's gone" if gone else ""))
    if "data/usul_problems.yaml" in paths:
        from pipeline.usul_problems import load, validate
        found = [_finding("usul_problems", "data/usul_problems.yaml", "", m) for m in validate(load())]
        rep["problems"] += found
        stage("usul_problems", f"{len(found)} problems")
    found = book_text_findings(base, [p for p in paths if not p.startswith("pipeline/out/")])
    rep["look_at"] += found
    stage("book text", f"{len(found)} long Arabic runs added")

    # 3. the readings
    if rep["surahs"]:
        from mushaf_core.spine import words
        hafs = words()
        size = Counter(_sura(s) for s in hafs)
        pairs = [(r, s) for s in sorted(rep["surahs"], key=lambda s: -size[s]) for r in RUWAT]
        asked = len(pairs)
        if use_cache and not surahs:
            pairs, rows = moved_pairs(base, rep["files"], pairs, jobs)
            rep["stops"] = moved_stops(rows)
        old = read_tree(base_dir, pairs, f"at {base}", jobs, use_cache, log)
        new = read_tree(ROOT, pairs, "now", jobs, use_cache, log)
        changes = word_changes(old, new)
        new_open, fixed = kfgqpc_changes(old, new)
        rep["readings"] = {"words": len({c["slot"] for c in changes}), "pairs": len(changes),
                           "per_rawi": dict(Counter(c["rawi"] for c in changes)), "summary": summary(changes),
                           "groups": group_changes(changes, hafs)}
        rep["kfgqpc"] = {"new_open": new_open, "fixed": fixed}
        for c in new_open:
            rep["problems"].append(_finding("KFGQPC", c["slot"], c["rawi"],
                                            f"now reads {c['ours']}, KFGQPC prints {c['kfgqpc']} (it {c['before']} at the base). "
                                            "If the page is right, explain it in data/kfgqpc_explained.yaml"))
        stage("readings", f"{len(rep['surahs'])} sūrahs × 20 ruwāt, {len(pairs)} of {asked} read as other than the record: {len(changes)} (rāwī, word) changed; KFGQPC "
                          f"{len(new_open)} new differences, {len(fixed)} fixed")
        st = rep["stops"]
        if st:
            st["silent"] = sorted(set(st["silent"]) - {f"{c['rawi']}:{_sura(c['slot'])}" for c in changes})
        stage("stops", "not compared (`--surah` and `--no-cache` read the joined words only)" if st is None else
              f"{len(st['groups'])} changed ({sum(len(g['ruwat']) for g in st['groups'])} rāwī-word pairs)"
              + (f"; {len(st['unread'])} moved rows could not be compared" if st["unread"] else ""))
    else:
        stage("readings", "skipped: the edit reaches no reading")

    # 4. witnesses
    farsh_suras = sorted({int(Path(f["path"]).stem) for f in rep["files"] if f["kind"] in FARSH_FILES}
                         | {s for f in rep["files"] for s in f.get("surahs") or []})
    if "engine" in kinds:
        from pipeline.farsh_books import built
        farsh_suras = sorted(set(farsh_suras) | set(built()))
    if farsh_suras:
        fu = futuh_changes(base_dir, farsh_suras)
        if fu is None:
            stage("al-Futūḥ", "skipped: ../mushaf is not there")
        else:
            rep["futuh"] = fu
            worse = [x for x in fu if x["worse"]]
            for x in worse:
                rep["look_at"].append(_finding("al-Futūḥ", x["slot"], x["rawi"],
                                               f"{x['before']} → {x['after']}: ours {'، '.join(x['texts'] or [])}, al-Futūḥ "
                                               f"{'، '.join(x['forms'] or []) or 'nothing'}"))
            stage("al-Futūḥ", f"{len(fu)} (word, rāwī) compared, {len(worse)} newly differ")
        try:
            wb = witnesses(base_dir, f"at {base}", use_cache, log)
        except subprocess.CalledProcessError:  # (a base too old for today's check: every finding is reported)
            wb = []
            stage("farsh_written at the base", "could not run: every finding below is reported, old or new")
        found, gone = new_only(wb, witnesses(ROOT, "now", use_cache, log))
        rep["problems"] += found
        stage("farsh_written", f"{len(found)} new findings" + (f", {gone} of the base's gone" if gone else ""))
    stale_checks(rep, kinds, log, stage)

    # 5. tests
    if tests:
        log("tools/test.py --changed …")
        r = subprocess.run([sys.executable, str(ROOT / "tools/test.py"), "--changed"], cwd=ROOT, capture_output=True, text=True)
        tail = (r.stdout + r.stderr).strip().splitlines()
        if r.returncode:
            rep["problems"].append(_finding("tests", "tools/test.py --changed", "", "failed:\n" + "\n".join(tail[-30:])))
        stage("tests", tail[-1] if tail else "nothing ran")
    else:
        stage("tests", "not run (`--tests` runs them; run `python3 tools/test.py` before you commit)")
    rep["seconds"] = round(time.time() - t0)
    rep["ok"] = not rep["problems"]
    return rep


def stale_checks(rep: dict, kinds: set, log, stage) -> None:
    """The built farsh files are generated (ruled 2026-12-06): one that is not what its rebuild makes now has a hand edit
    the next rebuild loses, or wants the rebuild (`python3 -m pipeline.farsh_edits apply`). Both are problems."""
    books_for = sorted({int(Path(f["path"]).stem) for f in rep["files"] if f["kind"] in ("farsh_books", "farsh_edits")})
    if kinds & {"farsh_rows", "farsh_code"}:
        books_for = None  # every built sūrah (about 3 minutes)
    if not (ROOT / "pipeline/out/farsh").is_dir():
        if books_for is None or books_for or kinds & {"farsh_text"}:
            stage("stale", "skipped: the farsh rows (pipeline/out, private) are not here")
        return
    if books_for is None or books_for:
        from pipeline.farsh_books import stale
        log("farsh_books stale " + ("(every built sūrah, about 3 minutes) …" if books_for is None else _ranges(books_for) + " …"))
        bad = stale(books_for)
        for s in bad:
            rep["problems"].append(_finding(
                "stale", f"data/farsh_books/{s:03d}.yaml", "",
                f"is not what the rows, pipeline/farsh_fixes.py and data/farsh_edits/{s:03d}.yaml make. To rebuild it: "
                f"`python3 -m pipeline.farsh_edits apply {s}`. A hand edit of this file is lost at the next rebuild: make it "
                f"in data/farsh_edits/{s:03d}.yaml instead (`python3 -m pipeline.farsh_edits show SLOT` prints a place as "
                "an edit)"))
        stage("farsh_books stale", f"{len(bad)} of " + ("every built sūrah" if books_for is None else _ranges(books_for)))
    if kinds & {"farsh_books", "farsh_text", "farsh_edits", "farsh_rows", "farsh_code"}:
        if not (ROOT / "pipeline/work/farsh_text/keys.json").exists():
            stage("farsh_text stale", "skipped: pipeline/work/farsh_text/keys.json is not here (run its pack)")
            return
        from pipeline.farsh_text import stale_slots
        log("farsh_text stale …")
        probs: list = []
        bad = stale_slots(probs)
        for where, msg in probs:
            file, _, at = where.partition(" ")
            rep["problems"].append(_finding("farsh_edits", file, at, msg))
        for s, slots in bad.items():
            some = ", ".join(slots[:6]) + (f" and {len(slots) - 6} more" if len(slots) > 6 else "")
            rep["problems"].append(_finding(
                "stale", f"data/farsh_text/{s:03d}.yaml", some,
                "is not what the text build makes from data/farsh_books, the written texts and data/farsh_edits. To "
                "rebuild it: `python3 -m pipeline.farsh_text build`. A hand edit of this file is lost at the next rebuild: "
                f"make it in data/farsh_edits/{s:03d}.yaml instead (`python3 -m pipeline.farsh_edits show SLOT`)"))
        stage("farsh_text stale", f"{len(bad)} sūrahs" + (f", {len(probs)} edits that do not apply" if probs else ""))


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
    if not rep["files"]:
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
    if r is not None:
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
                L += ["", f"{len(st['silent'])} rows moved in neither list (`python3 tools/recorded.py check --show 200` names what): "
                      f"{', '.join(st['silent'][:20])}" + (" …" if len(st["silent"]) > 20 else "")]
            if st["unread"]:
                L += ["", f"{len(st['unread'])} moved rows could not be compared (their captures are not in build/recorded, as after "
                      f"`recorded.py take`): {', '.join(st['unread'][:20])}" + (" …" if len(st["unread"]) > 20 else "")]
        fixed = rep["kfgqpc"]["fixed"]
        if fixed:
            L += ["", f"KFGQPC differences gone: {len(fixed)}", ""]
            L += cap([f"- {c['slot']} {c['rawi']}: {c['ours']} ({c['now']})" for c in fixed])
    L += ["", "## Checks run", ""] + [f"- {s}" for s in rep["stages"]] + ["", f"{rep.get('seconds', 0)} s.", ""]
    return "\n".join(L)


def main(argv=None) -> int:
    if argv is None and sys.argv[1:2] in (["_read"], ["_witness"]):  # the workers' entry points, run in a tree
        ap = argparse.ArgumentParser()
        ap.add_argument("cmd")
        ap.add_argument("--root", required=True)
        ap.add_argument("--out", required=True)
        ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
        ap.add_argument("--pairs", nargs="+")
        a = ap.parse_args()
        if a.cmd == "_read":
            _read_main(a.root, a.pairs, a.out, a.jobs)
        else:
            _witness_main(a.root, a.out)
        return 0
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", default="HEAD", help="the revision to compare with (default HEAD: your uncommitted edits)")
    ap.add_argument("--surah", type=int, nargs="+", help="read these sūrahs instead of the ones the edit reaches")
    ap.add_argument("--tests", action="store_true", help="also run tools/test.py --changed")
    ap.add_argument("--no-cache", action="store_true", help="read every sūrah again (build/cache/check)")
    ap.add_argument("--jobs", type=int, default=None, help="processes for the readings (default: the CPU count)")
    ap.add_argument("--json", action="store_true", help="print the JSON report (build/check/report.json) instead of the text")
    a = ap.parse_args(argv)
    log = (lambda s: print(s, file=sys.stderr)) if a.json else print  # noqa: E731
    rep = run(a.base, a.surah, tests=a.tests, jobs=a.jobs, use_cache=not a.no_cache, log=log)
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
