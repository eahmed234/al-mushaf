"""The stop: the forms the books state for a word beside the ordinary one and on the rasm, how the last letter is read and
the lengths before it, and the word stopped on inside its passage. Ḥamzah's and Hishām's hamzah: test_waqf_hamz."""
import re
import unittest

from mushaf_core import farsh
from mushaf_model import sources
from mushaf_model.sources import words as spine
from mushaf_model.text import SHADDA, letters

from . import needs
from .shared import ABU_JAFAR, KHALAF, YAQUB, mushaf, planted, rule, stopped, word_of, words


IBN_KATHIR = ("bazzi", "qunbul")


def stops(rawi: str, slot: str, m=None) -> dict[str | None, str]:
    """label → the word at a stop on `slot`, in the engine's order (one form: its label, None where the stop is
    ordinary)."""
    labels = (m or mushaf()).choices(rawi, slot, stop=True).get("waqf")
    if labels:
        return {x: words(rawi, slot, True, m, waqf=x)[slot].text for x in labels}
    w = words(rawi, slot, True, m)[slot]
    return {None if w.waqf == "tahqiq" else w.waqf: w.text}   # (tahqiq: no hamzah changed)


YA = "\u06e6"


def wasl(rawi: str, slot: str) -> str:
    return words(rawi, slot, False)[slot].text


PLACES = ("20:10:18", "20:58:14", "20:59:8", "20:129:9", "75:36:5")


def wujuh(rawi, slot, m=None):
    """The wujūh of the imālah at the stop on an āyah's last word."""
    return [w for r in stopped(rawi, slot, m).rules if r.cat.startswith("imala") for w in r.wujuh]


def ways(rawi, slot, m=None):
    """The word stopped on alone: [(end, length)], the default first; those of the second madhhab; why there are no
    more."""
    w = (m or mushaf()).stop_ways(rawi, slot)
    return w and ([tuple(x) for x in w.ways], [tuple(x) for x in w.more], w.why)


def ends(rawi, slot, m=None):
    w = ways(rawi, slot, m)
    return w and (list(dict.fromkeys(e for e, _ in w[0])), list(dict.fromkeys(e for e, _ in w[1])), w[2])


ALL = ["sukun", "ishmam", "rawm"]
THREE = ["qasr", "tawassut", "ishba"]


def pairs(ends_, lengths):
    return [(e, v) for e in ends_ for v in lengths]


LIN = ["ishba", "tawassut", "qasr"]
# (rāwī, slot, a key read joined on the word): one of each kind
SAMPLE = [
    ("hafs", "2:7:9", "idgham_ghunna"),
    ("khalaf_an_hamzah", "2:7:9", "idgham_ghunna"),        # bila_ghunna: the next word's wāw doubled
    ("hafs", "2:7:12", "idgham_ghunna"),
    ("hafs", "3:4:14", "idgham_ghunna"),
    ("khalaf_an_hamzah", "2:142:8", "ha_jam_sakin_kasra"),
    ("khalaf_an_hamzah", "2:61:38", "ha_jam_sakin_yaa"),
    ("duri_abuamr", "2:61:38", "mim_jam_sakin"),
    ("duri_kisai", "2:167:14", "ha_jam_sakin_yaa"),
]
# whose first word of the next āyah is not Ḥafṣ's: no wāw at 9:107:1 (wafi 283), a hamzat al-qaṭʿ at 20:31:1 (wafi 319)
NO_WAW = ("qalun", "warsh", "hisham", "ibn_dhakwan", "ibn_wardan", "ibn_jammaz")
QAT = ("hisham", "ibn_dhakwan")
HAMZ = set("ءأؤئإٔ")
SUKUN = set("\u0652\u06e1")
FOUR = ("warsh", "susi", "ibn_wardan", "ibn_jammaz")


def kept(rawi: str, slot: str, stop: bool) -> int:
    """The hamzahs of the word as it is read."""
    w = words(rawi, slot, stop).get(slot)
    return sum(c in HAMZ for c in w.text or "") if w else 0


def differ(rawi: str, slots) -> list[str]:
    """The words whose stop does not keep the hamzahs of waṣl."""
    return [s for s in slots if kept(rawi, s, True) != kept(rawi, s, False)]


