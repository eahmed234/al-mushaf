"""Boundary signs and farsh variants of the new model (mushaf_model/signs.py, variants.py; docs/usul-model.md §5.2,
§5.7), and the parity check on farsh words (tools/model_parity.py).

No Arabic is typed here: words come from the spine, from data/farsh_text or from `Mushaf.read`; a broken text is made
by moving or adding a code point the writer's own tables name.
"""
import unittest
from functools import lru_cache
from unittest import mock

from mushaf_data.paths import SPINE
from mushaf_model import records
from mushaf_model import signs as S
from mushaf_model import variants as V
from mushaf_model import write as W
from mushaf_model.base import base
from mushaf_model.decode import decode
from mushaf_model.write import write
from tests.test_model_rules import one_test_per_case
from tools import model_parity as P

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


def _words():
    from mushaf_data.spine import words
    return words()


@lru_cache(maxsize=None)
def _mushaf():
    from mushaf_data.api import Mushaf
    return Mushaf()


def _first(pred):
    return next((k, w) for k, w in _words().items() if pred(w))


@spine
class Signs(unittest.TestCase):
    def test_the_spine_set_rewrites_the_spine(self):
        """Every base word is bare, and the base word (with Ḥafṣ's values: here the spine's own text, decoded and
        stripped) written with the spine's set gives the spine back."""
        sg = S.spine()
        self.assertEqual(sg.name, "kfgqpc-hafs")
        self.assertTrue(any(s.pause for s in sg.values()) and any(s.sajdah for s in sg.values())
                        and any(s.line for s in sg.values()))
        for slot, w in _words().items():
            self.assertFalse(S.has_sign(base(slot)), slot)
            self.assertEqual(write(S.bare(decode(w)), sg.get(slot)), w, slot)

    def test_another_set_changes_only_the_signs(self):
        """With a sign moved or with no set at all, the words whose text changes are exactly those whose sign changed,
        and their letters are the spine's."""
        sg = S.spine()
        a = next(iter(sg))
        b = next(k for k in _words() if k not in sg)
        for other in (sg.moved(a, b), S.NONE):
            changed = {k for k, w in _words().items() if write(S.bare(decode(w)), other.get(k)) != w}
            self.assertEqual(changed, {k for k in _words() if sg.get(k) != other.get(k)}, other.name)
            for k in list(changed)[:200]:
                self.assertEqual(P.BOUNDARY.sub("", write(S.bare(decode(_words()[k])), other.get(k))),
                                 P.BOUNDARY.sub("", _words()[k]))

    def test_broken_inputs(self):
        """A word that carries its own sign is not given a set's as well; a sign that is not a pause sign; an empty sign."""
        k = next(iter(S.spine()))
        with self.assertRaises(ValueError):
            write(decode(_words()[k]), S.spine()[k])
        with self.assertRaises(ValueError):
            S.Sign(pause="x")
        with self.assertRaises(ValueError):
            S.Sign()
        with self.assertRaises(TypeError):
            S.SignSet("broken", {k: "sala"})


