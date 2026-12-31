"""The data files: data/statements and data/relations name real ruwāt and keys, cite their pages, hold no book text, and a
reading follows them."""
import re
import unittest

from mushaf_core.paths import ROOT, SPINE
from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import words
from mushaf_model import relations as RL
from mushaf_model.api import Mushaf
from mushaf_model.sources import DATA, load_yaml
from mushaf_model.statements import load

from .needs import sources
from .shared import mushaf, planted, word


KEYS = load_yaml(DATA / "statements" / "keys.yaml")


def problems(places: list) -> list:
    out = []
    for e in places:
        if e.get("rawi") not in RUWAT:
            out.append((e.get("word"), "unknown rāwī"))
        if e.get("category") not in KEYS:
            out.append((e.get("word"), "unknown key"))
        if not e.get("wujuh"):
            out.append((e.get("word"), "no wujūh"))
    return out


def case_problems(statements: list) -> list:
    """Every `kind: case` statement of data/statements names each of the twenty ruwāt itself, with a value and a cite (the
    rule: a `default:` must not be what gives a rāwī his value). A rāwī whose wujūh the key's
    `elsewhere` statement gives, with a cite, is named there: a case may not name him again. (statement id, rāwī, what)."""
    out = []
    elsewhere = {(st["rule"], r) for st in statements if st.get("kind") == "elsewhere" and st.get("cite")
                 for r in st.get("values") or {}}
    for st in statements:
        if st.get("kind") != "case":
            continue
        vals, cite = st.get("values") or {}, st.get("cite")
        for r in RUWAT:
            if (st.get("rule"), r) in elsewhere and not vals.get(r):
                continue
            if not vals.get(r):
                out.append((st.get("id"), r, "no value" + (" (the default gives it)" if "default" in vals else "")))
            elif not (cite.get(r) if isinstance(cite, dict) else cite):
                out.append((st.get("id"), r, "no cite"))
    return out


# The case statements' problems that are known and open: statement → the ruwāt it leaves to `default:`. The register only
# shrinks: nothing is added to it to make a run pass, and a mended rāwī's line is taken out.
_KABIR = ("kabir_damm", "kabir_kasr", "kabir_sakin", "kabir_sakin_damm", "kabir_madd", "kabir_madd_kasr", "kabir_madd_damm")
CASE_OPEN = {
    "ghunna_lam_ra": set(RUWAT),
    "sakt_mawsul": set(RUWAT),
    **{k: set(RUWAT) - {"susi"} for k in _KABIR},
    "hamz_waqf_final": {"hisham", "khalaf_an_hamzah", "khallad"},
    "hamz_waqf_mid": {"hisham", "khalaf_an_hamzah", "khallad"},
    "hamz_waqf_zaid": {"hisham", "khalaf_an_hamzah", "khallad"},
    "hamzatayn_waqf": {"khalaf_an_hamzah", "khallad"},
}


def against_register(found: list, register: dict) -> dict[str, list]:
    """`case_problems` against the register: the problems it does not list, and its lines that are no longer found."""
    known = {(st, r, "no value (the default gives it)") for st, rs in register.items() for r in rs}
    return {"new": sorted(set(found) - known), "mended": sorted(known - set(found))}


spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")
# a word may be written only as a selector: `where.lemma`, and the keys of lemmas.yaml
# cases.yaml: the case names the records and the packs show (Rule.case; their bracketed examples are kept as they are
# until the names are rewritten, which changes the packs)
SHOWN_NAMES = ("cases.yaml",)
ARABIC_RUN = re.compile(r"[؀-ۿݐ-ݿ]+(?:\s+[؀-ۿݐ-ݿ]+){2,}")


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


def _row(R, rid):
    return next(r for r in R.implications + R.equalities if r["id"] == rid)


class PlaceWujuh(unittest.TestCase):
    """data/statements/place_wujuh.yaml (the places whose wujūh differ from the key's elsewhere) names real ruwāt and keys."""

    def test_place_wujuh_name_real_ruwat_and_keys(self):
        places = Mushaf().places
        self.assertTrue(places)
        self.assertEqual(problems(places), [])

    def test_planted_bad_entries_are_caught(self):
        good = Mushaf().places[0]
        for bad, why in (({**good, "rawi": "nobody"}, "unknown rāwī"), ({**good, "category": "no_such_key"}, "unknown key"),
                         ({**good, "wujuh": []}, "no wujūh")):
            self.assertIn(why, [w for _, w in problems([bad])], why)


