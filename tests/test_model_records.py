"""The model's per-word rule records (docs/history-usul-model.md, "Stage 0, part 3b"): mushaf_model/records.py, what
Mushaf.read(marks=True) gives each word (its fields, and per rule its category, table, case, values with cites, the
value chosen, whether the text shows it, the letters it marks). The whole proof is `python3 tools/model_parity.py
--part records` (every rāwī: each sūrah, each page as the render reads it, a sample of non-default choices and stop
forms); here a sample, and for each check a broken input it catches: a record dropped, a record on the wrong cluster,
a wrong value or cite, a wrong word text, and a record under a reason whose condition does not hold. No Arabic is typed
here; the places are found from the data.
"""
import sys
import unittest
from functools import lru_cache
from pathlib import Path

from mushaf_data.paths import SPINE
from mushaf_model import records

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


@lru_cache(maxsize=1)
def _mushaf():
    from mushaf_data.api import Mushaf
    return Mushaf()


def _diff(rawi, ref, choice=None, tamper=None):
    import model_parity as MP
    return MP.records_diff(_mushaf(), rawi, ref, choice=choice, tamper=tamper)


def _unnamed(diffs) -> list:
    return [d for d in diffs if d[0] is None]


@lru_cache(maxsize=None)
def _stop_form() -> tuple:
    """(rāwī, āyah, choice) of an āyah whose last word has more than one stop form, read with its last."""
    from tests.test_model_choices import _stop_forms
    rawi, ref = _stop_forms()
    return rawi, ref, {"waqf": list(_mushaf().choices(rawi, ref)["waqf"])[-1]}


def _first(run, pred):
    """(word, rule) of the run's first record that `pred(word, rule)` holds for."""
    return next((w, r) for w in run.words for r in w.rules if pred(w, r))


