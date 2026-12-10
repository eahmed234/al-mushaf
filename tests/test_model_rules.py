"""The new model's base words, rules and the spike's adapter (mushaf_model/base.py, rules.py, adapter.py;
docs/usul-model.md §5.1, §5.3, §8 step 1).

The full proof is `python3 tools/model_parity.py` (the spine, twenty ruwāt over 114 sūrahs, the non-default wujūh);
here the whole spine for Ḥafṣ, a sample of readings, and for each rule a broken parameter or a broken input that the
parity check catches. No Arabic is typed here: words come from the spine or from `Mushaf.read`, values from the old
tables through the adapter.
"""
import re
import unittest
from functools import lru_cache
from unittest import mock

from mushaf_data.paths import SPINE
from mushaf_model import base as B
from mushaf_model import records
from mushaf_model.rules import RULES, Passage, madd_letter, run
from tools import model_parity as P

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


@lru_cache(maxsize=None)
def _mushaf():
    from mushaf_data.api import Mushaf
    return Mushaf()


def _words():
    from mushaf_data.spine import words
    return words()


def tamper(keys, value=None, flip=None):
    """A params wrapper that gives `value` (or flip[v]) for the given keys: a broken parameter."""
    def wrap(params):
        def p(key, i):
            v = params(key, i)
            if key in keys:
                return flip.get(v, v) if flip else value
            return v
        return p
    return wrap


def one_test_per_case(cases: str, name: str, label):
    """A class decorator: for each entry of the class's list `cases`, a test method `name` + "__" + label(case) that
    calls the class's `_<name>(*case)`. One test per case rather than one test looping over subTests, so that
    tools/test.py can spread them over its processes and a failure names its case (build/fast_tests.md, 2026-12-08)."""
    def add(cls):
        check = getattr(cls, f"_{name}")
        for case in getattr(cls, cases):
            method = f"{name}__{label(case)}"
            if hasattr(cls, method):
                raise ValueError(f"two cases named {method}")

            def test(self, case=case):
                check(self, *case)
            test.__name__, test.__qualname__, test.__doc__ = method, f"{cls.__qualname__}.{method}", check.__doc__
            setattr(cls, method, test)
        return cls
    return add


def _imports_adapter(src: str) -> bool:
    return bool(re.search(r"^\s*(from\s+mushaf_model\.adapter\s+import|from\s+mushaf_model\s+import\s+.*\badapter\b|"
                          r"import\s+mushaf_model\.adapter)", src, re.M))


def statuses(rawi, ref, choice=None, t=None):
    out = P.compare(_mushaf(), rawi, ref, choice, tamper=t)
    return {s: (st, old, new) for s, st, _, old, new in out}


@spine
class BaseWords(unittest.TestCase):
    def test_no_mark_of_the_three_families_left(self):
        """No madd sign but on a hamzah (أٓ), no ṣilah letter after a word-final hāʾ, every yāʾ al-iḍāfah neutral."""
        for slot in _words():
            w = B.base(slot)
            for s in w:
                self.assertFalse(s.madd and s.hamzah is None, slot)
                if "ya_idafa" in s.tags:
                    self.assertEqual((s.vowel, s.sukun, s.madd), (None, False, False), slot)
            if len(w) >= 2 and w[-2].rasm == "ه":
                self.assertNotIn(w[-1].small, ("waw", "ya"), slot)

    def test_tags_and_their_sources(self):
        """Every tag is documented; every listed yāʾ al-iḍāfah place whose yāʾ is not doubled carries the tag."""
        counts = B.tag_counts()
        self.assertEqual(set(counts), set(B.TAGS))
        self.assertTrue(all(v for k, v in counts.items() if k not in B.FARSH_ONLY), counts)
        from mushaf_model.variants import variants   # (a farsh-only tag: none in the spine, some farsh text has it)
        for t in B.FARSH_ONLY:
            self.assertEqual(counts[t], 0, t)
            self.assertTrue(any(t in x.tags for vs in variants().values() for v in vs for x in v.word), t)
        missing = [s for s in B._ya_places() if not any("ya_idafa" in x.tags for x in B.base(s))
                   and not any(x.shadda and x.rasm == "ي" for x in B.base(s))]
        self.assertEqual(missing, [])

    def test_the_base_is_a_copy(self):
        w = B.base("1:1:1")
        w.clear()
        self.assertTrue(B.base("1:1:1"))


