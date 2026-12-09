"""The relation layer (docs/usul-model.md §5.5, §8 step 4): data/relations/ generated from data/constraints.yaml and the
old engine's `tied` (mushaf_model/relations_build.py), the validity function (mushaf_model/relations.py), and its proof
against the old engine's taḥrīr. The whole proof is `python3 tools/model_parity.py --part relations`; here a sample of
it (for each enforced row, the first page whose pack carries it, and a few words of the waqf seam), and for each check
a broken input it catches: a tuple removed from an allowed list, a row dropped, a rāwī removed from a row, an equality
broken, a stale generated file, the scope flipped, book text in a generated file. No Arabic is typed here.
"""
import copy
import itertools
import re
import subprocess
import sys
import tempfile
import unittest
from functools import lru_cache
from pathlib import Path

from mushaf_model import relations as RL

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
PACKS = ROOT / "build" / "pack" / "madinah15" / "index.json"
packs = unittest.skipUnless(PACKS.exists(), "build/pack not built: python3 -m render.pack build")
ARABIC_RUN = re.compile(r"[؀-ۿݐ-ݿ]+(?:\s+[؀-ۿݐ-ݿ]+){2,}")


@lru_cache(maxsize=1)
def _generated():
    from mushaf_model.relations_build import generate
    return generate()


def _fresh() -> RL.Relations:
    """A Relations of its own (a broken copy may be made of its rows)."""
    return RL.Relations(*copy.deepcopy(RL.read_dir()))


def _row(R, rid):
    return next(r for r in R.implications + R.equalities if r["id"] == rid)


@lru_cache(maxsize=None)
def _sample_pages(rawi: str) -> tuple[int, ...]:
    """For each constraint a pack of the rāwī carries, the first page that carries it."""
    from render.pack import load_rawi
    out, seen = [], set()
    for p, pk in sorted(load_rawi(rawi)[0].items()):
        new = {c["id"] for c in pk["constraints"]} - seen
        if new:
            seen |= new
            out.append(p)
    return tuple(out)


def _prove(rawi: str, R=None, scope="span", pages=None):
    import model_parity as M
    return M._rawi_relations((rawi, 4096, 2000, set(pages or _sample_pages(rawi)), scope), R=R)[1]


class Generated(unittest.TestCase):
    def test_files_are_current(self):
        """data/relations is what data/constraints.yaml and the tie rule give now."""
        from mushaf_model.relations_build import stale
        self.assertEqual(stale(), [])

    def test_a_stale_file_is_caught(self):
        """A generated file changed by hand (or a source changed since) is reported stale; so is one missing."""
        from mushaf_model.relations_build import stale
        files, _ = _generated()
        with tempfile.TemporaryDirectory() as d:
            for n, t in files.items():
                (Path(d) / n).write_text(t, encoding="utf-8")
            self.assertEqual(stale(Path(d)), [])
            (Path(d) / "implications.yaml").write_text(files["implications.yaml"].replace("[tul, tul]", "[tul, qasr]", 1),
                                                       encoding="utf-8")
            (Path(d) / "equalities.yaml").unlink()
            self.assertEqual(stale(Path(d)), ["equalities.yaml", "implications.yaml"])

    def test_no_book_text(self):
        """No run of three or more Arabic words in a generated file (the constraints' `source`, `note`, `cond` are never
        copied); a quote slipped into a row is caught."""
        files, _ = _generated()
        for n, t in files.items():
            self.assertIsNone(ARABIC_RUN.search(t), n)
        from mushaf_data.spine import words
        w = words()
        three = " ".join(w[s] for s in ("2:255:1", "2:255:2", "2:255:3"))
        self.assertIsNotNone(ARABIC_RUN.search(files["implications.yaml"] + f"\n# {three}\n"))

    def test_every_constraint_accounted_for(self):
        """Each of the 22 constraints is a row (implication or equality) or listed with its reason; each row keeps its
        id, ruwāt, cite and today's flags; nothing quoted is copied."""
        import yaml
        from mushaf_model.relations_build import Build
        cons = yaml.safe_load((ROOT / "data" / "constraints.yaml").read_text(encoding="utf-8"))
        b = Build().run()
        ids = {r["id"] for r in b.implications} | {r["id"] for r in b.equalities if "waqf" in r}
        gone = {cid for cid, _ in b.not_expressed}
        self.assertEqual(ids | gone, {c["id"] for c in cons})
        self.assertFalse(ids & gone)
        by = {c["id"]: c for c in cons}
        for r in b.implications:
            c = by[r["id"]]
            self.assertEqual(r["ruwat"], c["rawi"])
            self.assertEqual(r["enforced"], c.get("enforced", True))
            self.assertEqual(r["status"], c["status"])
            self.assertEqual("; ".join(r["cite"]), c["cite"])
            self.assertFalse({"source", "note", "cond", "decision"} & set(r))

    def test_cond_carried_by_keys(self):
        """warsh_badal_dhawat_ya's cond: the keys it names are not bound by the row, and each place it names is read
        under such a key (the packs' rules) or has its own key (the statements)."""
        from mushaf_model.statements import load
        row = _row(RL.load(), "warsh_badal_dhawat_ya")
        bound = {k for p in row["over"] for k in [p.get("key")] + p.get("also", [])}
        self.assertFalse(bound & set(row["not_keys"]))
        S = load()
        self.assertEqual(S.resolve("warsh", "badal", "10:51:7").key, "badal@10:51:7")
        self.assertEqual(S.resolve("warsh", "badal", "10:91:1").key, "badal@10:91:1")

    @packs
    def test_cond_place_53_50(self):
        from render.pack import load_rawi
        row = _row(RL.load(), "warsh_badal_dhawat_ya")
        cats = [r["cat"] for pk in load_rawi("warsh")[0].values() for ln in pk["view"]["lines"]
                for it in ln.get("items", []) if it.get("slot") == "53:50:4" for r in it.get("rules", [])]
        imala = [c for c in cats if c.startswith("imala")]
        self.assertTrue(imala)
        self.assertTrue(set(imala) <= set(row["not_keys"]))


