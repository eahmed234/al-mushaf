"""tools/check.py: the file checks report what an edit broke (and only that), a reading's change is told in words, a word
KFGQPC agreed with and now differs is a problem, and the rows compared are those the record moved. Each check is given a
broken input; the readings' comparison gets hand-made snapshots, and one planted edit is read by the engine."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mushaf_core import yamlio
from tests import needs
from tools import check as C

ROOT = Path(__file__).resolve().parents[1]


def dump(obj, path: Path) -> None:
    import yaml
    path.write_text(yaml.safe_dump(obj, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8")


class DataCopy(unittest.TestCase):
    """A scratch data/ with copies of some of today's files; `broken` is what a check finds there that the copy did not have."""

    files: tuple = ()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name) / "data"
        for f in self.files:
            (self.data / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "data" / f, self.data / f)
        (self.data / "statements").mkdir(exist_ok=True)   # (a farsh `usul` note names a table of keys.yaml)
        shutil.copyfile(ROOT / "data" / "statements" / "keys.yaml", self.data / "statements" / "keys.yaml")

    def tearDown(self):
        self.tmp.cleanup()

    def load(self, f):
        return yamlio.safe_load((self.data / f).read_text(encoding="utf-8"))

    def broken(self, fn, f, change) -> list[str]:
        before = fn(self.data)
        d = self.load(f)
        change(d)
        dump(d, self.data / f)
        found, _ = C.new_only(before, fn(self.data))
        return [x["message"] for x in found]


class FarshBooks(DataCopy):
    files = ("farsh_books/002.yaml", "farsh_text/002.yaml")

    def test_unchanged_copy_finds_nothing_new(self):
        self.assertEqual(self.broken(C.farsh_findings, "farsh_books/002.yaml", lambda d: None), [])

    def test_surah_with_no_farsh_is_not_a_problem(self):
        """A file with its first line alone (093) is no finding; a mapping is one, and so is a file that is no YAML."""
        (self.data / "farsh_books" / "093.yaml").write_text("# Farsh of surah 93: nothing\n", encoding="utf-8")
        self.assertEqual(C.farsh_findings(self.data), [])
        (self.data / "farsh_books" / "093.yaml").write_text("a: 1\n", encoding="utf-8")
        found = [x["message"] for x in C.farsh_findings(self.data)]
        self.assertIn("is not a list of entries", found)
        (self.data / "farsh_books" / "093.yaml").write_text("- [\n", encoding="utf-8")
        self.assertTrue(any("does not load" in x["message"] for x in C.farsh_findings(self.data)))

    def test_qari_name_for_rawi_ids(self):
        def change(d):
            d[1]["options"][0]["readers"].append("nafi")
        found = self.broken(C.farsh_findings, "farsh_books/002.yaml", change)
        self.assertTrue(any("unknown rāwī ids ['nafi']" in m for m in found), found)

    def test_cite_without_a_page(self):
        def change(d):
            d[1]["options"][0]["cite"] = "wafi"
        found = self.broken(C.farsh_findings, "farsh_books/002.yaml", change)
        self.assertTrue(any("cite 'wafi'" in m for m in found), found)

    def test_place_off_the_spine_or_in_another_surah(self):
        def change(d):
            d[1]["place"] = ["2:999:1", "3:1:1"]
        found = self.broken(C.farsh_findings, "farsh_books/002.yaml", change)
        self.assertTrue(any("2:999:1 is not a slot" in m for m in found), found)
        self.assertTrue(any("3:1:1 is not in sūrah 2" in m for m in found), found)

    def test_khulf_outside_the_readers(self):
        def change(d):
            d[1]["options"][0]["khulf"] = ["idris"] if "idris" not in d[1]["options"][0]["readers"] else ["qalun"]
        found = self.broken(C.farsh_findings, "farsh_books/002.yaml", change)
        self.assertTrue(any("`khulf` names" in m for m in found), found)