@needs.sources
class PlaceStops(unittest.TestCase):
    """A place's own stops, the `stops` of its farsh edit (docs/data.md, "stops"):

    - 13:7, 11, 33, 34, 37, 16:96, 39:23, 36, 40:21, 33: Ibn Kathīr with the yāʾ (wafi 301); 50:41:3 with it and without it
      (wafi 363);
    - 12:31:23, 12:51:10: Abū ʿAmr without the alif (wafi 295);
    - 33:50:33, 33:53:7: Qālūn with the hamzah (wafi 204);
    - 43:41:2: Ruways with an alif (idah 230);
    - 76:4:4: Ḥafṣ, al-Bazzī and Ibn Dhakwān without the alif and with it (wafi 375).

    In waṣl nothing changes. The expected words are the texts of data/farsh_text, read against their pages."""
    FOUR = ("13:7:15", "13:11:35", "13:33:39", "13:34:14", "13:37:20", "16:96:7", "39:23:34", "39:36:15", "40:21:30",
            "40:33:16")

    def test_ibn_kathir_keeps_the_ya_of_the_four_words(self):   # wafi 301
        for s in self.FOUR:
            for r in IBN_KATHIR:
                got = stops(r, s)
                self.assertEqual(list(got), ["ya_ithbat"], (r, s))
                self.assertIn(YA, got["ya_ithbat"], (r, s))
                self.assertNotIn(YA, wasl(r, s), (r, s))
            self.assertNotIn(YA, "".join(stops("warsh", s).values()), s)

    def test_the_four_words_are_every_place_of_them(self):
        """wafi 301: wherever they are in the Qurʾān. The spine's words of those letters are the listed places."""
        want = {"هاد", "وال", "واق", "باق"}
        got = {s for s, w in sources.words().items() if re.sub("[^\u0621-\u064a]", "", w) in want}
        self.assertEqual(got, set(self.FOUR))

    def test_two_ways_at_50_41(self):   # wafi 363
        for r in IBN_KATHIR:
            got = stops(r, "50:41:3")
            self.assertEqual(list(got), ["ya_ithbat", "ya_hadhf"])
            self.assertEqual([YA in t for t in got.values()], [True, False])

    def test_abu_amr_drops_the_alif_at_a_stop(self):   # wafi 295
        for s in ("12:31:23", "12:51:10"):
            for r in ("duri_abuamr", "susi"):
                got = stops(r, s)
                self.assertEqual(got, {"no_alif": sources.words()[s]}, (r, s))
                self.assertNotEqual(wasl(r, s), got["no_alif"])

    def test_qalun_returns_to_the_hamzah(self):   # wafi 204
        for s in ("33:50:33", "33:53:7"):
            self.assertEqual(stops("qalun", s), {"hamz": wasl("warsh", s)}, s)
            self.assertEqual(wasl("qalun", s), sources.words()[s])

    def test_ruways_stops_with_an_alif(self):   # idah 230
        got = stops("ruways", "43:41:2")
        self.assertEqual(list(got), ["alif"])
        self.assertTrue(got["alif"].endswith("\u064e\u0627"))
        self.assertEqual(list(stops("rawh", "43:41:2")), [None])

    def test_two_ways_at_76_4(self):   # wafi 375
        for r in ("hafs", "bazzi", "ibn_dhakwan"):
            got = stops(r, "76:4:4")
            self.assertEqual(list(got), ["no_alif", "alif"], r)
            self.assertEqual(got["no_alif"], wasl(r, "76:4:4"))
            self.assertEqual(got["alif"], stops("susi", "76:4:4")[None], r)   # (Abū ʿAmr's one stop, with the alif)
        for r in ("qunbul", "khallad", "hisham", "susi"):
            self.assertEqual(len(stops(r, "76:4:4")), 1, r)

    def test_a_stop_on_a_ya_has_no_arid(self):
        """The alif of 13:7:15 is before a sākin of the stop only where the word stops on its dāl (wafi 79)."""
        self.assertNotIn("madd_arid", mushaf().choices("bazzi", "13:7:15", stop=True))
        self.assertIn("madd_arid", mushaf().choices("warsh", "13:7:15", stop=True))

    def test_a_label_the_word_has_not_is_refused(self):
        with self.assertRaises(ValueError):
            words("bazzi", "50:41:3", True, waqf="alif")