class Check(unittest.TestCase):
    def test_imports_no_old_engine(self):
        code = ("import sys; from mushaf_model import relations as R; R.load().check('warsh', {'badal': 'qasr'}); "
                "print(sorted(m for m in sys.modules if m.startswith('mushaf_data')))")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.strip(), "[]")

    def test_names_no_rawi(self):
        import inspect
        from mushaf_data.ruwat import RUWAT
        src = re.sub(r"#.*|\"\"\"[\s\S]*?\"\"\"", "", inspect.getsource(RL))
        self.assertEqual([r for r in RUWAT if re.search(rf"\b{r}\b", src)], [])

    def test_a_tuple_refused_and_named(self):
        R = RL.load()
        bad = R.check("warsh", {"badal": "tawassut", "imala_ya": "fath"})
        self.assertEqual([x.row for x in bad], ["warsh_badal_dhawat_ya"])
        self.assertTrue(R.valid("warsh", {"badal": "tawassut", "imala_ya": "taqlil"}))
        self.assertTrue(R.valid("hafs", {"badal": "tawassut", "imala_ya": "fath"}))   # (no row names him)

    def test_as_base(self):
        """A finer case stands for its category where the span has not the category itself, never beside it."""
        R = RL.load()
        self.assertFalse(R.valid("warsh", {"badal": "tawassut", "imala_alif_tanith": "fath"}))
        sel = {"badal": "tawassut", "imala_ya": "taqlil", "imala_alif_tanith": "fath"}
        def imp(**kw):
            return [x.row for x in R.check("warsh", sel, **kw) if x.kind == "implication"]
        self.assertEqual(imp(scope="span"), [])                      # (as the old engine: the category is there)
        self.assertEqual(imp(scope="reading"), ["warsh_badal_dhawat_ya"])   # (each key of the class)

    def test_scope(self):
        """span: a row binds only where the span holds its keys; reading: the whole selection."""
        R = RL.load()
        sel = {"badal": "tawassut", "imala_ya": "fath"}
        self.assertTrue(R.valid("warsh", sel, span=["badal"], scope="span"))
        self.assertFalse(R.valid("warsh", sel, span=["badal"], scope="reading"))
        self.assertFalse(R.valid("warsh", sel, span=["badal"]))      # (the default: the whole reading, 2026-12-08)
        with self.assertRaises(ValueError):
            R.check("warsh", sel, scope="page")

    def test_tied(self):
        """A finer case moves with its category where the span offers both the same values; by its word's class for the
        waṣl before a sākin; an equality broken refuses."""
        R = RL.load()
        off = {"imala_alif_tanith": ["fath", "taqlil"], "imala_ya": ["fath", "taqlil"]}
        self.assertEqual(R.tied("warsh", list(off), off), {"imala_alif_tanith": "imala_ya"})
        self.assertEqual(R.tied("warsh", list(off), {**off, "imala_ya": ["fath"]}), {})
        sel = {"imala_alif_tanith": "taqlil", "imala_ya": "fath"}
        self.assertEqual([x.row for x in R.check("hafs", sel, offered=off)], ["tied:imala_alif_tanith=imala_ya"])   # (either scope)
        off = {"imala_wasl_sakin": ["fath"], "imala_ya": ["fath"], "imala_listed": ["fath"]}
        both = {"imala_wasl_sakin": [frozenset({"imala:imala_ya", "imala:imala_listed"})]}
        self.assertEqual(R.tied("hafs", list(off), off, both), {"imala_wasl_sakin": "imala_ya"})
        listed = {"imala_wasl_sakin": [frozenset({"imala:imala_listed"})]}
        self.assertEqual(R.tied("hafs", list(off), off, listed), {"imala_wasl_sakin": "imala_listed"})


