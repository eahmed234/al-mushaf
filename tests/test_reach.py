"""mushaf_core/reach.py: what an edit reaches. Each rule with an edit it must reach (missing it would leave an old reading
in the record or in a pack) and one it may leave alone."""
import unittest
from unittest import mock

from mushaf_core import reach as R

F = "mushaf_model/hamz.py"   # (a TRACKED file; the sources here are small made-up ones)
OLD = '''"""A module."""
SEAT = {"a": 1}
LIMIT = 5


def act(x, v):
    """Doc."""
    if v == "a":
        y = SEAT[v]
        x = y + 1
    elif v == "b":
        x = 2
    return x


def other(x):
    if x > LIMIT:
        return 0
    return x
'''


def line(text: str, src: str = OLD) -> int:
    return next(i for i, s in enumerate(src.split("\n"), 1) if text in s)


class Code(unittest.TestCase):
    def test_comments_docstrings_and_layout_reach_nothing(self):
        new = OLD.replace('"""Doc."""', '"""Another."""').replace("        x = 2", "        # why\n\n        x = 2   # two")
        d = R.compare(OLD, new)
        self.assertEqual((d.hit, d.why, d.names), (set(), None, set()))
        self.assertEqual(d.moved[line("return x")], line("return x", new))   # (a kept unit's lines follow the code)

    def test_a_branch_reaches_those_that_ran_it(self):
        d = R.compare(OLD, OLD.replace("x = y + 1", "x = y + 2"))
        self.assertEqual((d.hit, d.why), ({line("x = y + 1")}, None))

    def test_a_statement_added_reaches_those_that_ran_its_place(self):
        d = R.compare(OLD, OLD.replace("        x = 2\n", "        x = 2\n        x += 1\n"))
        self.assertIn(line("x = 2"), d.hit)
        self.assertNotIn(line("x = y + 1"), d.hit)

    def test_a_condition_reaches_all_that_tested_it(self):
        d = R.compare(OLD, OLD.replace('v == "b"', 'v == "c"'))
        self.assertIn(line('elif v == "b"'), d.hit)

    def test_a_signature_reaches_the_whole_function(self):
        d = R.compare(OLD, OLD.replace("def act(x, v)", "def act(x, v=None)"))
        self.assertLessEqual({line("if v =="), line("x = 2")}, d.hit)

    def test_a_constant_reaches_the_functions_that_name_it(self):
        d = R.compare(OLD, OLD.replace("LIMIT = 5", "LIMIT = 6"))
        self.assertEqual(d.names, {"LIMIT"})
        ls = R.name_lines({F: OLD}, d.names)
        self.assertIn(line("if x > LIMIT"), ls[F])
        self.assertNotIn(line("y = SEAT[v]"), ls[F])
        # a file that is not narrowed names it: everything
        self.assertIsNone(R.name_lines({F: OLD, "mushaf_model/base.py": "from .hamz import LIMIT\n\n\ndef f():\n    return LIMIT\n"},
                                       {"LIMIT"}))

    def test_what_is_not_understood_reaches_everything(self):
        for new in (OLD + "\n\nact.x = 1\n", OLD.replace("def other", "@wraps\ndef other"), OLD + "\n\ndef len(x):\n    return 0\n"):
            self.assertTrue(R.compare(OLD, new).why, new[-40:])

    def test_shared_functions(self):
        src = "@lru_cache\ndef table():\n    return helper()\n\n\ndef helper():\n    return 1\n\n\ndef alone():\n    return 2\n"
        self.assertEqual(R.shared_functions({F: src}), {F: {"table", "helper"}})   # (helper's lines run for the first unit only)
        got = R.shared_functions({F: src, "mushaf_model/base.py": "from .hamz import alone\n"})
        self.assertIn("alone", got[F])

    def test_every_table_of_a_tracked_file_is_known(self):
        """A module-level dict that a function of a TRACKED file writes keeps results between units: it must be one that
        `fresh_unit` empties, a name interned for good, or its function in KEEPS_A_TABLE."""
        import ast
        known = {"mushaf_model/records.py": {"_OFS", "_HAFS"}, "mushaf_model/rules.py": {"_SEG_IDS", "_WORD_IDS", "_NEXT", "_NUMBER"}}

        def written(src):
            t = ast.parse(src)
            top = {x.id for s in t.body if isinstance(s, (ast.Assign, ast.AnnAssign)) and isinstance(s.value, (ast.Dict, ast.Call))
                   for x in (s.targets if isinstance(s, ast.Assign) else [s.target]) if isinstance(x, ast.Name)}
            out = set()
            for name, fn in R._each_function(t):
                for x in ast.walk(fn):
                    if isinstance(x, ast.Subscript) and isinstance(x.ctx, ast.Store) and isinstance(x.value, ast.Name) and x.value.id in top:
                        out.add((name, x.value.id))
            return out
        for f in R.TRACKED:
            got = {n for fn, n in written((R.ROOT / f).read_text(encoding="utf-8")) if fn not in R.KEEPS_A_TABLE.get(f, ())}
            self.assertLessEqual(got, known.get(f, set()), f"{f}: a table kept between units that nothing accounts for")
        self.assertEqual(written("T = {}\n\n\ndef f(x):\n    T[x] = 1\n"), {("f", "T")})   # broken input: a new table is seen


