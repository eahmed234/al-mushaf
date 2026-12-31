"""The checks on the data files (mushaf_model/validate.py): the files as they are have no problem, and each kind of problem
is found where one fault is planted (docs/data.md, "statements/", "relations/")."""
import copy
import tempfile
import unittest
from pathlib import Path

import yaml
from mushaf_core.paths import SPINE
from mushaf_core.spine import words as spine_words
from mushaf_core.text import letters
from mushaf_model import statements
from mushaf_model.api import hafs_text
from mushaf_model.statements import meta
from mushaf_model.validate import (candidate_forms, ends_problems, joins_problems, problems, rasm_problems,
                                   starts_problems, zaid_problems)

from . import needs


spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")
STATEMENTS = [
    {"id": "k1", "rule": "k1", "kind": "case", "where": {}, "values": {"hafs": ["a"], "default": ["a"]},
     "cite": ["wafi 1"]},
    {"id": "{key}@{place}", "rule": "table:t1", "kind": "listed", "where": {"place": ["1:1:1"]},
     "values": {"warsh": ["b"]}, "cite": ["wafi 2"]},
    {"id": "k2", "rule": "k2", "kind": "fixed", "where": {}, "values": {"default": ["x"]}, "cite": []},
]
IMPLICATIONS = [{"id": "r1", "ruwat": ["warsh"], "over": [{"key": "k1"}, {"key": "k2"}], "allowed": [["a", "x"]],
                 "cite": ["wafi 3"]}]
EQUALITIES = [{"id": "e1", "keys": ["k1", "k2"], "where": {"tag": ["mim_jam"]}, "ruwat": ["hafs"], "cite": []}]
KEYS = {"k1": {"values": ["a", "b"], "listed": "t1"}, "k2": {"values": ["x", "y"]}}


def run(statements=STATEMENTS, implications=IMPLICATIONS, equalities=EQUALITIES, lemmas=None) -> list[str]:
    with tempfile.TemporaryDirectory() as d:
        st, rel = Path(d) / "statements", Path(d) / "relations"
        st.mkdir()
        rel.mkdir()
        for name, doc in (("keys.yaml", KEYS), ("lemmas.yaml", lemmas or {"w": ["1:2:1"]}),
                          ("tags.yaml", {"t": ["1:3:1"]}), ("s.yaml", statements)):
            (st / name).write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8")
        for name, doc in (("implications.yaml", implications), ("equalities.yaml", equalities), ("sources.yaml", [])):
            (rel / name).write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8")
        return problems(st, rel)


def planted(i: int, **change) -> list[dict]:
    sts = copy.deepcopy(STATEMENTS)
    sts[i].update(change)
    return sts


KEY, TAWBAH = "bayn_suratayn", "bayn_anfal_tawbah"


def form(slot: str) -> str:
    """The word as the table lists it: its letters, a hamzah on its seat (for a word with no small letter)."""
    return "".join(c[0] for c in letters(hafs_text(slot)))


