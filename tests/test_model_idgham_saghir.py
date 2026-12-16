"""The idghām ṣaghīr across two words (mushaf_model/idgham.py `idgham_saghir`, data/statements/saghir_letters.yaml and
idgham_saghir.yaml; wafi 129-137, idah 125-131): the classes (إذ، قد، the feminine tāʾ، هل وبل، the sākin rāʾ before
lām) merge for the ruwāt the pages name and are shown by the others, the listed places override the class, the named
pairs merge only at their places, and a pair outside the table, a stop, or a broken table does not merge.
"""
import unittest
from unittest import mock

from mushaf_model import base as B
from mushaf_model import idgham as I
from mushaf_model.text import SHADDA, SUKUN, letters
from tests.test_model_rules import hafs_bad, spine


def _m():
    from mushaf_model.api import Mushaf
    return Mushaf()


def pair(rawi, slot, stop=False, choice=None, m=None):
    """The rāwī's first word at `slot` and the word after it, as read in the slot's āyah (and the next, for a pair
    across two āyāt)."""
    su, ay, _ = slot.split(":")
    ws = (m or M).read(rawi, f"{su}:{ay}-{int(ay) + 1}", stop=stop, choice=choice)
    i = next(k for k, w in enumerate(ws) if w.slot == slot)
    return ws[i].text, ws[i + 1].text


def merged(rawi, slot, **kw) -> bool:
    """The first word's last letter has lost its sukūn and the next word's first letter has a shaddah."""
    a, b = pair(rawi, slot, **kw)
    first, last = letters(b)[0], letters(a)[-1]
    if (SUKUN in last) == (SHADDA in first):
        raise AssertionError(f"{rawi} {slot}: half merged: {a} {b}")
    return SHADDA in first


def cats(rawi, slot):
    su, ay, _ = slot.split(":")
    w = next(w for w in M.read(rawi, f"{su}:{ay}-{int(ay) + 1}") if w.slot == slot)   # (read on: a pair over two āyāt)
    return {r.cat: list(r.wujuh) for r in w.rules}


M = None


def setUpModule():
    global M
    M = _m()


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


@spine
class Classes(unittest.TestCase):
    def test_who_merges_and_who_shows(self):
        for slot, yes, no in CLASSES:
            for r in yes:
                with self.subTest(slot=slot, rawi=r):
                    self.assertTrue(merged(r, slot))
            for r in no:
                with self.subTest(slot=slot, rawi=r):
                    self.assertFalse(merged(r, slot))

    def test_khulf_is_a_choice_default_first(self):
        """al-Dūrī ʿan Abī ʿAmr's rāʾ before lām: idghām, then iẓhār (wafi 136)."""
        self.assertEqual(cats("duri_abuamr", "2:58:16")["idgham_ra_lam"], ["idgham", "izhar"])
        self.assertEqual(cats("susi", "2:58:16")["idgham_ra_lam"], ["idgham"])
        self.assertFalse(merged("duri_abuamr", "2:58:16", choice={"idgham_ra_lam": "izhar"}))

    def test_a_letter_outside_the_class_and_a_stop_do_not_merge(self):
        self.assertFalse(merged("susi", "2:133:4"))         # إذ حضر: ح is not a letter of إذ
        self.assertFalse(merged("duri_kisai", "2:135:8"))   # بل ملة: م is not a letter of بل
        from mushaf_model.rules import Ctx, Passage
        words = [B.base("2:166:1"), B.base("2:166:2")]
        self.assertEqual([s.key for s in I.find_saghir(Ctx(Passage(list(words)), 0))], ["idgham_idh_ta"])
        self.assertEqual(I.find_saghir(Ctx(Passage(list(words), stops={0}), 0)), [])   # a stop after إذ


@spine
class Listed(unittest.TestCase):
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
        self.assertEqual(cats("ibn_dhakwan", "22:36:16")["idgham_taa_jim_zay_sin"], ["izhar", "idgham"])  # wafi 132
        self.assertEqual(cats("khallad", "4:155:14")["idgham_hal_bal_za_zay_tah"], ["izhar", "idgham"])  # wafi 133-134
        self.assertEqual(cats("khalaf_an_hamzah", "4:155:14")["idgham_hal_bal_za_zay_tah"], ["izhar"])
        self.assertTrue(merged("ibn_dhakwan", "67:5:1"))
        self.assertFalse(merged("ibn_dhakwan", "67:5:1", choice={"idgham_qad_dhal_zay@67:5:1": "izhar"}))
        self.assertTrue(merged("khallad", "4:155:14", choice={"idgham_hal_bal_za_zay_tah@4:155:14": "idgham"}))


@spine
class Named(unittest.TestCase):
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

    def test_hafs_merged_pairs_are_unmerged_in_the_base(self):
        """اركب معنا and يلهث ذلك are merged in Ḥafṣ's text: the base gives the bāʾ and the thāʾ their sukūn, the rule
        merges them again for Ḥafṣ, and the ruwāt who show read them shown (wafi 137)."""
        self.assertEqual(B._saghir_merged(), (frozenset({"11:42:14", "7:176:20"}), frozenset({"11:42:15", "7:176:21"})))
        self.assertEqual(hafs_bad(["11:42", "7:176"]), [])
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
        self.assertIsNone(I.saghir_key("يَفۡعَلۡ", letters("يَفۡعَلۡ"), letters("ذَٰلِكَ"), listed=False))
        self.assertEqual(I.saghir_key("يَفۡعَلۡ", letters("يَفۡعَلۡ"), letters("ذَٰلِكَ"), listed=True), "idgham_saghir")


