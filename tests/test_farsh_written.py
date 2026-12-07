"""The farsh written text against its readings (2026-12-04): the letter a reading names carries the mark, and the rasm is
kept (Eisa's ruling). Each check with the broken input it catches, and the data passing both."""
import unittest

from mushaf_data import yamlio
from mushaf_data.paths import DATA
from mushaf_data.ruwat import RUWAT

AJ = ["ibn_wardan", "ibn_jammaz"]
REST = [r for r in RUWAT if r not in AJ]
HAFS = "عَشَرَ"


def case(hafs, reading, cite="idah 270", slots=("12:4:9",)):
    return {"hafs": hafs, "slots": list(slots), "before_sakin": False,
            "options": [{"reading": reading, "cite": cite, "readers": AJ},
                        {"reading": "كحفص (غير مذكورين)", "cite": cite, "readers": REST}]}


def groups(hafs, text):
    return {"groups": [{"readers": AJ, "text": text, "options": [1]},
                       {"readers": REST, "text": hafs, "base": True, "options": [2]}]}


class NamedLetter(unittest.TestCase):
    def test_reads_the_pairs(self):
        from pipeline.farsh_marks import named
        self.assertEqual(named("بإسكان العين"), [("إسكان", "العين")])
        self.assertEqual(named("بفتح الياء وكسر الضاد"), [("فتح", "الياء"), ("كسر", "الضاد")])
        self.assertEqual(named("بإسكان ضم السين"), [("إسكان", "السين")])  # the ḍamm made a sukūn
        self.assertEqual(named("بفتح التاء/الياء وإسكان القاف"), [("فتح", "التاء/الياء"), ("إسكان", "القاف")])
        self.assertEqual(named("بضم الياء وكسر الزاي إلا في لا يحزنهم الفزع الأكبر فبفتح الياء وضم الزاي"),
                         [("ضم", "الياء"), ("كسر", "الزاي")])
        self.assertEqual(named("عند الابتداء بضم الهمزة"), [])  # the start after a pause: not the waṣl text

    def test_planted_sukun_on_the_shin(self):
        """عشر 9:36:7 / 12:4:9 as written before 2026-12-04: «بإسكان العين», the sukūn on the shīn."""
        from pipeline.farsh_marks import misses
        from pipeline.farsh_text import check
        self.assertEqual(misses("عۡشَرَ", "بإسكان العين"), [])
        self.assertTrue(misses("عَشۡرَ", "بإسكان العين"))
        e = check(case(HAFS, "بإسكان العين"), groups(HAFS, "عَشۡرَ"))
        self.assertTrue(any("«إسكان العين»" in x and "sits on ش" in x for x in e), e)
        self.assertEqual(check(case(HAFS, "بإسكان العين"), groups(HAFS, "عۡشَرَ")), [])

    def test_merged_tanwin_carries_its_vowel(self):
        """لِسَبَإٖ 34:15 (KFGQPC's kasratān U+0656 before a letter it merges into): «كسر الهمزة» is on the hamzah."""
        from pipeline.farsh_marks import misses
        self.assertEqual(misses("لِسَبَإٖ", "بكسر الهمزة منونة"), [])
        self.assertEqual(misses("ءَايَٰتٖ", "بكسر التاء"), [])
        self.assertTrue(misses("لِسَبَأَ", "بكسر الهمزة منونة"))  # a fatḥah is not the kasrah

    def test_the_data_carries_every_named_mark(self):
        from pipeline.farsh_marks import scan
        self.assertEqual(scan(), [])

    def test_ashar_is_right_for_abu_jafar(self):
        """idah 270: «بإسكان العين في الثلاثة», and the alif of اثنا drawn out (Abū Jaʿfar's print, pp. 192, 235)."""
        t9 = yamlio.safe_load((DATA / "farsh_text" / "009.yaml").read_text(encoding="utf-8"))
        t12 = yamlio.safe_load((DATA / "farsh_text" / "012.yaml").read_text(encoding="utf-8"))
        for e in (t9["9:36:7"], t12["12:4:9"]):
            g = next(g for g in e["groups"] if "ibn_wardan" in g["readers"])
            self.assertEqual(g["text"], "عۡشَرَ")
            self.assertEqual(sorted(g["readers"]), sorted(AJ))
        g = next(g for g in t9["9:36:6"]["groups"] if "ibn_wardan" in g["readers"])
        self.assertEqual((g["text"], sorted(g["readers"])), ("\u0671\u062b\u06e1\u0646\u064e\u0627\u0653", sorted(AJ)))