@spine
class Validate(unittest.TestCase):
    """The statements and relations: the repository's, and a small set of files with one fault each."""

    def test_the_files_have_no_problem(self):
        self.assertEqual(problems(), [])

    def test_the_small_files_have_no_problem(self):
        self.assertEqual(run(), [])

    def assertFinds(self, found: list[str], text: str):
        self.assertTrue(any(text in m for m in found), (text, found))

    def test_unknown_key_or_rule(self):
        self.assertFinds(run(planted(0, rule="k9")), "unknown key 'k9'")
        self.assertFinds(run(planted(1, rule="table:t9")), "is no key's `listed` table")

    def test_value_a_key_cannot_take(self):
        self.assertFinds(run(planted(1, values={"warsh": ["z"]})), "'z' is not a value of table:t1")
        imp = copy.deepcopy(IMPLICATIONS)
        imp[0]["allowed"] = [["a", "q"]]
        self.assertFinds(run(implications=imp), "'q' is not a value of k2")

    def test_unknown_rawi(self):
        self.assertFinds(run(planted(1, values={"nobody": ["b"]})), "unknown rāwī 'nobody'")
        imp = copy.deepcopy(IMPLICATIONS)
        imp[0]["ruwat"] = ["nobody"]
        self.assertFinds(run(implications=imp), "relations r1: unknown rāwī 'nobody'")

    def test_slot_not_on_the_spine(self):
        self.assertFinds(run(planted(1, where={"place": ["999:1:1"]})), "place 999:1:1 is not on the spine")
        self.assertFinds(run(lemmas={"w": ["999:1:1"]}), "lemmas.yaml w: slot 999:1:1 is not on the spine")

    def test_lemma_or_tag_that_names_nothing(self):
        self.assertFinds(run(planted(1, where={"lemma": ["nolemma"]})), "lemma 'nolemma' is not in lemmas.yaml")
        self.assertFinds(run(planted(1, where={"tag": ["no_such_tag"]})), "tag 'no_such_tag' names no tag")
        eq = copy.deepcopy(EQUALITIES)
        eq[0]["where"] = {"tag": ["no_such_tag"]}
        self.assertFinds(run(equalities=eq), "relations e1: tag 'no_such_tag' names no tag")

    def test_unknown_key_in_a_relation(self):
        imp = copy.deepcopy(IMPLICATIONS)
        imp[0]["over"][1] = {"key": "k9"}
        self.assertFinds(run(implications=imp), "relations r1: unknown key 'k9'")

    def test_a_farsh_word_in_a_relation(self):
        """A position on a farsh word: the word has one, and each value is a group's key that every rāwī of the row reads."""
        plain, ishmam = hafs_text("1:6:2"), hafs_text("1:6:2") + " +ishmam@2"
        imp = [{"id": "r2", "ruwat": ["khallad"], "over": [{"key": "k1"}, {"farsh": "1:6:2"}],
                "allowed": [["a", plain], ["b", ishmam]], "cite": ["wafi 3"]}]
        self.assertEqual(run(implications=imp), [])
        self.assertFinds(run(implications=[{**imp[0], "allowed": [["a", "x"]]}]), "relations r2: 'x' is no reading of theirs at 1:6:2")
        self.assertFinds(run(implications=[{**imp[0], "ruwat": ["warsh"]}]), "is no reading of theirs at 1:6:2")
        self.assertFinds(run(implications=[{**imp[0], "over": [{"key": "k1"}, {"farsh": "1:1:1"}]}]), "1:1:1 is no farsh word")

    def test_no_cite(self):
        self.assertFinds(run(planted(0, cite=[])), "k1 case: no cite")
        self.assertEqual(run(planted(0, cite=[], source=["wafi 1"])), [])   # its pages in `source`

    def test_two_statements_of_equal_rank_on_one_site(self):
        sts = copy.deepcopy(STATEMENTS) + [copy.deepcopy(STATEMENTS[1])]
        self.assertFinds(run(sts), "1:1:1 warsh k1: 2 statements of rank")


class Joins(unittest.TestCase):
    """`joins_problems`: data/statements/bayn_suratayn.yaml."""

    def test_planted_faults(self):
        good = meta("bayn_suratayn")
        self.assertEqual(joins_problems(good), [])
        for key, edit in ((KEY, lambda e: e["values"].pop("susi")),
                          (KEY, lambda e: e["values"].update(susi=["none", "x"])),
                          (KEY, lambda e: e["cite"].pop("susi")),
                          (TAWBAH, lambda e: e["values"].update(nobody=["waqf"])),
                          (TAWBAH, lambda e: e["values"].update(default=["waqf", "waqf"])),
                          (TAWBAH, lambda e: e.update(rule="x"))):
            bad = copy.deepcopy(good)
            edit(bad[key])
            self.assertTrue(joins_problems(bad))
        self.assertTrue(joins_problems({k: v for k, v in good.items() if k != "basmalah_start"}))
        self.assertTrue(joins_problems(None))


class Starts(unittest.TestCase):
    """`starts_problems`: data/statements/starts.yaml."""

    def test_faults(self):
        good = statements.meta("starts")
        self.assertEqual(starts_problems(good), [])

        def broken(change):
            t = copy.deepcopy(good)
            change(t)
            return " ".join(starts_problems(t))
        row = lambda t, i=0: t["rows"][i]   # noqa: E731
        for change, says in (
                (lambda t: row(t)["place"].append("53:50:99"), "not on the spine"),
                (lambda t: row(t)["who"][0].update(forms=["asl", "asl"]), "one twice"),
                (lambda t: row(t)["who"][0].update(forms=["asl", "ibdal"]), "one with no label"),
                (lambda t: row(t)["who"][0].update(cite=[]), "no cite"),
                (lambda t: row(t)["who"][0].update(readers="nobody"), "unknown reader"),
                (lambda t: row(t, 1)["place"].append("53:50:4"), "named already"),
                (lambda t: row(t, 2).update(when="never"), "a known `when`"),
                (lambda t: t["forms"]["asl"]["set"].update(naql="half"), "not a value of naql"),
                (lambda t: t["forms"]["lam"].update(label="kaf"), "is no wajh of start"),
                (lambda t: t["forms"]["damm"].update({"as": "nobody"}), "unknown rāwī"),
                (lambda t: t["resume"][2].update(form="on_qaf"), "no stop has"),
                (lambda t: t.update(rows=[]) or t["resume"][0].update({"from": "17:110:70"}), "not on the spine")):
            self.assertIn(says, broken(change))
        self.assertIn("missing", " ".join(starts_problems(None)))


