"""The facade (docs/usul-model.md §8, stage 1): mushaf_model/api.py answers the calls render/ and the pack build make on
mushaf_data.api.Mushaf from the model. The whole proof is `python3 tools/facade_parity.py` (every page of every rāwī,
each sūrah whole, a sample of choices); here a sample, and for each check a broken input it catches: a word's text, a
record, its marks, its value; marks left on a read without marks; a key's values, a key dropped, a tie, the slots;
a key added to choices() and the stop forms reversed; the stop word; the farsh texts; a switch; a key hidden that the
old engine shows; a reason whose condition does not hold; the old engine imported. No Arabic is typed here.
"""
import copy
import json
import subprocess
import sys
import unittest
from collections import Counter
from functools import lru_cache
from pathlib import Path
from unittest import mock

from mushaf_model.sources import SPINE

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


@lru_cache(maxsize=1)
def _old():
    from mushaf_data.api import Mushaf
    return Mushaf()


def _new():
    from mushaf_model.api import Mushaf
    return Mushaf()


@lru_cache(maxsize=1)
def _shared_new():
    return _new()


def _FP():
    import facade_parity as FP
    return FP


def _unnamed(diffs) -> list:
    return [d for d in diffs if d[0] is None]


@lru_cache(maxsize=None)
def _page(rawi: str, page: int) -> tuple:
    from render import page as P
    return P.page_span(rawi, P.page_lines(page))


@spine
class Page(unittest.TestCase):
    """Every call render makes on one page, equal or named: Warsh's page from 92 into 94 (a sūrah's end read on)."""

    def test_page_596(self):
        ref, stop = _page("warsh", 596)
        cnt = Counter()
        d = _FP().span_calls(_old(), _shared_new(), "warsh", ref, stop, cnt)
        self.assertEqual(_unnamed(d), [])
        named = Counter((x[0], x[1]) for x in d)
        # the old engine's sakt at 93:11:4 over the sūrah's end: a record in both reads, the key in prepare and choices
        for call in ("read", "read nomarks", "prepare", "choices"):
            self.assertIn(("sakt_mafsul:sura_end", call), named)
        for k in ("read spans", "read nomarks spans", "prepare spans", "choices spans", "stop_word calls",
                  "farsh_texts calls"):
            self.assertGreater(cnt[k], 0, k)


@spine
class Read(unittest.TestCase):
    """`read`: each field of a word and of a record compared; a broken facade output is unnamed."""

    REF = ("warsh", "2:1-10")

    def _diff(self, tamper, marks=True):
        rawi, ref = self.REF
        return _FP().read_diff(_old(), _shared_new(), rawi, ref, marks=marks, tamper=tamper)

    def test_equal(self):
        self.assertEqual(_unnamed(self._diff(None)), [])
        self.assertEqual(_unnamed(self._diff(None, marks=False)), [])

    def test_text(self):
        def t(ws):
            ws[3].text = ws[3].text + ws[3].text[-1]
        d = _unnamed(self._diff(t))
        self.assertTrue(any(x[2] == "word.text" for x in d), d)

    def test_record_dropped(self):
        def t(ws):
            w = next(w for w in ws if any(r.cat == "munfasil" for r in w.rules))
            w.rules = [r for r in w.rules if r.cat != "munfasil"]
        d = _unnamed(self._diff(t))
        self.assertTrue(any(x[2] == "rule old only" and x[4] == "munfasil" for x in d), d)

    def test_marks_moved(self):
        def t(ws):
            r = next(r for w in ws for r in w.rules if r.at)
            r.at = [{"slot": r.at[0]["slot"], "clusters": [c + 1 for c in r.at[0]["clusters"]]}] + r.at[1:]
        d = _unnamed(self._diff(t))
        self.assertTrue(any(x[2] == "rule.at" for x in d), d)

    def test_value(self):
        def t(ws):
            r = next(r for w in ws for r in w.rules if len(r.wujuh) > 1)
            r.chosen = list(r.wujuh)[-1] if r.chosen != list(r.wujuh)[-1] else list(r.wujuh)[0]
        d = _unnamed(self._diff(t))
        self.assertTrue(any(x[2] == "rule.chosen" for x in d), d)

    def test_marks_false(self):
        """A read without marks gives no rule letters but a farsh feature's; one left on is caught."""
        rawi, ref = self.REF
        ws = _shared_new().read(rawi, ref)
        self.assertTrue(all(r.at == [] for w in ws for r in w.rules if r.cat != "farsh_feature"))
        self.assertTrue(any(r.at for w in _shared_new().read(rawi, ref, marks=True) for r in w.rules))

        def t(ws):
            w, r = next((w, r) for w in ws for r in w.rules if r.cat != "farsh_feature")
            r.at = [{"slot": w.slot, "clusters": [0]}]
        d = _unnamed(self._diff(t, marks=False))
        self.assertTrue(any(x[1] == "read" and x[2] == "rule.at" for x in d), d)

    def test_copies(self):
        """The facade hands out copies: changing one read does not change the next."""
        rawi, ref = self.REF
        F = _shared_new()
        a = F.read(rawi, ref, marks=True)
        a[0].text = "x"
        a[0].rules.clear()
        b = F.read(rawi, ref, marks=True)
        self.assertNotEqual(b[0].text, "x")