class TiedRows(unittest.TestCase):
    """The ties of data/relations/equalities.yaml: a row with no cite is one of the 34 whose two keys never meet on a word
    (`imala_wasl_sakin…` = a category whose alif does not end its word, or that no sākin follows: no page speaks of it)."""

    @staticmethod
    def uncited(rows):
        return [r["id"] for r in rows if not r.get("cite")]

    def rows(self):
        from mushaf_core import yamlio
        return yamlio.safe_load((DATA / "relations" / "equalities.yaml").read_text(encoding="utf-8"))

    def test_only_the_idle_rows_have_no_cite(self):
        bad = self.uncited(self.rows())
        self.assertEqual(len(bad), 34)
        met = ("=imala_ya@", "=imala_ya_ra@", "=imala_listed@")
        self.assertEqual([i for i in bad if not i.startswith("tied:imala_wasl_sakin") or
                          (any(m in i for m in met) and i not in ("tied:imala_wasl_sakin=imala_ya_ra@imala:imala_ya_ra",
                                                                  "tied:imala_wasl_sakin_ra=imala_ya@imala:imala_ya"))], [])

    def test_a_cite_taken_away_is_seen(self):
        rows = [dict(r) for r in self.rows()]
        next(r for r in rows if r["id"] == "tied:imala_ras_ay=imala_ya")["cite"] = []
        self.assertIn("tied:imala_ras_ay=imala_ya", self.uncited(rows))


class CaseStatements(unittest.TestCase):
    """Every `kind: case` statement names each of the twenty itself, with a value and a cite."""
    @classmethod
    def setUpClass(cls):
        from mushaf_model.statements import read_dir
        cls.st = read_dir()[0]

    def test_the_problems_are_the_registers(self):
        self.assertEqual(against_register(case_problems(self.st), CASE_OPEN), {"new": [], "mended": []})

    def test_planted_new_and_mended_problems_are_caught(self):
        found = case_problems(self.st)
        new = ("planted", "idris", "no value (the default gives it)")
        self.assertEqual(against_register([*found, new], CASE_OPEN), {"new": [new], "mended": []})
        gone = ("hamzatayn_waqf", "khallad", "no value (the default gives it)")
        self.assertEqual(against_register([p for p in found if p != gone], CASE_OPEN), {"new": [], "mended": [gone]})

    def _first_case(self):
        import copy
        st = copy.deepcopy(next(s for s in self.st if s.get("kind") == "case" and isinstance(s.get("cite"), dict)))
        self.assertEqual(case_problems([st]), [])   # (a good one to plant into)
        return st

    def test_planted_missing_rawi_is_caught(self):
        st = self._first_case()
        del st["values"]["idris"]   # Idrīs left to the default
        self.assertEqual(case_problems([st]), [(st["id"], "idris", "no value (the default gives it)")])

    def test_an_elsewhere_statement_with_no_cite_names_nobody(self):
        st = next(s for s in self.st if s.get("id") == "imala_zad" and s.get("kind") == "case")
        e = next(s for s in self.st if s.get("rule") == "imala_zad" and s.get("kind") == "elsewhere")
        self.assertEqual(case_problems([st, e]), [])
        self.assertEqual(case_problems([st, {**e, "cite": []}]), [("imala_zad", "ibn_dhakwan", "no value (the default gives it)")])

    def test_planted_missing_cite_is_caught(self):
        st = self._first_case()
        st["cite"]["warsh"] = []
        self.assertEqual(case_problems([st]), [(st["id"], "warsh", "no cite")])


