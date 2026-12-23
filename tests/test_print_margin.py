"""tools/print_margin.py: the margin notes of the printed muṣḥafs against the two ruwāt of the engine.

The classes build a print page from rectangles (no book text, no PDF) with a text frame, lines of made-up words, an
underline under one word and a note in the margin strip, and two views of made-up words, so they run everywhere. The
tool must agree when the underlined word is a word where the two ruwāt differ, and must name the fault when a note is taken
away (the underline stays: `underline, no note`), an underline is taken away (the note stays: `note, not placed`, and the
word that differs is `engine differs, no note`), the engine's margin rāwī is made equal to the main (`note, engine same`),
or the underline is moved to another word. The unit classes plant what the detectors could mistake: a thick bar for an
underline, a tail of a letter, a note drawn in two colours. `YaqubPageThree` reads the real print and views and is skipped
where they are absent (CI)."""
import importlib.util
import unittest
from pathlib import Path

import numpy as np

from tools import print_colour as PC
from tools import print_margin as PM

W, H = 1068, 1360
X0, X1, Y0, Y1 = 42, 849, 44, 1315
BH = (Y1 - Y0) / 15
MX0, MX1 = 896, 1060
RED, PURPLE, GREEN, BLACK = (255, 0, 0), (149, 0, 180), (0, 170, 0), (0, 0, 0)

WORDS = [("بسم", 60, 1), ("دار", 70, 2), ("كتب", 55, 1), ("زور", 65, 2), ("نعم", 50, 1), ("ملك", 58, 1)]
LINES = [[WORDS[0], WORDS[1], WORDS[2], WORDS[3]],
         [WORDS[4], WORDS[5], WORDS[0], WORDS[2], WORDS[1]],
         [WORDS[3], WORDS[1], WORDS[4]]]


def blank():
    a = np.full((H, W, 3), 255, dtype=np.uint8)
    a[:, 39:42] = 0          # the text frame: long lines the tool finds the text block by
    a[:, 849:852] = 0
    a[41:44, :892] = 0
    a[1315:1319, :892] = 0
    a[:, 888:892] = 0        # the outer border of the sheet: the margin lies beyond it
    a[:, 1064:] = 0
    a[:4] = (230, 163, 0)
    a[1355:] = (230, 163, 0)
    return a


def word_boxes(lines):
    """[(line index, word index, x0, x1)] of the made-up words: a bar per piece, reading right to left."""
    out = []
    for li, words in enumerate(lines):
        x = X1 - 6
        for wi, (_, w, pieces) in enumerate(words):
            out.append((li, wi, x - w, x))
            x -= w + 16
    return out


def print_page(lines, underlines=(), notes=()):
    """underlines: [(line, word index, colour, thickness)]; notes: [(line, kind)] with kind 'plain' (the word, a red rule),
    'boxed' (the word, a red rule, a green frame) or 'purple' (the word, a purple rule)."""
    a = blank()
    boxes = {(li, wi): (x0, x1) for li, wi, x0, x1 in word_boxes(lines)}
    for li, words in enumerate(lines):
        top = int(Y0 + li * BH + 0.38 * BH)
        bot = int(Y0 + li * BH + 0.52 * BH)
        x = X1 - 6
        for wi, (_, w, pieces) in enumerate(words):
            piece_w = (w - 5 * (pieces - 1)) // pieces
            xx = x
            for _ in range(pieces):
                a[top:bot, xx - piece_w:xx] = 0
                xx -= piece_w + 5
            x -= w + 16
    for li, wi, colour, thick in underlines:
        x0, x1 = boxes[(li, wi)]
        y = int(Y0 + li * BH + 0.80 * BH)
        a[y:y + thick, x0:x1] = colour
    for li, kind in notes:
        top = int(Y0 + li * BH + 0.25 * BH)
        a[top:top + 28, MX0 + 40:MX0 + 120] = 0            # the word, written again
        a[top + 30:top + 32, MX0:MX1 - 2] = RED if kind != "purple" else PURPLE
        if kind == "boxed":
            a[top + 36:top + 38, MX0:MX1 - 2] = GREEN
            a[top + 36:top + 60, MX0:MX0 + 2] = GREEN
            a[top + 36:top + 60, MX1 - 4:MX1 - 2] = GREEN
            a[top + 58:top + 60, MX0:MX1 - 2] = GREEN
    return a


def view(lines, differing=(), margin=False):
    """A view of the made-up words; the margin rāwī's differs at `differing` (li, wi) by a letter."""
    out = []
    for li, words in enumerate(lines):
        items = []
        for wi, (letters, _, _) in enumerate(words):
            t = letters + ("ً" if margin and (li, wi) in differing else "")
            items.append({"t": "word", "slot": f"1:1:{li * 10 + wi + 1}", "text": t})
        out.append({"n": li + 1, "type": "text", "items": items})
    return {"lines": out, "rules": []}


