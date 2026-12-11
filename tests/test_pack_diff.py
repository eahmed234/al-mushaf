"""The pack diff of stage 2 (docs/usul-model.md §8): tools/pack_diff.py names each difference of a page pack built from
the model by stage 1's reasons, or reports it. Here one page (Qālūn's 596, a sūrah's end read on into the next) built
by both engines (render.pack.build_page), and for each check a pack tampered with that it catches: a word's text (also
where stage 1 has a reason for another part of the same word), a rule row, a key's values and a key dropped, a mark, a
var item under a choice, a choice one pack refuses, a constraint row, a catalogue field, the stage-3 `relations` field; the old engine's own pack against itself is equal; a
default item's difference carried into a choice's item takes the default's reason. No Arabic is typed here.
"""
import copy
import sys
import unittest
from collections import Counter
from functools import lru_cache
from pathlib import Path

from mushaf_model.sources import SPINE

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")
RAWI, PAGE = "qalun", 596


@lru_cache(maxsize=1)
def _engines():
    from mushaf_data.api import Mushaf as Old
    from mushaf_model.api import Mushaf as New
    return Old(), New()


@lru_cache(maxsize=1)
def _packs():
    from render import pack as RP
    m, F = _engines()
    return RP.build_page(m, RAWI, PAGE)[0], RP.build_page(F, RAWI, PAGE)[0]


def _PD():
    import pack_diff as PD
    return PD


@lru_cache(maxsize=1)
def _stage1():   # (its reads are cached; `used` is only read by predicted_absent)
    m, F = _engines()
    return _PD().Stage1(m, F, RAWI, PAGE, _packs()[0])


def _bad(diffs) -> list:
    return [d for d in diffs if not d["reason"]]


def _quiet_slot(S, pack, need=lambda it: True):
    """A word item of the page that stage 1's default read leaves alone (no difference of either read at its slot)."""
    touched = {d[3] for d in S.read({})[0]} | {d[3] for d in S.hafs()}
    return next(it for ln in pack["view"]["lines"] for it in ln.get("items", [])
                if it["t"] == "word" and it["slot"] not in touched and need(it))


def _item(pack, slot):
    return next(it for ln in pack["view"]["lines"] for it in ln.get("items", []) if it.get("slot") == slot
                and it["t"] == "word")


@spine
class Page(unittest.TestCase):

    def test_old_against_itself(self):
        O = _packs()[0]
        self.assertEqual(_PD().page_diff(_stage1(), O, copy.deepcopy(O)), [])

    def test_model_named(self):
        O, N = _packs()
        d = _PD().page_diff(_stage1(), O, N)
        self.assertTrue(d, "the model's pack differs from the old one on this page (stage 1's reasons)")
        self.assertEqual(_bad(d), [])
        self.assertIn("site:silah_ha_mutaharrik", {x["reason"] for x in d})

    def test_carried(self):
        """A var item that differs from the old one exactly as the default item does takes the default's reason; a
        difference of the var item alone is named only by the choice's own read (here: caught)."""
        PD = _PD()
        O, N = copy.deepcopy(_packs()[0]), copy.deepcopy(_packs()[0])
        S = _stage1()
        x = next(d[3] for d in S.read({})[0] if d[0] and d[2] == "rule new only")   # a word stage 1 names a new row on
        deps, table = next(iter(O["var"].values()))
        combo = next(iter(table))
        row = {"cat": "test_cat", "wajh": "w", "differs": False, "text_visible": False, "placed": False}
        cat = next(d[4] for d in S.read({})[0] if d[3] == x and d[2] == "rule new only")
        for P in (O, N):
            P["var"][x] = [deps, {combo: copy.deepcopy(_item(P, x))}]
        for it in (_item(N, x), N["var"][x][1][combo]):
            it.setdefault("rules", []).append({**row, "cat": cat})
        d = PD.page_diff(S, O, N)
        self.assertEqual(sorted(x["how"] for x in d), ["carried", "named"], d)
        N["var"][x][1][combo]["rules"].append(dict(row))
        d = PD.page_diff(S, O, N)
        self.assertEqual([(x["aspect"], x["how"].split(" (")[0]) for x in _bad(d)], [("rule+", "unpredicted")])


