"""The new model's segments, decoder and ḍabṭ writer (mushaf_model/, docs/usul-model.md §5.1, §5.6).

The full round trip (the spine and all twenty ruwāt over 114 sūrahs) is `python3 tools/model_roundtrip.py`; here the
whole spine, a sample of readings, and state changes whose text the writer gives. No Arabic is typed here: every
word comes from the spine or from `Mushaf.read`.
"""
import unittest
from functools import lru_cache

from mushaf_core.paths import SPINE
from mushaf_model import write as W
from mushaf_model.decode import INVENTORY, Undecodable, Unknown, decode, split
from mushaf_model.segments import Seg, Word, check, check_word
from mushaf_model.write import write

spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")


def _words():
    from mushaf_core.spine import words
    return words()


@lru_cache(maxsize=None)
def _mushaf():
    from mushaf_model.api import Mushaf
    return Mushaf()


def _read(rawi: str, slot: str) -> str:
    """The model's text at a slot, read joined to what follows (as inside a whole-sūrah reading)."""
    s, a, _ = slot.split(":")
    return {w.slot: w.text for w in _mushaf().read(rawi, f"{s}:{a}", stop=False)}[slot]


@spine
class RoundTrip(unittest.TestCase):
    def test_every_spine_word(self):
        ordered, alts, bad = [], [], []
        for k, w in _words().items():
            segs = decode(w)
            if write(segs) != w:
                bad.append(k)
            ordered += [k for s in segs if s.order]
            alts += [(k, a) for s in segs for a in s.alt]
        self.assertEqual(bad, [])
        # the writer's mark order is the spine's own: no spine cluster needs a kept order
        self.assertEqual(ordered, [])
        # one glyph variant in the whole spine: the imālah of 11:41 drawn as the lozenge
        self.assertEqual(alts, [("11:41:6", "imala_lozenge")])

    def test_sample_of_readings(self):
        """Sūrah 1 and 2:1-40 for ruwāt whose readings touch the most marks (ṣilah, imālah, tas-hīl, naql, sakt)."""
        for rawi in ("qalun", "warsh", "bazzi", "duri_abuamr", "hisham", "khalaf_an_hamzah", "abul_harith", "ibn_jammaz"):
            for ref in ("1", "2:1-40"):
                for w in _mushaf().read(rawi, ref):
                    if w.text:
                        self.assertEqual(write(decode(w.text)), w.text, (rawi, w.slot))

    def test_an_order_the_writer_does_not_use_is_kept(self):
        """A word whose small sīn (U+06DC) is typed before the ṣād's kasrah, not after it as the writer draws it: the
        order comes back."""
        w = _read("qunbul", "1:6:2")
        typed = w.replace("\u0650\u06dc", "\u06dc\u0650")
        self.assertNotEqual(typed, w)
        segs = decode(typed)
        self.assertTrue(any(s.order for s in segs))
        self.assertEqual(write(segs), typed)
        # the same segments in the writer's order are a different text with the same marks
        plain = write([s.but(order=None) for s in segs])
        self.assertEqual(plain, w)
        self.assertEqual(sorted(plain), sorted(typed))