@spine
class Prepare(unittest.TestCase):
    """`prepare`: the passage, the keys of `avail` and the ties."""

    REF = ("qalun", "18:1-10")   # (two ties: ibdal_sakin's finer cases)

    def _diff(self, tamper):
        rawi, ref = self.REF
        return _FP().prepare_diff(_old(), _shared_new(), rawi, ref, tamper=tamper)

    def test_equal(self):
        self.assertEqual(_unnamed(self._diff(None)), [])
        from mushaf_data.api import tied as old_tied
        from mushaf_model.api import tied
        p = _shared_new().prepare(*self.REF)
        self.assertTrue(tied(p.occs, p.avail))
        self.assertEqual(old_tied(p.occs, p.avail), tied(p.occs, p.avail))   # (the old function on the facade's occs)
        q = _old().prepare(*self.REF)
        self.assertEqual(len(q), len(p))   # (unpacks as the old 7-tuple)

    def test_values_reversed(self):
        def t(p):
            k = next(k for k, v in p.avail.items() if len(v) > 1)
            p.avail[k] = dict(reversed(list(p.avail[k].items())))
            return p
        d = _unnamed(self._diff(t))
        self.assertTrue(any(x[2] == "values" for x in d), d)

    def test_key_dropped(self):
        def t(p):
            k = next(k for k, v in p.avail.items() if len(v) > 1)
            del p.avail[k]
            return p
        d = _unnamed(self._diff(t))
        self.assertTrue(any(x[2] == "key old only" for x in d), d)

    def test_tie(self):
        def t(p):
            p.occs.tied = {}
            return p
        d = _unnamed(self._diff(t))
        self.assertTrue(any(x[2] == "tied" for x in d), d)

    def test_slots(self):
        def t(p):
            return p._replace(slots=p.slots[1:])
        d = _unnamed(self._diff(t))
        self.assertTrue(any(x[2] == "slots" for x in d), d)


def _stop_forms() -> tuple:
    from tests.test_model_choices import _stop_forms as sf
    return sf()