@spine
class Variants(unittest.TestCase):
    def test_every_variant(self):
        """Every group's text loads (or is a listed Problem); a loaded variant is bare, keeps no order, has no mark the
        three families own (madd sign but on a hamzah, ṣilah letter after a hāʾ), and passes `check`."""
        vs = [v for l in V.variants().values() for v in l]
        self.assertGreater(len(vs), 5000)
        for v in vs:
            V.check(v)
            for s in v.word:
                self.assertIsNone(s.order, v.slot)
            if v.lexical:   # keeps the family's marks as typed (test_lexical_groups_stay_apart)
                continue
            from mushaf_model.rules import madd_letter
            for j, s in enumerate(v.word):
                self.assertFalse(s.madd and s.hamzah is None and madd_letter(v.word, j), v.slot)
            w = v.word
            if len(w) >= 2 and w[-2].rasm == "ه":
                self.assertNotIn(w[-1].small, ("waw", "ya"), v.slot)

    def test_base_group_is_the_base_word(self):
        """Ḥafṣ's group, decoded as a variant, is his base word: the tags are derived the same way."""
        for slot, l in list(V.variants().items()):
            for v in l:
                if v.base and v.text == _words()[slot]:
                    self.assertEqual(v.word, base(slot), slot)

    def test_problems_are_listed_not_guessed(self):
        """Texts that would need a guess are listed with their readers and code points, and have no variant."""
        ps = V.problems()
        for p in ps:
            self.assertIn(p.kind, ("undecodable", "small_vowel", "tashil_after_alif", "order_changes_reading"))
            self.assertTrue(p.readers and p.codepoints)
            self.assertNotIn(p.text, [v.text for v in V.variants().get(p.slot, [])])
        # the kind data/farsh_edits cleared on 2026-12-07 (31:13:7 and 35 more): a vowel typed after the small alif
        slot, w = _first(lambda w: W.VOWEL["a"] + "\u0670" in w)
        with self.assertRaises(V.VariantError):
            V.normalise(slot, w.replace(W.VOWEL["a"] + "\u0670", "\u0670" + W.VOWEL["a"], 1))

    def test_normalising_an_order(self):
        """A text with a cluster's marks swapped loads as the spine's word does, marked `normalised`."""
        slot, w = _first(lambda w: W.SHADDA + W.VOWEL["a"] in w)
        swapped = w.replace(W.SHADDA + W.VOWEL["a"], W.VOWEL["a"] + W.SHADDA, 1)
        self.assertTrue(any(s.order for s in decode(swapped)))
        word, ordered = V.make(slot, swapped)
        self.assertTrue(ordered)
        self.assertEqual(word, base(slot))

    def test_broken_unknown_rawi(self):
        slot, w = next(iter(_words().items()))
        with self.assertRaises(V.VariantError) as e:
            V.from_group(slot, {"text": w, "readers": ["hafs", "nobody"]})
        self.assertEqual(e.exception.kind, "unknown_rawi")

    def test_broken_undecodable(self):
        """A code point outside the inventory, a mark with no letter, a vowel written twice (73:20:8's kind)."""
        slot, w = _first(lambda w: W.VOWEL["a"] in w)
        for bad in (w + "x", W.VOWEL["a"] + w, w.replace(W.VOWEL["a"], W.VOWEL["a"] * 2, 1)):
            with self.subTest(bad=bad), self.assertRaises(V.VariantError) as e:
                V.from_group(slot, {"text": bad, "readers": ["hafs"]})
            self.assertEqual(e.exception.kind, "undecodable")

    def test_broken_vowel_after_a_small_letter(self):
        """A fatḥah typed after the small alif instead of before it (31:13:7's kind) is refused, not normalised."""
        pair = W.VOWEL["a"] + W.SMALL["alif"]
        slot, w = _first(lambda w: pair in w)
        with self.assertRaises(V.VariantError) as e:
            V.make(slot, w.replace(pair, W.SMALL["alif"] + W.VOWEL["a"], 1))
        self.assertEqual(e.exception.kind, "small_vowel")

    def test_broken_variant_keeps_a_boundary_sign_or_an_order(self):
        k = next(iter(S.spine()))
        v = V.from_group(k, {"text": _words()[k], "readers": ["hafs"], "base": True})
        signed = V.Variant(v.slot, v.key, v.readers, v.khulf, v.base, v.text, decode(_words()[k]), False)
        with self.assertRaises(ValueError):
            V.check(signed)
        ordered = V.Variant(v.slot, v.key, v.readers, v.khulf, v.base, v.text,
                            v.word.but([v.word[0].but(order=(0,))] + list(v.word[1:])), True)
        with self.assertRaises(ValueError):
            V.check(ordered)

    def _group(self, slot, pred):
        from mushaf_data.api import text_index
        return next(g for g in text_index()[slot]["groups"] if pred(g))

    def test_lexical_groups_stay_apart(self):
        """Where two groups of a place differ only in a family's mark (6:90:6 with and without the ṣilah, 9:36:6 with
        and without the madd), un-applying would merge them: they are lexical, apart, and give no rule the letter.
        The broken input, `make` on both texts, merges them."""
        for slot in ("6:90:6", "9:36:6"):
            vs = [v for v in V.variants()[slot] if v.lexical]
            self.assertEqual(len(vs), 2, slot)
            self.assertNotEqual(vs[0].word, vs[1].word)
            self.assertFalse(any(s.tags & V.LEXICAL_OFF for v in vs for s in v.word))
            self.assertEqual(V.make(slot, vs[0].text)[0], V.make(slot, vs[1].text)[0])

    def test_silah_of_the_mim_and_lin_madd(self):
        """A text that writes the ṣilah of the mīm (16:66:6, Abū Jaʿfar's) loads without it, its mīm tagged for the rule;
        a madd sign on a līn letter (28:27:8, Ibn Kathīr's) stays, since no rule would write it back."""
        g = self._group("16:66:6", lambda g: "ibn_wardan" in g["readers"])
        w = V.lookup("16:66:6", g).word
        self.assertIn("mim_jam", w[-1].tags)
        self.assertNotEqual(w[-1].small, "waw")
        g = self._group("28:27:8", lambda g: "bazzi" in g["readers"])
        self.assertTrue(any(s.madd for s in V.lookup("28:27:8", g).word))

    def test_tashil_after_an_alif_is_listed(self):
        self.assertIn("43:58:2", {p.slot for p in V.problems() if p.kind == "tashil_after_alif"})
        slot, w = _first(lambda w: W.DOT in w and "ا" + W.DOT in w)
        with self.assertRaises(V.VariantError) as e:
            V.make(slot, w.replace("ا" + W.DOT, "ا" + W.SMALL["alif"] + W.DOT, 1))
        self.assertEqual(e.exception.kind, "tashil_after_alif")

    def test_problem_texts_read_under_every_choice(self):
        """Every text on variants.problems is read (bare, Span.nodata) by every rāwī it has, under each farsh choice of
        its place, without the writer raising: Ibn Wardān's sukūn at 39:56:4 takes the madd lāzim after decode kept the
        source's order of three marks (idah 353), and the cluster is written in the writer's order. Broken input: a
        kept order that is no permutation of the cluster's marks still raises."""
        from mushaf_model import span as SP
        from mushaf_model.api import Mushaf
        from mushaf_model.sources import RUWAT
        F = Mushaf()
        for slot in sorted({p.slot for p in V.problems()}):
            ref = slot.rsplit(":", 1)[0]
            for rawi in RUWAT:
                for k in SP.texts(rawi, slot):
                    F.read(rawi, ref, {f"farsh:{slot}": k}, marks=True)   # (raised before the fix: 39:56:4)
        seg = next(x for x in decode(_words()["39:56:4"]) if x.vowel or x.sukun or x.shadda)
        marks = len(W.write_cluster([seg], canonical=True)) - 1
        self.assertEqual(W.write_cluster([seg.but(order=tuple(range(marks + 1)))]),
                         W.write_cluster([seg], canonical=True))   # (a mark added: the writer's order)
        with self.assertRaises(ValueError):
            W.write_cluster([seg.but(order=(0,) * marks)] if marks > 1 else [seg.but(order=(1,))])

    def test_idkhal_alif_is_no_muttasil(self):
        """The alif al-faṣl a farsh text writes between two hamzahs (Qālūn's khulf at 43:19:8, wafi 357) is tagged
        `idkhal`, as hamz.py's own idkhāl alif is (wafi 84, 89-90: Qālūn's idkhāl in one word), so no muttaṣil is read
        on it. Broken input: the tag taken off, find_muttasil finds a site there."""
        from mushaf_model import rules as R
        from mushaf_model import span as SP
        from mushaf_model.api import Mushaf
        k = list(SP.texts("qalun", "43:19:8"))[1]
        w = V.make("43:19:8", k)[0]
        self.assertIn("idkhal", w[1].tags)
        self.assertEqual(R.find_muttasil(R.Ctx(R.Passage([w]), 0)), [])
        bare = type(w)([x.but(tags=x.tags - {"idkhal"}) for x in w])
        self.assertEqual([x.seg for x in R.find_muttasil(R.Ctx(R.Passage([bare]), 0))], [1])
        got = {x.slot: x for x in Mushaf().read("qalun", "43:19", {"farsh:43:19:8": k}, marks=True)}["43:19:8"]
        self.assertNotIn("muttasil", [r.cat for r in got.rules])

    def test_counts(self):
        """Each non-base variant differs from Ḥafṣ's base word in letters, vowels only, ḍabṭ only, or only in what the
        three families own."""
        kinds = {V.compare_to_base(v) for l in V.variants().values() for v in l if not v.base}
        self.assertLessEqual(kinds, {"letters", "vowels", "dabt", "feature", "same"})
        self.assertIn("letters", kinds)


