"""The idghām ṣaghīr, the agreed merge of two like or near letters across words, the merge of رؤيا, and the ḍabṭ of the nūn
sākinah and the tanwīn. The pairs no āyah has: engine/tests/patterns.rs."""
import re
import unicodedata
import unittest

from mushaf_core.text import DAMMA, FATHA, KASRA, SHADDA, SUKUN, TANWIN, letters

from . import needs
from .needs import sources
from .shared import (ABU_JAFAR, KHALAF, YAQUB, joined_word, mushaf as m, mushaf, planted, rule, stopped, word,
                     word_nfc, word_of, words, wujuh_by_cat)


# (slot, ruwāt who merge, ruwāt who show), each read on its page
CLASSES = [
    ("2:166:1", ["susi", "hisham", "khalaf_an_hamzah", "khallad", "ishaq"], ["warsh", "ibn_dhakwan", "hafs", "rawh"]),  # wafi 130, idah 127-128
    ("15:52:1", ["ibn_dhakwan", "khalaf_an_hamzah", "idris"], ["hafs", "ibn_wardan"]),  # wafi 130
    ("2:125:1", ["duri_abuamr", "hisham"], ["khallad", "duri_kisai", "khalaf_an_hamzah", "ishaq"]),  # wafi 130
    ("8:48:1", ["khallad", "abul_harith"], ["khalaf_an_hamzah", "ibn_dhakwan", "idris"]),  # wafi 130, idah 128
    ("2:108:15", ["warsh", "ibn_dhakwan", "idris"], ["qalun", "ibn_wardan", "ruways"]),  # wafi 131, idah 127-128
    ("7:179:1", ["ibn_dhakwan", "susi"], ["warsh", "hafs"]),  # wafi 131
    ("12:30:11", ["hisham", "khallad"], ["ibn_dhakwan", "warsh"]),  # wafi 131
    ("26:141:1", ["ibn_dhakwan", "khalaf_an_hamzah"], ["warsh", "ishaq"]),  # wafi 132, idah 128
    ("21:11:5", ["warsh", "hisham", "idris"], ["qalun", "ibn_jammaz"]),  # wafi 132, idah 127
    ("4:56:9", ["duri_kisai", "ishaq"], ["hisham", "ibn_dhakwan", "warsh"]),  # wafi 132
    ("83:36:1", ["khalaf_an_hamzah", "duri_kisai", "hisham"], ["susi", "ishaq"]),  # wafi 133, idah 128
    ("2:170:9", ["duri_kisai"], ["hisham", "khalaf_an_hamzah", "susi"]),  # wafi 133
    ("48:12:1", ["hisham", "abul_harith"], ["khallad", "warsh"]),  # wafi 133
    ("2:58:16", ["susi", "duri_abuamr"], ["warsh", "rawh", "ishaq"]),  # wafi 136, idah 130
    ("19:27:7", ["susi", "duri_abuamr"], ["qalun", "hafs"]),  # لقد جئت, wafi 131 (KFGQPC's al-Sūsī and al-Dūrī print it merged)
]


def read(rawi, slot, m=None, stop=None, choice=None):
    """The slot's āyah and the next, for a pair over two āyāt."""
    su, ay, _ = slot.split(":")
    return list(words(rawi, f"{su}:{ay}-{int(ay) + 1}", stop, m, **(choice or {})).values())


def pair(rawi, slot, choice=None, m=None):
    """The rāwī's first word at `slot` and the word after it."""
    ws = read(rawi, slot, m, False, choice)
    i = next(k for k, w in enumerate(ws) if w.slot == slot)
    return ws[i].text, ws[i + 1].text


def merged(rawi, slot, **kw) -> bool:
    """The first word's last letter has lost its sukūn and the next word's first letter has a shaddah."""
    a, b = pair(rawi, slot, **kw)
    first, last = letters(b)[0], letters(a)[-1]
    if (SUKUN in last) == (SHADDA in first):
        raise AssertionError(f"{rawi} {slot}: half merged: {a} {b}")
    return SHADDA in first


def cats(rawi, slot, m=None):
    w = next(w for w in read(rawi, slot, m) if w.slot == slot)
    return {r.cat: list(r.wujuh) for r in w.rules}


TABLE = "statements/saghir_letters.yaml"


def without_pair(*pair):
    """The planted fault: the table without one of its named pairs."""
    return planted({TABLE: lambda t: t["named"]["pairs"].remove(list(pair))})


def doubled(text: str) -> bool:
    return SHADDA in letters(text)[0]


RAF = ("bazzi", "qunbul", "shuba", "hisham", "ibn_dhakwan")


def texts(rawi: str, slots: tuple, stop: bool = False, m=None) -> list[str]:
    """The words from the first of `slots` to the last as the rāwī reads them, joined to what follows but at a `stop`."""
    return [w.text for w in words(rawi, f"{slots[0]}-{slots[-1]}", stop, m).values()]


def vowelled_end(text: str) -> bool:
    return bool(set(letters(text)[-1][1:]) & {FATHA, DAMMA, KASRA})


KEEP = ("hafs", "susi", "duri_abuamr", "warsh", "qalun", "khalaf_an_hamzah")
SUKUNS = (SUKUN, "ْ")


def sakin_end(text: str) -> bool:
    return bool(set(letters(text)[-1][1:]) & set(SUKUNS))


def bare_end(text: str) -> bool:
    return len(letters(text)[-1]) == 1