class KfgqpcMarks(unittest.TestCase):
    """The taqlīl mark as KFGQPC writes it."""

    def test_taqlil_mark(self):
        from checks.kfgqpc import norm
        self.assertEqual(norm("مُوسۭيٰ").count("\u065c"), 1)     # KFGQPC's taqlīl mark for Abū ʿAmr
        self.assertEqual(norm("بِسِيمٰۭهُمۡ").count("\u065c"), 1)
        self.assertEqual(norm("عَلِيمُۢ").count("\u065c"), 0)    # (U+06E2 iqlāb untouched)


@sources
class InTheReading(unittest.TestCase):
    """The table's case is picked per word and reaches the reading, read through the engine."""
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def word(self, rawi, ref, slot, m=None):
        return next(w for w in (m or self.m).read(rawi, ref) if w.slot == slot)

    def test_hisham_madmumah(self):
        # wafi 90-91: Hishām, the second hamzah maḍmūmah, idkhāl with a khulf (not the maftūḥah's tas-hīl)
        w = self.word("hisham", "3:15", "3:15:2")
        r = next(r for r in w.rules if r.cat == "hamzatayn_madmumah")
        self.assertEqual(list(r.wujuh), ["tahqiq_idkhal", "tahqiq"])
        self.assertIn("maḍmūmah", r.case)

    def test_abu_amr_faala_taqlil(self):
        # wafi 150: al-Dūrī ʿan Abī ʿAmr's taqlīl on the faʿlā words (مُوسَىٰ 2:51:3, 2:92:3), as KFGQPC's al-Dūrī prints it
        # (his print reads the munfaṣil's tawassuṭ)
        from .shared import kfgqpc_word, same_as_kfgqpc
        for ref, slot in (("2:51", "2:51:3"), ("2:92", "2:92:3")):
            w = self.word("duri_abuamr", ref, slot)
            self.assertEqual([r.chosen for r in w.rules if r.cat == "imala_alif_tanith"], ["taqlil"], slot)
            t = next(x.text for x in self.m.read("duri_abuamr", ref, choice={"munfasil": "tawassut"}) if x.slot == slot)
            self.assertTrue(same_as_kfgqpc(t, "duri_abuamr", slot), (slot, t, kfgqpc_word("duri_abuamr", slot)))

    def test_a_case_tied_to_its_category(self):
        # one wajh per span: Warsh's taqlīl on ذوات الياء and on the faʿlā words is one choice
        cats = {r.cat for w in self.m.read("warsh", "2:83") for r in w.rules}
        self.assertTrue({"imala_ya", "imala_alif_tanith"} <= cats)  # ٱلۡقُرۡبَىٰ (faʿlā) and وَٱلۡيَتَٰمَىٰ
        ch = self.m.choices("warsh", "2:83")
        self.assertIn("imala_ya", ch)
        self.assertNotIn("imala_alif_tanith", ch)
        w = self.m.read("warsh", "2:83", choice={"imala_ya": "taqlil", "badal": "tul", "madd_arid": "ishba"})  # (taḥrīr)
        self.assertEqual({r.chosen for x in w for r in x.rules if r.cat in ("imala_ya", "imala_alif_tanith")}, {"taqlil"})

    def test_the_excepted_words_everywhere(self):
        # wafi 142-143: إِلَىٰ is never mumāl, here too (2:54:12)
        w = self.word("warsh", "2:54", "2:54:12")
        self.assertEqual([r for r in w.rules if r.cat.startswith("imala")], [])


@sources
class ListedInTheReading(unittest.TestCase):
    """A listed entry reaches the reading as its own choice at that word."""

    def test_warsh_bi_sa(self):
        # wafi 102: Warsh's ibdāl in بئس "حيث جاء وكيف أتى" (the table's ʿayn case: taḥqīq)
        w = next(w for w in Mushaf().read("warsh", "2:90") if w.slot == "2:90:1")
        r = next(r for r in w.rules if r.cat == "ibdal_sakin_ayn")
        self.assertEqual(list(r.wujuh), ["ibdal"])
        self.assertIn("wafi 102", r.wujuh["ibdal"])
        # ٱلذِّئۡبُ is Warsh's too: wafi 102 v. 9 «وفي الذئب ورش والكسائي فأبدلا» (both take the ibdāl)
        w = next(w for w in Mushaf().read("warsh", "12:13") if w.slot == "12:13:10")  # ٱلذِّئۡبُ
        self.assertEqual([list(r.wujuh) for r in w.rules if r.cat.startswith("ibdal")], [["ibdal"]])

    def test_a_listed_place_is_its_own_choice(self):
        ch = Mushaf().choices("warsh", "2:90")
        self.assertIn("ibdal_sakin_ayn@2:90:1", ch)


