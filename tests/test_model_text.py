"""The run-time model without the old engine (docs/history-usul-model.md, "Before the swap, part 2"): the copies of the old
engine's helpers, loaders and lists (mushaf_model/text.py, sources.py, patterns.py, data/statements/lexicon.yaml) against
their originals; every base word's tags against the code of 123851c that called the old engine
(tools/model_tags_oracle.py), over the whole spine and every farsh text, with a broken detector caught for each one
moved; and a fresh interpreter where `mushaf_data` cannot be imported reading passages end to end, its text compared with
the old engine's reading. No Arabic and no place is typed here.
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
sys.path.insert(0, str(ROOT / "tools"))
spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")

RUNTIME = ("base", "base_tags", "decode", "segments", "write", "signs", "variants", "rules", "shape", "hamz", "idgham",
           "imala", "waqf", "statements", "relations", "text", "sources", "patterns", "span", "choices",
           "records", "api")
PARTS = 8   # the spine's comparison in this many tests (the runner runs them in parallel)


def oracle():
    import model_tags_oracle as O
    return O


@lru_cache(maxsize=1)
def _spine() -> dict:
    from mushaf_data.spine import words
    return words()


def warm() -> None:
    """For tools/test.py's warm step: the oracle's spine-wide caches, built once before the shards fork."""
    if SPINE.exists():
        O = oracle()
        O._idgham_places()
        O._sura_ends()
        O.farsh_inputs()
        from mushaf_model import patterns
        patterns.sakin_stems()


class Imports(unittest.TestCase):
    def test_runtime_modules_import_no_old_engine(self):
        """No run-time module has an import of mushaf_data in its code (docstrings and comments may name it); a module
        that had one is caught."""
        def imports(src: str) -> list[str]:
            code = re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", src)
            return re.findall(r"^\s*(?:from|import)\s+mushaf_data\b.*$", code, re.M)
        for m in RUNTIME:
            self.assertEqual(imports((ROOT / "mushaf_model" / f"{m}.py").read_text(encoding="utf-8")), [], m)
        self.assertTrue(imports('def f():\n    """x"""\n    from mushaf_data.usul import _plain\n'))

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
    """Each copy equals the old engine's original over the whole spine (and a broken copy is caught)."""

    def test_constants(self):
        from mushaf_data import ruwat, text as OT, usul as U
        from mushaf_model import sources, text as T
        for n in ("MADDAH", "SHADDA", "SUKUN", "FATHA", "DAMMA", "KASRA", "TANWIN", "VOWELS", "DAGGER", "IMALA", "TASHIL",
                  "HAMZA_ABOVE", "SMALL_WAW", "SMALL_YEH", "PAUSE"):
            self.assertEqual(getattr(T, n), getattr(U, n), n)
        self.assertEqual((T.TATWEEL, T._RANK), (OT.TATWEEL, OT._RANK))
        self.assertEqual(sources.RUWAT, ruwat.RUWAT)
        self.assertNotEqual(sources.RUWAT[::-1], ruwat.RUWAT)

    @spine
    def test_text_helpers(self):
        from mushaf_data import occurrences as OO, text as OT, usul as U
        from mushaf_model import text as T
        from tools import book
        W = _spine()
        for w in W.values():
            self.assertEqual(T.clusters(w), OT.clusters(w))
            self.assertEqual(T.normalize(w), OT.normalize(w))
            self.assertEqual(T.plain(w), U._plain(w))
            self.assertEqual(T.fold(w), book.fold(w))
            self.assertEqual(T.skel(w), OO.skel(w))
            self.assertEqual(T.letters(w), [c for c in (U._core(c) for c in OT.clusters(w)) if c])
        with mock.patch.object(T, "_MARKS", re.compile("[ً-ٟ]")):   # (a narrower mark class)
            self.assertTrue(any(T.fold(w) != book.fold(w) for w in W.values()))

    @spine
    def test_loaders(self):
        from mushaf_data import api, spine as OS, usul_tables
        from mushaf_model import sources
        self.assertEqual(sources.words(), OS.words())
        self.assertEqual(len(sources.words()), 77430)
        self.assertEqual(sources.passage(), OS.passage())
        self.assertEqual(sources.farsh_texts(), api.text_index())
        tabs = usul_tables.tables()
        for name in tabs:
            self.assertEqual(sources.usul_table(name), tabs[name], name)
        item = {"clusters": [{"cps": "U+0628 U+064E"}]}
        with mock.patch.object(sources, "normalize", lambda w: w[::-1]):   # (a broken normalisation)
            self.assertNotEqual(sources.normalize(sources._text(item)), OS.normalize(OS._text(item)))

    @spine
    def test_group_key(self):
        from mushaf_data.api import text_index
        from mushaf_data.farsh_features import group_key
        from mushaf_model.variants import group_key as gk
        groups = [g for e in text_index().values() for g in e.get("groups") or [] if g.get("text")]
        self.assertTrue(any(g.get("feature") for g in groups))
        for g in groups:
            self.assertEqual(gk(g), group_key(g))
        g = next(g for g in groups if g.get("feature"))
        self.assertNotEqual(gk({**g, "feature": {**g["feature"], "at": g["feature"]["at"] + 1}}), group_key(g))

    @spine
    def test_idgham_and_shape_helpers(self):
        """The idghām and word-shape rules' helpers (copied into idgham.py, shape.py) over every spine word."""
        from mushaf_data import usul as U
        from mushaf_model import idgham as I, shape as SH
        from mushaf_model.text import letters
        self.assertEqual(I._mutaq_table(), U._mutaq_table())
        self.assertEqual(I._mithlayn_stops(), U._mithlayn_stops())
        for k in ("taa_marbutah", "hamzah", "other"):
            self.assertEqual(I._mithlayn_rule(k), U._mithlayn_rule(k))
        for w in _spine().values():
            cls = letters(w)
            if not cls:
                continue
            self.assertEqual(I._silah_goes(cls), U._silah_goes(cls))
            self.assertEqual(I._pronoun_taa(cls), U._pronoun_taa(cls))
            self.assertEqual(I._iqlab_tanwin(cls[-1]), U._iqlab_tanwin(cls[-1]))
            self.assertEqual(SH._yaqub_ha(cls), U._yaqub_ha(cls))
            try:
                old = U._plural_ha(cls)
            except ValueError:
                self.assertRaises(ValueError, SH._plural_ha, cls)
                continue
            self.assertEqual(SH._plural_ha(cls), old)
        with mock.patch.object(I, "_kabir_table", lambda: {}):
            self.assertNotEqual(I._mutaq_table(), U._mutaq_table())

    @spine
    def test_spine_wide_lists(self):
        from mushaf_data import usul as U
        from mushaf_model import patterns as P
        self.assertEqual(P.sakin_stems(), U._sakin_stems())
        self.assertEqual(P.iltiqa_arid(), U._iltiqa_arid())
        self.assertTrue(P.iltiqa_arid())

    def test_lexicon_is_the_old_engines(self):
        """data/statements/lexicon.yaml is what the build gives (the stale check covers the file; here each list against
        the old engine's own object)."""
        from mushaf_data import cases as C, occurrences as O, usul as U
        from mushaf_model.base_tags import lexicon
        self.assertEqual(lexicon("root_ha")["pattern"], U.ROOT_HA.pattern)
        self.assertEqual(lexicon("ha_yaa")["pattern"], U.HA_YAA.pattern)
        self.assertEqual(lexicon("faala")["words"], list(C.FAALA))
        self.assertEqual(set(lexicon("never_mumal")["words"]), O.NEVER_MUMAL_PLAIN)
        self.assertEqual({k: [tuple(x) for x in v] for k, v in lexicon("fawatih_letters")["openings"].items()},
                         {k: list(v) for k, v in U.FAWATIH_LETTERS.items()})
        self.assertEqual([(e["category"], e["pattern"]) for e in lexicon("word_imala")["entries"]],
                         [(c, rx.pattern) for c, rx in U.WORD_IMALA])