@needs.sources
class StopEnds(unittest.TestCase):
    """How a last letter is read at a stop: data/statements/stop_ends.yaml."""

    def test_the_table_holds(self):
        self.assertEqual(ends_problems(meta("stop_ends")), [])

    def test_a_broken_table_is_caught(self):
        def broken(change):
            t = copy.deepcopy(meta("stop_ends"))
            change(t)
            return " ".join(ends_problems(t))
        self.assertIn("missing", " ".join(ends_problems(None)))
        self.assertIn("ha has no pages", broken(lambda t: t["cites"].pop("ha")))
        self.assertIn("no rule of ends.", broken(lambda t: t["cites"].update(xx=["wafi 1"])))
        self.assertIn("unknown rāwī", broken(lambda t: t["cites"]["ends"].update(nobody=["wafi 1"])))
        self.assertIn("listed twice", broken(lambda t: t["arid"]["words"].append(t["arid"]["words"][0])))
        w = spine_words()
        self.assertIn("no word before", broken(lambda t: t["arid"]["words"].append(w["2:20:25"])))
        self.assertIn("does not end in a kasrah", broken(lambda t: t["arid"]["words"].append(w["2:16:3"])))
        self.assertIn("found without the list", broken(lambda t: t["arid"]["words"].append(w["2:173:13"])))


@needs.sources
class Rasm(unittest.TestCase):
    """The stops on the rasm: data/statements/waqf_rasm.yaml."""

    def table(self) -> dict:
        return copy.deepcopy(meta("waqf_rasm"))

    def test_the_table_is_sound(self):
        self.assertEqual(rasm_problems(self.table()), [])

    def test_faults(self):
        def row(t, i):
            return next(r for r in t["rows"] if r["id"] == i)
        faults = {
            "is not on the spine": lambda t: row(t, "abati")["place"].append("12:4:99"),
            "names no list": lambda t: row(t, "open_ta").update(tag="nothing"),
            "unknown reader": lambda t: row(t, "hayhat")["who"][0].update(readers="khalaf"),
            "no `write`": lambda t: row(t, "hayhat")["who"][0].update(forms=["hah"]),
            "is no wajh": lambda t: t["write"].update(hah={"cut": 1}),
            "one twice": lambda t: row(t, "mal")["who"][0].update(forms=["on_lam", "on_lam"]),
            "no cite": lambda t: row(t, "mal")["who"][0].pop("cite"),
            "named already": lambda t: row(t, "thamma")["place"].append("39:56:4"),
            "no word of the spine is": lambda t: row(t, "ma_istifham")["words"].append("لِمِ"),
            "no word of the spine ends": lambda t: row(t, "hunna")["ends"].append("هِنِّ"),
            "unknown field": lambda t: row(t, "mal").update(plase=[]),
            "no farsh text is": lambda t: t["joined_only"][0]["words"].append("لِمِ"),
            "no words, readers or cite": lambda t: t["joined_only"][0].update(cite=[]),
            "unknown reader 'nobody'": lambda t: t["joined_only"][0].update(readers="nobody"),
        }
        for says, break_ in faults.items():
            t = self.table()
            break_(t)
            got = rasm_problems(t)
            self.assertTrue(any(says in m for m in got), (says, got[:3]))
        self.assertTrue(rasm_problems(None))


@needs.sources
class ZaidTable(unittest.TestCase):
    """data/statements/zaid_letters.yaml checked against the words the engine reads: the letters of و ف ب ل ك س before a hamzah
    that are zāʾid, and the madd letters before one (wafi 115, 122-123; muradi 143-156)."""

    def test_the_table_and_its_faults(self):
        """A candidate not listed, a count above the written letters, a root entry without a cite or not fewer than written, a
        form no word has, a madd form not listed."""
        forms, table = candidate_forms(), meta("zaid_letters")
        self.assertEqual(zaid_problems(table, forms), [])
        root, zaid, madd = form("2:90:1"), form("2:23:9"), form("9:37:2")

        def broken(edit):
            t = copy.deepcopy(table)
            edit(t)
            return zaid_problems(t, forms)
        for fault, edit in (
                ("not listed", lambda t: t["prefix"]["root"].pop(root)),
                ("letters are written", lambda t: t["prefix"]["zaid"].update({zaid: 2})),
                ("no cite", lambda t: t["prefix"]["root"][root].pop("cite")),
                ("not fewer", lambda t: t["prefix"]["root"][root].update(zaid=1)),
                ("no word's form", lambda t: t["prefix"]["zaid"].update({"\u0621" * 3: 1})),
                ("not listed", lambda t: t["madd"]["zaid"].remove(madd))):
            self.assertTrue(any(fault in x for x in broken(edit)), fault)
        missing, = zaid_problems(None, forms)
        self.assertTrue(missing.startswith("zaid_letters.yaml: missing"), missing)


if __name__ == "__main__":
    unittest.main()
