"""The madd al-badal: where it is, where it is not, its lengths and the taḥrīrāt that tie it. No Arabic is typed here but
where a page is quoted."""
import itertools
import re
import unittest

from checks.kfgqpc import key
from mushaf_core.spine import words as spine_words
from mushaf_model.api import Mushaf

from .needs import sources
from .shared import joined_word, mushaf as m, mushaf, planted, rule, sorted_wujuh, values, word, word_of, wujuh_by_cat


WAW = ["11:120:10", "17:36:11", "25:32:13", "28:10:2", "38:24:4", "53:11:3"]
AL_AN = ["2:71:18", "2:187:24", "4:18:14", "8:66:1", "12:51:20"]


def offered(rawi, slot, stop=False, m=None):
    """The wujūh of the badal at the word, None where it has none."""
    return values(word(rawi, slot, stop, m), "badal")


THREE = ["qasr", "tawassut", "tul"]
# (slot, class): one word of each class of the survey, Warsh's three wujūh at each
CLASSES = [
    ("20:48:3", "wāw after a hamzah moved into the word before by naql (the ruled word)"),
    ("2:14:16", "wāw after a hamzah kept"),
    ("2:255:46", "wāw after a hamzah kept, on a kashida"),
    ("2:93:24", "yāʾ after a hamzah kept"),
    ("2:65:12", "yāʾ after a hamzah kept, on a kashida"),
    ("20:21:7", "wāw after the article's naql"),
    ("2:108:14", "yāʾ after the article's naql"),
    ("10:53:5", "yāʾ after a naql across words (wafi 76's example)"),
]
# exceptions (wafi 76-77): no badal site for Warsh
NO_SITE = [
    ("7:18:4", "a hamzah after a sākin ṣaḥīḥ in its word, not listed (wafi 76)"),
    ("37:24:3", "a hamzah after a sākin ṣaḥīḥ in its word, on a kashida (wafi 76)"),
    ("17:34:17", "a hamzah after a sākin ṣaḥīḥ, the listed row's word (wafi 76)"),
    ("2:225:2", "يؤاخذ (wafi 76): Warsh's wāw is the hamzah itself"),
    ("10:15:11", "the madd after hamzat al-waṣl at a start (wafi 77): read joined, no madd after a hamzah"),
    ("18:56:18", "the alif of a tanwīn after a hamzah at the stop (wafi 77)"),
    ("12:16:1", "a wāw ending its word before a hamzah: the munfaṣil's, as for the alif"),
]
LISTED_QASR = "2:40:2"   # إسرائيل (wafi 76): the site, with Warsh's qaṣr alone (a listed statement of data/statements/badal.yaml)


def allowed(m: Mushaf) -> set:
    out = set()
    for b, a in itertools.product(("qasr", "tawassut", "tul"), ("qasr", "tawassut", "ishba")):
        try:
            m.read("warsh", "2:8", choice={"badal": b, "madd_arid": a}, stop=True)
        except ValueError:
            continue
        out.add((b, a))
    return out


SIX = {("qasr", "qasr"), ("qasr", "tawassut"), ("qasr", "ishba"), ("tawassut", "tawassut"), ("tawassut", "ishba"),
       ("tul", "ishba")}


class JaaAl(unittest.TestCase):
    """At جاء آل the badal's lengths are the tas-hīl's; the ibdāl fixes the length (wafi 94)."""

    def test_badal_only_on_the_tashil(self):
        k = "hamzatayn_kal_fath@15:61:2"
        self.assertIsNotNone(rule(word_of("warsh", "15:61:3", {k: "tashil_thaniya"}), "badal"))
        for w in ("ibdal_thaniya", "ibdal_thaniya_ishba"):
            x = word_of("warsh", "15:61:3", {k: w, "badal": "tul", "madd_arid": "ishba"})
            self.assertIsNone(rule(x, "badal"), w)
        self.assertEqual(word_of("warsh", "15:61:3", {k: "ibdal_thaniya"}).text, "الَ")


