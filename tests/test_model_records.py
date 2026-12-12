"""The model's per-word rule records (docs/history-usul-model.md, "Stage 0, part 3b"): mushaf_model/records.py, what
Mushaf.read(marks=True) gives each word (its fields, and per rule its category, table, case, values with cites, the
value chosen, whether the text shows it, the letters it marks). Here the memo of `run_records` (records.MEMO), which
changes no reading; for each check a broken input it catches: a key without the farsh choice, a key without the stop, Ḥafṣ's
key without the stop. No Arabic is typed here; the places are found from the data.
"""
import unittest

from mushaf_core.paths import SPINE
from mushaf_model import records

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


def _view(ws) -> list:
    """The records of a read as plain values: the word's text and, per rule, category, value, values and marks."""
    return [(w.slot, w.text, [(r.cat, r.chosen, tuple(r.wujuh), repr(r.at)) for r in w.rules]) for w in ws]


@spine
class Memo(unittest.TestCase):
    """run_records' memo of choices.of and Ḥafṣ's run (records.MEMO) changes no reading: keyed on all each reads.
    Broken inputs: a key without the farsh choice, or without the stop, makes the records comparison differ (unnamed);
    Ḥafṣ's key without the stop gives the stopped span another span's sites."""

    def _broken(self, name, key):
        from unittest import mock
        return mock.patch.object(records, name, key)

    def test_farsh_choice_in_the_key(self):
        from mushaf_model import span as SP
        k = list(SP.texts("qalun", "43:19:8"))[1]   # (Qālūn's second text there: a farsh choice of the span)
        choice = {"farsh:43:19:8": k}
        with records.fresh():
            cold = _view(records.read("qalun", "43:19", choice))
        with records.fresh():
            records.read("qalun", "43:19")
            self.assertEqual(_view(records.read("qalun", "43:19", choice)), cold)
        with self._broken("_of_key", lambda r, ref, stop, ch: (r, ref, stop)), records.fresh():
            records.read("qalun", "43:19")   # (the default's Choices, then given to the farsh choice)
            self.assertNotEqual(_view(records.read("qalun", "43:19", choice)), cold)

    def test_stop_in_the_key(self):
        rawi, ref = "khallad", "2:14"   # (a stop word with two stop forms: tests/test_model_choices._stop_forms)
        with records.fresh():
            cold = _view(records.read(rawi, ref, stop=True))
        with records.fresh():
            records.read(rawi, ref, stop=False)
            self.assertEqual(_view(records.read(rawi, ref, stop=True)), cold)
        key = lambda r, ref, stop, ch: (r, ref, tuple(sorted(ch.items())))   # noqa: E731
        with self._broken("_of_key", key), records.fresh():
            records.read(rawi, ref, stop=False)
            self.assertNotEqual(_view(records.read(rawi, ref, stop=True)), cold)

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
