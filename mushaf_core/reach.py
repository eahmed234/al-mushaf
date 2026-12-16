"""What an edit can reach: which units (a recorded row, a pack page) must be read again after a change, and which cannot
have changed. tools/recorded.py and render/pack.py use it; docs/checks.md "What an edit reaches" explains it for a reader.

While a unit is read, `Tracer` notes the lines of the engine it ran (sys.monitoring, each line once, so it costs little)
and the files it opened. `State` keeps that beside a copy of the inputs it was read from. Later, `State.reached` compares
those inputs with today's and names the units to read again:

- **Code.** The old and new source are compared statement by statement (`compare`; comments, docstrings and layout do not
  count). A unit is reached when it ran the place where they part: a unit that never got there runs the same code.
- **Data.** An edited entry of data/farsh_text, data/farsh_books, data/tahrir or data/statements reaches the units that
  hold its slots, for the ruwāt it names (`data_change`).
- **The word tables.** base.py, patterns.py, variants.py … (TABLE_FILES) only make the base word of a slot and the variants
  of a farsh place. The tables of the old files and of today's are both made (about 10 s) and compared: an edit reaches the
  units that hold a word whose segments or tags changed (`table_change`).
- **The relation.** An edited row of data/relations reaches the ruwāt it names.
- **Anything else** (a module's constants that shared code uses, a file outside TRACKED, keys.yaml, the spine, the Python
  version …) reaches everything. This is the default: only what is understood is narrowed.

What makes the line rule sound: a result kept from one unit to the next (an `lru_cache`, a table) would hide the lines that
made it. So the files whose functions are cached are not narrowed at all (only TRACKED are), and inside a TRACKED file a
cached function, a function the other files import, and all they call (`shared_functions`) reach everything too. The caller
empties the engine's own per-reading caches before each unit (`fresh_unit`). `tests/test_reach.py` holds the rules to it.
"""
from __future__ import annotations

import ast
import builtins
import difflib
import gzip
import hashlib
import json
import os
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

import yaml

from .paths import ROOT

ALL = "everything"
# The files narrowed by the lines a unit ran. No other file may be added unless its caches pass `shared_functions`.
TRACKED = tuple(f"mushaf_model/{n}.py" for n in
                ("rules", "hamz", "idgham", "imala", "shape", "waqf", "records", "choices", "walk", "api")) \
    + ("render/page.py", "render/pack.py", "render/validity.py")
# Functions of TRACKED files that keep a result in a table of their own (an `lru_cache` is found by its decorator).
KEEPS_A_TABLE = {"mushaf_model/idgham.py": {"_cached"}}
NO_READING = ("mushaf_core/reach.py", "mushaf_core/cache.py")   # what is kept, and how: no reading goes through them
CODE_DIRS = ("mushaf_model", "mushaf_core", "render")   # (a caller's own code is its `extra`)
SLOT = re.compile(r"\d+:\d+:\d+[a-z]?")
_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


# --- comparing two versions of a source file ------------------------------------------------------------------------

def _dump(node) -> str:
    return ast.dump(node)


def _no_code(s) -> bool:
    """A statement that runs nothing of its own (a docstring, a bare annotation): it can have no line event."""
    return (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)) or isinstance(s, (ast.Global, ast.Nonlocal)) \
        or (isinstance(s, ast.AnnAssign) and s.value is None)


class _Strip(ast.NodeTransformer):
    """Docstrings and other constant statements taken out of every block (they decide nothing)."""

    def generic_visit(self, node):
        super().generic_visit(node)
        for f in ("body", "orelse", "finalbody"):
            b = getattr(node, f, None)
            if isinstance(b, list) and b:
                kept = [s for s in b if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
                setattr(node, f, kept or ([ast.Pass(lineno=b[0].lineno, end_lineno=b[0].end_lineno, col_offset=0,
                                                    end_col_offset=0)] if f == "body" else []))
        return node


def _parse(src: str) -> ast.Module:
    return _Strip().visit(ast.parse(src))


BLOCKS = {ast.If: ("test",), ast.While: ("test",), ast.For: ("target", "iter"), ast.With: ("items",)}


def _head(s) -> list:
    return [getattr(s, f) for f in BLOCKS[type(s)]]


def _heads_equal(a, b) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, ast.FunctionDef):
        return a.name == b.name and _dump(a.args) == _dump(b.args) and \
            [_dump(x) for x in a.decorator_list] == [_dump(x) for x in b.decorator_list]
    if type(a) not in BLOCKS:
        return False
    flat = lambda x: [_dump(y) for h in _head(x) for y in (h if isinstance(h, list) else [h])]
    return flat(a) == flat(b)