@spine
@one_test_per_case("MADD", "test_broken_madd", lambda case: "_".join(sorted(case[0])))
class Hafs(unittest.TestCase):
    """Base words + Ḥafṣ's values + the writer give the spine back; a broken value of each drawn rule does not."""

    MADD = [({"muttasil"},), ({"munfasil"},), ({"madd_lazim"},), ({"madd_lazim_harfi"},)]   # (keys given qaṣr,)

    def test_the_whole_spine(self):
        r = P.part_hafs(list(range(1, 115)))
        self.assertEqual(r["bad"], [])
        self.assertEqual(r["errors"], [])

    def _broken(self, t, suras=(1, 2, 3)):
        return P.part_hafs(list(suras), tamper=t)["bad"]

    def test_broken_yaa(self):
        self.assertTrue(self._broken(tamper({k for k in P.FAMILY_CATS if k.startswith("ya_idafa")},
                                            flip={"opened": "sukun", "sukun": "opened"})))

    def test_broken_silah_ha(self):
        self.assertTrue(self._broken(tamper({"silah_ha_mutaharrik"}, "none")))

    def test_broken_silah_listed(self):
        bad = self._broken(tamper({"silah_ha_listed"}, "sukun"))
        self.assertTrue(bad)
        self.assertTrue(all(s in B._silah_places() for s, *_ in bad))

    def test_broken_silah_mim(self):
        self.assertTrue(self._broken(tamper({"silah_mim", "silah_mim_hamza"}, "silah")))

    def _test_broken_madd(self, keys):
        self.assertTrue(self._broken(tamper(keys, "qasr")))

    def test_broken_input_a_lost_tag(self):
        """A broken input: the base words without the tag `pronoun_ha` (no ṣilah rule can find its hāʾ)."""
        real = B.base

        def lost(slot):
            w = real(slot)
            return w.but([s.but(tags=s.tags - {"pronoun_ha"}) for s in w])
        with mock.patch.object(B, "base", lost), records.fresh():
            self.assertTrue(self._broken(None, suras=(2,)))


