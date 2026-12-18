"""tools/print_colour.py: the printed muṣḥaf's coloured words against the engine's page view.

The first classes build a print page from rectangles (no book text, no PDF) and a view of made-up words, so they run
everywhere: the check must agree when the view marks what the page colours, and must name the word when a `hafs`
field is removed from the view (a coloured word the engine does not mark), added to a plain word (a marked word the
print does not colour), or when the engine's line breaks differ from the print's. The label, report and counting classes
plant the errors the labels could bury (a vowel passed off as a madd sign, an āyah-end label swallowing a cause, a flagged
page left out, a skipped page not counted, a word not placed counted as agreement). `HishamIbrahim` reads the real print
and the real views and is skipped where they are absent (CI)."""
import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from tools import print_colour as PC

W, H = 1068, 1360
X0, X1, Y0, Y1 = 42, 849, 44, 1315
BH = (Y1 - Y0) / 15
RED, BLUE = (240, 16, 16), (16, 16, 240)

# made-up words: (letters, width px, pieces); the letters fix how many pieces a word can fall in
WORDS = [("بسم", 60, 1), ("دار", 70, 2), ("كتب", 55, 1), ("زور", 65, 2), ("نعم", 50, 1), ("ملك", 58, 1)]


def blank():
    a = np.full((H, W, 3), 255, dtype=np.uint8)
    a[:, 39:42] = 0          # the frame: long lines the tool finds the text block by
    a[:, 849:852] = 0
    a[41:44, :] = 0
    a[1315:1319, :] = 0
    return a


