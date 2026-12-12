"""The statements layer (docs/usul-model.md §5.4, §8 step 3): data/statements/, the resolver (mushaf_model/statements.py) and
the tags read from it. For each check a broken input it catches: a value changed, a row dropped, a selector widened, two
statements of equal rank on one site, book text in a data file, a tag's place dropped. No Arabic is typed here: words come
from the spine and the data files.
"""
import copy
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from mushaf_data.paths import SPINE
from mushaf_model import statements as ST

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")
ROOT = Path(__file__).resolve().parents[1]

# the fields of a statements file that hold Qurʾānic words used as a selector (the only place a word may be written)
SELECTOR_WORD_FIELDS = ("where.lemma", "lemmas.yaml keys")
# cases.yaml: the case names the records and the packs show (Rule.case; their bracketed examples are kept as they are
# until the names are rewritten, which changes the packs)
SHOWN_NAMES = ("cases.yaml",)
ARABIC_RUN = re.compile(r"[؀-ۿݐ-ݿ]+(?:\s+[؀-ۿݐ-ݿ]+){2,}")


def _fresh() -> ST.Statements:
    """A Statements of its own (a broken copy may be made of its lists)."""
    sts, keys, lemmas = ST.read_dir()
    return ST.Statements(copy.deepcopy(sts), keys, lemmas)


def _values(S, rawi, sites) -> list:
    """The resolver's values at each (key, slot), or the error it refuses with."""
    out = []
    for k, x in sites:
        try:
            out.append(S.resolve(rawi, k, x).values)
        except (ST.Conflict, ST.NoValue) as e:
            out.append(str(e))
    return out


def arabic_runs(doc, path="") -> list[tuple[str, str]]:
    """(field path, text) for every string of a parsed statements file holding three or more Arabic words in a row,
    outside the selector-word fields."""
    out = []
    if isinstance(doc, dict):
        for k, v in doc.items():
            p = f"{path}.{k}" if path else str(k)
            if p.endswith("where.lemma") or path == "lemmas.yaml":
                continue
            if ARABIC_RUN.search(str(k)):
                out.append((p, str(k)))
            out += arabic_runs(v, p)
    elif isinstance(doc, list):
        for v in doc:
            out += arabic_runs(v, path)
    elif isinstance(doc, str) and ARABIC_RUN.search(doc):
        out.append((path, doc))
    return out


class Data(unittest.TestCase):
    def test_no_book_text(self):
        """No run of three or more Arabic words in a file of data/statements outside the selector-word fields
        (SELECTOR_WORD_FIELDS) and the shown names (SHOWN_NAMES); a quote slipped into a cite is caught."""
        import yaml
        files = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "data" / "statements").glob("*.yaml"))
                 if p.name not in SHOWN_NAMES}
        self.assertTrue(files)
        for n, t in files.items():
            doc = yaml.safe_load(t)
            self.assertEqual(arabic_runs(doc, n if n == "lemmas.yaml" else ""), [], n)
        words = [w for w in _words_of_some_ayah() if w]
        broken = [{"id": "x", "rule": "badal", "where": {}, "values": {}, "cite": [" ".join(words[:3])]}]
        self.assertTrue(arabic_runs(broken))
        self.assertFalse(arabic_runs([{"where": {"lemma": [" ".join(words[:3])]}}]))

    def test_no_conflict(self):
        """No site a selector names has two statements of equal rank naming one rāwī, and every key has a value for
        every rāwī."""
        from mushaf_data.ruwat import RUWAT
        self.assertEqual(ST.conflicts(ST.load(), RUWAT), [])


def _words_of_some_ayah() -> list[str]:
    from mushaf_data.spine import words
    w = words()
    return [w[s] for s in w if s.startswith("2:255:")]