class Alan(unittest.TestCase):
    """The lām of آلآن is its own badal choice, bound by budur 146-147's combinations."""

    def combos(self, ref, slot):
        c = m().choices("warsh", ref)
        h, lam = f"hamzatayn_wasl@{slot}", f"badal@{slot}"
        ok = set()
        for b, x, y in itertools.product(c.get("badal", [None]), c[h], c[lam]):
            ch = {h: x, lam: y, "madd_arid": "ishba"}
            if b:
                ch["badal"] = b
            try:
                m().read("warsh", ref, choice=ch)
                ok.add((b, x, y))
            except ValueError:
                pass
        return ok

    def test_with_amantum_before(self):
        ok = self.combos("10:51", "10:51:7")
        self.assertEqual(len(ok), 13)  # budur 147, the third state
        self.assertIn(("tul", "wasl_ibdal_alif", "qasr"), ok)  # ṭūl in ءَامَنتُم, qaṣr in the lām
        self.assertNotIn(("qasr", "wasl_ibdal_alif", "tul"), ok)
        self.assertNotIn(("tul", "wasl_ibdal_qasr", "tul"), ok)

    def test_alone_and_with_aya_after(self):
        self.assertEqual(len(self.combos("10:91", "10:91:1")), 7)  # the first state
        ok = self.combos("10:91-92", "10:91:1")
        self.assertEqual(len(ok), 13)  # the fifth state
        self.assertIn(("tawassut", "wasl_tashil", "qasr"), ok)
        self.assertNotIn(("qasr", "wasl_tashil", "tawassut"), ok)


class BadalPlaces(unittest.TestCase):
    """Warsh's badal at a hamzah on a wāw before an alif, al-ʾān, the yāʾ zāʾidah of 14:40, and the alif written as a yāʾ. Each
    place of the first three is one al-Budūr names with the three lengths (budur 46, 77, 132, 159, 174, 239, 272); the last is
    the general rule's (wafi 75-76), green in his print (p526)."""

    def test_warsh_has_three_lengths(self):
        for slot in WAW + AL_AN + ["14:40:9"]:
            with self.subTest(slot):
                self.assertEqual(offered("warsh", slot), THREE)

    def test_the_excepted_words_have_none(self):
        """A hamzah changed to a wāw in yuʾākhidh, and one after a sākin ṣaḥīḥ (wafi 76)."""
        for slot in ("2:225:2", "2:286:15", "16:61:2", "17:36:16", "2:185:6"):
            with self.subTest(slot):
                self.assertIsNone(offered("warsh", slot))

    def test_the_alif_written_as_a_yaa(self):
        """raʾā 53:18, 53:11 at its stop: a badal as raʾā 6:76's; 53:11 and 30:10's al-sūʾā joined to a hamzah: the
        munfaṣil's, no badal."""
        for slot, stop in (("6:76:5", False), ("53:18:2", False), ("53:11:5", True)):
            with self.subTest(slot):
                self.assertEqual(offered("warsh", slot, stop), THREE)
        for slot in ("53:11:5", "30:10:6"):
            with self.subTest(slot):
                self.assertIsNone(offered("warsh", slot))

    def test_the_yaa_is_not_read_at_a_stop(self):
        self.assertIsNone(offered("warsh", "14:40:9", stop=True))

    def test_no_other_reader_chooses(self):
        for rawi in ("qalun", "khallad", "ibn_wardan"):
            with self.subTest(rawi):
                self.assertEqual(offered(rawi, "11:120:10"), ["qasr"])

    def test_every_al_an_is_listed(self):
        """Al-ʾān's small alif stands after a hamzah the naql took, so its places are a list (tags.yaml `badal_listed`): all of
        them are on it (72:9 is not one of these: its alif is written with a madd)."""
        found = {w.slot for s in range(1, 115) for w in mushaf().read("warsh", str(s), stop=False)
                 if re.fullmatch("(فَ)?ٱلَٰنَ|ءَ.{1,3}لَٰنَ", w.text)}
        self.assertEqual(found, set(AL_AN) | {"10:51:7", "10:91:1"})
        for s in found:
            self.assertEqual(offered("warsh", s), THREE, s)
        # broken: a place off the list is no badal
        with planted({"statements/tags.yaml": lambda t: t["badal_listed"].remove("2:71:18")}) as m:
            self.assertIsNone(offered("warsh", "2:71:18", m=m))
            self.assertEqual(offered("warsh", "2:187:24", m=m), THREE)