@packs
class Proof(unittest.TestCase):
    """The proof's sample: Warsh and Khallād, for each constraint their packs carry the first page carrying it, every
    combination of the page's switchable keys, the old engine's verdict and the relation's, the refusing rows named."""

    def _ok(self, r):
        self.assertEqual(r["enum"]["differ"], 0, r["bad"][:3])
        self.assertEqual(r["tie_bad"], [])

    def test_warsh(self):
        r = _prove("warsh")
        self._ok(r)
        self.assertGreater(r["enum"]["refused_old"], 0)

    def test_khallad(self):
        r = _prove("khallad")
        self._ok(r)
        self.assertGreater(r["refusals"]["enum:khallad_sakt_al_waqf"], 0)

    def test_a_tuple_removed(self):
        R = _fresh()
        _row(R, "warsh_badal_lin")["allowed"].remove(["tul", "tul"])
        self.assertGreater(_prove("warsh", R)["enum"]["differ"], 0)

    def test_a_row_dropped(self):
        R = _fresh()
        R.implications = [r for r in R.implications if r["id"] != "warsh_badal_arid"]
        self.assertGreater(_prove("warsh", R)["enum"]["differ"], 0)

    def test_a_rawi_removed(self):
        R = _fresh()
        _row(R, "khallad_sakt_al_waqf")["ruwat"] = []
        self.assertGreater(_prove("khallad", R)["enum"]["differ"], 0)

    def test_an_equality_broken(self):
        R = _fresh()
        R.equalities = [r for r in R.equalities if r["id"] != "tied:imala_alif_tanith=imala_ya"]
        self.assertTrue(_prove("warsh", R, pages=_sample_pages("warsh")[:3] + (55,))["tie_bad"])

    def test_the_scope_flipped(self):
        """The proof is of the old engine's scope: judged with scope="reading" the same cases differ."""
        self.assertGreater(_prove("warsh", scope="reading")["enum"]["differ"], 0)

    def test_the_scopes_differ_only_for_warsh_and_one_way(self):
        """On the sample pages the whole reading refuses what the span allows for Warsh, never the other way; for the
        others (Khallād, with his stop rows, and Qālūn) the two scopes judge alike."""
        w = _prove("warsh")["enum"]
        self.assertGreater(w["reading_only"], 0)
        self.assertEqual(w["span_only"], 0)
        for rawi in ("khallad", "qalun"):
            self.assertEqual(_prove(rawi)["enum"]["scope_differ"], 0, rawi)


