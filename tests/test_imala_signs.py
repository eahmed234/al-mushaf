"""The value of every imālah sign a text writes itself (2026-12-17): the renderer draws imālah as the full dot and taqlīl
as the empty one from the rule's value (docs/render.md "Three signs"), so a sign the letters write with no rule over it
says nothing. Ḥafṣ's 11:41:6 (imālah: wafi 147, budur 155) is his statement's; 12:19:8 (Warsh's taqlīl, Abū ʿAmr's
fatḥ, imālah, taqlīl: wafi 295, budur 162) the farsh features `imala` / `taqlil` (mushaf_core/farsh_features.py). Each
check with a broken input it catches."""
import copy
import unittest

from mushaf_core.farsh_features import FARSH_FEATURES, check_feature
from mushaf_core.text import clusters
from mushaf_model import api
from mushaf_model import span as SP
from mushaf_model.records import FARSH_FEATURE

from .needs import sources

SIGNS = ("ٜ", "۪")


def word(m, rawi, ref, slot, choice=None):
    return next(w for w in m.read(rawi, ref, choice, marks=True) if w.slot == slot)


def sign_at(text: str) -> int:
    """The cluster of the text's imālah sign."""
    return next(k for k, c in enumerate(clusters(text)) if set(SIGNS) & set(c))


@sources
class HafsMajraha(unittest.TestCase):
    """11:41:6: Ḥafṣ reads the imālah the spine writes (wafi 147, budur 155), his word as written."""

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_value_is_imala_and_text_as_written(self):
        w = word(self.m, "hafs", "11:41", "11:41:6")
        self.assertEqual([r.chosen for r in w.rules if r.cat == "imala_ya_ra"], ["imala"])
        self.assertEqual(w.text, SP.hafs_text("11:41:6"))
        self.assertIn("۪", w.text)

    def test_broken_input_without_the_statement(self):
        """data/statements gives the value: without its place statement Ḥafṣ reads the class's fatḥ there."""
        from mushaf_model import statements as ST
        a = ST.load().resolve("hafs", "imala_ya_ra", "11:41:6")
        self.assertEqual((a.values, a.key), (["imala"], "imala_ya_ra@11:41:6"))
        sts, keys, lemmas = ST.read_dir()
        place = [x for x in sts if x.get("rule") == "imala_ya_ra" and "11:41:6" in ((x.get("where") or {}).get("place") or [])]
        self.assertEqual(len(place), 1)
        broken = ST.Statements([x for x in sts if x is not place[0]], keys, lemmas)
        self.assertEqual(broken.resolve("hafs", "imala_ya_ra", "11:41:6").values, ["fath"])

    def test_a_rule_writing_the_sign_keeps_the_lozenge_the_text_has(self):
        """imala._mark: a letter that already writes U+06EA keeps it; a letter without it gets the dot (U+065C)."""
        from mushaf_model.base import base
        from mushaf_model.imala import _mark
        from mushaf_model.rules import Ctx, Passage
        from mushaf_model.write import write
        w = base("11:41:6")
        k = sign_at(SP.hafs_text("11:41:6"))
        j = next(i for i, s in enumerate(w) if s.imala)
        _mark(Ctx(Passage([w]), 0), j)
        self.assertIn("۪", write(w))
        bare = base("11:41:6")
        bare[j] = bare[j].but(imala=False, alt=bare[j].alt - {"imala_lozenge"})   # broken input: no sign written
        _mark(Ctx(Passage([bare]), 0), j)
        self.assertNotIn("۪", write(bare))
        self.assertIn("ٜ", write(bare))
        self.assertGreaterEqual(k, 0)


@sources
class Bushraya(unittest.TestCase):
    """12:19:8: the farsh features name the degree of the sign the letters write."""

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def feature(self, w):
        return [(r.chosen, r.at) for r in w.rules if r.cat == FARSH_FEATURE]

    def test_warsh_taqlil_marks_the_sign(self):
        w = word(self.m, "warsh", "12:19", "12:19:8")
        self.assertEqual(self.feature(w), [("taqlil", [{"slot": "12:19:8", "clusters": [sign_at(w.text)]}])])

    def test_abu_amr_three_wujuh_in_order(self):
        """fatḥ first and the default, then imālah, then taqlīl (budur 162; wafi 295: fatḥ preferred), for both ruwāt."""
        for r in ("duri_abuamr", "susi"):
            ks = list(self.m.choices(r, "12")["farsh:12:19:8"])
            self.assertEqual(len(ks), 3, r)
            got = [self.feature(word(self.m, r, "12:19", "12:19:8", {"farsh:12:19:8": k})) for k in ks]
            self.assertEqual([[c for c, _ in g] for g in got], [[], ["imala"], ["taqlil"]], r)
            self.assertEqual(self.feature(word(self.m, r, "12:19", "12:19:8")), [], r)   # the default: fatḥ
            d = word(self.m, r, "12:19", "12:19:8")
            self.assertFalse(set(SIGNS) & set(d.text), r)

    def test_a_choice_saved_as_the_bare_text_reads_imala(self):
        ks = list(self.m.choices("duri_abuamr", "12")["farsh:12:19:8"])
        bare = ks[1].split(" +")[0]
        self.assertNotIn(bare, ks)
        self.assertEqual(SP.pick("duri_abuamr", "12:19:8", bare), ks[1])
        self.assertEqual(self.feature(word(self.m, "duri_abuamr", "12:19", "12:19:8", {"farsh:12:19:8": bare}))[0][0], "imala")
        # broken input: a text he does not read
        self.assertIsNone(SP.pick("duri_abuamr", "12:19:8", bare + "َ"))
        with self.assertRaises(ValueError):
            self.m.read("duri_abuamr", "12:19", {"farsh:12:19:8": bare + "َ"})

    def test_the_feature_needs_the_sign_on_its_letter(self):
        g = next(g for g in SP.groups("warsh", "12:19:8").values())
        self.assertEqual(check_feature(g["text"], g["feature"]), [])
        broken = copy.deepcopy(g["feature"])
        broken["at"] = 1   # (a letter with no imālah sign)
        self.assertTrue(check_feature(g["text"], broken))
        no_sign = g["text"].replace("۪", "َ")
        self.assertTrue(check_feature(no_sign, g["feature"]))


class Names(unittest.TestCase):
    def test_tools_check_knows_every_feature(self):
        """tools/check.py keeps its own copy of the names (standard library only at its top)."""
        import importlib.util
        from pathlib import Path
        p = Path(__file__).resolve().parents[1] / "tools" / "check.py"
        spec = importlib.util.spec_from_file_location("_check_tool", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(set(mod.FEATURES), set(FARSH_FEATURES))
        self.assertNotEqual(set(mod.FEATURES) - {"taqlil"}, set(FARSH_FEATURES))   # (broken input: one name short)


if __name__ == "__main__":
    unittest.main()