@spine
class Equal(unittest.TestCase):
    """The model's records are the old engine's (or differ under a named reason) on a sample."""

    SPANS = (("susi", "1", {}), ("hisham", "2:1-5", {}), ("warsh", "2:1-10", {}), ("khallad", "2:1-7", {}),
             ("susi", "2:31", {}), ("qalun", "18:1-20", {}), ("ibn_wardan", "18:18-31", {}))

    def test_spans(self):
        named = 0
        for rawi, ref, ch in self.SPANS:
            d = _diff(rawi, ref, ch)
            self.assertEqual(_unnamed(d), [], (rawi, ref))
            named += len(d)
        self.assertTrue(named, "the sample has differences under a reason")

    def test_non_default_and_stop_form(self):
        rawi, ref, ch = _stop_form()
        self.assertEqual(_unnamed(_diff(rawi, ref, ch)), [])
        # (a choice that leaves munfaṣil out: the old transform's cross_read, named)
        self.assertEqual(_unnamed(_diff("qalun", "2:6", {"silah_mim_hamza": "silah"})), [])

    def test_across_suras(self):
        """A page read on over a sūrah's end (Warsh, 93 into 94): the model joins nothing across it (rules.Ctx.sura_end),
        so the records equal the old engine's at both words; broken: with the boundary taken away the model's naql
        across it differs, and no reason names it."""
        from unittest import mock
        import model_parity as MP
        from render import page as P
        from mushaf_model import rules
        p = next(p for p in range(590, 605) if "94:1:1" in {w for ws in P.text_words(P.page_lines(p)) for w in ws})
        ref, stop = P.page_span("warsh", P.page_lines(p))
        ends = {"93:11:4", "94:1:1"}
        d = MP.records_diff(_mushaf(), "warsh", ref, stop)
        self.assertEqual(_unnamed(d), [])
        self.assertEqual({(x[0], x[2]) for x in d if x[2] in ends}, {("sakt_mafsul:sura_end", "93:11:4")})
        with mock.patch.object(rules.Ctx, "sura_end", property(lambda self: False)), records.fresh():
            broken = MP.records_diff(_mushaf(), "warsh", ref, stop)
        self.assertTrue(ends <= {x[2] for x in _unnamed(broken)}, _unnamed(broken)[:4])

    def test_dabt_across_suras(self):
        """The ḍabṭ of a sūrah's last tanwīn on a page read on (Ḥafṣ, 101 into 102): written for the basmalah in both
        engines, so nothing differs at 101:11:2; broken: with the boundary taken away the model
        writes it for 102:1:1's hamzah, and fault:dabt (an old engine's fault) does not name that."""
        from unittest import mock
        import model_parity as MP
        from render import page as P
        from mushaf_model import rules
        p = next(p for p in range(590, 605) if "102:1:1" in {w for ws in P.text_words(P.page_lines(p)) for w in ws})
        ref, stop = P.page_span("hafs", P.page_lines(p))
        d = MP.records_diff(_mushaf(), "hafs", ref, stop)
        self.assertEqual([x for x in d if x[2] == "101:11:2"], [])
        with mock.patch.object(rules.Ctx, "sura_end", property(lambda self: False)), records.fresh():
            broken = MP.records_diff(_mushaf(), "hafs", ref, stop)
        self.assertIn("101:11:2", {x[2] for x in _unnamed(broken)}, [x for x in broken if x[2] == "101:11:2"])
        self.assertNotIn("fault:dabt", {x[0] for x in broken if x[2] == "101:11:2"})

    def test_sakt_sura_end(self):
        """sakt_mafsul on a sūrah's last word, on a page read on into a sūrah opening with a hamzah: the model has none
        (it joins no sūrah to the next), the old engine one after a sākin (Warsh's page from 93 into 94), named
        sakt_mafsul:sura_end, and none after a tanwīn (101 into 102: no difference). Broken: the reason's condition
        does not hold on the same word with the span ending there, nor on a word inside the sūrah; and with the
        boundary taken away the model finds the site (its finder reads rules.Ctx.joined)."""
        from unittest import mock
        import model_parity as MP
        from render import page as P
        from mushaf_model import records, rules
        from mushaf_model.span import read
        page = lambda slot: next(p for p in range(590, 605)   # noqa: E731
                                 if slot in {w for ws in P.text_words(P.page_lines(p)) for w in ws})
        ref, stop = P.page_span("warsh", P.page_lines(page("94:1:1")))
        d = MP.records_diff(_mushaf(), "warsh", ref, stop)
        self.assertEqual(_unnamed(d), [])
        self.assertEqual({x[2] for x in d if x[0] == "sakt_mafsul:sura_end"}, {"93:11:4"})
        ref2, stop2 = P.page_span("warsh", P.page_lines(page("102:1:1")))
        self.assertEqual([x for x in MP.records_diff(_mushaf(), "warsh", ref2, stop2) if x[2] == "101:11:2"], [])
        S = read("warsh", "93:11-94:1")
        self.assertTrue(MP._sura_end_read_on(S, "93:11:4"))
        self.assertFalse(MP._sura_end_read_on(S, "93:11:3"))
        self.assertFalse(MP._sura_end_read_on(read("warsh", "93"), "93:11:4"))   # (its stop: the next word is context)
        has = lambda: any(r.cat == "sakt_mafsul" for w in records.read("warsh", ref, stop=stop)   # noqa: E731
                          if w.slot == "93:11:4" for r in w.rules)
        self.assertFalse(has())
        with mock.patch.object(rules.Ctx, "sura_end", property(lambda self: False)), records.fresh():
            self.assertTrue(has())

    def test_equal_where_unnamed(self):
        """A span with no reason at all: every word's fields and records equal, the marks included."""
        import model_parity as MP
        from mushaf_model import records
        old = _mushaf().read("susi", "1", None, None, marks=True)
        new = records.read("susi", "1")
        self.assertEqual(_diff("susi", "1"), [])
        self.assertTrue(any(r.at for w in new for r in w.rules))
        self.assertEqual([[MP._rule_view(r) for r in w.rules] for w in old],
                         [[MP._rule_view(r) for r in w.rules] for w in new])


