"""Work several tests in one process compute alike, computed once per process (tools/test.py, build/fast_tests.md).

A result is kept only in this process's memory and only while no `mock.patch` is active: a planted twin
(which always patches) recomputes every time, so a cache can never stand in for a planted run. Nothing
is written to disk.
"""
from __future__ import annotations

from unittest import mock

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
# Results the runner (tools/test.py) computed in parallel before it forked this process, kept in memory only: (rāwī, sūrah) →
# checks.api.check's result for a default `Mushaf()`. Empty when the module runs alone (`python3 -m unittest`): the check is then
# computed here, as before. Never read while a mock.patch is active.
_pre: dict = {}
_asked: set = set()   # the (rāwī, sūrah) keys asked of kfgqpc_check since the runner last took them (it records them per test)
_secs: dict = {}      # (rāwī, sūrah) → seconds this process spent computing it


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


def plain(m) -> bool:
    """`m` is a default `mushaf_model.api.Mushaf()`: its readings are a function of the data alone (the state a check could differ by
    is its edition, options and farsh source), so another process's result for a default Mushaf is this one's."""
    from mushaf_model.api import EDITIONS, FARSH_SOURCES
    return (type(m).__module__ == "mushaf_model.api" and type(m).__name__ == "Mushaf"
            and (m.edition, tuple(m.options), m.source) == (EDITIONS[0], (), FARSH_SOURCES[0]))


def compute_check(rawi: str, surah: int) -> dict:
    """checks.api.check of a default Mushaf: what the runner's first phase computes for a key (and what kfgqpc_check falls back to)."""
    import time

    from checks.api import check
    from mushaf_model.api import Mushaf
    t = time.time()
    r = check(rawi, surah, Mushaf())
    _secs[(rawi, surah)] = time.time() - t
    return r


def preload(key: tuple, result: dict) -> None:
    """The runner hands a result it computed (in a forked child, with no patch active) to the processes it forks next."""
    _pre[key] = result


def take_asked() -> list[list]:
    """The (rāwī, sūrah) keys kfgqpc_check was asked for since the last call (the runner records them per test)."""
    out = sorted(_asked)
    _asked.clear()
    return [list(k) for k in out]


def kfgqpc_check(rawi: str, surah: int, m):
    """checks.api.check(rawi, surah, m), computed once per (rāwī, sūrah, Mushaf) while nothing is patched.
    The Mushaf is held in the key, so its id can't be reused by another; callers must not change what
    it returns (they only read it). For a default Mushaf the runner may have computed it already, in another process
    (`_pre`); a patch active here (a planted run) always recomputes."""
    from checks.api import check
    if patched():
        return check(rawi, surah, m)
    if plain(m):
        _asked.add((rawi, surah))
        if (rawi, surah) in _pre:
            return _pre[(rawi, surah)]
    k = (rawi, surah, id(m))
    if k not in _checks:
        import time
        t = time.time()
        _checks[k] = (m, check(rawi, surah, m))
        _secs[(rawi, surah)] = time.time() - t
    return _checks[k][1]