@spine
class StateChanges(unittest.TestCase):
    """A segment holds state, not its source text: change one field and the writer draws what the old engine
    writes for that state."""

    def test_by_hand(self):
        """بِمَآ 2:4:3 built field by field (its letters taken from the spine word), then al-Bazzī's qaṣr of the
        munfaṣil: the madd sign off."""
        w = _words()["2:4:3"]
        b, m, alif = w[0], w[2], w[4]
        segs = [Seg(rasm=b, vowel="i"), Seg(rasm=m, vowel="a"), Seg(rasm=alif, madd=True)]
        self.assertEqual(decode(w), segs)
        self.assertEqual(write(segs), w)
        segs[2] = segs[2].but(madd=False)
        self.assertEqual(write(segs), _read("bazzi", "2:4:3"))

    def _change(self, rawi, slot, i, before, **change):
        hafs = _words()[slot]
        segs = decode(hafs)
        for k, v in before.items():
            self.assertEqual(getattr(segs[i], k), v, (slot, i, k))
        segs[i] = segs[i].but(**change)
        out = write(segs)
        self.assertNotEqual(out, hafs)
        self.assertEqual(out, _read(rawi, slot), (rawi, slot, change))

    def test_imala_takes_the_fatha_place(self):
        self._change("abul_harith", "2:16:5", 4, {"vowel": "a", "imala": False}, imala=True)

    def test_tashil_drops_the_head_and_the_vowel(self):
        self._change("qalun", "2:133:4", 0, {"hamzah": "below", "vowel": "i"}, tashil=True)

    def test_sakt_on_a_letter_name(self):
        """the small sīn on a ṣād with a madd sign is sakt, not the sīn reading"""
        self._change("ibn_jammaz", "38:1:1", 0, {"madd": True, "sakt": False}, sakt=True)
        self.assertTrue(decode(_read("ibn_jammaz", "38:1:1"))[0].sakt)

    def test_sin_reading_off(self):
        self._change("abul_harith", "2:245:14", 3, {"sin": True}, sin=False)

    def test_tanwin_of_iqlab(self):
        self._change("hisham", "29:25:8", 3, {"vowel": "a", "tanwin": None}, tanwin="iqlab")

    def test_oblong_zero_off(self):
        self._change("hisham", "18:38:1", 4, {"silent": "wasl"}, silent=None)

    def test_hamzah_off_its_seat(self):
        self._change("abul_harith", "90:20:3", 1, {"hamzah": "above"}, hamzah=None)

    def test_silah_letter_added(self):
        hafs = _words()["39:7:13"]
        segs = decode(hafs)
        out = write(segs + [Seg(small="waw")])
        self.assertEqual(out, _read("abul_harith", "39:7:13"))


