"""The stop of Ḥamzah and Hishām on a hamzah (docs/usul-model.md §6): the forms offered and their order, what each reads,
the naql of a first hamzah, and the letters and imālah a form keeps. How each form is derived and how al-Murādī counts
them: engine/tests/stops.rs. No Arabic word is typed here: words come from the spine by slot."""
import unittest

from mushaf_model.api import hafs_text
from mushaf_model.text import IMALA, TASHIL, letters

from . import needs
from .shared import mushaf, planted, stopped, word_of, words


def forms(rawi: str, ref: str, m=None) -> list[str]:
    """The stop forms offered on the passage's last word, the first first. `ref`: the word read alone, or a run up to it."""
    m = m or mushaf()
    return list(m.choices(rawi, ref, True).get("waqf") or [m.read(rawi, ref, None, True)[-1].waqf])


KHALAF, KHALLAD = "khalaf_an_hamzah", "khallad"
ZAID = "statements/zaid_letters.yaml"


def joined(slot: str) -> str:
    """The word with the one before it in its āyah."""
    ayah, _, n = slot.rpartition(":")
    return f"{ayah}:{int(n) - 1}-{slot}"


def text(rawi: str, ref: str, form: str) -> str:
    return mushaf().read(rawi, ref, {"waqf": form}, True)[-1].text


HAMZAHS = set("ءأإؤئٕٔ")
WAW = ("2:67:13", "18:106:9", "45:9:7", "112:4:4")   # (sūrahs 2, 18, 45 and 112: the farsh texts with the seat)
HAMZAH = ("khalaf_an_hamzah", "khallad")


def labels_or_form(rawi: str, slot: str) -> list[str | None]:
    """The names of the word's stop forms; of one form, what the word stopped on is called."""
    return list(mushaf().choices(rawi, slot, stop=True).get("waqf") or [words(rawi, slot, True)[slot].waqf])


MERGE = ("19:74:9", "33:51:5", "70:13:3")


def _mid_stop(rawi, slot):
    """The word read with a stop on it inside its āyah, and the choices there."""
    return stopped(rawi, slot), mushaf().choices(rawi, f"{slot.rpartition(':')[0]}:1-{slot}", stop=True)


@needs.sources
class ZaidLetters(unittest.TestCase):
    """Letters of و ف ب ل ك س before a hamzah are zāʾid as far as data/statements/zaid_letters.yaml says (wafi 122-123; a root
    letter: wafi 122, muradi 74, 144): a vowelled hamzah after a root letter has no taḥqīq (a sākin one has none after either)."""
    ROOT = ("2:61:36", "2:186:2", "2:249:51", "33:14:7")   # س, س, ف of the root; a hamzah with a kasrah after a ḍammah

    def test_root_letter_no_tahqiq(self):
        for slot in self.ROOT:
            self.assertNotIn("tahqiq", forms(KHALAF, slot), slot)

    def test_every_written_letter_taken_for_zaid(self):
        """The broken input: the kept hamzah is offered after the root letter."""
        def edit(t):
            for e in t["prefix"]["root"].values():
                e["zaid"] += 1
        with planted({ZAID: edit}) as m:
            for slot in self.ROOT:
                self.assertIn("tahqiq", forms(KHALAF, slot, m), slot)

    def test_unlisted_form_refused(self):
        with planted({ZAID: lambda t: t["prefix"]["root"].clear()}) as m, self.assertRaises(ValueError):
            m.read(KHALAF, "2:90:1", None, True)