@spine
class Broken(unittest.TestCase):
    """Each check catches a broken input."""

    def test_record_dropped(self):
        def drop(R):
            w, r = _first(R, lambda w, r: True)
            w.rules.remove(r)
        self.assertIn("rule old only", [d[1] for d in _unnamed(_diff("susi", "1", tamper=drop))])

    def test_record_on_the_wrong_cluster(self):
        def move(R):
            _, r = _first(R, lambda w, r: r.at)
            r.at = [{"slot": e["slot"], "clusters": [c + 1 for c in e["clusters"]]} for e in r.at]
        self.assertIn("rule.at", [d[1] for d in _unnamed(_diff("susi", "1", tamper=move))])

        def other_word(R):
            w, r = _first(R, lambda w, r: r.at)
            k = [x.slot for x in R.words].index(w.slot)
            r.at = [{"slot": R.words[k + 1].slot, "clusters": e["clusters"]} for e in r.at]
        self.assertIn("rule.at", [d[1] for d in _unnamed(_diff("susi", "1", tamper=other_word))])

    def test_wrong_value(self):
        def value(R):
            _, r = _first(R, lambda w, r: len(r.wujuh) > 1)
            r.chosen = next(v for v in r.wujuh if v != r.chosen)
        self.assertIn("rule.chosen", [d[1] for d in _unnamed(_diff("warsh", "2:1-10", tamper=value))])

    def test_wrong_cite(self):
        def cite(R):
            _, r = _first(R, lambda w, r: any(r.wujuh.values()))
            v = next(v for v, c in r.wujuh.items() if c)
            r.wujuh = {**r.wujuh, v: [c + "0" for c in r.wujuh[v]]}
        self.assertIn("rule.wujuh", [d[1] for d in _unnamed(_diff("susi", "1", tamper=cite))])

        def table(R):
            _, r = _first(R, lambda w, r: r.table)
            r.case = None
        self.assertIn("rule.case", [d[1] for d in _unnamed(_diff("susi", "1", tamper=table))])

    def test_wrong_text(self):
        def text(R):
            R.words[2].text = R.words[3].text
        self.assertIn("word.text", [d[1] for d in _unnamed(_diff("susi", "1", tamper=text))])

    def test_reason_whose_condition_does_not_hold(self):
        """A record one engine has alone is named only where the word shows the reason: the model's ṣilah of a hāʾ on
        a word whose text writes no ṣilah letter, or a ghunnah record on a word the ḍabṭ stratum did not mark, is
        unnamed, though its key has a reason elsewhere."""
        import copy
        import model_parity as MP

        def silah(R):
            _, r = _first(R, lambda w, r: r.cat == "silah_ha_mutaharrik")
            plain = next(w for w in R.words if not MP.SILAH_WRITTEN.search(dict(R.span.texts).get(w.slot, ""))
                         and not any(x.cat == "silah_ha_mutaharrik" for x in w.rules))
            plain.rules.append(copy.deepcopy(r))
        d = _diff("warsh", "2:17-23")
        self.assertIn("site:silah_ha_mutaharrik", [x[0] for x in d])   # (the reason holds where it should)
        self.assertIn(("rule new only", "silah_ha_mutaharrik"),
                      [x[1:4:2] for x in _unnamed(_diff("warsh", "2:17-23", tamper=silah))])

        def ghunna(R):
            _, r = _first(R, lambda w, r: r.cat == "idgham_ghunna")
            i = next(k for k, w in enumerate(R.words) if not any(
                h.rule == "dabt" and h.touched and h.word == k for h in R.hits)
                and not any(x.cat == "idgham_ghunna" for x in w.rules))
            R.words[i].rules.append(copy.deepcopy(r))
        self.assertIn(("rule new only", "idgham_ghunna"),
                      [x[1:4:2] for x in _unnamed(_diff("warsh", "2:17-23", tamper=ghunna))])

        def pause(R):   # (a mark lost on a letter that carries no pause sign: at:pause_sign does not hold)
            w, r = _first(R, lambda w, r: r.at and any(e["clusters"] for e in r.at))
            r.at = [{"slot": e["slot"], "clusters": e["clusters"][1:]} for e in r.at]
        self.assertIn("rule.at", [d[1] for d in _unnamed(_diff("susi", "1", tamper=pause))])