def read(a, differing=(), views=None):
    mv = view(LINES)
    gv = view(LINES, differing, margin=True) if views is None else views
    res = PM.read_margin_page(a, mv, gv)
    return res, PM.verdicts(res)


def classes(recs):
    return sorted(r["class"] for r in recs)


DIFF = {(0, 1)}                    # the two ruwāt differ at line 1, word 2 (slot 1:1:2)


class PlantedFaults(unittest.TestCase):
    def test_an_underlined_word_with_a_note_where_the_ruwat_differ_agrees(self):
        a = print_page(LINES, [(0, 1, BLACK, 3)], [(0, "plain")])
        res, recs = read(a, DIFF)
        self.assertEqual(classes(recs), ["agree"], recs)
        self.assertEqual(recs[0]["slots"], "1:1:2")

    def test_a_note_taken_away_leaves_an_underline_with_no_note(self):
        a = print_page(LINES, [(0, 1, BLACK, 3)], [])
        _, recs = read(a, DIFF)
        self.assertEqual(classes(recs), ["underline, no note"], recs)

    def test_an_underline_taken_away_leaves_a_note_not_placed_and_a_word_with_no_note(self):
        a = print_page(LINES, [], [(0, "plain")])
        _, recs = read(a, DIFF)
        self.assertEqual(classes(recs), ["engine differs, no note", "note, not placed"], recs)

    def test_the_margin_rawi_made_equal_to_the_main_gives_a_note_the_engine_does_not_have(self):
        a = print_page(LINES, [(0, 1, BLACK, 3)], [(0, "plain")])
        _, recs = read(a, ())
        self.assertEqual(classes(recs), ["note, engine same"], recs)

    def test_an_underline_moved_to_another_word_names_both_faults(self):
        a = print_page(LINES, [(0, 3, BLACK, 3)], [(0, "plain")])      # under word 4: the differing word is word 2
        _, recs = read(a, DIFF)
        self.assertEqual(classes(recs), ["engine differs, no note", "note, engine same"], recs)

    def test_a_note_under_the_word_beside_the_differing_one_is_agreement_by_the_neighbour(self):
        a = print_page(LINES, [(0, 2, BLACK, 3)], [(0, "plain")])      # the note writes two words: the differing one is beside
        _, recs = read(a, DIFF)
        self.assertEqual(classes(recs), ["agree"], recs)
        self.assertTrue(recs[0]["near_only"])

    def test_a_differing_word_the_alignment_gave_no_box_is_not_placed_never_agreement(self):
        res = {"slots": ["1:1:1", "1:1:2"], "diffs": {"1:1:2": "text"}, "groups": [], "notes": [], "unplaced": ["1:1:2"]}
        recs = PM.verdicts(res)
        self.assertEqual(classes(recs), ["not placed"], recs)

    def test_two_notes_two_underlines_two_lines_each_agree(self):
        a = print_page(LINES, [(0, 1, BLACK, 3), (2, 0, RED, 3)], [(0, "plain"), (2, "boxed")])
        _, recs = read(a, {(0, 1), (2, 0)})
        self.assertEqual(classes(recs), ["agree", "agree"], recs)
        self.assertEqual({r["note_kind"] for r in recs}, {"plain", "boxed"})

    def test_a_purple_note_is_told_from_a_plain_one(self):
        a = print_page(LINES, [(1, 2, PURPLE, 3)], [(1, "purple")])
        res, _ = read(a, {(1, 2)})
        self.assertEqual([n["kind"] for n in res["notes"]], ["purple"])

    def test_a_page_with_a_difference_and_neither_underline_nor_note_is_not_laid_on_the_print(self):
        a = print_page(LINES, [], [])
        res, recs = read(a, DIFF)
        self.assertFalse(res["aligned"])
        self.assertEqual(classes(recs), ["engine differs, no note"], recs)
        self.assertEqual(res["placed"], res["words"])

    def test_a_stroke_on_a_line_the_view_has_no_words_for_is_the_title_not_an_underline(self):
        a = print_page(LINES, [], [])
        top = int(Y0 + 5 * BH + 0.38 * BH)
        a[top:top + 28, 300:420] = 0                                   # the basmalah's red calligraphy: ink with a line under it
        y = int(Y0 + 5 * BH + 0.80 * BH)
        a[y:y + 2, 300:420] = RED
        res, recs = read(a, ())
        self.assertEqual(res["groups"], [])
        self.assertEqual(recs, [])

    def test_a_page_with_no_difference_and_no_note_is_empty(self):
        a = print_page(LINES, [], [])
        res, recs = read(a, ())
        self.assertEqual(recs, [])
        self.assertEqual(res["notes"], [])