@spine
class Choices(unittest.TestCase):
    """`choices`, `stop_word`, `farsh_texts`, `switches`."""

    def test_key_added(self):
        rawi, ref = "warsh", "2:1-10"
        FP = _FP()
        prep = FP.prepare_diff(_old(), _shared_new(), rawi, ref)
        self.assertEqual(_unnamed(FP.choices_call_diff(_old(), _shared_new(), rawi, ref, None, prep)), [])

        def t(nc):
            return {**nc, "munfasil@2:4:1": {"qasr": []}}
        d = _unnamed(FP.choices_call_diff(_old(), _shared_new(), rawi, ref, None, prep, tamper=t))
        self.assertTrue(any(x[2] == "key new only" for x in d), d)

    def test_waqf_labels(self):
        rawi, ref = _stop_forms()
        FP = _FP()
        prep = FP.prepare_diff(_old(), _shared_new(), rawi, ref)
        self.assertEqual(_unnamed(FP.choices_call_diff(_old(), _shared_new(), rawi, ref, None, prep)), [])
        self.assertGreater(len(_shared_new().choices(rawi, ref)["waqf"]), 1)

        def t(nc):
            return {**nc, "waqf": dict(reversed(list(nc["waqf"].items())))}
        d = _unnamed(FP.choices_call_diff(_old(), _shared_new(), rawi, ref, None, prep, tamper=t))
        self.assertTrue(any(x[2] == "waqf labels" for x in d), d)

    def test_stop_word(self):
        rawi, ref = _stop_forms()
        FP = _FP()
        cnt = Counter()
        for given in (True, False):
            self.assertEqual(FP.stop_word_diff(_old(), _shared_new(), rawi, ref, None, cnt=cnt, given=given), [])
        self.assertEqual(cnt["stop_word words"], 2)
        d = FP.stop_word_diff(_old(), _shared_new(), rawi, ref, None, tamper=lambda t: t[:-1])
        self.assertEqual(len(_unnamed(d)), 1, d)

    def test_stop_word_faults(self):
        """A stop word the old engine writes with one of its known faults is named by that fault, with the fault's
        condition tested at the word (`_fault`): Hishām's 99:8:6 read whole (fault:span_end, the listed rule left off
        the span's last word) and Khalaf's page 420 (fault:ghunna_alif, the stop word's first letter not doubled after
        a fatḥ tanwīn written before its alif). Where the condition is taken away the difference is unnamed: the old
        engine's text read on made another; the ghunnah's hit before the word removed; a doubled first letter planted
        on a stop word with no such neighbour."""
        FP = _FP()
        cases = (("hisham", "99", None, "fault:span_end"), ("khalaf_an_hamzah",) + _page("khalaf_an_hamzah", 420)
                 + ("fault:ghunna_alif",))
        for rawi, ref, stop, why in cases:
            d = FP.stop_word_diff(_old(), _new(), rawi, ref, stop)
            self.assertEqual([x[0] for x in d], [why], (rawi, ref))
        with mock.patch.object(_FP().MP, "_read_on", lambda *a: "x"):
            d = FP.stop_word_diff(_old(), _new(), "hisham", "99", None)
        self.assertEqual(len(_unnamed(d)), 1, d)
        rawi, ref, stop, _ = cases[1]
        F = _new()
        R = F.run(rawi, ref, {}, stop)
        R.hits = [h for h in R.hits if h.rule != "ghunna"]
        self.assertEqual(len(_unnamed(FP.stop_word_diff(_old(), F, rawi, ref, stop))), 1)
        rawi, ref = _stop_forms()
        d = FP.stop_word_diff(_old(), _new(), rawi, ref, None, tamper=lambda t: t[0] + "ّ" + t[1:])
        self.assertEqual(len(_unnamed(d)), 1, d)

    def test_farsh_texts(self):
        from mushaf_model.choices import of
        rawi = "warsh"
        slots = [k[6:] for k in of(rawi, "39:38").farsh]
        self.assertTrue(slots)
        FP = _FP()
        F = _new()
        self.assertEqual(FP.farsh_texts_diff(_old(), F, rawi, slots), [])
        real = F.farsh_texts
        with mock.patch.object(F, "farsh_texts", lambda r, s: dict(reversed(list(real(r, s).items())))):
            self.assertEqual(len(_unnamed(FP.farsh_texts_diff(_old(), F, rawi, slots))), len(slots))

    def test_switches(self):
        from mushaf_model.choices import of
        rawi, ref = "warsh", "2:1-10"
        sw = _old().switches(rawi, ref)

        def accepted(ch):
            try:
                return bool(sw(ch))
            except ValueError:
                return False
        ch = next(c for k, v in of(rawi, ref).choices().items() for x in list(v)[1:] for c in [{k: x}] if accepted(c))
        FP = _FP()
        F = _new()
        cnt = Counter()
        self.assertEqual(FP.switches_diff(_old(), F, rawi, ref, ch, {}, cnt=cnt), [])
        self.assertEqual(cnt["switches calls"], 1)
        real = F.switches

        def broken(r, rf, stop=None):
            sw = real(r, rf, stop)
            return lambda c: {**sw(c), "2:1:1": "x"}
        with mock.patch.object(F, "switches", broken):
            d = _unnamed(FP.switches_diff(_old(), F, rawi, ref, ch, {}))
        self.assertTrue(any(x[2] == "slot" and x[3] == "2:1:1" for x in d), d)


