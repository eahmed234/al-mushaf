"""The fast path of a switched reading (mushaf_model/walk.py; docs/usul-model.md §8, "The fast path") and the two
shortcuts of the full pass that share a run of the rules (records.same_values, choices.Choices.same_run).

Every reading checks.candidates asks for in a passage (each single switch, the pairs, the taḥrīr fallbacks; the `waqf`
labels and the `farsh:` keys among them), read by `Mushaf.switched` over the default reading and by `Mushaf.read` (which
reads a choice that way), equals the full pass (`Mushaf.read_whole`) word for word: text, farsh, rules (category, table, case, values with cites, value chosen, letters
marked), stop, stop form, taḥrīr, source; a refusal gives the same message. The passages: Warsh's badal and taqlīl with
their taḥrīr refusals, Qālūn's ṣilah tie, al-Sūsī's idghām kabīr, a page over a sūrah's end (two of them), Ḥamzah's and
Hishām's stop forms, and farsh choices. Broken inputs: the widening off (only the steps that ask a changed value run
again), the seeds off (nothing runs again), the value check of the shared run off (a switched choice read on a cold memo),
the stop forms read from a corrupted stop word. No Arabic is typed here.
"""
import dataclasses
import unittest
from functools import partialmethod
from unittest import mock

from mushaf_model import records
from mushaf_model import walk as WK
from tests.test_model_rules import one_test_per_case, spine

# (rāwī, reference, stop, why)
CASES = [
    ("warsh", "2:1-25", False, "badal, taqlīl, their taḥrīr refusals, naql"),
    ("warsh", "1:1-2:5", False, "a page over a sūrah's end"),
    ("qalun", "2:1-20", False, "the ṣilah of the mīm tied to its hamzah's (tie:qalun_silah_mim)"),
    ("susi", "3:1-40", False, "idghām kabīr"),
    ("khalaf_an_hamzah", "112:1-114:6", None, "a page over two sūrahs' ends, Ḥamzah's sakt"),
    ("khalaf_an_hamzah", "2:14", None, "Ḥamzah's stop forms (three labels)"),
    ("khalaf_an_hamzah", "3:3", None, "Ḥamzah's stop forms (naql)"),
    ("hisham", "3:5", None, "Hishām's stop forms (four labels)"),
    ("hisham", "2:1-10", True, "Hishām, a stop on the passage's last word"),
    ("warsh", "107", False, "a farsh choice"),
    ("ibn_dhakwan", "69:38-52", None, "two farsh choices"),
]


def asked(m, rawi, ref, stop):
    """Every choice checks.candidates reads in the passage (it reads through `switches`)."""
    from checks.candidates import candidates
    out = []

    class Rec:
        def __getattr__(self, k):
            return getattr(m, k)

        def read(self, r, f, choice=None, stop=None, marks=False):
            return m.read(r, f, choice=choice, stop=stop_, marks=marks)

        def choices(self, r, f, stop=None):
            return m.choices(r, f, stop=stop_)

        def switches(self, r, f, stop=None):
            def sw(choice):
                out.append(dict(choice))
                try:
                    return {w.slot: w.text for w in m.switched(r, f, choice, stop=stop_)}
                except ValueError:
                    return {}
            return sw
    stop_ = stop
    candidates(Rec(), rawi, ref)
    return out


def differ(rawi, ref, stop, m=None) -> list:
    """The choices whose reading by `Mushaf.switched` over the default reading is not the full pass's."""
    from mushaf_model.api import Mushaf
    m = m or Mushaf()
    full = Mushaf()
    default = [dataclasses.asdict(w) for w in full.read_whole(rawi, ref, stop=stop)]
    bad = []
    for c in asked(m, rawi, ref, stop):
        try:
            want = [dataclasses.asdict(w) for w in full.read_whole(rawi, ref, choice=c, stop=stop)]
        except ValueError as e:
            want = str(e)
        try:
            sw = {w.slot: dataclasses.asdict(w) for w in m.switched(rawi, ref, c, stop=stop)}
            got = [sw.get(w["slot"], w) for w in default]
        except ValueError as e:
            got = str(e)
        try:
            read = [dataclasses.asdict(w) for w in m.read(rawi, ref, choice=c, stop=stop)]
        except ValueError as e:
            read = str(e)
        if got != want or read != want:
            bad.append(c)
    return bad


@spine
@one_test_per_case("CASES", "test_switched", lambda c: f"{c[0]}_{c[1].replace(':', '_').replace('-', '_')}_{c[2]}")
class Switched(unittest.TestCase):
    CASES = CASES

    def _test_switched(self, rawi, ref, stop, why):
        """Every reading checks.candidates asks for, read by Mushaf.switched, is the full pass's, word for word."""
        from mushaf_model.api import Mushaf
        n = len(asked(Mushaf(), rawi, ref, stop))
        self.assertGreater(n, 0, "the passage offers no choice: the case tests nothing")
        self.assertEqual(differ(rawi, ref, stop), [])


