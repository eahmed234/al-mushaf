"""The relation layer (docs/usul-model.md §5.5, §8 step 4): data/relations/, the validity function (mushaf_model/relations.py)
and its structure. For each check a broken input it catches: a tuple refused and named, a finer case read for its category, the
scope, a tie, book text in a data file, a place whose key the statements carry. No Arabic is typed here.
"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

from mushaf_model import relations as RL

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "build" / "pack" / "madinah15" / "index.json"
packs = unittest.skipUnless(PACKS.exists(), "build/pack not built: python3 -m render.pack build")
ARABIC_RUN = re.compile(r"[؀-ۿݐ-ݿ]+(?:\s+[؀-ۿݐ-ݿ]+){2,}")


def _row(R, rid):
    return next(r for r in R.implications + R.equalities if r["id"] == rid)


class Data(unittest.TestCase):
    def test_no_book_text(self):
        """No run of three or more Arabic words in a file of data/relations (the repo is public: no book text); a quote
        slipped into a row is caught."""
        files = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "data" / "relations").glob("*.yaml"))}
        self.assertTrue(files)
        for n, t in files.items():
            self.assertIsNone(ARABIC_RUN.search(t), n)
        from mushaf_data.spine import words
        w = words()
        three = " ".join(w[s] for s in ("2:255:1", "2:255:2", "2:255:3"))
        self.assertIsNotNone(ARABIC_RUN.search(files["implications.yaml"] + f"\n# {three}\n"))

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


class Seam(unittest.TestCase):
    def test_initial(self):
        """khalaf_sakt_mafsul_waqf (wafi 106-107; budur 21): expressed over the first hamzah's derivation, still not enforced
        (the sakt before the stopped word is the sakt_mafsul site itself)."""
        row = _row(RL.load(), "khalaf_sakt_mafsul_waqf")
        self.assertIs(row["enforced"], False)
        self.assertEqual(row["over"][1]["waqf"], {"position": "initial", "before": "sakin"})
        self.assertNotIn("khalaf_sakt_mafsul_waqf", {r["id"] for r in RL.load().rows("khalaf_an_hamzah")[0]})


if __name__ == "__main__":
    unittest.main()
