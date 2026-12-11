"""The three madd keys that change no text (docs/history-usul-model.md, "Stage 0, part 1"): madd_arid (at a stop), lin_hamz and
madd_lazim_haraka, found by the new model's rules (mushaf_model/rules.py MADD_KEY_RULES, the tags `arid` and `lin` of
base.py from patterns.py) and valued by the statements. The whole proof is `python3 tools/model_parity.py --part sites`
(and `--part relations`, which judges Warsh's rows over these keys from the model's sites); here a sample of each, and
for each check a broken input it catches: a pattern broken (the tags against the old detectors), a rule that ignores the
stop, a rule dropped, a value list reordered (the sites against the old engine's occurrences), a site dropped from the
model (the relation's verdicts). No Arabic and no place is typed here.
"""
import sys
import unittest
from collections import Counter
from functools import lru_cache
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
PACKS = ROOT / "build" / "pack" / "madinah15" / "index.json"
packs = unittest.skipUnless(PACKS.exists(), "build/pack not built: python3 -m render.pack build")
KEYS = ("madd_arid", "lin_hamz", "madd_lazim_haraka")


@lru_cache(maxsize=1)
def _mushaf():
    from mushaf_data.api import Mushaf
    return Mushaf()


def _tag_differences(slots, make=None) -> list:
    """(slot, tag) where the base word's tag and the old detector on the word alone (the word as the stop) disagree."""
    from mushaf_data.spine import words
    from mushaf_data.usul import detect
    from mushaf_model import base as B
    W = words()
    out = []
    for s in slots:
        w = (make or B.make)(s, W[s])
        tags = set().union(*(x.tags for x in w)) if w else set()
        cats = {o.cat for o in detect([(s, W[s])], stop=s)}
        out += [(s, t) for t, c in (("arid", "madd_arid"), ("lin", "lin_hamz")) if (t in tags) != (c in cats)]
    return out


def _slots(*suras):
    from mushaf_data.spine import words
    return [s for s in words() if int(s.split(":")[0]) in suras]


def _sites(rawi, suras, **kw):
    """`_rawi_sites` for the sūrahs, with broken rules or parameters passed to every key_sites call."""
    import model_parity as MP
    if not kw:
        return MP._rawi_sites((rawi, list(suras)))[1]
    real = MP.key_sites
    with mock.patch.object(MP, "key_sites", lambda *a, **k: real(*a, **{**k, **kw})):
        return MP._rawi_sites((rawi, list(suras)))[1]


class Tags(unittest.TestCase):
    """The tags equal the old detectors on every word of a few sūrahs (and every spine word in the full part)."""

    def test_sample(self):
        slots = _slots(1, 2, 7, 29)
        self.assertEqual(_tag_differences(slots), [])

    def test_every_farsh_text(self):
        import model_parity as MP
        r = MP.sites_words([])   # (no spine sūrah: the farsh texts of the sūrah-less places only, quickly)
        self.assertEqual(r["bad"], [])

    def test_a_pattern_broken_is_caught(self):
        from mushaf_model import patterns
        slots = _slots(1, 2)
        real_arid, real_lin = patterns.madd_arid, patterns.lin_hamz

        def no_dagger(cls):   # the dagger alif's branch dropped
            k = real_arid(cls)
            return None if k is not None and chr(0x670) in cls[k] else k

        def no_ya(cls):       # a līn yāʾ not read
            k = real_lin(cls)
            return None if k is not None and cls[k][0] == chr(0x64A) else k
        with mock.patch.object(patterns, "madd_arid", no_dagger):
            self.assertIn("arid", {t for _, t in _tag_differences(slots)})
        with mock.patch.object(patterns, "lin_hamz", no_ya):
            self.assertIn("lin", {t for _, t in _tag_differences(slots)})