class Data(unittest.TestCase):
    RUWAT = ("qalun", "warsh", "hafs")

    def change(self, path, old, new, lemmas=None, said=()):
        return R.data_change(path, old, new, lemmas or {}, self.RUWAT, said)

    def test_a_farsh_text_reaches_its_slots(self):
        a = "'2:3:4': {hafs: x}\n'2:9:1': {hafs: y}\n"
        self.assertEqual(self.change("data/farsh_text/002.yaml", a, a.replace("x}", "z}")), (({"2:3:4"}, None),))
        self.assertEqual(self.change("data/farsh_text/002.yaml", a, "# note\n" + a), ())

    def test_a_farsh_place_reaches_the_places_it_recurs_at(self):
        a = "- {place: ['2:3:4'], also: ['5:1:1'], readings: x}\n"
        self.assertEqual(self.change("data/farsh_books/002.yaml", a, a.replace("readings: x", "readings: y"))[0][0], {"2:3:4", "5:1:1"})

    def test_a_statement_reaches_its_place_and_ruwat(self):
        a = "- {id: a, where: {place: ['2:3:4']}, values: {warsh: [x]}}\n"
        self.assertEqual(self.change("data/statements/naql.yaml", a, a.replace("[x]", "[y]")),
                         (({"2:3:4"}, {"warsh"}), ({"2:3:4"}, {"warsh"})))
        # no place: every slot; Ḥafṣ's or the default: every rāwī
        b = "- {id: a, values: {hafs: [x]}}\n"
        self.assertEqual(self.change("data/statements/naql.yaml", b, b.replace("[x]", "[y]"))[0], (None, None))

    def test_the_vocabulary(self):
        a, b = "k: {values: [x, y], order: [1]}\n", "k: {values: [x, z, y], order: [1]}\n"
        p = "data/statements/keys.yaml"
        self.assertEqual(self.change(p, a, b), ())
        self.assertEqual(self.change(p, a, b, said=[{"rule": "other", "values": {"warsh": ["z"]}}]), ())
        # a statement of the key already says the new name (left out until now): that statement
        self.assertEqual(self.change(p, a, b, said=[{"rule": "k", "where": {"place": ["2:3:4"]}, "values": {"warsh": ["z"]}}]),
                         (({"2:3:4"}, {"warsh"}),))
        self.assertEqual(self.change(p, a, a.replace("[1]", "[2]")), R.ALL)   # an order
        self.assertEqual(self.change(p, b, a), ())                             # a name gone that no statement said
        self.assertEqual(self.change(p, b, a, said=[{"rule": "k", "where": {"place": ["2:3:4"]}, "values": {"warsh": ["z"]}}]),
                         (({"2:3:4"}, {"warsh"}),))
        self.assertEqual(self.change(p, a, a.replace("x, y", "y, x")), R.ALL)  # the same names in another order

    def test_a_relation_row_reaches_the_ruwat_it_names(self):
        a = "- {id: a, ruwat: [warsh], allowed: [[x]]}\n- {id: b, ruwat: [qalun], allowed: [[x]]}\n"
        p = "data/relations/implications.yaml"
        self.assertEqual(self.change(p, a, a.replace("[[x]]", "[[y]]", 1)), ((None, {"warsh"}),) * 2)
        self.assertEqual(self.change(p, a, a.replace("[warsh]", "[warsh, hafs]")), R.ALL)
        self.assertEqual(self.change(p, a, a + "- {id: c, allowed: []}\n"), R.ALL)   # names nobody
        self.assertEqual(self.change("data/relations/sources.yaml", a, a.replace("x", "y")), R.ALL)

    def test_tags_and_lemmas(self):
        a, b = "x: ['2:3:4']\ny: ['2:9:1']\n", "x: ['2:3:4', '5:1:1']\ny: []\n"
        for f in ("tags", "lemmas"):
            self.assertEqual(self.change(f"data/statements/{f}.yaml", a, b), (({"5:1:1", "2:9:1"}, None),))
        self.assertEqual(self.change("data/statements/tags.yaml", a, a + "z: []\n"), R.ALL)

    def test_other_data_reaches_everything(self):
        for p in ("data/relations/x.yaml", "data/numbering.yaml", "data/statements/lexicon.yaml"):
            self.assertEqual(self.change(p, "a: 1\n", "a: 2\n"), R.ALL, p)


