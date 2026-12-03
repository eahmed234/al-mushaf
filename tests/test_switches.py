"""The fast paths of the verification cycle (2026-12-03) against the slow ones they replace: a switched choice
(mushaf_data.switches, Mushaf.switches) against reading the span again, the span index against the projection scan, and the
result cache (mushaf_data.cache) against a changed input. tools/golden.py checks the same over every sūrah and rāwī."""
import itertools
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mushaf_data import api, cache, switches, usul
from mushaf_data.spine import _projection, wid

from .needs import sources

CASES = [("qalun", "1"), ("warsh", "12:1-40"), ("khallad", "18:1-30"), ("susi", "11:1-50"), ("ibn_wardan", "36"),
         ("hisham", "97"), ("shuba", "98"), ("bazzi", "2:1-60"), ("abul_harith", "6:150-165")]


def _choices(ch: dict) -> list[dict]:
    one = [{c: w} for c, ws in ch.items() for w in list(ws)[1:]]
    two = [{a: wa, b: wb} for a, b in itertools.combinations(list(ch), 2) for wa in list(ch[a])[1:2] for wb in list(ch[b])[1:2]]
    return one + two[:12]


@sources
class Switches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_same_as_reading_again(self):
        """Every single switch and some pairs: the slots whose text differs from the default, or the same refusal."""
        n = 0
        for rawi, ref in CASES:
            for stop in (False, None):
                base = {w.slot: w.text for w in self.m.read(rawi, ref, stop=stop)}
                sw = self.m.switches(rawi, ref, stop=stop)
                self.assertEqual(sw.default, base)
                for c in _choices(self.m.choices(rawi, ref, stop=stop)):
                    try:
                        want = {w.slot: w.text for w in self.m.read(rawi, ref, choice=c, stop=stop) if w.text != base[w.slot]}
                    except ValueError as e:
                        with self.assertRaises(ValueError) as got:
                            sw(c)
                        self.assertEqual(str(got.exception), str(e))
                        continue
                    self.assertEqual(sw(c), want, (rawi, ref, stop, c))
                    n += 1
        self.assertGreater(n, 20)  # (the refusals are compared too; tools/golden.py takes every switch)

    def test_trace_is_apply(self):
        """The recorded walk gives apply's own text, and a switch of every key at once reruns everything right."""
        m = self.m
        for rawi, ref in CASES[:5]:
            sl, ws, st, sub, _, occs, avail = m._prepare(rawi, ref, False, {})
            ch = m._resolve(rawi, {}, occs, avail)
            tr = switches.trace(ws, occs, ch)
            self.assertTrue(tr.ok)
            self.assertEqual(tr.text(), usul.apply(ws, occs, ch))
            other = {k: list(v)[-1] for k, v in avail.items()}
            full = usul.apply(ws, occs, other)
            self.assertEqual({s: t for s, t in full.items() if t != tr.text()[s]}, switches.switched(tr, other))


class Span(unittest.TestCase):
    def test_span_is_the_projection_scan(self):
        def scan(rawi, ref):
            (s1, a1), (s2, a2) = api.parse_ref(ref)
            return tuple(s for s in _projection(rawi) if not ((wid(s.rstrip("abcdefgh"))[:2] < (s1, a1)) or
                         wid(s.rstrip("abcdefgh"))[0] > s2 or (wid(s.rstrip("abcdefgh"))[0] == s2 and a2 is not None and
                                                                wid(s.rstrip("abcdefgh"))[1] > a2)))
        for rawi in ("hafs", "bazzi", "warsh", "hamzah_khalaf" if "hamzah_khalaf" in api.RUWAT else "khallad"):
            for ref in ("1", "2", "114", "2:255", "2:1-20", "1:1-2:20", "9:100", "9:129", "3:0", "2:286-300", "113:5-114:3"):
                self.assertEqual(api._span(rawi, ref), scan(rawi, ref), (rawi, ref))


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