def without(part: str):
    """The planted fault: the letter table without the rows of one of its parts."""
    return planted({"statements/saghir_letters.yaml": lambda t: {**t, part: []}})


YA, DOUBLING, SMALL_WAW = "ي", "ّ", "ۥ"
SLOTS = ("12:5:5", "12:43:20", "12:43:23", "12:100:12", "17:60:10", "37:105:3", "48:27:5")
BOTH = ("ibn_wardan", "ibn_jammaz")


def ruya_merged(text: str, hafs: str) -> bool:
    """`text` is Ḥafṣ's word with its hamzah and sukūn gone and the yāʾ after them doubled."""
    cut = "ء" + SUKUN + YA
    k = hafs.index(cut)
    want = hafs[:k] + YA + DOUBLING + hafs[k + len(cut):]
    return text.replace("ٓ", "") == want.replace("ٓ", "")   # (the munfaṣil's madd sign at 37:105:3)


def not_the_spine(ref, m=None):
    return [w.slot for w in (m or mushaf()).read("hafs", ref) if w.text != w.hafs]


def end_signs(text: str) -> set:
    """The marks of the last letter but the alif of a fatḥ tanwīn."""
    cls = letters(text)
    return set(cls[-2 if cls[-1] in ("ا", "ى") else -1][1:])


SMALL_MIM = {"\u06e2", "\u06ed"}
MARKS = re.compile("[ً-ٰٟۖ-ۭـ]")


@sources
class SaghirClasses(unittest.TestCase):
    """The classes of the idghām ṣaghīr across two words (data/statements/saghir_letters.yaml and idgham_saghir.yaml; wafi
    129-137, idah 125-131): إذ، قد، the feminine tāʾ، هل وبل، the sākin rāʾ before lām merge for the ruwāt the pages name
    and are shown by the others; a letter outside the class, a stop, or a class taken out of the table does not merge."""

    def test_who_merges_and_who_shows(self):
        for slot, yes, no in CLASSES:
            for r in yes:
                with self.subTest(slot=slot, rawi=r):
                    self.assertTrue(merged(r, slot))
            for r in no:
                with self.subTest(slot=slot, rawi=r):
                    self.assertFalse(merged(r, slot))

    def test_the_key_of_each_class(self):
        for slot, key in (("33:37:1", "idgham_idh_ta"), ("2:108:15", "idgham_qad_dad_za"), ("67:5:1", "idgham_qad_dhal_zay"),
                          ("21:11:5", "idgham_taa_za"), ("69:8:1", "idgham_hal_bal_ta"), ("52:48:1", "idgham_ra_lam")):
            self.assertIn(key, cats("hafs", slot), slot)

    def test_khulf_is_a_choice_default_first(self):
        """al-Dūrī ʿan Abī ʿAmr's rāʾ before lām: idghām, then iẓhār (wafi 136)."""
        self.assertEqual(cats("duri_abuamr", "2:58:16")["idgham_ra_lam"], ["idgham", "izhar"])
        self.assertEqual(cats("susi", "2:58:16")["idgham_ra_lam"], ["idgham"])
        self.assertFalse(merged("duri_abuamr", "2:58:16", choice={"idgham_ra_lam": "izhar"}))

    def test_a_letter_outside_the_class_and_a_stop_do_not_merge(self):
        self.assertFalse(merged("susi", "2:133:4"))         # إذ حضر: ح is not a letter of إذ
        self.assertFalse(merged("duri_kisai", "2:135:8"))   # بل ملة: م is not a letter of بل
        joined, at_stop = words("susi", "2:166:1-2:166:2")["2:166:1"], words("susi", "2:166:1", True)["2:166:1"]
        self.assertEqual([r.cat for r in joined.rules], ["idgham_idh_ta"])
        self.assertEqual((at_stop.rules, at_stop.text), ([], at_stop.hafs))   # a stop after إذ

    def test_a_class_taken_out_of_the_table_is_seen(self):
        def edit(t):
            t["classes"] = [c for c in t["classes"] if c["id"] != "qad"]
        with planted({TABLE: edit}) as m:
            self.assertNotIn("idgham_qad_dad_za", cats("warsh", "2:108:15", m))
            self.assertFalse(merged("warsh", "2:108:15", m=m))
            self.assertTrue(merged("susi", "2:166:1", m=m))   # (the other classes stand)


