"""tools/print_colour.py: the printed muṣḥaf's coloured words against the engine's page view.

The first classes build a print page from rectangles (no book text, no PDF) and a view of made-up words, so they run
everywhere: the check must agree when the view marks what the page colours, and must name the word when a `hafs`
field is removed from the view (a coloured word the engine does not mark), added to a plain word (a marked word the
print does not colour), or when the engine's line breaks differ from the print's. `HishamIbrahim` reads the real print
and the real views and is skipped where they are absent (CI)."""
import copy
import unittest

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
        self.assertEqual(PC.max_pieces("وَلَّىٰهُمۡ"), 3)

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


def _have_print_and_views() -> bool:
    try:
        pdf = PC.BOOKS / PC.load_map()["books"]["ibn_amir"]["file"]
        import pymupdf  # noqa: F401
    except ImportError:
        return False
    return pdf.exists() and (PC.VIEWS / "hisham_p484.json").exists()


@unittest.skipUnless(_have_print_and_views(), "the printed muṣḥaf (books/), the page views (build/) or pymupdf are absent")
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
        for line in lines:
            self.assertIn("red", line)
            self.assertTrue(" print_only " in line or " match " in line, line)    # coloured; not 'both_plain'/'engine_only'


if __name__ == "__main__":
    unittest.main()