def _lines(s) -> set[int]:
    return set(range(s.lineno, (s.end_lineno or s.lineno) + 1))


def _head_lines(s) -> set[int]:
    """The lines a compound statement runs before its block."""
    return set(range(s.lineno, max(s.lineno, s.body[0].lineno - 1) + 1)) if getattr(s, "body", None) else _lines(s)


class Diff:
    """What `compare` found: `hit` the old lines a unit must have run to be reached, `why` a reason everything is (or
    None), `moved` old line → new line for the statements both versions have, `names` the module constants that changed."""

    def __init__(self):
        self.hit: set[int] = set()
        self.why: str | None = None
        self.moved: dict[int, int] = {}
        self.names: set[str] = set()


def _keep(d: Diff, a, b) -> None:
    """Two statements that are the same code: where each of the old one's lines is now."""
    for x, y in zip(ast.walk(a), ast.walk(b)):
        if hasattr(x, "lineno") and hasattr(y, "lineno"):
            d.moved[x.lineno] = y.lineno
    for k in _lines(a):
        d.moved.setdefault(k, b.lineno)


def _block(d: Diff, old: list, new: list, above: set[int]) -> None:
    """One block's statements; `above`: the lines that lead to it (where an empty block would begin)."""
    ka, kb = [_dump(s) for s in old], [_dump(s) for s in new]
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ka, kb, autojunk=False).get_opcodes():
        if tag == "equal":
            for a, b in zip(old[i1:i2], new[j1:j2]):
                _keep(d, a, b)
            continue
        if i2 - i1 == j2 - j1 and all(_heads_equal(a, b) for a, b in zip(old[i1:i2], new[j1:j2])):
            for a, b in zip(old[i1:i2], new[j1:j2]):   # (the same statements, changed inside their blocks)
                head = _head_lines(a)
                for k in head:
                    d.moved[k] = min(b.lineno + k - a.lineno, b.body[0].lineno)
                _block(d, a.body, b.body, head)
                _block(d, getattr(a, "orelse", []), getattr(b, "orelse", []), head)
            continue
        # the first statement here that runs something; with none, the one before, else what leads to the block
        at = next((s for s in old[i1:] if not _no_code(s)), None) or \
            next((s for s in reversed(old[:i1]) if not _no_code(s)), None)
        d.hit |= _lines(at) if at is not None else above


def _functions(body: list) -> dict[str, ast.FunctionDef]:
    return {s.name: s for s in body if isinstance(s, ast.FunctionDef)}


def _pair(d: Diff, name: str, a: ast.FunctionDef, b: ast.FunctionDef) -> None:
    if _dump(a) == _dump(b):
        _keep(d, a, b)
    elif [_dump(x) for x in a.decorator_list] != [_dump(x) for x in b.decorator_list]:
        d.why = d.why or f"{name}'s decorators changed"
    elif _dump(a.args) != _dump(b.args):
        d.hit |= _lines(a)
    else:
        _block(d, a.body, b.body, _lines(a))


def _bound(s) -> list[str]:
    """The names a module-level assignment or import binds ([]: not one of those)."""
    if isinstance(s, ast.Assign) and all(isinstance(t, ast.Name) for t in s.targets):
        return [t.id for t in s.targets]
    if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name):
        return [s.target.id]
    if isinstance(s, (ast.Import, ast.ImportFrom)):
        return [(x.asname or x.name.split(".")[0]) for x in s.names]
    return []


