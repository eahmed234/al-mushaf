"""data/relations/ as it is written, and the engine's verdict on it.

    read_dir()                       the implications, the equalities and their sources of a directory, as they are
    load().valid("warsh", choice)    whether the values may be read together in one reading
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from mushaf_core import yamlio
from mushaf_core.paths import DATA

from .api import _default

DIR = DATA / "relations"


def read_dir(path: Path = DIR) -> tuple[list, list, list]:
    return tuple(yamlio.load(path / f"{n}.yaml") or [] for n in ("implications", "equalities", "sources"))


class Relations:
    def __init__(self):
        self.implications, self.equalities, self.sources = read_dir()

    def rows(self, rawi: str, enforced: bool = True) -> tuple[list[dict], list[dict]]:
        """The implications and the equalities that name the rāwī."""
        keep = lambda r: rawi in (r.get("ruwat") or []) and (not enforced or r.get("enforced") is True)  # noqa: E731
        return [r for r in self.implications if keep(r)], [r for r in self.equalities if keep(r)]

    def check(self, rawi: str, choice: dict) -> list[str]:
        """The ids of what refuses the values together: rows, and the reading's ways (`ways:` and its id)."""
        return [x["row"] for x in self.refusals(rawi, choice)]

    def refusals(self, rawi: str, choice: dict) -> list[dict]:
        """The same with the `keys` that cannot stand together and their `values`."""
        return _default().ask("refused_by", rawi=rawi, choice=choice)

    def valid(self, rawi: str, choice: dict) -> bool:
        return not self.check(rawi, choice)


@lru_cache(maxsize=1)
def load() -> Relations:
    return Relations()
