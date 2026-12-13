"""data/farsh_edits (pipeline/farsh_edits.py): a broken edit is refused with a reason, an edit replaces or removes a place
in data/farsh_books and corrects or gives the texts in data/farsh_text, and the rebuild keeps the committed corrections
(9:19:2 and 9:19:4, which a rebuild from the written texts alone dropped). Edits are written to scratch copies; the
texts in them are taken from today's data, never typed."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from mushaf_core import yamlio
from mushaf_core.paths import DATA, ROOT
from pipeline import farsh_edits as FE

from . import needs

texts = unittest.skipUnless((ROOT / "pipeline/work/farsh_text/keys.json").exists() and (ROOT / "pipeline/out/farsh").is_dir(),
                            "the written texts and rows (pipeline/work, pipeline/out: private) are not here")


def _load(f: Path):
    return yamlio.safe_load(f.read_text(encoding="utf-8"))


def _write(edits: list, data: Path, sura: int = 9) -> None:
    (data / "farsh_edits").mkdir(parents=True, exist_ok=True)
    (data / "farsh_edits" / f"{sura:03d}.yaml").write_text(yaml.safe_dump(edits, allow_unicode=True, sort_keys=False),
                                                         encoding="utf-8")


def _edits(sura: int = 9) -> list:
    """Today's edits of the sūrah, as written."""
    return _load(DATA / "farsh_edits" / f"{sura:03d}.yaml")


def _options(slot: str) -> list:
    """The options edit `show` prints for a place (its statements and texts as data/ has them)."""
    out = FE.show(slot)
    return next(e for block in out.split("\n\n") if "options:" in block for e in yaml.safe_load(block) or [])["options"]