class FarshText(DataCopy):
    files = ("farsh_books/002.yaml", "farsh_text/002.yaml")

    def test_unchanged_copy_finds_nothing_new(self):
        self.assertEqual(self.broken(C.farsh_findings, "farsh_text/002.yaml", lambda d: None), [])

    def test_rawi_moved_to_another_group(self):
        """Warsh put in Ḥafṣ's group at 2:10:12 while data/farsh_books still gives him the other option (the trial edit)."""
        def change(d):
            g = d["2:10:12"]["groups"]
            next(x for x in g if "warsh" in x["readers"] and not x.get("base"))["readers"].remove("warsh")
            next(x for x in g if x.get("base"))["readers"].insert(0, "warsh")
        found = self.broken(C.farsh_findings, "farsh_text/002.yaml", change)
        self.assertTrue(any("warsh read this text" in m and "disagree" in m for m in found), found)

    def test_rawi_left_out(self):
        def change(d):
            for g in d["2:10:12"]["groups"]:
                if "warsh" in g["readers"]:
                    g["readers"].remove("warsh")
        found = self.broken(C.farsh_findings, "farsh_text/002.yaml", change)
        self.assertTrue(any("no group reads for ['warsh']" in m for m in found), found)

    def test_base_group_text_not_hafs(self):
        def change(d):
            g = next(g for g in d["2:10:12"]["groups"] if g.get("base"))
            g["text"] = d["2:10:12"]["groups"][0]["text"] if not d["2:10:12"]["groups"][0].get("base") else "x"
        found = self.broken(C.farsh_findings, "farsh_text/002.yaml", change)
        self.assertTrue(any("`base` group must hold" in m for m in found), found)

    def test_a_place_with_no_statement(self):
        """An entry taken out of data/farsh_books whose words are still in data/farsh_text."""
        found = self.broken(C.farsh_findings, "farsh_books/002.yaml", lambda d: d.pop(1))
        self.assertTrue(any("no farsh place here in data/farsh_books" in m for m in found), found)

    def test_a_base_in_an_older_form_is_judged_not_a_crash(self):
        old = self.load("farsh_text/002.yaml")
        for e in old.values():
            e["status"] = "built"
        before = self.data.parent / "old"
        shutil.copytree(self.data, before)
        dump(old, before / "farsh_text/002.yaml")
        self.assertEqual(C.new_only(C.farsh_findings(before), C.farsh_findings(self.data))[0], [])


class Statements(unittest.TestCase):
    def test_validator_findings(self):
        """statements_findings reports mushaf_model.validate's problems for the data directory it is given (the
        validator's own broken inputs are tests/test_validate.py's)."""
        from unittest import mock
        seen = []
        with mock.patch("mushaf_model.validate.problems", lambda st, rel: seen.append((st, rel)) or ["a problem"]):
            got = C.statements_findings(Path("/x/data"))
        self.assertEqual(seen, [(Path("/x/data/statements"), Path("/x/data/relations"))])
        self.assertEqual(got, [{"check": "statements", "where": "data/statements", "message": "a problem"}])

    @needs.sources
    def test_a_really_broken_copy_is_found(self):
        """No mock: a copy of data/statements and data/relations is read by the real validator, with a rāwī that does not
        exist put in one statement and a wajh no key has in one relation row: the findings name each and nothing else
        (the files as they are have none: tests/test_validate.py)."""
        with tempfile.TemporaryDirectory() as d:
            data = Path(d) / "data"
            for sub in ("statements", "relations"):
                shutil.copytree(ROOT / "data" / sub, data / sub)
            f = data / "statements" / "fixed.yaml"
            st = yamlio.safe_load(f.read_text(encoding="utf-8"))
            st[0]["values"]["nobody"] = ["dropped"]
            dump(st, f)
            g = data / "relations" / "implications.yaml"
            imp = yamlio.safe_load(g.read_text(encoding="utf-8"))
            imp[0]["allowed"][0][0] = "no_such_wajh"
            dump(imp, g)
            got = C.statements_findings(data)
        msgs = [x["message"] for x in got]
        self.assertEqual({x["check"] for x in got}, {"statements"})
        self.assertEqual(len(msgs), 2, msgs)
        self.assertTrue(any("unknown rāwī 'nobody'" in m for m in msgs), msgs)
        self.assertTrue(any("'no_such_wajh' is not a value of" in m for m in msgs), msgs)


