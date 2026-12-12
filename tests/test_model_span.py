"""The passage of the model (docs/history-usul-model.md, "Stage 0, part 2"): mushaf_model/span.py, the rāwī's slots for a
span (his added and empty slots), the stop and the stop word, and the farsh text he reads at each farsh word (his khulf, the
`farsh:` keys and their values in order). A sample, and for each check a broken input it catches: an added slot dropped, an
empty slot kept, the wrong group read for a khulf, a `farsh:` key's values reversed, the stop word given to a rāwī outside
the waqf chapter, a broken loader. No Arabic is typed here; the places are found from the data.
"""
import unittest
from contextlib import contextmanager
from functools import lru_cache
from unittest import mock

from mushaf_core.paths import SPINE
from mushaf_model import records

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


@lru_cache(maxsize=1)
def _mushaf():
    from mushaf_model.api import Mushaf
    return Mushaf()


def _clear():
    from mushaf_model import span as S
    for f in (S.all_slots, S.projection, S._keyed, S.span, S._added_text, S._waqf_rawi):
        f.cache_clear()
    records.clear_memo()   # (run_records' memo of the spans read)


@contextmanager
def _slot_data(change):
    """data/spine/slots.yaml as the model reads it, changed by `change(dict) -> dict` (the span's caches cleared)."""
    from mushaf_model import sources
    real = sources.slot_data()
    with mock.patch.object(sources, "slot_data", lambda: change(dict(real))):
        _clear()
        try:
            yield
        finally:
            _clear()
    _clear()


@lru_cache(maxsize=1)
def _added() -> tuple:
    """(rāwī, ref) of the first added slot: one of its readers, its āyah."""
    from mushaf_model import sources
    a = sources.slot_data()["added"][0]
    return a["readers"][0], ":".join(a["after"].split(":")[:2])


@lru_cache(maxsize=1)
def _empty() -> tuple:
    from mushaf_model import sources
    e = sources.slot_data()["empty"][0]
    return e["readers"][0], ":".join(e["slot"].split(":")[:2]), e["slot"]


@lru_cache(maxsize=1)
def _khulf() -> list:
    """(rāwī, slot) for each rāwī's first farsh word with more than one group (a `farsh:` key)."""
    from mushaf_model import sources, span as S
    out, seen = [], set()
    for s in sources.words():
        for r in sources.RUWAT:
            if r not in seen and not S.options(r, s)[1] and len(S.texts(r, s)) > 1:
                seen.add(r)
                out.append((r, s))
    return out


def _ayah(slot):
    return ":".join(slot.split(":")[:2])


@lru_cache(maxsize=1)
def _read_on_page() -> tuple:
    """(rāwī, page, ref) of a page the render reads with no stop at its end (a verse of his runs over it)."""
    from mushaf_model import sources
    from render import page as P
    for r in sources.RUWAT:
        for p in range(1, 605):
            ref, stop = P.page_span(r, P.page_lines(p))
            if stop is False:
                return r, p, ref
    raise AssertionError("no page is read on")


class Loaders(unittest.TestCase):
    @spine
    def test_loaders_are_the_bases(self):
        """The model's slot data and projection are the shared base's (mushaf_core.spine) own."""
        from mushaf_core import spine as OS
        from mushaf_model import sources, span as S
        self.assertTrue(sources.slot_data() == OS.slot_data())
        for r in sources.RUWAT:
            self.assertEqual(S.projection(r), OS._projection(r), r)
        self.assertNotEqual(S.projection(_added()[0]), S.projection("hafs"))
        # a broken loader: the slot data without its added slots
        with _slot_data(lambda d: {**d, "added": []}):
            self.assertNotEqual(S.projection(_added()[0]), OS._projection(_added()[0]))

    @spine
    def test_farsh_books_indexed_at_every_place(self):
        from mushaf_model import sources
        real = sources.load_yaml
        books = sources.farsh_books()
        self.assertTrue(books)

        def first_place(path):   # (a broken copy: an entry indexed at its first slot only)
            x = real(path)
            return [{**e, "place": e["place"][:1]} for e in x] if isinstance(x, list) else x
        with mock.patch.object(sources, "load_yaml", first_place):
            sources.farsh_books.cache_clear()
            try:
                self.assertTrue(sources.farsh_books() != books)
            finally:
                sources.farsh_books.cache_clear()


