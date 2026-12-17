"""tools/check.py: the file checks report what an edit broke (and only that), a reading's change is told in words, a word
KFGQPC agreed with and now differs is a problem, and the kind of file edited decides which sūrahs are read. Each check is
given a broken copy of today's data; the readings' comparison gets hand-made snapshots (no engine run)."""
import shutil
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

    @classmethod
    def setUpClass(cls):
        cls.ctx = C.Ctx()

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
        before = fn(self.data, self.ctx)
        d = self.load(f)
        change(d)
        dump(d, self.data / f)
        found, _ = C.new_only(before, fn(self.data, self.ctx))
        return [x["message"] for x in found]


class FarshBooks(DataCopy):
    files = ("farsh_books/002.yaml",)

    def test_unchanged_copy_finds_nothing_new(self):
        self.assertEqual(self.broken(C.farsh_books_findings, "farsh_books/002.yaml", lambda d: None), [])

    def test_surah_with_no_farsh_is_not_a_problem(self):
        """combine writes only the header comment for a sūrah with no farsh (093): no finding; a mapping still is one."""
        (self.data / "farsh_books" / "093.yaml").write_text("# Farsh of surah 93: nothing\n", encoding="utf-8")
        self.assertEqual(C.farsh_books_findings(self.data, self.ctx), [])
        (self.data / "farsh_books" / "093.yaml").write_text("a: 1\n", encoding="utf-8")
        found = [x["message"] for x in C.farsh_books_findings(self.data, self.ctx)]
        self.assertIn("is not a list of entries", found)

    def test_qari_name_for_rawi_ids(self):
        def change(d):
            d[1]["options"][0]["readers"].append("nafi")
        found = self.broken(C.farsh_books_findings, "farsh_books/002.yaml", change)
        self.assertTrue(any("unknown rāwī ids ['nafi']" in m for m in found), found)

    def test_cite_without_a_page(self):
        def change(d):
            d[1]["options"][0]["cite"] = "wafi"
        found = self.broken(C.farsh_books_findings, "farsh_books/002.yaml", change)
        self.assertTrue(any("cite 'wafi'" in m for m in found), found)

    def test_place_off_the_spine_or_in_another_surah(self):
        def change(d):
            d[1]["place"] = ["2:999:1", "3:1:1"]
        found = self.broken(C.farsh_books_findings, "farsh_books/002.yaml", change)
        self.assertTrue(any("2:999:1 is not a slot" in m for m in found), found)
        self.assertTrue(any("3:1:1 is not in sūrah 2" in m for m in found), found)

    def test_khulf_outside_the_readers(self):
        def change(d):
            d[1]["options"][0]["khulf"] = ["idris"] if "idris" not in d[1]["options"][0]["readers"] else ["qalun"]
        found = self.broken(C.farsh_books_findings, "farsh_books/002.yaml", change)
        self.assertTrue(any("`khulf` names" in m for m in found), found)


class FarshText(DataCopy):
    files = ("farsh_books/002.yaml", "farsh_text/002.yaml")

    def test_unchanged_copy_finds_nothing_new(self):
        self.assertEqual(self.broken(C.farsh_text_findings, "farsh_text/002.yaml", lambda d: None), [])

    def test_rawi_moved_to_another_group(self):
        """Warsh put in Ḥafṣ's group at 2:10:12 while data/farsh_books still gives him the other option (the trial edit)."""
        def change(d):
            g = d["2:10:12"]["groups"]
            next(x for x in g if "warsh" in x["readers"] and not x.get("base"))["readers"].remove("warsh")
            next(x for x in g if x.get("base"))["readers"].append("warsh")
        found = self.broken(C.farsh_text_findings, "farsh_text/002.yaml", change)
        self.assertTrue(any("warsh read this text" in m and "disagree" in m for m in found), found)

    def test_rawi_left_out(self):
        def change(d):
            for g in d["2:10:12"]["groups"]:
                if "warsh" in g["readers"]:
                    g["readers"].remove("warsh")
        found = self.broken(C.farsh_text_findings, "farsh_text/002.yaml", change)
        self.assertTrue(any("no group reads for ['warsh']" in m for m in found), found)

    def test_base_group_text_not_hafs(self):
        def change(d):
            g = next(g for g in d["2:10:12"]["groups"] if g.get("base"))
            g["text"] = d["2:10:12"]["groups"][0]["text"] if not d["2:10:12"]["groups"][0].get("base") else "x"
        found = self.broken(C.farsh_text_findings, "farsh_text/002.yaml", change)
        self.assertTrue(any("`base` group must hold" in m for m in found), found)

    def test_entry_inserted_above_shifts_the_from_indices(self):
        """A new place put at the top of data/farsh_books/002.yaml: every `from` of 002 now names the wrong entry."""
        def change(d):
            d.insert(0, dict(d[0]))
        found = self.broken(C.farsh_books_findings, "farsh_books/002.yaml", change)
        self.assertEqual(found, [])  # (the farsh_books file itself is well formed)
        now, _ = C.new_only([], C.farsh_text_findings(self.data, self.ctx))
        self.assertTrue(any("shifts the indices" in x["message"] for x in now))