class Rasm(unittest.TestCase):
    HAFS = "مُوَلِّيهَاۖ"

    def test_skeleton(self):
        from pipeline.farsh_rasm import skeleton
        self.assertEqual(skeleton("مُوَلَّىٰهَاۖ"), skeleton(self.HAFS))   # the dotless yāʾ with a dagger alif
        self.assertNotEqual(skeleton("مُوَلَّاهَاۖ"), skeleton(self.HAFS))  # a full alif
        self.assertEqual(skeleton("يَعۡمَلُونَ"), skeleton("تَعۡمَلُونَ"))  # dots are not the rasm
        self.assertEqual(skeleton("زَكَرِيَّآءُ"), skeleton("زَكَرِيَّا"))  # nor the hamzah on the line
        self.assertNotEqual(skeleton("لِّجَبۡرَئِيلَ"), skeleton("لِّجِبۡرِيلَ"))  # a seat added is a tooth added

    def test_planted_full_alif(self):
        """2:148:4 as written before the ruling: Ibn ʿĀmir's مولاها with a full alif for the yāʾ."""
        from pipeline.farsh_text import check
        c = case(self.HAFS, "بفتح اللام (مولاها)", "wafi 212", ("2:148:4",))
        e = check(c, groups(self.HAFS, "مُوَلَّاهَاۖ"))
        self.assertTrue(any("changes the rasm" in x for x in e), e)
        self.assertEqual(check(c, groups(self.HAFS, "مُوَلَّىٰهَاۖ")), [])

    def test_planted_respelling_at_an_unlisted_slot(self):
        """A real rasm difference passes only at its listed slot: وقالوا without wāw at 2:116:1, not elsewhere."""
        from pipeline.farsh_rasm import problems
        self.assertEqual(problems("2:116:1", "وَقَالُواْ", "قَالُواْ"), [])
        self.assertTrue(problems("2:91:1", "وَقَالُواْ", "قَالُواْ"))

    def test_planted_full_letters_at_9_19(self):
        """Ibn Wardān's سقاة / عمرة 9:19 as written before Eisa's ruling of 2026-12-05 (the rasm's marks): in full
        letters, the yāʾ and the alif dropped. Refused now that the slots are out of OPEN; the rasm spelling, the
        unread letter with the round zero (U+0652), passes, and the data has it."""
        from pipeline.farsh_rasm import OPEN, problems
        old = {"9:19:2": ("سِقَايَةَ", "سُقَاةَ"), "9:19:4": ("وَعِمَارَةَ", "وَعَمَرَةَ")}
        new = {"9:19:2": "سُقَايْةَ",
               "9:19:4": "وَعَمَاْرَةَ"}
        t9 = yamlio.safe_load((DATA / "farsh_text" / "009.yaml").read_text(encoding="utf-8"))
        for s, (hafs, full) in old.items():
            self.assertNotIn(s, OPEN)
            self.assertTrue(problems(s, hafs, full), s)
            self.assertEqual(problems(s, hafs, new[s]), [], s)
            g = next(g for g in t9[s]["groups"] if "ibn_wardan" in g["readers"] and g["text"] != t9[s]["hafs"])
            self.assertEqual(g["text"], new[s])
            self.assertNotIn("۟", g["text"])  # KFGQPC's round zero is U+0652; U+06DF is another sign there

    def test_the_data_keeps_the_rasm(self):
        from pipeline.farsh_rasm import scan
        self.assertEqual(scan(), [])

    def test_no_stale_listing(self):
        """Every RASM and OPEN slot has a group that changes the skeleton (else the listing hides nothing and goes)."""
        from pipeline.farsh_rasm import OPEN, RASM, skeleton
        per = {}
        for f in sorted((DATA / "farsh_text").glob("*.yaml")):
            per.update(yamlio.safe_load(f.read_text(encoding="utf-8")) or {})
        for s in list(RASM) + list(OPEN):
            e = per[s]
            self.assertTrue(any(skeleton(g["text"]) != skeleton(e["hafs"]) for g in e["groups"]), s)


if __name__ == "__main__":
    unittest.main()
