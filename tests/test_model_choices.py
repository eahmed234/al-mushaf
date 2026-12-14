"""The model's choices (docs/history-usul-model.md, "Stage 0, part 3a"): mushaf_model/choices.py, a passage's choice keys with
their values in order and cites, the ties, the `farsh:` keys and the stop forms (Mushaf.choices / Mushaf.prepare's
`avail`), and the choice read under a (partial) choice: defaults, tied keys following their parent, a value refused, a
selection taḥrīr refuses (Mushaf.read's ValueError), the stop form chosen. For each check a broken input it catches: a
tie not followed, a refused choice accepted, a value not offered, a stop form that does not exist. No Arabic is typed here;
the places are found from the data.
"""
import unittest
from functools import lru_cache
from unittest import mock

from mushaf_core.paths import SPINE

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


@lru_cache(maxsize=1)
def _mushaf():
    from mushaf_model.api import Mushaf
    return Mushaf()


@lru_cache(maxsize=None)
def _tie() -> tuple:
    """(rāwī, āyah, tied key, its parent) of the first tie whose parent offers more than one value, in an āyah read alone
    where the parent's second value is read ."""
    from mushaf_model.api import tied
    from mushaf_core.ruwat import RUWAT
    from mushaf_core.spine import words
    m = _mushaf()
    for rawi in RUWAT:
        for s in range(1, 10):
            pr = m.prepare(rawi, str(s))
            if not any(len(pr.avail[p]) > 1 for p in tied(pr.occs, pr.avail).values()):
                continue
            for ref in dict.fromkeys(":".join(x.split(":")[:2]) for x in words() if x.split(":")[0] == str(s)):
                pr = m.prepare(rawi, ref)
                for k, p in tied(pr.occs, pr.avail).items():
                    if len(pr.avail[p]) > 1:
                        try:
                            m.read(rawi, ref, {p: list(pr.avail[p])[1]})
                        except ValueError:
                            continue
                        return rawi, ref, k, p
    raise AssertionError("no tie with a choice")


@lru_cache(maxsize=None)
def _refused() -> tuple:
    """(rāwī, āyah, choice) of the first single non-default value the taḥrīr refuses."""
    m = _mushaf()
    for rawi in ("warsh", "khallad"):
        for ref in ("2:1-10", "2:1-7", "1", "2:13"):
            for k, v in m.choices(rawi, ref).items():
                if k.startswith("farsh:") or k == "waqf":
                    continue
                for x in list(v)[1:]:
                    try:
                        m.read(rawi, ref, {k: x})
                    except ValueError as e:
                        if "taḥrīr" in str(e):
                            return rawi, ref, {k: x}
    raise AssertionError("no refused choice")


@lru_cache(maxsize=None)
def _stop_forms() -> tuple:
    """(rāwī, āyah) of the first stop word with more than one form ."""
    from mushaf_core.spine import words
    m = _mushaf()
    seen = set()
    for x in words():
        a, b, _ = x.split(":")
        if (a, b) in seen:
            continue
        seen.add((a, b))
        if len(m.choices("khallad", f"{a}:{b}").get("waqf") or {}) > 1:
            return "khallad", f"{a}:{b}"
    raise AssertionError("no stop word with two forms")


