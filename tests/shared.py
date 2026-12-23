"""What several test modules use: the engine's one Mushaf, reading a word, a planted copy of the data, KFGQPC's words, and
work done once per process.

A result is kept only in this process's memory and only while no `mock.patch` is active: a planted twin
(which always patches) recomputes every time, so a cache can never stand in for a planted run. Nothing
is written to disk."""
from __future__ import annotations

import contextlib
import tempfile
import unicodedata
from collections.abc import Callable, Iterator
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING
from unittest import mock

if TYPE_CHECKING:
    from mushaf_model.api import Mushaf, Rule, Word

ABU_JAFAR = ("ibn_wardan", "ibn_jammaz")
YAQUB = ("ruways", "rawh")
KHALAF = ("ishaq", "idris")


# --- what the engine reads ---------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def mushaf() -> Mushaf:
    from mushaf_model.api import Mushaf
    return Mushaf()


def words(rawi: str, ref: str, stop: bool | None = None, m: Mushaf | None = None, **choice: str) -> dict[str, Word]:
    """slot → the word as the rāwī reads it in the passage, which may be a word (`2:5:3`) or a run of them (`2:5:3-2:6:1`)."""
    return {w.slot: w for w in (m or mushaf()).read(rawi, ref, choice, stop)}


def word(rawi: str, slot: str, stop: bool | None = None, m: Mushaf | None = None, **choice: str) -> Word:
    """The word read in its āyah, where a `stop` is at the āyah's end."""
    return words(rawi, slot.rpartition(":")[0], stop, m, **choice)[slot]


def stopped(rawi: str, slot: str, m: Mushaf | None = None, **choice: str) -> Word:
    """The word stopped on, wherever it stands in its āyah, read from the āyah's start."""
    ayah = slot.rpartition(":")[0]
    return words(rawi, f"{(m or mushaf()).span(rawi, ayah)[0]}-{slot}", True, m, **choice)[slot]


def word_of(rawi, slot, choice=None, stop=None):
    """The word read in its āyah under `choice` (a dict; `word` takes the choices as keywords)."""
    su, ay = slot.split(":")[:2]
    return next(w for w in mushaf().read(rawi, f"{su}:{ay}", choice=choice, stop=stop) if w.slot == slot)


def joined_word(rawi, slot, stop=False):
    """The word read in its āyah, joined to the next āyah unless `stop`."""
    su, ay = slot.split(":")[:2]
    return next(w for w in mushaf().read(rawi, f"{su}:{ay}", stop=stop) if w.slot == slot)


def chosen(w):
    """key → the wajh read, of each rule on the word."""
    return {r.cat: r.chosen for r in w.rules}


def wujuh_by_cat(w):
    """key → the wujūh, the default first, of each rule on the word."""
    return {r.cat: list(r.wujuh) for r in w.rules}


def value_at(rawi, slot, cat):
    """The wajh read for the key at the word, None where it has no such rule."""
    r = rule(word_of(rawi, slot), cat)
    return r.chosen if r is not None else None


def sorted_wujuh(rawi, slot, cat, stop=None):
    """The key's wujūh at the word, sorted; None where it has no such rule."""
    r = rule(word_of(rawi, slot, stop=stop), cat)
    return sorted(r.wujuh) if r is not None else None


def rule_wujuh(r, s, cat):
    """The rāwī's wujūh of the rule at the word, the default first ([] where the word has no such rule)."""
    w = next(w for w in mushaf().read(r, s.rsplit(":", 1)[0]) if w.slot == s)
    return next((list(x.wujuh) for x in w.rules if x.cat.startswith(cat)), [])


_WORDS: dict = {}


def cached_word(rawi, slot, choice=None, stop=False):
    """`word_of` joined to the next āyah unless `stop`, each āyah read once."""
    su, ay = slot.split(":")[:2]
    k = (rawi, f"{su}:{ay}", repr(choice), stop)
    if k not in _WORDS:
        _WORDS[k] = {w.slot: w for w in mushaf().read(rawi, f"{su}:{ay}", choice=choice, stop=stop)}
    return _WORDS[k][slot]


def assert_kfgqpc(test, rawi, *slots, choice=None):
    """Each slot as the rāwī reads it by default is KFGQPC's printed word (the vowel-aware key)."""
    for slot in slots:
        t = cached_word(rawi, slot, choice).text
        test.assertTrue(same_as_kfgqpc(t, rawi, slot), (rawi, slot, t, kfgqpc_word(rawi, slot)))


def nfc(t: str) -> str:
    """The marks in one order (a shaddah and its vowel are typed either way round)."""
    return unicodedata.normalize("NFC", t)


def word_nfc(rawi: str, slot: str, m=None, **choice) -> str:
    return nfc(word(rawi, slot, m=m, **choice).text)


def nfd(s):
    return unicodedata.normalize("NFD", s)


