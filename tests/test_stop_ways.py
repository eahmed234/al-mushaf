"""The ways a stop on a word may be read, held to the pages that count them, and the readings a stop had got wrong until
2026-12-25 (decisions.md). For every word of the muṣḥaf: engine/tests/stops.rs. No Arabic word is typed here: words come
from the spine by slot."""
import re
import unittest

from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import words as spine_words
from mushaf_core.text import IMALA, letters

from . import needs
from .shared import ABU_JAFAR, YAQUB, mushaf, planted, stopped

HAMZAH = ("khalaf_an_hamzah", "khallad")
ENDS3 = ("naql", "idgham", "naql_rawm", "idgham_rawm", "naql_ishmam", "idgham_ishmam")
CLUSTER = r"(\w[^\w]*)"   # a letter and its marks
DAMM, KASR = "\u064f", "\u0650"


def run(slot: str) -> str:
    """The āyah up to the word."""
    return f"{slot.rpartition(':')[0]}:1-{slot}"


def offered(rawi: str, slot: str, m=None) -> set[str]:
    """The names of the forms of a stop on the word; of one form, what it is called."""
    m = m or mushaf()
    return set(m.choices(rawi, run(slot), stop=True).get("waqf") or [stopped(rawi, slot, m).waqf])


def values(rawi: str, slot: str, key: str, m=None) -> list[str] | None:
    """The values of the key at a stop on the word, the default first."""
    found = (m or mushaf()).choices(rawi, run(slot), stop=True)
    return next((list(v) for k, v in found.items() if k.split("@")[0] == key), None)


def ends(rawi: str, slot: str, **choice: str) -> list[tuple] | None:
    w = mushaf().stop_ways(rawi, run(slot), choice)
    return w and [tuple(x) for x in w.ways]


@needs.sources
class CountedByThePages(unittest.TestCase):
    """The forms of a stop on a hamzah where a page of al-Budūr counts or names them."""
    BOTH = {   # Ḥamzah's two and Hishām, whose last hamzah it is
        "13:18:22": ENDS3,                                                           # 169: six
        "3:5:6": ENDS3,                                                              # 58: six
        "16:5:5": ("naql", "naql_rawm", "naql_ishmam"),                              # 176: three
        "10:4:8": ("ibdal", "tashil_rawm", "rasm", "rasm_rawm", "rasm_ishmam"),      # 142: five
        "6:34:21": ("ibdal", "tashil_rawm", "rasm", "rasm_rawm"),                    # 101: four
        "6:39:9": ("ibdal",),                                                        # 102: the kasrah is for the next word
    }
    HAMZAH_ALONE = {
        "2:14:16": ("tashil", "ibdal_ya", "hadhf"),                                  # 22: three
        "2:196:13": ("tashil", "hadhf"),                                             # 47
        "17:71:11": ("tashil", "hadhf"),                                             # 188
        "29:20:12": ("naql", "ibdal_alif"),                                          # 244
        "33:20:14": ("naql", "ibdal_alif"),                                          # 255
        "10:42:5": ("tashil", "tahqiq"),                                             # wafi 123; 70, 217
        "9:12:11": ("tashil",),                                                      # 134: one
        "10:51:7": ("tahqiq", "naql", "naql_qasr"),                                  # 146: with the first alif, fifteen
        "23:18:4": ("tashil_madd", "tashil_qasr"),                                   # 24: a hamzah inside the word
    }

    def test_as_counted(self):
        for ruwat, table in ((HAMZAH, self.HAMZAH_ALONE), ((*HAMZAH, "hisham"), self.BOTH)):
            for slot, want in table.items():
                for r in ruwat:
                    self.assertEqual(offered(r, slot), set(want), (r, slot))

    def test_the_hamzah_of_rauf_is_not_dropped(self):   # budur 42, 62: he reads no wāw after it
        for r in HAMZAH:
            for slot in ("2:143:44", "9:128:13"):
                self.assertEqual(offered(r, slot), {"tashil"}, (r, slot))

    def test_the_hamzah_of_rauf_with_a_waw_after_it_is_seen(self):   # Ḥafṣ's word given to Khallād: there it would be dropped
        def edit(farsh):
            short, full = farsh["2:143:44"]["groups"]
            short["readers"].remove("khallad")
            full["readers"].append("khallad")
        with planted({"farsh_text/002.yaml": edit}) as m:
            self.assertIn("hadhf", offered("khallad", "2:143:44", m))

    def test_the_second_hamzah_is_not_kept_after_a_naql(self):   # budur 41, 61, 282
        for r in HAMZAH:
            for slot in ("2:140:14", "3:15:2", "41:9:2"):
                self.assertFalse([x for x in offered(r, slot) if x.startswith("naql+tahqiq")], (r, slot))
                self.assertTrue([x for x in offered(r, slot) if x.startswith("naql+")], (r, slot))

    def test_a_tag_taken_away_is_seen(self):
        def edit(tags):
            tags["waqf_alif"] = ["33:20:14"]
        with planted({"statements/tags.yaml": edit}) as m:
            self.assertEqual(offered("khallad", "33:20:14", m), set(self.HAMZAH_ALONE["33:20:14"]))
            self.assertNotEqual(offered("khallad", "29:20:12", m), set(self.HAMZAH_ALONE["29:20:12"]))