@spine
class Maliyah(unittest.TestCase):
    """ماليه هلك 69:28-29: sakt with iẓhār, or idghām (wafi 135; budur 326; idah 152); the default as KFGQPC prints it
    for its eight, sakt for the others (ruled 2026-12-12). Ḥamzah's and Yaʿqūb's hāʾ is not read in waṣl: no site."""

    SAKT = "\u06dc"

    def test_the_default_per_rawi(self):
        for r in ("qalun", "warsh", "duri_abuamr", "susi"):
            with self.subTest(rawi=r):
                self.assertTrue(merged(r, "69:28:4"))
                self.assertNotIn(self.SAKT, pair(r, "69:28:4")[0])
        for r in ("hafs", "shuba", "bazzi", "qunbul", "hisham", "ibn_dhakwan", "abul_harith", "duri_kisai",
                  "ibn_wardan", "ibn_jammaz", "ishaq", "idris"):
            with self.subTest(rawi=r):
                self.assertFalse(merged(r, "69:28:4"))
                self.assertIn(self.SAKT, pair(r, "69:28:4")[0])
        from mushaf_core.spine import words
        self.assertEqual(pair("hafs", "69:28:4"), (words()["69:28:4"], words()["69:29:1"]))
        for r in ("khalaf_an_hamzah", "khallad", "ruways", "rawh"):
            with self.subTest(rawi=r):
                self.assertNotIn("idgham_saghir", cats(r, "69:28:4"))

    def test_the_second_wajh(self):
        self.assertEqual(cats("hafs", "69:28:4")["idgham_saghir"], ["izhar", "idgham"])
        self.assertEqual(cats("warsh", "69:28:4")["idgham_saghir"], ["idgham", "izhar"])
        a, b = pair("hafs", "69:28:4", choice={"idgham_saghir@69:28:4": "idgham"})
        self.assertTrue(merged("hafs", "69:28:4", choice={"idgham_saghir@69:28:4": "idgham"}))
        self.assertNotIn(self.SAKT, a)
        a, b = pair("warsh", "69:28:4", choice={"idgham_saghir@69:28:4": "izhar"})
        self.assertIn(self.SAKT, a)
        self.assertNotIn(SHADDA, letters(b)[0])

    def test_a_pair_taken_out_of_the_table_is_seen(self):
        tab = dict(I._saghir_table())
        tab["named"] = {**tab["named"], "pairs": [p for p in tab["named"]["pairs"] if p != ["ه", "ه"]]}
        with mock.patch.object(I, "_saghir_table", lambda: tab):
            self.assertIsNone(I.saghir_key("مَالِيَهۡۜ", letters("مَالِيَهۡۜ"), letters("هَلَكَ"), listed=True))
        self.assertEqual(I.saghir_key("مَالِيَهۡۜ", letters("مَالِيَهۡۜ"), letters("هَلَكَ"), listed=True), "idgham_saghir")


class Key(unittest.TestCase):
    """saghir_key on written words: the class, its word, the letter met; a broken table is seen."""

    def k(self, a, b, listed=False):
        return I.saghir_key(a, letters(a), letters(b), listed)

    def test_classes(self):
        self.assertEqual(self.k("وَإِذۡ", "تَقُولُ"), "idgham_idh_ta")
        self.assertEqual(self.k("فَقَدۡ", "ضَلَّ"), "idgham_qad_dad_za")
        self.assertEqual(self.k("وَلَقَدۡ", "زَيَّنَّا"), "idgham_qad_dhal_zay")
        self.assertEqual(self.k("كَانَتۡ", "ظَالِمَةٗ"), "idgham_taa_za")
        self.assertEqual(self.k("فَهَلۡ", "تَرَىٰ"), "idgham_hal_bal_ta")
        self.assertEqual(self.k("وَٱصۡبِرۡ", "لِحُكۡمِ"), "idgham_ra_lam")

    def test_what_is_not_a_site(self):
        self.assertIsNone(self.k("فَيَمُتۡ", "سَيِّئَةٗ"))   # a tāʾ after a ḍammah is not the feminine tāʾ
        self.assertIsNone(self.k("قُدَّ", "مِن"))              # no sukūn
        self.assertIsNone(self.k("قَد", "تَّبَيَّنَ"))           # the agreed idghām: already in the text
        self.assertIsNone(self.k("إِذۡ", "حَضَرَ"))
        self.assertIsNone(self.k("عَنۡ", "سَبِيلِ"))            # a nūn is the ḍabṭ rule's

    def test_a_broken_table_is_seen(self):
        tab = dict(I._saghir_table())
        tab["classes"] = [c for c in tab["classes"] if c["id"] != "qad"]
        with mock.patch.object(I, "_saghir_table", lambda: tab):
            self.assertIsNone(self.k("فَقَدۡ", "ضَلَّ"))
        tab2 = dict(I._saghir_table())
        tab2["named"] = {**tab2["named"], "pairs": [p for p in tab2["named"]["pairs"] if p != ["ب", "م"]]}
        with mock.patch.object(I, "_saghir_table", lambda: tab2):
            self.assertEqual(B._saghir_merged.__wrapped__(), (frozenset({"7:176:20"}), frozenset({"7:176:21"})))


@spine
class Planted(unittest.TestCase):
    def test_a_rule_planted_out_is_seen(self):
        from mushaf_model import records
        self.assertTrue(merged("susi", "2:166:1"))
        with mock.patch.object(I, "_saghir_table", lambda: {}), records.fresh():
            self.assertFalse(merged("susi", "2:166:1", m=_m()))


if __name__ == "__main__":
    unittest.main()