@spine
class Tampered(unittest.TestCase):
    """The old engine's pack with one part changed, against itself: every change is caught (not named)."""

    def diff(self, change):
        O = _packs()[0]
        T = copy.deepcopy(O)
        S = _stage1()
        change(T, S)
        return _PD().page_diff(S, O, T)

    def assertCaught(self, d, aspect):
        self.assertTrue(d)
        self.assertEqual(_bad(d), d, d)
        self.assertIn(aspect, {x["aspect"] for x in d})

    def test_text(self):
        def change(T, S):
            it = _quiet_slot(S, T, lambda it: it.get("text"))
            it["text"] = it["text"][::-1]
        self.assertCaught(self.diff(change), "word.text")

    def test_text_where_stage1_names_a_row(self):
        """A text changed on a word where stage 1 names a rule row only: the row's reason does not cover a text."""
        def change(T, S):
            reads = S.read({})[0]
            texts = {d[3] for d in reads if d[2].startswith("word.")}
            slot = next(d[3] for d in reads if d[0] and d[2] == "rule new only" and d[3] not in texts
                        and any(it.get("slot") == d[3] for ln in T["view"]["lines"] for it in ln.get("items", [])))
            it = _item(T, slot)
            it["text"] = it["text"][::-1]
        d = self.diff(change)
        self.assertEqual([x["aspect"] for x in d], ["word.text"])
        self.assertEqual(_bad(d), d)

    def test_rule_row(self):
        def change(T, S):
            it = _quiet_slot(S, T, lambda it: it.get("rules") and not it.get("marks") and not it.get("bars"))
            it["rules"].pop()
        self.assertCaught(self.diff(change), "rule-")

    def test_mark(self):
        def change(T, S):
            it = _quiet_slot(S, T, lambda it: it.get("marks"))
            it["marks"][0]["cp"] = [[0, 1]] if it["marks"][0]["cp"] != [[0, 1]] else [[0, 2]]
        self.assertCaught(self.diff(change), "mark")

    def test_key_values(self):
        def change(T, S):
            T["keys"][0][1] = T["keys"][0][1] + ["no_such_wajh"]
        self.assertCaught(self.diff(change), "key.values")

    def test_key_dropped(self):
        def change(T, S):   # (a key stage 1 has no difference for)
            used = {d for deps, _ in T["var"].values() for d in deps}
            i = max(i for i, (k, w, kind) in enumerate(T["keys"]) if i not in used and k not in T["tied"]
                    and k not in set(T["tied"].values()) and k not in S.keys()["key"])
            T["keys"].pop(i)
            assert all(d < i for deps, _ in T["var"].values() for d in deps)
        self.assertCaught(self.diff(change), "key-")

    def test_var_item(self):
        def change(T, S):
            slot, (deps, table) = next(iter(T["var"].items()))
            it = next(iter(table.values()))
            it["text"] = (it.get("text") or "")[::-1] + "x"
        d = self.diff(change)
        self.assertCaught(d, "word.text")
        self.assertTrue(all(x["choice"] != "default" for x in d))

    def test_constraint_row(self):
        def change(T, S):   # (the page has none: one on a key stage 1 has no difference for, then a row of it gone)
            k, w, _ = next(x for x in T["keys"] if x[0] not in S.keys()["key"] and x[0] not in S.keys()["values"])
            T["constraints"].append({"id": "test", "cats": [k], "allowed": [[w[0]]], "cite": None})
        self.assertCaught(self.diff(change), "constraint+")
        O = copy.deepcopy(_packs()[0])
        change(O, _stage1())
        T = copy.deepcopy(O)
        T["constraints"][-1]["allowed"].pop()
        d = _PD().page_diff(_stage1(), O, T)   # (with its only row gone the row refuses every choice: `refused` too)
        self.assertEqual([(x["aspect"], x["how"]) for x in d if x["aspect"] != "refused"],
                         [("constraint", "unpredicted")])
        self.assertEqual({x["how"] for x in d}, {"unpredicted"})

    def test_refused(self):
        """A choice a table names that one pack's constraints refuse and the other's take is one `refused` difference,
        named by stage 1's refusal of it only (here stage 1 has none: caught); refused by both, the items of the
        first assignment both take are compared (here equal: no difference but the constraint's own)."""
        PD = _PD()
        O = _packs()[0]
        ch = next(c for c in PD.var_choices(O) if len(c) == 1)
        (k, v), = ch.items()
        w = next(x[1] for x in O["keys"] if x[0] == k)
        row = {"id": "test", "cats": [k], "allowed": [[x] for x in w if x != v], "cite": None}

        def change(T, S):
            T["constraints"].append(copy.deepcopy(row))
        d = self.diff(change)
        ref = [x for x in d if x["aspect"] == "refused"]
        self.assertEqual(len(ref), 1, d)
        self.assertCaught(ref, "refused")
        self.assertEqual(PD.refused(O, ch), [])
        both = copy.deepcopy(O)
        both["constraints"].append(copy.deepcopy(row))
        self.assertEqual(PD.refused(both, ch), ["test"])
        self.assertEqual(PD.page_diff(_stage1(), both, copy.deepcopy(both)), [])


