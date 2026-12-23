"""Starting on a word, starting again after a stop, and the joins between two sūrahs."""
import unittest

from mushaf_core.ruwat import RUWAT
from mushaf_model.sources import RUWAT as QURRA_RUWAT

from . import needs
from .needs import sources
from .shared import ABU_JAFAR, mushaf, planted, rule, values, word, words


def labels(rawi, slot, m=None):
    return [f["label"] for f in (m or mushaf()).starts(rawi, slot)]


def text(rawi, slot, i=0, m=None):
    return (m or mushaf()).starts(rawi, slot)[i]["text"]


WASL, SMALL_YA, SHADDAH = "\u0671", "\u06e6", "\u0651"
SILENT = "\u0652"   # (the round zero, over a written letter that is not read)
WASL_ONLY = ("khalaf_an_hamzah", "khallad", "ishaq", "idris")
THREE = ["basmalah_waqf", "basmalah_ibtida", "basmalah_wasl"]
FIVE = ("warsh", "duri_abuamr", "susi", "hisham", "ibn_dhakwan", "ruways", "rawh")
M = mushaf()
KEY, TAWBAH = "bayn_suratayn", "bayn_anfal_tawbah"


def two(rawi, a, b, way=None, key=KEY, m=M):
    """The last word of a sūrah and the first of the next, as text, read under a way."""
    ws = m.read(rawi, f"{a}-{b}", {key: way} if way else None, stop=False)
    i = next(k for k, w in enumerate(ws) if w.slot == f"{b}:1")
    return ws[i - 1].text, ws[i].text


@needs.sources
class Forms(unittest.TestCase):
    """How a reading starts on a word (data/statements/starts.yaml). None of it changes the reading in waṣl. What the stop data
    makes of it: engine/tests/stop_data.rs; the table's faults: test_validate."""

    def test_al_ula(self):   # wafi 107-109, idah 117, budur 308
        three = ["asl", "hamzat_wasl", "lam"]
        for r in ("qalun", "duri_abuamr", "susi", *ABU_JAFAR, "ruways", "rawh"):
            self.assertEqual(labels(r, "53:50:4"), three, r)
        self.assertEqual(labels("warsh", "53:50:4"), three[1:])
        for r in ("bazzi", "hisham", "hafs", "khallad", "duri_kisai", "idris"):
            self.assertEqual(labels(r, "53:50:4"), [None], r)
        # the original is the word as those who move no vowel read it, imālah aside
        self.assertEqual(text("qalun", "53:50:4"), text("hafs", "53:50:4"))
        self.assertNotEqual(text("qalun", "53:50:4", 1), text("rawh", "53:50:4", 1))   # (Qālūn's sākin hamzah)

    def test_a_vowel_moved_onto_the_lam(self):   # wafi 108, budur 34
        self.assertEqual(labels("warsh", "2:71:9"), ["hamzat_wasl", "lam"])
        a, b = text("warsh", "2:71:9"), text("warsh", "2:71:9", 1)
        self.assertEqual((a[0], b[:2], a[1:]), (WASL, "ا" + SILENT, b[2:]))
        self.assertEqual(labels("ibn_wardan", "2:71:18"), ["hamzat_wasl", "lam"])
        self.assertEqual(labels("ibn_wardan", "2:71:9"), [None])
        self.assertEqual(labels("qalun", "2:71:9"), [None])

    def test_al_ism_is_every_readers(self):   # wafi 108-109, budur 301
        for r in QURRA_RUWAT:
            self.assertEqual(labels(r, "49:11:30"), ["hamzat_wasl", "lam"], r)

    def test_a_sakin_hamzah_after_hamzat_al_wasl_is_a_madd_letter_for_all(self):   # wafi 77, 103, budur 57-58
        for s in ("2:283:16", "6:71:29", "9:49:4"):
            got = {text(r, s) for r in QURRA_RUWAT}
            self.assertEqual(len(got), 1, s)
            self.assertFalse(set(got.pop()) & set("ءأإؤئ"), s)
        self.assertEqual(text("shuba", "18:96:1")[:2], WASL + SMALL_YA)   # wafi 315-316
        self.assertNotIn(SMALL_YA, text("hafs", "18:96:1")[:2])

    def test_what_only_the_word_before_brings(self):
        self.assertEqual(text("qunbul", "7:123:3"), text("bazzi", "7:123:3"))        # wafi 86-87
        self.assertEqual(text("qunbul", "67:16:1"), text("bazzi", "67:16:1"))
        self.assertEqual(text("ruways", "14:2:1"), text("qalun", "14:2:1"))          # idah 287
        self.assertEqual(text("ruways", "80:25:1"), text("rawh", "80:25:1"))
        for s in ("16:78:5", "24:61:25", "39:6:18", "53:32:24", "28:59:9", "43:4:3"):   # wafi 243
            for r in ("khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai"):
                self.assertEqual(text(r, s), text("hafs", s), (r, s))
        self.assertEqual([text(r, "5:32:2")[0] for r in ABU_JAFAR], ["إ", "إ"])      # budur 92
        for s in ("2:267:15", "7:117:9", "37:25:4", "92:14:3", "97:4:1"):            # wafi 225
            self.assertEqual(text("bazzi", s), text("qunbul", s))
        for r in ABU_JAFAR:                                                         # idah 348
            self.assertNotIn(SHADDAH, text(r, "37:25:4"))
        self.assertEqual(text("ruways", "92:14:3"), text("rawh", "92:14:3"))

    def test_nothing_moves_joined(self):
        for r, s in (("qunbul", "7:123:3"), ("ruways", "80:25:1"), ("khallad", "16:78:5"), ("bazzi", "2:267:15"),
                     ("hafs", "2:283:16"), ("ibn_jammaz", "5:32:2")):
            self.assertNotEqual(word(r, s, False).text, text(r, s), (r, s))

    def test_a_start_with_no_row_is_caught(self):
        """The planted fault: with the table's rows taken out Qunbul's wāw stays, al-ūlā has one start, and Ḥafṣ's sākin
        hamzah stays a hamzah."""
        with planted({"statements/starts.yaml": lambda t: t.update(rows=[])}) as m:
            self.assertNotEqual(text("qunbul", "7:123:3", m=m), text("bazzi", "7:123:3", m=m))
            self.assertEqual(labels("qalun", "53:50:4", m), [None])
            self.assertIn("ؤ", text("hafs", "2:283:16", m=m))