@sources
class Listed(unittest.TestCase):
    """The listed places override the class."""

    def test_places_that_override_the_class(self):
        self.assertFalse(merged("hisham", "38:24:2"))       # لقد ظلمك, wafi 131
        self.assertFalse(merged("hisham", "22:40:18"))      # لهدمت صوامع, wafi 132
        self.assertTrue(merged("hisham", "4:90:11"))        # حصرت صدورهم, wafi 132
        self.assertFalse(merged("hisham", "13:16:25"))      # هل تستوي, wafi 133
        self.assertTrue(merged("hisham", "5:59:4"))
        self.assertTrue(merged("susi", "67:3:15"))          # هل ترى, wafi 133
        self.assertTrue(merged("duri_abuamr", "69:8:1"))
        self.assertFalse(merged("susi", "5:59:4"))
        self.assertFalse(merged("ruways", "67:3:15"))       # idah 128-129

    def test_khulf_at_a_place(self):
        self.assertEqual(cats("ibn_dhakwan", "67:5:1")["idgham_qad_dhal_zay"], ["idgham", "izhar"])   # wafi 131
        self.assertEqual(cats("khallad", "4:155:14")["idgham_hal_bal_za_zay_tah"], ["izhar", "idgham"])  # wafi 133-134
        self.assertEqual(cats("khalaf_an_hamzah", "4:155:14")["idgham_hal_bal_za_zay_tah"], ["izhar"])
        self.assertTrue(merged("ibn_dhakwan", "67:5:1"))
        self.assertFalse(merged("ibn_dhakwan", "67:5:1", choice={"idgham_qad_dhal_zay@67:5:1": "izhar"}))
        self.assertTrue(merged("khallad", "4:155:14", choice={"idgham_hal_bal_za_zay_tah@4:155:14": "idgham"}))

    def test_wajabat_junubuha(self):
        """22:36, Ibn Dhakwān: the iẓhār alone, the reported khulf not read (2026-12-27; wafi 132; budur 215; ghayth-1 192). The
        planted twin: a statement with the idghām for the place offers it again."""
        key = "idgham_taa_jim_zay_sin"

        def offered(m) -> dict:
            return {k: list(v) for k, v in m.choices("ibn_dhakwan", "22:36").items() if k.split("@")[0] == key}
        self.assertEqual(cats("ibn_dhakwan", "22:36:16")[key], ["izhar"])
        self.assertEqual(offered(m()), {key: ["izhar"]})
        self.assertFalse(merged("ibn_dhakwan", "22:36:16"))
        khulf = {"id": "{key}@{place}", "rule": "table:idgham_saghir", "kind": "listed", "cite": ["wafi 132"],
                 "values": {"ibn_dhakwan": ["izhar", "idgham"]}, "where": {"place": ["22:36:16", "22:36:17"]}}
        with planted({"statements/idgham_saghir.yaml": lambda rows: rows.append(khulf)}) as p:
            self.assertEqual(offered(p), {f"{key}@22:36:16": ["izhar", "idgham"]})


@sources
class Named(unittest.TestCase):
    """The named pairs merge only at their places."""

    def test_the_named_pairs(self):
        self.assertTrue(merged("khalaf_an_hamzah", "3:145:12"))   # يرد ثواب, wafi 137, idah 130
        self.assertTrue(merged("ishaq", "3:145:18"))
        self.assertFalse(merged("ruways", "3:145:12"))
        self.assertFalse(merged("hafs", "3:145:12"))
        self.assertTrue(merged("khallad", "4:74:17"))             # يغلب فسوف, wafi 135
        self.assertFalse(merged("ruways", "4:74:17"))             # idah 129
        self.assertTrue(merged("abul_harith", "2:231:16"))        # يفعل ذلك, wafi 135-136
        self.assertFalse(merged("duri_kisai", "2:231:16"))
        self.assertTrue(merged("duri_kisai", "34:9:14"))          # نخسف بهم, wafi 136
        self.assertTrue(merged("qalun", "2:284:21"))              # يعذب من (jazm), wafi 137
        self.assertFalse(merged("warsh", "2:284:21"))

    def test_the_pairs_hafs_text_merges(self):
        """اركب معنا and يلهث ذلك are merged in Ḥafṣ's text, and of the named pairs they alone: his reading is his text, and
        the ruwāt who show read the bāʾ and the thāʾ with their sukūn (wafi 137)."""
        from mushaf_core.spine import words as spine
        from mushaf_model.statements import meta
        w, places = spine(), meta("tags")["saghir_pair"]
        after = dict(zip(w, list(w)[1:]))
        self.assertEqual([s for s in places if after[s] in places and SHADDA in letters(w[after[s]])[0]], ["7:176:20", "11:42:14"])
        for s in ("11:42:14", "7:176:20"):
            self.assertEqual(pair("hafs", s), (w[s], w[after[s]]))
        self.assertTrue(merged("qunbul", "11:42:14"))
        self.assertFalse(merged("warsh", "11:42:14"))
        self.assertFalse(merged("bazzi", "11:42:14"))             # iẓhār first, then idghām
        # Qālūn: idghām first at both (ruled 2026-12-12, his KFGQPC print; wafi 137, budur 127, 156 give both)
        self.assertTrue(merged("qalun", "11:42:14"))
        self.assertTrue(merged("qalun", "7:176:20"))
        self.assertEqual(cats("qalun", "7:176:20")["idgham_saghir"], ["idgham", "izhar"])
        self.assertFalse(merged("qalun", "11:42:14", choice={"idgham_saghir@11:42:14": "izhar"}))
        self.assertFalse(merged("warsh", "7:176:20"))
        self.assertTrue(merged("susi", "7:176:20"))

    def test_the_pair_needs_its_place(self):
        """A named pair merges only where both words are listed (saghir_pair): يفعل ذلك with the lām marfūʿ (2:85)
        has no sākin, and a pair the classes do not have elsewhere is not merged."""
        a, b = pair("abul_harith", "2:85:31")
        self.assertNotIn(SHADDA, letters(b)[0])
        self.assertIn("idgham_saghir", cats("abul_harith", "2:231:16"))
        with planted({"statements/tags.yaml": lambda t: t["saghir_pair"].remove("2:231:16")}) as m:   # (off the list)
            self.assertNotIn("idgham_saghir", cats("abul_harith", "2:231:16", m))
            self.assertFalse(merged("abul_harith", "2:231:16", m=m))