class Tables(unittest.TestCase):
    """An edit to what makes the base words and the variants reaches the words it changes."""
    V = "def group_key(g):\n    return K[g]\n\n\nK = {1: 2}\n\n\ndef lookup(s):\n    return 1\n"
    FILES = {"mushaf_model/base.py": "A = 1\n", "mushaf_model/variants.py": V, "mushaf_model/span.py": "from .variants import group_key\n"}

    def change(self, f, text, tables=({"1": "a", "2": "b"}, {"1": "a", "2": "c", "3": "d"}), **more):
        new = {**self.FILES, f: text, **more}
        return R.table_change(self.FILES, new, lambda files: tables[files is new])

    def test_the_words_that_changed(self):
        self.assertEqual(self.change("mushaf_model/base.py", "A = 2\n"), {"2", "3"})

    def test_what_is_no_table_reaches_everything(self):
        v = "mushaf_model/variants.py"
        self.assertEqual(self.change(v, self.V.replace("return 1", "return 2")), {"2", "3"})
        self.assertEqual(self.change(v, self.V.replace("1: 2", "1: 3")), R.ALL)           # what group_key reads
        for use in ("from . import base\n", "from .base import _tag\n", "import mushaf_model.patterns\n"):
            self.assertEqual(self.change("mushaf_model/base.py", "A = 2\n", **{"mushaf_model/hamz.py": use}), R.ALL, use)

    def test_files_that_do_not_load_reach_everything(self):
        def make(files):
            raise ValueError
        self.assertEqual(R.table_change(self.FILES, self.FILES, make), R.ALL)

    def test_the_engine_takes_only_the_tables(self):
        """Broken input: an import in the engine that this rule does not allow would make every such edit a full read."""
        names = {str(p.relative_to(R.ROOT)) for d in R.CODE_DIRS for p in (R.ROOT / d).glob("*.py")} - {"mushaf_model/validate.py"}
        self.assertFalse(R.tables_used_elsewhere(R.project_files(names)))


