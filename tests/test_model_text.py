"""The run-time model's tags and its copies of the shared helpers and loaders (mushaf_model/text.py, sources.py): the tags'
code names no rāwī and no place, and each copy equals its original in `mushaf_core`. No Arabic and no place is typed here.
"""
import re
import unittest
from functools import lru_cache
from unittest import mock

from mushaf_core.paths import SPINE

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


@lru_cache(maxsize=1)
def _spine() -> dict:
    from mushaf_core.spine import words
    return words()


class Tags(unittest.TestCase):
    def test_tags_name_no_rawi_and_no_place(self):
        """The tags' code (base.py, patterns.py, text.py) names no rāwī and no place: places are data (tags.yaml,
        lexicon.yaml's `only_at`). The old imala_excluded's place in code is caught."""
        import inspect
        from mushaf_model import base, patterns, text
        from tests.test_model_hamz import offences
        for mod in (base, patterns, text):
            self.assertEqual(offences(inspect.getsource(mod)), [], mod.__name__)
        self.assertTrue(offences('    if k == "x":\n        return word_id.startswith("24:21:")\n'))


class Copies(unittest.TestCase):
    """Each copy equals the shared base's original (and a broken copy is caught)."""

    def test_constants(self):
        from mushaf_core import ruwat, text as OT
        from mushaf_model import sources, text as T
        self.assertEqual((T.TATWEEL, T._RANK), (OT.TATWEEL, OT._RANK))
        self.assertEqual(sources.RUWAT, ruwat.RUWAT)
        self.assertEqual(len(sources.RUWAT), 20)
        # (no twin: a reversed copy differing from the original would test list reversal, not a copy)

    @spine
    def test_text_helpers(self):
        from mushaf_core import text as OT
        from mushaf_model import text as T
        from tools import book
        W = _spine()
        for w in W.values():
            self.assertEqual(T.clusters(w), OT.clusters(w))
            self.assertEqual(T.normalize(w), OT.normalize(w))
            self.assertEqual(T.fold(w), book.fold(w))
        with mock.patch.object(T, "_MARKS", re.compile("[ً-ٟ]")):   # (a narrower mark class)
            self.assertTrue(any(T.fold(w) != book.fold(w) for w in W.values()))

    @spine
    def test_loaders(self):
        from mushaf_core import spine as OS
        from mushaf_model import sources
        self.assertEqual(sources.words(), OS.words())
        self.assertEqual(len(sources.words()), 77430)
        self.assertEqual(sources.passage(), OS.passage())
        item = {"clusters": [{"cps": "U+0628 U+064E"}]}
        self.assertEqual(sources._text(item), OS._text(item))
        # A broken input: the loader reads the spine again (past its cache) with a broken normalisation; its words differ.
        with mock.patch.object(sources, "normalize", lambda w: w[::-1]):
            self.assertNotEqual(sources.words.__wrapped__(), OS.words())
        self.assertEqual(sources.words.__wrapped__(), OS.words())   # (and the loader itself, uncached, is the original)

    @spine
    def test_group_key(self):
        from mushaf_core.farsh_features import group_key
        from mushaf_model import sources
        from mushaf_model.variants import group_key as gk
        groups = [g for e in sources.farsh_texts().values() for g in e.get("groups") or [] if g.get("text")]
        self.assertTrue(any(g.get("feature") for g in groups))
        for g in groups:
            self.assertEqual(gk(g), group_key(g))
        g = next(g for g in groups if g.get("feature"))
        self.assertNotEqual(gk({**g, "feature": {**g["feature"], "at": g["feature"]["at"] + 1}}), group_key(g))


if __name__ == "__main__":
    unittest.main()
