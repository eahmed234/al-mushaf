"""Madd data (render/madd_data.py): the places of a page's madd signs, published beside the packs.

Builds two Warsh pages of packs here (not from build/pack), makes their madd bundle in a scratch folder and holds it to the
check: the index (bytes, sha256, pages, the ruwāt listed), the file (its rāwī, name, schema, alifs), a page for every
page of the pack bundle, each page's `base` the hash of the pack page's view, and the places placed again from the pack
page. Each check is shown to catch a broken input: a wrong base, a missing page, a tampered file, a changed row, a rāwī
not built. The check over the whole build is `python -m render.madd_data check`."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mushaf_model import api
from render import madd_data as D
from render import madd_place as P
from render import pack as K
from render.stops import base_hash

from .needs import sources

PAGES = (3, 4)   # Warsh: one bundle, p001-008


@sources
class MaddData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        m = api.Mushaf()
        cls.pages = {str(p): K.build_page(m, "warsh", p)[0] for p in PAGES}

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = Path(self._tmp.name)
        self.packs, self.out = root / "pack", root / "madd"
        self.pack_file = self.packs / D.LAYOUT / "warsh" / "p001-008.json"
        self.pack_file.parent.mkdir(parents=True)
        self.write_pack(self.pages)
        (self.packs / D.LAYOUT / "index.json").write_text(json.dumps({"schema": K.PACK_SCHEMA, "bundles": {"warsh/p001-008": {"pages": list(PAGES)}}}))
        self.file = self.out / D.LAYOUT / "warsh" / "p001-008.json"

    def write_pack(self, pages):
        self.pack_file.write_text(json.dumps({"schema": K.PACK_SCHEMA, "rawi": "warsh", "layout": D.LAYOUT, "bundle": "p001-008", "pages": pages}, ensure_ascii=False))

    def build(self, **kw):
        return D.build(["warsh"], self.packs, self.out, **kw)

    def check(self, sample=0):
        return D.problems(["warsh"], self.packs, self.out, sample)

    def retake(self, f):
        """Edits the built bundle with `f` and makes the index say what the file now is: only the check's own reading of it
        can catch what is left."""
        b = json.loads(self.file.read_bytes())
        f(b)
        text = (D._dump(b) + "\n").encode()
        self.file.write_bytes(text)
        ix = self.out / D.LAYOUT / "index.json"
        idx = json.loads(ix.read_text())
        idx["bundles"]["warsh/p001-008"].update(bytes=len(text), sha256=D._sha(text))
        ix.write_text(json.dumps(idx))

    # --- what is built -------------------------------------------------------------------------------------------------

    def test_the_list_is_warsh_alone(self):
        self.assertEqual(D.MADD_RUWAT, ("warsh",))

    def test_a_bundle_is_the_pack_pages_places_and_hashes(self):
        got = self.build()
        self.assertEqual((got["bundles"], got["bundles_built"], got["pages"]), (1, 1, 2))
        b = json.loads(self.file.read_bytes())
        self.assertEqual((b["schema"], b["rawi"], b["bundle"], b["pack"], b["alifs"]), (D.SCHEMA, "warsh", "p001-008", K.PACK_SCHEMA, P.ALIFS))
        self.assertEqual(sorted(b["pages"]), ["3", "4"])
        for p, pg in b["pages"].items():
            self.assertEqual(pg["base"], base_hash(self.pages[p]["view"]))
            self.assertEqual(pg["places"], P.page_side(self.pages[p]))
        rows = [r for d in b["pages"]["3"]["places"].values() for t in d.values() for r in t]
        self.assertTrue(rows)
        self.assertEqual({tuple(sorted(r)) for r in rows}, {("cat", "cp", "i", "wajh")})
        self.assertEqual(self.check(), ([], 2))

    def test_an_item_with_no_text_is_left_out(self):
        pk = copy.deepcopy(self.pages["3"])
        words = [it for ln in pk["view"]["lines"] for it in ln.get("items", []) if it.get("t") == "word" and it.get("text") and it["slot"] not in pk["var"]]
        w = next(it for it in words if it["slot"] in P.page_side(pk))   # (a word that has madd rows)
        w["text"] = None
        self.assertNotIn(w["slot"], P.page_side(pk))

    # --- the incremental build -------------------------------------------------------------------------------------------

    def test_a_second_build_reads_nothing_and_a_changed_pack_or_code_builds_again(self):
        self.build()
        first = self.file.read_bytes()
        self.assertEqual(self.build()["bundles_built"], 0)
        pages = copy.deepcopy(self.pages)
        pages["4"]["view"]["ref"] = "changed"
        self.write_pack(pages)
        self.assertEqual(self.build()["bundles_built"], 1)
        self.assertNotEqual(self.file.read_bytes(), first)       # (its base moved)
        self.assertEqual(self.build()["bundles_built"], 0)
        with mock.patch.object(D, "code_hash", lambda: "another"):
            self.assertEqual(self.build()["bundles_built"], 1)
        self.assertEqual(self.build(force=True)["bundles_built"], 1)
        # a file changed by hand is built again, not kept
        self.file.write_text("{}\n")
        self.assertEqual(self.build()["bundles_built"], 1)
        self.assertEqual(self.check(), ([], 2))

    def test_a_rawi_with_no_packs_is_refused(self):
        with self.assertRaises(SystemExit):
            D.build(["warsh", "hafs"], self.packs, self.out)

    def test_a_rawi_no_longer_asked_for_is_taken_out(self):
        self.build()
        stale = self.out / D.LAYOUT / "hafs" / "p001-008.json"
        stale.parent.mkdir()
        stale.write_text("{}")
        self.build()
        self.assertFalse(stale.exists())

    # --- the check, each on a broken input --------------------------------------------------------------------------------

    def test_a_wrong_base_is_caught(self):
        self.build()
        self.retake(lambda b: b["pages"]["4"].update(base="0000000000000000"))
        bad, _ = self.check()
        self.assertEqual(len(bad), 1, bad)
        self.assertIn("page 4: made against view 0000000000000000", bad[0])

    def test_a_pack_page_that_changed_under_the_data_is_caught(self):
        self.build()
        pages = copy.deepcopy(self.pages)
        pages["3"]["view"]["ref"] = "changed"
        self.write_pack(pages)
        bad, _ = self.check()
        self.assertEqual([x.split(": ")[0] for x in bad], ["warsh/p001-008 page 3"], bad)

    def test_a_missing_page_is_caught_both_ways(self):
        self.build()
        self.retake(lambda b: b["pages"].pop("4"))
        bad, _ = self.check()
        self.assertIn("warsh/p001-008 page 4: in the pack bundle, not in the madd data", bad)
        self.assertTrue(any("the index lists pages [3, 4]" in x for x in bad), bad)
        self.build(force=True)
        self.retake(lambda b: b["pages"].update({"9": b["pages"]["3"]}))
        self.assertIn("warsh/p001-008 page 9: in the madd data, not in the pack bundle", self.check()[0])

    def test_a_tampered_file_is_caught_by_the_index(self):
        self.build()
        text = self.file.read_bytes()
        a = text.replace(b'"wajh"', b'"wajx"', 1)   # (the same length)
        self.assertEqual(len(a), len(text))
        self.file.write_bytes(a)
        bad, _ = self.check()
        self.assertIn("warsh/p001-008: sha256 is not the index's", bad)
        self.file.write_bytes(text + b" ")
        bad, _ = self.check()
        self.assertTrue(any("bytes, the index says" in x for x in bad), bad)
        self.file.unlink()
        self.assertTrue(any("missing" in x for x in self.check()[0]))

    def test_a_changed_row_with_the_index_made_to_agree_is_caught_by_placing_it_again(self):
        self.build()

        def move(b):
            for d in b["pages"]["3"]["places"].values():
                for rows in d.values():
                    for r in rows:
                        if r["cp"]:
                            r["cp"] = [r["cp"][0] + 1, r["cp"][1] + 1]
                            return
        self.retake(move)
        bad, n = self.check()
        self.assertEqual(bad, ["warsh/p001-008 page 3: the places are not those the pack page gives"])
        # the sample only reads the pages it is asked for: of two pages, one a rāwī may miss the changed one
        self.assertEqual(self.check(sample=2)[0], bad)

    def test_the_index_alifs_pack_and_rawi_are_held(self):
        self.build()
        self.retake(lambda b: b.update(alifs={"qasr": 1, "tawassut": 2}))
        self.assertTrue(any(x.startswith("warsh/p001-008: alifs") for x in self.check()[0]))
        self.build(force=True)
        self.retake(lambda b: b.update(pack=K.PACK_SCHEMA - 1))
        self.assertTrue(any("made against pack schema" in x for x in self.check()[0]))
        self.build(force=True)
        self.retake(lambda b: b.update(rawi="hafs"))
        self.assertTrue(any("the file is hafs/p001-008" in x for x in self.check()[0]))

    def test_a_rawi_not_built_or_not_asked_for_is_caught(self):
        self.build()
        ix = self.out / D.LAYOUT / "index.json"
        idx = json.loads(ix.read_text())
        idx["bundles"].clear()
        ix.write_text(json.dumps(idx))
        bad, _ = self.check()
        self.assertIn("warsh/p001-008: no entry in the index", bad)
        self.assertIn("warsh/p001-008.json: a file the index does not list", bad)
        idx["ruwat"] = ["warsh", "hafs"]
        ix.write_text(json.dumps(idx))
        self.assertTrue(any(x.startswith("index: built for") for x in self.check()[0]))

    def test_no_index_is_a_problem_not_a_crash(self):
        bad, n = self.check()
        self.assertEqual(n, 0)
        self.assertIn("missing", bad[0])
