"""The run-time model without the old engine (docs/history-usul-model.md, "Before the swap, part 2"): no run-time module
imports `mushaf_data`'s engine; the copies of the shared helpers and loaders (mushaf_model/text.py, sources.py) equal their
base originals; and a fresh interpreter where `mushaf_data` cannot be imported reads passages end to end, its text, sites,
passage, choices and records equal the in-process model's. No Arabic and no place is typed here.
"""
import json
import re
import subprocess
import sys
import unittest
from functools import lru_cache
from pathlib import Path
from unittest import mock

from mushaf_data.paths import SPINE

ROOT = Path(__file__).resolve().parents[1]
spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")

RUNTIME = ("base", "base_tags", "decode", "segments", "write", "signs", "variants", "rules", "shape", "hamz", "idgham",
           "imala", "waqf", "statements", "relations", "text", "sources", "patterns", "span", "choices",
           "records", "api")
PARTS = 8   # the spine's comparison in this many tests (the runner runs them in parallel)


@lru_cache(maxsize=1)
def _spine() -> dict:
    from mushaf_data.spine import words
    return words()


class Imports(unittest.TestCase):
    def test_runtime_modules_import_no_old_engine(self):
        """No run-time module has an import of mushaf_data in its code (docstrings and comments may name it); a module
        that had one is caught."""
        def imports(src: str) -> list[str]:
            code = re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", src)
            return re.findall(r"^\s*(?:from|import)\s+mushaf_data\b.*$", code, re.M)
        for m in RUNTIME:
            self.assertEqual(imports((ROOT / "mushaf_model" / f"{m}.py").read_text(encoding="utf-8")), [], m)
        self.assertTrue(imports('def f():\n    """x"""\n    from mushaf_data.spine import words\n'))

    def test_tags_name_no_rawi_and_no_place(self):
        """The tags' code (base.py, patterns.py, text.py) names no rāwī and no place: places are data (tags.yaml,
        lexicon.yaml's `only_at`). The old imala_excluded's place in code is caught."""
        import inspect
        from mushaf_model import base, patterns, text
        from tests.test_model_hamz import offences
        for mod in (base, patterns, text):
            self.assertEqual(offences(inspect.getsource(mod)), [], mod.__name__)
        self.assertTrue(offences('    if k == "x":\n        return word_id.startswith("24:21:")\n'))


class Copies(unittest.TestCase):
    """Each copy equals the shared base's original (and a broken copy is caught)."""

    def test_constants(self):
        from mushaf_data import ruwat, text as OT
        from mushaf_model import sources, text as T
        self.assertEqual((T.TATWEEL, T._RANK), (OT.TATWEEL, OT._RANK))
        self.assertEqual(sources.RUWAT, ruwat.RUWAT)
        self.assertNotEqual(sources.RUWAT[::-1], ruwat.RUWAT)

    @spine
    def test_text_helpers(self):
        from mushaf_data import text as OT
        from mushaf_model import text as T
        from tools import book
        W = _spine()
        for w in W.values():
            self.assertEqual(T.clusters(w), OT.clusters(w))
            self.assertEqual(T.normalize(w), OT.normalize(w))
            self.assertEqual(T.fold(w), book.fold(w))
        with mock.patch.object(T, "_MARKS", re.compile("[ً-ٟ]")):   # (a narrower mark class)
            self.assertTrue(any(T.fold(w) != book.fold(w) for w in W.values()))

    @spine
    def test_loaders(self):
        from mushaf_data import spine as OS
        from mushaf_model import sources
        self.assertEqual(sources.words(), OS.words())
        self.assertEqual(len(sources.words()), 77430)
        self.assertEqual(sources.passage(), OS.passage())
        item = {"clusters": [{"cps": "U+0628 U+064E"}]}
        with mock.patch.object(sources, "normalize", lambda w: w[::-1]):   # (a broken normalisation)
            self.assertNotEqual(sources.normalize(sources._text(item)), OS.normalize(OS._text(item)))

    @spine
    def test_group_key(self):
        from mushaf_data.farsh_features import group_key
        from mushaf_model import sources
        from mushaf_model.variants import group_key as gk
        groups = [g for e in sources.farsh_texts().values() for g in e.get("groups") or [] if g.get("text")]
        self.assertTrue(any(g.get("feature") for g in groups))
        for g in groups:
            self.assertEqual(gk(g), group_key(g))
        g = next(g for g in groups if g.get("feature"))
        self.assertNotEqual(gk({**g, "feature": {**g["feature"], "at": g["feature"]["at"] + 1}}), group_key(g))