@spine
class Tags(unittest.TestCase):
    """Every spine word's base word (segments and tags) without the old engine equals the oracle's (PARTS tests, one per
    slice of the spine), and so does every text a farsh variant hands base.make."""

    def _part(self, k: int):
        from mushaf_model import base
        W = _spine()
        slots = list(W)[k::PARTS]
        bad = [s for s in slots if oracle().make(s, W[s]) != oracle().without_new_tags(base._base(s))]
        self.assertEqual(bad, [], f"{len(bad)} of {len(slots)}")
        return len(slots)

    def test_every_part_counted(self):
        self.assertEqual(sum(len(list(_spine())[k::PARTS]) for k in range(PARTS)), 77430)

    def test_farsh_texts(self):
        pairs = oracle().farsh_inputs()
        self.assertGreater(len(pairs), 5000)
        self.assertEqual(oracle().differences(pairs), [])


for _k in range(PARTS):
    setattr(Tags, f"test_spine_part_{_k}", lambda self, k=_k: self._part(k))


# (the patterns.py function, the broken version, the tags it gives): each broken detector changes the base word of some
# spine word that carries one of the tags at HEAD, and the comparison with the oracle says so
def _drop(cat):
    from mushaf_model import patterns as P
    real = P.imala_finds
    return lambda w, cls: [x for x in real(w, cls) if x[0] != cat]