@needs.sources
class TwoHamzahs(unittest.TestCase):
    """Two hamzahs that open a word are read at a stop on it as they are read joined (wafi 84-91; budur 133), but for Ḥamzah,
    whose stop eases the second, and Warsh at two words (wafi 85: test_hamz)."""
    LIKE = set("ءأؤإئ\u0654\u0655")

    @classmethod
    def words(cls) -> list[str]:
        def opens(text: str) -> bool:
            first, second = re.match(CLUSTER * 2, text).groups() if re.match(CLUSTER * 2, text) else ("", "")
            return "\u064e" in first and bool(cls.LIKE & set(first)) and bool(cls.LIKE & set(second))
        return [s for s, text in spine_words().items() if opens(text)]

    @staticmethod
    def opening(text: str) -> str:
        """The two hamzahs, and what stands between and on them."""
        n = next((i for i, c in enumerate(text) if c.isalpha() and c not in "ءأإؤئاىآـ"), len(text))
        return text[:n]

    def differ(self, rawi: str, slot: str, m=None) -> bool:
        m = m or mushaf()
        both = [next(w for w in m.read(rawi, run(slot), stop=s)[::-1] if w.slot == slot).text for s in (False, True)]
        return self.opening(both[0]) != self.opening(both[1])

    def test_a_stop_reads_them_as_joined(self):
        slots = self.words()
        self.assertGreater(len(slots), 60)
        for r in set(RUWAT) - set(HAMZAH):
            self.assertEqual([s for s in slots if self.differ(r, s)], [], r)
        self.assertTrue(self.differ("khallad", "2:6:6"))   # (a stop that eases the second is seen)

    def test_hisham_keeps_both_of_his(self):   # wafi 84, 89
        self.assertEqual(values("hisham", "2:6:6", "hamzatayn"), ["tashil_idkhal", "tahqiq_idkhal"])


