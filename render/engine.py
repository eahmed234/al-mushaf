"""Which engine render reads: the old one (`mushaf_data.api`, the default) or the uṣūl model (`mushaf_model.api`, the
same call signature). Chosen by the environment variable MUSHAF_ENGINE (`old` or `model`), which render.pack's and
render.page's `--engine` set, so a forked build worker reads the same engine as its parent.

    from render import engine
    m = engine.Mushaf()                 # the engine object
    engine.tied(occs, avail)            # that engine's ties (Mushaf.prepare's occurrences)
    engine.hash_files()                 # the source files a pack built with it depends on

The model build still reads a few things from mushaf_data (render.pack: the uṣūl tables for the catalogue's labels;
render.page: the spine, the text clusters, PAUSE, RUWAT); docs/usul-model.md, stages 2 and 3. Its constraint rows and
`as_base` come from the relation (render/validity.py).
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINES = ("old", "model")
VAR = "MUSHAF_ENGINE"


def name() -> str:
    n = os.environ.get(VAR) or "old"
    if n not in ENGINES:
        raise ValueError(f"{VAR}={n!r}: one of {', '.join(ENGINES)}")
    return n


def use(n: str | None) -> str:
    """Set the engine for this process and the workers it forks (None: leave it as it is)."""
    if n is not None:
        if n not in ENGINES:
            raise ValueError(f"engine {n!r}: one of {', '.join(ENGINES)}")
        os.environ[VAR] = n
    return name()


def api():
    if name() == "model":
        from mushaf_model import api as a
    else:
        from mushaf_data import api as a
    return a


def Mushaf(*args, **kw):   # noqa: N802 - the class it makes
    return api().Mushaf(*args, **kw)


def tied(occs, avail: dict) -> dict[str, str]:
    return api().tied(occs, avail)


def hash_files() -> list[Path]:
    """The engine's own code, beyond mushaf_data/*.py (which render.pack.input_hash always hashes: the model build
    reads mushaf_data too): the model's modules and render/validity.py, and this file."""
    out = [Path(__file__)]
    if name() == "model":
        out += sorted((ROOT / "mushaf_model").glob("*.py")) + [ROOT / "render" / "validity.py"]
    return out
