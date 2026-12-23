"""HarfBuzz's own shaping of the pages' texts (render/shapes.py). What shapes needs the render extras (uharfbuzz,
pymupdf; pyproject.toml) and skips without them."""
import importlib.util
import unittest

from render import shapes as S

from .needs import sources

venv = unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("pymupdf", "uharfbuzz")),
                           "needs the render extras (pymupdf, uharfbuzz): .venv/bin/pip install -e \".[render]\"")


class FontText(unittest.TestCase):
    """What the font is given: the eased yāʾ seat bare with a low dot (web/src/shape.ts `easedYa`), one code point to
    one."""

    def test_eased_ya(self):
        self.assertEqual(S.font_text("\u0623\u064e\u064a\u06ec\u0646"), "\u0623\u064e\u0649\u065c\u0646")
        self.assertNotEqual("\u064a\u06ec".translate(S.FONT_MAP),
                            S.font_text("\u064a\u06ec"))   # the map alone misses it

    def test_other_seats_and_a_plain_ya_stay(self):
        for w in ("\u0627\u06ec", "\u0648\u06ec", "\u0640\u0650\u06ec", "\u064a\u0627\u06ec"):
            self.assertEqual(S.font_text(w), w)


class Texts(unittest.TestCase):
    """Every run a view draws, once, with a place: words (Ḥafṣ's where the rāwī has no text), āyah ends, ḥizb signs,
    basmalahs."""

    def test_texts(self):
        view = {"rawi": "warsh", "page": 106, "lines": [
            {"type": "surah_header"}, {"type": "basmalah", "text": "a b"},
            {"type": "text", "items": [
                {"t": "hizb", "slot": "1:1:1", "text": "h"}, {"t": "word", "slot": "1:1:1", "text": "ab"},
                {"t": "word", "slot": "1:1:2", "text": "ab"},
                {"t": "word", "slot": "1:1:3", "text": "cd", "pause": {"mark": "P", "at": 2}, "sajdah": 2},
                {"t": "word", "slot": "1:1:4", "text": None, "hafs": "ef"}, {"t": "empty", "slot": "1:1:5"},
                {"t": "ayah", "slot": "1:1:5", "n": 1, "text": "1"}]}]}
        at = "warsh p106"
        self.assertEqual(S.texts(view), {
            "a": f"{at} basmalah", "b": f"{at} basmalah", "h": f"{at} 1:1:1", "ab": f"{at} 1:1:1",
            "cdP" + S.SAJDAH_SIGN: f"{at} 1:1:3", "ef": f"{at} 1:1:4", "1": f"{at} 1:1:5"})


@sources
@venv
class Shaping(unittest.TestCase):
    def test_kashida_alif(self):
        """A tatweel directly under a dagger alif is a stretched joint, as web/src/shape.ts `withKashidaAlif`: the base
        letter's long form (123 units wider), the dagger alif on it; a tatweel with a vowel or a hamzah before the
        dagger alif is not."""
        import uharfbuzz as hb
        font = hb.Font(hb.Face(hb.Blob(S.FONT.read_bytes())))

        def raw(text):
            buf = hb.Buffer()
            buf.add_str(text)
            buf.guess_segment_properties()
            buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
            hb.shape(font, buf, {})
            return [{"g": i.codepoint, "cl": i.cluster, "ax": p.x_advance, "dx": p.x_offset, "dy": p.y_offset}
                    for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

        ya = font.get_nominal_glyph(0x06E7)
        word = "\u0647\u064e\u0640\u0670\u0645"   # a hāʾ with a fatḥah, the tatweel, the dagger alif, a mīm
        got, plain = S.kashida_alif(raw, ya, word), raw(word)
        self.assertEqual(len(got), len(plain))
        # the same word shaped by the font alone is the short join (the broken input)
        self.assertEqual((sum(g["ax"] for g in plain), sum(g["ax"] for g in got)), (1136, 1136 + 123))
        (fatha, mark), (fatha0, mark0) = ([next(g for g in gs if g["cl"] == k) for k in (1, 2)] for gs in (got, plain))
        self.assertEqual(mark["g"], mark0["g"])
        # the dagger alif keeps its place beside the fatḥah it stood with
        self.assertEqual(mark["dx"] - fatha["dx"], mark0["dx"] - fatha0["dx"])
        for w in ("\u0647\u064e\u0640\u064e\u0654\u0670\u0645", "\u0647\u064e\u0670\u0645",
                  "\u0647\u064e\u0640\u06e7\u0645"):
            self.assertEqual(S.kashida_alif(raw, ya, w), raw(w), w)

    def test_the_file(self):
        """Each text once, shaped as the font takes it: the word above in its long form, an eased yāʾ, a word with
        neither."""
        word, eased = "\u0647\u064e\u0640\u0670\u0645", "\u064a\u06ec\u0646"
        d = S.shaped({word: "x", eased: "y", "\u0628": "z"})
        self.assertEqual({w["text"]: w["at"] for w in d["words"]}, {word: "x", eased: "y", "\u0628": "z"})
        self.assertEqual(next(w["advance"] for w in d["words"] if w["text"] == word), 1136 + 123)
        for w in d["words"]:
            self.assertTrue(all(0 <= g["cl"] < len(w["text"]) and g["g"] for g in w["glyphs"]), w["text"])
            self.assertEqual(w["advance"], sum(g["ax"] for g in w["glyphs"]))


if __name__ == "__main__":
    unittest.main()