class Ship(unittest.TestCase):
    def test_ship_leaves_out_only_what_its_own_steps_check(self):
        """--ship: the validator and the book quotes are not run here, and are without it."""
        for ship in (False, True):
            with mock.patch.object(C, "changed_files", return_value=["data/statements/x.yaml"]), \
                    mock.patch.object(C, "base_tree", return_value=Path("/base")), \
                    mock.patch.object(C, "statements_findings", side_effect=lambda d: []) as st, \
                    mock.patch.object(C, "book_text_findings", return_value=[]), \
                    mock.patch.object(C, "book_quote_findings", return_value=([], "")) as bq, \
                    mock.patch.object(C, "record_check", return_value=(0, said() + (AUDITED if ship else ""))) as rc, \
                    mock.patch.object(C, "retaken", return_value={}), mock.patch.object(C, "explained", return_value={}):
                st.__name__ = "statements_findings"
                rep = C.run(log=lambda s: None, ship=ship)
            self.assertEqual((st.called, bq.called), (not ship, not ship))
            self.assertEqual("book quotes: left to checks.book_quotes" in rep["stages"], ship)
            self.assertEqual((rc.call_args.kwargs["audit"], rep.get("audit"), rep["problems"]), (ship, AUDITED.strip() if ship else None, []))

    def test_a_contradiction_the_audit_found_is_a_problem(self):
        """The record's lines stay its own; a fault of the audit's is a problem whether a reading moved or not."""
        fault = "line_says_drawn warsh 104:8:3 hadhf_damm [default]: listed as tahqiq"
        bad = AUDITED.replace(" 0 contra", " 1 contra")
        bare = "no row of the record has a rule of: badal\n"
        for rows in ((), ("warsh 104: default moved",)):
            out, audit = C.audit_part(said(*rows) + bare + fault + "\n" + bad)
            self.assertEqual((out, audit), (said(*rows) + bare, fault + "\n" + bad))
            line, found = C.audit_findings(4 if rows else 3, audit)
            self.assertEqual((line, [(f["check"], f["message"]) for f in found]), (bad.strip(), [("audit", fault)]))
        self.assertEqual(C.audit_findings(1, AUDITED), (AUDITED.strip(), []))
        # no verdict, or one its status contradicts
        self.assertEqual(len(C.audit_findings(0, "")[1]), 1)
        self.assertEqual(len(C.audit_findings(3, "not audited: x\n")[1]), 1)
        self.assertEqual(len(C.audit_findings(3, AUDITED)[1]), 1)


def rec(text, alts=(), rules=(), farsh=(), kf=None):
    return [text, list(alts), [list(r) for r in rules], list(farsh), kf]