def compare(old: str, new: str) -> Diff:
    """Two versions of a TRACKED file."""
    d = Diff()
    if old == new:
        n = old.count("\n") + 1
        d.moved = {k: k for k in range(1, n + 1)}
        return d
    A, B = _parse(old), _parse(new)
    fa, fb = _functions(A.body), _functions(B.body)
    had = {n for s in A.body for n in _bound(s)} | set(fa) | {s.name for s in A.body if isinstance(s, ast.ClassDef)}
    if len(fa) != sum(isinstance(s, ast.FunctionDef) for s in A.body) or len(fb) != sum(isinstance(s, ast.FunctionDef) for s in B.body):
        d.why = "a function is defined twice"
    for n, a in fa.items():
        if n in fb:
            _pair(d, n, a, fb[n])
        else:
            d.hit |= _lines(a)
            d.names.add(n)
    for n, b in fb.items():
        if n not in fa and (n in had or hasattr(builtins, n) or b.decorator_list):
            d.why = d.why or f"{n} is new and takes a name in use, or is decorated"
    ca = {s.name: s for s in A.body if isinstance(s, ast.ClassDef)}
    cb = {s.name: s for s in B.body if isinstance(s, ast.ClassDef)}
    for n in ca.keys() | cb.keys():
        if n not in ca:
            if n in had or cb[n].decorator_list or cb[n].bases:
                d.why = d.why or f"class {n} is new"
            continue
        if n not in cb:
            d.why = d.why or f"class {n} is gone"
            continue
        a, b = ca[n], cb[n]
        rest = lambda c: [_dump(x) for x in (*c.bases, *c.keywords, *c.decorator_list)] + \
            [_dump(s) for s in c.body if not isinstance(s, ast.FunctionDef)] + \
            [s.name for s in c.body if isinstance(s, ast.FunctionDef)]
        if rest(a) != rest(b):
            d.why = d.why or f"class {n} changed outside its methods"
            continue
        for x, y in zip((s for s in a.body if isinstance(s, ast.FunctionDef)), (s for s in b.body if isinstance(s, ast.FunctionDef))):
            _pair(d, f"{n}.{x.name}", x, y)
    # the module's own statements: a constant or import reaches the functions that name it, anything else everything
    sa = [s for s in A.body if not isinstance(s, (ast.FunctionDef, ast.ClassDef))]
    sb = [s for s in B.body if not isinstance(s, (ast.FunctionDef, ast.ClassDef))]
    ka, kb = [_dump(s) for s in sa], [_dump(s) for s in sb]
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ka, kb, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        for s in sa[i1:i2] + sb[j1:j2]:
            ns = _bound(s)
            if not ns or any(hasattr(builtins, n) for n in ns):
                d.why = d.why or f"a module-level statement changed (line {s.lineno})"
            d.names |= {n for n in ns if n in had or s in sa}
    return d


def _named(node) -> set[str]:
    """Every name a piece of code can mean: the names, the attributes and the imported names in it."""
    out = set()
    for x in ast.walk(node):
        if isinstance(x, ast.Name):
            out.add(x.id)
        elif isinstance(x, ast.Attribute):
            out.add(x.attr)
        elif isinstance(x, (ast.Import, ast.ImportFrom)):
            out |= {y.name for y in x.names}
    return out


def _each_function(tree):
    """(name, node) of the module's functions and its classes' methods."""
    for s in tree.body:
        if isinstance(s, ast.FunctionDef):
            yield s.name, s
        elif isinstance(s, ast.ClassDef):
            yield from ((m.name, m) for m in s.body if isinstance(m, ast.FunctionDef))


def name_lines(files: dict[str, str], names: set[str]) -> dict[str, set[int]] | None:
    """The lines of the functions that use a changed module constant, per TRACKED file; None where something outside a
    function does, or a file that is not narrowed."""
    out: dict[str, set[int]] = {}
    for f, src in files.items():
        if not any(n in src for n in names):
            continue
        tree = _parse(src)
        inside = set()
        for name, fn in _each_function(tree):
            if _named(fn) & names:
                # (its default values and decorators are read when the module is)
                if f not in TRACKED or any(_named(x) & names for x in (fn.args, *fn.decorator_list)):
                    return None
                inside |= _lines(fn)
        for s in tree.body:
            if isinstance(s, ast.FunctionDef):
                continue
            if isinstance(s, ast.ImportFrom) and f in TRACKED:
                if any(y.name in names and y.asname not in (None, y.name) for y in s.names):
                    return None   # (used under another name)
                continue
            if isinstance(s, ast.ClassDef):
                s = ast.Module(body=[x for x in s.body if not isinstance(x, ast.FunctionDef)] or [ast.Pass()], type_ignores=[])
            elif set(_bound(s)) & names:   # (the constant itself: what its value names is not a use of it)
                if _named(getattr(s, "value", None) or ast.Pass()) & names:
                    return None
                continue
            if _named(s) & names:
                return None
        if inside:
            out[f] = inside
    return out