@spine
class Hide(unittest.TestCase):
    """HIDE: a multi-valued key the model asks where the old engine has none is out of choices() and prepare, a choice
    of it ignored; hidden where the old engine has the key, the comparison says so."""

    REF = ("qalun", "93:5")   # (the āyah alone: a munfaṣil on its last word read at the stop)

    def test_hidden(self):
        from mushaf_model.api import hidden
        F = _new()
        rawi, ref = self.REF
        self.assertEqual(hidden(F.choices_of(rawi, ref)), {"munfasil": "munfasil:stop"})
        self.assertNotIn("munfasil", F.choices(rawi, ref))
        self.assertNotIn("munfasil", F.prepare(rawi, ref).avail)
        self.assertIn("munfasil", F.choices_of(rawi, ref).avail)   # (the model still asks it)
        # a choice of it is ignored, as the old engine ignores a key the span lacks
        F.read(rawi, ref, {"munfasil": "not a value"})
        cnt = Counter()
        d = _FP().prepare_diff(_old(), F, rawi, ref, cnt=cnt)
        self.assertEqual(_unnamed(d), [])
        self.assertEqual(cnt["hide:munfasil:stop as munfasil:stop"], 1)

    def test_unhidden(self):
        """With HIDE empty the key is shown: a key the old engine lacks, still named by prepare."""
        from mushaf_model import api
        rawi, ref = self.REF
        with mock.patch.dict(api.HIDE, clear=True):
            F = _new()
            self.assertIn("munfasil", F.choices(rawi, ref))
            d = _FP().prepare_diff(_old(), F, rawi, ref)
        self.assertEqual(_unnamed(d), [])
        self.assertTrue(any(x[0] == "munfasil:stop" and x[2] == "key new only" for x in d), d)

    def test_seam_is_the_touched_letter(self):
        """munfasil:hamzatayn_kal hides only a munfaṣil on the letter hamzatayn_kal touched (7:34:5), not the inner
        munfaṣil of the hāʾ al-tanbīh on the seam's word (25:17:12), which the old engine shows; broken input: the
        condition widened back to any hamzatayn_kal hit on the word or the next hides it, and prepare_diff says the old
        engine has it."""
        from mushaf_model import api
        F = _new()
        self.assertEqual(api.hidden(F.choices_of("qalun", "7:34")), {"munfasil": "munfasil:hamzatayn_kal"})
        self.assertIn("munfasil", F.prepare("qalun", "25:17").avail)
        self.assertEqual(_unnamed(_FP().prepare_diff(_old(), F, "qalun", "25:17")), [])
        wide = [("munfasil:hamzatayn_kal", lambda C, s: api._hits_on(C, s.i, ("hamzatayn_kal",), near=(0, 1),
                                                                      touched=True))]
        with mock.patch.dict(api.HIDE, {"munfasil": wide}):
            F = _new()
            self.assertNotIn("munfasil", F.prepare("qalun", "25:17").avail)
            d = _unnamed(_FP().prepare_diff(_old(), F, "qalun", "25:17"))
        self.assertTrue(any(x[2] == "hidden key" and x[5] == "the old engine has it" for x in d), d)

    def test_hidden_where_old_has_it(self):
        from mushaf_model import api
        rawi, ref = "qalun", "2:1-10"
        with mock.patch.dict(api.HIDE, {"munfasil": [("everywhere", lambda C, s: True)]}):
            F = _new()
            self.assertNotIn("munfasil", F.choices(rawi, ref))
            d = _unnamed(_FP().prepare_diff(_old(), F, rawi, ref))
        self.assertTrue(any(x[2] == "hidden key" and x[5] == "the old engine has it" for x in d), d)


