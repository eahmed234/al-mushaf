"""The verse counts ʿadd al-āy (data/counts.yaml): where each count ends a verse.

The spine is Ḥafṣ's text in the Kūfī numbering, so the Kūfī's verse ends are the spine's. The table lists only
the places the counts differ on: for each, the slot (the last word before the verse end in question) and the
counts that end a verse there. Every other count's ends are the spine's, less the Kūfī ends it lacks, plus its
own ends the Kūfī lacks.

    ends("basri")            every slot after which the Baṣrī ends a verse
    is_end(slot, "madani2")  one slot
    totals(surah)            {count: verses} as the books give them
    places(surah)            the differing places, as stored

A place where a book reports a khulf within one count lists that count under `khulf`; `ends()` follows the
book's total (the place's `khulf_default`, true or false), `ends(count, khulf=True|False)` forces one side.
"""
from __future__ import annotations

from functools import lru_cache

from .paths import DATA

COUNTS = ("madani1", "madani2", "makki", "basri", "dimashqi", "himsi", "kufi")
NAMES = {"madani1": "al-Madanī al-awwal", "madani2": "al-Madanī al-akhīr", "makki": "al-Makkī", "basri": "al-Baṣrī",
         "dimashqi": "al-Dimashqī", "himsi": "al-Ḥimṣī", "kufi": "al-Kūfī"}
PATH = DATA / "counts.yaml"


@lru_cache(maxsize=1)
def table() -> dict:
    from .yamlio import load_cached
    return load_cached(PATH)


@lru_cache(maxsize=1)
def spine_ends() -> frozenset[str]:
    """The Kūfī verse ends: each spine verse's last word."""
    from .spine import words, wid
    last = {}
    for w in words():
        s, a, _ = wid(w)
        last[(s, a)] = w
    return frozenset(last.values())


def places(surah: int | None = None) -> list[dict]:
    t = table()["surahs"]
    if surah is not None:
        return list((t.get(surah) or {}).get("places") or [])
    return [p for s in sorted(t) for p in (t[s].get("places") or [])]


def totals(surah: int) -> dict:
    return dict((table()["surahs"].get(surah) or {}).get("totals") or {})


def _ends_here(p: dict, count: str, khulf: bool | None) -> bool:
    if count in (p.get("khulf") or []):
        return p.get("khulf_default", True) if khulf is None else khulf
    return count in p["ends"]


@lru_cache(maxsize=None)
def ends(count: str, khulf: bool | None = None) -> frozenset[str]:
    """Every slot after which `count` ends a verse."""
    if count not in COUNTS:
        raise ValueError(f"unknown count {count!r}; one of {COUNTS}")
    out = set(spine_ends())
    for p in places():
        if _ends_here(p, count, khulf):
            out.add(p["slot"])
        else:
            out.discard(p["slot"])
    return frozenset(out)


def is_end(slot: str, count: str = "kufi") -> bool:
    return slot in ends(count)