@needs.sources
class StopForms(unittest.TestCase):
    """The rulings of 2026-12-12 on the stop on a hamzah (decisions.md, Reading rulings): where the books differ the takhfīf
    is the default, the other reading offered after it; but for 1 and 4 the takhfīf alone (2026-12-28)."""

    def test_the_forms_in_their_order(self):
        for slot, want in (
                ("2:23:9", ["ibdal"]),                    # 1. فأتوا (budur 24)
                ("3:167:20", ["tashil", "tahqiq"]),       # 2. يومئذ (wafi 116, 122 n. 1; muradi 144-145)
                ("9:37:2", ["idgham", "idgham_rawm", "idgham_ishmam"]),   # 4. النسيء (wafi 115, 125; budur 101, 105)
                ("2:228:5", ["idgham", "idgham_rawm"]),   # 4. قروء (budur 50)
                ("10:41:9", ["idgham"]),                  # 4. بريئون, medial (wafi 115; budur 145)
                ("17:60:10", ["ibdal", "idgham"]),        # 5. الرؤيا, the wāw merged into the yāʾ second (wafi 117)
                ("19:74:9", ["ibdal", "idgham"])):        # 5. رئيا, two like letters merged (wafi 117; budur 201)
            self.assertEqual(forms(KHALAF, slot), want, slot)
        self.assertEqual(forms(KHALAF, "3:174:8")[0], "naql")   # 4. السوء: a root wāw keeps the naql first

    def test_1_after_hamzat_al_wasl(self):
        """The sākin hamzah after hamzat al-waṣl, the word before ending in a vowel: the ibdāl into that vowel's letter alone
        (budur 57, 104, 119, 136, 190; 2026-12-28). A start at the word has the one form of its class."""
        for slot, letter in (("18:96:16", "\u0670"), ("2:283:16", "\u06e7"), ("9:49:4", "\u08f3")):   # small alif, yāʾ, wāw
            self.assertEqual(forms(KHALAF, joined(slot)), ["ibdal"], slot)
            self.assertIn(letter, mushaf().read(KHALAF, joined(slot), None, True)[-1].text, slot)
        for slot in ("2:283:16", "18:96:16"):
            self.assertEqual(forms(KHALAF, slot), ["tashil"], slot)

    def test_3_vowelled_after_zaid(self):
        """بإذن, هؤلاء's first: Khallād the takhfīf first, the taḥqīq after (muradi 143-156; wafi 122-123; budur 45, 48); Khalaf
        the taḥqīq first (the Ḥamzah print, p. 615: decisions.md 2026-12-16). So after the hamzah of istifhām
        (2026-12-26; wafi 123; budur 20). Not named by either ruling: after the lām of the article the taḥqīq is first."""
        for ref in ("2:97:10", joined("2:97:10")):
            self.assertEqual(forms(KHALLAD, ref), ["tashil", "tahqiq"], ref)
            self.assertEqual(forms(KHALAF, ref), ["tahqiq", "tashil"], ref)
        self.assertTrue(forms(KHALLAD, "2:31:12")[0].startswith("tashil_madd+"))
        self.assertTrue(forms(KHALAF, "2:31:12")[0].startswith("tahqiq+"))
        self.assertEqual(forms(KHALAF, "2:4:10")[0], "tahqiq")
        for ref in ("2:6:6", "11:72:3", "56:59:1", "79:27:1"):
            self.assertEqual((forms(KHALAF, ref), forms(KHALLAD, ref)), (["tahqiq", "tashil"], ["tashil", "tahqiq"]), ref)
        for rawi, first, last in ((KHALAF, "tahqiq+", "tashil+"), (KHALLAD, "tashil+", "tahqiq+")):
            labels = forms(rawi, "3:15:2")
            self.assertTrue(labels[0].startswith(first) and labels[-1].startswith(last), (rawi, labels))

    def test_3_the_stop_with_nothing_chosen(self):
        """The stop read is the first of the forms offered: Khalaf's taḥqīq and Khallād's takhfīf (the Ḥamzah print, p. 615), at a
        verse's end, on the word alone and with a choice of the passage's made."""
        def read(rawi, ref, m=None):
            return (m or mushaf()).read(rawi, ref, None, None if ref.count(":") == 1 else True)[-1].waqf
        for ref, eased in (("3:50", "tashil"), ("20:7", "tashil"), ("77:26", "tashil"), ("80:32", "ibdal_ya"), ("2:97:10", "tashil"),
                           (joined("2:97:10"), "tashil")):
            self.assertEqual((read(KHALAF, ref), read(KHALLAD, ref)), ("tahqiq", eased), ref)

        def order(rows):
            next(r for r in rows if r["id"] == "waqf_zaid_order")["values"].pop(KHALAF)
        with planted({"statements/fixed.yaml": order}) as m:   # the broken input: the order not Khalaf's own
            self.assertEqual(read(KHALAF, "3:50", m), "tashil")

    def test_huzuwan_and_kufuwan(self):
        """The naql (the qiyās) and the wāw (the rasm): Khallād the wāw first at the eleven places of huzuwan (2026-12-27; wafi 204-205;
        budur 34 has the naql first; the Ḥamzah print, pp. 10, 300, parts the two ruwāt); Khalaf, and both at 112:4 (budur 349; the
        print, p. 604), the naql first. The planted twin: without Khallād's statement he is as Khalaf."""
        huzuwan = ("2:67:13", "2:231:25", "5:57:9", "5:58:6", "18:56:18", "18:106:9", "21:36:8", "25:41:6", "31:6:14", "45:9:7",
                   "45:35:6")
        naql, waw = ["naql", "ibdal_waw"], ["ibdal_waw", "naql"]
        for slot in huzuwan:
            self.assertEqual((forms(KHALAF, slot), forms(KHALLAD, slot)), (naql, waw), slot)
            self.assertEqual(forms(KHALLAD, joined(slot)), waw, slot)
        self.assertEqual((forms(KHALAF, "112:4:4"), forms(KHALLAD, "112:4:4")), (naql, naql))
        self.assertEqual([mushaf().read(r, "18:106")[-1].waqf for r in HAMZAH], ["naql", "ibdal_waw"])   # with nothing chosen

        def without(rows):
            return [r for r in rows if not (r["rule"] == "waqf_madhhab_order" and r["kind"] == "listed")]
        with planted({"statements/fixed.yaml": without}) as m:
            self.assertEqual(forms(KHALLAD, "2:67:13", m), naql)

    def test_6_rasm_waw_stays(self):
        """5:18:5 and 40:47:6: the rasm wāw of a final hamzah after an alif is among the forms; not in a word with none."""
        for slot in ("5:18:5", "40:47:6"):
            self.assertIn("rasm_madd", forms(KHALAF, slot), slot)
        self.assertNotIn("rasm_madd", forms(KHALAF, "2:13:12"))

    def test_7_unequal_after_equal(self):
        """هؤلاء: the two tas-hīls with equal lengths first, the unequal pairs after them (budur 65; muradi 225), within the
        group of the first hamzah's takhfīf, which Khallād reads before its taḥqīq and Khalaf after it (3)."""
        unequal = ["tashil_madd+tashil_rawm_qasr", "tashil_qasr+tashil_rawm_madd"]
        khalaf, khallad = forms(KHALAF, "2:31:12"), forms(KHALLAD, "2:31:12")
        self.assertEqual(khalaf[-2:], unequal)
        self.assertIn("tashil_madd+tashil_rawm_madd", khalaf[:-2])
        kept = [x for x in khallad if x.startswith("tahqiq+")]
        self.assertEqual(khallad[-len(kept) - 2:], unequal + kept)

    def test_planted_faults_are_seen(self):
        """The order's statement not Khalaf's own; the zāʾid yāʾ of النسيء taken for a root letter."""
        def order(rows):
            next(r for r in rows if r["id"] == "waqf_zaid_order")["values"].pop(KHALAF)

        def madd(t):
            t["madd"]["asli"] += t["madd"]["zaid"]
            t["madd"]["zaid"] = []
        with planted({"statements/fixed.yaml": order, ZAID: madd}) as m:
            self.assertEqual(forms(KHALAF, "2:97:10", m), ["tashil", "tahqiq"])
            self.assertEqual(forms(KHALAF, "9:37:2", m)[0], "naql")