@spine
class Equal(unittest.TestCase):
    """The span's facts on a sample, from the data."""

    def test_added_and_empty_slots(self):
        from mushaf_model import span as S
        r, ref = _added()
        for stop in (None, True, False):
            self.assertTrue(set(S.read(r, ref, stop).slots) - set(S.read("hafs", ref, stop).slots), (r, ref, stop))
        r, ref, slot = _empty()
        for stop in (None, True, False):
            self.assertNotIn(slot, S.read(r, ref, stop).slots)
            self.assertIn(slot, S.read("hafs", ref, stop).slots)

    def test_khulf_each_value(self):
        from mushaf_model import span as S
        for r, slot in _khulf():
            P = S.read(r, _ayah(slot))
            key = f"farsh:{slot}"
            self.assertIn(key, P.keys)
            self.assertEqual(P.chosen[slot], next(iter(P.keys[key])))
            for v in list(P.keys[key])[1:]:
                self.assertEqual(S.read(r, _ayah(slot), None, {key: v}).chosen[slot], v)

    def test_page_read_on(self):
        r, p, ref = _read_on_page()
        from mushaf_model import span as S
        self.assertIsNone(S.read(r, ref, False).stop)
        self.assertIsNotNone(S.read(r, ref, True).stop)

    def test_stop_word(self):
        from mushaf_model import span as S
        hisham = next(s for r, s in _khulf() if r == "hisham")
        P = S.read("hisham", _ayah(hisham))
        self.assertEqual(P.stop_word, P.stop)
        self.assertIsNone(S.read("warsh", _ayah(hisham)).stop_word)

    def test_bad_farsh_choice(self):
        from mushaf_model import span as S
        r, slot = _khulf()[0]
        with self.assertRaises(ValueError):
            _mushaf().prepare(r, _ayah(slot), choice={f"farsh:{slot}": "no such text"})
        with self.assertRaises(ValueError):
            S.read(r, _ayah(slot), None, {f"farsh:{slot}": "no such text"})
        with self.assertRaises(ValueError):
            S.read("no such rāwī", "1")


@spine
class Broken(unittest.TestCase):
    """Each broken input changes what the span gives."""

    def test_added_slot_dropped(self):
        from mushaf_model import span as S
        r, ref = _added()
        real = S.read(r, ref).slots
        with _slot_data(lambda d: {**d, "added": [{**a, "readers": []} for a in d["added"]]}):
            self.assertNotEqual(S.read(r, ref).slots, real)

    def test_empty_slot_kept(self):
        from mushaf_model import span as S
        r, ref, slot = _empty()
        self.assertNotIn(slot, S.read(r, ref).slots)
        with _slot_data(lambda d: {**d, "empty": []}):
            self.assertIn(slot, S.read(r, ref).slots)

    def test_wrong_group_for_a_khulf(self):
        from mushaf_model import span as S
        r, slot = _khulf()[0]
        real = S.groups
        good = S.read(r, _ayah(slot))
        _clear()
        with mock.patch.object(S, "groups", lambda *a: dict(reversed(list(real(*a).items())))):
            bad = S.read(r, _ayah(slot))
        _clear()
        self.assertNotEqual((bad.chosen, bad.keys), (good.chosen, good.keys))

    def test_farsh_values_reversed(self):
        from mushaf_model import span as S
        r, slot = _khulf()[0]
        real = S.texts
        good = S.read(r, _ayah(slot))
        _clear()
        with mock.patch.object(S, "texts", lambda *a: dict(reversed(list(real(*a).items())))):
            bad = S.read(r, _ayah(slot))
        _clear()
        self.assertNotEqual([list(v) for v in bad.keys.values()], [list(v) for v in good.keys.values()])

    def test_stop_word_outside_the_waqf_chapter(self):
        from mushaf_model import span as S
        hisham = next(s for r, s in _khulf() if r == "hisham")
        self.assertIsNotNone(S.read("hisham", _ayah(hisham)).stop_word)
        _clear()
        with mock.patch.object(S, "_waqf_rawi", lambda: frozenset(["warsh"])):
            self.assertIsNone(S.read("hisham", _ayah(hisham)).stop_word)
        _clear()


if __name__ == "__main__":
    unittest.main()