class Resolver(unittest.TestCase):
    def test_imports_no_old_engine(self):
        """The resolver answers without importing mushaf_data."""
        code = ("import sys; from mushaf_model import statements as S; S.load().values('warsh', 'badal', '2:40:2'); "
                "print(sorted(m for m in sys.modules if m.startswith('mushaf_data')))")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.strip(), "[]")

    def test_names_no_rawi(self):
        """The resolver's code names no rāwī: the statements are the only layer that does."""
        import inspect
        from mushaf_data.ruwat import RUWAT
        src = re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", inspect.getsource(ST))
        self.assertEqual([r for r in RUWAT if re.search(rf"\b{r}\b", src)], [])

    def test_most_specific_wins(self):
        """place > lemma > tag > empty; a key's own statement over its table's; a `when` that holds over none."""
        keys = {"k": {"listed": "t", "values": ["a", "b", "c", "d", "e", "f"]}}
        base = [{"id": "k", "rule": "k", "where": {}, "values": {"r": ["a"], "default": ["a"]}, "row": "empty"},
                {"id": "{key}", "rule": "k", "where": {"tag": ["x"]}, "values": {"r": ["b"]}, "row": "tag"},
                {"id": "{key}", "rule": "k", "where": {"lemma": ["L"]}, "values": {"r": ["c"]}, "row": "lemma"},
                {"id": "{key}@{place}", "rule": "table:t", "where": {"place": ["1:1:1"]}, "values": {"r": ["d"]},
                 "row": "place-table"}]
        S = ST.Statements(base, keys, {"L": ["1:1:1", "1:1:2"]})
        self.assertEqual(S.values("r", "k", "1:1:1", tags={"x"}), ["d"])
        self.assertEqual(S.values("r", "k", "1:1:2", tags={"x"}), ["c"])
        self.assertEqual(S.values("r", "k", "1:1:3", tags={"x"}), ["b"])
        self.assertEqual(S.values("r", "k", "1:1:3"), ["a"])
        self.assertEqual(S.values("other", "k", "1:1:1"), ["a"])   # (the default: no statement names him)
        own = base + [{"id": "{key}@{place}", "rule": "k", "where": {"place": ["1:1:1"]}, "values": {"r": ["e"]},
                       "row": "place-key"}]
        self.assertEqual(ST.Statements(own, keys, {"L": []}).values("r", "k", "1:1:1"), ["e"])
        gated = base + [{"id": "k", "rule": "k", "where": {}, "when": {"edition": "kubra"}, "values": {"r": ["f"]},
                         "row": "kubra"}]
        G = ST.Statements(gated, keys, {"L": []})
        self.assertEqual(G.values("r", "k", "1:1:3"), ["a"])
        self.assertEqual(G.values("r", "k", "1:1:3", edition="kubra"), ["f"])
        # a value the key does not take is not a value of it: the statement does not count for the rāwī
        odd = ST.Statements([dict(base[0]), {**base[3], "values": {"r": ["zz"]}}], keys, {})
        self.assertEqual(odd.values("r", "k", "1:1:1"), ["a"])

    def test_two_statements_of_equal_rank_conflict(self):
        """Two statements of one rank naming one rāwī on one site: an error, and statements.conflicts lists it."""
        S = _fresh()
        st = next(s for s in S.statements if s["kind"] == "place")
        twin = {**copy.deepcopy(st), "row": "a twin"}
        S2 = ST.Statements(S.statements + [twin], S.keys, {w: list(v) for w, v in S.lemma_slots.items()})
        rawi = next(iter(st["values"]))
        with self.assertRaises(ST.Conflict):
            S2.resolve(rawi, st["rule"], st["where"]["place"][0])
        self.assertTrue(any(st["where"]["place"][0] in c for c in ST.conflicts(S2, [rawi])))

    @spine
    def test_refile(self):
        """The table's own case at a place where the rule reads another (2:124's yāʾ)."""
        a = ST.load().resolve("qalun", "ya_idafa_other", "2:124:14")
        self.assertEqual(a.base, "ya_idafa_kasr")
        self.assertEqual(ST.load().resolve("qalun", "munfasil", "2:124:14").base, "munfasil")