@spine
class Memo(unittest.TestCase):
    """run_records' memo of choices.of and Ḥafṣ's run (records.MEMO) changes no reading: keyed on all each reads.
    Broken inputs: a key without the farsh choice, or without the stop, makes the records comparison differ (unnamed);
    Ḥafṣ's key without the stop gives the stopped span another span's sites."""

    def _broken(self, name, key):
        from unittest import mock
        return mock.patch.object(records, name, key)

    def test_farsh_choice_in_the_key(self):
        import model_parity as MP
        from mushaf_model import span as SP
        k = list(SP.texts("qalun", "43:19:8"))[1]   # (Qālūn's second text there: a farsh choice of the span)
        diff = lambda: MP.records_diff(_mushaf(), "qalun", "43:19", choice={"farsh:43:19:8": k})   # noqa: E731
        with records.fresh():
            records.read("qalun", "43:19")
            self.assertEqual(_unnamed(diff()), [])
        with self._broken("_of_key", lambda r, ref, stop, ch: (r, ref, stop)), records.fresh():
            records.read("qalun", "43:19")   # (the default's Choices, then given to the farsh choice)
            self.assertNotEqual(_unnamed(diff()), [])

    def test_stop_in_the_key(self):
        import model_parity as MP
        rawi, ref = "khallad", "2:14"   # (a stop word with two stop forms: tests/test_model_choices._stop_forms)
        with records.fresh():
            records.read(rawi, ref, stop=False)
            self.assertEqual(_unnamed(MP.records_diff(_mushaf(), rawi, ref, True)), [])
        key = lambda r, ref, stop, ch: (r, ref, tuple(sorted(ch.items())))   # noqa: E731
        with self._broken("_of_key", key), records.fresh():
            records.read(rawi, ref, stop=False)
            self.assertNotEqual(_unnamed(MP.records_diff(_mushaf(), rawi, ref, True)), [])

    def test_hafs_key(self):
        """No read comparison tells Ḥafṣ's key without its stop (the sites the stop decides, madd_arid at the stop word
        and its kind, decide no mark there), so the memo is compared with his run itself."""
        from mushaf_model import span as SP
        from mushaf_model.choices import _run

        def direct(ref, stop):
            H = SP.read("hafs", ref, stop)
            return {(H.all[x.i], x.key) for x in _run(H, "hafs", {})[1].sites}
        ref = "2:29"
        with records.fresh():
            records.hafs_sites(ref, False)
            self.assertEqual(records.hafs_sites(ref, True), direct(ref, True))
        self.assertNotEqual(direct(ref, True), direct(ref, False))
        with self._broken("_hafs_key", lambda ref, stop: (ref,)), records.fresh():
            records.hafs_sites(ref, False)
            self.assertNotEqual(records.hafs_sites(ref, True), direct(ref, True))

    def test_each_run_its_own_choices(self):
        """A field a caller sets on its Run's Choices is not seen by the next run of the same key."""
        with records.fresh():
            a = records.run_records("warsh", "1:1-3")
            a.choices.hits = []
            b = records.run_records("warsh", "1:1-3")
            self.assertIsNot(a.choices, b.choices)
            self.assertNotEqual(b.choices.hits, [])
            self.assertIs(a.choices.span, b.choices.span)   # (shared: no caller changes it)


if __name__ == "__main__":
    unittest.main()