@sources
class Maliyah(unittest.TestCase):
    """ماليه هلك 69:28-29: sakt with iẓhār, or idghām (wafi 135; budur 326; idah 152); the default as KFGQPC prints it
    for its eight, sakt for the others (ruled 2026-12-12); Warsh sakt first (2026-12-26). Ḥamzah's and Yaʿqūb's hāʾ is not read in waṣl: no site."""

    SAKT = "\u06dc"

    def test_the_default_per_rawi(self):
        for r in ("qalun", "duri_abuamr", "susi"):
            with self.subTest(rawi=r):
                self.assertTrue(merged(r, "69:28:4"))
                self.assertNotIn(self.SAKT, pair(r, "69:28:4")[0])
        for r in ("warsh", "hafs", "shuba", "bazzi", "qunbul", "hisham", "ibn_dhakwan", "abul_harith", "duri_kisai",
                  "ibn_wardan", "ibn_jammaz", "ishaq", "idris"):
            with self.subTest(rawi=r):
                self.assertFalse(merged(r, "69:28:4"))
                self.assertIn(self.SAKT, pair(r, "69:28:4")[0])
        from mushaf_core.spine import words as spine
        self.assertEqual(pair("hafs", "69:28:4"), (spine()["69:28:4"], spine()["69:29:1"]))
        for r in ("khalaf_an_hamzah", "khallad", "ruways", "rawh"):
            with self.subTest(rawi=r):
                self.assertNotIn("idgham_saghir", cats(r, "69:28:4"))

    def test_the_second_wajh(self):
        self.assertEqual(cats("hafs", "69:28:4")["idgham_saghir"], ["izhar", "idgham"])
        self.assertEqual(cats("warsh", "69:28:4")["idgham_saghir"], ["izhar", "idgham"])
        a, b = pair("hafs", "69:28:4", choice={"idgham_saghir@69:28:4": "idgham"})
        self.assertTrue(merged("hafs", "69:28:4", choice={"idgham_saghir@69:28:4": "idgham"}))
        self.assertNotIn(self.SAKT, a)
        a, b = pair("warsh", "69:28:4", choice={"idgham_saghir@69:28:4": "izhar"})
        self.assertIn(self.SAKT, a)
        self.assertNotIn(SHADDA, letters(b)[0])

    def test_a_pair_taken_out_of_the_table_is_seen(self):
        with without_pair("ه", "ه") as m:
            self.assertNotIn("idgham_saghir", cats("qalun", "69:28:4", m))
            self.assertFalse(merged("qalun", "69:28:4", m=m))
        with without_pair("ب", "م") as m:
            self.assertNotIn("idgham_saghir", cats("qalun", "11:42:14", m))
            self.assertIn("idgham_saghir", cats("qalun", "7:176:20", m))   # (the thāʾ's pair stands)


class Unmerged(unittest.TestCase):
    """The agreed idghām of two like letters across words (wafi 134-135), where a reading's word before ends otherwise than
    Ḥafṣ's. Ḥafṣ's text writes the merge (the next word's first letter doubled); where the reading's word before ends
    vowelled, nothing merges and the doubling goes: 25:10:15 read with rafʿ by Ibn Kathīr, Shuʿbah and Ibn ʿĀmir (wafi 330),
    so 25:10:16 is not doubled (al-Bazzī's print and ʿĀṣim's print with Shuʿbah in the margin, p. 360); al-Sūsī reads it jazm
    and keeps the merge, and his idghām kabīr of the word after stays."""
    SLOTS = ("25:10:15", "25:10:16", "25:10:17")

    def test_the_spine_merges(self):
        self.assertTrue(doubled(word("hafs", self.SLOTS[1]).hafs))

    def test_rafa_leaves_the_next_word_undoubled(self):
        for r in RAF:
            a, b, _ = texts(r, self.SLOTS)
            self.assertTrue(vowelled_end(a), r)
            self.assertFalse(doubled(b), r)

    def test_jazm_keeps_the_merge(self):
        for r in KEEP:
            a, b, _ = texts(r, self.SLOTS)
            self.assertFalse(vowelled_end(a), r)
            self.assertTrue(doubled(b), r)

    def test_susi_kabir_after_it_stays(self):
        _, _, c = texts("susi", self.SLOTS)
        self.assertTrue(doubled(c))

    def test_in_the_whole_ayah(self):
        for r in RAF:
            self.assertFalse(doubled(word(r, self.SLOTS[1]).text), r)
        self.assertTrue(doubled(word("susi", self.SLOTS[1]).text))


class Mithlayn(unittest.TestCase):
    """Where the word before ends sākin on the same letter, the merge is written: Abū Jaʿfar's 20:39:20 (idah 309, its note 4)
    into 20:39:21."""
    SLOTS = ("20:39:20", "20:39:21")

    def test_sakin_merges(self):
        for r in ABU_JAFAR:
            a, b = texts(r, self.SLOTS)
            self.assertFalse(sakin_end(a), r)
            self.assertTrue(doubled(b), r)

    def test_others_unchanged(self):
        for r in ("hafs", "ruways"):
            a, b = texts(r, self.SLOTS)
            self.assertTrue(vowelled_end(a), r)
            self.assertFalse(doubled(b), r)

    def test_hamzah_word_left(self):
        """65:4:1's yāʾ put for a hamzah, sākin before a yāʾ, keeps its izhār (wafi 58 gives both; not taken here)."""
        for r in ("bazzi", "duri_abuamr", "susi"):
            a, b = texts(r, ("65:4:1", "65:4:2"))
            self.assertTrue(sakin_end(a), r)
            self.assertFalse(doubled(b), r)