@needs.sources
class ReadAtAStop(unittest.TestCase):
    """Words that are no stop of a hamzah."""

    def test_yaqubs_ha_has_its_dammah(self):   # idah 60; budur 43
        for slot in ("2:167:14", "14:44:4", "16:104:8", "24:25:2"):
            for r, vowel in [(r, DAMM) for r in YAQUB] + [("qalun", KASR), ("khallad", KASR)]:
                last_ha = stopped(r, slot).text.rpartition("ه")[2]
                self.assertTrue(last_ha.startswith(vowel), (r, slot))

    def test_susis_tara(self):   # budur 278, 314; wafi 155-156
        for slot in ("39:75:1", "57:12:2"):
            self.assertEqual(values("susi", slot, "imala_ya_ra"), ["imala"], slot)
            self.assertIn(IMALA, stopped("susi", slot).text, slot)

    def test_imalah_of_an_alif_that_only_a_stop_reads(self):
        for slot in ("17:1:11", "28:20:4", "36:20:3", "69:11:3"):   # budur 185, 240, 265, 328; wafi 140, 157
            for r in (*HAMZAH, "abul_harith", "duri_kisai", "ishaq", "idris"):
                self.assertIn(IMALA, stopped(r, slot).text, (r, slot))
            for r in ("qalun", "hafs", "duri_abuamr", "rawh"):
                self.assertNotIn(IMALA, stopped(r, slot).text, (r, slot))
            self.assertEqual(values("warsh", slot, "imala_ya"), ["fath", "taqlil"], slot)
        self.assertEqual(values("warsh", "30:39:4", "imala_ya"), ["fath"])                   # budur 250; wafi 148
        for r in ("duri_abuamr", "susi"):
            self.assertEqual(values(r, "23:44:4", "imala_ya_ra"), ["fath", "imala"], r)      # budur 219

    def test_the_ra_of_the_command(self):   # budur 157, 206, 231
        def ra(rawi, slot):
            return next(x["values"] for x in mushaf().letters(rawi, run(slot), stop=True) if x["slot"] == slot and x["letter"] == "ر")
        for slot in ("11:81:9", "15:65:1", "44:23:1"):
            for r in ("qalun", "hafs", "khallad", "rawh"):
                self.assertEqual(set(ra(r, slot)), {"tafkhim", "tarqiq"}, (r, slot))
        for slot in ("20:77:6", "26:52:5"):
            for r in ("qalun", "warsh", "bazzi", "qunbul", *ABU_JAFAR):
                self.assertEqual(ra(r, slot), ["tarqiq"], (r, slot))
            self.assertEqual(set(ra("hafs", slot)), {"tafkhim", "tarqiq"}, slot)


@needs.sources
class LastLetter(unittest.TestCase):
    def test_a_ha_vowelled_only_in_wasl(self):
        for r in ("hisham", "ibn_dhakwan"):   # budur 223, 290, 311; wafi 182
            for slot in ("24:31:75", "43:49:2", "55:31:3"):
                self.assertEqual(ends(r, slot), [("sukun", None)], (r, slot))
        for r in ("hisham", "ibn_dhakwan"):   # budur 106
            self.assertEqual(ends(r, "6:90:6"), [("sukun", None)], r)

    def test_no_length_before_an_alif_he_stops_on(self):   # budur 254, 258, 332-333
        for slot in ("33:10:16", "33:66:11", "33:67:8", "76:15:8"):
            self.assertIsNone(ends("hafs", slot), slot)

    def test_lengths_after_an_eased_hamzah(self):
        three = [("sukun", x) for x in ("ishba", "tawassut", "qasr")]
        self.assertEqual(ends("khallad", "13:29:8"), [*three, ("rawm", "qasr")])                   # budur 59: four
        for r in ("hafs", "warsh", *HAMZAH):   # one word, its hamzah and alif written as one letter in the first
            self.assertEqual([ends(r, s) for s in ("72:9:9", "2:71:18")], [three, three], r)           # budur 15
        for r in ("qalun", "warsh", *ABU_JAFAR, *HAMZAH):
            self.assertEqual(ends(r, "107:1:1"), three, r)                                         # wafi 82-83

    def test_warshs_badal_bounds_the_length(self):
        def of(slot, badal):
            taqlil = {"imala_alif_tanith": "taqlil"} if slot == "3:14:24" and badal == "tawassut" else {}
            return ends("warsh", slot, badal=badal, madd_arid="ishba", **taqlil)
        three = [("sukun", x) for x in ("ishba", "tawassut", "qasr")]
        self.assertEqual(of("2:14:16", "qasr"), three)                                             # budur 21-22
        self.assertEqual(of("2:14:16", "tawassut"), three[:2])
        self.assertIsNone(of("2:14:16", "tul"))                                                    # (one way)
        self.assertEqual(of("3:14:24", "qasr"), [*three, ("rawm", "qasr")])                        # budur 59
        self.assertEqual(of("3:14:24", "tawassut"), [*three[:2], ("rawm", "tawassut")])
        self.assertEqual(of("3:14:24", "tul"), [three[0], ("rawm", "ishba")])
        self.assertEqual(ends("warsh", "15:46:3", badal="tul", madd_arid="ishba"), three)          # a badal that is not before the last letter


if __name__ == "__main__":
    unittest.main()