@needs.sources
class TableStops(unittest.TestCase):
    """data/statements/waqf_rasm.yaml: the chapter on stopping on the rasm (wafi 179-183, idah 145-158)."""
    HA = "\u0647\u06e1"
    WITH_HA = ("bazzi", "qunbul", "duri_abuamr", "susi", "abul_harith", "duri_kisai", "ruways", "rawh")

    def assertStops(self, slot: str, want: dict):
        """`want`: rāwī → his labels (None: the ordinary stop), for each rāwī named."""
        for r, labs in want.items():
            self.assertEqual(list(stops(r, slot)), [None] if labs is None else labs, (r, slot))

    def test_open_ta(self):   # wafi 180; idah 43 with budur 48
        for r in sources.RUWAT:
            got = stops(r, "7:56:11")
            self.assertEqual(list(got), ["ha"] if r in self.WITH_HA else [None], r)
            self.assertEqual(got.get("ha", "").endswith(self.HA), r in self.WITH_HA, r)

    def test_a_plural_keeps_its_ta(self):
        """6:115:2, read in the plural by Abū ʿAmr and in the singular by Yaʿqūb; 12:7:6, the singular Ibn Kathīr's
        alone."""
        self.assertStops("6:115:2", {"susi": None, "bazzi": None, "rawh": ["ha"], "duri_kisai": ["ha"], "hafs": None})
        self.assertStops("12:7:6", {"bazzi": ["ha"], "qunbul": ["ha"], "rawh": None, "susi": None, "duri_kisai": None})
        self.assertStops("35:40:24", {"bazzi": ["ha"], "duri_kisai": None, "rawh": None})

    def test_kisai_alone_and_hayhat(self):   # wafi 180-181
        for s in ("53:19:2", "2:207:7", "66:1:10", "27:60:13", "38:3:8"):
            self.assertStops(s, {"abul_harith": ["ha"], "duri_kisai": ["ha"], "bazzi": None, "susi": None,
                                 "rawh": None})
        for s in ("23:36:1", "23:36:2"):
            self.assertStops(s, {"bazzi": ["ha"], "duri_kisai": ["ha"], "qunbul": None, "susi": None, "rawh": None})
        self.assertStops("8:7:11", {"duri_kisai": None})   # (dhāt elsewhere: tāʾ for all)

    def test_abati_and_hasirat(self):   # wafi 181, idah 147; idah 233
        for s in ("12:4:5", "19:42:4", "28:26:3", "37:102:17"):
            self.assertStops(s, {**{r: ["ha"] for r in ("hisham", "ibn_dhakwan", "bazzi", "qunbul", "ibn_wardan",
                                                        "ibn_jammaz", "ruways", "rawh")},
                                 "susi": None, "warsh": None, "ishaq": None, "duri_kisai": None})
        self.assertStops("4:90:11", {"ruways": ["ha"], "rawh": ["ha"], "susi": None, "bazzi": None})

    def test_a_part_of_the_word(self):
        self.assertStops("3:146:1", {"susi": ["ya_kaayyin"], "rawh": ["ya_kaayyin"], "bazzi": None,
                                     "duri_kisai": None})   # wafi 181
        for s in ("4:78:30", "18:49:10", "25:7:2", "70:36:1"):   # wafi 181, idah 157
            for r in sources.RUWAT:
                ma = r in ("duri_abuamr", "susi", "abul_harith", "duri_kisai")
                self.assertStops(s, {r: ["on_ma_mal", "on_lam"] if ma else ["on_lam", "on_ma_mal"]})
        self.assertTrue(stops("hafs", "25:7:2")["on_ma_mal"].endswith("\u0627"))
        for s in ("28:82:7", "28:82:23"):   # wafi 182
            self.assertStops(s, {"duri_kisai": ["whole_word", "on_ya_wayka"], "susi": ["whole_word", "on_kaf"],
                                 "hafs": None, "rawh": None})

    def test_ayyuha(self):   # wafi 182; idah 43 with budur 223
        for s in ("24:31:75", "43:49:2", "55:31:3"):
            self.assertStops(s, {**{r: ["alif_ayyuha"] for r in ("duri_abuamr", "susi", "abul_harith", "duri_kisai",
                                                                 "ruways", "rawh")},
                                 "hafs": None, "hisham": None, "bazzi": None, "ishaq": None})

    def test_ha_al_sakt(self):
        for s in ("61:2:4", "2:91:22", "79:43:1", "4:97:8", "27:35:6", "78:1:1", "86:5:3"):   # wafi 183; idah 147-148
            self.assertStops(s, {"bazzi": ["ha_sakt", "no_ha_sakt"], "ruways": ["ha_sakt"], "rawh": ["ha_sakt"],
                                 "qunbul": None})
        # idah 148-150
        for s in ("2:249:32", "10:107:22", "2:74:7", "29:64:11", "4:20:8", "24:31:5", "12:31:5", "24:33:41",
                  "38:75:9", "50:29:4", "14:22:33", "27:31:3", "27:19:15"):
            self.assertStops(s, {"ruways": ["ha_sakt"], "rawh": ["ha_sakt"], "bazzi": None, "susi": None})
            self.assertTrue(stops("rawh", s)["ha_sakt"].rstrip("\u06d6\u06d7\u06da ").endswith(self.HA), s)
        for s in ("5:31:13", "12:84:4", "39:56:4", "2:115:6", "81:21:2"):   # idah 151-152
            self.assertStops(s, {"ruways": ["ha_sakt"], "rawh": None, "bazzi": None})
        self.assertIn("\u0653", stops("ruways", "39:56:4")["ha_sakt"])      # (with the full madd before it, idah 151)

    def test_no_ha_al_sakt(self):
        """After a kāf or a tāʾ (idah 149); on a yāʾ that is not the speaker's as Yaʿqūb reads it (15:41 ʿaliyyun, 31:13
        with kasr); on lam and lahw."""
        for s in ("12:28:10", "33:28:6", "33:32:3", "33:32:8", "15:41:4", "31:13:7", "3:27:10", "2:6:7", "31:6:5"):
            self.assertStops(s, {"rawh": None, "ruways": None})

    def test_wasl_is_untouched(self):
        for r, s in (("rawh", "2:249:32"), ("bazzi", "61:2:4"), ("susi", "25:7:2"), ("duri_kisai", "7:56:11"),
                     ("ruways", "39:56:4")):
            self.assertNotIn(wasl(r, s), stops(r, s).values() if s != "25:7:2" and r != "bazzi" else [])

    def test_the_madd_of_the_stop_follows_the_form(self):
        """fīma (79:43) has the madd of the stop where al-Bazzī stops on the mīm, not with the hāʾ."""
        def arid(lab):
            return rule(words("bazzi", "79:43:1", True, waqf=lab)["79:43:1"], "madd_arid")
        self.assertIsNotNone(arid("no_ha_sakt"))
        self.assertIsNone(arid("ha_sakt"))

    def test_ya_before_a_sakin(self):
        """al-Kisāʾī at 27:18:5 (wafi 183, budur 234); he and Ḥamzah at 30:53:3 (wafi 336-337), beside Yaʿqūb (idah
        156)."""
        for s, who in (("27:18:5", ("abul_harith", "duri_kisai", "ruways", "rawh")),
                       ("30:53:3", ("abul_harith", "duri_kisai", "khalaf_an_hamzah", "khallad", "ruways", "rawh"))):
            for r in ("hafs", "susi", "khallad", "duri_kisai", "abul_harith", "khalaf_an_hamzah", "ruways", "rawh",
                      "ishaq"):
                self.assertEqual(YA in stops(r, s)[None], r in who, (r, s))