def shared_functions(files: dict[str, str]) -> dict[str, set[str]]:
    """The functions of TRACKED files whose lines say nothing about one unit: a cached one, one that keeps a table
    (KEEPS_A_TABLE), one a file that is not narrowed imports (its own caches may hold the result), and all those call."""
    trees = {f: _parse(s) for f, s in files.items() if f in TRACKED}
    defs: dict[str, list] = {}
    for f, t in trees.items():
        for n, fn in _each_function(t):
            defs.setdefault(n, []).append((f, fn))
    todo = {n for f, t in trees.items() for n, fn in _each_function(t)
            if any("cache" in _dump(x).lower() for x in fn.decorator_list) or n in KEEPS_A_TABLE.get(f, ())}
    modules = {Path(f).stem for f in TRACKED}
    for f, src in files.items():
        if f in TRACKED or not f.startswith(("mushaf_model/", "mushaf_core/", "render/")):
            continue
        for x in ast.walk(ast.parse(src)):
            if isinstance(x, ast.ImportFrom) and (x.module or "").split(".")[-1] in modules:
                todo |= {y.name for y in x.names}
    out: dict[str, set[str]] = {}
    seen: set[str] = set()
    while todo:
        n = todo.pop()
        if n in seen:
            continue
        seen.add(n)
        for f, fn in defs.get(n, ()):
            out.setdefault(f, set()).add(n)
            todo |= _named(fn) & defs.keys() - seen
    return out


# --- the data -------------------------------------------------------------------------------------------------------

def _canon(x) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True)


def _entries(old: list, new: list) -> list | None:
    """The entries only one of two lists has; None where the entries both have stand in another order."""
    ka, kb = [json.dumps(x, ensure_ascii=False) for x in old], [json.dumps(x, ensure_ascii=False) for x in new]
    a, b = Counter(ka), Counter(kb)
    both = a & b
    if [k for k in ka if k in both] != [k for k in kb if k in both]:
        return None
    return [json.loads(k) for k in ((a - b) + (b - a))]


def _entry_reach(e: dict, lemmas: dict, ruwat) -> tuple:
    """(slots, ruwāt) one statement reaches."""
    w, vals = e.get("where") or {}, e.get("values") or {}
    slots = set(w["place"]) if "place" in w else \
        {s for x in w["lemma"] for s in lemmas.get(x, ())} if "lemma" in w else None
    # (the default, a refiled place and Ḥafṣ's reading, which every other is compared with, reach all twenty)
    named = set(vals)
    return slots, named if named and named <= set(ruwat) and "hafs" not in named and e.get("kind") != "refile" else None


def _new_values(a: dict, b: dict, said: list[dict], lemmas: dict, ruwat) -> tuple | str:
    """keys.yaml: where a key's `values` only gained or lost names, the statements that said such a name already (it was left
    out until now, or is from now on; a statement that is new says so in its own file); ALL for any other change."""
    def rest(x):
        return json.dumps([(k, [(f, v) for f, v in r.items() if f != "values"]) for k, r in x.items()])
    if rest(a) != rest(b):
        return ALL
    out = []
    for k, r in a.items():
        was, now = r.get("values"), b[k].get("values")
        if not was or not now:
            if was != now:
                return ALL
            continue
        if [v for v in now if v in was] != [v for v in was if v in now]:
            return ALL
        more, rules = set(now) ^ set(was), (k, f"table:{r.get('listed')}")
        out += [_entry_reach(s, lemmas, ruwat) for s in said if s.get("rule") in rules
                and more & {v for vs in (s.get("values") or {}).values() for v in vs or ()}]
    return tuple(out)


def _relation_rows(es: list, ruwat) -> tuple | str:
    """data/relations: the ruwāt the changed rows name (Relations.rows reads a rāwī's own rows only). ALL where a row names
    none, or names Ḥafṣ, whom every other is compared with."""
    out = []
    for e in es:
        named = set(e.get("ruwat") or ())
        if not named or not named <= set(ruwat) or "hafs" in named:
            return ALL
        out.append((None, named))
    return tuple(out)


def _new_places(a: dict, b: dict, names_may_differ: bool) -> tuple | str:
    """tags.yaml, lemmas.yaml (a name → its slots): the slots a name gained or lost (each is asked of one word at a time)."""
    if not names_may_differ and list(a) != list(b):
        return ALL
    slots = {s for k in a.keys() | b.keys() for s in set(a.get(k) or ()) ^ set(b.get(k) or ())}
    return ((slots, None),) if slots else ()