@spine
class Broken(unittest.TestCase):
    """The comparison above catches a fast path that does not widen, or runs nothing again."""

    def test_widening_off(self):
        with mock.patch.object(WK.Walk, "replay", partialmethod(WK.Walk.replay, widen=False)):
            bad = sum(len(differ(r, ref, stop)) for r, ref, stop, _ in CASES[:4])
        self.assertGreater(bad, 0)

    def test_seeds_off(self):
        with mock.patch.object(WK.Walk, "replay", partialmethod(WK.Walk.replay, seeds={})):
            self.assertNotEqual(differ("warsh", "2:1-25", False), [])


def _view(ws) -> list:
    return [dataclasses.asdict(w) for w in ws]


@spine
class SharedRun(unittest.TestCase):
    """run_records makes choices.of's Choices from its own run where the values agree (records.same_values), and
    Choices.resolve reads the stop word from choices.of's run on the same condition (Choices.same_run)."""

    CHOICE = ("warsh", "2:1-10", {"hamzatayn": "ibdal"})

    def test_choices_from_the_shared_run(self):
        """The Choices run_records makes on a cold memo are choices.of's, field by field (the sites, the hits, the stop
        word, the stop forms)."""
        from mushaf_model.choices import of

        def fields(C):
            return (C.avail, C.tied, C.farsh, [(lab, repr(c)) for lab, c in C.forms], repr(C.stop_text), C.stop_scope,
                    [(s.i, s.key, s.answer.key, s.seg, s.seg_tags, s.tags, s.stop, s.alone) for s in C.sites],
                    [(h.word, h.rule, h.key, h.seg, h.value, h.touched, h.error, h.ask) for h in C.hits],
                    [(a.key, a.values, slot, v) for a, slot, v in C.asks])
        for rawi, ref, stop in (("khalaf_an_hamzah", "2:14", None), ("hisham", "3:5", None), ("warsh", "2:1-10", False)):
            with records.fresh():
                shared = records.run_records(rawi, ref, stop=stop).choices
            with records.fresh():
                self.assertEqual(fields(shared), fields(of(rawi, ref, stop)), (rawi, ref))
        with records.fresh(), mock.patch.object(records, "_untag", lambda w: w):   # (broken: the segment ids kept)
            shared = records.run_records("khalaf_an_hamzah", "2:14").choices
        with records.fresh():
            self.assertNotEqual(fields(shared), fields(of("khalaf_an_hamzah", "2:14")))

    def test_switched_choice_on_a_cold_memo(self):
        """A choice a site asks, read on a cold memo (the shared run is not its run: it is run again), is the reading
        read after the default; broken: the value check off."""
        rawi, ref, choice = self.CHOICE
        with records.fresh():
            records.run_records(rawi, ref)
            warm = _view(records.read(rawi, ref, choice))
        with records.fresh():
            self.assertEqual(_view(records.read(rawi, ref, choice)), warm)
        with records.fresh(), mock.patch.object(records, "same_values", lambda p, sel, hits: True):
            self.assertNotEqual(_view(records.read(rawi, ref, choice)), warm)

    def test_same_run(self):
        """same_run holds for the default selection and fails for one that changes a value the run read."""
        from mushaf_model.choices import of
        C = of("khalaf_an_hamzah", "2:14")
        self.assertTrue(C.same_run(C.resolve({}).selection))
        a, slot, v = next((a, slot, v) for a, slot, v in C.asks if len(a.values) > 1)
        other = next(x for x in a.values if x != v)
        self.assertFalse(C.same_run({f"{a.base}@{slot}": other}))

    def test_stop_forms_read_from_the_run(self):
        """The stop forms resolve gives are those of the rules run again; broken: the stop word kept is another word's
        (the forms come from what is kept, so the shortcut is taken)."""
        from mushaf_model.choices import of
        for rawi, ref in (("khalaf_an_hamzah", "2:14"), ("hisham", "3:5"), ("khalaf_an_hamzah", "3:3")):
            C = of(rawi, ref)
            run = dataclasses.replace(C, asks=())   # (no run kept: the rules run again)
            self.assertEqual(repr(C.resolve({}).forms), repr(run.resolve({}).forms))
            bad = dataclasses.replace(C, stop_text=C.span.words()[0])
            self.assertNotEqual(repr(bad.resolve({}).forms), repr(run.resolve({}).forms))


if __name__ == "__main__":
    unittest.main()