@needs.sources
class FirstHamzah(unittest.TestCase):
    """The stop on a word that opens with a hamzah after the sākin that ends the word before (wafi 105-107; budur 21; muradi
    72-73): taḥqīq and naql, the taḥqīq first. Only read joined to the word before, only for a reader who changes the medial
    hamzah, and not after the mīm al-jamʿ (wafi 105 n. 1)."""

    def test_two_forms(self):
        for slot in ("2:10:9", "2:84:2"):
            self.assertEqual(forms(KHALAF, joined(slot)), ["tahqiq", "naql+tahqiq"], slot)
            alone = words(KHALAF, slot, True)[slot].text
            self.assertEqual(text(KHALAF, joined(slot), "tahqiq"), alone, slot)
            self.assertNotEqual(text(KHALAF, joined(slot), "naql+tahqiq"), alone, slot)

    def test_not_alone_nor_for_the_final_hamzah_only_nor_after_mim_jam(self):
        for slot in ("2:10:9", "2:84:2"):
            self.assertEqual(forms(KHALAF, slot), ["tahqiq"], slot)
            self.assertEqual(forms("hisham", joined(slot)), ["tahqiq"], slot)
        self.assertFalse([x for x in forms(KHALAF, joined("2:6:6")) if x.startswith("naql")])