def data_change(path: str, old: str, new: str, lemmas: dict, ruwat, said: list[dict] = ()) -> tuple | str:
    """What an edited data file reaches: (slots or None for every slot, ruwāt or None for all) pairs, or ALL.
    `said`: the statements as they were."""
    d = Path(path).parent.name
    name = Path(path).stem if d == "statements" else ""
    if name in ("cases", "lexicon", "kabir_letters", "saghir_letters", "fixed"):
        return ALL
    if d not in ("farsh_text", "farsh_books", "tahrir", "statements") and Path(path).name not in ("implications.yaml", "equalities.yaml"):
        return ALL
    A, B = yaml.load(old, Loader=_Loader), yaml.load(new, Loader=_Loader)
    if json.dumps(A) == json.dumps(B):   # (only comments or layout)
        return ()
    if name == "keys":
        return _new_values(A, B, said, lemmas, ruwat)
    if name in ("tags", "lemmas"):
        return _new_places(A, B, name == "lemmas")
    if d == "farsh_text":
        A, B = A or {}, B or {}
        slots = {s for s in A.keys() | B.keys() if json.dumps(A.get(s)) != json.dumps(B.get(s))}
        return ((slots, None),) if slots and all(SLOT.fullmatch(s) for s in slots) else ALL
    if not isinstance(A or [], list) or not isinstance(B or [], list):
        return ALL
    es = _entries(A or [], B or [])
    if es is None:
        return ALL
    if d == "relations":
        return _relation_rows(es, ruwat)
    out = []
    for e in es:
        if d != "statements":
            slots = set(SLOT.findall(_canon([e.get("place"), e.get("also"), e.get("recurs")])))
            if not slots:
                return ALL
            out.append((slots, None))
            continue
        out.append(_entry_reach(e, lemmas, ruwat))
    return tuple(out)


# --- the word tables --------------------------------------------------------------------------------------------------

# Files that only make the words a reading starts from, and what the rest of the engine may take from each (a use of
# anything else, or of the module itself, makes an edit to them reach everything).
TABLE_FILES = {"mushaf_model/base.py": {"base"}, "mushaf_model/base_tags.py": set(), "mushaf_model/patterns.py": set(),
               "mushaf_model/variants.py": {"lookup", "problems", "group_key"}, "data/statements/lexicon.yaml": set()}

_MAKE_TABLES = """
import hashlib, json, sys
sys.path.insert(0, ".")
from mushaf_model import base, sources, variants
def word(w):
    return [[repr(s.wk)] + sorted(s.tags) for s in w] + [getattr(w, k) for k in w.BOUNDARY]
def canon(x):
    if isinstance(x, (set, frozenset)):
        return sorted(x)
    return word(x) if hasattr(x, "BOUNDARY") else x
out = {s: [word(base.base(s))] for s in sources.words()}
for s in sources.farsh_texts():
    vs, ps = variants._slot(s)
    out.setdefault(s, []).append([[[k, canon(v)] for k, v in sorted(vars(x).items())] for x in (*vs, *ps)])
json.dump({s: hashlib.sha256(json.dumps(v, default=repr).encode()).hexdigest()[:12] for s, v in out.items()}, sys.stdout)
"""


def tables_used_elsewhere(files: dict[str, str]) -> bool:
    """Whether a file outside TABLE_FILES takes from one of them what is not a table's value."""
    stems = {Path(f).stem: ok for f, ok in TABLE_FILES.items() if f.endswith(".py")}
    for f, src in files.items():
        if f in TABLE_FILES or not f.endswith(".py"):
            continue
        for x in ast.walk(ast.parse(src)):
            if isinstance(x, ast.Import) and any(y.name.split(".")[-1] in stems for y in x.names):
                return True
            if isinstance(x, ast.ImportFrom):
                mod = (x.module or "").split(".")[-1]
                if mod in stems and not {y.name for y in x.names} <= stems[mod]:
                    return True
                if mod in ("", "mushaf_model") and any(y.name in stems for y in x.names):
                    return True
    return False


def _with_calls(src: str, name: str) -> list[str]:
    """The code of a module's function and of all it names in the module."""
    top = {n: s for s in _parse(src).body for n in ([s.name] if isinstance(s, (ast.FunctionDef, ast.ClassDef)) else _bound(s))}
    seen, todo = set(), {name}
    while todo:
        n = todo.pop()
        seen.add(n)
        todo |= (_named(top[n]) & top.keys() - seen) if n in top else set()
    return [_dump(top[n]) if n in top else n for n in sorted(seen)]


