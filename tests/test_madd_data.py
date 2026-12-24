"""Madd data (render/madd_data.py): the places of a page's madd signs, published beside the packs.

Takes two Warsh pages of the built packs, makes their madd bundle in a scratch folder and holds it to the
check: the index (bytes, sha256, pages, the ruwāt listed), the file (its rāwī, name, schema, alifs), a page for every
page of the pack bundle, each page's `base` the hash of the pack page's view, and the places placed again from the pack
page. Each check is shown to catch a broken input: a wrong base, a missing page, a tampered file, a changed row, a rāwī
not built. The hash is the one the engine's stop data gives a page. The check over the whole build is
`python -m render.madd_data check`, which does every page layout; the second layout's here are the same two pages under
its name."""
import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mushaf_core.paths import BUILD
from render import madd_data as D
from render import madd_place as P

PAGES = (3, 4)   # Warsh: one bundle, p001-008
LAYOUT, OTHER = D.LAYOUTS
BUNDLE = D.packs_of(LAYOUT) / LAYOUT / "warsh" / "p001-008.json"
STOPS = BUILD / "stop" / LAYOUT / "warsh" / "p001-008.json"


@unittest.skipUnless(BUNDLE.exists() and STOPS.exists(), "no packs and stop data: ./mushaf build")
class MaddData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        built = json.loads(BUNDLE.read_bytes())
        cls.pages = {str(p): built["pages"][str(p)] for p in PAGES}
        cls.schema = built["schema"]

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = Path(self._tmp.name)
        self.packs, self.out = root / "pack", root / "madd"
        self.pack_file = self.packs_in(LAYOUT)
        self.write_pack(self.pages)
        self.file = self.out / LAYOUT / "warsh" / "p001-008.json"

    def packs_in(self, layout):
        """The pack bundle's file of `layout` under `self.packs`, its index written."""
        f = self.packs / layout / "warsh" / "p001-008.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        (self.packs / layout / "index.json").write_text(json.dumps({"schema": self.schema, "bundles": {"warsh/p001-008": {"pages": list(PAGES)}}}))
        return f

    def write_pack(self, pages, layout=LAYOUT, says=None):
        """The pack bundle under `layout`'s folder; `says`: the layout the bundle names, where it is another."""
        self.packs_in(layout).write_text(json.dumps({"schema": self.schema, "rawi": "warsh", "layout": says or layout, "bundle": "p001-008", "pages": pages}, ensure_ascii=False))

    def build(self):
        return D.build(["warsh"], self.packs, self.out)

    def check(self, sample=0):
        return D.problems(["warsh"], self.packs, self.out, sample)

    def retake(self, f):
        """Edits the built bundle with `f` and makes the index say what the file now is: only the check's own reading of it
        can catch what is left."""
        b = json.loads(self.file.read_bytes())
        f(b)
        text = (D._dump(b) + "\n").encode()
        self.file.write_bytes(text)
        ix = self.out / LAYOUT / "index.json"
        idx = json.loads(ix.read_text())
        idx["bundles"]["warsh/p001-008"].update(bytes=len(text), sha256=D._sha(text))
        ix.write_text(json.dumps(idx))

    # --- what is built -------------------------------------------------------------------------------------------------

    def test_a_bundle_is_the_pack_pages_places_and_hashes(self):
        got = self.build()
        self.assertEqual((got["bundles"], got["pages"]), (1, 2))
        b = json.loads(self.file.read_bytes())
        self.assertEqual((b["schema"], b["rawi"], b["bundle"], b["pack"], b["alifs"]), (D.SCHEMA, "warsh", "p001-008", self.schema, P.ALIFS))
        self.assertEqual(sorted(b["pages"]), ["3", "4"])
        for p, pg in b["pages"].items():
            self.assertEqual(pg["base"], D.base_hash(self.pages[p]["view"]))
            self.assertEqual(pg["places"], P.page_side(self.pages[p], "ishba"))   # (Warsh's munfaṣil)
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

    def test_the_hash_is_the_engines(self):
        engine = json.loads(STOPS.read_bytes())["pages"]
        for p, pk in self.pages.items():
            self.assertEqual(D.base_hash(pk["view"]), engine[p]["base"])
        self.assertNotEqual(D.base_hash(dict(self.pages["3"]["view"], ref="changed")), engine["3"]["base"])

    def test_every_build_writes_every_bundle(self):
        self.build()
        first = self.file.read_bytes()
        self.build()
        self.assertEqual(self.file.read_bytes(), first)
        pages = copy.deepcopy(self.pages)
        pages["4"]["view"]["ref"] = "changed"
        self.write_pack(pages)
        self.build()
        self.assertNotEqual(self.file.read_bytes(), first)       # (its base moved)
        # a file changed by hand is written again
        self.file.write_text("{}\n")
        self.build()
        self.assertEqual(self.check(), ([], 2))

    def test_a_rawi_with_no_packs_is_refused(self):
        with self.assertRaises(SystemExit):
            D.build(["warsh", "hafs"], self.packs, self.out)

    def test_a_rawi_no_longer_asked_for_is_taken_out(self):
        self.build()
        stale = self.out / LAYOUT / "hafs" / "p001-008.json"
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

    def test_a_rule_with_no_letter_for_its_sign_is_caught(self):
        def drop(b):
            rows = [r for t in b["pages"]["4"]["places"].values() for rs in t.values() for r in rs if r["cat"] == "badal"]
            rows[0]["cp"] = None
        self.build()
        self.assertEqual(self.check()[0], [])
        self.retake(drop)
        bad = [x for x in self.check(sample=1)[0] if "no letter for its sign" in x]
        self.assertEqual(len(bad), 1, bad)
        self.assertRegex(bad[0], "page 4: 2:[0-9:]+ badal ")

    def test_a_maddah_with_no_row_at_all_is_caught(self):
        """A word whose only row is taken away is still in the file, with none: `unread` names it."""
        def drop(b):
            for texts in b["pages"]["3"]["places"].values():
                for t, rows in texts.items():
                    if P.unread_maddahs(t, []) and len(rows) == 1:
                        rows.clear()
                        return
        self.build()
        self.retake(drop)
        self.assertEqual(len([x for x in self.check(sample=1)[0] if "a maddah with no length" in x]), 1)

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
        self.build()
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
        self.assertEqual(bad[-1:], ["warsh/p001-008 page 3: the places are not those the pack page gives"])
        self.assertEqual([x for x in bad[:-1] if not x.endswith(": a maddah with no length")], [])   # (the sign moved off it)
        # the sample only reads the pages it is asked for: of two pages, one a rāwī may miss the changed one
        self.assertEqual(self.check(sample=2)[0], bad)

    def test_the_index_alifs_pack_and_rawi_are_held(self):
        self.build()
        self.retake(lambda b: b.update(alifs={"qasr": 1, "tawassut": 2}))
        self.assertTrue(any(x.startswith("warsh/p001-008: alifs") for x in self.check()[0]))
        self.build()
        self.retake(lambda b: b.update(pack=self.schema - 1))
        self.assertTrue(any("made against pack schema" in x for x in self.check()[0]))
        self.build()
        self.retake(lambda b: b.update(rawi="hafs"))
        self.assertTrue(any("the file is hafs/p001-008" in x for x in self.check()[0]))

    def test_a_rawi_not_built_or_not_asked_for_is_caught(self):
        self.build()
        ix = self.out / LAYOUT / "index.json"
        idx = json.loads(ix.read_text())
        idx["bundles"].clear()
        ix.write_text(json.dumps(idx))
        bad, _ = self.check()
        self.assertIn("warsh/p001-008: no entry in the index", bad)
        self.assertIn("warsh/p001-008.json: a file the index does not list", bad)
        idx["ruwat"] = ["warsh", "hafs"]
        ix.write_text(json.dumps(idx))
        self.assertTrue(any(x.startswith("index: built for") for x in self.check()[0]))

    def test_another_layout_is_written_under_its_name_and_held_to_it(self):
        self.write_pack(self.pages, OTHER)
        D.build(["warsh"], self.packs, self.out, OTHER)
        b = json.loads((self.out / OTHER / "warsh" / "p001-008.json").read_bytes())
        self.assertEqual(b["layout"], OTHER)
        self.assertFalse(self.file.exists())   # (nothing under the first layout's name)
        self.assertEqual(D.problems(["warsh"], self.packs, self.out, 0, layout=OTHER), ([], 2))
        self.assertIn("missing", self.check()[0][0])   # the first layout's was not built
        # a bundle that names another layout in this one's folder: not built from, and caught
        self.write_pack(self.pages, OTHER, says=LAYOUT)
        with self.assertRaisesRegex(SystemExit, f"is a pack of {LAYOUT}, not of {OTHER}"):
            D.build(["warsh"], self.packs, self.out, OTHER)
        bad, _ = D.problems(["warsh"], self.packs, self.out, 0, layout=OTHER)
        self.assertEqual(bad, [f"warsh/p001-008: the pack bundle is of {LAYOUT}, not of {OTHER}"])

    def test_no_index_is_a_problem_not_a_crash(self):
        bad, n = self.check()
        self.assertEqual(n, 0)
        self.assertIn("missing", bad[0])