class AgreedPairs(unittest.TestCase):
    """The near pairs wafi 134 names (saghir_letters.yaml `agreed`), where a rāwī's own word makes one: the lām of the
    imperative (21:4:1, 21:112:1, wafi 322) and of 83:14:2 (wafi 310, without Ḥafṣ's sakt) into the rāʾ, and the tāʾ of 4:81:7
    into the ṭāʾ for those who merge it (wafi 247, idah 69)."""
    KUFANS = ("khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ishaq", "idris")
    # (the first word, the second): who does not merge (he reads otherwise, or has the sakt)
    PLACES = {("21:4:1", "21:4:2"): ("hafs", *KUFANS),
              ("21:112:1", "21:112:2"): ("hafs",),
              ("83:14:2", "83:14:3"): ("hafs",),
              ("4:81:7", "4:81:8"): ("qalun", "warsh", "bazzi", "qunbul", "hisham", "ibn_dhakwan", "shuba", "hafs", "abul_harith",
                                     "duri_kisai", "ibn_wardan", "ibn_jammaz", "ruways", "rawh", "ishaq", "idris")}

    def each(self):
        from mushaf_core.ruwat import RUWAT
        for slots, apart in self.PLACES.items():
            for r in RUWAT:
                yield slots, r, r not in apart

    def test_the_merge_is_written(self):
        for slots, r, merges in self.each():
            a, b = texts(r, slots)
            self.assertEqual((bare_end(a), doubled(b)), (merges, merges), (r, slots))

    def test_in_the_whole_ayah(self):
        for slots, r, merges in self.each():
            if r in ("hafs", "warsh", "duri_abuamr", "khallad", "ibn_wardan", "ruways", "ishaq"):
                self.assertEqual(doubled(word(r, slots[1]).text), merges, (r, slots))

    def test_a_stop_or_a_start_does_not_merge(self):
        for slots, r, merges in self.each():
            if slots[0] == "21:112:1" and r in ("ibn_wardan", "ibn_jammaz"):
                continue   # (his farsh text of 21:112:2 carries the shaddah itself)
            self.assertFalse(doubled(texts(r, slots[1:])[0]), (r, slots))
        self.assertTrue(sakin_end(texts("warsh", ("83:14:2",), stop=True)[0]))

    def test_hafs_keeps_his_sakt(self):
        a, b = texts("hafs", ("83:14:2", "83:14:3"))
        self.assertIn("\u06dc", a)
        self.assertFalse(bare_end(a) or doubled(b))

    def test_the_ha_of_69_28_is_left_to_its_own_entry(self):
        """Its two wujūh are a statement's (wafi 135): the agreed merge does not reach it."""
        for r in ("hafs", "bazzi", "ibn_wardan", "ruways"):
            self.assertFalse(doubled(texts(r, ("69:28:4", "69:29:1"))[1]), r)

    def test_a_madd_letter_does_not_merge(self):
        """4:127:13-14 (في يتامى), one of the page's own examples (wafi 135)."""
        for r in ("hafs", "warsh", "ruways"):
            self.assertFalse(doubled(texts(r, ("4:127:13", "4:127:14"))[1]), r)

    def test_broken_input_caught(self):
        with without("agreed") as m:
            for slots, r, merges in self.each():
                if merges and not (slots[0] == "21:112:1" and r in ("ibn_wardan", "ibn_jammaz")):
                    self.assertFalse(doubled(texts(r, slots, m=m)[1]), (r, slots))


class OpeningMerges(unittest.TestCase):
    """An opening's last letter merges into the next word's first where its statement says so (`openings`): the dāl of the ṣād's
    name at 19:1:1 into 19:2:1 (wafi 137, idah 131)."""
    SLOTS = ("19:1:1", "19:2:1")
    IZHAR = ("qalun", "warsh", "bazzi", "qunbul", "shuba", "hafs", "ibn_wardan", "ibn_jammaz", "ruways", "rawh")

    def test_the_dhal_is_doubled(self):
        from mushaf_core.ruwat import RUWAT
        for r in RUWAT:
            self.assertEqual(doubled(texts(r, self.SLOTS)[1]), r not in self.IZHAR, r)

    def test_a_stop_or_a_start_does_not_merge(self):
        for r in ("susi", "hisham", "idris"):
            self.assertFalse(doubled(texts(r, self.SLOTS[1:])[0]), r)

    def test_other_openings_are_left(self):
        """36:1-2 and 68:1: a merge with its ghunnah into the wāw, drawn with no shaddah (2:8:4's convention)."""
        for slots in (("36:1:1", "36:2:1"), ("68:1:1", "68:1:2")):
            for r in ("hisham", "warsh", "duri_kisai", "ruways"):
                self.assertFalse(doubled(texts(r, slots)[1]), (r, slots))

    def test_broken_input_caught(self):
        with without("openings") as m:
            self.assertFalse(doubled(texts("susi", self.SLOTS, m=m)[1]))


