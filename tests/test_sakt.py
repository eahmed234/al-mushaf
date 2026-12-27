"""The sakt: on Abū Jaʿfar's openings, Khalaf's before a hamzah, and the hamzah it cuts."""
import unittest

from mushaf_core.text import clusters
from mushaf_model.api import Mushaf

from .shared import ABU_JAFAR, chosen, joined_word, mushaf, rule, stopped, value_at, values, word, word_of


M = Mushaf()
OPENINGS = ["2:1:1", "3:1:1", "7:1:1", "10:1:1", "11:1:1", "12:1:1", "13:1:1", "14:1:1", "15:1:1", "19:1:1", "20:1:1", "26:1:1",
            "27:1:1", "28:1:1", "29:1:1", "30:1:1", "31:1:1", "32:1:1", "36:1:1", "38:1:1", "40:1:1", "41:1:1", "42:1:1", "42:2:1",
            "43:1:1", "44:1:1", "45:1:1", "46:1:1", "50:1:1", "68:1:1"]
PAUSE = set("\u06d6\u06d7\u06d8\u06d9\u06da\u06db\u06de\u06e9")  # not U+06DC, the sign of sakt


def _core(cl):
    """A cluster without its pause signs."""
    return "".join(c for c in cl if c not in PAUSE)


SIN, MADDAH = "ۜ", "ٓ"


class Sakt(unittest.TestCase):
    """Abū Jaʿfar's sakt on the openings (idah 188; budur 16, 114, 197 …): every opening, a single letter too, the small sīn on
    every letter, the last included, after its maddah and before a pause sign."""
    @staticmethod
    def found(m, suras=range(1, 115)):
        """Every word of these sūrahs with the sakt of the openings, as Ibn Wardān reads them."""
        return {w.slot for s in suras for w in m.read("ibn_wardan", str(s)) if "sakt_huruf" in chosen(w)}

    def test_detector_finds_the_thirty(self):
        self.assertEqual(self.found(M), set(OPENINGS))

    def test_detector_broken_input(self):
        """Planted: a muṣḥaf whose 2:2 begins with 2:1's letters; an opening more is found."""
        import json
        import tempfile
        from pathlib import Path

        from mushaf_core.paths import SPINE
        rows = [json.loads(x) for x in SPINE.read_text(encoding="utf-8").splitlines()]
        at = {r["id"]: r for r in rows}
        at["2:2:1"]["clusters"] = at["2:1:1"]["clusters"]
        with tempfile.TemporaryDirectory() as d:
            spine = Path(d) / "hafs.jsonl"
            spine.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            self.assertEqual(self.found(Mushaf(spine=spine), [2]), {"2:1:1", "2:2:1"})

    def test_every_letter_the_last_too(self):
        for s in OPENINGS:
            for rawi in ("ibn_wardan", "ibn_jammaz"):
                w = joined_word(rawi, s)
                letters = [c for c in clusters(w.text) if _core(c)]
                self.assertTrue(all(SIN in c for c in letters), (rawi, s, w.text))
                self.assertEqual(chosen(w).get("sakt_huruf"), "sakt")

    def test_sin_over_the_maddah_before_the_pause(self):
        self.assertEqual(joined_word("ibn_wardan", "2:1:1").text, "ا" + SIN + "ل" + MADDAH + SIN + "م" + MADDAH + SIN)
        self.assertEqual(joined_word("ibn_wardan", "10:1:1").text, "اۜلٓۜرۜۚ")          # the sīn before the pause sign
        w = next(w for w in M.read("ibn_wardan", "3:1-2") if w.slot == "3:2:1")
        self.assertEqual(w.text[:2], "\u0623\u064e")                            # الم الله: the hamzah cut (budur 58)

    def test_others_unchanged(self):
        for rawi in ("hafs", "warsh", "susi", "ruways"):
            for s in ("10:1:1", "19:1:1", "26:1:1", "36:1:1"):
                self.assertNotIn(SIN, joined_word(rawi, s).text, (rawi, s))
        self.assertIn("ٜ", joined_word("warsh", "10:1:1").text)                    # imala_fawatih_ra: Warsh's taqlīl
        self.assertEqual(chosen(joined_word("hafs", "26:1:1")).get("idgham_saghir_word"), "idgham")
        self.assertEqual(chosen(joined_word("ibn_wardan", "26:1:1")).get("idgham_saghir_word"), "izhar")


class ShayWithPrefix(unittest.TestCase):
    """شيء after a one-letter prefix (بِشَيۡءٍ، لَشَيۡءٌ، وَشَيۡءٍ): Khalaf's sakt on the word شيء in every case (wafi 105-106; budur 38);
    the print marks it (p24, 2:155)."""
    PREFIXED = ("2:155:2", "11:72:11", "16:40:3", "34:16:13", "38:6:11", "40:20:10")

    def test_khalaf_sakt(self):
        for slot in self.PREFIXED + ("2:20:24",):
            self.assertEqual(rule(word("khalaf_an_hamzah", slot), "sakt_al").chosen, "sakt", slot)
            self.assertEqual(sorted(values(word("khallad", slot), "sakt_al")), ["none", "sakt"], slot)
            self.assertEqual(rule(word("hafs", slot), "sakt_al").chosen, "none", slot)
            self.assertEqual(rule(word("khallad", slot), "sakt_al").chosen, "none", slot)   # his first (2026-12-26)

    def test_same_shape_left_alone(self):
        # a prefix before a shīn with no sākin yāʾ and hamzah after it
        for slot in ("16:7:9", "2:249:25", "27:7:13"):                # بِشِقِّ, فَشَرِبُواْ, بِشِهَابٖ
            self.assertIsNone(rule(word("khalaf_an_hamzah", slot), "sakt_al"), slot)


