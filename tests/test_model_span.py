"""The passage without the old engine (docs/history-usul-model.md, "Stage 0, part 2"): mushaf_model/span.py, the rāwī's slots for a
span (his added and empty slots), the context word, the stop and the stop word, and the farsh text he reads at each
farsh word (his khulf, the `farsh:` keys and their values in order), with the words the rules run on. The whole proof
is `python3 tools/model_parity.py --part passage` (every rāwī: each sūrah, each page as the render reads it, each āyah,
a sample of ranges, every non-default `farsh:` value); here a sample, and for each check a broken input it catches: an
added slot dropped, an empty slot kept, the wrong group read for a khulf, a `farsh:` key's values reversed, the stop
moved (on an āyah and on a page read on), the context word dropped, the stop word given to a rāwī outside the waqf
chapter, a broken loader. And the parity's `--passage model` gives what `--passage old` gives. No Arabic is typed here;
the places are found from the data.
"""
import dataclasses
import sys
import unittest
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from unittest import mock

from mushaf_data.paths import SPINE
from mushaf_model import records

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


@lru_cache(maxsize=1)
def _mushaf():
    from mushaf_data.api import Mushaf
    return Mushaf()


def _diff(rawi, ref, stop=None, choice=None, tamper=None):
    import model_parity as MP
    return MP.passage_diff(_mushaf(), rawi, ref, stop, choice, tamper)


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
    def test_loaders_are_the_old_engines(self):
        from mushaf_data import api, spine as OS
        from mushaf_model import sources
        self.assertTrue(sources.slot_data() == OS.slot_data())
        self.assertTrue(sources.farsh_books() == api.farsh_index("books"))
        real = sources.load_yaml

        def first_place(path):   # (a broken copy: an entry indexed at its first slot only)
            x = real(path)
            return [{**e, "place": e["place"][:1]} for e in x] if isinstance(x, list) else x
        with mock.patch.object(sources, "load_yaml", first_place):
            sources.farsh_books.cache_clear()
            try:
                self.assertTrue(sources.farsh_books() != api.farsh_index("books"))
            finally:
                sources.farsh_books.cache_clear()

    @spine
    def test_projection(self):
        from mushaf_data import spine as OS
        from mushaf_model import sources, span as S
        for r in sources.RUWAT:
            self.assertEqual(S.projection(r), OS._projection(r), r)
        self.assertNotEqual(S.projection(_added()[0]), S.projection("hafs"))