class Detectors(unittest.TestCase):
    def strokes(self, a):
        cls = PM.hue_class(a)
        return PM.text_strokes(cls > 0, cls, (X0, X1, Y0, Y1))

    def test_a_thin_flat_line_under_a_word_is_an_underline_with_its_colour(self):
        a = print_page(LINES, [(0, 1, RED, 3)], [])
        s = self.strokes(a)
        self.assertEqual([(t["line"], t["colour"]) for t in s], [(1, "red")], s)

    def test_a_thick_bar_is_a_letter_stroke_not_an_underline(self):
        a = print_page(LINES, [(0, 1, BLACK, 6)], [])
        self.assertEqual(self.strokes(a), [])

    def test_a_red_line_five_rows_thick_is_the_imala_underline_of_the_abu_amr_text(self):
        a = print_page(LINES, [(0, 1, RED, 5)], [])
        self.assertEqual([(t["line"], t["colour"]) for t in self.strokes(a)], [(1, "red")])

    def test_a_red_bar_nine_rows_thick_is_still_no_underline(self):
        a = print_page(LINES, [(0, 1, RED, 9)], [])
        self.assertEqual(self.strokes(a), [])

    def test_a_purple_line_with_ink_close_under_it_is_still_an_underline(self):
        a = print_page(LINES, [(0, 1, PURPLE, 3)], [])
        x0, x1 = [b for b in word_boxes(LINES) if b[:2] == (0, 1)][0][2:]
        y = int(Y0 + 0.80 * BH)
        a[y + 4:y + 6, x0:x1:2] = 0                      # the next line's marks, 1 px under the line
        self.assertEqual([t["colour"] for t in self.strokes(a)], ["purple"])

    def test_a_black_line_with_ink_close_under_it_is_no_underline(self):
        a = print_page(LINES, [(0, 1, BLACK, 3)], [])
        x0, x1 = [b for b in word_boxes(LINES) if b[:2] == (0, 1)][0][2:]
        y = int(Y0 + 0.80 * BH)
        a[y + 4:y + 6, x0:x1:2] = 0
        self.assertEqual(self.strokes(a), [])

    def test_a_short_stroke_is_not_an_underline(self):
        a = print_page(LINES, [], [])
        y = int(Y0 + 0.80 * BH)
        a[y:y + 3, 300:315] = 0
        self.assertEqual(self.strokes(a), [])

    def test_a_stroke_with_ink_right_above_it_is_part_of_a_letter(self):
        a = print_page(LINES, [], [])
        y = int(Y0 + 0.80 * BH)
        a[y:y + 3, 300:340] = 0
        a[y - 3:y, 300:340] = 0          # ink above, all along: the foot of a letter
        self.assertEqual(self.strokes(a), [])

    def test_a_flat_stroke_with_no_word_above_it_is_a_kashida_not_an_underline(self):
        a = print_page(LINES, [], [])
        y = int(Y0 + 0.80 * BH)
        a[y:y + 3, 300:380] = 0          # nothing in the rows above: no word to underline
        self.assertEqual(self.strokes(a), [])

    def test_a_stroke_high_in_the_band_is_not_an_underline(self):
        a = print_page(LINES, [], [])
        y = int(Y0 + 0.2 * BH)
        a[y:y + 3, 300:340] = 0
        self.assertEqual(self.strokes(a), [])

    def test_hue_classes(self):
        px = np.array([[0, 0, 0], [255, 0, 0], [149, 0, 180], [0, 170, 0], [0, 0, 255], [230, 163, 0], [255, 255, 255],
                       [255, 150, 150]], dtype=np.uint8)
        got = PM.hue_class(px).tolist()
        self.assertEqual(got[:7], [1, 2, 3, 4, 5, 6, 0], got)

    def test_the_margin_starts_beyond_the_outer_border(self):
        a = print_page(LINES, [], [])
        x0, x1 = PM.margin_span(a.sum(axis=2) < 600)
        self.assertEqual((x0, x1), (891 + 6, W - 8), (x0, x1))

    def test_a_gap_of_a_line_cuts_two_notes_a_small_one_does_not(self):
        a = print_page(LINES, [], [(0, "plain"), (2, "plain")])
        res, _ = read(a, ())
        self.assertEqual(len(res["notes"]), 2)

    def test_plain_notes_whose_ink_runs_together_are_cut_after_each_rule_a_boxed_one_is_not(self):
        a = print_page(LINES, [], [(1, "plain")])
        top = int(Y0 + 1 * BH + 0.25 * BH)
        a[top + 38:top + 66, MX0 + 40:MX0 + 120] = 0              # the next word, 6 px under the first note's rule
        a[top + 68:top + 70, MX0:MX1 - 2] = RED                   # and its own rule
        res, _ = read(a, ())
        self.assertEqual(len(res["notes"]), 2, [(n["y0"], n["y1"], n["kind"]) for n in res["notes"]])
        boxed = print_page(LINES, [], [(1, "boxed")])
        self.assertEqual(len(read(boxed, ())[0]["notes"]), 1)

    def test_a_green_frame_makes_a_note_boxed(self):
        a = print_page(LINES, [], [(1, "boxed")])
        res, _ = read(a, ())
        self.assertEqual([n["kind"] for n in res["notes"]], ["boxed"])