def _tables(files: dict[str, str]) -> dict[str, str]:
    """slot → a hash of its base word and its variants, as `files` (over today's tree) make them."""
    import shutil
    import subprocess
    import tempfile
    key = hashlib.sha256(_canon([_MAKE_TABLES, _sha("sources/spine/hafs.jsonl"), sorted(files.items())]).encode()).hexdigest()[:24]
    kept = ROOT / "build" / "cache" / "tables" / f"{key}.json"
    if kept.is_file():
        return json.loads(kept.read_text())
    with tempfile.TemporaryDirectory() as d:
        for x in ("mushaf_model", "mushaf_core", "data"):
            shutil.copytree(ROOT / x, Path(d) / x, ignore=shutil.ignore_patterns("__pycache__"))
        os.symlink(ROOT / "sources", Path(d) / "sources")
        for f, t in files.items():
            (Path(d) / f).parent.mkdir(parents=True, exist_ok=True)
            (Path(d) / f).write_text(t, encoding="utf-8")
        p = subprocess.run([sys.executable, "-c", _MAKE_TABLES], cwd=d, capture_output=True, text=True, check=True,
                           env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
    kept.parent.mkdir(parents=True, exist_ok=True)
    for old in sorted(kept.parent.glob("*.json"), key=lambda f: f.stat().st_mtime)[:-5]:
        old.unlink(missing_ok=True)
    kept.write_text(p.stdout)
    return json.loads(p.stdout)


def table_change(old: dict[str, str], new: dict[str, str], make=_tables) -> set[str] | str:
    """An edit to TABLE_FILES: the slots whose base word or variants it changes, or ALL."""
    from concurrent.futures import ThreadPoolExecutor
    if tables_used_elsewhere(old) or tables_used_elsewhere(new):
        return ALL
    v = "mushaf_model/variants.py"
    if v in old and (v not in new or _with_calls(old[v], "group_key") != _with_calls(new[v], "group_key")):
        return ALL   # (the one function the engine calls for itself)
    try:
        with ThreadPoolExecutor(2) as ex:
            a, b = ex.map(make, (old, new))
    except Exception:   # noqa: BLE001 - files that do not load: whoever reads them says so
        return ALL
    return {s for s in a.keys() | b.keys() if a.get(s) != b.get(s)}


# --- watching a unit ------------------------------------------------------------------------------------------------

class Tracer:
    """The lines of TRACKED files and the project files each unit uses, in this process."""

    TOOL = 4   # (a sys.monitoring tool number no debugger, profiler or coverage tool takes)

    def __init__(self):
        self.files = {str(ROOT / f): f for f in TRACKED}
        self.now: set = set()
        self.opened: set[str] = set()
        self.aside = False   # Ḥafṣ's run of the same words, which his own unit answers for (`hafs_aside`)
        root = str(ROOT) + os.sep

        def opened(event, args):
            if event == "open" and isinstance(args[0], (str, Path)) and str(args[0]).startswith(root):
                self.opened.add(str(args[0])[len(root):])
        sys.addaudithook(opened)
        M = sys.monitoring
        M.use_tool_id(self.TOOL, "al-mushaf reach")

        def line(code, n):
            f = self.files.get(code.co_filename)
            if f is None:
                return M.DISABLE
            if self.aside:
                return None
            self.now.add((f, n))
            return M.DISABLE
        M.register_callback(self.TOOL, M.events.LINE, line)

    def __enter__(self) -> set:
        self.now = out = set()
        sys.monitoring.set_events(self.TOOL, sys.monitoring.events.LINE)
        sys.monitoring.restart_events()
        return out

    def __exit__(self, *exc):
        sys.monitoring.set_events(self.TOOL, 0)


def fresh_unit(m) -> None:
    """The engine's per-reading caches emptied, so that this unit runs (and is seen to run) all it depends on."""
    from mushaf_model import records, rules
    rules.keep_next()
    for c in (m._runs, m._ofs, m._walks):
        c.clear()
    records._OFS.clear()
    records.clear_next()


def hafs_aside(t: Tracer) -> None:
    """Ḥafṣ's run of a span (records._hafs_run), kept for the next rāwī's unit, leaves its lines out of the unit: the
    unit of Ḥafṣ for the same span ran them, and is joined to every rāwī's (`State.reached`, `beside`)."""
    from mushaf_model import records
    run = records._hafs_run

    def aside(ref, stop):
        was, t.aside = t.aside, True
        try:
            return run(ref, stop)
        finally:
            t.aside = was
    records._hafs_run = aside


# --- the state a set of units was read in ---------------------------------------------------------------------------

def _is_data(f: str) -> bool:
    return f.startswith("data/")


def project_files(names) -> dict[str, str]:
    """{path: text} of those of the files that exist."""
    return {f: (ROOT / f).read_text(encoding="utf-8") for f in sorted(names) if (ROOT / f).is_file()}


def loaded() -> set[str]:
    """The engine's modules this process has imported (CODE_DIRS), by path."""
    out = set()
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None) or ""
        if f.startswith(str(ROOT) + os.sep):
            r = f[len(str(ROOT)) + 1:]
            if r not in NO_READING and r.split("/")[0] in CODE_DIRS and r.count("/") == 1 and r.endswith(".py"):
                out.add(r)
    return out