class FarshEdits(DataCopy):
    files = ("farsh_edits/009.yaml", "farsh_books/009.yaml")

    def test_unchanged_copy_finds_nothing_new(self):
        self.assertEqual(self.broken(C.farsh_edits_findings, "farsh_edits/009.yaml", lambda d: None), [])

    def test_misspelt_rawi(self):
        def change(d):
            d[0]["text"] = {"ibn_wardaan": next(iter(d[0]["text"].values()))}
        self.assertTrue(any("unknown name 'ibn_wardaan'" in m
                            for m in self.broken(C.farsh_edits_findings, "farsh_edits/009.yaml", change)))

    def test_slot_edited_twice(self):
        def change(d):
            d[1]["at"] = d[0]["at"]
        self.assertTrue(any("edited twice" in m for m in self.broken(C.farsh_edits_findings, "farsh_edits/009.yaml", change)))

    def test_changes_listed_by_slot(self):
        from unittest import mock
        now = Path(self.tmp.name) / "now"
        (now / "data/farsh_edits").mkdir(parents=True)
        d = self.load("farsh_edits/009.yaml")
        d[0]["note"] = "another note"
        dump(d[:1], now / "data/farsh_edits/009.yaml")
        with mock.patch.object(C, "ROOT", now):
            got = C.farsh_edit_changes(self.data.parent, "data/farsh_edits/009.yaml")
        self.assertEqual([(c["place"], c["change"]) for c in got], [([d[0]["at"]], "changed"), ([d[1]["at"]], "removed")])


class Statements(unittest.TestCase):
    def test_validator_findings(self):
        """statements_findings reports mushaf_model.validate's problems for the data directory it is given (the
        validator's own broken inputs are tests/test_validate.py's)."""
        from unittest import mock
        seen = []
        with mock.patch("mushaf_model.validate.problems", lambda st, rel: seen.append((st, rel)) or ["a problem"]):
            got = C.statements_findings(Path("/x/data"), None)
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
            got = C.statements_findings(data, None)
        msgs = [x["message"] for x in got]
        self.assertEqual({x["check"] for x in got}, {"statements"})
        self.assertEqual(len(msgs), 2, msgs)
        self.assertTrue(any("unknown rāwī 'nobody'" in m for m in msgs), msgs)
        self.assertTrue(any("'no_such_wajh' is not a value of" in m for m in msgs), msgs)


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


class Stops(unittest.TestCase):
    """What changed where the reader stops, which the joined reading does not show."""

    @staticmethod
    def stops(stop="p", joined="a", waqf=None, rules=()):
        return [{"ayah": 2, "keys": [], "words": [{"slot": "1:2:1", "text": joined, "rules": []}, {"slot": "1:2:2", "text": stop, "rules": list(rules)}],
                 "waqf": waqf or {}}]

    def test_the_stop_and_each_label(self):
        lab = lambda t: {"tashil": {"1:2:2": {"slot": "1:2:2", "text": t}}}  # noqa: E731
        f = C.stop_changes
        self.assertEqual(f(self.stops(waqf=lab("q")), self.stops(waqf=lab("q"))), [])
        self.assertEqual(f(self.stops("p"), self.stops("r")), [("1:2:2", "stop: p → r")])
        self.assertEqual(f(self.stops(waqf=lab("q")), self.stops(waqf=lab("s"))), [("1:2:2", "stop, tashil: q → s")])
        self.assertEqual(f(self.stops(), self.stops(waqf=lab("q"))), [("1:2:2", "stop, tashil: now read q")])
        self.assertEqual(f(self.stops(waqf=lab("q")), self.stops()), [("1:2:2", "stop, tashil: no longer read q")])
        self.assertEqual(f(self.stops(), self.stops(waqf={"hadhf": {}})), [("1:2:2", "stop, hadhf: now read p")])
        self.assertEqual(f(self.stops(), self.stops(waqf={"hadhf": {"error": "x"}})), [("1:2:2", "stop, hadhf: now read refused: x")])
        self.assertEqual(f(self.stops(), self.stops(rules=["madd"])), [("1:2:2", "stop: same text, its rules changed")])
        self.assertEqual(f(self.stops(joined="a"), self.stops(joined="b")), [])   # (`word_changes` has it)

    def test_in_the_report_with_the_rows_that_cannot_be_compared(self):
        from tools import recorded
        caps = {"hamza": ({"stops": self.stops("p")}, {"stops": self.stops("r")}), "warsh": ({"stops": self.stops()},) * 2}
        caps["khallad"] = caps["hamza"]
        with mock.patch.object(recorded, "captures", lambda r, s, want, have: caps.get(r)):
            got = C.moved_stops({(r, 1): (["x"], ["y"]) for r in ("hamza", "khallad", "warsh", "hafs")})
        self.assertEqual(got, {"groups": [{"slot": "1:2:2", "what": "stop: p → r", "ruwat": ["hamza", "khallad"]}],
                               "silent": ["warsh:1"], "unread": ["hafs:1"]})
        rep = {"base": "HEAD", "files": [{"path": "x", "kind": "engine"}], "problems": [], "look_at": [], "changed": [], "surahs": [1],
               "readings": {"groups": []}, "kfgqpc": {"fixed": []}, "stops": got, "stages": []}
        text = C.markdown(rep)
        self.assertIn("- 1:2:2 [hamza khallad] stop: p → r", text)
        self.assertIn("could not be compared", text)
        self.assertIn("1 rows moved in neither list", text)
        self.assertIn("warsh:1", text)
        self.assertIn("hafs:1", text)

    def test_a_capture_that_is_not_the_row_is_not_compared(self):
        import gzip
        import json
        from tools import recorded
        with tempfile.TemporaryDirectory() as d, mock.patch.object(recorded, "LOCAL", Path(d)):
            for root, h in ((Path(d), "old"), (Path(d) / ".now", "new")):
                p = recorded._path(root, "warsh", 1)
                p.parent.mkdir(parents=True)
                with gzip.open(p, "wt", encoding="utf-8") as f:
                    json.dump({"hashes": [h], "out": {"stops": h}}, f)
            self.assertEqual(recorded.captures("warsh", 1, ["old"], ["new"]), ({"stops": "old"}, {"stops": "new"}))
            self.assertIsNone(recorded.captures("warsh", 1, ["older"], ["new"]))
            self.assertIsNone(recorded.captures("warsh", 1, ["old"], ["newer"]))