@needs.sources
class Read(unittest.TestCase):
    """What each form reads, at words the pages name."""

    def test_each_form_offered_is_read(self):
        """Read joined to the word before (2:90:1 opens its āyah): each form offered is read under its label, each another
        reading, and one that is not offered is refused."""
        for ref in (joined("2:283:16"), joined("12:59:5"), joined("18:96:16"), joined("2:84:2"), joined("2:97:10"), "2:90:1"):
            for rawi in (KHALAF, KHALLAD):
                labels = forms(rawi, ref)
                self.assertEqual(len({text(rawi, ref, x) for x in labels}), len(labels), (rawi, ref))
                for x in labels:
                    self.assertEqual(mushaf().read(rawi, ref, {"waqf": x}, True)[-1].waqf, x, (rawi, ref))
                with self.assertRaises(ValueError):
                    text(rawi, ref, "rasm_madd")

    def test_the_rawis_own_word(self):
        """2:67:13: his farsh text has a hamzah that Ḥafṣ's word lacks, and the stop changes it."""
        self.assertFalse(set(hafs_text("2:67:13")) & HAMZAHS)
        self.assertNotIn("tahqiq", forms(KHALAF, "2:67:13"))

    def test_the_signs(self):
        """What a form is written with (print pp. 218, 49, 303, 72, 218, 300, 10): 10:79:3 the yāʾ seat bare with the small
        wāw; 2:283:16 the wāw with the small yāʾ; 18:96:16 a small alif where the hamzah stood on the line, on no kashida, and
        9:44:2 on the kashida where the rasm has one; 3:167:20 the yāʾ seat with the dot; 10:83:12 the dot below the alif;
        18:58:19 and 2:67:13 the seat of a naql kept with the round zero."""
        for slot, form, sign in (
                ("10:79:3", "ibdal", "\u0649\u08f3"), ("2:283:16", "ibdal", "\u0648\u06e7"), ("18:96:16", "ibdal", "\u0671\u0670"),
                ("9:44:2", "ibdal", "\u0640\u0670"), ("3:167:20", "tashil", "\u064a\u06ec"), ("10:83:12", "tashil", "\u0627\u065c"),
                ("18:58:19", "naql", "\u0652"), ("2:67:13", "naql", "\u0652")):
            self.assertEqual(forms(KHALAF, joined(slot))[0], form, slot)
            self.assertIn(sign, text(KHALAF, joined(slot), form), slot)
        self.assertNotIn("\u0640", text(KHALAF, joined("18:96:16"), "ibdal"))


@needs.sources
class ReadAlif(unittest.TestCase):
    """A final alif that is read leaves the hamzah before it medial. رءا (budur 107: no stop rule; the Ḥamzah print marks its
    hamzah for tas-hīl at 6:76), تبوءا (budur 150: taḥqīq for all but Ḥamzah, who eases it at the stop), ونأى (budur 188:
    tas-hīl only), تراءى (budur 232: tas-hīl with madd and qaṣr); after a fatḥah and after an alif it is eased (wafi 116, 114).
    Hishām changes only a final hamzah (wafi 116), so these keep theirs for him."""
    PLACES = {"6:76:5": 1, "12:24:8": 1, "18:53:1": 1, "10:87:6": 1, "17:83:6": 1, "41:51:6": 1, "26:61:2": 2}

    def test_hisham_keeps_it_and_hamzah_eases_it(self):
        for slot, n in self.PLACES.items():
            self.assertEqual(forms("hisham", slot), ["tahqiq"], slot)
            for rawi in (KHALAF, KHALLAD):
                labels = forms(rawi, slot)
                self.assertEqual(len(labels), n, (slot, rawi, labels))
                self.assertTrue(all(x.startswith("tashil") for x in labels), (slot, rawi, labels))

    def test_a_silent_alif_is_passed_over(self):
        """5:29:12: the hamzah before an alif not read is final, and Hishām changes it."""
        self.assertNotIn("tahqiq", forms("hisham", "5:29:12"))

    def test_the_imala_stays(self):
        """Stopped on, the imālah stays, the eased hamzah's own with it (budur 107: رأى as before a moving letter, the rāʾ and
        the hamzah; 232: تراءا's hamzah at the stop; 189: ونأى, Khalaf's nūn and hamzah, Khallād's hamzah)."""
        for slot, rawi, n in (("6:76:5", KHALAF, 2), ("6:77:2", KHALAF, 2), ("6:76:5", KHALLAD, 2), ("6:77:2", KHALLAD, 2),
                              ("26:61:2", KHALAF, 2), ("26:61:2", KHALLAD, 2), ("17:83:6", KHALAF, 2), ("17:83:6", KHALLAD, 1)):
            for x in forms(rawi, slot):
                t = text(rawi, slot, x)
                self.assertEqual(t.count(IMALA), n, (slot, rawi, x))
                self.assertTrue(any(IMALA in c and TASHIL in c for c in letters(t)), (slot, rawi, x))