@needs.sources
class Rules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name) / "data"
        self.good = _edits()

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, edits, sura=9) -> list[str]:
        _write(edits, self.data, sura)
        return [m for _, m in FE.load(sura, self.data)[1]]

    def edit(self, **kw) -> dict:
        e = copy.deepcopy(self.good[0])
        e.update(kw)
        return {k: v for k, v in e.items() if v is not None}

    def test_todays_edits_load(self):
        self.assertEqual(self.problems(self.good), [])
        self.assertEqual(len(FE.load(9, self.data)[0]), len(self.good))

    def test_unquoted_slot(self):
        (self.data / "farsh_edits").mkdir(parents=True)
        text = yaml.safe_dump(self.good[:1], allow_unicode=True, sort_keys=False).replace("'9:19:2'", "9:19:2")
        self.assertIn("at: 9:19:2", text)
        (self.data / "farsh_edits/009.yaml").write_text(text, encoding="utf-8")
        eds, probs = FE.load(9, self.data)
        self.assertEqual((probs, eds[0]["at"]), ([], ["9:19:2"]))

    def test_unknown_name(self):
        e = self.edit(text={"ibn_wardaan": "x"})
        self.assertIn("unknown name 'ibn_wardaan'", " ".join(self.problems([e])))

    def test_slot_off_the_spine_or_in_another_surah(self):
        self.assertIn("not a word of the Ḥafṣ spine", " ".join(self.problems([self.edit(at="9:19:99")])))
        self.assertIn("is not in sūrah 9", " ".join(self.problems([self.edit(at="2:10:12")])))

    def test_slot_edited_twice(self):
        self.assertIn("edited twice", " ".join(self.problems([self.good[0], self.good[0]])))

    def test_one_kind(self):
        self.assertIn("exactly one of", " ".join(self.problems([self.edit(remove=True, cite="idah 269")])))
        self.assertIn("exactly one of", " ".join(self.problems([self.edit(text=None)])))

    def test_removal_cites_its_page(self):
        self.assertIn("cites the page", " ".join(self.problems([{"at": "9:19:2", "remove": True, "cite": "p. 269"}])))

    def test_options(self):
        opts = _options("9:19:2")
        self.assertEqual(self.problems([{"at": "9:19:2", "options": opts}]), [])
        bad = copy.deepcopy(opts)
        bad[-1]["readers"] = "nafi"  # the rest no longer named: eighteen ruwāt with no reading
        self.assertIn("no option reads for", " ".join(self.problems([{"at": "9:19:2", "options": bad}])))
        bad = copy.deepcopy(opts)
        bad[0]["cite"] = "idah"
        self.assertIn("cite 'idah'", " ".join(self.problems([{"at": "9:19:2", "options": bad}])))
        bad = copy.deepcopy(opts)
        bad[0]["khulf"] = "hafs"
        self.assertIn("not among the option's readers", " ".join(self.problems([{"at": "9:19:2", "options": bad}])))
        bad = copy.deepcopy(opts)
        del bad[0]["khulf"], bad[1]["khulf"]  # Ibn Wardān in two options, now without his khulf
        self.assertIn("in two options without khulf", " ".join(self.problems([{"at": "9:19:2", "options": bad}])))
        bad = copy.deepcopy(opts)
        del bad[0]["text"]  # one text left out, the other given
        self.assertIn("no text for ibn_wardan", " ".join(self.problems([{"at": "9:19:2", "options": bad}])))
        bad = copy.deepcopy(opts)
        bad[1]["khulf"] = "ibn_wardan ruways"  # Ruways (through yaqub) in this option only: his other way not named
        self.assertIn("with khulf in one option only", " ".join(self.problems([{"at": "9:19:2", "options": bad}])))
        bad = copy.deepcopy(opts)
        bad[0]["readers"] = "rest"
        self.assertIn("`rest` in two options", " ".join(self.problems([{"at": "9:19:2", "options": bad}])))

    def test_options_without_texts_need_no_split(self):
        """A place that speaks of two things (2:67:13: the zāy, then the hamz) is given without texts: a writer's case."""
        opts = _options("2:67:13")
        self.assertFalse(any("text" in o for o in opts))
        self.assertEqual(self.problems([{"at": "2:67:13", "options": opts}], 2), [])

    def test_text_edit_at_no_farsh_place(self):
        (self.data / "farsh_books").mkdir(parents=True)
        shutil.copyfile(DATA / "farsh_books/009.yaml", self.data / "farsh_books/009.yaml")
        _write([self.edit(at="9:1:1")], self.data)
        self.assertIn("no farsh place at 9:1:1", " ".join(m for _, m in FE.problems(self.data)))