@needs.sources
class Planted(unittest.TestCase):
    """The faults the checks above catch."""

    def test_a_row_taken_away_is_seen(self):
        """Without the row of the open tāʾ, al-Bazzī's stop at 7:56 is the ordinary one."""
        def without(t):
            t["rows"] = [r for r in t["rows"] if r["id"] != "open_ta"]
        with planted({"statements/waqf_rasm.yaml": without}) as m:
            self.assertEqual(list(stops("bazzi", "7:56:11", m)), [None])

    def test_without_the_stops_of_the_place_the_word_is_the_wasl_word(self):
        with planted({"farsh_text/043.yaml": lambda t: t["43:41:2"].update(stops=[])}) as m:
            got = stops("ruways", "43:41:2", m)
        self.assertEqual(list(got), [None])
        self.assertNotEqual(got[None], stops("ruways", "43:41:2")["alif"])

    def test_a_stop_on_a_word_with_a_changed_hamzah_is_refused(self):
        """A stop of the rasm where Ḥamzah's stop changes a hamzah: which goes with which is not guessed."""
        def add(t):
            next(r for r in t["rows"] if r["id"] == "thamma")["place"].append("2:14:16")
            next(r for r in t["rows"] if r["id"] == "thamma")["who"][0]["readers"] = "hamzah"
        with planted({"statements/waqf_rasm.yaml": add}) as m, self.assertRaisesRegex(ValueError, "stops of the rasm"):
            stops("khallad", "2:14:16", m)


