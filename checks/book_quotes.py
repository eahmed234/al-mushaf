"""No book quotes in the public repo: the standing check.

    python3 -m checks.book_quotes                  # the tracked files, and untracked ones that are not ignored
    python3 -m checks.book_quotes --base REV       # only lines added since REV (what a change brings in)
    python3 -m checks.book_quotes --history        # every blob of every commit, and every commit message
    python3 -m checks.book_quotes --show           # also print each run's text (the default prints file, line, length only)
    python3 -m checks.book_quotes --emit-allow     # the allowlist lines for the runs found, to add by hand with a reason

A quote is (docs/decisions.md, "No book text in the public repo"):

- a run of five or more consecutive Arabic words that stands in a book's text (`books/*.txt`, marks and letter forms
  normalised, see `norm`) and is not Qurʾānic text: every window of five words is looked up among the books' windows, and a
  window is not counted when it is a window of the Qurʾān (Ḥafṣ's spine, KFGQPC's eight texts) or is made only of forms the
  Qurʾān writes (a list of Qurʾānic words, in any order);
- a shorter Arabic phrase (three or four words; a two-word phrase is a term) set in quotation marks («…», “…”, "…") that
  stands in a book and not in the Qurʾān (the quotes that make a YAML string are not marks).

Allowed without an entry: Qurʾānic words, lists of them, a run that is (part of) a book title (`tools/books.tsv`), a readers' name
(`data/readers.yaml`; a list of nothing but those names) or a label (`data/labels.yaml`), and what the allowlist (`checks/book_quotes_allow.yaml`, a reason
per entry, matched by path and a hash of the normalised run, never by the text) names. In `data/farsh_books`
and `data/farsh_text` a farsh option's `reading` is the standard terms for the reading, at most 14 words
(docs/data.md): there only a run of 15 words or more counts, and a quoted phrase does not.

A run may run over a line end (a wrapped sentence) and ends at a Latin letter or at an end of the file. Exit 1 naming each
run's file, line and length (not its text, unless `--show`). Without `books/` or `sources/` the check skips and says so
(GitHub has neither). A full run also reports allowlist entries that match nothing, so the list cannot go stale.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import pickle
import subprocess
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path

from mushaf_core import yamlio
from mushaf_core.kfgqpc import load
from mushaf_core.paths import BOOKS, ROOT, SOURCES, SPINE

ALLOW = Path(__file__).with_name("book_quotes_allow.yaml")
LEAST = 5        # a run of this many words in a book is a quote
FARSH_LEAST = 15  # a farsh `reading` is at most 14 words (docs/data.md)
FARSH_DIRS = ("data/farsh_books/", "data/farsh_text/")
SKIP_SUFFIXES = (".otf", ".woff", ".woff2", ".png", ".ttf", ".wasm", ".jpg", ".pdf", ".ico", ".gz", ".zip")

MARKS = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640\u08d0-\u08ff\u200c-\u200f\u2066-\u2069]")
WORD = re.compile("[\u0621-\u064a\u066e-\u06d3\u06fa-\u06ff]+")
LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ی": "ي", "ک": "ك", "ة": "ه", "ؤ": "و", "ئ": "ي", "ے": "ي"})
LATIN = re.compile(r"[A-Za-zāīūḥṣḍṭẓʿʾĀĪŪḤṢḌṬẒ`|{}]+")
TOKEN = re.compile(r"(?P<latin>[A-Za-zāīūḥṣḍṭẓʿʾĀĪŪḤṢḌṬẒ`|{}]+)|(?P<word>[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff]+)")
# quotation marks that set a phrase off as someone's words
QUOTED = re.compile("«([^»]*)»|“([^”]*)”|\"([^\"]*)\"")
CODE = (".py", ".ts", ".tsx", ".js", ".mjs", ".sh")   # there the ASCII double quote is syntax, not a quotation mark
YAML_SCALAR = re.compile(r"^(\s*(?:-\s+)?[\w.\-]+:\s+)\"(.*)\"\s*$")
YAML_ITEM = re.compile(r"^(\s*-\s+)\"((?:[^\"\\]|\\.)*)\"\s*$")   # in a .yaml file only: elsewhere a bullet's quotes are marks
HAS_ARABIC = re.compile("[\u0621-\u064a\u066e-\u06d3\u06fa-\u06ff]")


CLITIC = "وفبلك"   # one-letter prefixes a word of the Qurʾān carries and a list of its words may not
SUFFIX = "هكي"


def norm(s: str) -> list[str]:
    """The words of `s`: marks dropped, hamzah seats, alif forms, yā', hā' unified; only Arabic letters."""
    return WORD.findall(MARKS.sub("", s).translate(LETTERS))


def digest(run: list[str]) -> str:
    """What an allowlist entry holds in place of the text: twelve hex digits of the normalised run."""
    return hashlib.sha1(" ".join(run).encode()).hexdigest()[:12]


_IDS: dict[str, int] = {}


def wid(w: str) -> int:
    """A word's number, the same in every process (a str hash is not): windows are hashed from these."""
    i = _IDS.get(w)
    if i is None:
        i = _IDS[w] = zlib.crc32(w.encode())
    return i