class Units(unittest.TestCase):
    """`State.reached` over three made-up units."""

    def setUp(self):
        self.now = {F: OLD, "mushaf_model/base.py": "X = 1\n", "data/farsh_text/002.yaml": "'2:3:4': {hafs: x}\n"}
        self.st = R.State(dict(self.now), {"sources/a": "1"}, {
            "hafs:2": {"lines": {(F, line("x = 2"))}, "got": 1},
            "warsh:2": {"lines": {(F, line("x = y + 1"))}, "got": 2},
            "warsh:3": {"lines": set(), "got": 3}}, "own")
        self.shas = {"sources/a": "1"}

    def reached(self, extra="own", beside=lambda k: ()):
        holds = lambda k, slots, ruwat: k.endswith(":2") and (ruwat is None or k.split(":")[0] in ruwat)  # noqa: E731
        with mock.patch.object(R, "project_files", lambda names: dict(self.now)), mock.patch.object(R, "_sha", self.shas.get):
            return self.st.reached(holds, beside, extra)

    def test_nothing_changed(self):
        out, why, st = self.reached()
        self.assertEqual((out, why, set(st.units)), (set(), [], set(self.st.units)))

    def test_a_line(self):
        self.now[F] = OLD.replace("x = 2", "x = 3")
        out, _, st = self.reached()
        self.assertEqual(out, {"hafs:2"})
        self.assertEqual(set(st.units), {"warsh:2", "warsh:3"})
        # joined to Ḥafṣ's unit: reached with it, and where his was never read
        beside = lambda k: () if k.startswith("hafs") else (k.replace("warsh", "hafs"),)  # noqa: E731
        self.assertEqual(self.reached(beside=beside)[0], {"hafs:2", "warsh:2", "warsh:3"})

    def test_lines_kept_follow_the_code(self):
        self.now[F] = "# one more line\n" + OLD
        st = self.reached()[2]
        self.now[F] = "# one more line\n" + OLD.replace("x = y + 1", "x = y")
        self.st = st
        self.assertEqual(self.reached()[0], {"warsh:2"})

    def test_data(self):
        self.now["data/farsh_text/002.yaml"] = "'2:3:4': {hafs: y}\n"
        self.assertEqual(self.reached()[0], {"hafs:2", "warsh:2"})

    def test_everything(self):
        every = set(self.st.units)
        self.assertEqual(self.reached(extra="changed")[0], every)
        self.now["mushaf_model/base.py"] = "X = 2\n"
        self.assertEqual(self.reached()[0], every)
        self.now["mushaf_model/base.py"] = "X = 1\n"
        self.shas["sources/a"] = "2"
        self.assertEqual(self.reached()[0], every)
        self.shas["sources/a"] = "1"
        self.now["data/statements/new.yaml"] = "[]\n"
        self.assertEqual(self.reached()[0], every)

    def test_kept_on_disk(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            self.st.save(Path(d) / "s.gz")
            st = R.State.load(Path(d) / "s.gz")
            self.assertEqual((st.units, st.files, st.shas, st.extra), (self.st.units, self.st.files, self.st.shas, self.st.extra))
            (Path(d) / "s.gz").write_bytes(b"cut short")
            self.assertIsNone(R.State.load(Path(d) / "s.gz"))   # read again, not trusted


class Traced(unittest.TestCase):
    def test_the_lines_a_unit_ran(self):
        import subprocess
        import sys
        code = ("from mushaf_core import reach as R; t = R.Tracer(); from mushaf_model import hamz; import json\n"
                "def go():\n    try: hamz.act_hamzatayn(None, None, 'none')\n    except Exception: pass\n"
                "with t as a: go()\nwith t as b: go()\nwith t as c: pass\n"
                "print(json.dumps([sorted(a), sorted(b), sorted(c)]))")
        import json
        a, b, c = json.loads(subprocess.run([sys.executable, "-c", code], cwd=R.ROOT, capture_output=True, text=True, check=True).stdout)
        self.assertTrue(a and all(f == F for f, _ in a))
        self.assertEqual(a, b)    # each unit sees its own lines, though an event is sent once
        self.assertEqual(c, [])


if __name__ == "__main__":
    unittest.main()