@needs.sources
class Resumes(unittest.TestCase):
    """Where a rāwī starts again after a stop."""

    def test_where_he_starts_again(self):
        m = mushaf()
        for r in QURRA_RUWAT:
            for s in ("17:110:7", "17:110:8"):   # wafi 183, idah 155
                self.assertEqual(m.resumes(r, s)["slot"], "17:110:7")
            for s in ("4:78:30", "18:49:10", "25:7:2", "70:36:1"):   # wafi 181-182, idah 157
                got = m.resumes(r, s)
                self.assertEqual((got["slot"], got["text"]), (s, None))
            self.assertIsNone(m.resumes(r, "2:6:2"))
        for r in ("abul_harith", "duri_kisai"):   # wafi 182
            self.assertEqual(m.resumes(r, "28:82:7", "on_ya_wayka")["text"][0], "ك")
        for r in ("duri_abuamr", "susi"):
            self.assertEqual(m.resumes(r, "28:82:23", "on_kaf")["text"][0], "أ")
        self.assertIsNone(m.resumes("susi", "28:82:23", "whole_word"))
        self.assertIsNone(m.resumes("hafs", "28:82:23", "on_kaf"))


@sources
class JoinWays(unittest.TestCase):
    """Between two sūrahs, and the basmalah at a start (data/statements/bayn_suratayn.yaml): each rāwī's ways. The page and the
    pack that carry it: engine/tests/joined_pages.rs."""

    def test_each_rawis_ways_in_order(self):   # wafi 45-50, idah 50-52, budur 13-14
        for r in RUWAT:
            basmalah = [] if r in WASL_ONLY else THREE
            want = ["none", *basmalah, *(["sakt"] if r in FIVE else []), *(["wasl"] if r in FIVE + WASL_ONLY else [])]
            self.assertEqual(list(M.between(r, 2)), want, r)
            self.assertEqual(list(M.between(r, 8)), ["waqf", "sakt", "wasl"], r)

    def test_between_any_two(self):
        self.assertEqual(M.between("hafs", 8), M.between("hafs", 8, 9))
        self.assertEqual(M.between("khallad", 2, 5), M.between("khallad", 2))
        for r in RUWAT:   # wafi 46-47, idah 51, budur 14-15
            self.assertEqual(list(M.between(r, 114)), THREE, r)
            self.assertEqual(list(M.between(r, 50, 50)), THREE, r)
            self.assertEqual(list(M.between(r, 50, 9)), ["waqf"], r)
            self.assertTrue(all(c for v, c in M.between(r, 2).items() if v != "none"), "every way cites its page")
        with self.assertRaises(ValueError):
            M.between("hafs", 115)

    def test_basmalah_at_a_start(self):   # wafi 48-49, idah 51-52, budur 13
        self.assertEqual(list(M.basmalah("khallad", "2:1:1")), ["basmala"])
        self.assertEqual(list(M.basmalah("hafs", "9:1:1")), ["no_basmala"])
        self.assertEqual(list(M.basmalah("hafs", "9:5:1")), ["basmala", "no_basmala"])
        self.assertEqual(list(M.basmalah("warsh", "2:255:1")), ["basmala", "no_basmala"])

    def test_basmalah_at_no_word(self):
        with self.assertRaises(ValueError):
            M.basmalah("hafs", "2:300:1")

    def test_a_way_he_does_not_have_is_refused(self):
        for r, way in (("hafs", "wasl"), ("khallad", "sakt"), ("warsh", "basmalah_last")):
            with self.assertRaises(ValueError):
                M.read(r, "93:11-94:1", {KEY: way})


