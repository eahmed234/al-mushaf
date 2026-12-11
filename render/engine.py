"""Which engine everything reads: the uṣūl model (`mushaf_model.api`, the default since stage 4, 2026-12-10) or the old
one (`mushaf_data.api`, frozen, still selectable until stage 5). Both have one call signature. Chosen by the environment
variable MUSHAF_ENGINE (`model` or `old`), which `--engine` on render.pack, render.page and checks.api sets (`use`), so
a forked worker reads the same engine as its parent. docs/history-usul-model.md, "Stage 4".

    from render import engine
    m = engine.Mushaf()                 # the engine object
    engine.name()                       # "model" or "old"
    engine.of(m)                        # the engine an object is (None: another class, such as a test's subclass)
    engine.tied(occs, avail)            # that engine's ties (Mushaf.prepare's occurrences)
    engine.hash_files()                 # the source files a pack built with it depends on
    engine.add_argument(ap)             # the `--engine` option of a command

Who reads it: render.pack and render.page (the packs); checks.api, and what reads its rows or its engine
(checks.usul_debt, tools/check.py, tools/editor.py, pipeline.usul_guard's snapshot). What reaches into the old engine's
own methods stays on the old engine by name (checks.usul_listed, checks.mudgham, pipeline.gate, pipeline.usul_guard's
guards, checks.futuh.fill, tools/golden.py, tools/thaw_diff.py; STATUS.md, stage 5).

The model build still reads a few things from mushaf_data (render.pack: the uṣūl tables for the catalogue's labels;
render.page: the spine, the text clusters, PAUSE, RUWAT); docs/history-usul-model.md, stages 2 and 3. Its constraint rows and
`as_base` come from the relation (render/validity.py).
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINES = ("model", "old")
DEFAULT = "model"
VAR = "MUSHAF_ENGINE"
MODULES = {"model": "mushaf_model.api", "old": "mushaf_data.api"}


def name() -> str:
    n = os.environ.get(VAR) or DEFAULT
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


def add_argument(ap) -> None:
    """`--engine` on an argparse parser; the command calls `use(args.engine)` before it reads."""
    ap.add_argument("--engine", choices=ENGINES, default=None,
                    help=f"the engine read (render.engine; default ${VAR}, else {DEFAULT})")


def api(n: str | None = None):
    if (n or name()) == "model":
        from mushaf_model import api as a
    else:
        from mushaf_data import api as a
    return a


def Mushaf(*args, **kw):   # noqa: N802 - the class it makes
    return api().Mushaf(*args, **kw)


def of(m) -> str | None:
    """The engine `m` is an object of, exactly (a subclass, such as a test's patched engine, is None)."""
    return next((n for n, mod in MODULES.items() if type(m).__module__ == mod and type(m).__name__ == "Mushaf"), None)


def tied(occs, avail: dict) -> dict[str, str]:
    return api().tied(occs, avail)


def hash_files() -> list[Path]:
    """The engine's own code, beyond mushaf_data/*.py (which render.pack.input_hash always hashes: the model build
    reads mushaf_data too): the model's modules and render/validity.py, and this file."""
    out = [Path(__file__)]
    if name() == "model":
        out += sorted((ROOT / "mushaf_model").glob("*.py")) + [ROOT / "render" / "validity.py"]
    return out