@spine
class Equal(unittest.TestCase):
    """The choices of a sample, the ties, the refusals and the stop forms."""

    def test_tie_followed(self):
        rawi, ref, k, p = _tie()
        from mushaf_model.choices import of
        C = of(rawi, ref)
        self.assertEqual(C.tied.get(k), p)
        v = list(C.avail[p])[1]
        self.assertEqual(C.resolve({p: v}).selection[k], v)

    def test_refused(self):
        from mushaf_model.choices import Refused, of
        rawi, ref, ch = _refused()
        with self.assertRaises(Refused) as e:
            of(rawi, ref).resolve(ch)
        self.assertTrue(str(e.exception).startswith("taḥrīr: "), e.exception)
        self.assertTrue(e.exception.rows)

    def test_value_not_offered(self):
        from mushaf_model.choices import of
        C = of("warsh", "2:1-10")
        k = next(k for k, v in C.avail.items() if len(v) > 1)
        with self.assertRaises(ValueError) as e:
            C.resolve({k: "no_such_value"})
        self.assertIn("here; has", str(e.exception))

    def test_stop_forms(self):
        rawi, ref = _stop_forms()
        from mushaf_model.choices import of
        C = of(rawi, ref)
        labs = list(_mushaf().choices(rawi, ref)["waqf"])
        self.assertEqual([lab for lab, _ in C.forms], labs)
        for lab in labs:
            self.assertEqual(C.resolve({"waqf": lab}).waqf, lab)
        with self.assertRaises(ValueError):
            C.resolve({"waqf": "no_such_form"})

    def test_read(self):
        """choices.read gives the facade's text (records), a non-default choice included."""
        import unicodedata
        from mushaf_model.choices import of, read
        m = _mushaf()
        ran, refused = [], []
        nfd = lambda t: unicodedata.normalize("NFD", t or "")  # noqa: E731
        for rawi, ref in (("warsh", "2:1-7"), ("khallad", "2:1-7")):
            C = of(rawi, ref)
            k = next(k for k, v in C.choices().items() if len(v) > 1 and not k.startswith("farsh:"))
            for ch in ({}, {k: list(C.avail[k])[1]}):
                try:
                    want = {w.slot: w.text for w in m.read(rawi, ref, ch)}
                except ValueError:   # a combination the taḥrīr refuses: it is read by neither
                    refused.append((rawi, ch))
                    with self.assertRaises(ValueError):
                        read(rawi, ref, ch)
                    continue
                got = dict(read(rawi, ref, ch))
                ran.append((rawi, bool(ch), {s: want[s] for s in want}))
                self.assertEqual({s: (want[s], got[s]) for s in want if nfd(want[s]) != nfd(got[s])}, {}, (rawi, ref, ch))
        # at least one case ran for each rāwī, and one under a non-default choice (khallad's)
        self.assertEqual({r for r, _, _ in ran}, {"warsh", "khallad"})
        self.assertEqual([r for r, c, _ in ran if c], ["khallad"])
        self.assertEqual([r for r, _ in refused], ["warsh"])   # (today the one refused is Warsh's non-default badal)


@spine
class Broken(unittest.TestCase):
    """Each check catches a broken input."""

    def test_tie_not_followed(self):
        rawi, ref, k, p = _tie()
        from mushaf_model.choices import of
        C = of(rawi, ref)
        v = list(C.avail[p])[1]
        followed = C.resolve({p: v}).selection[k]
        self.assertEqual(followed, v)
        C.tied = {}
        from mushaf_model.choices import Refused
        # The tie's own equality row refuses the selection that moves one key and not the other: with the tie broken
        # the selection is Refused (not read), and it names `k` at its own default, not at `v`.
        with self.assertRaises(Refused) as e:
            C.resolve({p: v})
        default = list(C.avail[k])[0]
        self.assertNotEqual(default, v)
        self.assertIn(f"'{k}': '{default}'", str(e.exception))
        self.assertIn(f"'{p}': '{v}'", str(e.exception))

    def test_refused_choice_accepted(self):
        rawi, ref, ch = _refused()
        from mushaf_model import relations
        from mushaf_model.choices import Refused, of
        R = relations.load()
        with mock.patch.object(type(R), "check", lambda self, *a, **kw: []):
            of(rawi, ref).resolve(ch)   # no refusal: the check is what refuses
        with self.assertRaises(Refused):
            of(rawi, ref).resolve(ch)

    def test_wrong_stop_form(self):
        rawi, ref = _stop_forms()
        from mushaf_model.choices import of
        C = of(rawi, ref)
        labs = [lab for lab, _ in C.forms]
        # The first form listed is the default reading's: what `resolve` reads with no choice of the stop.
        self.assertEqual(list(C.choices()["waqf"]), labs)
        self.assertEqual(C.resolve({}).waqf, labs[0])
        C.forms = list(reversed(C.forms))
        self.assertEqual(list(C.choices()["waqf"]), labs[::-1])
        self.assertNotEqual(list(C.choices()["waqf"])[0], C.resolve({}).waqf)   # the broken listing names another default
        self.assertEqual(list(of(rawi, ref).choices()["waqf"]), labs)   # (a fresh Choices is not the broken one)


if __name__ == "__main__":
    unittest.main()