def windows(words: list[str], n: int = LEAST):
    ids = [wid(w) for w in words]
    return (hash(tuple(ids[i:i + n])) for i in range(len(ids) - n + 1))


@dataclass(frozen=True)
class Hit:
    path: str
    line: int          # first line of the run
    last: int          # last line of the run
    words: int
    sha: str
    text: str
    kind: str = "run"  # or "quoted"


class Corpus:
    """What the books and the Qurʾān's texts hold: the windows of five words of each, the books and the Qurʾān as one
    normalised string each (for a quoted phrase), and every form the Qurʾān writes. Picklable; built once per change of
    the inputs (`corpus()` keeps it in build/)."""

    def __init__(self, books: list[str], quran: list[str]):
        self.book: set[int] = set()
        parts = []
        for t in books:
            w = norm(t)
            self.book.update(windows(w))
            parts.append(" ".join(w))
        self.book_text = " " + " ".join(parts) + " "
        self.quran: set[int] = set()
        self.vocab: set[str] = set()   # every form the Qurʾān's texts write: a list of Qurʾānic words is not a book's sentence
        qparts = []
        for t in quran:
            w = norm(t)
            self.vocab.update(w)
            self.vocab.update(x[1:] for x in w if len(x) > 3 and x[0] in CLITIC)   # a word of a list, without its wāw, fāʾ, lām …
            self.vocab.update(x[:-1] for x in w if len(x) > 3 and x[-1] in SUFFIX)   # … or without its pronoun
            self.vocab.update(x[:-2] for x in w if len(x) > 4 and x[-2:] in ("ها", "هم", "كم", "نا", "هن"))
            self.quran.update(windows(w))
            qparts.append(" ".join(w))
        self.quran_text = " " + " ".join(qparts) + " "