def nfd_text(rawi, slot, choice=None):
    """The word as read joined, its marks in canonical order (the engine writes them in the spine's order)."""
    su, ay = slot.split(":")[:2]
    return unicodedata.normalize("NFD", next(w for w in mushaf().read(rawi, f"{su}:{ay}", choice=choice, stop=False)
                                             if w.slot == slot).text)


def rules_at(rawi, slot):
    """The rules of the word read joined."""
    su, ay = slot.split(":")[:2]
    return next(w for w in mushaf().read(rawi, f"{su}:{ay}", stop=False) if w.slot == slot).rules


def rule(w: Word, key: str) -> Rule | None:
    """What the word's rule of this key read, None where none did."""
    return next((r for r in w.rules if r.cat == key), None)


def values(w: Word, key: str) -> list[str] | None:
    """What the rāwī may read for the key at the word, his default first."""
    r = rule(w, key)
    return r and list(r.wujuh)


@contextlib.contextmanager
def planted(edits: dict[str, Callable]) -> Iterator[Mushaf]:
    """The engine over this repository's data with some files changed: a test's broken input. `edits`: a file under data/ → a
    function that changes its document in place, or returns another.

        with planted({"relations/implications.yaml": lambda rows: rows.pop(0)}) as m: ...
    """
    from mushaf_core.paths import DATA
    from mushaf_model.api import Mushaf
    from mushaf_model.sources import load_yaml
    import yaml
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "data").symlink_to(DATA)
        for path, edit in edits.items():
            at = root / "data"
            for part in Path(path).parts:
                if at.is_symlink():
                    whole = at.resolve()
                    at.unlink()
                    at.mkdir()
                    for f in whole.iterdir():
                        (at / f.name).symlink_to(f)
                at /= part
            doc = load_yaml(at)
            new = edit(doc)
            at.unlink()
            at.write_text(yaml.safe_dump(doc if new is None else new, allow_unicode=True, sort_keys=False), encoding="utf-8")
        yield Mushaf(root=root)


# --- work done once ----------------------------------------------------------------------------------------------------

_active = 0


def _count_patches() -> None:
    """Count the mock patches entered and not yet left (context managers, decorators and start/stop all go
    through _patch.__enter__ / __exit__)."""
    if getattr(mock._patch, "_shared_counted", False):
        return
    enter, exit_ = mock._patch.__enter__, mock._patch.__exit__

    def __enter__(self):
        global _active
        r = enter(self)
        _active += 1
        return r

    def __exit__(self, *a):
        global _active
        _active -= 1
        return exit_(self, *a)

    mock._patch.__enter__, mock._patch.__exit__ = __enter__, __exit__
    mock._patch._shared_counted = True


_count_patches()


def patched() -> bool:
    """True while any mock patch is active in this process."""
    return _active > 0


_checks: dict = {}
_kwords: dict = {}


def kfgqpc_words(rawi: str, surah: int) -> dict[str, str]:
    """slot → KFGQPC's printed word for a rāwī it prints, aligned with his slots as checks.api aligns them (the skeleton of
    Ḥafṣ's text against KFGQPC's words; a block that does not align is left out). Data only, no engine: kept per process."""
    k = (rawi, surah)
    if k not in _kwords:
        import difflib

        from checks.kfgqpc import skel
        from checks.spine import BASMALAH, UNNUMBERED_BASMALAH, kwords
        from mushaf_model.api import hafs_text, span
        slots = [s for s in span(rawi, str(surah)) if not (surah == 1 and rawi in UNNUMBERED_BASMALAH and s in BASMALAH)]
        kw = kwords(rawi)[surah]
        out = {}
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [skel(hafs_text(s)) for s in slots], [skel(w) for w in kw],
                                                           autojunk=False).get_opcodes():
            if tag == "equal" or i2 - i1 == j2 - j1:
                out.update(zip(slots[i1:i2], kw[j1:j2]))
        _kwords[k] = out
    return _kwords[k]


def kfgqpc_word(rawi: str, slot: str) -> str | None:
    """KFGQPC's printed word at the slot for the rāwī (None: not aligned there)."""
    return kfgqpc_words(rawi, int(slot.split(":")[0])).get(slot)


def same_as_kfgqpc(text: str | None, rawi: str, slot: str) -> bool:
    """The text is KFGQPC's printed word at the slot under the vowel-aware key (checks.kfgqpc.key / keys)."""
    from checks.kfgqpc import key, keys
    k = kfgqpc_word(rawi, slot)
    return text is not None and k is not None and key(text) in keys(k)


def kfgqpc_check(rawi: str, surah: int, m):
    """checks.api.check(rawi, surah, m), computed once per (rāwī, sūrah, Mushaf) while nothing is patched.
    The Mushaf is held in the key, so its id can't be reused by another; callers must not change what
    it returns (they only read it). A patch active here (a planted run) always recomputes."""
    from checks.api import check
    if patched():
        return check(rawi, surah, m)
    k = (rawi, surah, id(m))
    if k not in _checks:
        _checks[k] = (m, check(rawi, surah, m))
    return _checks[k][1]