@spine
class FarshParity(unittest.TestCase):
    """Farsh words are compared with the old engine, not skipped."""

    def _st(self, rawi, ref, **kw):
        return {s: (st, old, new) for s, st, _, old, new in P.compare(_mushaf(), rawi, ref, **kw)}

    def _farsh_slot(self, rawi, ref):
        return next(w.slot for w in _mushaf().read(rawi, ref) if w.source == "farsh_text")

    def test_a_farsh_word_is_compared(self):
        from mushaf_data.api import text_index
        for slot in ("2:9:6", "2:10:12"):
            rawi = next(r for g in text_index()[slot]["groups"] if not g.get("base") for r in g["readers"])
            ref = ":".join(slot.split(":")[:2])
            self.assertEqual({w.slot: w.source for w in _mushaf().read(rawi, ref)}[slot], "farsh_text")
            st = self._st(rawi, ref)
            self.assertIn(st[slot][0], P.COMPARED, (rawi, slot, st[slot]))
            self.assertNotEqual(st[slot][0], "differ", (rawi, slot, st[slot]))

    def test_broken_variant_is_caught(self):
        """A broken input: the variants table hands back Ḥafṣ's base word for every farsh text."""
        rawi, ref = "qalun", "2:9"
        slot = self._farsh_slot(rawi, ref)
        real = V.lookup

        def broken(s, g):
            v = real(s, g)
            return v and V.Variant(v.slot, v.key, v.readers, v.khulf, v.base, v.text, base(s), False)
        with mock.patch.object(V, "lookup", broken), records.fresh():
            self.assertEqual(self._st(rawi, ref)[slot][0], "differ")

    def test_a_listed_text_is_not_compared(self):
        """A text on variants.problems is counted as `skip:variant_data`, not compared against a guess."""
        p = next(iter(V.problems()), None)
        if p is None:
            self.skipTest("no farsh text is listed today")
        st = self._st(p.readers[0], ":".join(p.slot.split(":")[:2]))
        self.assertEqual(st[p.slot][0], "skip:variant_data")

    def test_faults_have_their_own_heading(self):
        """The old engine's faults of docs/usul-model.md §8 are counted under their heading, not as a difference and not
        as equal; a broken parameter on the same word is a plain difference."""
        from tests.test_model_rules import tamper
        cases = [("hisham", "99:8", "99:8:6", "fault:span_end"), ("khallad", "57:13", "57:13:6", "fault:farsh_munfasil")]
        for rawi, ref, slot, want in cases:
            with self.subTest(slot=slot):
                self.assertEqual(self._st(rawi, ref)[slot][0], want)
        st = self._st("hisham", "99:8", tamper=tamper({"silah_ha_listed"}, "damm_qasr"))
        self.assertEqual(st["99:8:6"][0], "differ")
        # naql_word before an eased hamzat al-waṣl (wafi 87: tas-hīl for every reader); a wrong wajh is a difference
        ch = {"hamzatayn_wasl": "wasl_tashil", "madd_arid": "qasr"}
        self.assertEqual(self._st("warsh", "6:143", choice=ch)["6:143:10"][0], "fault:naql_wasl")
        st = self._st("warsh", "6:143", choice=ch, tamper=tamper({"hamzatayn_wasl"}, "wasl_ibdal_qasr"))
        self.assertEqual(st["6:143:10"][0], "differ")