def _choice_reads() -> list[tuple[str, str, str, dict]]:
    """(what, rāwī, ref, choice) for WithoutTheOldEngine: found from the data (tests/test_model_choices)."""
    from mushaf_model.api import Mushaf
    from tests.test_model_choices import _refused, _stop_forms, _tie
    m = Mushaf()
    nd = next((k, list(v)[1]) for k, v in m.choices("warsh", "2:1-7").items()
              if len(v) > 1 and not k.startswith("farsh:") and _reads(m, "warsh", "2:1-7", {k: list(v)[1]}))
    rawi, ref, _, p = _tie()
    pv = list(m.prepare(rawi, ref).avail[p])[1]
    sr, sref = _stop_forms()
    return [("non-default", "warsh", "2:1-7", dict([nd])), ("tied", rawi, ref, {p: pv}),
            ("refused", *_refused()), ("stop form", sr, sref, {"waqf": list(m.choices(sr, sref)["waqf"])[-1]})]


def _reads(m, rawi, ref, ch) -> bool:
    try:
        m.read(rawi, ref, ch)
        return True
    except ValueError:
        return False


@spine
class WithoutTheOldEngine(unittest.TestCase):
    """A fresh interpreter in which mushaf_data cannot be imported imports every run-time module and reads passages
    (tests/model_no_old_engine.py): its text, the sites of the three madd keys that change no text (madd_arid, lin_hamz,
    madd_lazim_haraka; 3:1, the opening letters before the name Allāh; 7:20-22, listed līn of Warsh), the passage, the
    choices, the records and the validity are the in-process model's."""

    # (the last four: a slot added for al-Bazzī, a slot empty for Qālūn, a farsh khulf of Hishām at a stop he chooses a
    # stop form on, and one of Warsh: data/spine/slots.yaml and data/farsh_text; docs/history-usul-model.md, "Stage 0, part 2")
    READS = ("warsh:2:1-7", "susi:1", "khallad:2:1-7", "warsh:3:1-3", "warsh:2:106", "warsh:7:20-22", "bazzi:9:100",
             "qalun:40:26", "hisham:6:80", "warsh:39:38")

    @classmethod
    def setUpClass(cls):
        cls.CHOICE_READS = _choice_reads()
        # the rule records (docs/history-usul-model.md, "Stage 0, part 3b"): defaults, a non-default value, a refusal and a stop
        # form of a waqf rāwī (the choice reads'), and a span with differences under reasons (warsh 2:1-7)
        cls.RECORD_READS = [("default", "susi", "1", {}), ("default", "hisham", "2:1-5", {}),
                            ("reasons", "warsh", "2:1-7", {})] + \
            [(w, r, ref, ch) for w, r, ref, ch in cls.CHOICE_READS if w != "tied"]
        out = subprocess.run([sys.executable, "-m", "tests.model_no_old_engine", *cls.READS,
                              *(f"{r}:{ref}@{json.dumps(ch, ensure_ascii=False)}" for _, r, ref, ch in cls.CHOICE_READS),
                              *(f"+{r}:{ref}@{json.dumps(ch, ensure_ascii=False)}" for _, r, ref, ch in cls.RECORD_READS)],
                             cwd=ROOT, capture_output=True, text=True, check=True)
        cls.got = json.loads(out.stdout)

    def test_no_module_of_the_old_engine(self):
        self.assertEqual(self.got["old_engine_loaded"], [])
        self.assertEqual(self.got["modules"], [f"mushaf_model.{m}" for m in RUNTIME])

    def test_the_finder_refuses(self):
        code = ("import sys; from tests.model_no_old_engine import NoOldEngine; sys.meta_path.insert(0, NoOldEngine()); "
                "import mushaf_data.spine")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("not importable", out.stderr)

    def test_text_is_the_models(self):
        from mushaf_model.api import Mushaf
        m = Mushaf()
        for arg in self.READS:
            rawi, _, ref = arg.partition(":")
            want = {w.slot: w.text for w in m.read(rawi, ref)}
            self.assertEqual(self.got[arg]["text"], want, arg)
            self.assertTrue(any(want[s] != base for s, base in _spine().items() if s in want), arg)   # (not Ḥafṣ's text)
        broken = dict(self.got["warsh:2:1-7"]["text"])
        slot = next(iter(broken))
        broken[slot] += "x"
        self.assertNotEqual(broken, {w.slot: w.text for w in m.read("warsh", "2:1-7")})

    def test_madd_key_sites(self):
        from mushaf_model.api import Mushaf
        m = Mushaf()
        seen = set()
        for arg in self.READS:
            rawi, _, ref = arg.partition(":")
            keys = set(m.choices(rawi, ref))
            for slot, k, values in self.got[arg]["sites"]:
                self.assertIn(k, keys, (arg, slot))
                self.assertEqual(list(m.choices(rawi, ref)[k]), values, (arg, slot))
            seen |= {k for _, k, _ in self.got[arg]["sites"]}
        self.assertTrue({"madd_arid", "lin_hamz", "madd_lazim_haraka"} <= {k.split("@")[0] for k in seen}, seen)
        self.assertTrue(any(k.startswith("lin_hamz@") for k in seen), seen)   # (a listed place's own key)

    def test_passage(self):
        """The passage read with the old engine refused (mushaf_model/span.py) is the in-process one: the slots (an added
        one, an empty one dropped), the stop and stop word, the `farsh:` keys with their values in order, the group read
        by default, and the farsh word's text under each non-default value read on its own."""
        from mushaf_model import span as S
        from mushaf_model.api import Mushaf
        from mushaf_data.farsh_features import group_key
        m = Mushaf()
        added = empty = khulf = 0
        for arg in self.READS:
            rawi, _, ref = arg.partition(":")
            got = self.got[arg]["passage"]
            P = S.read(rawi, ref)
            self.assertEqual(got["slots"], list(P.slots), arg)
            self.assertEqual(got["stop"], P.stop, arg)
            self.assertEqual(got["stop_word"], P.stop_word, arg)
            self.assertEqual(got["chosen"], P.chosen, arg)
            keys = {f"farsh:{s}": list(m.farsh_texts(rawi, s)) for s in P.slots if len(m.farsh_texts(rawi, s)) > 1}
            self.assertEqual(got["keys"], keys, arg)
            hafs = S.read("hafs", ref).slots
            added += len(set(P.slots) - set(hafs))
            empty += len(set(hafs) - set(P.slots))
            for k, vals in got["farsh"].items():
                self.assertEqual(list(vals), keys[k][1:], arg)
                for v, new in vals.items():
                    want = next(w.text for w in m.read(rawi, ref, {k: v}) if w.slot == k[6:])
                    self.assertEqual(new, want, (arg, k))
                    khulf += 1
        self.assertTrue(added and empty and khulf, (added, empty, khulf))
        self.assertTrue(any(self.got[a]["passage"]["stop_word"] for a in self.READS))

    def test_choice_reads(self):
        """Passages read from (rāwī, ref, choice) alone (mushaf_model/choices.py, docs/history-usul-model.md "Stage 0, part 3a"):
        a non-default value, a parent with a tied key (the key follows), a choice taḥrīr refuses (refused, with its
        rows), and a stop form other than the first: the choice lists, the text, the refusal and the stop form are the
        in-process model's."""
        from mushaf_model.api import Mushaf
        m = Mushaf()
        seen = set()
        for what, rawi, ref, ch in self.CHOICE_READS:
            got = self.got[f"{rawi}:{ref}@{json.dumps(ch, ensure_ascii=False)}"]
            oc = {k: list(v) for k, v in m.choices(rawi, ref, None).items() if len(v) > 1}
            self.assertEqual({k: v for k, v in got["choices"].items() if len(v) > 1}, oc, what)
            try:
                old = m.read(rawi, ref, ch)
                err = None
            except ValueError as e:
                old, err = None, str(e)
            self.assertEqual(got["error"], err, what)
            if old is not None:
                o = {w.slot: w.text for w in old}
                self.assertEqual(got["text"], o, what)
                self.assertEqual(got["waqf"], next((w.waqf for w in old if w.stop), None), what)
            seen.add(what)
            if what == "tied":
                k, p = next((k, p) for k, p in got["tied"].items() if p in ch)
                self.assertEqual(got["selection"][k], ch[p])
            if what == "refused":
                self.assertTrue(got["error"].startswith("taḥrīr:") and got["refused_by"], got["error"])
        self.assertEqual(seen, {"non-default", "tied", "refused", "stop form"})

    def test_records(self):
        """The rule records read with the old engine refused (mushaf_model/records.py) are the in-process model's, word for
        word; a refusal is refused."""
        from dataclasses import asdict
        from mushaf_model import records
        norm = lambda x: json.loads(json.dumps(x, ensure_ascii=False))  # noqa: E731
        compared = rules = 0
        for what, rawi, ref, ch in self.RECORD_READS:
            got = self.got[f"+{rawi}:{ref}@{json.dumps(ch, ensure_ascii=False)}"]
            try:
                words, err = records.read(rawi, ref, ch), None
            except ValueError as e:
                words, err = None, str(e)
            self.assertEqual(got["error"], err, what)
            if words is None:
                continue
            self.assertEqual(got["words"], norm([asdict(w) for w in words]), what)
            compared += len(words)
            rules += sum(len(w.rules) for w in words)
        self.assertTrue(compared > 50 and rules > 50, (compared, rules))

    def test_validity(self):
        for arg in self.READS:
            self.assertEqual(self.got[arg]["refused"], [], arg)
        self.assertTrue(self.got["warsh:2:1-7"]["broken"])


if __name__ == "__main__":
    unittest.main()