@needs.sources
class FirstLetterGuard(unittest.TestCase):
    """The first letter's shaddah against KFGQPC's print."""

    def test_the_engine_agrees(self):
        from checks import api as A
        from mushaf_model.api import Mushaf
        r = A.check("warsh", 83, Mushaf())
        self.assertEqual(r.get("first_differ", 0), 0)

    def test_a_lost_shaddah_is_reported(self):
        """The planted fault: the merge not written (83:14:3), the guard names the word; the key alone does not."""
        from checks import api as A
        from mushaf_model.api import Mushaf

        class Lost(Mushaf):
            def read(self, *a, **k):
                out = super().read(*a, **k)
                for w in out:
                    if w.slot == "83:14:3":
                        w.text = w.text.replace(SHADDA, "", 1)
                return out

            def candidates(self, *a, **k):   # (the texts the comparison is made with are the engine's own, not `read`'s)
                out = super().candidates(*a, **k)
                out["83:14:3"] = {t.replace(SHADDA, "", 1) for t in out["83:14:3"]}
                return out
        r = A.check("warsh", 83, Lost())
        self.assertEqual((r["first_differ"], [x[1] for x in r["rows"] if "first letter" in x[3]]), (1, ["83:14:3"]))

    def test_the_two_prints_convention(self):
        """A wāw or yāʾ after a nūn or tanwīn is Warsh's and Qālūn's print only, and no other letter or word before."""
        from checks.kfgqpc import nun_shaddah
        waw, ra = "و" + SHADDA + FATHA, "ر" + SHADDA + FATHA
        for before in ("من", "منْ", "ا" + "\u064b", "ة" + "\u065e"):
            self.assertTrue(nun_shaddah("warsh", before, waw))
            self.assertFalse(nun_shaddah("susi", before, waw))
            self.assertFalse(nun_shaddah("warsh", before, ra))
        for before in ("قل", "من" + FATHA):
            self.assertFalse(nun_shaddah("warsh", before, waw))


class Ruya(unittest.TestCase):
    """Abū Jaʿfar's رؤيا in all seven places: the sākin hamzah made a wāw, the wāw a yāʾ, merged into the yāʾ after it (idah
    104: every form of the word, with and without the article; budur 160, 187; his print p236, 240, 247, 288, 450, 514):
    `ibdal_idgham`, in waṣl and at a stop. al-Sūsī keeps the wāw apart (budur 160, 187). تؤوي 33:51:5 and تؤويه 70:13:3 are
    not merged (idah 104). No Arabic word is typed here: words come from the spine and the engine."""

    def test_every_place_of_the_word(self):
        """SLOTS are all the words of the muṣḥaf written rāʾ, ḍammah, hamzah on the line, sukūn, yāʾ."""
        import re
        got = [w.slot for su in range(1, 115) for w in m().read("hafs", str(su))
               if re.search("ر[ُّ]+ء" + SUKUN + YA, w.text)]
        self.assertEqual(tuple(got), SLOTS)

    def test_merged(self):
        for r in BOTH:
            for s in SLOTS:
                w = word_of(r, s)
                self.assertTrue(ruya_merged(w.text, w.hafs), (r, s))
                self.assertEqual(rule(w, "ibdal_sakin_ayn").chosen, "ibdal_idgham", (r, s))

    def test_merged_at_a_stop(self):
        for r in BOTH:
            for s in SLOTS:
                text = stopped(r, s).text
                self.assertIn(YA + DOUBLING, text, (r, s))
                self.assertNotIn("ء", text, (r, s))

    def test_the_old_reading_is_caught(self):
        """The broken input: al-Sūsī's reading, the wāw kept, is what Abū Jaʿfar's must not be."""
        for s in SLOTS:
            w = word_of("susi", s)
            self.assertIn(SMALL_WAW, w.text, s)
            self.assertFalse(ruya_merged(w.text, w.hafs), s)

    def test_the_iwa_words_are_not_merged(self):
        for r in BOTH:
            for s in ("33:51:5", "70:13:3"):
                got = [x.chosen for x in word_of(r, s).rules if x.cat.startswith("ibdal_sakin")]
                self.assertEqual(got, ["ibdal"], (r, s))


@sources
class Dabt(unittest.TestCase):
    """The ḍabṭ of the nūn sākinah and the tanwīn (docs/usul-model.md §5.3 (a), (c), §8 "Idghām stratum"): the rule writes it
    from the next word's first letter, and Ḥafṣ's spine comes back; a sūrah's last tanwīn stands before the basmalah."""

    def test_hafs_is_the_spine(self):
        for ref in ("2:1-30", "2:105", "112", "113"):
            self.assertEqual(not_the_spine(ref), [], ref)

    def test_a_wrong_class_is_seen(self):
        """The planted fault: Ḥafṣ given ikhfāʾ before غ and خ, the nūn of 2:105:13 loses its sukūn (idah 138)."""
        def edit(rows):
            next(r for r in rows if r["rule"] == "dabt" and r["kind"] == "fixed")["values"]["hafs"] = ["ikhfa_ghayn_kha"]
        with planted({"statements/fixed.yaml": edit}) as m:
            self.assertIn("2:105:13", not_the_spine("2:105", m))

    def test_a_surahs_last_tanwin_meets_the_basmalah(self):
        """Read on into the next sūrah it takes the small mīm of the iqlāb whatever letter that opens with: the basmalah's bāʾ
        is what it meets."""
        from mushaf_core.spine import words as spine
        ks = list(spine())
        ends = [a for a, b in zip(ks, ks[1:]) if a.split(":")[0] != b.split(":")[0] and end_signs(spine()[a]) & SMALL_MIM]
        self.assertEqual(len(ends), 36)
        for s in ends:
            for r in ("hafs", "warsh"):
                self.assertTrue(end_signs(words(r, s.rpartition(":")[0], False)[s].text) & SMALL_MIM, (r, s))
        # the contrast: before the same letter as 112:4:5's (the qāf of 113:1:1) inside a sūrah, the open tanwīn
        inside = end_signs(words("hafs", "2:20:24-2:20:25")["2:20:24"].text)
        self.assertFalse(inside & SMALL_MIM)
        self.assertTrue(inside & TANWIN)


