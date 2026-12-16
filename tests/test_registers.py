"""The registers that let a difference or a missing cite pass are bounded.

A register is an escape hatch: data/kfgqpc_explained.yaml sets KFGQPC differences aside, data/usul_problems.yaml holds the
uṣūl problems not yet fixed, and the rows of data/relations/ with no cite rest on no page. Nothing here judges a row; each
register is well formed (the checking functions below), and its size has a ceiling written as a literal in this file, so
that a register may shrink with no edit here but growing it needs the literal raised on purpose, in the same commit and
with a reason. Each checking function is given a broken copy of the register by a twin test, and must name the break.
"""
import copy
import re
import unittest
from pathlib import Path

import yaml

from pipeline import usul_problems as up
from tests import needs

DATA = Path(__file__).resolve().parent.parent / "data"

# Ceilings, pinned 2026-12-14 from the committed data; they may only change with a reason in the commit.
EXPLAINED_PAIRS_MAX = 727        # the (rāwī, slot) pairs of kfgqpc_explained.yaml
EXPLAINED_GROUPS_MAX = 33        # its groups
PROBLEMS_UNFIXED_MAX = 1         # usul_problems.yaml entries with status open or ruled (today: one open, none ruled)
EQUALITIES_NO_CITE_MAX = 45      # data/relations/equalities.yaml rows with an empty cite (the `tied:` rows; not judged here)
IMPLICATIONS_NO_CITE_MAX = 0     # data/relations/implications.yaml rows with an empty cite
# Groups whose whole cite is "mechanical" (a print artefact of KFGQPC's: no book page reads it). Pinned 2026-12-14; a
# group may leave this set by gaining a page, and no group may join it.
MECHANICAL_ONLY = {"kfgqpc_missing_vowel", "kfgqpc_rasm_alif", "kfgqpc_allati", "tanwin_check_azir", "kfgqpc_decomposed_hamzah"}

BOOK_PAGE = re.compile(r"\b(?:wafi|idah|budur|futuh|faraid|bayan|murshid|ghayth-1)\s+\d+")
SLOT = re.compile(r"^\d+:\d+:\d+$")


def load_explained() -> list[dict]:
    return yaml.safe_load((DATA / "kfgqpc_explained.yaml").read_text(encoding="utf-8"))


def pairs(groups: list[dict]) -> list[tuple[str, str]]:
    return [(r, str(s)) for g in groups for r, ss in g["ruwat"].items() for s in ss]


def explained_problems(groups: list[dict], *, ruwat, printed, slots=None) -> list[str]:
    """What is wrong with the groups of kfgqpc_explained.yaml: an empty id, reason or cite, a cite with no book and page
    (but for the groups of MECHANICAL_ONLY, whose whole cite is `mechanical`), a `words` that is not the number of
    (rāwī, slot) pairs, an unknown rāwī, a rāwī KFGQPC does not print, a slot not on the spine (when `slots` is given),
    a slot twice for one rāwī, an id used twice."""
    out, ids, seen = [], set(), {}
    for i, g in enumerate(groups):
        name = g.get("id") or f"#{i}"
        for k in ("id", "reason", "cite"):
            if not str(g.get(k) or "").strip():
                out.append(f"{name}: empty `{k}`")
        if name in ids:
            out.append(f"{name}: id used twice")
        ids.add(name)
        cite = str(g.get("cite") or "")
        if cite.strip() == "mechanical":
            if name not in MECHANICAL_ONLY:
                out.append(f"{name}: cite is only `mechanical` and the group is not in MECHANICAL_ONLY")
        elif cite.strip() and not (any(up.CITE.match(t.strip()) for t in cite.split(",")) and BOOK_PAGE.search(cite)):
            out.append(f"{name}: cite {cite!r} names no book and page")
        n = sum(len(ss) for ss in (g.get("ruwat") or {}).values())
        if g.get("words") != n:
            out.append(f"{name}: words is {g.get('words')!r}, the (rāwī, slot) pairs are {n}")
        for r, ss in (g.get("ruwat") or {}).items():
            if r not in ruwat:
                out.append(f"{name}: unknown rāwī {r!r}")
            elif r not in printed:
                out.append(f"{name}: KFGQPC prints no riwāyah of {r!r}")
            for s in ss:
                s = str(s)
                if not SLOT.match(s) or (slots is not None and s not in slots):
                    out.append(f"{name}: {r} slot {s} is not a word of the spine")
                if (r, s) in seen:
                    out.append(f"{name}: {r} {s} is already in {seen[r, s]}")
                seen[r, s] = name
    return out