class Inventory(unittest.TestCase):
    def test_every_code_point_has_a_field_and_a_glyph(self):
        """The decoder's inventory is exactly the code points the writer can draw."""
        drawn = {W.SHADDA, W.SUKUN, W.MADD, W.HAMZA_ABOVE, W.HAMZA_BELOW, W.IMALA, W.IMALA_LOZENGE, W.DOT, W.SMALL_SIN,
                 W.SAJDAH_LINE, W.SAJDAH, W.TATWEEL, W.WASL, W.IQLAB_HIGH, W.IQLAB_LOW}
        for table in (W.VOWEL, W.CLOSED, W.OPEN, W.SILENT, W.PAUSE, W.SMALL):
            drawn |= set(table.values())
        drawn |= {b for b, m in W.HAMZAH_BASE.values()}
        from mushaf_model.segments import LETTERS
        drawn |= LETTERS
        self.assertEqual(set(INVENTORY), drawn)

    @spine
    def test_spine_uses_only_the_inventory(self):
        used = {c for w in _words().values() for c in w}
        self.assertLessEqual(used, set(INVENTORY))

    def test_unknown_code_point(self):
        """A broken input: KFGQPC's other open tanwīn (U+08F0), which none of the texts use, and a Latin letter."""
        for bad in ("بࣰ", "بَx"):
            with self.assertRaises(Unknown):
                decode(bad)

    def test_mark_with_no_letter(self):
        with self.assertRaises(Undecodable):
            decode("َب")

    @spine
    def test_a_vowel_written_twice(self):
        """A broken input built from a spine word: a second vowel on one letter (as data/farsh_text once stored for
        73:20:8, kasrah and fatḥah on one letter)."""
        w = _words()["1:2:1"]
        cl = split(w)
        k = next(i for i, c in enumerate(cl) if W.VOWEL["a"] in c)
        broken = "".join(cl[:k]) + cl[k] + W.VOWEL["i"] + "".join(cl[k + 1:])
        with self.assertRaises(Undecodable):
            decode(broken)

    @spine
    def test_a_mark_the_writer_would_not_draw_there(self):
        """A broken input: a hamzah head (U+0654) on a letter that is not a seat."""
        w = _words()["1:1:1"]
        with self.assertRaises(Undecodable):
            decode(w[:1] + W.HAMZA_ABOVE + w[1:])

    def test_check_refuses_impossible_segments(self):
        for bad in (Seg(small="alif", rasm="ب"), Seg(vowel="a"), Seg(rasm="ب", tanwin="open"),
                    Seg(rasm="ب", hamzah="above"), Seg(rasm="ب", wasl=True)):
            with self.assertRaises(ValueError, msg=repr(bad)):
                check(bad)
        for bad in (Word([Seg(rasm="ب")], pause="x"), Word([Seg(rasm="ب"), Seg(rasm="ب")], pause_back=1),
                    Word([Seg(rasm="ب"), Seg(rasm="ب")], pause="sala", pause_back=0)):
            with self.assertRaises(ValueError, msg=repr(bad)):
                check_word(bad)
        with self.assertRaises(ValueError):
            write(Word([Seg(rasm="ب"), Seg(rasm="ب")], pause="sala", pause_back=2))

    @spine
    def test_pause_and_sajdah_are_the_boundary(self):
        """The pause sign and the sajdah sign are the word's, not a letter's: decoded off the end, written after the
        last segment, whatever segments a rule appends (a ṣilah letter goes before the sign)."""
        w = _words()["2:2:4"]   # ends in a pause sign
        segs = decode(w)
        self.assertIsNotNone(segs.pause)
        self.assertEqual(write(segs.but(segs[:-1] + [segs[-1]])), w)
        self.assertTrue(write(segs.but(list(segs) + [Seg(small="ya")])).endswith(W.SMALL["ya"] + W.PAUSE[segs.pause]))
        sj = next(w for w in _words().values() if w.endswith(W.SAJDAH))
        self.assertTrue(decode(sj).sajdah)
        self.assertEqual(write(decode(sj)), sj)

    def test_a_pause_sign_written_early_is_kept(self):
        """A pause sign before a mark (farsh texts write one before the tanwīn) comes back where it was; two are an error."""
        w = "ب" + W.VOWEL["a"] + "ب" + W.PAUSE["sala"] + W.OPEN["i"]
        self.assertEqual(decode(w).pause_back, 1)
        self.assertEqual(write(decode(w)), w)
        with self.assertRaises(Undecodable):
            decode(w + W.PAUSE["qala"])


def _unharmed(dec, text: str) -> bool:
    """Whether `dec(text)` gives the same word after an earlier result was changed in place, as the rules change a
    word (`ctx.word[k] = …`, a ṣilah letter appended, the pause sign set)."""
    first = dec(text)
    want = Word(first, first.pause, first.sajdah, first.pause_back, first.line, first.line_back)
    first[0] = first[0].but(vowel="u" if first[0].vowel != "u" else "a")
    first.append(Seg(small="ya"))
    first.pause = "qala"
    return dec(text) == want


class DecodeCache(unittest.TestCase):
    """decode keeps its work per text (decode._decoded); a word it hands out can be changed without changing the next."""

    TEXT = "ب" + W.VOWEL["a"] + "ب" + W.PAUSE["sala"]

    def test_a_changed_word_does_not_reach_the_cache(self):
        from mushaf_model import decode as D
        decode(self.TEXT)
        self.assertGreater(D._decoded.cache_info().currsize, 0)
        self.assertTrue(_unharmed(decode, self.TEXT))
        self.assertIsNot(decode(self.TEXT), decode(self.TEXT))

    def test_a_cache_that_hands_out_its_word_is_caught(self):
        """The broken input: a cache that keeps the Word itself."""
        kept = {}

        def shared(text):
            if text not in kept:
                kept[text] = decode(text)
            return kept[text]
        self.assertFalse(_unharmed(shared, self.TEXT))


if __name__ == "__main__":
    unittest.main()
