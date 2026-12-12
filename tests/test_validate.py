"""mushaf_model.validate: the statements and relations files as they are have no problem, and each kind of problem is
found in a small set of files with one fault planted (docs/data.md, "statements/", "relations/")."""
import copy
import tempfile
import unittest
from pathlib import Path

import yaml

from mushaf_model.sources import SPINE
from mushaf_model.validate import problems

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")

KEYS = {"k1": {"values": ["a", "b"], "listed": "t1"}, "k2": {"values": ["x", "y"]}}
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


@spine
class Validate(unittest.TestCase):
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

    def test_no_cite(self):
        self.assertFinds(run(planted(0, cite=[])), "k1 case: no cite")
        self.assertEqual(run(planted(0, cite=[], source=["wafi 1"])), [])   # its pages in `source`

    def test_two_statements_of_equal_rank_on_one_site(self):
        sts = copy.deepcopy(STATEMENTS) + [copy.deepcopy(STATEMENTS[1])]
        self.assertFinds(run(sts), "1:1:1 warsh k1: 2 statements of rank")


if __name__ == "__main__":
    unittest.main()
