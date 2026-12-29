"""The madd data from Python: `./mushaf build` writes it with the packs and checks it (engine/src/madd_data.rs says what it holds and
what is checked; docs/packs.md, "Madd data"), and `./mushaf madd check` checks a build again. Here the tests ask the same of a folder
of their own."""
from __future__ import annotations

from pathlib import Path

from mushaf_core.paths import ROOT
from mushaf_model.api import madd as _ask

SCHEMA = 1          # engine/src/madd_data.rs
LAYOUTS = ("madinah15", "indopak13", "indopak16", "indopak15")   # the page layouts, the default first (engine/src/layout.rs LAYOUTS)


def build_of(layout: str) -> Path:
    """The folder a layout's build is in: build/ for the default, build/{layout}/ for another."""
    return ROOT / "build" if layout == LAYOUTS[0] else ROOT / "build" / layout


def packs_of(layout: str) -> Path:
    return build_of(layout) / "pack"


def out_of(layout: str) -> Path:
    return build_of(layout) / "madd_data"


def base_hash(view: dict) -> str:
    """The hash a page's places are held to: of a pack page's view, as the stop data and the publish (web/scripts/built.ts) have it."""
    return _ask("base_hash", view=view)


def build(ruwat: list[str], packs: Path, out: Path, layout: str = LAYOUTS[0]) -> dict:
    """Writes every bundle of `ruwat` for `layout` from the packs in `packs`, and the index."""
    try:
        made = _ask("build", packs=str(packs), out=str(out), layout=layout, ruwat=ruwat)
    except ValueError as e:
        raise SystemExit(str(e)) from e
    return {"bundles": len(made), "pages": sum(len(e["pages"]) for _, e in made)}


def letterless(places: dict) -> list[tuple[str, str, str]]:
    """(slot, rule, wajh) of every rule of a page's `places` that has no letter for its sign."""
    return [tuple(x) for x in _ask("letterless", places=places)]


def problems(ruwat: list[str], packs: Path, out: Path, layout: str = LAYOUTS[0]) -> tuple[list[str], int]:
    """What is wrong between the built madd data and the packs beside it: (the problems, pages placed again)."""
    bad, n = _ask("problems", packs=str(packs), out=str(out), layout=layout, ruwat=ruwat)
    return bad, n