def ceiling_problems(groups: list[dict]) -> list[str]:
    out = []
    if len(groups) > EXPLAINED_GROUPS_MAX:
        out.append(f"{len(groups)} groups: more than {EXPLAINED_GROUPS_MAX}")
    if len(pairs(groups)) > EXPLAINED_PAIRS_MAX:
        out.append(f"{len(pairs(groups))} pairs: more than {EXPLAINED_PAIRS_MAX}")
    return out


def unfixed(entries: list[dict]) -> int:
    return sum(e.get("status") in ("open", "ruled") for e in entries)


def no_cite(rows: list[dict]) -> list[str]:
    return [r["id"] for r in rows if not r.get("cite")]


def printed_ruwat() -> set[str]:
    from checks.kfgqpc import FILES
    return set(FILES)


class KfgqpcExplained(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mushaf_core.ruwat import RUWAT
        cls.groups = load_explained()
        cls.known = set(RUWAT)
        cls.printed = printed_ruwat()

    def check(self, groups, **kw):
        return explained_problems(groups, ruwat=self.known, printed=self.printed, **kw)

    def test_the_register_is_well_formed(self):
        self.assertEqual(self.check(self.groups), [])

    @needs.sources
    def test_every_slot_is_on_the_spine(self):
        from mushaf_core.spine import words
        self.assertEqual(self.check(self.groups, slots=words()), [])

    def test_the_mechanical_set_is_the_groups_that_cite_nothing_else(self):
        only = {g["id"] for g in self.groups if g["cite"].strip() == "mechanical"}
        self.assertEqual(only, MECHANICAL_ONLY)

    def test_ceiling(self):
        self.assertEqual(ceiling_problems(self.groups), [])

    def test_printed_riwayat_are_the_eight_of_the_mirror(self):
        self.assertEqual(self.printed, {"hafs", "shuba", "warsh", "qalun", "bazzi", "qunbul", "duri_abuamr", "susi"})
        for g in self.groups:
            self.assertLessEqual(set(g["ruwat"]), self.printed, g["id"])

    # --- planted twins: each rule is given a broken copy and must name the group -----------------------------------

    def plant(self, edit, **kw):
        groups = copy.deepcopy(self.groups)
        edit(groups)
        return self.check(groups, **kw)

    def test_planted_empty_id_reason_cite(self):
        for k in ("id", "reason", "cite"):
            got = self.plant(lambda gs, k=k: gs[1].__setitem__(k, "  "))
            self.assertTrue(any(f"empty `{k}`" in p for p in got), (k, got))

    def test_planted_cite_without_a_page(self):
        for cite in ("wafi", "memory", "STATUS 2026-12-02"):
            got = self.plant(lambda gs, c=cite: gs[1].__setitem__("cite", c))
            self.assertEqual([p for p in got if "names no book and page" in p],
                             [f"{self.groups[1]['id']}: cite {cite!r} names no book and page"], cite)

    def test_planted_new_mechanical_group(self):
        got = self.plant(lambda gs: gs[1].__setitem__("cite", "mechanical"))
        self.assertEqual(got, [f"{self.groups[1]['id']}: cite is only `mechanical` and the group is not in MECHANICAL_ONLY"])

    def test_planted_wrong_words_count(self):
        got = self.plant(lambda gs: gs[2].__setitem__("words", gs[2]["words"] + 1))
        self.assertEqual(got, [f"{self.groups[2]['id']}: words is {self.groups[2]['words'] + 1}, "
                               f"the (rāwī, slot) pairs are {self.groups[2]['words']}"])

    def test_planted_unknown_and_unprinted_rawi(self):
        def unknown(gs):
            gs[2]["ruwat"]["nobody"] = []
        self.assertEqual(self.plant(unknown), [f"{self.groups[2]['id']}: unknown rāwī 'nobody'"])

        def unprinted(gs):
            gs[2]["ruwat"]["hisham"] = []
        self.assertEqual(self.plant(unprinted), [f"{self.groups[2]['id']}: KFGQPC prints no riwāyah of 'hisham'"])

    def test_planted_slot_not_on_the_spine(self):
        r = next(iter(self.groups[2]["ruwat"]))

        def plant(gs):
            gs[2]["ruwat"][r] = [*gs[2]["ruwat"][r], "999:1:1"]
            gs[2]["words"] += 1
        on_spine = {s for _, s in pairs(self.groups)}   # (a stand-in for the spine's words: the register's own slots)
        self.assertEqual(self.plant(plant, slots=on_spine), [f"{self.groups[2]['id']}: {r} slot 999:1:1 is not a word of the spine"])
        self.assertEqual(self.plant(plant, slots=on_spine | {"999:1:1"}), [])

    def test_planted_slot_that_is_no_slot(self):
        r = next(iter(self.groups[2]["ruwat"]))

        def plant(gs):
            gs[2]["ruwat"][r] = [*gs[2]["ruwat"][r], "2:5"]
            gs[2]["words"] += 1
        self.assertEqual(self.plant(plant), [f"{self.groups[2]['id']}: {r} slot 2:5 is not a word of the spine"])

    def test_planted_slot_twice_for_a_rawi(self):
        def plant(gs):
            r, ss = next(iter(gs[3]["ruwat"].items()))
            gs[3]["ruwat"][r] = [*ss, gs[0]["ruwat"][r][0]] if r in gs[0]["ruwat"] else ss
            gs[3]["words"] = sum(len(v) for v in gs[3]["ruwat"].values())
        r = next(iter(self.groups[3]["ruwat"]))
        self.assertIn(r, self.groups[0]["ruwat"])   # (the planted copy needs a rāwī both groups have)
        got = self.plant(plant)
        self.assertEqual(got, [f"{self.groups[3]['id']}: {r} {self.groups[0]['ruwat'][r][0]} is already in "
                                f"{self.groups[0]['id']}"])

    def test_planted_id_used_twice(self):
        got = self.plant(lambda gs: gs[2].__setitem__("id", gs[1]["id"]))
        self.assertEqual(got, [f"{self.groups[1]['id']}: id used twice"])

    def test_planted_growth_is_over_the_ceiling(self):
        """Pairs added up to one past the literal, and a group added up to one past its literal, are each named."""
        grown = copy.deepcopy(self.groups)
        r = next(iter(grown[2]["ruwat"]))
        extra = EXPLAINED_PAIRS_MAX + 1 - len(pairs(grown))
        grown[2]["ruwat"][r] += [f"900:1:{n}" for n in range(extra)]
        self.assertEqual(ceiling_problems(grown), [f"{EXPLAINED_PAIRS_MAX + 1} pairs: more than {EXPLAINED_PAIRS_MAX}"])
        more = [*self.groups] + [{**self.groups[0], "id": f"g{n}"} for n in range(EXPLAINED_GROUPS_MAX + 1 - len(self.groups))]
        self.assertIn(f"{EXPLAINED_GROUPS_MAX + 1} groups: more than {EXPLAINED_GROUPS_MAX}", ceiling_problems(more))


class UsulProblems(unittest.TestCase):
    def test_unfixed_entries_have_a_ceiling(self):
        self.assertLessEqual(unfixed(up.load()), PROBLEMS_UNFIXED_MAX)

    def test_planted_open_and_ruled_entries_are_counted(self):
        es = up.load()
        base = unfixed(es)
        fixed = next(e for e in es if e["status"] == "fixed")
        self.assertEqual(unfixed([*es, {**fixed, "id": "x1", "status": "open"}]), base + 1)
        self.assertEqual(unfixed([*es, {**fixed, "id": "x2", "status": "ruled"}]), base + 1)
        self.assertEqual(unfixed([*es, {**fixed, "id": "x3"}]), base)
        grown = [*es] + [{**fixed, "id": f"y{n}", "status": "open"} for n in range(PROBLEMS_UNFIXED_MAX + 1 - base)]
        self.assertGreater(unfixed(grown), PROBLEMS_UNFIXED_MAX)


class RelationCites(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eq = yaml.safe_load((DATA / "relations" / "equalities.yaml").read_text(encoding="utf-8"))
        cls.im = yaml.safe_load((DATA / "relations" / "implications.yaml").read_text(encoding="utf-8"))

    def test_rows_with_no_cite_have_a_ceiling(self):
        self.assertLessEqual(len(no_cite(self.eq)), EQUALITIES_NO_CITE_MAX)
        self.assertLessEqual(len(no_cite(self.im)), IMPLICATIONS_NO_CITE_MAX)

    def test_every_equality_with_no_cite_is_a_tie(self):
        """The rows without a cite are the `tied:` rows (a key tied to another's values), none a ruling on a page."""
        self.assertTrue(all(i.startswith("tied:") for i in no_cite(self.eq)))

    def test_planted_row_with_no_cite_is_counted(self):
        extra = {**self.im[0], "id": "planted", "cite": []}
        self.assertEqual(no_cite([*self.im, extra]), ["planted"])
        self.assertGreater(len(no_cite([*self.im, extra])), IMPLICATIONS_NO_CITE_MAX)
        self.assertEqual(no_cite([*self.im, {**extra, "cite": None}]), ["planted"])
        self.assertEqual(no_cite([*self.im, {**extra, "cite": ["wafi 1"]}]), [])
        grown = [*self.eq] + [{**self.eq[0], "id": f"p{n}", "cite": []}
                              for n in range(EQUALITIES_NO_CITE_MAX + 1 - len(no_cite(self.eq)))]
        self.assertGreater(len(no_cite(grown)), EQUALITIES_NO_CITE_MAX)


if __name__ == "__main__":
    unittest.main()