class Shape(unittest.TestCase):
    """mushaf_core.farsh judges a place's `stops`."""
    GOOD = {"readers": ["bazzi"], "reading": "x", "cite": "wafi 301", "form": "ya_ithbat", "text": "هَادِۦ"}

    def problems(self, rows) -> list[str]:
        d = {**farsh.texts(13)["13:7:15"], "stops": rows}
        return farsh.place_problems("13:7:15", d, farsh.options("13:7:15", farsh.books(13)))

    def test_a_good_stop(self):
        self.assertEqual(self.problems([self.GOOD]), [])

    def test_faults(self):
        for change, says in (({"readers": ["nobody"]}, "unknown rāwī ids"), ({"readers": []}, "names nobody"),
                             ({"cite": "p. 3"}, "cite"), ({"form": "no_such"}, "no wajh of waqf_rasm"),
                             ({"reading": ""}, "no `reading`"), ({"text": None}, "says nothing"),
                             ({"khulf": ["bazzi"]}, "khulf"), ({"colour": "red"}, "unknown keys")):
            got = self.problems([{**self.GOOD, **change}])
            self.assertTrue(any(says in m for m in got), (change, got))
        two = self.problems([self.GOOD, {**self.GOOD, "form": "ya_hadhf"}])
        self.assertTrue(any("khulf" in m for m in two), two)

    def test_the_engine_is_given_every_stop(self):
        self.assertEqual({s: e["stops"] for s, e in sources.farsh_texts().items() if e.get("stops")},
                         {s: e["stops"] for s, e in farsh.all_texts().items() if e.get("stops")})


@needs.sources
class RasAyStop(unittest.TestCase):
    """The verse ends of the eleven sūrahs that carry tanwīn, at a stop: the alif returns and is read as the other verse ends
    are, one wajh of taqlīl for Warsh and Abū ʿAmr (wafi 148-149, 155-157; budur 203, 206, 209, 333)."""

    def test_taqlil_alone(self):
        for slot in PLACES:
            for rawi in ("warsh", "duri_abuamr", "susi"):
                self.assertEqual(wujuh(rawi, slot), ["taqlil"], (rawi, slot))

    def test_the_others_keep_theirs(self):
        for slot in PLACES:
            self.assertEqual(wujuh("khallad", slot), ["imala"], slot)
            self.assertEqual(wujuh("abul_harith", slot), ["imala"], slot)
            self.assertEqual(wujuh("hafs", slot), ["fath"], slot)
        self.assertEqual([wujuh("shuba", s) for s in PLACES], [["fath"], ["imala"], ["fath"], ["fath"], ["imala"]])

    def test_a_planted_fault_is_seen(self):
        """The place no verse end of Warsh's count: the two wujūh of any word come back."""
        with planted({"statements/tags.yaml": lambda t: t["ras_ay:madani2"].remove("20:59:8")}) as m:
            self.assertEqual(sorted(wujuh("warsh", "20:59:8", m)), ["fath", "taqlil"])