class Detector:
    """`find(text, path)` yields the hits of one file's text. `terms`: the texts of the files whose words the policy allows
    anywhere (titles, labels); `names`: readers' names."""

    def __init__(self, corpus: Corpus, terms: list[str] = (), names: list[str] = ()):
        self.book, self.quran, self.vocab = corpus.book, corpus.quran, corpus.vocab
        self.book_text, self.quran_text = corpus.book_text, corpus.quran_text
        self.names = {w for n in names for w in norm(n)}   # a run of nothing but readers' names (a list of them) is not a quote
        self.terms = " " + " | ".join(" ".join(norm(ln)) for t in terms for ln in t.split("\n") if norm(ln)) + " "

    def quoted(self, phrase: list[str]) -> bool:
        """A short phrase that is in a book and is neither the Qurʾān's words nor an allowed term."""
        p = " " + " ".join(phrase) + " "
        return p in self.book_text and p not in self.quran_text and p not in self.terms

    def segments(self, text: str):
        """(words, their line numbers) for each stretch of Arabic between Latin letters."""
        words: list[str] = []
        lines: list[int] = []
        line = 1
        pos = 0
        for m in TOKEN.finditer(text):
            line += text.count("\n", pos, m.start())
            pos = m.start()
            if m.group("latin"):
                if words:
                    yield words, lines
                words, lines = [], []
                continue
            for w in norm(m.group("word")):
                words.append(w)
                lines.append(line)
        if words:
            yield words, lines

    def runs(self, text: str, least: int = LEAST):
        """(first line, last line, words) of each run of `least` words or more made of windows that stand in a book, at least
        one of which is not a window of the Qurʾān and holds a word the Qurʾān does not write."""
        for words, lines in self.segments(text):
            h = list(windows(words))
            i = 0
            while i < len(h):
                if h[i] not in self.book:
                    i += 1
                    continue
                j = i
                while j < len(h) and h[j] in self.book:
                    j += 1
                if any(h[k] not in self.quran and any(x not in self.vocab for x in words[k:k + LEAST]) for k in range(i, j)):
                    span = words[i:j + LEAST - 1]
                    if len(span) >= least and " " + " ".join(span) + " " not in self.terms and not set(span) <= self.names:
                        yield lines[i], lines[j + LEAST - 2], span
                i = j

    def phrases(self, text: str, code: bool = False, yaml: bool = False):
        """(line, words) of each three- or four-word phrase in quotation marks that stands in a book and not in the Qurʾān.
        (A two-word phrase in marks is a term: a rāwī's name, a ruling's name.)"""
        for n, ln in enumerate(text.split("\n"), 1):
            if not HAS_ARABIC.search(ln):
                continue
            m = YAML_SCALAR.match(ln) or (yaml and YAML_ITEM.match(ln))
            if m:
                ln = m.group(1) + m.group(2)   # the quotes that make the scalar are not quotation marks
            for q in QUOTED.finditer(ln):
                if code and q.group(3) is not None:
                    continue
                w = norm(next(g for g in q.groups() if g is not None))
                if 3 <= len(w) < LEAST and self.quoted(w):
                    yield n, w

    def find(self, text: str, path: str) -> list[Hit]:
        farsh = path.startswith(FARSH_DIRS)
        out = [Hit(path, a, b, len(w), digest(w), " ".join(w)) for a, b, w in self.runs(text, FARSH_LEAST if farsh else LEAST)]
        if not farsh:
            found = self.phrases(text, path.endswith(CODE), path.endswith((".yaml", ".yml")))
            out += [Hit(path, n, n, len(w), digest(w), " ".join(w), "quoted") for n, w in found]
        return out


# --- the inputs ---------------------------------------------------------------------------------------------------------

def inputs_present() -> str:
    """"" when books/ and the Qurʾān's texts are here, else why the check cannot run."""
    if not (BOOKS / "budur.txt").exists():
        return "books/ is not here (tools/fetch_books.py)"
    if not SPINE.exists() or not (SOURCES / "kfgqpc").exists():
        return "sources/ is not set up (tools/fetch_sources.py, tools/build_spine.py): the Qurʾān's text is needed to tell it from a book's"
    return ""


def not_here() -> list[str]:
    """The books of tools/books.tsv that are not on this disk: a run of theirs is not found."""
    rows = (ROOT / "tools/books.tsv").read_text(encoding="utf-8").splitlines()[1:]
    return [b for b in (r.split("\t")[0] for r in rows) if b and not (BOOKS / f"{b}.txt").exists()]


def book_texts() -> list[str]:
    return [f.read_text(encoding="utf-8", errors="replace") for f in sorted(BOOKS.glob("*.txt"))]


def hafs_text() -> str:
    """Ḥafṣ's words from the spine."""
    ws = []
    for ln in SPINE.read_text(encoding="utf-8").splitlines():
        d = json.loads(ln)
        if d.get("kind") == "word":
            ws.append("".join(chr(int(x[2:], 16)) for c in d["clusters"] for x in c["cps"].split()))
    return " ".join(ws)


def quran_texts() -> list[str]:
    """Ḥafṣ's words from the spine, and each KFGQPC text."""
    out = [hafs_text()]
    for f in kfgqpc_files():
        out.append("\n".join(a["aya_text"] for a in load(f)) if f.suffix == ".zip" else f.read_text(encoding="utf-8"))
    return out


def kfgqpc_files() -> list[Path]:
    """KFGQPC's texts: the mirror's JSON files and KFGQPC's own packages."""
    return sorted(f for f in (SOURCES / "kfgqpc").rglob("*") if f.suffix in (".json", ".zip"))


