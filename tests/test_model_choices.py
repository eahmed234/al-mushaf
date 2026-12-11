"""The model's choices (docs/history-usul-model.md, "Stage 0, part 3a"): mushaf_model/choices.py, a passage's choice keys with
their values in order and cites, the ties, the `farsh:` keys and the stop forms (Mushaf.choices / Mushaf.prepare's
`avail`), and the choice read under a (partial) choice: defaults, tied keys following their parent, a value refused, a
selection taḥrīr refuses (Mushaf.read's ValueError), the stop form chosen. The whole proof is `python3
tools/model_parity.py --part choices` (every rāwī: each sūrah, each page as the render reads it, each āyah alone, a
sample of non-default choices); here a sample, and for each check a broken input it catches: a key dropped, a key's
values reversed, a default from the wrong row, a tie not followed, a refused choice accepted, the wrong stop form. And
the parity's `--choices model` gives what `--choices old` gives. No Arabic is typed here; the places are found from the
data.
"""
import sys
import unittest
from functools import lru_cache
from pathlib import Path
from unittest import mock

from mushaf_data.paths import SPINE

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


@lru_cache(maxsize=1)
def _mushaf():
    from mushaf_data.api import Mushaf
    return Mushaf()


def _unnamed(diffs, C) -> list:
    import model_parity as MP
    return [d for d in diffs if MP.choice_reason(d, C) is None]


def _diff(rawi, ref, stop=None, C=None):
    import model_parity as MP
    return MP.choices_diff(_mushaf(), rawi, ref, stop, C=C)


def _resolve(rawi, ref, choice, C=None):
    import model_parity as MP
    from collections import Counter
    return MP.resolve_diff(_mushaf(), rawi, ref, None, choice, Counter(), C=C)


@lru_cache(maxsize=None)
def _tie() -> tuple:
    """(rāwī, āyah, tied key, its parent) of the first tie whose parent offers more than one value, in an āyah read alone
    where the parent's second value is read (the old engine's)."""
    from mushaf_data.api import tied
    from mushaf_data.ruwat import RUWAT
    from mushaf_data.spine import words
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
    """(rāwī, āyah, choice) of the first single non-default value the old engine's taḥrīr refuses."""
    import model_parity as MP
    m = _mushaf()
    for rawi in ("warsh", "khallad"):
        for ref, ch in MP._resolve_samples(m, rawi, [1, 2], 2):
            try:
                m.read(rawi, ref, ch)
            except ValueError as e:
                if "taḥrīr" in str(e):
                    return rawi, ref, ch
    raise AssertionError("no refused choice")


@lru_cache(maxsize=None)
def _stop_forms() -> tuple:
    """(rāwī, āyah) of the first stop word with more than one form (the old engine's)."""
    from mushaf_data.spine import words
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


@lru_cache(maxsize=None)
def _wrong_row() -> tuple:
    """(rāwī, sūrah, key) of a key whose first site's statement is a place or listed row whose values differ from the
    key's case statement's for the rāwī (the row read there matters), a key the old engine has too (not a badal site
    of the model's alone, as Isrāʾīl's at 2:40:2: badal:waw_ya)."""
    from mushaf_model.choices import of
    from mushaf_model.statements import load
    S = load()
    m = _mushaf()
    for rawi in ("warsh", "qalun", "duri_abuamr"):
        for s in range(1, 8):
            C = of(rawi, str(s))
            old = m.choices(rawi, str(s))
            for x in C.sites:
                st = x.answer.statement or {}
                if st.get("kind") in ("place", "listed") and x.answer.key in C.avail and x.answer.key in old:
                    case = S.resolve(rawi, x.answer.base, None)   # (no slot: the case statement's)
                    if list(case.values) != list(C.avail[x.answer.key]):
                        return rawi, str(s), x.answer.key, list(case.values)
    raise AssertionError("no key read from a place or listed row")