class Readings(unittest.TestCase):
    """The comparison of two readings, on hand-made snapshots: {rāwī: {sūrah: {slot: record}}}."""

    def test_described_in_words(self):
        munfasil = lambda w: ["munfasil", "munfasil", "c", w, ["qasr", "tawassut"], ["wafi 74"]]  # noqa: E731
        self.assertEqual(C.describe(rec("a"), rec("b")), "a → b")
        self.assertEqual(C.describe(rec("a", farsh=["wafi 1: x"]), rec("b", farsh=["wafi 1: x"])), "a → b (his farsh: wafi 1: x)")
        self.assertEqual(C.describe(rec("a", rules=[munfasil("qasr")]), rec("a", rules=[munfasil("tawassut")])),
                         "munfasil qasr → tawassut (wafi 74)")
        self.assertEqual(C.describe(rec("a"), rec("a", rules=[munfasil("qasr")])), "munfasil now applies: qasr (wafi 74)")
        self.assertIn("no longer in his reading", C.describe(rec("a"), None))

    def test_changes_grouped_by_what_changed(self):
        old = {r: {"1": {"1:1:1": rec("a"), "1:1:2": rec("c")}} for r in ("qalun", "warsh", "hafs")}
        new = {r: {"1": {"1:1:1": rec("b" if r != "hafs" else "a"), "1:1:2": rec("c")}} for r in ("qalun", "warsh", "hafs")}
        groups = C.group_changes(C.word_changes(old, new), {"1:1:1": "a"})
        self.assertEqual([(g["slot"], g["ruwat"], g["what"]) for g in groups], [("1:1:1", ["qalun", "warsh"], "a → b")])

    def test_kfgqpc_new_difference_is_a_problem(self):
        agree, differ = ["agree", "k", None], ["differ", "k", None]
        explained = ["differ", "k", "some_group"]
        old = {"warsh": {"1": {"1:1:1": rec("a", kf=agree), "1:1:2": rec("a", kf=differ), "1:1:3": rec("a", kf=agree),
                               "1:1:4": rec("a", kf=differ)}}}
        new = {"warsh": {"1": {"1:1:1": rec("b", kf=differ), "1:1:2": rec("b", kf=agree), "1:1:3": rec("b", kf=explained),
                               "1:1:4": rec("b", kf=differ)}}}
        new_open, fixed = C.kfgqpc_changes(old, new)
        self.assertEqual([c["slot"] for c in new_open], ["1:1:1"])  # 1:1:3 differs but is explained; 1:1:4 differed already
        self.assertEqual(new_open[0]["before"], "agreed")
        self.assertEqual([c["slot"] for c in fixed], ["1:1:2"])

    def test_unchanged_reading_is_no_change(self):
        snap = {"warsh": {"1": {"1:1:1": rec("a", kf=["agree", "k", None])}}}
        self.assertEqual(C.word_changes(snap, snap), [])
        self.assertEqual(C.kfgqpc_changes(snap, snap), ([], []))


def said(*rows: str, read: int = 2280, moved: int | None = None) -> str:
    """What `mushaf record check` prints where these rows moved."""
    words = "".join(f"{r}\n    read 1:1:1 text: a → b\n" for r in rows)
    return words + f"{read} rows read, {len(rows) if moved is None else moved} not as recorded, in 9 s\n"


# what `--audit` prints after it where nothing is wrong
AUDITED = "2280 rows audited: 0 contradictions not known, 0 known no longer found, 0 known, in 9 s\n"