class Catalogue(unittest.TestCase):

    def test_field(self):
        PD = _PD()
        a = {"keys": [{"key": "k", "kind": "usul", "what": "x", "pages": [1]}], "tied": {},
             "constraints": {"enforced": [], "rule": ""}, "schema": 5}
        b = copy.deepcopy(a)
        self.assertEqual(PD.catalogue_diff(a, b, {}), [])
        b["keys"][0]["what"] = "y"
        d = PD.catalogue_diff(a, b, {})
        self.assertEqual([(x["aspect"], x["how"]) for x in d], [("catalogue.what", "unpredicted")])
        d = PD.catalogue_diff(a, b, {"k": Counter({"site:x": 2})})
        self.assertEqual([x["reason"] for x in d], ["site:x"])

    def test_stage3_relation(self):
        """Stage 3: the model catalogue's `relations` field and constraint part, as render/validity.py writes them from
        data/relations, are named; the field tampered with is not."""
        PD = _PD()
        from render import validity
        keys = [{"key": "badal", "kind": "usul", "wujuh": [{"wajh": "qasr"}], "pages": [1]}]
        a = {"rawi": "warsh", "keys": keys, "tied": {},
             "constraints": {"rule": "r", "whole": "w", "enforced": [], "as_base": {}, "not_evaluated": []}}
        b = copy.deepcopy(a)
        b["constraints"] = validity.catalogue_constraints("warsh", {}, "r", "w")
        a["constraints"]["enforced"] = [{**c, "cond": "prose"} if "cond" in c else c for c in b["constraints"]["enforced"]]
        b["relations"] = validity.reading("warsh", keys)
        d = PD.catalogue_diff(a, b, {})
        self.assertTrue(d)
        self.assertEqual({(x["aspect"], x["reason"]) for x in d},
                         {("catalogue constraint", PD.STAGE3), ("catalogue relations", PD.STAGE3),
                          ("catalogue constraints", PD.STAGE3)})
        # the restated entry is stage 3's whatever page differences its keys have (the audit of 2026-12-10: named by
        # the fallback first, two entries took a page reason of their keys); with other `binds` it is not stage 3's
        page = {k: Counter({"at:shared": 3}) for c in b["constraints"]["enforced"] for k in c["cats"]}
        d = PD.catalogue_diff(a, b, page)
        self.assertEqual({x["reason"] for x in d if x["aspect"] == "catalogue constraint"}, {PD.STAGE3})
        moved = copy.deepcopy(b)
        for c in moved["constraints"]["enforced"]:
            if "cond" in c:
                c["binds"] = [{"pages": [1]}]
        d = PD.catalogue_diff(a, moved, page)
        self.assertEqual({x["reason"] for x in d if x["aspect"] == "catalogue constraint"}, {"at:shared"})
        b["relations"]["rows"] = b["relations"]["rows"][1:]
        d = PD.catalogue_diff(a, b, {})
        self.assertEqual([x["how"] for x in d if x["aspect"] == "catalogue relations"], ["unpredicted"])


if __name__ == "__main__":
    unittest.main()