class Engine(unittest.TestCase):
    def v(self, text, rules=()):
        return {"lines": [{"n": 1, "type": "text", "items": [{"t": "word", "slot": "1:1:1", "text": text}]}],
                "rules": [{"slot": "1:1:1", "cat": c, "wajh": w, "differs": d, "text_visible": tv, "placed": pl}
                          for c, w, d, tv, pl in rules]}

    def test_a_different_written_word_differs(self):
        self.assertEqual(PM.engine_diffs(self.v("بسم"), self.v("بسمً")), {"1:1:1": "text"})

    def test_the_same_word_with_a_visible_rule_that_differs_differs(self):
        m = self.v("بسم", [("naql", "a", True, True, True)])
        g = self.v("بسم", [("naql", "b", True, True, True)])
        self.assertEqual(PM.engine_diffs(m, g), {"1:1:1": "rule:naql"})

    def test_the_first_word_of_a_page_takes_its_causes_from_the_last_word_of_the_page_before(self):
        before_m = self.v("بسم", [("idgham_ghunna", "bila_ghunna", True, True, True)])
        before_g = self.v("بسم", [("idgham_ghunna", "ghunna", True, True, True)])
        got = PM.engine_diffs(self.v("وَّبسم"), self.v("وبسم"), (before_m, before_g))
        self.assertEqual(got, {"1:1:1": "text[idgham_ghunna]"})
        self.assertEqual(PM.engine_diffs(self.v("وَّبسم"), self.v("وبسم")), {"1:1:1": "text"})      # with no page before: nothing to say

    def test_a_rule_that_does_not_show_is_not_a_difference(self):
        m = self.v("بسم", [("naql", "a", True, False, False)])
        g = self.v("بسم", [("naql", "b", True, False, False)])
        self.assertEqual(PM.engine_diffs(m, g), {})

    def test_a_slot_in_one_view_only_differs(self):
        m = self.v("بسم")
        g = {"lines": [{"n": 1, "type": "text", "items": []}], "rules": []}
        self.assertEqual(PM.engine_diffs(m, g), {"1:1:1": "text"})