@needs.sources
class Books(unittest.TestCase):
    """apply_books: an options edit replaces every entry the rows give its slot, a removal drops the slot; the other
    places of an entry stay, and the places keep the order of the text."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name) / "data"
        self.places = _load(DATA / "farsh_books/002.yaml")
        self.multi = next(e for e in self.places if len(e["place"]) > 1)  # an entry with more than one place

    def tearDown(self):
        self.tmp.cleanup()

    def apply(self, edits):
        _write(edits, self.data, 2)
        with mock.patch.object(FE, "DIR", self.data / "farsh_edits"):
            return FE.apply_books(2, copy.deepcopy(self.places))

    def test_no_edits_no_change(self):
        self.assertEqual(self.apply([]), self.places)

    def test_options_edit_replaces_one_place_of_an_entry(self):
        slot = self.multi["place"][-1]
        opts = _options(slot)
        opts[0]["reading"] += " (test)"
        got = self.apply([{"at": slot, "note": "test", "options": opts}])
        at = [e for e in got if slot in e["place"]]
        self.assertEqual(len(at), 1)
        self.assertEqual(at[0]["place"], [slot])
        self.assertTrue(at[0]["options"][0]["reading"].endswith("(test)"))
        self.assertIn("test", at[0]["_edit"])
        rest = next(e for e in got if e["place"] == self.multi["place"][:-1])
        self.assertEqual(rest["options"], self.multi["options"])
        from mushaf_core.spine import words
        pos = {w: i for i, w in enumerate(words())}
        self.assertEqual([pos[e["place"][0]] for e in got], sorted(pos[e["place"][0]] for e in got))
        from pipeline.farsh_books import text
        out = text(2, got)
        self.assertIn("# edited in data/farsh_edits/002.yaml: test", out)
        self.assertNotIn("_edit:", out)

    def test_removal(self):
        lone = next(e for e in self.places if len(e["place"]) == 1)
        got = self.apply([{"at": lone["place"][0], "remove": True, "cite": "wafi 200"}])
        self.assertEqual(len(got), len(self.places) - 1)
        self.assertFalse(any(lone["place"][0] in e["place"] for e in got))


class Texts(unittest.TestCase):
    """retext and written_case, on hand-made groups (no data)."""

    GROUPS = [{"text": "B", "readers": ["ibn_wardan"], "khulf": ["ibn_wardan"], "options": [1]},
              {"text": "A", "readers": ["hafs", "ibn_wardan"], "khulf": ["ibn_wardan"], "base": True, "options": [2]}]

    def test_retext(self):
        got, errs = FE.retext(self.GROUPS, {"text": [(["ibn_wardan"], "C")], "note": "n"})
        self.assertEqual((errs, got[0]["text"], got[0]["note"], got[1]), ([], "C", "n", self.GROUPS[1]))
        self.assertEqual(self.GROUPS[0]["text"], "B")  # the written case is not changed in place

    def test_retext_names_a_group(self):
        _, errs = FE.retext(self.GROUPS, {"text": [(["ibn_jammaz"], "C")], "note": ""})
        self.assertIn("no group is read by exactly ibn_jammaz", errs[0])
        _, errs = FE.retext(self.GROUPS, {"text": [(["hafs", "ibn_wardan"], "C")], "note": ""})
        self.assertIn("Ḥafṣ's word", errs[0])

    def test_written_case(self):
        c = {"key": "k1", "hafs": "A", "options": [
            {"readers": ["ibn_wardan"], "khulf": ["ibn_wardan"], "reading": "r1", "cite": "idah 269"},
            {"readers": ["hafs", "ibn_wardan"], "khulf": ["ibn_wardan"], "reading": "r2", "cite": "idah 269"}]}
        e = {"note": "n", "options": [
            {"readers": ["ibn_wardan"], "khulf": ["ibn_wardan"], "reading": "r1", "cite": "idah 269", "text": "B",
             "feature": None},
            {"readers": ["hafs", "ibn_wardan"], "khulf": ["ibn_wardan"], "reading": "r2", "cite": "idah 269", "text": "A",
             "feature": None}]}
        got = FE.written_case(c, e)
        self.assertEqual([(g["text"], g["readers"], g.get("khulf"), g.get("base"), g["options"]) for g in got["groups"]],
                         [("B", ["ibn_wardan"], ["ibn_wardan"], None, [1]),
                          ("A", ["hafs", "ibn_wardan"], ["ibn_wardan"], True, [2])])
        e["options"][0]["reading"] = "r1 changed"  # data/farsh_books does not have the edit yet
        self.assertIsNone(FE.written_case(c, e))


@needs.sources
@needs.rows
@texts
class Rebuild(unittest.TestCase):
    """The text build with the edits, against a scratch copy of data/farsh_books and data/farsh_edits."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name) / "data"
        for d in ("farsh_books", "farsh_text", "farsh_edits"):
            shutil.copytree(DATA / d, self.data / d)

    def tearDown(self):
        self.tmp.cleanup()

    def made(self):
        from pipeline import farsh_text as FT
        probs: list = []
        with mock.patch.object(FE, "DIR", self.data / "farsh_edits"), mock.patch.object(FT, "DATA", self.data):
            stale = FT.stale_slots(probs)
        return stale, [m for _, m in probs]

    def test_rebuild_keeps_the_corrections(self):
        """9:19:2 and 9:19:4: their written texts fail the rasm check; the edits give the corrected ones."""
        stale, probs = self.made()
        self.assertEqual((stale, probs), ({}, []))
        t = _load(self.data / "farsh_text/009.yaml")
        self.assertEqual([t[s]["status"] for s in ("9:19:2", "9:19:4")], ["edited", "edited"])
        (self.data / "farsh_edits/009.yaml").unlink()
        stale, _ = self.made()
        self.assertEqual(stale, {9: ["9:19:2", "9:19:4"]})  # without them the rebuild drops both

    def test_validate_counts_the_corrected_cases(self):
        """The batch's text check stops on a case with problems: k637 and k638's written texts (9:19) fail the rasm check,
        and their edits correct them, so they are not problems while the edits are there; so does 19:19:6's written
        لِيَهَبَ since the slot left farsh_rasm.OPEN (2026-12-12; data/farsh_edits/019.yaml)."""
        import json
        from pipeline import farsh_text as FT
        self.assertEqual(FT.validate()["bad"], {})
        cs = {c["key"]: c for c in json.loads((FT.WORK / "keys.json").read_text(encoding="utf-8"))}
        with mock.patch.object(FE, "DIR", self.data / "none"):
            bad = FT.validate()["bad"]
        self.assertEqual({s for k in bad for s in cs[k]["slots"]}, {"9:19:2", "9:19:4", "19:19:6"})

    def test_hand_edit_of_the_built_file_is_stale(self):
        t = _load(self.data / "farsh_text/009.yaml")
        t["9:19:2"]["groups"][0]["text"] = t["9:19:4"]["groups"][0]["text"]
        (self.data / "farsh_text/009.yaml").write_text(yaml.safe_dump(t, allow_unicode=True, sort_keys=False),
                                                     encoding="utf-8")
        stale, _ = self.made()
        self.assertEqual(stale, {9: ["9:19:2"]})

    def test_edits_that_do_not_apply(self):
        eds = _edits()
        eds[0]["text"] = {"ibn_wardan": _load(DATA / "farsh_text/009.yaml")["9:19:2"]["hafs"]}  # Ḥafṣ's word, not his
        opts = _options("9:19:4")
        opts[0]["reading"] += " (test)"  # an options edit data/farsh_books does not have yet
        _write([eds[0], {"at": "9:19:4", "note": "test", "options": opts}], self.data)
        _, probs = self.made()
        self.assertTrue(any("9:19:2" in m and "Ḥafṣ text" in m for m in probs), probs)
        self.assertTrue(any("9:19:4" in m and "does not have this edit's options" in m for m in probs), probs)

    def test_options_edit_gives_the_texts(self):
        opts = _options("9:19:4")
        opts[0]["reading"] += " (test)"
        _write([_edits()[0], {"at": "9:19:4", "note": "test", "options": opts}], self.data)
        from pipeline import farsh_books as FB
        with mock.patch.object(FE, "DIR", self.data / "farsh_edits"):
            places = FE.apply_books(9, _load(DATA / "farsh_books/009.yaml"))
        (self.data / "farsh_books/009.yaml").write_text(FB.text(9, places), encoding="utf-8")
        from pipeline import farsh_text as FT
        probs: list = []
        with mock.patch.object(FE, "DIR", self.data / "farsh_edits"), mock.patch.object(FT, "DATA", self.data):
            per = FT.made(probs)
        self.assertEqual(probs, [])
        e = per[9]["9:19:4"]
        old = _load(DATA / "farsh_text/009.yaml")["9:19:4"]
        self.assertEqual(e["status"], "edited")
        self.assertEqual([g["text"] for g in e["groups"]], [g["text"] for g in old["groups"]])
        self.assertTrue(e["groups"][0]["from"][0].endswith("(test)"))


if __name__ == "__main__":
    unittest.main()