class IkhfaGhaynKha(unittest.TestCase):
    """Abū Jaʿfar's ikhfāʾ of the nūn sākinah and the tanwīn before غ and خ, in the whole Qurʾān but 17:51:15, 4:135:16 and
    5:3:12 (idah 138); Yaʿqūb and Khalaf read iẓhār there, as the seven (idah 138). The ḍabṭ is the engine's key `dabt`: the
    nūn written with no sukūn, the tanwīn open, as Ḥafṣ's ikhfāʾ is written."""
    EXCEPT = ("4:135:16", "5:3:12", "17:51:15")
    SUKUN, OPEN_DAMM = "\u06e1", "\u065e"

    @staticmethod
    def sites():
        """(slot, the word after it, kind, over an āyah's end) of every final nūn sākinah or tanwīn of Ḥafṣ's spine before
        غ or خ in the same sūrah."""
        from mushaf_core.spine import words as spine
        ws = spine()
        ks, out = list(ws), []
        for a, b in zip(ks, ks[1:]):
            end = re.search("(?:(ن\u06e1)|[\u064b-\u064d\u0656\u0657\u065e\u08f0-\u08f2][اى]?)[\u06d6-\u06db]?$", ws[a])
            if a.split(":")[0] == b.split(":")[0] and end and MARKS.sub("", ws[b])[0] in "غخ":
                out.append((a, b, "nun" if end[1] else "tanwin", a.split(":")[1] != b.split(":")[1]))
        return out

    def test_every_site_changes_and_only_for_abu_jafar(self):
        sites = self.sites()
        self.assertEqual({(k, e) for _, _, k, e in sites}, {("nun", False), ("tanwin", False), ("tanwin", True)})

        def ends(r, m=None):
            """What each site ends with: the signs of the nūn or of the tanwīn."""
            return {a: re.sub("[ء-ي]|[\u06d6-\u06db]$", "", words(r, f"{a}-{b}", m=m)[a].text)[-1:] for a, b, _, _ in sites}
        hafs = ends("hafs")
        self.assertEqual({hafs[a] for a, _, k, _ in sites if k == "nun"}, {self.SUKUN})
        same = {r: [a for a, e in ends(r).items() if e == hafs[a]] for r in ABU_JAFAR + ("qalun",)}
        self.assertEqual(same, {"ibn_wardan": ["4:135:16"], "ibn_jammaz": ["4:135:16"], "qalun": list(hafs)})

        # broken input: the value of the other eighteen draws no ikhfāʾ there
        def as_hafs(rows):
            next(x for x in rows if x["rule"] == "dabt" and x["kind"] == "fixed")["values"].pop("ibn_wardan")
        with planted({"statements/fixed.yaml": as_hafs}) as m:
            self.assertEqual(ends("ibn_wardan", m), hafs)

    def test_readings(self):
        for r in ABU_JAFAR:
            self.assertNotIn(self.SUKUN, word_of(r, "2:105:13").text, r)        # nūn across words, before خ
            self.assertIn(self.OPEN_DAMM, word_of(r, "56:2:3").text, r)         # tanwīn over an āyah's end, as the print
            for s in self.EXCEPT:
                self.assertIn(self.SUKUN, word_of(r, s).text, (r, s))
        for r in YAQUB + KHALAF + ("hafs", "qalun"):
            self.assertIn(self.SUKUN, word_of(r, "2:105:13").text, r)
            self.assertNotIn(self.OPEN_DAMM, word_of(r, "56:2:3").text, r)

    def test_statements(self):
        from mushaf_core.ruwat import RUWAT
        from mushaf_model import statements as ST
        st = ST.load()
        for r in RUWAT:
            want = "ikhfa_ghayn_kha" if r in ABU_JAFAR else "hafs"
            self.assertEqual(st.resolve(r, "dabt", "2:105:13").values, [want], r)
            for s in self.EXCEPT:
                self.assertEqual(st.resolve(r, "dabt", s).values, ["hafs"], (r, s))

    def test_the_rule_is_named(self):
        """The word's rules name the ikhfāʾ where it is read joined (ruled 2026-12-26; idah 138), on the nūn or the letter of the
        tanwīn (the maintainer, 2026-12-29: the page colours it, as the IndoPak script writes that nūn as any other)."""
        def named(r, s, stop=False, m=None, marks=False):
            ref = f"{s.rpartition(':')[0]}:1-{s}" if stop else s.rpartition(":")[0]   # (the āyah joined to the next, or stopped on the word)
            w = next(w for w in (m or mushaf()).read(r, ref, stop=stop, marks=marks) if w.slot == s)
            return [(x.chosen, dict(x.wujuh), x.at) for x in w.rules if x.cat == "dabt"]
        for r in ABU_JAFAR:
            for s in ("2:105:13", "56:2:3"):
                self.assertEqual(named(r, s), [("ikhfa_ghayn_kha", {"ikhfa_ghayn_kha": ["idah 138"]}, [])], (r, s))
            # the letter it is read on: the nūn of مِن, the lām with its tanwīn in قَوۡلٗا
            for s, cluster in (("2:105:13", 1), ("2:59:4", 2)):
                self.assertEqual([at for _, _, at in named(r, s, marks=True)], [[{"slot": s, "clusters": [cluster]}]], (r, s))
            self.assertEqual(named(r, "2:105:10", marks=True), [], r)                # (a nūn before another letter: Ḥafṣ's ḍabṭ)
            for s in self.EXCEPT + ("2:105:10",):     # iẓhār at the three; a nūn before another letter
                self.assertEqual(named(r, s), [], (r, s))
            self.assertEqual(named(r, "2:105:13", stop=True), [], r)
        for r in YAQUB + ("hafs",):
            self.assertEqual(named(r, "2:105:13"), [], r)

        # broken input: without the rāwī's value no rule is named
        def as_hafs(rows):
            next(x for x in rows if x["rule"] == "dabt" and x["kind"] == "fixed")["values"].pop("ibn_wardan")
        with planted({"statements/fixed.yaml": as_hafs}) as m:
            self.assertEqual(named("ibn_wardan", "2:105:13", m=m), [])

        # broken input: the key's record without its marks names the rule on no letter, and the page has nothing to colour
        def unmarked(keys):
            keys["dabt"]["record"]["marks"] = False
        with planted({"statements/keys.yaml": unmarked}) as m:
            self.assertEqual([at for _, _, at in named("ibn_wardan", "2:105:13", m=m, marks=True)], [[]])

    def test_in_word(self):
        """A nūn with its sukūn before غ or خ inside a word: the spine has only the two excepted words."""
        from mushaf_core.spine import words as spine
        found = [s for s, t in spine().items() if re.search(f"ن{self.SUKUN}[غخ]", t)]
        self.assertEqual(found, ["5:3:12", "17:51:15"])
        for s in found:
            self.assertIn(self.SUKUN, word_of("ibn_wardan", s).text, s)

        # broken input: without the exceptions' statement they and 4:135:16 are read with ikhfāʾ
        def out(rows):
            return [x for x in rows if not (x["rule"] == "dabt" and x["kind"] == "listed")]
        with planted({"statements/fixed.yaml": out}) as m:
            self.assertEqual(m.ask("answer", rawi="ibn_wardan", key="dabt", slot="4:135:16")["values"],
                             {"ikhfa_ghayn_kha": ["idah 138"]})
            for s in self.EXCEPT:
                at = words("ibn_wardan", s.rpartition(":")[0], m=m)[s].text
                self.assertEqual(at.count(self.SUKUN), word_of("ibn_wardan", s).text.count(self.SUKUN) - 1, s)