def _ref(slot: str) -> str:
    return ":".join(slot.split(":")[:2])


def _madd_on_voweled_before_doubled():
    """A broken madd rule: a voweled letter before a doubled one counts as a madd letter (the lāzim's sign lands on
    it)."""
    from mushaf_model import rules as R
    real = R.madd_letter
    return mock.patch.object(R, "madd_letter", lambda s, j: real(s, j) or (
        j + 1 < len(s) and s[j + 1].shadda and s[j].vowel is not None))


def _case_label(case) -> str:
    return case[0] + "_" + case[1].replace(":", "_")


@spine
@one_test_per_case("FAULTS", "test_fault", _case_label)
@one_test_per_case("BROKEN", "test_broken", _case_label)
class FarshFaults(unittest.TestCase):
    """The old engine's faults at farsh texts (docs/history-usul-model.md, "Before the swap, part 1"): the new text is right and
    counted under its heading, checked against the old text itself; a broken rule at such a word is a plain
    difference. Slots only: the words come from data/farsh_text and the old engine."""

    # (rāwī, slot, heading): one per shape (lāzim after an alif, after a wāw before a merged nūn; munfaṣil at a word's
    # end, the vocative's; the ṣilah before a doubled mīm)
    FAULTS = [("idris", "2:236:9", "fault:farsh_madd"), ("khallad", "27:36:5", "fault:farsh_madd"),
              ("hisham", "4:135:29", "fault:farsh_madd"), ("ibn_dhakwan", "37:102:17", "fault:farsh_madd"),
              ("ibn_wardan", "16:66:7", "fault:farsh_silah")]
    # (rāwī, slot, how it is broken)
    BROKEN = [("ibn_wardan", "37:102:17", "munfasil"),      # his munfaṣil is qaṣr (idah 83): a sign there is wrong
              ("idris", "2:236:9", "madd_letter"), ("rawh", "27:36:5", "madd_letter"),
              ("qalun", "16:66:7", "silah_mim")]           # no ṣilah in his text: the mīm stays doubled

    def _st(self, rawi, slot, **kw):
        return {s: st for s, st, *_ in P.compare(_mushaf(), rawi, _ref(slot), **kw)}[slot]

    def _test_fault(self, rawi, slot, heading):
        self.assertEqual(self._st(rawi, slot), heading)

    def _test_broken(self, rawi, slot, how):
        from tests.test_model_rules import tamper
        if how == "madd_letter":
            with _madd_on_voweled_before_doubled(), records.fresh():
                st = self._st(rawi, slot)
        elif how == "munfasil":
            self.assertEqual(self._st(rawi, slot), "equal")
            st = self._st(rawi, slot, tamper=tamper({"munfasil"}, "tawassut"))
        else:
            self.assertEqual(self._st(rawi, slot), "equal")
            st = self._st(rawi, slot, tamper=tamper({"silah_mim"}, "silah"))
        self.assertEqual(st, "differ")


if __name__ == "__main__":
    unittest.main()
