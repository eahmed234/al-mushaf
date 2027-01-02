"""HarfBuzz's own shaping of the pages' texts (render/shapes.py). What shapes needs the render extras (uharfbuzz,
pymupdf; pyproject.toml) and skips without them."""
import importlib.util
import unittest
import unittest.mock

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


class LamHamzahAlif(unittest.TestCase):
    """A hamzah and its alif after a lām, written U+0623 U+0653, are shaped as the prints have them, each code point with its
    own (web/src/shape.ts `lamHamzahAlif`)."""

    def test_written(self):
        word = "\u0644\u0650\u0623\u0653\u062f"
        self.assertEqual(S.lam_hamzah_alif(word),
                         ("\u0644\u0650\u0640\u0654\u034f\u064e\u0627\u062f", [0, 1, 2, 2, 2, 3, 2, 4]))

    def test_others_stay(self):
        for w in ("\u0628\u0623\u0653", "\u0644\u0623\u064e", "\u0644\u0627\u0653"):   # (no lām; a vowel; no hamzah)
            self.assertEqual(S.lam_hamzah_alif(w), (w, [0, 1, 2]))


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

    def test_hamzah_join(self):
        """A hamzah on a tatweel stands clear above the join, as web/src/shape.ts `hamzahJoinAt` and `HAMZAH_JOIN`: with a sukūn
        between the two in the text, and after a long kāf."""
        def feet(text, **off):
            with unittest.mock.patch.dict(vars(S), off):
                w = S.shaped({text: "x"})["words"][0]
            return [g["dy"] for g in w["glyphs"] if g["g"] in hamzah], [g["cl"] for g in w["glyphs"]]
        import uharfbuzz as hb
        font = hb.Font(hb.Face(hb.Blob(S.FONT.read_bytes())))
        join = S.shaped({"\u0628\u064e\u0640\u0654": "x"})["words"][0]["glyphs"]
        hamzah = {font.get_nominal_glyph(0x0654), next(g["g"] for g in join if g["ax"] == 0 and g["cl"] == 2)}
        sukun = "\u062a\u064e\u0640\u06e1\u0654\u0630"   # a tāʾ with a fatḥah, the tatweel, the sukūn, the hamzah, a dhāl
        kaf = "\u0648\u064e\u0645\u0650\u064a\u0643\u064e\u0670\u0653\u0640\u0650\u0654\u064a\u0644\u064e"   # 2:98:8
        self.assertEqual(feet(sukun)[0], [142])
        self.assertEqual(feet(kaf)[0], [144])
        # after a dagger alif with no maddah: over the join, not on that alif, and no maddah drawn
        adam = "\u064a\u064e\u0670\u0640\u064e\u0654\u0627\u062f\u064e\u0645\u064f"   # 2:33:2 read with qaṣr
        self.assertEqual(feet(adam)[0], [166])
        self.assertGreater(feet(adam, hamzah_beside=lambda shape, text: shape(text))[0][0], 500)
        self.assertEqual(max(feet(adam)[1]), len(adam) - 1)
        self.assertNotIn(font.get_nominal_glyph(0x0653), [g["g"] for g in S.shaped({adam: "x"})["words"][0]["glyphs"]])
        self.assertEqual(feet(sukun)[1], sorted(feet(sukun)[1], reverse=True))
        # the font alone (the broken input): the hamzah on the line
        self.assertEqual(feet(sukun, hamzah_join=lambda shape, text: shape(text))[0], [0])
        self.assertLess(feet(kaf, hamzahs_up=lambda glyphs, hamzah, text: glyphs)[0][0], 88)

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