@spine
class Equal(unittest.TestCase):
    """The model's choices are the old engine's (or differ under a named reason) on a sample."""

    SPANS = (("warsh", "2:1-10", None), ("khallad", "2:13", None), ("hisham", "2:1-30", None), ("qalun", "18", None),
             ("susi", "1", None), ("bazzi", "24:32-24:36", False), ("khalaf_an_hamzah", "2:19", None))

    def test_spans(self):
        from mushaf_model.choices import of
        for rawi, ref, stop in self.SPANS:
            C = of(rawi, ref, stop)
            self.assertEqual(_unnamed(_diff(rawi, ref, stop, C), C), [], (rawi, ref))

    def test_tie_followed(self):
        rawi, ref, k, p = _tie()
        from mushaf_model.choices import of
        C = of(rawi, ref)
        self.assertEqual(C.tied.get(k), p)
        v = list(C.avail[p])[1]
        self.assertEqual(C.resolve({p: v}).selection[k], v)
        self.assertEqual(_resolve(rawi, ref, {p: v}, C), [])

    def test_refused(self):
        from mushaf_model.choices import Refused, of
        rawi, ref, ch = _refused()
        with self.assertRaises(Refused) as e:
            of(rawi, ref).resolve(ch)
        self.assertTrue(str(e.exception).startswith("taḥrīr: "), e.exception)
        self.assertTrue(e.exception.rows)
        self.assertEqual(_resolve(rawi, ref, ch), [])

    def test_value_not_offered(self):
        from mushaf_model.choices import of
        C = of("warsh", "2:1-10")
        k = next(k for k, v in C.avail.items() if len(v) > 1)
        with self.assertRaises(ValueError) as e:
            C.resolve({k: "no_such_value"})
        self.assertIn("here; has", str(e.exception))
        self.assertEqual(_resolve("warsh", "2:1-10", {k: "no_such_value"}, C), [])

    def test_stop_forms(self):
        rawi, ref = _stop_forms()
        from mushaf_model.choices import of
        C = of(rawi, ref)
        labs = list(_mushaf().choices(rawi, ref)["waqf"])
        self.assertEqual([lab for lab, _ in C.forms], labs)
        for lab in labs:
            self.assertEqual(_resolve(rawi, ref, {"waqf": lab}, C), [], lab)
        with self.assertRaises(ValueError):
            C.resolve({"waqf": "no_such_form"})

    def test_read(self):
        """choices.read gives the old engine's text, a non-default choice included."""
        import model_parity as MP
        from mushaf_model.choices import of, read
        m = _mushaf()
        for rawi, ref in (("warsh", "2:1-7"), ("khallad", "2:1-7")):
            C = of(rawi, ref)
            k = next(k for k, v in C.choices().items() if len(v) > 1 and not k.startswith("farsh:"))
            for ch in ({}, {k: list(C.avail[k])[1]}):
                try:
                    old = {w.slot: w.text for w in m.read(rawi, ref, ch)}
                except ValueError:
                    continue
                new = dict(read(rawi, ref, ch))
                self.assertEqual({s: (old[s], new[s]) for s in old
                                  if MP.status(old[s], new[s]) not in ("equal", "order")}, {}, (rawi, ref, ch))