@spine
class VariantData(unittest.TestCase):
    """A farsh word whose text is on variants.problems (Ibn Wardān's second text at 39:56:4, idah 353) is read bare and
    its text difference named variant_data. Broken input: the same run with Span.nodata empty, the text unnamed."""

    def test_text_named_and_broken(self):
        from mushaf_model import span as SP
        FP, F = _FP(), _new()
        k = list(SP.texts("ibn_wardan", "39:56:4"))[1]
        args = ("ibn_wardan", "39:56", None, {"farsh:39:56:4": k})
        d = FP.read_diff(_old(), F, *args)
        self.assertIn(("variant_data", "word.text", "39:56:4"), [(x[0], x[2], x[3]) for x in d])
        self.assertEqual(_unnamed(d), [])
        with mock.patch.object(SP.Span, "nodata", property(lambda self: {})):   # (F's run is cached: the reason only)
            d = FP.read_diff(_old(), F, *args)
        self.assertIn((None, "word.text", "39:56:4"), [(x[0], x[2], x[3]) for x in d])


@spine
class FarshHafsValue(unittest.TestCase):
    """at:farsh_hafs_value: al-Dūrī's munfaṣil tawassuṭ (Ḥafṣ's value) on the farsh word 11:69:3, typed without
    the madd sign: the old marks the alif, the model nothing. Broken input: Ḥafṣ's reading without the site (the
    condition at the word fails), and the difference is unnamed."""

    def test_named_and_broken(self):
        from mushaf_model import records
        FP, F, choice = _FP(), _new(), {"munfasil": "tawassut"}
        d = [x for x in FP.read_diff(_old(), F, "duri_abuamr", "11:69", None, choice) if x[2] == "rule.at"]
        self.assertEqual([(x[0], x[3], x[4]) for x in d], [("at:farsh_hafs_value", "11:69:3", "munfasil")])
        with mock.patch.object(records, "hafs_sites", lambda *a, **k: set()):   # (F's run is cached: the reason only)
            d = [x for x in FP.read_diff(_old(), F, "duri_abuamr", "11:69", None, choice) if x[2] == "rule.at"]
        self.assertEqual([(x[0], x[3]) for x in d], [(None, "11:69:3")])


@spine
class Reasons(unittest.TestCase):
    """The key-level sakt_mafsul:sura_end holds only on a sūrah's last word read on into the next."""

    def test_sura_end(self):
        FP = _FP()
        F = _shared_new()
        d = ("key old only", "sakt_mafsul", ["none"], ["93:11:4"])
        ref, stop = _page("warsh", 596)
        self.assertEqual(FP.key_reason(d, F.choices_of("warsh", ref, stop)), "sakt_mafsul:sura_end")
        self.assertIsNone(FP.key_reason(d, F.choices_of("warsh", "93")))          # (at its stop: sūrah 93 whole)
        d2 = ("key old only", "sakt_mafsul", ["none"], ["93:10:1"])
        self.assertIsNone(FP.key_reason(d2, F.choices_of("warsh", ref, stop)))    # (inside the sūrah)