class SeparateWord(unittest.TestCase):
    """Khalaf's sakt on the sākin that ends a word before a hamzah opening the next (wafi 105-106): the sākin Warsh's naql goes to
    (budur 19: the last of its word, no letter of madd, the hamzah first in the next), a letter written and not read
    after it or none."""
    # the wāw before a silent alif (budur 19, 22), a fatḥ tanwīn on its alif (budur 45) or on ى, the mīm of an opening (budur 244)
    UNREAD_AFTER = ("2:14:8", "2:185:20", "34:24:13", "29:1:1")

    @staticmethod
    def without(ws):
        """The words whose last sākin the naql has a place for in the next word and the sakt has none."""
        return [a.slot for a, b in zip(ws, ws[1:]) if rule(b, "naql_word") and not rule(a, "sakt_mafsul")]

    def test_khalaf_sakt(self):
        for slot in self.UNREAD_AFTER + ("2:104:11",):
            w = joined_word("khalaf_an_hamzah", slot)
            self.assertEqual(rule(w, "sakt_mafsul").chosen, "sakt", slot)
            self.assertEqual(sorted(values(w, "sakt_mafsul")), ["none", "sakt"], slot)          # his khilāf, wafi 106
            for rawi in ("khallad", "warsh", "hafs"):
                self.assertEqual(rule(joined_word(rawi, slot), "sakt_mafsul").chosen, "none", (rawi, slot))   # wafi 106

    def test_everywhere_the_naql_has_its_place(self):
        suras = [M.read("khalaf_an_hamzah", str(s)) for s in range(1, 115)]
        self.assertEqual([slot for ws in suras for slot in self.without(ws)], [])
        self.assertGreater(sum(rule(w, "sakt_mafsul") is not None for ws in suras for w in ws), 3000)

    def test_detector_broken_input(self):
        ws = M.read("khalaf_an_hamzah", "2:14")
        at = next(i for i, w in enumerate(ws) if w.slot == "2:14:8")
        plain = next(w for w in ws if w.slot == "2:14:3")                                       # a word with no sakt in its place
        self.assertEqual(self.without(ws[:at] + [plain] + ws[at + 1:]), ["2:14:3"])

    def test_a_madd_letter_has_none(self):
        for slot in ("2:14:11", "2:4:4"):                                                       # budur 19: the madd, no naql
            self.assertIsNone(rule(joined_word("khalaf_an_hamzah", slot), "sakt_mafsul"), slot)


class AykaWithArticle(unittest.TestCase):
    """لۡـَٔيۡكَةِ (26:176, 38:13), read with the article by the Kūfiyyūn and Abū ʿAmr (wafi 332; budur 232-233), "Ḥamzah on his aṣl
    in waṣl and waqf": the article's sakt in waṣl, and at a stop the taḥqīq beside the naql; the print marks the sakt (p374,
    p453)."""

    def test_sakt_in_wasl(self):
        for slot in ("26:176:3", "38:13:5"):
            self.assertEqual(rule(word("khalaf_an_hamzah", slot), "sakt_al").chosen, "sakt", slot)
            self.assertEqual(sorted(values(word("khallad", slot), "sakt_al")), ["none", "sakt"], slot)
            self.assertIsNone(rule(word("warsh", slot), "sakt_al"), slot)    # ليكة (wafi 332)

    def test_stop_hamzah_after_the_article(self):
        """The lām is the article's, a zāʾid letter that makes the hamzah medial: the taḥqīq beside the naql."""
        ways = mushaf().choices("khalaf_an_hamzah", "26:176:3", stop=True)["waqf"]
        self.assertEqual(list(ways), ["tahqiq", "naql"])

    def test_same_shape_left_alone(self):
        # a word-initial sākin lām with no hamzah after it (the lām of the imperative after ثُمَّ)
        for slot in ("22:15:16", "22:29:2"):
            w = word("khalaf_an_hamzah", slot)
            self.assertFalse([r for r in w.rules if r.cat in ("sakt_al", "naql")], slot)
            self.assertNotIn("waqf", mushaf().choices("khalaf_an_hamzah", slot, stop=True), slot)
            self.assertEqual(stopped("khalaf_an_hamzah", slot).text, stopped("hafs", slot).text, slot)


class AbuJafarHamzahAfterSakt(unittest.TestCase):
    """Abū Jaʿfar's sakt on the letters of 3:1 cuts the hamzat al-waṣl of 3:2:1 (idah 188): read with 3:1 before it, the word
    opens with a hamzah and fatḥah. Read alone (3:2) nothing comes before it and the waṣl sign stays."""

    def test_the_hamzah_is_cut(self):
        from .shared import mushaf as m
        for r in ABU_JAFAR:
            ws = {w.slot: w for w in m().read(r, "3:1-2")}
            self.assertEqual(value_at(r, "3:1:1", "sakt_huruf"), "sakt", r)
            self.assertEqual(ws["3:2:1"].text[:2], "\u0623\u064e", r)

    def test_broken_input(self):
        from .shared import mushaf as m
        # no sakt (Ḥafṣ): the hamzat al-waṣl stays
        hafs = {w.slot: w for w in m().read("hafs", "3:1-2")}
        self.assertEqual(hafs["3:2:1"].text[0], "\u0671")
        # a next word with no hamzat al-waṣl (2:2:1) is not touched by the sakt
        aj = {w.slot: w for w in m().read("ibn_wardan", "2:1-2")}
        self.assertEqual(aj["2:2:1"].text, word_of("hafs", "2:2:1").text)


if __name__ == "__main__":
    unittest.main()