TERMS = ("tools/books.tsv", "data/readers.yaml", "data/labels.yaml")


def reader_names() -> list[str]:
    """The names data/readers.yaml gives the readers (the keys of its mappings)."""
    f = ROOT / "data/readers.yaml"
    return re.findall(r"^\s*([^\s:#\-][^:#\n]*?)\s*:", f.read_text(encoding="utf-8"), flags=re.M) if f.exists() else []


CACHE = ROOT / "build" / "book_quotes.pkl"
VERSION = 2   # of the Corpus layout and the normalisation: bump it when either changes


def cache_key() -> tuple:
    """What the kept Corpus was built from: this module's VERSION and each input's size and time."""
    srcs = sorted(BOOKS.glob("*.txt")) + [SPINE] + kfgqpc_files()
    return (VERSION, LEAST, [(str(f.relative_to(ROOT)), f.stat().st_size, f.stat().st_mtime_ns) for f in srcs])


def cached() -> Corpus | None:
    """The Corpus kept in build/, when the inputs and this module's VERSION are as they were when it was built."""
    try:
        with CACHE.open("rb") as f:
            k, state = pickle.load(f)
        if k != cache_key():
            return None
    except (OSError, pickle.PickleError, EOFError, ValueError, AttributeError):
        return None
    c = Corpus.__new__(Corpus)   # (plain data is kept, not the class: it would be pickled under `__main__` by `-m`)
    c.__dict__.update(state)
    return c


def corpus() -> Corpus:
    """The Corpus of the books and the Qurʾān's texts here: `cached()`, else built (about fifteen seconds) and kept."""
    if (c := cached()) is not None:
        return c
    key = cache_key()
    c = Corpus(book_texts(), quran_texts())
    try:
        CACHE.parent.mkdir(exist_ok=True)
        with CACHE.open("wb") as f:
            pickle.dump((key, vars(c)), f, protocol=pickle.HIGHEST_PROTOCOL)
    except OSError:
        pass
    return c


def term_texts() -> list[str]:
    return [(ROOT / p).read_text(encoding="utf-8") for p in TERMS if (ROOT / p).exists()]


def detector(c: Corpus | None = None) -> Detector:
    return Detector(c or corpus(), term_texts(), reader_names())


def load_allow() -> list[dict]:
    """Entries {path, sha, reason}; an entry without `sha` allows the whole file (a named term list, titles)."""
    d = yamlio.safe_load(ALLOW.read_text(encoding="utf-8")) if ALLOW.exists() else None
    return (d or {}).get("allow", [])


def allowed(h: Hit, allow: list[dict], used: set | None = None) -> bool:
    for i, e in enumerate(allow):
        if e["path"] == h.path and e.get("sha") in (None, h.sha):
            if used is not None:
                used.add(i)
            return True
    return False


# --- the scans ----------------------------------------------------------------------------------------------------------

def git(*args: str, text: bool = True):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=text, check=True)
    return r.stdout


def tree_files() -> list[str]:
    """Tracked files and untracked ones that are not ignored, as they are on disk now."""
    out = git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
    return sorted({p for p in out if p and (ROOT / p).is_file() and not p.endswith(SKIP_SUFFIXES)})


def added_lines(base: str) -> dict[str, set[int]]:
    """path → the line numbers added since `base` (a file untracked or new: every line)."""
    out: dict[str, set[int]] = {}
    path = None
    for ln in git("diff", "-U0", "--no-color", "--no-ext-diff", base).splitlines():
        if ln.startswith("+++ "):
            path = ln[6:] if ln.startswith("+++ b/") else None
        elif ln.startswith("@@") and path:
            m = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", ln)
            a, n = int(m.group(1)), int(m.group(2) or 1)
            out.setdefault(path, set()).update(range(a, a + n))
    return out


def scan_tree(det: Detector, base: str | None = None) -> list[Hit]:
    only = added_lines(base) if base else None
    tracked = set(git("ls-files", "-z").split("\0")) if base else set()
    out = []
    for p in tree_files():
        if only is not None and p in tracked and p not in only:
            continue   # a tracked file the diff does not touch
        try:
            t = (ROOT / p).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if not HAS_ARABIC.search(t):
            continue
        for h in det.find(t, p):
            if only is None or p not in tracked or only[p] & set(range(h.line, h.last + 1)):
                out.append(h)
    return out