@spine
class SuraEndUnjoined(unittest.TestCase):
    """Stage 4 (docs/history-usul-model.md, "Stage 4", part 1): a sūrah's last word read on into the next sūrah (`stop=False`,
    checks.api's mode) is not joined to it (rules.Ctx.sura_end; decisions.md, «no connection» between two sūrahs):
    20:135:11 keeps the imālah of the ruʾūs as at its end (the alif drops before the next sūrah's sākin only in waṣl,
    wafi 155), and Warsh's ṣilah of 47:38:29, which only a hamzah calls (wafi 52), does not come; the ṣilah before a
    mutaḥarrik stays (al-Bazzī). Broken input: `Ctx.sura_end` never true brings back the imālah's drop and Warsh's
    ṣilah without its madd, a form no wajh reads."""

    @staticmethod
    def _word(m, rawi, ref, slot, stop):
        return next(w for w in m.read(rawi, ref, stop=stop) if w.slot == slot)

    def _check(self, m):
        for rawi in ("duri_abuamr", "susi", "warsh"):
            on, end = (self._word(m, rawi, "20:135", "20:135:11", s) for s in (False, True))
            self.assertEqual(on.text, end.text, rawi)
            self.assertEqual([r.cat for r in on.rules], ["imala_ras_ay"], rawi)
        on, end = (self._word(m, "warsh", "47:38", "47:38:29", s) for s in (False, True))
        self.assertEqual(on.text, end.text)
        self.assertNotIn("silah_mim_hamza", [r.cat for r in on.rules])
        bazzi = self._word(m, "bazzi", "47:38", "47:38:29", False)
        self.assertEqual([r.cat for r in bazzi.rules], ["silah_mim"])
        self.assertNotEqual(bazzi.text, self._word(m, "bazzi", "47:38", "47:38:29", True).text)   # (the ṣilah stays)

    def test_unjoined(self):
        self._check(_new())

    def test_broken(self):
        from mushaf_model import records, rules
        with mock.patch.object(rules.Ctx, "sura_end", property(lambda self: False)), records.fresh():
            with self.assertRaises(AssertionError):
                self._check(_new())
            m = _new()
            self.assertEqual([r.cat for r in self._word(m, "susi", "20:135", "20:135:11", False).rules],
                             ["imala_wasl_sakin"])
            self.assertIn("silah_mim_hamza", [r.cat for r in self._word(m, "warsh", "47:38", "47:38:29", False).rules])


@spine
class Standalone(unittest.TestCase):
    """The facade reads with the old engine unimportable, and refuses what it does not model."""

    CODE = ("import json, sys; from tests.model_no_old_engine import NoOldEngine; sys.meta_path.insert(0, NoOldEngine());"
            " {extra} from mushaf_model.api import Mushaf; m = Mushaf();"
            " print(json.dumps([[w.slot, w.text, [r.cat for r in w.rules]] for w in m.read('warsh', '1:1-3', marks=True)]))")

    def _run(self, extra=""):
        return subprocess.run([sys.executable, "-c", self.CODE.format(extra=extra)], cwd=ROOT, capture_output=True,
                              text=True)

    def test_without_old_engine(self):
        r = self._run()
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        want = [[w.slot, w.text, [x.cat for x in w.rules]] for w in _old().read("warsh", "1:1-3", marks=True)]
        self.assertEqual(got, want)
        # broken: a module that imports the old engine fails there
        r = self._run("import mushaf_data.api;")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("the old engine is not importable here", r.stderr)

    def test_no_import_in_source(self):
        """No import of mushaf_data in api.py's code (tests/test_model_text.py's check, for the facade; a planted one
        is caught)."""
        import re

        def imports(src: str) -> list[str]:
            code = re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", src)
            return re.findall(r"^\s*(?:from|import)\s+mushaf_data\b.*$", code, re.M)
        self.assertEqual(imports((ROOT / "mushaf_model" / "api.py").read_text(encoding="utf-8")), [])
        self.assertTrue(imports('def f():\n    """x"""\n    from mushaf_data.api import tied\n'))

    def test_unmodelled(self):
        from mushaf_model.api import Mushaf
        for kw in ({"edition": "kubra"}, {"farsh": "budur"}, {"options": ("x",)}):
            with self.assertRaises(ValueError):
                Mushaf(**kw)

    def test_places(self):
        self.assertEqual(_FP().places_diff(), [])
        with mock.patch("mushaf_model.api._places", lambda: copy.deepcopy(_old().places)[1:]):
            self.assertEqual(len(_unnamed(_FP().places_diff())), 1)


if __name__ == "__main__":
    unittest.main()