@packs
class Default(unittest.TestCase):
    """§10.1, decided 2026-12-08: a taḥrīr binds per whole reading. A case from Warsh's pack of page 2, found by
    enumerating the page's switchable keys: a selection the span allows (only the page's own keys read) and the whole
    reading refuses; the default must be the whole reading's."""

    @classmethod
    def setUpClass(cls):
        import model_parity as M
        from mushaf_data.api import Mushaf
        from render.pack import load_rawi
        cls.R = RL.load()
        packs_, _ = load_rawi("warsh")
        need = {r["keys"][0] for r in cls.R.rows("warsh")[1] if "keys" in r and (r.get("where") or {}).get("tag")}
        m = Mushaf()
        pages = {p: M._RelPage(m, "warsh", pk, cls.R, need) for p, pk in packs_.items()}
        everything: dict = {}
        for pg in pages.values():
            for k, w in pg.u:
                everything.setdefault(k, list(w))
        pg = pages[2]
        keys = pg.pack["keys"]
        sw = [i for i, (k, w, kd) in enumerate(keys) if kd == "u" and len(w) > 1 and k not in pg.pack["tied"]]
        cls.case = None
        for combo in itertools.product(*[range(len(keys[i][1])) for i in sw]):
            ch = pg.selection(dict(zip(sw, combo)), pg.new_tied)
            whole = M._reading_selection(cls.R, "warsh", ch, everything)
            kw = dict(span=pg.span, offered=pg.offered, sites=pg.sites)
            if cls.R.valid("warsh", ch, scope="span", **kw) and not cls.R.valid("warsh", whole, scope="reading", **kw):
                cls.case = (ch, whole, kw)
                break

    def test_a_case_is_found(self):
        self.assertIsNotNone(self.case)

    def test_default_is_the_whole_reading(self):
        ch, whole, kw = self.case
        R = self.R
        self.assertTrue(R.valid("warsh", ch, scope="span", **kw))
        self.assertEqual([x.row for x in R.check("warsh", whole, **kw)], ["warsh_badal_dhawat_ya"])
        self.assertTrue(R.valid("warsh", whole, scope="span", **kw))       # (the span cannot see it: the default is not span)
        self.assertEqual(R.check("warsh", whole, **kw), R.check("warsh", whole, scope="reading", **kw))
        self.assertTrue(R.valid("hafs", whole, **kw))                       # (no row names another rāwī)


class Seam(unittest.TestCase):
    """The stop rows over the waqf stratum's derivations against the old engine, on al-Fātiḥah and al-Baqarah."""

    def _seam(self, R=None):
        import model_parity as M
        return M.waqf_seam(["khallad"], [1, 2], R)["khallad"]

    def test_seam(self):
        r = self._seam()
        self.assertEqual(r["bad"], [])
        self.assertGreater(r["count"]["sakt_al refused"], 0)
        self.assertGreater(r["count"]["two_tashil refused"], 0)

    def test_seam_rows_broken(self):
        R = _fresh()
        _row(R, "khallad_sakt_al_waqf")["allowed"].remove(["sakt", "tahqiq"])
        R.equalities = [r for r in R.equalities if r["id"] != "hamzah_hishm_two_tashil"]
        kinds = {x[0] for x in self._seam(R)["bad"]}
        self.assertEqual(kinds, {"sakt_al", "two_tashil"})

    def _initial(self, R=None):
        import model_parity as M
        return M.waqf_seam(["khalaf_an_hamzah"], [2], R)["khalaf_an_hamzah"]

    def test_initial(self):
        """khalaf_sakt_mafsul_waqf (wafi 106-107; budur 21): expressed over the first hamzah's derivation, still not
        enforced; judged as if it were, it refuses no stop form with either sakt_mafsul value, as the constraint's own
        tuples do not (the sakt before the stopped word is the sakt_mafsul site itself)."""
        row = _row(RL.load(), "khalaf_sakt_mafsul_waqf")
        self.assertIs(row["enforced"], False)
        self.assertEqual(row["over"][1]["waqf"], {"position": "initial", "before": "sakin"})
        r = self._initial()
        self.assertEqual(r["bad"], [])
        self.assertGreater(r["count"]["initial words"], 0)
        self.assertGreater(r["count"]["sakt_mafsul cases"], 0)
        self.assertEqual(r["count"]["sakt_mafsul refused"], 0)

    def test_initial_row_broken(self):
        """A broken input: the row without (sakt, tahqiq) refuses the taḥqīq after the sakt, which the constraint allows;
        and enforcing stays off (the default check, enforced rows only, refuses nothing)."""
        R = _fresh()
        _row(R, "khalaf_sakt_mafsul_waqf")["allowed"].remove(["sakt", "tahqiq"])
        bad = self._initial(R)["bad"]
        self.assertTrue(bad)
        self.assertEqual({(x[0], x[3]) for x in bad}, {("sakt_mafsul", "sakt")})
        self.assertNotIn("khalaf_sakt_mafsul_waqf", {r["id"] for r in R.rows("khalaf_an_hamzah")[0]})


if __name__ == "__main__":
    unittest.main()
