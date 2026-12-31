"""The farsh entries and al-Budūr's taḥrīr, by slot.

    farsh_books()      slot → the farsh entries at it (data/farsh_books/*.yaml)
    tahrir_budur()     slot → al-Budūr's taḥrīr statements there (data/tahrir/budur.yaml)
"""
from __future__ import annotations

from functools import lru_cache

from mushaf_core import yamlio
from mushaf_core.paths import DATA


@lru_cache(maxsize=1)
def farsh_books() -> dict[str, list[dict]]:
    """slot → the farsh entries at it (data/farsh_books), each with its file's name (`file`). Shared: callers must not
    change it."""
    out: dict[str, list[dict]] = {}
    for f in sorted((DATA / "farsh_books").glob("*.yaml")):
        for e in yamlio.load(f) or []:
            e = {**e, "file": f.name}
            for w in e["place"]:
                out.setdefault(w, []).append(e)
    return out


@lru_cache(maxsize=1)
def tahrir_budur() -> dict[str, list[dict]]:
    """slot → al-Budūr's taḥrīr statements at it (data/tahrir/budur.yaml, each entry at every slot of its `place`): the
    `tahrir` of a word record. Shared: callers must not change it."""
    p = DATA / "tahrir" / "budur.yaml"
    out: dict[str, list[dict]] = {}
    for e in (yamlio.load(p) if p.exists() else None) or []:
        for w in e["place"]:
            out.setdefault(w, []).append(e)
    return out