class BadalClasses(unittest.TestCase):
    """The badal's wāw and yāʾ (docs/decisions.md, «Badal after a hamzah with a wāw or a yāʾ», ruled 2026-12-09; wafi 75-77):
    the badal rule finds a wāw or yāʾ of madd after a hamzah as it finds the alif. Warsh is the one rāwī with more than one
    wajh (qaṣr, tawassuṭ, ṭūl; wafi 75), so his sites are the choice `badal`. One word per class: the hamzah kept, on a
    kashida, moved by naql; the wāw, the yāʾ."""

    def test_classes(self):
        for slot, what in CLASSES:
            with self.subTest(slot=slot, what=what):
                self.assertEqual(values(word("warsh", slot), "badal"), THREE)
                self.assertEqual(list(mushaf().choices("warsh", slot.rpartition(":")[0])["badal"]), THREE)

    def test_ruled_word_record(self):
        """20:48:3 for Warsh: the word card's badal row, its three wujūh cited wafi 75, qaṣr read by default; Ḥafṣ has
        the row with qaṣr alone."""
        rs = [r for r in word("warsh", "20:48:3").rules if r.cat == "badal"]
        self.assertEqual(len(rs), 1)
        self.assertEqual((sorted(rs[0].wujuh), rs[0].chosen), (sorted(THREE), "qasr"))
        self.assertEqual(rs[0].wujuh["tul"], ["wafi 75"])
        rs = [r for r in word("hafs", "20:48:3").rules if r.cat == "badal"]
        self.assertEqual([sorted(r.wujuh) for r in rs], [["qasr"]])

    def test_no_text_changes(self):
        """The badal is not drawn: the word reads the same under each of Warsh's wujūh (with the ʿāriḍ at the āyah's
        end at the same length: the relation refuses a ʿāriḍ shorter than the badal)."""
        for slot in ("20:48:3", "2:255:46", "10:53:5"):
            read = [word("warsh", slot, badal=v, madd_arid=a) for v, a in zip(THREE, ("qasr", "tawassut", "ishba"))]
            self.assertEqual([rule(w, "badal").chosen for w in read], THREE, slot)
            self.assertEqual(len({w.text for w in read}), 1, slot)


class BadalExceptions(unittest.TestCase):
    """For each exception of wafi 76-77 a word that stays without the badal (or, for the listed إسرائيل, with Warsh's qaṣr
    alone): each is the other's broken input."""

    def test_no_site(self):
        for slot, what in NO_SITE:
            with self.subTest(slot=slot, what=what):
                self.assertIsNone(values(word("warsh", slot), "badal"))

    def test_israil_listed(self):
        self.assertEqual(values(word("warsh", LISTED_QASR), "badal"), ["qasr"])
        self.assertEqual(list(mushaf().choices("warsh", "2:40")[f"badal@{LISTED_QASR}"]), ["qasr"])

        # broken input: without the listed statement's place he has the three
        def edit(rows):
            for r in rows:
                at = (r.get("where") or {}).get("place") or []
                if LISTED_QASR in at:
                    at.remove(LISTED_QASR)
        with planted({"statements/badal.yaml": edit}) as m:
            self.assertEqual(values(word("warsh", LISTED_QASR, m=m), "badal"), THREE)

    def test_alif_sites_kept(self):
        """The alif's sites stand as before (2:8:5 kept, 2:4:10 after the article's naql)."""
        for slot in ("2:8:5", "2:4:10"):
            self.assertEqual(values(word("warsh", slot), "badal"), THREE, slot)


@sources
class Warsh2_8(unittest.TestCase):
    """al-Budūr pp. 21-22: Warsh at 2:8, stopping at its end, has six wujūh of badal × madd ʿāriḍ; the other three are refused.
    The planted twin: the relation row left out, more than six read."""

    def test_six_wujuh(self):
        m = Mushaf()
        ch = m.choices("warsh", "2:8", stop=True)
        self.assertEqual((list(ch["badal"]), list(ch["madd_arid"])), (["qasr", "tawassut", "tul"], ["ishba", "tawassut", "qasr"]))
        self.assertEqual(allowed(m), SIX)

    def test_planted_missing_relation_is_caught(self):
        def less(rows):
            return [r for r in rows if r.get("id") != "warsh_badal_arid"]
        with planted({"relations/implications.yaml": less}) as m:
            self.assertGreater(len(allowed(m)), 6)


class BadalAfterSahih(unittest.TestCase):
    """Warsh: no badal after a hamzah kept after a sākin ṣaḥīḥ in its word (wafi 76 names al-qurʾān, al-ẓamʾān), as every
    qāriʾ: no record, no choice, at every place of the word."""

    def test_no_badal(self):
        for s in ("2:185:6", "17:82:3", "20:2:4", "13:31:3"):
            self.assertIsNone(rule(word_of("warsh", s), "badal"), s)
        # the check bites: a hamzah after a vowel keeps the three
        self.assertEqual(sorted_wujuh("warsh", "2:264:3", "badal"), ["qasr", "tawassut", "tul"])


