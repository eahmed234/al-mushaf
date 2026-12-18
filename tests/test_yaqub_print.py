"""Faults the printed Yaʿqūb muṣḥaf showed, fixed from the pages (no Arabic is typed here: the words come from the spine
and the engine).

1. أهله (idah 77, 79): the three read kasr only in أهله before امكثوا (20:10, 28:29, farsh), the other places as Ḥafṣ;
   بيده's places are four (idah 76); 90:7's يره has ḍamm and ṣilah for all seven (wafi 71).
2. Ruways' idghām kabīr (idah 62-67): the khulf at 2:20, 2:79, 2:176 only, iẓhār at the other الكتاب بالحق (idah 64-65);
   إنك كنت 12:29 is al-Sūsī's alone (budur 26, 162; idah 63 names Ṭāhā's); تتمارى 53:55 (Yaʿqūb) and تتفكروا 34:46
   (Ruways) merge the first tāʾ in waṣl, both read starting on the word (idah 66-67, budur 262, 308).
3. Yaʿqūb's yāʾāt zawāʾid: the yāʾ dropped in waṣl before a sākin is kept at a stop (idah 155-156), 2:269's with the
   kasrah of the tāʾ (idah 155, budur 55), 22:54 and 50:41 over al-Wāfī's rows (decisions.md, 2026-12-17); the āyah-end yāʾāt
   (idah 176-178); يا عباد فاتقون 39:16 (idah 178, 184).
"""
import unittest

from tests.test_listed_entries import rule, word

YAQUB = ("ruways", "rawh")
SIX = ("ibn_wardan", "ibn_jammaz", "ruways", "rawh", "ishaq", "idris")


def value(rawi, slot, cat):
    r = rule(word(rawi, slot), cat)
    return r.chosen if r is not None else None


def alone(rawi: str, slots: list, stops: set):
    """The words at `slots` as one passage (stops: indices), strata a-e with the rāwī's first values: their texts."""
    from mushaf_model.rules import RULES, Passage, run
    from mushaf_model.statements import Params
    from mushaf_model.write import write
    from tests.test_model_waqf import _rawi_word
    ws = [_rawi_word(rawi, s) for s in slots]
    run(Passage(ws, stops), Params(rawi, slots, {}, words=ws), [r for r in RULES if r.stratum != "f"])
    return [write(w) for w in ws]


class Ahlihi(unittest.TestCase):
    PLACES = ("2:126:10", "2:196:63", "2:217:20", "4:35:8", "4:92:19", "4:92:44", "7:83:2", "19:55:3", "21:76:9",
              "21:84:9", "26:170:2", "27:49:5", "27:49:12", "27:57:2", "29:32:11", "37:76:2", "37:134:3", "38:43:3",
              "51:26:3", "75:33:4", "84:9:3", "84:13:4", "27:7:4", "28:29:6")

    def test_the_six_read_hafs_vowel_and_silah(self):
        for s in self.PLACES:
            for r in SIX:
                self.assertNotEqual(value(r, s, "silah_ha_listed"), "kasr_ha", (r, s))
                self.assertEqual(value(r, s, "silah_ha_listed"), value("hafs", s, "silah_ha_listed"), (r, s))

    def test_hamzah_before_umkuthu_unchanged(self):
        """Ḥamzah's ḍamm (wafi; idah 77 n. 1) is his farsh text; the three read Ḥafṣ's kasr."""
        for s in ("20:10:5", "28:29:13"):
            self.assertNotEqual(word("khallad", s).text, word("hafs", s).text, s)
            for r in SIX:
                self.assertEqual(word(r, s).text, word("hafs", s).text, (r, s))

    def test_yarahu_of_al_balad(self):
        """wafi 71: Hishām's sukūn is in al-Zalzalah only; 90:7 has the ṣilah for all."""
        self.assertEqual(value("hisham", "90:7:4", "silah_ha_listed"), "silah")
        self.assertEqual(value("hisham", "99:7:6", "silah_ha_listed"), "sukun")