class HishamAtaidanni(unittest.TestCase):
    """46:17:6 (wafi 361, budur 295; his print p. 504): Hishām's one doubled nūn after a long madd."""

    @staticmethod
    def one_doubled_nun(text):
        t = unicodedata.normalize("NFD", text)
        return t.count("\u0646") == 1 and "\u0651" in t and "\u0653\u0646" in t

    def test_one_nun_with_shaddah_and_the_madd(self):
        self.assertTrue(self.one_doubled_nun(word_nfc("hisham", "46:17:6")))

    def test_the_old_spelling_and_the_rest_are_not_it(self):
        self.assertFalse(self.one_doubled_nun("أَتَعِدَانْنِّيٓ"))   # the planted fault: the first nūn kept
        self.assertFalse(self.one_doubled_nun(word_nfc("ibn_dhakwan", "46:17:6")))


class FeminineTaNotMerged(unittest.TestCase):
    """The feminine tāʾ of أخذت merges and that of 7:78 does not (wafi 137, idah 131-132)."""

    def test_akhadhat_feminine_not_merged(self):  # wafi 137, idah 131-132
        self.assertNotIn("idgham_saghir_word", wujuh_by_cat(joined_word("warsh", "7:78:1")))
        self.assertEqual(wujuh_by_cat(joined_word("warsh", "2:51:7"))["idgham_saghir_word"], ["idgham"])


class YasinAndAkhadhtuha(unittest.TestCase):
    """The nūn of يس and ن before the wāw (wafi 136-137), and the dhāl of أخذتها (wafi 137)."""

    def test_yasin_nun(self):  # idgham_saghir_yasin_nun_not_applied, wafi 136-137: the label on the opening
        self.assertEqual(rule(joined_word("warsh", "36:1:1"), "idgham_saghir_word").chosen, "idgham")
        self.assertEqual(rule(joined_word("qalun", "36:1:1"), "idgham_saghir_word").chosen, "izhar")
        self.assertEqual(rule(joined_word("shuba", "68:1:1"), "idgham_saghir_word").chosen, "idgham")

    def test_akhadhtuha(self):  # idgham_saghir_akhadhtuha_unpinned, wafi 137
        self.assertIn("\u062a\u0651", joined_word("qalun", "22:48:9").text)
        for r in ("hafs", "bazzi"):
            self.assertNotIn("\u062a\u0651", joined_word(r, "22:48:9").text, r)


if __name__ == "__main__":
    unittest.main()