class Record(unittest.TestCase):
    """The rows compared: those `mushaf record check` names, and those the record was retaken for since the base."""

    def test_the_rows_named(self):
        out = said("qalun 108: default, stops moved", "hafs 2: not in the record")
        self.assertEqual(C.moved_rows(out), {("qalun", 108): {"default", "stops"}, ("hafs", 2): set(C.PARTS)})
        self.assertEqual(C.moved_rows(said()), {})

    def test_output_it_cannot_read_is_an_error_not_no_row(self):
        for out in (said("qalun 108 moved (default)", moved=1), said(moved=3), "thread 'main' panicked\n"):
            with self.subTest(out), self.assertRaises(RuntimeError):
                C.moved_rows(out)

    def test_a_check_that_could_not_run_stops(self):
        def done(code):
            ran = subprocess.CompletedProcess([], code, said(), "no such row")
            return mock.patch.object(C.subprocess, "run", return_value=ran)
        with done(1):
            self.assertEqual(C.record_check([2, 18]), (1, said()))
        with done(2), self.assertRaises(SystemExit):
            C.record_check()
        with done(3) as ran:
            self.assertEqual(C.record_check(audit=True), (3, said()))
            self.assertIn("--audit", ran.call_args.args[0])
        with done(3), self.assertRaises(SystemExit):
            C.record_check()

    def test_rows_retaken_since_the_base(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tests/recorded").mkdir(parents=True)
            now = {"rows": {"qalun:1": ["a", "b", "c"], "hafs:1": ["a", "x", "c"], "warsh:1": ["a", "b", "c"]}}
            (Path(d) / C.RECORD).write_text(json.dumps(now), encoding="utf-8")
            base = json.dumps({"rows": {k: ["a", "b", "c"] for k in ("qalun:1", "hafs:1")}})
            with mock.patch.object(C, "ROOT", Path(d)), mock.patch.object(C, "git", return_value=base):
                self.assertEqual(C.retaken("HEAD"), {("hafs", 1): {"options"}, ("warsh", 1): set(C.PARTS)})
            with mock.patch.object(C, "ROOT", Path(d)), mock.patch.object(C, "git", return_value=json.dumps(now)):
                self.assertEqual(C.retaken("HEAD"), {})

    def test_the_engines_source_changed_so_the_base_is_not_read(self):
        rep = {"surahs": [1], "problems": []}
        stages = []
        new = {"warsh": {"1": {"1:1:1": rec("b", kf=["differ", "k", None])}}}
        now_only = lambda root, pairs: new if root == C.ROOT else self.fail(root)  # noqa: E731
        with mock.patch.object(C, "read_rows", now_only), \
                mock.patch("mushaf_core.spine.words", return_value={}):
            C.compare_readings(rep, Path("/base"), [("warsh", 1)], {}, True, lambda s: None,
                               lambda n, note="": stages.append(f"{n}: {note}"))
        self.assertEqual(rep["readings"]["unread"], "the engine's source changed")
        self.assertEqual([p["check"] for p in rep["problems"]], ["KFGQPC"])   # (the difference now is still seen)
        rep = {"base": "HEAD", "files": [{"path": "engine/src/a.rs", "kind": "engine"}], "problems": [], "look_at": [],
               "changed": [], "surahs": [1], "stages": stages, "stops": None, "kfgqpc": rep["kfgqpc"],
               "readings": rep["readings"], "record": {"moved": ["warsh:1"], "out": said("warsh 1: default moved")}}
        text = C.markdown(rep)
        self.assertIn("cannot be compared, since the engine's source changed", text)
        self.assertIn("- warsh 1: default moved", text)
        self.assertNotIn("reads every word as before", text)

    def test_base_data_the_engine_cannot_read_is_said(self):
        def read(root, pairs):
            if root != C.ROOT:
                raise ValueError("an old shape")
            return {}
        rep = {"surahs": [1], "problems": []}
        with mock.patch.object(C, "read_rows", read), mock.patch("mushaf_core.spine.words", return_value={}):
            C.compare_readings(rep, Path("/base"), [("warsh", 1)], {}, False, lambda s: None, lambda n, note="": None)
        self.assertIn("an old shape", rep["readings"]["unread"])


class Stops(unittest.TestCase):
    """What changed where the reader stops, which the joined reading does not show."""

    @staticmethod
    def stops(stop="p", **labels):
        out = {("1:2:2", "stop"): [stop, []]}
        out.update({("1:2:2", f"stop, {k}"): [t, []] for k, t in labels.items()})
        return out

    def test_the_stop_and_each_label(self):
        f = C.stop_changes
        self.assertEqual(f(self.stops(tashil="q"), self.stops(tashil="q")), [])
        self.assertEqual(f(self.stops("p"), self.stops("r")), [("1:2:2", "stop: p → r")])
        self.assertEqual(f(self.stops(tashil="q"), self.stops(tashil="s")), [("1:2:2", "stop, tashil: q → s")])
        self.assertEqual(f(self.stops(), self.stops(tashil="q")), [("1:2:2", "stop, tashil: now read q")])
        self.assertEqual(f(self.stops(tashil="q"), self.stops()), [("1:2:2", "stop, tashil: no longer read q")])
        ruled = {("1:2:2", "stop"): ["p", [["madd"]]]}
        self.assertEqual(f(self.stops(), ruled), [("1:2:2", "stop: same text, its rules changed")])

    def test_ruwat_of_one_change_together_and_the_rows_with_none(self):
        now = {"qalun": "r", "warsh": "r", "hafs": "p"}
        with mock.patch.object(C, "stops_of", lambda root, r, s: self.stops("p" if root != C.ROOT else now[r])):
            got = C.moved_stops(Path("/base"), [(r, 1) for r in now])
        self.assertEqual(got, {"groups": [{"slot": "1:2:2", "what": "stop: p → r", "ruwat": ["qalun", "warsh"]}],
                               "silent": ["hafs:1"]})


@needs.sources
class Planted(unittest.TestCase):
    """The engine reads a copy of the data with qalun's two values of the detached madd in the other order (the broken
    input) and as it is: the words and the stops compared are those his reading changed in."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        shutil.copytree(ROOT / "data", cls.root / "data")
        f = cls.root / "data/statements/munfasil.yaml"
        text = f.read_text(encoding="utf-8")
        assert "qalun: [qasr, tawassut]" in text
        f.write_text(text.replace("qalun: [qasr, tawassut]", "qalun: [tawassut, qasr]", 1), encoding="utf-8")

    def test_the_words_that_changed_are_qaluns(self):
        pairs = [("qalun", 108), ("bazzi", 108)]
        old, new = C.read_rows(ROOT, pairs), C.read_rows(self.root, pairs)
        changes = C.word_changes(old, new)
        self.assertEqual({c["rawi"] for c in changes}, {"qalun"})
        self.assertIn("108:1:1", {c["slot"] for c in changes})
        self.assertTrue(any("munfasil qasr → tawassut" in C.describe(c["old"], c["new"]) for c in changes))

    def test_the_stops_are_read_at_each_ayahs_end(self):
        got = C.stops_of(ROOT, "qalun", 108)
        self.assertEqual({slot.rsplit(":", 1)[0] for slot, _ in got}, {"108:1", "108:2", "108:3"})
        self.assertEqual(C.stop_changes(got, C.stops_of(self.root, "bazzi", 108)) != [],
                         got != C.stops_of(ROOT, "bazzi", 108))


class WhatIsRead(unittest.TestCase):
    def test_kinds(self):
        for path, kind in (("data/farsh_books/018.yaml", "farsh_books"), ("data/farsh_text/018.yaml", "farsh_text"),
                           ("data/statements/imala.yaml", "engine"),
                           ("data/relations/implications.yaml", "engine"), ("engine/src/ffi.rs", "engine"),
                           ("engine/Cargo.lock", "engine"), ("engine/tests/record.rs", "other"),
                           ("mushaf_model/api.py", "other"), ("data/kfgqpc_explained.yaml", "register"),
                           ("docs/checks.md", "other")):
            self.assertEqual(C.kind(path), kind, path)


class BookText(unittest.TestCase):
    RUN = " ".join(["كلمة"] * 8)  # eight Arabic words, not a quote of anything

    def test_long_run_in_code(self):
        self.assertEqual(sum(C.arabic_runs(f"# {self.RUN}\n", "tools/x.py").values()), 1)

    def test_data_allows_a_farsh_reading(self):
        self.assertEqual(C.arabic_runs(f"  reading: {self.RUN}\n", "data/farsh_books/018.yaml"), {})
        long = " ".join(["كلمة"] * 15)
        self.assertEqual(sum(C.arabic_runs(f"  reading: {long}\n", "data/farsh_books/018.yaml").values()), 1)

    def test_quran_lines_skipped(self):
        self.assertEqual(C.arabic_runs(f"  text: {self.RUN}\n", "tools/x.py"), {})

    def test_only_new_runs(self):
        old = C.arabic_runs(f"# {self.RUN}\n", "x.py")
        new = C.arabic_runs(f"# {self.RUN}\nx = 1\n", "x.py")
        self.assertEqual(new - old, {})


if __name__ == "__main__":
    unittest.main()