class Sites(unittest.TestCase):
    """Each sūrah read whole and each āyah read alone with a stop: the same (slot, choice key) and values in order."""

    def test_warsh(self):
        r = _sites("warsh", (1, 3))
        self.assertEqual(r["bad"], [])
        for k in KEYS:
            self.assertGreater(r["sura"]["key:" + k], 0, k)
        self.assertGreater(r["ayah"]["key:madd_arid"], r["sura"]["key:madd_arid"])

    def test_a_listed_place_and_a_khulf(self):
        """Warsh's listed līn (its own key, two values) and Abū Jaʿfar's openings (one value: the old engine's case)."""
        import model_parity as MP
        old, new, skip = MP.key_sites(_mushaf(), "warsh", "7:20")
        self.assertEqual(new, old)
        self.assertTrue(any("@" in k for _, k in new))
        old, new, _ = MP.key_sites(_mushaf(), "ibn_wardan", "29:1-2")
        self.assertEqual(new, old)
        self.assertIn("madd_lazim_haraka", {k for _, k in new})

    def test_lazim_haraka_not_at_a_stop(self):
        import model_parity as MP
        old, new, _ = MP.key_sites(_mushaf(), "hafs", "3:1", True)
        self.assertEqual(new, old)
        self.assertNotIn("madd_lazim_haraka", {k for _, k in new})

    def test_a_rule_that_ignores_the_stop(self):
        from mushaf_model import rules as RU

        def arid_anywhere(ctx):
            return [RU.Site("madd_arid", j) for j, s in enumerate(ctx.word) if "arid" in s.tags][:1]

        def haraka_at_a_stop(ctx):
            w, n = ctx.word, ctx.nxt
            if not w or n is None or not all("fawatih" in s.tags for s in w):
                return []
            return [RU.Site("madd_lazim_haraka", len(w) - 1)] if (n.wasl or n.hamzah is not None) else []
        broken = tuple(RU.Rule(r.name, r.stratum, {"madd_arid": arid_anywhere, "lazim_haraka": haraka_at_a_stop}.get(
            r.name, r.find), r.act) for r in RU.RULES)
        bad = _sites("hafs", (3,), rules=broken)["bad"]
        self.assertIn("madd_arid", {x[2] for x in bad if x[3] == "new only"})
        self.assertIn("madd_lazim_haraka", {x[2] for x in bad if x[3] == "new only"})

    def test_a_rule_dropped(self):
        from mushaf_model import rules as RU
        broken = tuple(r for r in RU.RULES if r.name != "lin_hamz")
        bad = _sites("warsh", (1, 2), rules=broken)["bad"]
        self.assertTrue(bad)
        self.assertEqual({x[3] for x in bad}, {"old only"})

    def test_values_reordered(self):
        from mushaf_model.statements import Answer

        def tamper(p):
            real = p.answer

            def answer(key, i):
                a = real(key, i)
                return Answer(list(reversed(a.values)), a.key, a.base, a.statement) if key == "madd_arid" else a
            p.answer = answer
            return p
        bad = _sites("qalun", (1,), tamper=tamper)["bad"]
        self.assertTrue(bad)
        self.assertEqual({x[2] for x in bad}, {"madd_arid"})


@packs
class Relation(unittest.TestCase):
    """Warsh's rows over these keys judged from the model's sites (the relation part's `_from_model`), on the sample
    pages of tests/test_model_relations.py: the old engine's verdicts, and the pack's keys and values."""

    def test_warsh(self):
        from tests.test_model_relations import _prove
        r = _prove("warsh")
        self.assertEqual(r["enum"]["differ"], 0, r["bad"][:3])
        n, bad = r["model"]
        self.assertGreater(n, 0)
        self.assertEqual(bad, [])
        self.assertGreater(Counter(k.split(":")[1] for k in r["refusals"])["warsh_badal_lin"], 0)

    def test_not_for_a_rawi_with_no_row_over_them(self):
        from tests.test_model_relations import _prove
        self.assertIsNone(_prove("qalun")["model"])

    def test_a_site_dropped_from_the_model(self):
        """The model without its lin_hamz sites: the pack's keys differ, and the rows over lin_hamz no longer bind."""
        import model_parity as MP
        from tests.test_model_relations import _prove
        real = MP.key_sites

        def no_lin(*a, **k):
            old, new, skip = real(*a, **k)
            return old, {x: v for x, v in new.items() if not x[1].startswith("lin_hamz")}, skip
        with mock.patch.object(MP, "key_sites", no_lin):
            r = _prove("warsh")
        self.assertTrue(r["model"][1])
        self.assertGreater(r["enum"]["differ"], 0)


if __name__ == "__main__":
    unittest.main()