class RuwaysKabir(unittest.TestCase):
    def test_khulf_places(self):
        for s in ("2:79:4", "2:176:5"):
            self.assertEqual(list(rule(word("ruways", s), "idgham_kabir").wujuh), ["idgham", "izhar"], s)

    def test_no_merge(self):
        for s in ("2:213:12", "3:3:3", "4:105:4", "5:48:3", "39:2:4", "42:17:4", "12:29:7"):
            self.assertEqual(value("ruways", s, "idgham_kabir"), "izhar", s)
            self.assertEqual(word("ruways", s).text, word("hafs", s).text, s)
        self.assertEqual(value("susi", "12:29:7", "idgham_kabir"), "idgham")

    def test_taa_taa_in_wasl(self):
        for s, ruwat in (("53:55:4", YAQUB), ("34:46:11", ("ruways",))):
            for r in ("hafs", "susi", "rawh", "ruways", "ibn_wardan"):
                want = "idgham" if r in ruwat else "izhar"
                self.assertEqual(value(r, s, "idgham_kabir_word"), want, (r, s))
            self.assertNotEqual(word(ruwat[0], s).text, word("hafs", s).text, s)
        self.assertEqual(word("rawh", "34:46:11").text, word("hafs", "34:46:11").text)

    def test_taa_taa_starting_on_the_word(self):
        """After a stop on the word before, both tāʾs are read (idah 66-67): the word as in waṣl without the merge."""
        for s in ("53:55:4", "34:46:11"):
            su, ay, n = s.split(":")
            ws = [f"{su}:{ay}:{int(n) - 1}", s, f"{su}:{ay}:{int(n) + 1}"][:2 if s == "53:55:4" else 3]
            last = {len(ws) - 1}
            joined = alone("ruways", ws, last)[1]
            started = alone("ruways", ws, {0} | last)[1]
            self.assertNotEqual(joined, started, s)
            self.assertEqual(started, alone("hafs", ws, {0} | last)[1], s)


class YaqubZawaid(unittest.TestCase):
    AT_STOP = ("4:146:14", "6:57:18", "10:103:9", "20:12:7", "27:18:5", "28:30:6", "30:53:3", "37:163:4", "54:5:4",
               "55:24:2", "79:16:4", "81:16:1", "5:3:39", "36:23:6",
               # idah 156 over the farsh rows of wafi 301 and 363, which gave the six the seven's dropping
               # (decisions.md, 2026-12-17: for the three, the Durrah with al-Īḍāḥ is final)
               "22:54:16", "50:41:3")

    def test_kept_at_a_stop_only(self):
        for s in self.AT_STOP:
            for r in YAQUB:
                self.assertEqual(value(r, s, "ya_zaida_listed"), "kept_waqf", (r, s))
                self.assertEqual(word(r, s).text.count("ۦ"), word("hafs", s).text.count("ۦ"), (r, s))
                self.assertEqual(alone(r, [s], {0})[0].count("ۦ"), 1, (r, s))
            self.assertEqual(alone("hafs", [s], {0})[0].count("ۦ"), 0, s)

    def test_yuti_of_al_baqarah(self):
        """2:269 (idah 155, budur 55): Yaʿqūb reads the tāʾ with kasrah in waṣl and keeps the yāʾ at a stop; the rest
        read Ḥafṣ's fatḥah, with no yāʾ at a stop."""
        s = "2:269:6"
        hafs = word("hafs", s).text
        self.assertEqual(hafs.count("َ"), 1)
        for r in YAQUB:
            self.assertEqual(word(r, s).text, hafs.replace("َ", "ِ"), r)
            self.assertEqual(value(r, s, "ya_zaida_listed"), "kept_waqf", r)
            self.assertEqual(alone(r, [s], {0})[0].count("ۦ"), 1, r)
        for r in ("hafs", "duri_abuamr", "ibn_wardan", "ishaq"):
            self.assertNotIn("ِ", word(r, s).text, r)
            self.assertEqual(alone(r, [s], {0})[0].count("ۦ"), 0, r)

    def test_ayah_ends(self):
        for s in ("10:71:33", "12:94:12", "23:98:5", "26:81:4", "39:16:16"):
            for r in YAQUB:
                self.assertEqual(value(r, s, "ya_zaida_listed"), "kept_both", (r, s))

    def test_ya_ibadi_of_al_zumar(self):
        """idah 184: Ruways keeps the yāʾ of يا عباد in both states, Rawḥ drops it."""
        self.assertEqual(value("ruways", "39:16:15", "ya_zaida_listed"), "kept_both")
        self.assertEqual(value("rawh", "39:16:15", "ya_zaida_listed"), "dropped")

    def test_not_the_word_before(self):
        for r in YAQUB:
            self.assertIsNone(rule(word(r, "13:30:27"), "ya_zaida_listed"), r)
            self.assertEqual(value(r, "13:30:28", "ya_zaida_listed"), "kept_both", r)


if __name__ == "__main__":
    unittest.main()