@needs.sources
class Labels(unittest.TestCase):
    """The names of the forms: the wāw of the two words whose hamzah is written on a wāw after a sākin (wafi 204-205; budur 349),
    the merge after the ibdāl of a sākin hamzah into the same letter after it (wafi 117; budur 201, 327), and Hishām's stop on
    a hamzah before the alif of a fatḥ tanwīn."""

    def test_the_waw_beside_the_naql(self):
        """Both words have the two (which is first: test_huzuwan_and_kufuwan)."""
        for slot in WAW:
            for rawi in HAMZAH:
                self.assertEqual(sorted(labels_or_form(rawi, slot)), ["ibdal_waw", "naql"], (rawi, slot))

    def test_the_merge_after_the_ibdal(self):
        """The contrast is a sākin hamzah before another letter (43:78:2)."""
        for rawi in HAMZAH:
            for slot in MERGE:
                self.assertEqual(labels_or_form(rawi, slot), ["ibdal", "idgham"], (rawi, slot))
            self.assertEqual(labels_or_form(rawi, "43:78:2"), ["ibdal"], rawi)

    def test_hisham_changes_none(self):
        """The hamzah before the alif of a fatḥ tanwīn is medial, so Hishām keeps it, as he keeps the merge's
        (budur 24; wafi 114, 117)."""
        for slot in WAW + MERGE + ("4:92:9", "9:57:3"):
            self.assertIn(labels_or_form("hisham", slot), ([None], ["tahqiq"]), slot)


class HishamTanwinAfterAlif(unittest.TestCase):
    """Hishām at a stop: a hamzah after an alif before the alif of a fatḥ tanwīn is medial (wafi 114) and he changes the final
    hamzah only (wafi 117, 110): taḥqīq, as Ibn Dhakwān; Ḥamzah's ruwāt keep their tas-hīl."""

    def test_at_the_ayah_end(self):
        h = word_of("hisham", "56:35:3", stop=True)
        self.assertEqual(h.text, word_of("ibn_dhakwan", "56:35:3", stop=True).text)
        # the check bites: Ḥamzah changes a medial hamzah too: another text
        self.assertNotEqual(word_of("khalaf_an_hamzah", "56:35:3", stop=True).text, h.text)

    def test_inside_an_ayah(self):
        w, ch = _mid_stop("hisham", "2:22:11")
        self.assertEqual(w.waqf, "tahqiq")
        self.assertNotIn("waqf", ch)
        w, ch = _mid_stop("khalaf_an_hamzah", "2:22:11")
        self.assertNotEqual(w.waqf, "tahqiq")

    def test_after_a_sakin(self):
        """After a sākin too the alif of the fatḥ tanwīn makes it medial (budur 24, 32); with ḍamm it is final."""
        self.assertEqual(stopped("hisham", "2:48:8").waqf, "tahqiq")
        self.assertEqual(stopped("hisham", "2:178:20").waqf, "naql")
        self.assertEqual(stopped("khallad", "2:48:8").waqf, "naql")   # (Ḥamzah changes both)


if __name__ == "__main__":
    unittest.main()