@spine
class Readings(unittest.TestCase):
    """The new pipeline against Mushaf.read() for other ruwāt, default and non-default values."""

    def assertParity(self, rawi, ref, choice=None):
        st = statuses(rawi, ref, choice)
        bad = {s: v for s, v in st.items() if v[0] == "differ"}
        self.assertEqual(bad, {}, (rawi, ref, choice))
        self.assertTrue(any(v[0] == "equal" for v in st.values()))
        return st

    def test_default_sample(self):
        for rawi in ("qalun", "warsh", "bazzi", "duri_abuamr", "hisham", "shuba", "khalaf_an_hamzah", "ibn_jammaz"):
            for ref in ("1", "2:1-30"):
                self.assertParity(rawi, ref)

    def test_non_default(self):
        self.assertParity("qalun", "2:1-30", {"munfasil": "tawassut", "silah_mim": "silah", "silah_mim_hamza": "silah"})
        self.assertParity("warsh", "2:1-10", {"badal": "tul", "madd_arid": "ishba"})

    def test_boundary_only(self):
        """The old engine drops the pause sign of a ṣilah mīm (silah_mim's transform rewrites the cluster); the writer
        keeps it at the word's end. The letters agree."""
        st = statuses("bazzi", "2:7")
        self.assertIn("boundary", {v[0] for v in st.values()})

    def test_broken_parameters_against_the_old_engine(self):
        cases = [("bazzi", "2:7", tamper({"silah_mim", "silah_mim_hamza"}, "sukun")),
                 ("bazzi", "2:2", tamper({"silah_ha"}, "none")),
                 ("bazzi", "2:4", tamper({"munfasil"}, "tawassut")),
                 ("qalun", "2:30", tamper({k for k in P.FAMILY_CATS if k.startswith("ya_idafa")}, flip={"opened": "sukun"}))]
        for rawi, ref, t in cases:
            with self.subTest(rawi=rawi, ref=ref):
                st = statuses(rawi, ref, t=t)
                self.assertIn("differ", {v[0] for v in st.values()})

    def test_the_silah_madd_is_the_munfasil(self):
        """The ṣilah letter's madd before a hamzah comes from the munfaṣil rule reading the segment the ṣilah left
        (the old engine read munfaṣil's choice inside silah_mim): a broken munfaṣil value moves it."""
        st = statuses("warsh", "2:6", t=tamper({"munfasil"}, "qasr"))
        self.assertIn("differ", {v[0] for v in st.values()})

    def test_badal_sites_against_the_old_engine(self):
        """badal is never drawn, so its sites are compared: a broken input (no madd sign on the hamzah's alif, أٓ)
        loses a site the old engine has."""
        sites = []
        P.compare(_mushaf(), "qalun", "2:4", sites=sites)
        self.assertEqual([x for x in sites if x[1] == "badal"], [])
        real = B.base

        def broken(slot):
            w = real(slot)
            return w.but([s.but(madd=False) for s in w])
        with mock.patch.object(B, "base", broken), records.fresh():
            P.compare(_mushaf(), "qalun", "2:4", sites=sites)
        self.assertIn("old only", {x[2] for x in sites if x[1] == "badal"})


class Rules(unittest.TestCase):
    def test_rules_name_no_rawi_and_no_place(self):
        """A rule's code holds no rāwī id and no slot (the design's rule; checked on the source)."""
        import inspect
        import re
        from mushaf_data.ruwat import RUWAT
        from mushaf_model import rules
        src = inspect.getsource(rules)
        for r in RUWAT:
            self.assertNotRegex(src, rf"\b{r}\b")
        self.assertIsNone(re.search(r"\b\d+:\d+:\d+\b", re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", src)))

    def test_one_family_per_rule(self):
        from mushaf_model.rules import FAMILY, STRATA
        self.assertEqual({r.name for r in RULES}, set(FAMILY))
        self.assertTrue(all(r.stratum in STRATA for r in RULES))

    def test_the_adapter_is_imported_only_by_the_comparison(self):
        """mushaf_model/adapter.py (throwaway) is imported only by the parity's `--params adapter` and statements
        comparison (tools/model_parity.py) and that comparison's test sample (tests/test_model_statements.py): the
        build and the resolver read nothing of it. A broken input, an import of it in another source, is caught."""
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        allowed = {"tools/model_parity.py", "tests/test_model_statements.py", "mushaf_model/adapter.py"}
        srcs = {str(p.relative_to(root)): p.read_text(encoding="utf-8")
                for d in ("mushaf_model", "mushaf_data", "tools", "tests", "render", "checks", "pipeline")
                for p in (root / d).rglob("*.py")}
        self.assertEqual(sorted(f for f, t in srcs.items() if f not in allowed and _imports_adapter(t)), [])
        self.assertTrue(_imports_adapter("x = 1\nfrom mushaf_model.adapter import FIXED\n"))
        self.assertTrue(_imports_adapter("    from mushaf_model import adapter as A\n"))

    def test_unsupported_value_is_reported(self):
        """A value a rule does not model leaves the word and is reported, not guessed."""
        from mushaf_model.segments import Seg, Word
        w = Word([Seg(rasm="ب", vowel="i"), Seg(rasm="ي", tags=frozenset({"ya_idafa"}))])
        hits = run(Passage([w]), lambda k, i: "something")
        self.assertTrue(any(h.error for h in hits))
        self.assertEqual(len(w), 2)
        self.assertTrue(madd_letter(w, 1))


if __name__ == "__main__":
    unittest.main()