def _sha(f: str) -> str | None:
    p = ROOT / f
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


DATA_DIRS = ("data/farsh_text", "data/farsh_books", "data/statements")   # (read whole: a new file in one is an input)


class State:
    """What a set of units was read from: the sources and data (`files`), other inputs by hash (`shas`), and each unit's
    lines and result (`units`: name → {"lines", "got"}). One gzipped JSON file. A unit's lines are a number whose bit i
    stands for `index[i]`, a (file, line): there are 12,080 pages of about 2,000 lines each."""

    FORMAT = 2

    def __init__(self, files=None, shas=None, units=None, extra="", index=()):
        self.files, self.shas, self.extra = files or {}, shas or {}, extra
        self.index: list[tuple[str, int]] = list(index)
        self._at = {x: 1 << i for i, x in enumerate(self.index)}
        self.units: dict[str, dict] = {}
        for k, u in (units or {}).items():
            if isinstance(u["lines"], int):
                self.units[k] = u
            else:
                self.add(k, u["lines"], u["got"])

    def add(self, unit: str, lines: set, got) -> None:
        """A unit just read: the lines it ran, its result."""
        b = 0
        for x in lines:
            if x not in self._at:
                self._at[x] = 1 << len(self.index)
                self.index.append(x)
            b |= self._at[x]
        self.units[unit] = {"lines": b, "got": got}

    def _mask(self, lines: set) -> int:
        return sum(1 << i for i, x in enumerate(self.index) if x in lines)

    @classmethod
    def load(cls, path: Path) -> "State | None":
        try:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError, EOFError):
            return None
        if d.get("format") != cls.FORMAT or d.get("python") != sys.version:
            return None
        return cls(d["files"], d["shas"], {k: {"lines": int(b, 16), "got": got} for k, (b, got) in d["units"].items()},
                   d["extra"], [tuple(x) for x in d["index"]])

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=1) as f:
            f.write(json.dumps({"format": self.FORMAT, "python": sys.version, "extra": self.extra, "files": self.files,
                                "shas": self.shas, "index": self.index,
                                "units": {k: [f"{u['lines']:x}", u["got"]] for k, u in self.units.items()}}, ensure_ascii=False))
        os.replace(tmp, path)

    def reached(self, holds, beside=lambda k: (), extra: str = "") -> tuple[set[str], list[str], "State"]:
        """(the units to read again, why, the state with every other unit carried over to today's sources).

        `holds(unit, slots, ruwat)`: whether a unit reads any of the slots (None: any at all) for one of the ruwāt
        (None: any). `beside(unit)`: units whose lines count as its own too. `extra`: what else the caller's results
        depend on (its own code), compared whole."""
        now = project_files(set(self.files) | {str(p.relative_to(ROOT)) for d in DATA_DIRS for p in (ROOT / d).glob("*.yaml")})
        shas = {f: _sha(f) for f in self.shas}
        every, why = set(self.units), []
        blank = State(now, shas, {}, extra)
        if extra != self.extra:
            return every, ["the reader's own code changed"], blank
        hits: set = set()
        moved: dict[str, dict[int, int]] = {}
        names: set[str] = set()
        out: set[str] = set()
        shared = None
        if shas != self.shas:
            return every, [f"{next(f for f in shas if shas[f] != self.shas[f])} changed"], blank
        tables = [f for f in TABLE_FILES if self.files.get(f) != now.get(f)]
        if tables and all(f in self.files and f in now for f in tables):
            slots = table_change(self.files, now)
            if slots != ALL:
                if slots:
                    out |= {k for k in self.units if holds(k, slots, None)}
                why.append(f"{', '.join(tables)}: {len(slots)} words changed")
            else:
                tables = []
        for f in sorted(set(now) | set(self.files)):
            a, b = self.files.get(f), now.get(f)
            if a == b or f in NO_READING or f in tables:
                continue
            if _is_data(f):
                if a is None or b is None:
                    return every, [f"{f} is {'new' if a is None else 'gone'}"], blank
                got = data_change(f, a, b, yaml.load(now.get("data/statements/lemmas.yaml", "{}"), Loader=_Loader) or {}, _ruwat(),
                                  _said(self.files) if f.endswith("/keys.yaml") else ())
                if got == ALL:
                    return every, [f"{f} changed"], blank
                for slots, ruwat in got:
                    out |= {k for k in self.units if k not in out and holds(k, slots, ruwat)}
                if got:
                    n = set().union(*(s or () for s, _ in got))
                    why.append(f"{f}: {len(got)} entries, {'every place' if any(s is None for s, _ in got) else f'{len(n)} places'}")
                continue
            if a is None or b is None:
                if a is None and f not in TRACKED:   # (a new module: whoever uses it changed too)
                    continue
                return every, [f"{f} is {'new' if a is None else 'gone'}"], blank
            if f not in TRACKED:
                if _dump(_parse(a)) == _dump(_parse(b)):
                    continue
                return every, [f"{f} changed (its results are cached across units)"], blank
            d = compare(a, b)
            if d.why:
                return every, [f"{f}: {d.why}"], blank
            moved[f] = d.moved
            names |= d.names
            if d.hit:
                if shared is None:
                    shared = shared_functions(self.files)
                for n, fn in _each_function(_parse(a)):
                    if n in shared.get(f, ()) and _lines(fn) & d.hit:
                        return every, [f"{f}: {n} changed (its results are cached across units)"], blank
                hits |= {(f, k) for k in d.hit}
                why.append(f"{f}: changed at line {min(d.hit)}" + (f" and {len(d.hit) - 1} more" if len(d.hit) > 1 else ""))
        if names:
            code = {f: s for f, s in self.files.items() if not _is_data(f)}
            ls = name_lines(code, names)
            shared = shared or shared_functions(self.files)
            if ls is None or any(_lines(fn) & ls.get(f, set()) and n in shared.get(f, ())
                                 for f in ls for n, fn in _each_function(_parse(code[f]))):
                return every, [f"{', '.join(sorted(names))} changed (read outside one unit)"], blank
            hits |= {(f, k) for f, v in ls.items() for k in v}
            why.append(f"{', '.join(sorted(names))} changed")
        if hits:
            mask = self._mask(hits)
            direct = {k for k, u in self.units.items() if u["lines"] & mask}
            out |= direct | {k for k in self.units if any(b in direct or b not in self.units for b in beside(k))}
        index = [(f, moved[f].get(n, n)) if f in moved else (f, n) for f, n in self.index]   # (the same lines, where they are now)
        return out, why, State(now, shas, {k: dict(u) for k, u in self.units.items() if k not in out}, extra, index)