class BadalMissing(unittest.TestCase):
    """Warsh: the badal after a hamzah on a kashida (saʾāwī, al-maʾāb), after the eased second hamzah (āmantum, wafi 76), and
    before a dagger alif (sawʾāt, wafi 76, 83): his three. sawʾāt's wāw is tied to it (wafi 83: qaṣr of the wāw with the
    three, or tawassuṭ of both; data/relations warsh_sawaat_*)."""
    PLACES = ("11:43:2", "3:14:24", "78:22:2", "7:123:3", "43:58:2", "20:71:2", "26:49:2", "7:20:10", "7:22:8", "20:121:5")

    def test_three_wujuh(self):
        for s in self.PLACES:
            self.assertEqual(sorted_wujuh("warsh", s, "badal"), ["qasr", "tawassut", "tul"], s)
            self.assertEqual(sorted_wujuh("qalun", s, "badal"), ["qasr"], s)

    def test_the_tie_of_sawaat(self):
        from .shared import mushaf as m
        def ok(b, lin, ima, arid):
            try:
                m().read("warsh", "7:20", choice={"badal": b, "lin_hamz@7:20:10": lin, "imala_ya": ima, "madd_arid": arid})
                return True
            except Exception:   # noqa: BLE001 (refused by the taḥrīr)
                return False
        self.assertTrue(ok("tul", "qasr", "fath", "ishba"))
        self.assertTrue(ok("tawassut", "tawassut", "taqlil", "tawassut"))
        self.assertFalse(ok("tul", "tawassut", "fath", "ishba"))

    def test_broken_input(self):
        # a dagger alif between two hamzahs is the muttaṣil's, not a badal
        w = word_of("warsh", "60:4:14")
        self.assertIsNone(rule(w, "badal"))
        self.assertIsNotNone(rule(w, "muttasil"))


class AlanAndSawaat(unittest.TestCase):
    """Nāfiʿ's naql in آلآن, the ibdāl then madd or qaṣr (wafi 87, 107); Warsh's wāw of سوءات, its tawassuṭ only with the
    badal's (wafi 83)."""
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def text(self, rawi, ref, slot, choice=None):
        return next(w.text for w in self.m.read(rawi, ref, stop=False, choice=choice) if w.slot == slot)

    def test_alan(self):
        """wafi 87, 107: Nāfiʿ's naql in آلآن; the ibdāl then takes madd or qaṣr (KFGQPC: Qālūn ءَآلَٰنَ, Warsh ءَالَٰنَ)."""
        self.assertEqual(key(self.text("qalun", "10:51", "10:51:7")), key("ءَآلَٰنَ"))
        self.assertEqual(key(self.text("warsh", "10:51", "10:51:7", {"hamzatayn_wasl@10:51:7": "wasl_ibdal_qasr"})), key("ءَالَٰنَ"))
        self.assertEqual(self.text("hafs", "10:91", "10:91:1"), spine_words()["10:91:1"])

    def test_sawaat(self):
        """wafi 83: Warsh's wāw in سوءات, qaṣr or tawassuṭ; tawassuṭ only with the badal's tawassuṭ."""
        self.assertEqual(list(self.m.choices("warsh", "7:20")["lin_hamz@7:20:10"]), ["qasr", "tawassut"])
        base = {"madd_arid": "ishba", "imala_alif_tanith": "taqlil"}
        self.m.read("warsh", "7:26", choice={**base, "lin_hamz@7:26:8": "tawassut", "badal": "tawassut"})
        with self.assertRaises(ValueError):
            self.m.read("warsh", "7:26", choice={**base, "lin_hamz@7:26:8": "tawassut", "badal": "tul"})


class BadalAfterNaql(unittest.TestCase):
    """Warsh's badal on the alif that follows the naql of آلآن (wafi 76-78)."""

    def test_warsh_badal_after_the_naql_in_alan(self):  # wafi 76-78
        self.assertEqual(wujuh_by_cat(joined_word("warsh", "10:51:7"))["badal"], ["qasr", "tawassut", "tul"])
        self.assertEqual(wujuh_by_cat(joined_word("warsh", "2:71:18"))["badal"], ["qasr", "tawassut", "tul"])


if __name__ == "__main__":
    unittest.main()