class WhatIsRead(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(C.kind("data/farsh_books/018.yaml"), "farsh_books")
        self.assertEqual(C.kind("data/farsh_text/018.yaml"), "farsh_text")
        self.assertEqual(C.kind("data/farsh_edits/018.yaml"), "farsh_edits")
        self.assertEqual(C.kind("data/statements/imala.yaml"), "engine")
        self.assertEqual(C.kind("data/relations/implications.yaml"), "engine")
        self.assertEqual(C.kind("mushaf_core/api.py"), "engine")
        self.assertEqual(C.kind("mushaf_core/farsh_features.py"), "engine")
        self.assertEqual(C.kind("mushaf_model/rules.py"), "engine")   # (the engine since stage 4: all 114 read)
        self.assertEqual(C.kind("mushaf_core/cache.py"), "register")
        self.assertEqual(C.kind("data/kfgqpc_explained.yaml"), "register")
        self.assertEqual(C.kind("pipeline/farsh_fixes.py"), "farsh_code")
        self.assertEqual(C.kind("docs/checks.md"), "other")

    def test_surahs(self):
        self.assertEqual(C.surahs_to_read([{"path": "data/farsh_books/018.yaml", "kind": "farsh_books", "surahs": [18]}]), [18])
        self.assertEqual(C.surahs_to_read([{"path": "data/farsh_text/002.yaml", "kind": "farsh_text", "surahs": [3]}]), [2, 3])
        self.assertEqual(C.surahs_to_read([{"path": "data/farsh_edits/009.yaml", "kind": "farsh_edits", "surahs": [9]}]), [9])
        self.assertEqual(C.surahs_to_read([{"path": "data/statements/imala.yaml", "kind": "engine"}]), C.ALL)
        self.assertEqual(C.surahs_to_read([{"path": "docs/x.md", "kind": "other"}]), [])


class TextBookkeeping(unittest.TestCase):
    """A farsh_text entry whose case key or `from` entry index moved (a re-pack, an entry inserted above) is no change;
    its groups' text is."""

    def test_bookkeeping_is_no_change(self):
        a = {"hafs": "x", "case": "k001", "groups": [{"text": "y", "from": ["009#5 idah 269: r"]}]}
        b = {"hafs": "x", "case": "k007", "groups": [{"text": "y", "from": ["009#6 idah 269: r"]}]}
        self.assertEqual(C._text_entry(a), C._text_entry(b))
        self.assertNotEqual(C._text_entry(a), C._text_entry({**b, "groups": [{"text": "z", "from": ["009#6 idah 269: r"]}]}))


class BookText(unittest.TestCase):
    RUN = " ".join(["كلمة"] * 8)  # eight Arabic words, not a quote of anything

    def test_long_run_in_code(self):
        self.assertEqual(sum(C.arabic_runs(f"# {self.RUN}\n", "pipeline/x.py").values()), 1)

    def test_data_allows_a_farsh_reading(self):
        self.assertEqual(C.arabic_runs(f"  reading: {self.RUN}\n", "data/farsh_books/018.yaml"), {})
        long = " ".join(["كلمة"] * 15)
        self.assertEqual(sum(C.arabic_runs(f"  reading: {long}\n", "data/farsh_books/018.yaml").values()), 1)

    def test_quran_lines_skipped(self):
        self.assertEqual(C.arabic_runs(f"  text: {self.RUN}\n", "pipeline/x.py"), {})

    def test_only_new_runs(self):
        old = C.arabic_runs(f"# {self.RUN}\n", "x.py")
        new = C.arabic_runs(f"# {self.RUN}\nx = 1\n", "x.py")
        self.assertEqual(new - old, {})


if __name__ == "__main__":
    unittest.main()
