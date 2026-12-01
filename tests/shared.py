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


def kfgqpc_check(rawi: str, surah: int, m):
    """checks.api.check(rawi, surah, m), computed once per (rāwī, sūrah, Mushaf) while nothing is patched.
    The Mushaf is held in the key, so its id can't be reused by another; callers must not change what
    it returns (they only read it)."""
    from checks.api import check
    if patched():
        return check(rawi, surah, m)
    k = (rawi, surah, id(m))
    if k not in _checks:
        _checks[k] = (m, check(rawi, surah, m))
    return _checks[k][1]
