"""data/statements/ as it is written, and what the engine reads in it.

    read_dir()                          the statements, keys.yaml and lemmas.yaml of a directory, as they are
    meta("starts")                      one of the other tables, as it is
    load().values("warsh", key, slot)   the values the engine gives the rāwī for the key at the word, the default first
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from mushaf_core import yamlio
from mushaf_core.paths import DATA

from .api import _default

DIR = DATA / "statements"
META = ("keys.yaml", "lemmas.yaml", "tags.yaml", "lexicon.yaml", "cases.yaml", "kabir_letters.yaml", "saghir_letters.yaml",
        "zaid_letters.yaml", "waqf_rasm.yaml", "stop_ends.yaml", "starts.yaml", "bayn_suratayn.yaml")


def read_dir(path: Path = DIR) -> tuple[list[dict], dict, dict]:
    """(the statements, keys.yaml, lemmas.yaml)"""
    rows = [s for f in sorted(path.glob("*.yaml")) if f.name not in META for s in yamlio.load(f) or []]
    return rows, yamlio.load(path / "keys.yaml") or {}, yamlio.load(path / "lemmas.yaml") or {}


@lru_cache(maxsize=None)
def meta(name: str):
    """data/statements/<name>.yaml (shared: not to be changed)."""
    return yamlio.load(DIR / f"{name}.yaml") or {}


@dataclass(frozen=True)
class Answer:
    values: list[str]          # the default first
    key: str                   # the choice they are read under: the key, or `key@slot`
    base: str                  # the key read
    cites: dict[str, list[str]]


class Statements:
    """The statements as the engine reads them."""

    @property
    def keys(self) -> dict:
        return read_dir()[1]

    def resolve(self, rawi: str, key: str, slot: str = "") -> Answer:
        a = _default().ask("answer", rawi=rawi, key=key, slot=slot or None)
        return Answer(list(a["values"]), a["key"], a["base"], a["values"])

    def values(self, rawi: str, key: str, slot: str = "") -> list[str]:
        return self.resolve(rawi, key, slot).values


@lru_cache(maxsize=1)
def load() -> Statements:
    return Statements()