class StatementsHoldNoBookText(unittest.TestCase):
    """data/statements/ (docs/usul-model.md §5.4) holds no book text."""
    @spine
    def test_no_book_text(self):
        """No run of three or more Arabic words in a file of data/statements outside the selectors and the shown names
        (SHOWN_NAMES); a quote slipped into a cite is caught."""
        files = [p for p in sorted((ROOT / "data" / "statements").glob("*.yaml")) if p.name not in SHOWN_NAMES]
        self.assertTrue(files)
        for p in files:
            doc = load_yaml(p)
            self.assertEqual(arabic_runs(doc, p.name if p.name == "lemmas.yaml" else ""), [], p.name)
        three = " ".join(words()[f"2:255:{n}"] for n in (1, 2, 3))
        self.assertTrue(arabic_runs([{"id": "x", "rule": "badal", "where": {}, "values": {}, "cite": [three]}]))
        self.assertFalse(arabic_runs([{"where": {"lemma": [three]}}]))


@spine
class StatementsRead(unittest.TestCase):
    """What the engine gives a rāwī for a key at a word, from the files and from the files with one fault: a value changed, a row
    dropped, a selector widened, a second statement of one rank, a tag's place dropped. Which statement wins, and that no two
    of these conflict, is engine/tests/statements.rs."""

    def values(self, rawi, key, slot=None, m=None):
        return list((m or mushaf()).ask("answer", rawi=rawi, key=key, slot=slot)["values"])

    def test_a_key_read_as_another(self):
        """The table's own case at a place where the rule reads another (2:124's yāʾ)."""
        self.assertEqual(load().resolve("qalun", "ya_idafa_other", "2:124:14").base, "ya_idafa_kasr")
        self.assertEqual(load().resolve("qalun", "munfasil", "2:124:14").base, "munfasil")

    def test_a_value_changed(self):
        def turned(rows):
            next(r for r in rows if r["rule"] == "badal" and r["kind"] == "case")["values"]["warsh"].reverse()
        with planted({"statements/badal.yaml": turned}) as m:
            self.assertEqual(self.values("warsh", "badal", m=m), self.values("warsh", "badal")[::-1])

    def test_a_row_dropped(self):
        """Qunbul's yāʾ at 12:90:16 (wafi 196)."""
        def dropped(rows):
            return [r for r in rows if "12:90:16" not in r["where"].get("place", [])]
        with planted({"statements/ya_zaida.yaml": dropped}) as m:
            self.assertEqual(self.values("qunbul", "ya_zaida_listed", "12:90:16"), ["kept_both"])
            self.assertNotEqual(self.values("qunbul", "ya_zaida_listed", "12:90:16", m), ["kept_both"])

    def test_a_selector_widened(self):
        """Ruways' place 2:20:17 (idah 63-64) made every site: it meets the statement of his other places."""
        def widened(rows):
            next(r for r in rows if r["kind"] == "place" and r["where"]["place"] == ["2:20:17"])["where"] = {}
        self.assertEqual(self.values("ruways", "idgham_kabir", "2:20:17"), ["idgham", "izhar"])
        self.assertEqual(self.values("ruways", "idgham_kabir"), ["izhar"])
        with planted({"statements/place_wujuh.yaml": widened}) as m, self.assertRaisesRegex(ValueError, "one rank"):
            self.values("ruways", "idgham_kabir", m=m)

    def test_two_statements_of_one_rank(self):
        """Named twice at one place, a rāwī's āyah is not read; another's is."""
        def twice(rows):
            rows.append(next(r for r in rows if r["kind"] == "place" and r["where"]["place"] == ["2:20:17"]))
        with planted({"statements/place_wujuh.yaml": twice}) as m:
            with self.assertRaisesRegex(ValueError, "one rank"):
                m.read("ruways", "2:20")
            m.read("warsh", "2:20")

    def test_a_tags_place_dropped(self):
        """The badal of 2:71:18 is known from its listed place alone (tags.yaml)."""
        def dropped(tags):
            tags["badal_listed"].remove("2:71:18")
        self.assertIn(("2:71:18", "badal"), mushaf().sites("warsh", "2:71"))
        with planted({"statements/tags.yaml": dropped}) as m:
            self.assertNotIn(("2:71:18", "badal"), m.sites("warsh", "2:71"))