@sources
class JoinReading(unittest.TestCase):
    """What each way does to the two words. The default reading joins nothing (decisions.md: no connection)."""

    def test_the_default_and_every_stop_way_change_nothing(self):
        for r in RUWAT:
            for a, b in (("93:11", "94:1"), ("97:5", "98:1")):
                base = two(r, a, b)
                for way in M.between(r, 2):
                    if way not in ("wasl", "basmalah_wasl"):
                        self.assertEqual(two(r, a, b, way), base, (r, way))

    def test_wasl_reads_the_rules_across_the_boundary(self):
        self.assertEqual(two("warsh", "93:11", "94:1", "wasl")[1][0], "ا")          # (naql: the hamzah gone)
        self.assertNotEqual(two("warsh", "93:11", "94:1")[1][0], "ا")
        self.assertIn("\u0653", two("warsh", "47:38", "48:1", "wasl")[0])            # (his ṣilah and its madd)
        self.assertNotEqual(two("susi", "97:5", "98:1", "wasl"), two("susi", "97:5", "98:1"))
        rules = {q.cat: q.chosen for w in M.read("khalaf_an_hamzah", "93:11-94:1", {KEY: "wasl"}, stop=False)[-20:]
                 if w.slot == "93:11:4" for q in w.rules}
        self.assertEqual(rules.get("sakt_mafsul"), "sakt")                         # wafi 46
        # a sukūn and a tanwīn the basmalah's bāʾ hid are written again
        self.assertTrue(two("hisham", "94:8", "95:1", "wasl")[0].endswith("\u06e1"))
        self.assertEqual(two("warsh", "85:22", "86:1", "wasl")[0][-1], "\u065e")

    def test_the_length_of_a_munfasil_there_is_a_choice(self):
        def last(**choice):
            return words("duri_abuamr", "98:8-99:1", False, **choice)["98:8:21"]
        self.assertEqual(values(last(bayn_suratayn="wasl"), "munfasil"), ["qasr", "tawassut"])
        long = rule(last(bayn_suratayn="wasl", munfasil="tawassut"), "munfasil")
        self.assertEqual(long.chosen, "tawassut")
        self.assertIsNone(rule(last(), "munfasil"))   # (not joined: no hamzah after it)

    def test_a_way_switched_is_the_whole_reading(self):
        for r, ref, ch in (("warsh", "93:1-94:8", {KEY: "wasl"}), ("warsh", "93:1-94:8", {KEY: "wasl", "badal": "tul"}),
                           ("susi", "13:40-14:2", {KEY: "basmalah_wasl"}), ("khallad", "100:9-101:5", {KEY: "wasl"}),
                           ("hafs", "2:283@2:283:16", {"start:ibdal_sakin@2:283:16": "ibdal"})):
            default, whole = ({w.slot: w.text for w in M.read(r, ref, c)} for c in ({}, ch))
            self.assertNotEqual(whole, default, (r, ref, ch))
            self.assertEqual({**default, **M.switches(r, ref)(ch)}, whole, (r, ref, ch))

    def test_the_basmalah_joined(self):   # budur 172
        a = two("susi", "13:43", "14:1", "basmalah_wasl")
        self.assertNotEqual(a[0], two("susi", "13:43", "14:1")[0])
        self.assertEqual(a[1], two("susi", "13:43", "14:1")[1])

    def test_anfal_to_tawbah(self):
        self.assertEqual(two("hafs", "8:75", "9:1", "sakt", TAWBAH), two("hafs", "8:75", "9:1"))
        with self.assertRaises(ValueError):   # (no basmalah there: wafi 50)
            M.read("hafs", "8:75-9:1", {TAWBAH: "basmalah_wasl"})

    def test_a_default_that_joins_would_be_caught(self):
        def joined_first(doc):
            ways = doc[KEY]["values"]["warsh"]
            ways.insert(0, ways.pop())
        for r in RUWAT:
            self.assertEqual(next(iter(M.between(r, 2))), "none")
        with planted({"statements/bayn_suratayn.yaml": joined_first}) as m:
            self.assertEqual(next(iter(m.between("warsh", 2))), "wasl")
            self.assertEqual(two("warsh", "93:11", "94:1", "wasl"), two("warsh", "93:11", "94:1", "wasl", m=m))
            self.assertNotEqual(two("warsh", "93:11", "94:1", "none", m=m), two("warsh", "93:11", "94:1", "wasl", m=m))


if __name__ == "__main__":
    unittest.main()