@spine
class Broken(unittest.TestCase):
    """Each broken statement set gives other values (or a refusal) at the sites it touches."""

    def _sites(self, st, rawi):
        S = ST.load()
        ks = [st["rule"]] if st["rule"] in S.keys else [k for k, v in S.keys.items() if f"table:{v.get('listed')}" == st["rule"]]
        ps = st["where"].get("place") or [x for w in st["where"].get("lemma", []) for x in S.lemma_slots[w]] or [""]
        return [(k, p) for k in ks for p in ps]

    def test_a_value_changed(self):
        S = _fresh()
        st = next(s for s in S.statements if s["rule"] == "badal" and s["kind"] == "case"
                  and len(set(s["values"]["warsh"])) > 1)
        before = _values(S, "warsh", [("badal", "")])
        st["values"]["warsh"] = list(reversed(st["values"]["warsh"]))
        self.assertNotEqual(_values(ST.Statements(S.statements, S.keys), "warsh", [("badal", "")]), before)

    def test_a_row_dropped(self):
        """A listed entry's statement left out: the sites where it gave the rāwī other values than the case change."""
        S = _fresh()
        lem = {w: list(v) for w, v in S.lemma_slots.items()}
        for st in [s for s in S.statements if s["kind"] == "listed" and s["rule"] == "table:ya_zaida"]:
            rawi = next(iter(st["values"]))
            sites = self._sites(st, rawi)[:3]
            S2 = ST.Statements([s for s in S.statements if s is not st], S.keys, lem)
            if _values(S, rawi, sites) != _values(S2, rawi, sites):
                break
        else:
            self.fail("no ya_zaida statement changes a value")

    def test_a_selector_widened(self):
        """A place entry's selector made empty: it now meets its `elsewhere` at equal rank, or gives its values away
        from the place."""
        S = _fresh()
        st = next(s for s in S.statements if s["kind"] == "place" and s["rule"] == "idgham_kabir")
        rawi = next(iter(st["values"]))
        sites = [("idgham_kabir", ""), ("idgham_kabir", "2:20:17")]
        before = _values(S, rawi, sites)
        st["where"] = {}
        self.assertNotEqual(_values(ST.Statements(S.statements, S.keys), rawi, sites), before)


class Tags(unittest.TestCase):
    def test_inventory(self):
        """Every tag of base.TAGS has a kind (a, b or c); each b tag is read from data/statements/tags.yaml."""
        from mushaf_model import base as B
        from mushaf_model.base_tags import PLACE_TAGS, _all
        self.assertEqual(set(B.TAGS), set(B.KIND))
        self.assertTrue(all(v[0] in "abc" for v in B.KIND.values()))
        b = {t for t, v in B.KIND.items() if v.startswith("b")} - {"ya_absent", "ras_ay:<count>"}
        self.assertEqual(b, set(PLACE_TAGS) - {"imala_listed"})
        self.assertTrue(set(PLACE_TAGS) <= set(_all()))
        self.assertTrue(any(t.startswith("ras_ay:") for t in _all()))

    def test_base_reads_no_place_function(self):
        """base.py no longer calls the old engine's place functions (they are data now: data/statements/tags.yaml)."""
        src = (ROOT / "mushaf_model" / "base.py").read_text(encoding="utf-8")
        code = re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", src)
        code = re.sub(r"TAGS = \{[\s\S]*?\n\}\n", "", code)
        self.assertNotIn("usul_tables", code)
        self.assertNotIn("_mutaq_places", code)

    @spine
    def test_a_tag_dropped_is_caught(self):
        """A b tag's place taken out of tags.yaml changes the base word there (the round trip sees it)."""
        from mushaf_model import base as B
        from mushaf_model import base_tags as BT
        slot = sorted(BT.places("badal_listed"))[0]
        self.assertTrue(any("badal_listed" in s.tags for s in B.make(slot, _spine()[slot])))
        gone = {**BT._all(), "badal_listed": BT.places("badal_listed") - {slot}}
        with mock.patch.object(BT, "_all", lambda: gone):
            self.assertFalse(any("badal_listed" in s.tags for s in B.make(slot, _spine()[slot])))


def _spine():
    from mushaf_data.spine import words
    return words()


def warm() -> None:
    """The statements, once for the forked test processes (tools/test.py)."""
    ST.load()


if __name__ == "__main__":
    unittest.main()