@needs.sources
class Ends(unittest.TestCase):
    """How a stop's last letter is read (data/statements/stop_ends.yaml): sukūn, ishmām and rawm, at words the pages name (wafi
    79-83, 173-179; budur 15, 19, 24; idah 85, 145). The ways in the stop data: engine/tests/stop_data.rs; the table's
    faults: test_validate."""

    def test_the_vowel_decides(self):
        """wafi 176: ḍamm three, kasr two, fatḥ none but sukūn."""
        for r in ("qalun", "hafs", "khallad", "rawh"):
            self.assertEqual(ends(r, "1:2:1"), (ALL, [], None), r)               # al-ḥamdu
            self.assertEqual(ends(r, "1:2:2"), (["sukun", "rawm"], [], None), r)   # lillāhi
        self.assertIsNone(ends("hafs", "2:7:1"))                                  # khatama: nothing to say of a fatḥah
        self.assertIsNone(ends("hafs", "2:6:7"))                                  # sākin already

    def test_what_takes_sukun_alone(self):
        """wafi 177, each kind at a word; an open tāʾ follows how the rāwī stops on it."""
        for slot, why in {"2:7:9": "taa", "2:5:7": "mim_jam", "2:173:13": "arid", "2:237:28": "arid", "4:69:2": "arid",
                          "7:8:2": "idhin", "56:84:2": "idhin"}.items():
            self.assertEqual(ends("hafs", slot), (["sukun"], [], why), sources.words()[slot])
        self.assertEqual(ends("hafs", "7:41:7")[0], ["sukun", "rawm"])            # ghawāshin, not of that kind
        self.assertEqual(ends("hafs", "11:73:6"), (ALL, [], None))   # raḥmatu, an open tāʾ stopped as a tāʾ
        self.assertEqual(ends("qunbul", "11:73:6"), (["sukun"], [], "taa"))       # and as a hāʾ

    def test_the_tables_words_are_needed(self):
        """The planted fault: without its list a verb's kasrah before a hamzat waṣl would be taken for its own."""
        self.assertEqual(ends("hafs", "11:114:3")[2], "arid")
        with planted({"statements/stop_ends.yaml": lambda t: t["arid"].update(words=[])}) as m:
            self.assertEqual(ends("hafs", "11:114:3", m), (["sukun", "rawm"], [], None))

    def test_the_pronouns_ha(self):
        """wafi 178-179: after a ḍammah, a wāw, a kasrah or a yāʾ by the second madhhab only."""
        self.assertEqual(ends("hafs", "2:23:12"), (["sukun"], ["rawm"], "ha"))
        self.assertEqual(ends("hafs", "2:2:5"), (["sukun"], ["rawm"], "ha"))
        self.assertEqual(ends("hafs", "2:75:17"), (["sukun"], ["ishmam", "rawm"], "ha"))
        self.assertEqual(ends("hafs", "12:20:1"), (["sukun"], ["ishmam", "rawm"], "ha"))
        for slot in ("16:121:3", "12:21:13"):   # after an alif, after a fatḥah
            self.assertEqual(ends("hafs", slot), (ALL, [], None), sources.words()[slot])

    def test_the_stops_of_a_hamzah_are_left(self):
        """Ḥamzah's and Hishām's own stops name their rawm: nothing is added; the others have the ordinary ways."""
        for r in ("khallad", "khalaf_an_hamzah", "hisham"):
            self.assertIsNone(ways(r, "2:22:10"), r)
        self.assertIsNotNone(ways("hafs", "2:22:10"))


@needs.sources
class Lengths(unittest.TestCase):
    """The lengths before a letter stopped on."""

    def test_madd_and_lin(self):
        """budur 15's four and seven ways; the līn's in the page's order (wafi 82-83); rawm with qaṣr alone."""
        order = list(mushaf().choices("hafs", "1:1")["madd_arid"])
        self.assertEqual(sorted(order), sorted(THREE))
        self.assertEqual(ways("hafs", "1:1:4")[0], pairs(["sukun"], order) + [("rawm", "qasr")])
        self.assertEqual(ways("hafs", "1:5:4")[0], pairs(["sukun", "ishmam"], order) + [("rawm", "qasr")])
        self.assertEqual(ways("hafs", "1:2:4")[0], pairs(["sukun"], order))
        for r in ("hafs", "warsh"):
            self.assertEqual(ways(r, "106:3:4")[0], pairs(["sukun"], LIN) + [("rawm", "qasr")], r)

    def test_a_lin_before_a_hamzah(self):
        """wafi 83: Warsh his two of waṣl, with rawm too (budur 24: four in the kasrah); the others three."""
        slot = next(s for s, w in sources.words().items() if s.startswith("2:20:") and w.startswith("شَيۡء"))
        own = list(mushaf().choices("warsh", "2:20", stop=False)["lin_hamz"])
        own = ["ishba" if v == "tul" else v for v in own]
        self.assertEqual(ways("warsh", slot)[0], pairs(["sukun", "rawm"], own))
        self.assertEqual(ways("hafs", slot)[0], pairs(["sukun"], LIN) + [("rawm", "qasr")])

    def test_a_madd_before_a_hamzah(self):
        """budur 19: two alifs or three with sukūn, the length of waṣl with rawm; no qaṣr; whose waṣl is three,
        three."""
        self.assertEqual(ways("hafs", "2:22:10")[0], [("sukun", "tawassut"), ("sukun", "ishba"), ("rawm", "tawassut")])
        self.assertEqual(ways("warsh", "2:22:10")[0], [("sukun", "ishba"), ("rawm", "ishba")])

    def test_a_madd_letter_made_of_a_hamzah(self):
        """wafi 80 names al-dhiʾb and its like for those who change the hamzah: the three lengths; Ḥamzah at the
        stop."""
        for r, n in (("susi", 7), ("khallad", 7), ("hafs", 3)):
            self.assertEqual(len(ways(r, "12:13:10")[0]), n, r)

    def test_the_default_is_the_engines(self):
        """The first way is the length the rāwī's madd_arid reads by default."""
        for r in ("hafs", "warsh", "ruways"):
            first = next(iter(mushaf().choices(r, "1:1")["madd_arid"]))
            self.assertEqual(ways(r, "1:1:4")[0][0], ("sukun", first))

    def test_a_doubled_last_letter_has_no_arid_length(self):
        self.assertEqual({v for _, v in ways("hafs", "55:39:8")[0]}, {None})   # jānn