BROKEN = [
    ("root_ha", lambda: (lambda w: True), ("pronoun_ha",)),
    ("ha_yaa", lambda: (lambda w: False), ("ha_yaa",)),
    ("inner_munfasil", lambda: (lambda cls: None), ("inner_munfasil",)),
    ("hafs_small_zaida", lambda: (lambda slot: False), ("ya_zaida_hafs",)),
    ("fa_hamzah_after_damm", lambda: (lambda cls: None), ("fa_damm",)),
    ("ibdal_sakin_case", lambda: (lambda w: 0), ("hamz_ayn", "hamz_lam")),
    ("wasl_damm", lambda: (lambda nw: False), ("wasl_damm",)),
    ("sakin_stems", lambda: (lambda: frozenset()), ("sakin_stem",)),
    ("raa_ya", lambda: (lambda w: False), ("imala:raa_ya",)),
    ("fawatih_letters", lambda: (lambda w: []), ("imala:imala_fawatih_",)),
    ("imala_mark", lambda: (lambda cat, cls, at=None: cls), ("imala:imala_listed",)),
    ("stem", lambda: (lambda w: ""), ("stem_ra",)),
    ("faala", lambda: (lambda w: False), ("faala",)),
    ("never_mumal", lambda: (lambda w, slot="": False), ("never_mumal",)),
    ("word_imala", lambda: (lambda: []), ("imala:imala_zad",)),
    *[("imala_finds", (lambda c=cat: _drop(c)), (f"imala:{cat}",))
      for cat in ("imala_adra", "imala_fawatih_ra", "imala_ra", "imala_nas", "imala_kafirin", "imala_ya", "imala_ya_ra",
                  "imala_jaa_shaa", "imala_zad", "imala_fiil", "imala_duri_kisai", "imala_tawrah")],
]


@lru_cache(maxsize=None)
def _carrying(prefixes: tuple) -> list[str]:
    """Up to 40 spine slots whose base word has a tag starting with one of `prefixes`."""
    from mushaf_model import base
    out = []
    for s in _spine():
        if any(t.startswith(prefixes) for x in base._base(s) for t in x.tags):
            out.append(s)
            if len(out) == 40:
                break
    return out


@spine
class BrokenDetectors(unittest.TestCase):
    """A broken copy of each moved detector or list is caught by the comparison with the oracle."""

    def test_iltiqa_arid(self):
        from mushaf_model import patterns as P
        from mushaf_model.text import plain
        W = _spine()
        slots = [s for s in W if plain(W[s]) in P.iltiqa_arid()]
        self.assertTrue(slots)
        with mock.patch.object(P, "iltiqa_arid", lambda: frozenset()):
            self.assertTrue(oracle().differences([(s, W[s]) for s in slots]))

    def test_each_detector(self):
        from mushaf_model import patterns as P
        W = _spine()
        for name, broken, tags in BROKEN:
            with self.subTest(detector=name, tags=tags):
                slots = _carrying(tags)
                self.assertTrue(slots, tags)
                pairs = [(s, W[s]) for s in slots]
                self.assertEqual(oracle().differences(pairs), [])
                with mock.patch.object(P, name, broken()):
                    self.assertTrue(oracle().differences(pairs))


