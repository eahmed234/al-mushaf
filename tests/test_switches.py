"""The span index against the projection scan (mushaf_model.api.span), and the result cache (mushaf_data.cache) against a
changed input."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mushaf_data import cache
from mushaf_data.spine import _projection, wid
from mushaf_model import api


class Span(unittest.TestCase):
    def test_span_is_the_projection_scan(self):
        def scan(rawi, ref):
            (s1, a1), (s2, a2) = api.parse_ref(ref)
            return tuple(s for s in _projection(rawi) if not ((wid(s.rstrip("abcdefgh"))[:2] < (s1, a1)) or
                         wid(s.rstrip("abcdefgh"))[0] > s2 or (wid(s.rstrip("abcdefgh"))[0] == s2 and a2 is not None and
                                                                wid(s.rstrip("abcdefgh"))[1] > a2)))
        for rawi in ("hafs", "bazzi", "warsh", "khallad"):
            for ref in ("1", "2", "114", "2:255", "2:1-20", "1:1-2:20", "9:100", "9:129", "3:0", "2:286-300", "113:5-114:3"):
                self.assertEqual(tuple(api.span(rawi, ref)), scan(rawi, ref), (rawi, ref))


class Cache(unittest.TestCase):
    def test_a_changed_input_is_a_miss(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "data" / "usul").mkdir(parents=True)
            (root / "mushaf_data").mkdir()
            f = root / "data" / "usul" / "x.yaml"
            f.write_text("a: 1\n")
            (root / "mushaf_data" / "e.py").write_text("x = 1\n")
            k1 = cache.inputs_key.__wrapped__(root)
            f.write_text("a: 2\n")
            k2 = cache.inputs_key.__wrapped__(root)
            (root / "mushaf_data" / "e.py").write_text("x = 2\n")
            k3 = cache.inputs_key.__wrapped__(root)
            (root / "data" / "new.yaml").write_text("")
            k4 = cache.inputs_key.__wrapped__(root)
            self.assertEqual(len({k1, k2, k3, k4}), 4)
            f.write_text("a: 1\n")
            (root / "mushaf_data" / "e.py").write_text("x = 1\n")
            (root / "data" / "new.yaml").unlink()
            self.assertEqual(cache.inputs_key.__wrapped__(root), k1)  # by content, not by time

    def test_get_stores_and_no_cache_computes(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(cache, "CACHE", Path(d)), \
                mock.patch.dict(os.environ, {}, clear=False):
            calls = []
            f = lambda: calls.append(1) or {"x": [1, 2]}  # noqa: E731
            old = cache._on
            try:
                cache._on = True
                self.assertEqual(cache.get("t", ("a", 1), f), {"x": [1, 2]})
                self.assertEqual(cache.get("t", ("a", 1), f), {"x": [1, 2]})
                self.assertEqual(len(calls), 1)
                with mock.patch.object(cache, "inputs_key", lambda root=None: "other"):
                    cache.get("t", ("a", 1), f)  # another state of the inputs: computed again
                self.assertEqual(len(calls), 2)
                cache._on = False
                cache.get("t", ("a", 1), f)
                self.assertEqual(len(calls), 3)
            finally:
                cache._on = old


if __name__ == "__main__":
    unittest.main()