class Figures(unittest.TestCase):
    """The headline figures are read from the tsv rows: a planted extra note, a planted missing note and a flagged page must
    each move the one figure they are meant to."""

    def row(self, page, cls, kind="plain", engine="", written=""):
        return {"book": "yaqub", "page": str(page), "class": cls, "note_kind": kind, "engine": engine, "written": written}

    def summ(self, flagged=()):
        return [{"page": str(p), "flag": "align?" if p in flagged else "", "words": "100", "placed": "100"} for p in (1, 2, 3)]

    def test_a_note_where_the_engine_has_no_difference_lowers_the_precision_of_the_plain_notes(self):
        rows = [self.row(1, "agree", engine="1:1:1=text"), self.row(2, "agree", engine="1:1:2=text"),
                self.row(3, "note, engine same")]
        t = PM.tally(rows, self.summ(), [])
        self.assertEqual(t["plain"], (2, 3))
        self.assertAlmostEqual(t["precision_plain"], 2 / 3)

    def test_a_differing_word_with_no_note_lowers_the_recall(self):
        rows = [self.row(1, "agree", engine="1:1:1=text;1:1:2=text"), self.row(2, "engine differs, no note", engine="1:2:1=text"),
                self.row(3, "not placed", engine="1:3:1=text")]
        t = PM.tally(rows, self.summ(), [])
        self.assertEqual((t["covered"], t["missed"]), (2, 2))
        self.assertAlmostEqual(t["recall"], 0.5)

    def test_a_flagged_page_is_left_out_of_the_clean_figures_and_kept_in_the_others(self):
        rows = [self.row(1, "agree", engine="1:1:1=text"), self.row(2, "note, engine same"), self.row(3, "agree", engine="1:3:1=text")]
        everything = PM.tally(rows, self.summ(flagged={2}), [])
        clean = PM.tally(rows, self.summ(flagged={2}), [], only_clean=True)
        self.assertEqual((everything["plain"], clean["plain"]), ((2, 3), (2, 2)))
        self.assertEqual((everything["flagged"], clean["pages"]), (1, 2))

    def test_a_missed_word_the_book_says_it_leaves_out_is_counted_apart_one_it_does_not_is_a_miss(self):
        rows = [self.row(1, "agree", engine="1:1:1=text"),
                self.row(2, "engine differs, no note", engine="1:2:1=text[idgham_ghunna]"),
                self.row(3, "engine differs, no note", engine="1:3:1=text[idgham_kabir]")]
        t = PM.tally(rows, self.summ(), [], book="hamzah")
        self.assertEqual((t["covered"], t["missed"], t["explained"]), (1, 1, 1))
        other = PM.tally(rows, self.summ(), [], book="abu_amr")           # the same words in a book that gives no such rule
        self.assertEqual((other["missed"], other["explained"]), (2, 0))

    def test_words_given_no_box_are_counted_not_read_as_agreement(self):
        summ = self.summ()
        summ[0]["placed"] = "93"
        self.assertEqual(PM.tally([], summ, [])["unplaced"], 7)

    def test_the_report_reads_the_tsv_files_and_names_the_causes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            PM.write_run(out / "yaqub", [{"book": "yaqub", "page": 1, "words": 100, "placed": 100, "groups": 1, "notes": 1,
                                            "plain": 1, "boxed": 0, "purple": 0, "differing": 2, "cost": 1.0, "flag": ""}],
                         [{"book": "yaqub", "page": 1, "class": "agree", "note_kind": "plain", "engine": "1:1:1=text", "line": 1,
                           "slots": "1:1:1", "colour": "black", "note": 0, "near_only": False, "flag": ""},
                          {"book": "yaqub", "page": 1, "class": "engine differs, no note", "engine": "1:1:5=rule:naql", "line": "",
                           "slots": "1:1:5", "colour": "", "note": "", "note_kind": "", "near_only": False, "flag": ""}],
                         [{"book": "yaqub", "page": 2, "reason": "no view"}])
            text = PM.report(out, ["yaqub"])
        self.assertIn("Pages read 1, skipped 1", text)
        self.assertIn("rule:naql: 1", text)
        self.assertIn("1 / 2 = 0.500", text)


class RunsAndTables(unittest.TestCase):
    def test_a_book_with_no_margin_rawi_is_refused(self):
        with self.assertRaises(PC.Missing):
            PM.check_pages("qalun", [3])

    def test_a_page_with_no_view_is_skipped_and_counted(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            run = PM.check_pages("yaqub", [3], out=Path(d), views=Path(d) / "none", quiet=True)
        self.assertEqual([s["page"] for s in run["skipped"]], [3])
        self.assertEqual(run["summary"], [])


class BooksTable(unittest.TestCase):
    def test_the_margin_books_name_their_two_ruwat(self):
        got = PM.margin_books()
        self.assertEqual(got["ibn_kathir"], ("bazzi", "qunbul"))
        self.assertEqual(got["yaqub"], ("ruways", "rawh"))
        self.assertEqual(sorted(got), ["abu_amr", "abu_jafar", "hamzah", "ibn_amir", "ibn_kathir", "kisai", "kisai_2", "yaqub"])
        self.assertNotIn("asim", got)        # Shuʿbah stands in colour in Ḥafṣ's own print


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec("pymupdf") is not None and (ROOT / "books" / "__09.00000-Yaqub-ED-6.pdf").exists()
                     and (ROOT / "build/page/madinah15/rawh_p003.json").exists(), "the print and the views are local inputs")
class YaqubPageThree(unittest.TestCase):
    """Rawḥ's p3: four notes (ءأنذرتهم, قيل twice, السفهاء ألا), each under a line in the text; the two ruwāt differ at all four."""

    def test_the_four_notes_agree_with_the_engine(self):
        books = PC.load_map()["books"]
        mv, gv = PC.load_view("ruways", 3), PC.load_view("rawh", 3)
        res = PM.read_margin_page(PC.render_page("yaqub", 3, books), mv, gv)
        recs = PM.verdicts(res)
        self.assertEqual(classes(recs), ["agree"] * 4, recs)
        self.assertEqual(res["flag"], "")


if __name__ == "__main__":
    unittest.main()