@spine
class Equal(unittest.TestCase):
    """The model's passage is the old engine's on a sample (the full run: --part passage)."""

    def test_added_and_empty_slots(self):
        r, ref = _added()
        for stop in (None, True, False):
            self.assertEqual(_diff(r, ref, stop), [], (r, ref, stop))
        from mushaf_model import span as S
        self.assertTrue(set(S.read(r, ref).slots) - set(S.read("hafs", ref).slots))
        r, ref, slot = _empty()
        for stop in (None, True, False):
            self.assertEqual(_diff(r, ref, stop), [], (r, ref, stop))
        self.assertNotIn(slot, S.read(r, ref).slots)
        self.assertIn(slot, S.read("hafs", ref).slots)

    def test_khulf_each_value(self):
        from mushaf_model import span as S
        for r, slot in _khulf():
            P = S.read(r, _ayah(slot))
            key = f"farsh:{slot}"
            self.assertIn(key, P.keys)
            self.assertEqual(P.chosen[slot], next(iter(P.keys[key])))
            self.assertEqual(_diff(r, _ayah(slot)), [], (r, slot))
            for v in list(P.keys[key])[1:]:
                self.assertEqual(_diff(r, _ayah(slot), None, {key: v}), [], (r, slot, v))
                self.assertEqual(S.read(r, _ayah(slot), None, {key: v}).chosen[slot], v)

    def test_page_read_on(self):
        r, p, ref = _read_on_page()
        self.assertEqual(_diff(r, ref, False), [], (r, p))
        from mushaf_model import span as S
        self.assertIsNone(S.read(r, ref, False).stop)

    def test_stop_word(self):
        from mushaf_model import span as S
        hisham = next(s for r, s in _khulf() if r == "hisham")
        self.assertEqual(_diff("hisham", _ayah(hisham)), [])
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
    """Each broken input is a difference."""

    def assertCaught(self, diffs, *what):
        self.assertTrue(diffs, "not caught")
        self.assertTrue({d[0] for d in diffs} & set(what), diffs)

    def test_added_slot_dropped(self):
        r, ref = _added()
        with _slot_data(lambda d: {**d, "added": [{**a, "readers": []} for a in d["added"]]}):
            self.assertCaught(_diff(r, ref), "slots")

    def test_empty_slot_kept(self):
        r, ref, _ = _empty()
        with _slot_data(lambda d: {**d, "empty": []}):
            self.assertCaught(_diff(r, ref), "slots")

    def test_wrong_group_for_a_khulf(self):
        from mushaf_model import span as S
        r, slot = _khulf()[0]
        real = S.groups
        with mock.patch.object(S, "groups", lambda *a: dict(reversed(list(real(*a).items())))):
            self.assertCaught(_diff(r, _ayah(slot)), "sub", "chosen")

    def test_farsh_values_reversed(self):
        from mushaf_model import span as S
        r, slot = _khulf()[0]
        real = S.texts
        with mock.patch.object(S, "texts", lambda *a: dict(reversed(list(real(*a).items())))):
            self.assertCaught(_diff(r, _ayah(slot)), "keys")

    def test_stop_moved(self):
        r, ref = _added()
        self.assertCaught(_diff(r, ref, None, None, lambda P: dataclasses.replace(P, stop=P.slots[-2])), "stop")
        r, p, ref = _read_on_page()
        self.assertCaught(_diff(r, ref, False, None, lambda P: dataclasses.replace(P, stop=P.slots[-1])), "stop")

    def test_context_dropped(self):
        r, ref = _added()
        self.assertCaught(_diff(r, ref, False, None, lambda P: dataclasses.replace(P, context=None)), "passage")

    def test_stop_word_outside_the_waqf_chapter(self):
        from mushaf_model import span as S
        hisham = next(s for r, s in _khulf() if r == "hisham")
        with mock.patch.object(S, "_waqf_rawi", lambda: frozenset(["warsh"])):
            self.assertCaught(_diff("warsh", _ayah(hisham)), "stop_word")


@spine
class Modes(unittest.TestCase):
    """tools/model_parity.py's `--passage model` gives what `--passage old` gives (compare, key_sites, rawi_word)."""

    def _both(self, f):
        import model_parity as MP
        out = {}
        for mode in ("old", "model"):
            with mock.patch.dict("os.environ", {MP.PASSAGE_ENV: mode}):
                self.assertEqual(MP.passage_source(), mode)
                out[mode] = f(MP)
        return out

    def test_compare(self):
        r, slot = next(x for x in _khulf() if x[0] == "hisham")
        key = f"farsh:{slot}"
        for rawi, ref, choice in ((*_added(), None), (_empty()[0], _empty()[1], None), (r, _ayah(slot), None),
                                  (r, _ayah(slot), {key: list(_mushaf().farsh_texts(r, slot))[1]})):
            got = self._both(lambda MP: MP.compare(_mushaf(), rawi, ref, choice))
            self.assertEqual(got["model"], got["old"], (rawi, ref, choice))
            self.assertTrue(got["old"])

    def test_key_sites_and_rawi_word(self):
        r, slot = next(x for x in _khulf() if x[0] == "warsh")
        got = self._both(lambda MP: (MP.key_sites(_mushaf(), r, _ayah(slot)), MP.rawi_word(_mushaf(), r, slot)))
        self.assertEqual(got["model"], got["old"])

    def test_a_broken_passage_is_seen(self):
        """Under `--passage model` the comparison reads the model's passage: a group reversed there changes it."""
        import model_parity as MP
        from mushaf_model import span as S
        r, slot = next(x for x in _khulf() if x[0] == "hisham")
        real = S.groups
        with mock.patch.dict("os.environ", {MP.PASSAGE_ENV: "model"}), \
                mock.patch.object(S, "groups", lambda *a: dict(reversed(list(real(*a).items())))):
            broken = MP.compare(_mushaf(), r, _ayah(slot))
        with mock.patch.dict("os.environ", {MP.PASSAGE_ENV: "model"}):
            self.assertNotEqual(broken, MP.compare(_mushaf(), r, _ayah(slot)))


if __name__ == "__main__":
    unittest.main()
