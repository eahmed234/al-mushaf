"""The model's base words and rules (mushaf_model/base.py, rules.py; docs/usul-model.md §5.1, §5.3): the base words of the
whole spine, the tags, Ḥafṣ's own reading of a sample giving the spine back, and the rules' structure. For each check a broken
input it catches: a base word that lost a tag, a rule's code naming a rāwī or a place, a value no rule models. No Arabic is
typed here: words come from the spine or from `Mushaf.read`.
"""
import unittest
from functools import lru_cache
from unittest import mock

from mushaf_core.paths import SPINE
from mushaf_model import base as B
from mushaf_model import records
from mushaf_model.rules import RULES, Passage, madd_letter, run

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


@lru_cache(maxsize=None)
def _mushaf():
    from mushaf_model.api import Mushaf
    return Mushaf()


def _words():
    from mushaf_core.spine import words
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


def hafs_bad(refs) -> list:
    """The slots where Ḥafṣ's reading of `refs` (the model's: base words, his values, the writer) is not the spine's word."""
    from mushaf_model.api import Mushaf
    spine_words, m = _words(), Mushaf()   # (a new facade: its own read cache would answer a read made before a patch)
    return [w.slot for ref in refs for w in m.read("hafs", ref) if w.text != spine_words[w.slot]]


@spine
class Hafs(unittest.TestCase):
    """Base words + Ḥafṣ's values + the writer give the spine back; a base word without its tags does not."""

    REFS = ("1", "2:1-30", "36:1-20", "114")

    def _bad(self):
        return hafs_bad(self.REFS)

    def test_a_sample_gives_the_spine(self):
        self.assertEqual(self._bad(), [])

    def test_broken_input_a_lost_tag(self):
        """A broken input: the base words without the tag `pronoun_ha` (no ṣilah rule can find its hāʾ)."""
        real = B.base

        def lost(slot):
            w = real(slot)
            return w.but([s.but(tags=s.tags - {"pronoun_ha"}) for s in w])
        with mock.patch.object(B, "base", lost), records.fresh():
            self.assertTrue(self._bad())


class Rules(unittest.TestCase):
    def test_rules_name_no_rawi_and_no_place(self):
        """A rule's code holds no rāwī id and no slot (the design's rule; checked on the source)."""
        import inspect
        import re
        from mushaf_core.ruwat import RUWAT
        from mushaf_model import rules
        src = inspect.getsource(rules)
        for r in RUWAT:
            self.assertNotRegex(src, rf"\b{r}\b")
        self.assertIsNone(re.search(r"\b\d+:\d+:\d+\b", re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", src)))

    def test_one_family_per_rule(self):
        from mushaf_model.rules import FAMILY, STRATA
        self.assertEqual({r.name for r in RULES}, set(FAMILY))
        self.assertTrue(all(r.stratum in STRATA for r in RULES))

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