def _said(files: dict[str, str]) -> list[dict]:
    """Every statement in a state's files."""
    docs = [yaml.load(t, Loader=_Loader) for f, t in files.items() if f.startswith("data/statements/")]
    return [s for d in docs if isinstance(d, list) for s in d if isinstance(s, dict)]


@lru_cache(maxsize=1)
def _ruwat() -> tuple[str, ...]:
    from .ruwat import RUWAT
    return tuple(RUWAT)


def add_inputs(st: State, used: set[str]) -> None:
    """The files the units just read used (`Tracer.opened`, `loaded`), put in the state as they are today."""
    text = {f for f in used if _is_data(f) or f in used and f.split("/")[0] in CODE_DIRS and f.endswith(".py")}
    st.files.update({f: t for f, t in project_files(text - st.files.keys()).items()})
    st.shas.update({f: _sha(f) for f in used - text if f.startswith("sources/") and f not in st.shas})


def source_of(*things) -> str:
    """A hash of some functions' code, comments and docstrings aside (the `extra` of a state)."""
    import inspect
    import textwrap
    h = hashlib.sha256()
    for x in things:
        h.update(_dump(_parse(textwrap.dedent(inspect.getsource(x)))).encode() if callable(x) else repr(x).encode())
    return h.hexdigest()