@spine
class Broken(unittest.TestCase):
    """Each check catches a broken input."""

    def test_key_dropped(self):
        from mushaf_model.choices import of
        C = of("warsh", "2:1-10")
        k = next(iter(C.avail))
        C.avail = {x: v for x, v in C.avail.items() if x != k}
        self.assertIn(("key old only", k), [d[:2] for d in _diff("warsh", "2:1-10", C=C)])

    def test_values_reversed(self):
        from mushaf_model.choices import of
        C = of("warsh", "2:1-10")
        k = next(k for k, v in C.avail.items() if len(v) > 1)
        C.avail = {**C.avail, k: dict(reversed(list(C.avail[k].items())))}
        kinds = [d[0] for d in _diff("warsh", "2:1-10", C=C)]
        self.assertIn("values", kinds)
        self.assertTrue({"default selection", "default refused"} & set(kinds), kinds)

    def test_default_from_the_wrong_row(self):
        rawi, ref, k, case_values = _wrong_row()
        from mushaf_model.choices import of
        C = of(rawi, ref)
        C.avail = {**C.avail, k: {v: [] for v in case_values}}
        self.assertIn("values", [d[0] for d in _diff(rawi, ref, C=C)])

    def test_tie_not_followed(self):
        rawi, ref, k, p = _tie()
        from mushaf_model.choices import of
        C = of(rawi, ref)
        C.tied = {}
        self.assertIn("tied", [d[0] for d in _diff(rawi, ref, C=C)])
        v = list(C.avail[p])[1]
        self.assertTrue(_resolve(rawi, ref, {p: v}, C))

    def test_refused_choice_accepted(self):
        rawi, ref, ch = _refused()
        from mushaf_model import relations
        R = relations.load()
        with mock.patch.object(type(R), "check", lambda self, *a, **kw: []):
            self.assertEqual([d[0] for d in _resolve(rawi, ref, ch)], ["refusal"])

    def test_wrong_stop_form(self):
        rawi, ref = _stop_forms()
        from mushaf_model.choices import of
        C = of(rawi, ref)
        C.forms = list(reversed(C.forms))
        self.assertIn("waqf labels", [d[0] for d in _diff(rawi, ref, C=C)])
        from mushaf_model import choices as MC
        real = MC.stop_forms
        with mock.patch.object(MC, "stop_forms", lambda *a: list(reversed(real(*a)))):
            self.assertIn("default stop form", [d[0] for d in _diff(rawi, ref)])

    def test_reason_whose_condition_does_not_hold(self):
        """A difference that matches a reason only by its key's name is unnamed: munfaṣil new only where no
        hamzatayn_kal is at the word, a one-value key one engine has alone where its condition is absent."""
        import model_parity as MP
        from mushaf_model.choices import of
        C = of("susi", "2:31")   # (al-Sūsī's hamzatayn_kal across words; part 3a's munfasil:hamzatayn_kal)
        seam = next(C.span.all[h.word] for h in C.hits if h.rule == "hamzatayn_kal" and h.touched)
        d = ("key new only", "munfasil", ["qasr", "tawassut"], [seam])
        self.assertEqual(MP.choice_reason(d, C), "munfasil:hamzatayn_kal")
        C.hits = [h for h in C.hits if h.rule != "hamzatayn_kal"]
        self.assertIsNone(MP.choice_reason(d, C))
        C = of("warsh", "2:1-10")
        plain = next(s for s in C.span.all if not MP.SILAH_WRITTEN.search(dict(C.span.texts).get(s, "")))
        self.assertIsNone(MP.choice_reason(("key new only", "silah_ha_mutaharrik", ["silah"], [plain]), C))
        self.assertIsNone(MP.choice_reason(("key old only", "sakt_mafsul", ["none"], [C.span.all[0]]), C))

    def test_sakt_sura_end(self):
        """The old engine's sakt_mafsul key on a sūrah's last word, on a page read on into the next sūrah (93:11:4 on
        the page into 94; the model joins no sūrah to the next): named sakt_mafsul:sura_end, for a rāwī with one value
        and for Khalaf's two. Broken: unnamed on a word inside the sūrah, on the same word at its stop (sūrah 93 read
        whole), and as a key new only."""
        import model_parity as MP
        from render import page as P
        from mushaf_model.choices import of
        p = next(p for p in range(590, 605) if "94:1:1" in {w for ws in P.text_words(P.page_lines(p)) for w in ws})
        for rawi in ("hafs", "khalaf_an_hamzah"):
            ref, stop = P.page_span(rawi, P.page_lines(p))
            C = of(rawi, ref, stop=stop)
            ds = [d for d in MP.choices_diff(_mushaf(), rawi, ref, stop, C=C) if d[1] == "sakt_mafsul"]
            self.assertEqual([(d[0], d[3]) for d in ds], [("key old only", ["93:11:4"])], rawi)
            self.assertEqual(MP.choice_reason(ds[0], C), "sakt_mafsul:sura_end")
            self.assertIsNone(MP.choice_reason((ds[0][0], "sakt_mafsul", ds[0][2], ["93:11:3"]), C))
            self.assertIsNone(MP.choice_reason(("key new only", "sakt_mafsul", ds[0][2], ["93:11:4"]), C))
            self.assertIsNone(MP.choice_reason(ds[0], of(rawi, "93")))


@spine
class Modes(unittest.TestCase):
    """The parity's compare gives the same under `--choices model` as under `--choices old`."""

    def test_compare(self):
        import os
        import model_parity as MP
        m = _mushaf()
        cases = (("warsh", "2:1-7", {}), ("khallad", "2:1-7", {}), (*_refused()[:2], {}),
                 ("khallad", _stop_forms()[1], {"waqf": list(m.choices(*_stop_forms())["waqf"])[-1]}))
        got = {}
        for mode in ("old", "model"):
            with mock.patch.dict(os.environ, {MP.CHOICES_ENV: mode}):
                got[mode] = [MP.compare(m, rawi, ref, ch) for rawi, ref, ch in cases]
        self.assertEqual(got["model"], got["old"])


if __name__ == "__main__":
    unittest.main()