class Command(unittest.TestCase):
    """`build` and `check` do every page layout unless one is named (no build is read)."""

    def run_main(self, *argv, bad=()):
        seen = []

        def problems(ruwat, packs=None, out=None, sample=3, seed=5, layout=None):
            seen.append(layout)
            return (["wrong"] if layout in bad else []), 1
        with mock.patch.object(D, "problems", problems), \
                mock.patch.object(D, "build", lambda ruwat, packs, out, layout: seen.append(layout) or {}), \
                contextlib.redirect_stdout(io.StringIO()) as printed:
            code = D.main(list(argv))
        return code, seen, printed.getvalue()

    def test_every_layout_by_default(self):
        for cmd in ("build", "check"):
            self.assertEqual(self.run_main(cmd)[:2], (0, list(D.LAYOUTS)), cmd)
            self.assertEqual(self.run_main(cmd, "--layout", OTHER)[:2], (0, [OTHER]), cmd)

    def test_a_problem_of_either_layout_fails_the_check_and_both_are_said(self):
        for layout in D.LAYOUTS:
            code, _, printed = self.run_main("check", bad=(layout,))
            self.assertEqual(code, 1)
            self.assertEqual([x.split(": ")[1] for x in printed.splitlines() if x.startswith("madd data check")], list(D.LAYOUTS))
            self.assertIn(f"{layout}: wrong", printed)

    def test_folders_of_one_layout_need_its_name(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            D.main(["check", "--out", "x"])

    def test_the_folders(self):
        self.assertEqual((D.packs_of(LAYOUT), D.out_of(LAYOUT)), (D.ROOT / "build/pack", D.ROOT / "build/madd_data"))
        self.assertEqual((D.packs_of(OTHER), D.out_of(OTHER)), (D.ROOT / f"build/{OTHER}/pack", D.ROOT / f"build/{OTHER}/madd_data"))

    def test_all_twenty_by_default(self):
        seen = {}
        with mock.patch.object(D, "problems", lambda ruwat, *a, **k: (seen.update(check=ruwat), ([], 1))[1]), \
                mock.patch.object(D, "build", lambda ruwat, *a: seen.update(build=ruwat) or {}), contextlib.redirect_stdout(io.StringIO()):
            D.main(["build"])
            D.main(["check"])
        self.assertEqual((len(set(seen["build"])), seen["build"]), (20, seen["check"]))

    def test_many_bundles_are_built_the_same_over_processes(self):
        """`_each` in this process and over several: the same results in the same order."""
        self.assertEqual(D._each(abs, list(range(-60, 0))), D._each(abs, list(range(-60, -20))) + D._each(abs, list(range(-20, 0))))

    def test_no_letter_is_wanted_of_a_mim_with_sukun(self):
        row = {"i": 0, "cat": "munfasil", "wajh": "tawassut", "cp": None}
        places = lambda **k: {"2:1:1": {"x": [dict(row, **k)]}}
        self.assertEqual(D.letterless(places()), [("2:1:1", "munfasil", "tawassut")])
        self.assertEqual(len(D.letterless(places(wajh="qasr"))), 1)
        self.assertEqual(D.letterless(places(cat="silah_mim_hamza", wajh="sukun")), [])


class Edges(unittest.TestCase):
    """A page that ends inside an āyah: the word after it and the rules of words off the page (madd_place). The words are
    letters strung for the test, no text."""

    @staticmethod
    def word(slot, text, rules=()):
        return {"t": "word", "slot": slot, "text": text, "rules": list(rules)}

    def test_the_word_after_the_page_is_the_last_words_next(self):
        pack = {"view": {"lines": [{"items": [self.word("2:1:1", "بَ"), self.word("2:1:2", "تَا")]}]}, "var": {"2:1:2": ["k", {"a": self.word("2:1:2", "تُو")}]}}
        self.assertEqual([x for _, x in P.page_items(pack)], ["تَا", None, None])
        self.assertEqual([x for _, x in P.page_items(dict(pack, after="ءَ"))], ["تَا", "ءَ", "ءَ"])

    def test_a_rule_of_a_word_off_the_page_is_not_the_words(self):
        own = {"cat": "badal", "wajh": "ishba"}
        off = {"cat": "badal", "wajh": "qasr", "off_page": True, "slot": "2:0:9"}
        for rules in ([off, own], [own, off]):   # (before the page's first word, after its last)
            got = P.word_places(self.word("2:1:1", "ءَا", rules), None)
            self.assertEqual([(r["i"], r["wajh"], bool(r["cp"])) for r in got], [(0, "ishba", True)])
        # counted as the word's, two rules would have one letter between them and neither would be placed
        got = P.word_places(self.word("2:1:1", "ءَا", [own, {**off, "off_page": False}]), None)
        self.assertEqual([r["cp"] for r in got], [None, None])