class Relations(unittest.TestCase):
    """data/relations/ (docs/usul-model.md §5.5): no book text in it, and a row's condition that its keys carry. No Arabic is
    typed here."""
    @spine
    def test_no_book_text(self):
        """No run of three or more Arabic words in a file of data/relations (the repo is public: no book text); a quote
        slipped into a row is caught."""
        files = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "data" / "relations").glob("*.yaml"))}
        self.assertTrue(files)
        for n, t in files.items():
            self.assertIsNone(ARABIC_RUN.search(t), n)
        from mushaf_core.spine import words
        w = words()
        three = " ".join(w[s] for s in ("2:255:1", "2:255:2", "2:255:3"))
        self.assertIsNotNone(ARABIC_RUN.search(files["implications.yaml"] + f"\n# {three}\n"))

    @spine
    def test_cond_carried_by_keys(self):
        """warsh_badal_dhawat_ya's cond: the keys it names are not bound by the row, and each place it names is read
        under such a key (53:50, below) or has its own key (the statements)."""
        row = _row(RL.load(), "warsh_badal_dhawat_ya")
        bound = {k for p in row["over"] for k in [p.get("key")] + p.get("also", [])}
        self.assertFalse(bound & set(row["not_keys"]))
        S = load()
        self.assertEqual(S.resolve("warsh", "badal", "10:51:7").key, "badal@10:51:7")
        self.assertEqual(S.resolve("warsh", "badal", "10:91:1").key, "badal@10:91:1")

    @spine
    def test_cond_place_53_50(self):
        row = _row(RL.load(), "warsh_badal_dhawat_ya")
        imala = {r.cat for r in word("warsh", "53:50:4").rules if r.cat.startswith("imala")}
        self.assertTrue(imala)
        self.assertLessEqual(imala, set(row["not_keys"]))


@spine
class Check(unittest.TestCase):
    """What the rows refuse over a whole reading (in one passage, and the ties: engine/tests/statements.rs)."""

    def test_a_tuple_refused_and_named(self):
        R = RL.load()
        self.assertEqual(R.check("warsh", {"badal": "tawassut", "imala_ya": "fath"}), ["warsh_badal_dhawat_ya"])
        self.assertTrue(R.valid("warsh", {"badal": "tawassut", "imala_ya": "taqlil"}))
        self.assertTrue(R.valid("hafs", {"badal": "tawassut", "imala_ya": "fath"}))   # (no row names him)

    def test_a_finer_case_stands_for_its_category(self):
        """Alone or beside it."""
        R = RL.load()
        self.assertFalse(R.valid("warsh", {"badal": "tawassut", "imala_alif_tanith": "fath"}))
        self.assertEqual(R.check("warsh", {"badal": "tawassut", "imala_ya": "taqlil", "imala_alif_tanith": "fath"}),
                         ["warsh_badal_dhawat_ya"])


class Seam(unittest.TestCase):
    """The equality rows that hold at the seam between two passages."""

    def test_initial(self):
        """khalaf_sakt_mafsul_waqf (wafi 106-107; budur 21): expressed over the first hamzah's derivation, not enforced
        (the sakt before the stopped word is the sakt_mafsul site itself)."""
        row = _row(RL.load(), "khalaf_sakt_mafsul_waqf")
        self.assertIs(row["enforced"], False)
        self.assertEqual(row["over"][1]["waqf"], {"position": "initial", "before": "sakin"})
        self.assertNotIn("khalaf_sakt_mafsul_waqf", {r["id"] for r in RL.load().rows("khalaf_an_hamzah")[0]})


if __name__ == "__main__":
    unittest.main()
