"""A result cache for the checks and the guards, per (what, rāwī, sūrah), under build/cache/.

    from mushaf_core import cache
    r = cache.get("api", ("books", rawi, surah), lambda: check(rawi, surah, m))

The key is coarse on purpose: one hash (`inputs_key`) of every file a reading or a check can read (data/, sources/, books/,
and the code: mushaf_core/, mushaf_model/, checks/, pipeline/, tools/), by content, and the Python version. Any change to
any of them (an uṣūl table, the farsh of any sūrah, a line of either engine) is a miss for everything, so a stale entry
cannot be read: no finer key is tried, since a farsh entry can place a word in another sūrah (`also`, `recurs`) and the
engine reads tables whole. A caller that reads either engine puts the engine's name in its parts (checks.api).

Off with `--no-cache` (the checks and the guard pass it on as `MUSHAF_NO_CACHE=1`, which their worker processes inherit) or
`enabled(False)`. Entries are JSON, written to a temporary file and renamed into place, so parallel workers never read half a
file; two workers computing the same entry write the same bytes. `python3 -m mushaf_core.cache clear` empties it.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from functools import lru_cache
from pathlib import Path

from .paths import ROOT

CACHE = ROOT / "build" / "cache"
TREES = ("data", "sources", "books", "mushaf_core", "mushaf_model", "checks", "pipeline", "tools")
SKIP_DIRS = {"__pycache__", "work", "out", "reviews", "gold"}  # pipeline's scratch and outputs (no reading depends on them)
_on: bool | None = None


def enabled(on: bool | None = None) -> bool:
    """Whether the cache is used (set it with `on`; by default on unless MUSHAF_NO_CACHE is set)."""
    global _on
    if on is not None:
        _on = on
        if not on:
            os.environ["MUSHAF_NO_CACHE"] = "1"  # (worker processes started after this inherit it)
    if _on is None:
        _on = not os.environ.get("MUSHAF_NO_CACHE")
    return _on


def _files(root: Path):
    for t in TREES:
        base = root / t
        if not base.exists():
            continue
        for dp, dns, fns in os.walk(base, followlinks=True):
            dns[:] = sorted(d for d in dns if d not in SKIP_DIRS and not d.startswith("."))
            for f in sorted(fns):
                if not f.endswith((".pyc", ".pdf")) and not f.startswith("."):
                    yield Path(dp) / f


@lru_cache(maxsize=4)
def inputs_key(root: Path = ROOT) -> str:
    """One hash of every input file's path and bytes (and the Python version)."""
    h = hashlib.sha256(sys.version.encode())
    for p in _files(root):
        h.update(str(p.relative_to(root)).encode() + b"\0")
        h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()[:20]


def _path(what: str, parts: tuple, root: Path, key: str | None = None) -> Path:
    name = "_".join(str(x) for x in parts)
    return CACHE / (key or inputs_key(root)) / what / f"{name}.json"


def get(what: str, parts: tuple, compute, root: Path = ROOT, key: str | None = None):
    """The cached result of `compute()` for (what, parts), computing and storing it on a miss. Results go through JSON (tuples
    come back as lists: callers store what they print or compare). `key`: a caller's own name of all the result is made from,
    in place of `inputs_key` (checks.api: the reading itself, by the record's hashes)."""
    if not enabled():
        return compute()
    p = _path(what, parts, root, key)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    r = compute()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"{p.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)
    return json.loads(json.dumps(r, ensure_ascii=False))


def clear() -> None:
    import shutil
    shutil.rmtree(CACHE, ignore_errors=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["clear"]:
        clear()
    else:
        print(inputs_key())