def _choice_reads() -> list[tuple[str, str, str, dict]]:
    """(what, rāwī, ref, choice) for WithoutTheOldEngine: found from the data with the old engine (tests/test_model_choices)."""
    from mushaf_data.api import Mushaf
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
    """A fresh interpreter in which mushaf_data cannot be imported imports every run-time module and reads three
    passages (tests/model_no_old_engine.py): its text is the old engine's reading word for word (or the same segments
    with the old text's marks in another order, the parity's `order`), the default selection is valid, and a tuple an
    implication does not allow is refused by it. The sites of the three madd keys that change no text (madd_arid,
    lin_hamz, madd_lazim_haraka; docs/history-usul-model.md, "Stage 0, part 1") are found there too: the old engine's, with the
    same choice keys and values (3:1, the opening letters before the name Allāh; 7:20-22, listed līn of Warsh)."""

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
                "import mushaf_data.usul")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("not importable", out.stderr)

    def test_text_is_the_old_engines(self):
        import model_parity as MP
        from mushaf_data.api import Mushaf
        m = Mushaf()
        for arg in self.READS:
            rawi, _, ref = arg.partition(":")
            old = {w.slot: w.text for w in m.read(rawi, ref)}
            new = self.got[arg]["text"]
            self.assertEqual(set(new), set(old), arg)
            self.assertEqual({s: (old[s], new[s]) for s in old if MP.status(old[s], new[s]) not in ("equal", "order")},
                             {}, arg)
            self.assertTrue(any(old[s] != base for s, base in _spine().items() if s in old), arg)   # (not Ḥafṣ's text)

    def test_madd_key_sites(self):
        import model_parity as MP
        from mushaf_data.api import Mushaf
        m = Mushaf()
        seen = set()
        for arg in self.READS:
            rawi, _, ref = arg.partition(":")
            old, _, skip = MP.key_sites(m, rawi, ref)
            self.assertEqual(skip, {}, arg)
            new = {(s, k): v for s, k, v in self.got[arg]["sites"]}
            self.assertEqual(new, old, arg)
            seen |= {k for _, k in new}
        self.assertTrue({"madd_arid", "lin_hamz", "madd_lazim_haraka"} <= seen, seen)
        self.assertTrue(any(k.startswith("lin_hamz@") for k in seen), seen)   # (a listed place's own key)

    def test_passage(self):
        """The passage read with the old engine refused (mushaf_model/span.py) is the old engine's: the slots (an added
        one, an empty one dropped), the stop and stop word, the `farsh:` keys with their values in order, the group read
        by default, and the farsh word's text under each non-default value read on its own."""
        import model_parity as MP
        from mushaf_data.api import Mushaf
        from mushaf_data.farsh_features import group_key
        m = Mushaf()
        added = empty = khulf = 0
        for arg in self.READS:
            rawi, _, ref = arg.partition(":")
            got = self.got[arg]["passage"]
            sl, _, st, sub, _, _, _ = m.prepare(rawi, ref)
            self.assertEqual(got["slots"], list(sl), arg)
            self.assertEqual(got["stop"], st, arg)
            self.assertEqual(got["stop_word"], st if m.stop_word(rawi, ref) is not None else None, arg)
            self.assertEqual(got["chosen"], {s: group_key(t[2]) for s, t in sub.items() if t[2]}, arg)
            keys = {f"farsh:{s}": list(m.farsh_texts(rawi, s)) for s in sl if len(m.farsh_texts(rawi, s)) > 1}
            self.assertEqual(got["keys"], keys, arg)
            hafs = m.prepare("hafs", ref)[0]
            added += len(set(sl) - set(hafs))
            empty += len(set(hafs) - set(sl))
            for k, vals in got["farsh"].items():
                self.assertEqual(list(vals), keys[k][1:], arg)
                for v, new in vals.items():
                    old = next(w.text for w in m.read(rawi, ref, {k: v}) if w.slot == k[6:])
                    self.assertIn(MP.status(old, new), ("equal", "order"), (arg, k))
                    khulf += 1
        self.assertTrue(added and empty and khulf, (added, empty, khulf))
        self.assertTrue(any(self.got[a]["passage"]["stop_word"] for a in self.READS))

    def test_choice_reads(self):
        """Passages read from (rāwī, ref, choice) alone (mushaf_model/choices.py, docs/history-usul-model.md "Stage 0, part 3a"):
        a non-default value, a parent with a tied key (the key follows), a choice taḥrīr refuses (refused, with its
        rows), and a stop form other than the first: the choice lists (the keys with more than one value), the text,
        the refusal and the stop form are the old engine's."""
        import model_parity as MP
        from mushaf_data.api import Mushaf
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
            self.assertEqual(MP._err_kind(got["error"]), MP._err_kind(err), what)
            if old is not None:
                o = {w.slot: w.text for w in old}
                self.assertEqual({s: (o[s], got["text"][s]) for s in o
                                  if MP.status(o[s], got["text"][s]) not in ("equal", "order")}, {}, what)
                self.assertEqual(got["waqf"], next((w.waqf for w in old if w.stop), None), what)
            seen.add(what)
            if what == "tied":
                k, p = next((k, p) for k, p in got["tied"].items() if p in ch)
                self.assertEqual(got["selection"][k], ch[p])
            if what == "refused":
                self.assertTrue(got["error"].startswith("taḥrīr:") and got["refused_by"], got["error"])
        self.assertEqual(seen, {"non-default", "tied", "refused", "stop form"})

    def test_records(self):
        """The rule records read with the old engine refused (mushaf_model/records.py) are the old engine's
        (Mushaf.read(marks=True)): every word's fields and records equal, except where the parity names a reason
        (`records_diff`, run here with both engines), and those are the in-process model's; a refusal is refused."""
        import model_parity as MP
        from dataclasses import asdict
        from mushaf_data.api import Mushaf
        from mushaf_model import records
        m = Mushaf()
        norm = lambda x: json.loads(json.dumps(x, ensure_ascii=False))  # noqa: E731
        compared = rules = 0
        for what, rawi, ref, ch in self.RECORD_READS:
            got = self.got[f"+{rawi}:{ref}@{json.dumps(ch, ensure_ascii=False)}"]
            try:
                old, err = m.read(rawi, ref, ch or None, marks=True), None
            except ValueError as e:
                old, err = None, str(e)
            self.assertEqual(MP._err_kind(got["error"]), MP._err_kind(err), what)
            if old is None:
                continue
            diffs = MP.records_diff(m, rawi, ref, choice=ch)
            self.assertEqual([d for d in diffs if d[0] is None], [], (what, rawi, ref))
            named = {d[2] for d in diffs}
            self.assertEqual(got["words"], norm([asdict(w) for w in records.read(rawi, ref, ch)]), what)
            self.assertEqual([w["slot"] for w in got["words"]], [w.slot for w in old], what)
            for a, b in zip(old, got["words"]):
                if a.slot in named:
                    continue
                self.assertEqual(norm({f: getattr(a, f) for f in MP.WORD_FIELDS}),
                                 {f: b[f] for f in MP.WORD_FIELDS}, (what, a.slot))
                self.assertEqual(norm([MP._rule_view(r) for r in a.rules]), b["rules"], (what, a.slot))
                compared += 1
                rules += len(a.rules)
            if what == "reasons":
                self.assertTrue(named, what)
        self.assertTrue(compared > 50 and rules > 50, (compared, rules))

    def test_validity(self):
        for arg in self.READS:
            self.assertEqual(self.got[arg]["refused"], [], arg)
        self.assertTrue(self.got["warsh:2:1-7"]["broken"])


if __name__ == "__main__":
    unittest.main()