@needs.sources
class StopKeepsImala(unittest.TestCase):
    """A stop keeps the imālah of its kasrah."""

    def test_a_stop_keeps_the_imalah_of_its_kasrah(self):
        """wafi 155: neither the stop's sukūn nor rawm takes away the imālah a last kasrah brought."""
        w = stopped("duri_abuamr", "2:39:7")
        self.assertTrue([r for r in w.rules if r.cat.startswith("imala") and r.chosen == "imala"])
        self.assertIn(("rawm", "qasr"), ways("duri_abuamr", "2:39:7")[0])


@needs.sources
class NoChoice(unittest.TestCase):
    """None of the ways of a stop's end is a choice key."""

    def test_no_key(self):
        """The ways are asked for, not chosen: no key of choices() is theirs."""
        for r in ("hafs", "warsh"):
            self.assertFalse([k for k in mushaf().choices(r, "1:5") if "rawm" in k or "ishmam" in k or "lin_arid" in k])


@needs.sources
class StopInsidePassage(unittest.TestCase):
    """A stop inside a passage: nothing of the word after it is read on the word stopped on. The idghām with or without the
    ghunnah (Khalaf's without it doubles the next word's first letter), and the hāʾ and mīm of the plural before a hamzat
    al-waṣl: at a stop the mīm is sākin and the hāʾ is read as before a sākin (wafi 51-52: Ḥamzah's عليهم with ḍamm in both
    states, Ḥamzah's and al-Kisāʾī's ḍamm before a sākin in waṣl only, Abū ʿAmr's kasr of the mīm in waṣl only). The yāʾ
    al-iḍāfah, and every key the word is asked, with a word after it and with none: engine/tests/stops.rs."""

    def test_read_joined_and_not_at_a_stop(self):
        for rawi, slot, key in SAMPLE:
            self.assertIsNotNone(rule(words(rawi, slot, False)[slot], key), (rawi, slot))
            self.assertIsNone(rule(stopped(rawi, slot), key), (rawi, slot))

    def test_the_next_word_is_not_doubled(self):
        """Khalaf at 2:7:9-10: the wāw doubled read on, and not where he starts on it after a stop."""
        joined = words("khalaf_an_hamzah", "2:7:9-2:7:10", False)["2:7:10"].text
        started = mushaf().starts("khalaf_an_hamzah", "2:7:10")[0]["text"]
        self.assertIn(SHADDA, letters(joined)[0])
        self.assertNotIn(SHADDA, letters(started)[0])


@needs.sources
class TheVersesLastWord(unittest.TestCase):
    """A verse's last word is written before the rāwī's own next word, not Ḥafṣ's, as it is where the passage reads on: the
    tanwīn of 9:106:12 (KFGQPC's Warsh and Qālūn write it so) and the maddah of 20:30:2 (Ibn ʿĀmir's print, p. 313)."""
    PLACES = (("9:106:12", "9:106-107", NO_WAW), ("20:30:2", "20:30-31", QAT))

    def wrong(self, m) -> set[tuple[str, str]]:
        """Who has at the verse's end another text than where he reads on, or Ḥafṣ's there."""
        hafs = {s: stopped("hafs", s).text for s, _, _ in self.PLACES}
        return {(r, s) for s, on, ruwat in self.PLACES for r in ruwat
                if not (stopped(r, s, m).text == words(r, on)[s].text != hafs[s])}

    def test_before_his_own_next_word(self):
        self.assertEqual(self.wrong(mushaf()), set())

    def test_after_surah_105(self):
        """106:1:1 has no badal for those who read no yāʾ or no hamzah in it (wafi 381, idah 393)."""
        for r in (*QAT, "ibn_wardan", "ibn_jammaz"):
            self.assertNotIn("badal", mushaf().choices(r, "105", False), r)
        self.assertIn("badal", mushaf().choices("warsh", "105", False))

    def test_hafs_word_after_it_is_seen(self):
        """The broken input: the next word is Ḥafṣ's for all of them."""
        def as_hafs(slot):
            def edit(doc):
                gs = doc[slot]["groups"]
                hafs = next(g for g in gs if "hafs" in g["readers"])
                for g in gs:
                    g["text"] = hafs["text"]
            return edit
        with planted({"farsh_text/009.yaml": as_hafs("9:107:1"), "farsh_text/020.yaml": as_hafs("20:31:1")}) as m:
            self.assertEqual(self.wrong(m), {(r, s) for s, _, ruwat in self.PLACES for r in ruwat})