def scan_history(det: Detector) -> list[Hit]:
    """Every distinct blob (under each path it had) and every commit message. `line` is the number of blobs the run is in."""
    paths: dict[str, set[str]] = {}
    for o in git("rev-list", "--objects", "--all").splitlines():
        h, _, p = o.partition(" ")
        if p and not p.endswith(SKIP_SUFFIXES):
            paths.setdefault(h, set()).add(p)
    seen: dict[tuple, set[str]] = {}
    cat = subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for h, ps in paths.items():
        cat.stdin.write((h + "\n").encode())
        cat.stdin.flush()
        _, ty, size = cat.stdout.readline().decode().split()
        data = cat.stdout.read(int(size) + 1)[:-1]
        if ty != "blob" or b"\0" in data[:8000]:
            continue
        t = data.decode("utf-8", "replace")
        if not HAS_ARABIC.search(t):
            continue
        farsh = sorted(x for x in ps if x.startswith(FARSH_DIRS))
        other = sorted(x for x in ps if not x.startswith(FARSH_DIRS))
        for group in (farsh, other):   # the farsh dirs' own rule for a blob that was there; the ordinary one for the rest
            for hit in det.find(t, group[0]) if group else []:
                for p in group:
                    seen.setdefault((p, hit.sha, hit.words, hit.kind, hit.text), set()).add(h)
    cat.stdin.close()
    cat.wait()
    out = [Hit(p, len(hs), len(hs), n, sha, text, kind) for (p, sha, n, kind, text), hs in seen.items()]
    for m in git("log", "--all", "--format=%H%x01%B%x02").split("\x02"):
        sha, _, body = m.strip().partition("\x01")
        for hit in det.find(body, "(message)"):
            out.append(Hit(f"(message {sha[:10]})", hit.line, hit.last, hit.words, hit.sha, hit.text, hit.kind))
    return out


def report(hits: list[Hit], allow: list[dict], show: bool, history: bool, check_unused: bool) -> int:
    used: set[int] = set()
    bad = [h for h in hits if not allowed(h, allow, used)]
    for h in sorted(bad, key=lambda x: (x.path, x.line)):
        where = f"{h.path} ({h.line} blob{'s' if h.line != 1 else ''})" if history else f"{h.path}:{h.line}"
        what = f"{h.words} words" + (" in quotation marks" if h.kind == "quoted" else "")
        print(f"{where}: a run of {what} found in a book" + (f": {h.text}" if show else f" [{h.sha}]"))
    stale = [e for i, e in enumerate(allow) if i not in used] if check_unused else []
    for e in stale:
        print(f"{ALLOW.relative_to(ROOT)}: the entry for {e['path']} {e.get('sha', '(whole file)')} matches nothing: remove it")
    print(f"book quotes: {len(bad)} found, {len(hits) - len(bad)} allowed" + (f", {len(stale)} allowlist entries match nothing" if stale else ""))
    return 1 if bad or stale else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", metavar="REV", help="only lines added since REV")
    ap.add_argument("--history", action="store_true", help="every blob and every commit message")
    ap.add_argument("--show", action="store_true", help="print the text of each run")
    ap.add_argument("--emit-allow", action="store_true", help="print allowlist lines (path, sha) for the runs found")
    a = ap.parse_args(argv)
    why = inputs_present()
    if why:
        print(f"book quotes: skipped: {why}")
        return 0
    if away := not_here():
        print(f"book quotes: not looked for, not in books/: {', '.join(away)}")
    det = detector()
    hits = scan_history(det) if a.history else scan_tree(det, a.base)
    if a.emit_allow:
        for h in hits:
            print(f"- {{path: {h.path}, sha: {h.sha}, reason: TODO}}  # {h.words} words, line {h.line}")
        return 0
    return report(hits, load_allow(), a.show, a.history, check_unused=not a.base and not a.history)


if __name__ == "__main__":
    sys.exit(main())