def print_page(lines, coloured):
    """lines: [[(letters, width, pieces)]] (reading order = right to left); coloured: {(line, index): 'rb'|'g'}."""
    a = blank()
    for li, words in enumerate(lines):
        top = int(Y0 + li * BH + 0.42 * BH)
        bot = int(Y0 + li * BH + 0.58 * BH)
        x = X1 - 6
        for wi, (_, w, pieces) in enumerate(words):
            col = coloured.get((li, wi))
            piece_w = (w - 5 * (pieces - 1)) // pieces
            xx = x
            for _ in range(pieces):
                a[top:bot, xx - piece_w:xx] = 0
                if col == "rb":
                    a[top:bot, xx - piece_w:xx - piece_w // 2] = RED
                    a[top:bot, xx - piece_w // 2:xx] = BLUE
                xx -= piece_w + 5
            x -= w + 16
    return a


def view(lines, marked):
    out = []
    for li, words in enumerate(lines):
        items = []
        for wi, (letters, _, _) in enumerate(words):
            it = {"t": "word", "slot": f"1:1:{li * 10 + wi + 1}", "text": letters}
            if (li, wi) in marked:
                it["hafs"] = letters + "x"
            items.append(it)
        out.append({"n": li + 1, "type": "text", "items": items})
    return {"lines": out}


def verdicts(a, v):
    res = PC.page_result("test", 1, a, v)
    return {r["slot"]: r["verdict"] for r in res["rows"] if r["verdict"] != "both_plain"}, res


LINES = [[WORDS[0], WORDS[1], WORDS[2], WORDS[3]],
         [WORDS[4], WORDS[5], WORDS[0], WORDS[2], WORDS[1]],
         [WORDS[3], WORDS[1], WORDS[4]]]
MARKED = {(0, 1), (1, 2), (2, 2)}
COLOURED = {k: "rb" for k in MARKED}


class AgreementAndPlantedErrors(unittest.TestCase):
    def test_a_page_that_agrees_has_no_mismatch(self):
        got, res = verdicts(print_page(LINES, COLOURED), view(LINES, MARKED))
        self.assertEqual(sorted(got.values()), ["match"] * 3, got)
        self.assertEqual((res["print_only"], res["engine_only"]), (0, 0))

    def test_a_hafs_field_removed_is_a_coloured_word_the_engine_does_not_mark(self):
        v = view(LINES, MARKED)
        plain = view(LINES, MARKED - {(1, 2)})
        got, _ = verdicts(print_page(LINES, COLOURED), plain)
        self.assertEqual(got, {"1:1:2": "match", "1:1:13": "print_only", "1:1:23": "match"}, got)
        self.assertNotEqual(v, plain)

    def test_a_hafs_field_added_is_a_marked_word_the_print_does_not_colour(self):
        got, _ = verdicts(print_page(LINES, COLOURED), view(LINES, MARKED | {(0, 3)}))
        self.assertEqual(got.get("1:1:4"), "engine_only", got)
        self.assertEqual(sorted(v for v in got.values() if v == "match"), ["match"] * 3)

    def test_a_colour_moved_to_the_next_word_is_both(self):
        shifted = {(0, 2): "rb", (1, 2): "rb", (2, 2): "rb"}
        got, _ = verdicts(print_page(LINES, shifted), view(LINES, MARKED))
        self.assertEqual((got["1:1:2"], got["1:1:3"]), ("engine_only", "print_only"), got)

    def test_green_alone_is_another_class_not_a_difference(self):
        a = print_page(LINES, COLOURED)
        # colour word (0, 0) green: the key's class for a wajh of the same letters
        top, bot = int(Y0 + 0.42 * BH), int(Y0 + 0.58 * BH)
        a[top:bot, X1 - 66:X1 - 6] = (16, 200, 16)
        got, _ = verdicts(a, view(LINES, MARKED))
        self.assertNotIn("1:1:1", got)

    def test_a_line_the_print_breaks_differently_still_aligns_by_word_order(self):
        # the view's line 1 ends with the word the print puts first on line 2
        moved = [LINES[0][:3], [LINES[0][3]] + LINES[1], LINES[2]]
        a = print_page(moved, {(0, 1): "rb", (1, 3): "rb", (2, 2): "rb"})
        got, res = verdicts(a, view(LINES, MARKED))
        self.assertEqual(sorted(got.values()), ["match"] * 3, got)

    def test_an_underline_is_not_a_word(self):
        a = print_page(LINES, COLOURED)
        y = int(Y0 + BH * 0.8)
        a[y:y + 3, 300:700] = RED      # a thin long red line below a line of words, as the margin notes draw
        got, _ = verdicts(a, view(LINES, MARKED))
        self.assertEqual(sorted(got.values()), ["match"] * 3, got)


class Pieces(unittest.TestCase):
    def test_expected_pieces_follow_the_letters(self):
        self.assertEqual(PC.max_pieces("كتب"), 1)
        self.assertEqual(PC.max_pieces("ذهب"), 2)      # ذ does not join: a gap can follow it
        self.assertEqual(PC.max_pieces("دار"), 3)      # د and ا both do not, and neither is last
        self.assertEqual(PC.max_pieces("لا"), 1)       # lām-alif is one ligature
        marked = "ذ\u064e" + "ب\u0651\u064e" + "ا\u0670"      # made up: letters ذ ب ا with a fatḥah, shaddah and dagger alif
        self.assertEqual(PC.max_pieces(marked), 2)       # the signs are not letters: ذ is the one gap, ا is last

    def test_parse_pages(self):
        self.assertEqual(PC.parse_pages("3,5,8-10"), [3, 5, 8, 9, 10])

    def test_the_label_names_a_known_cause_and_leaves_the_rest(self):
        rows = [{"slot": "2:5:1", "text": "x", "verdict": "print_only", "red": 100, "blue": 0, "green": 0, "marks": [],
                 "aligned": True, "marked": False, "ends_ayah": False},
                {"slot": "2:5:2", "text": "كتب", "verdict": "print_only", "red": 100, "blue": 200, "green": 0, "marks": [],
                 "aligned": True, "marked": False, "ends_ayah": False}]
        PC.labels(rows)
        self.assertEqual(rows[0]["label"], "red_only")
        self.assertEqual(rows[1]["label"], "")        # red with blue and no known cause: a finding

    def test_a_small_mark_on_a_black_word_is_labelled_apart(self):
        row = {"slot": "2:5:3", "text": "كتب", "verdict": "print_only", "red": 100, "blue": 15, "green": 0, "marks": [],
               "aligned": True, "marked": False, "ends_ayah": False}
        small = {**row, "frac": 0.2}
        whole = {**row, "frac": 0.8, "blue": 200}
        PC.labels([small])
        PC.labels([whole])
        self.assertEqual(small["label"], "partial_mark")
        self.assertEqual(whole["label"], "")          # the whole word is coloured: a finding
        sign = {**row, "frac": 0.6, "blue": 30, "rules": "muttasil=tawassut"}
        diff = {**sign, "rules": "muttasil=tawassut+"}
        PC.labels([sign])
        PC.labels([diff])
        self.assertEqual(sign["label"], "small_blue")
        self.assertEqual(diff["label"], "")           # a rule of the word differs: a finding


def _row(slot="2:5:3", text="كتب", verdict="print_only", **kw):
    """A row as `labels` takes it: a coloured, marked or plain word with its pixel counts."""
    row = {"slot": slot, "text": text, "hafs": None, "red": 0, "blue": 0, "green": 0, "frac": 1.0, "marks": [], "aligned": True,
           "marked": False, "ends_ayah": False, "rules": ""}
    if verdict == "print_only":
        row.update(red=100, blue=200)
    elif verdict == "engine_only":
        row.update(marked=True)
    row.update(kw)
    return row


def _labelled(row, rawi=""):
    PC.labels([row], rawi=rawi)
    return row["label"]


# made-up words from code points (no book text): the letters قطب with the signs a word can differ in
Q, T, B = "ق", "ط", "ب"
FATHA, KASRA, DAMMA, SUKUN, JAZM, SHADDA = "َ", "ِ", "ُ", "ْ", "ۡ", "ّ"
MADDA, SMALL_WAW, DAGGER, SMALL_SEEN = "ٓ", "ۥ", "ٰ", "ۜ"
BASE = Q + FATHA + T + FATHA + B + FATHA


class SignLabels(unittest.TestCase):
    """`marks_only` is for a madd sign, a shaddah or a ṣilah sign; a word whose vowel, sukūn or dagger alif differs is
    `vowel_differs`, which the headline does not leave out."""

    def engine_only(self, text, hafs):
        return _labelled(_row(verdict="engine_only", text=text, hafs=hafs))

    def test_a_madd_sign_or_a_shaddah_is_marks_only(self):
        self.assertEqual(self.engine_only(BASE, BASE + MADDA), "marks_only")
        self.assertEqual(self.engine_only(BASE, Q + FATHA + T + SHADDA + FATHA + B + FATHA), "marks_only")
        self.assertEqual(self.engine_only(BASE + SMALL_WAW, BASE), "marks_only")      # a ṣilah sign alone

    def test_a_vowel_a_sukun_or_a_dagger_alif_that_differs_is_not_marks_only(self):
        self.assertEqual(self.engine_only(BASE, Q + FATHA + T + KASRA + B + FATHA), "vowel_differs")     # fatḥah for kasrah
        self.assertEqual(self.engine_only(Q + FATHA + T + SUKUN + B + FATHA, BASE), "vowel_differs")    # a sukūn the engine has
        self.assertEqual(self.engine_only(BASE + DAGGER, BASE), "vowel_differs")                          # a dagger alif
        # the ṣilah of mīm al-jamʿ swaps a sukūn for a ḍammah and adds the small waw: a vowel differs
        self.assertEqual(self.engine_only(Q + FATHA + T + FATHA + B + DAMMA + SMALL_WAW, Q + FATHA + T + FATHA + B + JAZM),
                         "vowel_differs")
        # a madd sign beside a vowel difference is still a vowel difference
        self.assertEqual(self.engine_only(BASE, Q + FATHA + T + FATHA + B + KASRA + MADDA), "vowel_differs")

    def test_any_other_sign_is_sign_differs(self):
        self.assertEqual(self.engine_only(BASE, BASE + SMALL_SEEN), "sign_differs")

    def test_the_letters_must_still_be_hafss(self):
        # other letters: no label (a finding), whatever the signs
        self.assertEqual(self.engine_only(BASE, Q + FATHA + T + FATHA + Q + FATHA), "")

    def test_the_headline_keeps_vowel_differs_and_leaves_marks_only_out(self):
        self.assertTrue(PC.droppable("marks_only"))
        self.assertTrue(PC.droppable("wajh:silah_mim=silah"))
        for lab in ("", "vowel_differs", "sign_differs", "ayah_end", "not_placed"):
            self.assertFalse(PC.droppable(lab), lab)
        mism = [{"label": "marks_only", "verdict": "engine_only", "flag": ""}, {"label": "vowel_differs", "verdict": "engine_only", "flag": ""}]
        summary = [{"match": "8", "flag": ""}]
        got = PC.precision_recall(summary, mism, PC.dropped_labels(mism))
        self.assertEqual(got["engine_only"], 1)      # the vowel word is not left out; the madd word is
        self.assertAlmostEqual(got["recall"], 8 / 9)

    def test_a_marked_word_with_no_box_is_not_placed_not_marks_only(self):
        row = _row(verdict="engine_only", text=BASE, hafs=BASE + MADDA, aligned=False)
        self.assertEqual(_labelled(row), "not_placed")      # the print was not read there: nothing to say it does not colour it


class AyahEndLabel(unittest.TestCase):
    """The specific causes come first; `ayah_end` is the last resort and is not left out of the headline, `ayah_end_stop`
    is given only where the engine's stop reading of the word differs from its waṣl reading."""

    def test_a_specific_cause_wins_over_the_ayah_end(self):
        rl = _row(text="دار", red=100, blue=0, ends_ayah=True)
        self.assertEqual(_labelled(rl), "ra_lam")
        red = _row(text="كتب", red=100, blue=0, ends_ayah=True)
        self.assertEqual(_labelled(red), "red_only")
        part = _row(red=100, blue=15, frac=0.2, ends_ayah=True)
        self.assertEqual(_labelled(part), "partial_mark")
        small = _row(red=100, blue=30, frac=0.6, ends_ayah=True, rules="muttasil=tawassut")
        self.assertEqual(_labelled(small), "small_blue")
        ya = _row(text="هدى", red=100, blue=40, frac=0.6, ends_ayah=True, rules="imala_ya=taqlil")
        self.assertEqual(_labelled(ya, rawi="warsh"), "imala")

    def test_a_coloured_word_before_the_marker_with_no_cause_is_kept(self):
        row = _row(red=100, blue=200, frac=0.9, ends_ayah=True)
        self.assertEqual(_labelled(row), "ayah_end")
        self.assertFalse(PC.droppable("ayah_end"))
        self.assertTrue(PC.droppable("ayah_end_stop"))
        not_end = _row(red=100, blue=200, frac=0.9)
        self.assertEqual(_labelled(not_end), "")

    def test_the_wajh_label_wins_over_the_ayah_end(self):
        row = _row(red=100, blue=200, frac=0.9, ends_ayah=True, verdict="print_only")
        PC.labels([row])
        self.assertEqual(row["label"], "ayah_end")
        PC.wajh_flips(FakeMushaf(plain_text="x", switched_text="y", hafs="x"), "r", [row], {})
        self.assertEqual(row["label"], "wajh:cat=b")

    def test_a_stop_reading_that_differs_gives_ayah_end_stop(self):
        row = _row(red=100, blue=200, frac=0.9, ends_ayah=True)
        PC.labels([row])
        PC.stop_reasons(FakeMushaf(plain_text="x", stop_text="x", hafs="x"), "r", [row], {})
        self.assertEqual(row["label"], "ayah_end")                  # the same text, no stop-only rule: no reason
        PC.stop_reasons(FakeMushaf(plain_text="x", stop_text="x", hafs="x", stop_only_rule=True), "r", [row], {})
        self.assertEqual(row["label"], "ayah_end_stop")             # a rule that holds at a stop only
        row["label"] = "ayah_end"
        PC.stop_reasons(FakeMushaf(plain_text="x", stop_text="y", hafs="x"), "r", [row], {})
        self.assertEqual(row["label"], "ayah_end_stop")             # the stop form is another text


class Word:
    def __init__(self, slot, text, hafs):
        self.slot, self.text, self.hafs = slot, text, hafs


class FakeMushaf:
    """The part of mushaf_model.api.Mushaf that wajh_flips and stop_reasons read: one word, 2:5:3, whose text is
    `plain_text` read on into the next āyah, `stop_text` at a stop (default: the same) and `switched_text` under cat=b."""

    def __init__(self, plain_text, hafs, stop_text=None, switched_text=None, stop_only_rule=False):
        self.plain, self.hafs, self.stop = plain_text, hafs, stop_text or plain_text
        self.switched, self.stop_only_rule = switched_text, stop_only_rule

    def read(self, rawi, ref, choice=None, stop=None, marks=False):
        text = self.switched if choice else (self.plain if stop is False else self.stop)
        return [Word("2:5:3", text, self.hafs)]

    def choices(self, rawi, ref, stop=None):
        out = {"cat": {"b": ["wafi 1"]}} if self.switched is not None else {}
        if stop is not False and self.stop_only_rule:
            out["madd_arid"] = {"qasr": ["wafi 79"]}
        return out


class NotPlaced(unittest.TestCase):
    def test_an_unmarked_word_with_no_box_is_not_agreement(self):
        plain = {"aligned": False, "red": 0, "blue": 0, "marked": False}
        self.assertEqual(PC.classify(plain), "not_placed")
        self.assertEqual(PC.classify({**plain, "aligned": True}), "both_plain")
        self.assertEqual(PC.classify({**plain, "marked": True}), "engine_only")       # a marked word with no box is a mismatch to look at

    def test_a_page_counts_the_words_the_alignment_left_out(self):
        extra = [LINES[0], LINES[1] + [("حصر", 50, 1)], LINES[2]]       # the view has a word the print does not draw
        v = view(extra, MARKED)
        res = PC.page_result("test", 1, print_page(LINES, COLOURED), v)
        self.assertEqual(res["not_placed"], 1, [(r["slot"], r["verdict"]) for r in res["rows"]])
        self.assertEqual(res["words"] - res["not_placed"] - res["match"], sum(1 for r in res["rows"] if r["verdict"] == "both_plain"))
        text = PC.format_summary("test", PC.figures([{**{k: res[k] for k in PC.SUM_COLS if k in res}, "flag": ""}], []))
        self.assertIn("1 words not placed", text)


class Minpx(unittest.TestCase):
    """MINPX is the count of coloured pixels that makes a word coloured: a faint smudge under it is not, a real coloured
    word over it is. (The defaults are read at call time of the source, so a MINPX of 1 or of 200 fails this.)"""

    def page(self):
        a = print_page(LINES, {})
        top = int(Y0 + 0.44 * BH)
        smudge_x1 = X1 - 6                           # word (0, 0): 60 px wide, black
        a[top:top + 5, smudge_x1 - 30:smudge_x1 - 24] = RED          # 5 x 6 = 30 red px
        word_x1 = X1 - 6 - 60 - 16                   # word (0, 1)'s first piece
        a[top:top + 5, word_x1 - 40:word_x1 - 28] = RED               # 5 x 12 = 60 red
        a[top:top + 5, word_x1 - 24:word_x1 - 12] = BLUE              # 5 x 12 = 60 blue
        return a

    def test_a_smudge_under_minpx_is_plain_and_a_coloured_word_over_it_is_coloured(self):
        res = PC.page_result("test", 1, self.page(), view(LINES, {(0, 1)}))
        smudge, word = res["rows"][0], res["rows"][1]
        self.assertEqual((smudge["red"], smudge["blue"]), (30, 0))
        self.assertEqual((word["red"], word["blue"]), (60, 60))
        self.assertLess(30, PC.MINPX)
        self.assertLessEqual(PC.MINPX, 120)
        self.assertEqual((smudge["verdict"], word["verdict"]), ("both_plain", "match"))
        # the same smudge on a word the engine marks is engine-only, not a match
        res = PC.page_result("test", 1, self.page(), view(LINES, {(0, 0), (0, 1)}))
        self.assertEqual(res["rows"][0]["verdict"], "engine_only")


class Skipped(unittest.TestCase):
    """A page with no view, or that the PDF does not have, is counted and listed in every mode."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.views = self.tmp / "views"
        self.views.mkdir()
        import json
        (self.views / "warsh_p001.json").write_text(json.dumps(view(LINES, MARKED)), encoding="utf-8")
        (self.views / "warsh_p002.json").write_text(json.dumps(view(LINES, MARKED)), encoding="utf-8")
        self.addCleanup(__import__("shutil").rmtree, self.tmp, True)

    def render(self, bid, page, books=None, dpi=PC.DPI):
        if page == 2:
            raise PC.MissingPage("the PDF has no page 2")
        return print_page(LINES, COLOURED)

    def kw(self):
        return {"out": self.tmp / "out", "book": None, "sheets": False, "minpx": PC.MINPX, "wajh": False, "views": self.views}

    def test_check_pages_lists_a_page_with_no_view_and_a_page_the_pdf_lacks(self):
        with mock.patch.object(PC, "render_page", self.render):
            res = PC.check_pages("warsh", [1, 2, 3], quiet=True, **self.kw())
        self.assertEqual([s["page"] for s in res["skipped"]], [2, 3])
        self.assertEqual(len(res["summary"]), 1)
        rows = PC.read_tsv(self.tmp / "out" / "warsh" / "skipped.tsv")
        self.assertEqual([r["page"] for r in rows], ["2", "3"])
        text = PC.format_summary("warsh", PC.figures(res["summary"], res["mismatches"], res["skipped"]), res["skipped"])
        self.assertIn("2 skipped", text)

    def test_the_parallel_run_prints_them_too(self):
        with mock.patch.object(PC, "render_page", self.render):
            parts = [("warsh", PC._job_collect(("warsh", pages, self.kw()))[1]) for pages in ([1, 3], [2])]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            PC.merge_runs(parts, self.tmp / "out")
        self.assertIn("2 skipped", buf.getvalue())
        rows = PC.read_tsv(self.tmp / "out" / "warsh" / "skipped.tsv")
        self.assertEqual([r["page"] for r in rows], ["2", "3"])

    @unittest.skipUnless(importlib.util.find_spec("pymupdf"), "needs the render extras (pymupdf): .venv/bin/pip install -e \".[render]\"")
    def test_a_page_the_pdf_does_not_have_is_missing_not_an_index_error(self):
        import pymupdf
        pdf = self.tmp / "b.pdf"
        doc = pymupdf.open()
        for _ in range(2):
            doc.new_page(width=100, height=100)
        doc.save(str(pdf))
        books = {"b": {"file": "b.pdf", "offset": 0, "main": "t"}}
        with mock.patch.object(PC, "BOOKS", self.tmp):
            self.assertEqual(PC.render_page("b", 2, books, dpi=20).shape[2], 3)
            for page in (3, 0):        # past the end; and 0, which a negative index would turn into the last page
                with self.assertRaises(PC.Missing):
                    PC.render_page("b", page, books, dpi=20)


class FlaggedPages(unittest.TestCase):
    """The report writes the mismatches of flagged pages too (marked), the figures over clean pages and over all pages,
    and hidden.tsv for what the headline leaves out."""

    def setUp(self):
        self.out = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, self.out, True)
        d = self.out / "warsh"
        summary = [{"rawi": "warsh", "page": 1, "words": 100, "marked": 10, "coloured": 10, "match": 9, "print_only": 1, "engine_only": 0,
                    "not_placed": 2, "flag": ""},
                   {"rawi": "warsh", "page": 2, "words": 100, "marked": 10, "coloured": 10, "match": 5, "print_only": 5, "engine_only": 0,
                    "not_placed": 0, "flag": "align?"}]

        def mm(page, slot, label, flag, verdict="print_only"):
            return {"rawi": "warsh", "page": page, "line": 1, "slot": slot, "text": "x", "hafs": "", "verdict": verdict, "label": label,
                    "red": 100, "blue": 100, "green": 0, "frac": 0.9, "flag": flag, "rules": ""}
        self.mism = [mm(1, "1:1:2", "", ""), mm(1, "1:1:3", "red_only", ""), mm(1, "1:1:4", "vowel_differs", "", "engine_only"),
                     mm(2, "1:1:5", "", "align?"), mm(2, "1:1:6", "marks_only", "align?", "engine_only")]
        PC.write_run(d, summary, self.mism, [])
        self.summary = summary

    def test_findings_hold_flagged_pages_marked_and_the_labels_that_are_no_cause(self):
        PC.report(self.out)
        rows = PC.read_tsv(self.out / "findings.tsv")
        got = {(r["slot"], r["page_flag"]) for r in rows}
        self.assertEqual(got, {("1:1:2", "clean"), ("1:1:4", "clean"), ("1:1:5", "flagged")}, got)

    def test_hidden_lists_every_mismatch_the_headline_leaves_out_with_its_label(self):
        PC.report(self.out)
        rows = PC.read_tsv(self.out / "hidden.tsv")
        self.assertEqual({(r["slot"], r["label"]) for r in rows}, {("1:1:3", "red_only"), ("1:1:6", "marks_only")})
        self.assertEqual(len(PC.read_tsv(self.out / "findings.tsv")) + len(rows), len(self.mism))

    def test_the_summary_gives_both_figures_and_the_flagged_count(self):
        fig = PC.figures(self.summary, self.mism)
        self.assertEqual(fig["flagged"], 1)
        self.assertEqual(fig["not_placed"], 2)
        self.assertEqual(fig["raw"]["clean"]["print_only"], 2)       # the unlabelled and the red_only of page 1
        self.assertEqual(fig["raw"]["all"]["print_only"], 3)
        self.assertEqual(fig["left_out"]["clean"]["print_only"], 1)  # red_only left out
        self.assertEqual(fig["left_out"]["all"]["print_only"], 2)    # the flagged page's unlabelled word stays
        self.assertNotEqual(fig["raw"]["clean"]["precision"], fig["raw"]["all"]["precision"])
        text = PC.format_summary("warsh", fig)
        self.assertIn("1 flagged", text)
        self.assertIn("clean pages / all pages", text)
        self.assertIn("red_only 1 out", text)
        self.assertIn("vowel_differs 1", text)
        self.assertNotIn("vowel_differs 1 out", text)
        self.assertIn("2 words not placed", text)
        self.assertLess(text.index("raw"), text.index("causes left out"))      # the raw figures come first


def _have_print_and_views() -> bool:
    try:
        pdf = PC.BOOKS / PC.load_map()["books"]["ibn_amir"]["file"]
        import pymupdf  # noqa: F401
    except ImportError:
        return False
    return pdf.exists() and (PC.VIEWS / "hisham_p484.json").exists()


@unittest.skipUnless(_have_print_and_views(), "the printed muṣḥaf (books/) or the page views (build/page) are absent")
class HishamIbrahim(unittest.TestCase):
    """wafi 210: Hishām reads Ibrāhīm with the alif at 29:31:4, 42:13:15, 51:24:5, 53:37:1, 57:26:4. The print colours
    all five (the print is the fact). The engine read them as Ḥafṣ until 7711fb7, so a view exported before it gives
    print_only and one exported after it gives match."""
    SLOTS = ["29:31:4", "42:13:15", "51:24:5", "53:37:1", "57:26:4"]

    def test_the_print_colours_the_five(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            PC.places("hisham", self.SLOTS)
        lines = buf.getvalue().splitlines()
        self.assertEqual(len(lines), 5, buf.getvalue())
        for slot, line in zip(self.SLOTS, lines):
            f = line.split()       # slot, page, verdict, label, "red", N, "blue", N, "green", N, marked/unmarked, flag
            self.assertEqual(f[0], slot, line)
            # coloured in the print: 'match' (the engine marks it) or 'print_only' (a view exported before 7711fb7); never
            # 'both_plain', 'engine_only' or 'not_placed', which would say the print does not colour it
            self.assertIn(f[2], ("match", "print_only"), line)
            self.assertGreaterEqual(int(f[5]) + int(f[7]), PC.MINPX, line)


if __name__ == "__main__":
    unittest.main()