@needs.sources
class StopAsWasl(unittest.TestCase):
    """A stop on a word with a sākin hamzah inside it is read as in waṣl. Warsh changes the sākin hamzah that is the word's fāʾ
    "in waṣl and waqf", the īwāʾ words excepted (wafi 99); al-Sūsī's excepted kinds keep the hamzah as the other readers do
    (wafi 100-101); Abū Jaʿfar's sākin hamzah at a stop, his exceptions with it (idah 102-103); budur 17 "وصلا ووقفا". A
    hamzah vowelled in waṣl, sākin only at the stop, is not of these (idah 103: Abū Jaʿfar keeps it). Every spine word with a
    sākin hamzah after its first letter is read, for each of the four."""

    def test_the_four(self):
        slots = [s for s, w in spine().items() if any(set(c) & HAMZ and set(c) & SUKUN for c in letters(w)[1:])]
        self.assertGreater(len(slots), 1000)
        for r in FOUR:
            self.assertEqual(differ(r, slots), [], r)

    def test_their_exceptions(self):
        """Warsh's īwāʾ word (79:39) and his lām (2:33:3), al-Sūsī's jazm (4:133:2), one of his five kinds (19:74:9) and
        2:33:3, Abū Jaʿfar's exception (2:33:3): the hamzah kept at a stop too. The broken input is Ḥamzah, who changes at
        the stop alone each of these he keeps in waṣl."""
        for r, slots in (("warsh", ("79:39:4", "2:33:3")), ("susi", ("4:133:2", "19:74:9", "2:33:3")), ("ibn_wardan", ("2:33:3",))):
            for s in slots:
                self.assertEqual({kept(r, s, True), kept(r, s, False)}, {kept("hafs", s, True)}, (r, s))
        slots = ["79:39:4", "2:33:3", "4:133:2", "19:74:9"]
        self.assertEqual(differ("khallad", slots), slots)

    def test_the_listed_ibdal_of_others(self):
        """الذئب 12:13 for al-Kisāʾī's two (wafi 102) and Khalaf al-ʿĀshir's (idah 115), لؤلؤ 22:23 for Shuʿbah (wafi 102):
        ibdāl at a stop as in waṣl."""
        for r, s in (("duri_kisai", "12:13:10"), ("abul_harith", "12:13:10"), ("ishaq", "12:13:10"), ("idris", "12:13:10"),
                     ("shuba", "22:23:19")):
            self.assertEqual(kept(r, s, True), kept(r, s, False), r)
            self.assertLess(kept(r, s, True), kept("hafs", s, True), r)


class HaOfSaktInWasl(unittest.TestCase):
    """Yaʿqūb drops the hāʾ of sakt in waṣl at 69:19, 69:20, 69:25, 69:26 (idah 153)."""

    def test_ha_of_sakt_dropped_in_wasl(self):
        zero = "۠"
        for s in ("69:19:9", "69:20:5", "69:25:10", "69:26:4", "69:28:4"):
            for r in YAQUB:
                self.assertIn(zero, word_of(r, s, stop=False).text, (r, s))
            for r in ABU_JAFAR + KHALAF + ("hafs",):
                self.assertNotIn(zero, word_of(r, s, stop=False).text, (r, s))

    def test_the_sakt_sign_of_maliyah_is_where_its_ha_is_read(self):
        """69:28:4 (2026-12-31; wafi 372, idah 152): the four who drop the hāʾ when they join have no sign of the sakt there; at a
        stop they read it, and it is written as the others' is."""
        sakt, s = "\u06dc", "69:28:4"
        for r in YAQUB + ("khalaf_an_hamzah", "khallad"):
            self.assertNotIn(sakt, word_of(r, s, stop=False).text, r)
            self.assertEqual(word_of(r, s, stop=True).text, word_of("hafs", s, stop=True).text, r)
        self.assertIn(sakt, word_of("hafs", s, stop=True).text)


if __name__ == "__main__":
    unittest.main()
