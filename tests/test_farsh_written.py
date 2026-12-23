"""The checks of the farsh files (checks/farsh_written.py, with the shape in mushaf_core/farsh.py, the rasm and the named
marks): each with the broken input it catches. The data passing them all is tests/test_farsh_data.py's."""
import copy
import unittest

from checks import farsh_written as FW
from checks.farsh_marks import misses, named
from checks.farsh_rasm import problems as rasm_problems
from checks.farsh_rasm import skeleton
from mushaf_core import farsh
from mushaf_core.farsh_features import check_feature
from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import words

AJ = ["ibn_wardan", "ibn_jammaz"]


def two(slot: str, text: str, reading: str, cite: str = "idah 270", readers=AJ, **group) -> tuple[list, dict]:
    """The two files of a sūrah with one place: `readers` read `text`, the others Ḥafṣ's word."""
    rest = [r for r in RUWAT if r not in readers]
    h = words()[slot]
    entry = {"place": [slot], "words": h, "options": [
        {"readers": list(readers), "khulf": [], "reading": reading, "cite": cite},
        {"readers": rest, "khulf": [], "reading": "كحفص (غير مذكورين)", "cite": cite, "base": True}]}
    place = {"hafs": h, "groups": [{"text": text, "readers": list(readers), "from": [f"{cite}: {reading}"], **group},
                                   {"text": h, "readers": rest, "base": True, "from": [f"{cite}: كحفص (غير مذكورين)"]}]}
    return [entry], {slot: place}


def judge(files) -> list[str]:
    entries, texts = files
    return [m for _, m in FW.sura(int(next(iter(texts)).split(":")[0]), entries, texts)]


class Shape(unittest.TestCase):
    """One fault planted at a time in a sound entry and place."""

    def setUp(self):
        self.files = two("9:36:7", "عۡشَرَ", "بإسكان العين")
        self.entry, self.option = self.files[0][0], self.files[0][0]["options"][0]
        self.place = self.files[1]["9:36:7"]
        self.group = self.place["groups"][0]

    def assertFound(self, says: str):
        got = judge(self.files)
        self.assertTrue(any(says in m for m in got), got)

    def test_sound(self):
        self.assertEqual(judge(self.files), [])

    def test_entry(self):
        for change, says in ((lambda e: e.update(place=["9:36:99"]), "is not a slot"), (lambda e: e.update(place=["2:10:12"]), "not in sūrah 9"),
                             (lambda e: e.update(place=[]), "not a list of slots"), (lambda e: e.update(words="x"), "`words` is not"),
                             (lambda e: e.update(options=[]), "no `options`"), (lambda e: e.update(book="idah"), "unknown keys"),
                             (lambda e: e.update(usul={"nobody": "x"}), "`usul` maps"),
                             (lambda e: e.update(usul={"qalun": "no_such_table: x"}), "names no rule table")):
            self.setUp()
            change(self.entry)
            self.assertFound(says)

    def test_option(self):
        for change, says in (({"readers": ["nafi"]}, "unknown rāwī ids"), ({"readers": AJ[::-1]}, "not in the order"),
                             ({"readers": []}, "names nobody"), ({"khulf": ["qalun"]}, "not among its readers"),
                             ({"cite": "idah"}, "cite 'idah'"), ({"cite": "futuh 12"}, "cite 'futuh 12'"), ({"reading": " "}, "no `reading`")):
            self.setUp()
            self.option.update(change)
            self.assertFound(says)

    def test_place(self):
        self.place["hafs"] = "x"
        self.assertFound("`hafs` is not the spine's")
        self.setUp()
        self.place["status"] = "edited"
        self.assertFound("unknown keys ['status']")
        self.setUp()
        self.place["note"] = ""
        self.assertFound("`note` is empty")

    def test_the_twenty_are_split_once(self):
        self.group["readers"] = ["ibn_wardan"]
        self.assertFound("no group reads for ['ibn_jammaz']")
        self.setUp()
        self.place["groups"][1]["readers"] = list(RUWAT)
        self.assertFound("`khulf` names a rāwī exactly where he is in two groups")
        self.setUp()
        self.group["khulf"] = ["ibn_wardan"]
        self.assertFound("`khulf` names a rāwī exactly where he is in two groups")
        self.setUp()
        self.group["first"] = ["ibn_wardan"]
        self.assertFound("not among its khulf")

    def test_the_two_files_agree(self):
        self.group["readers"], self.place["groups"][1]["readers"] = ["ibn_wardan"], [r for r in RUWAT if r != "ibn_wardan"]
        self.assertFound("the two files disagree")
        self.setUp()
        self.group["from"] = ["idah 269: بإسكان العين"]
        self.assertFound("no option 'idah 269")
        self.setUp()
        self.files[1]["9:36:8"] = self.place
        self.assertFound("no farsh place here in data/farsh_books")
        self.assertIn("data/farsh_text has no word for it", " ".join(m for _, m in FW.sura(9, self.files[0], {})))

    def test_base(self):
        self.place["groups"][1]["text"] = "عۡشَرَ"
        self.assertFound("the `base` group must hold the Ḥafṣ word")
        self.setUp()
        self.group["text"] = words()["9:36:7"]
        self.assertFound("a non-base group has the Ḥafṣ text")
        self.setUp()
        self.place["groups"][1]["feature"] = {"name": "ikhtilas", "at": 0}
        self.assertFound("the base group has a feature")

    def test_no_text(self):
        for t in (None, ""):
            self.group["text"] = t
            self.assertFound("no text")

    def test_two_groups_that_read_the_same(self):
        g = copy.deepcopy(self.group)
        self.group["readers"], g["readers"] = ["ibn_wardan"], ["ibn_jammaz"]
        self.place["groups"].append(g)
        self.assertFound("two groups read the same")

    def test_a_character_the_spine_does_not_have(self):
        self.group["text"] += "x"
        self.assertFound("characters outside the spine's")

    def test_a_file_that_is_no_list_or_map(self):
        self.assertEqual(FW.sura(9, {"a": 1}, {})[0][1], "is not a list of entries")
        self.assertEqual(FW.sura(9, [], ["a"])[0][1], "is not a map of places")
        self.assertTrue(FW.sura(9, ["a"], {}))
        self.assertTrue(FW.sura(9, self.files[0], {"9:36:7": {**self.place, "groups": ["a"]}}))

    def test_a_stop_that_does_not_decode(self):
        self.assertTrue(FW.stop_text_problems("هَx"))
        self.assertEqual(FW.stop_text_problems("هَادِۦ"), [])


class Features(unittest.TestCase):
    """A reading the letters cannot show has a feature of a closed set, on a letter its text has."""
    HAFS = "قِيلَ"
    ISHMAM = {"name": "ishmam", "at": 0, "of": "ِ", "into": "ُ"}

    def test_sound(self):
        self.assertEqual(check_feature(self.HAFS, self.ISHMAM), [])
        self.assertEqual(check_feature(self.HAFS, {"name": "ikhtilas", "at": 2}), [])
        self.assertEqual(judge(two("2:11:2", self.HAFS, "بإشمام", "wafi 201", feature=self.ISHMAM)), [])

    def test_faults(self):
        for f, says in (({"name": "tashil", "at": 0}, "not one of"), ({**self.ISHMAM, "at": 3}, "not in the text"),
                        ({**self.ISHMAM, "at": 2}, "is not in letter 2"), ({"name": "ishmam", "at": 0}, "missing"),
                        ({"name": "ikhtilas", "at": 1}, "no vowel")):
            got = judge(two("2:11:2", self.HAFS, "بإشمام", "wafi 201", feature=f))
            self.assertTrue(any(says in m for m in got), (f, got))


class NamedLetter(unittest.TestCase):
    def test_reads_the_pairs(self):
        self.assertEqual(named("بإسكان العين"), [("إسكان", "العين")])
        self.assertEqual(named("بفتح الياء وكسر الضاد"), [("فتح", "الياء"), ("كسر", "الضاد")])
        self.assertEqual(named("بإسكان ضم السين"), [("إسكان", "السين")])  # the ḍamm made a sukūn
        self.assertEqual(named("بفتح التاء/الياء وإسكان القاف"), [("فتح", "التاء/الياء"), ("إسكان", "القاف")])
        self.assertEqual(named("بضم الياء وكسر الزاي إلا في لا يحزنهم الفزع الأكبر فبفتح الياء وضم الزاي"),
                         [("ضم", "الياء"), ("كسر", "الزاي")])
        self.assertEqual(named("عند الابتداء بضم الهمزة"), [])  # the start after a pause: not the waṣl text

    def test_the_sukun_on_another_letter(self):
        """9:36:7 (idah 270, «بإسكان العين»), the sukūn put on the shīn."""
        self.assertEqual(misses("عۡشَرَ", "بإسكان العين"), [])
        got = judge(two("9:36:7", "عَشۡرَ", "بإسكان العين"))
        self.assertTrue(any("«إسكان العين»" in m and "sits on ش" in m for m in got), got)

    def test_merged_tanwin_carries_its_vowel(self):
        """لِسَبَإٖ 34:15 (KFGQPC's kasratān U+0656 before a letter it merges into): «كسر الهمزة» is on the hamzah."""
        self.assertEqual(misses("لِسَبَإٖ", "بكسر الهمزة منونة"), [])
        self.assertEqual(misses("ءَايَٰتٖ", "بكسر التاء"), [])
        self.assertTrue(misses("لِسَبَأَ", "بكسر الهمزة منونة"))  # a fatḥah is not the kasrah


class Rasm(unittest.TestCase):
    HAFS = "مُوَلِّيهَاۖ"

    def test_skeleton(self):
        self.assertEqual(skeleton("مُوَلَّىٰهَاۖ"), skeleton(self.HAFS))   # the dotless yāʾ with a dagger alif
        self.assertNotEqual(skeleton("مُوَلَّاهَاۖ"), skeleton(self.HAFS))  # a full alif
        self.assertEqual(skeleton("يَعۡمَلُونَ"), skeleton("تَعۡمَلُونَ"))  # dots are not the rasm
        self.assertEqual(skeleton("زَكَرِيَّآءُ"), skeleton("زَكَرِيَّا"))  # nor the hamzah on the line
        self.assertNotEqual(skeleton("لِّجَبۡرَئِيلَ"), skeleton("لِّجِبۡرِيلَ"))  # a seat added is a tooth added

    def test_a_full_alif_for_the_ya(self):
        """2:148:4: Ibn ʿĀmir's word (wafi 212) keeps the yāʾ's tooth."""
        SHAM = ["hisham", "ibn_dhakwan"]
        got = judge(two("2:148:4", "مُوَلَّاهَاۖ", "بفتح اللام", "wafi 212", SHAM))
        self.assertTrue(any("changes the rasm" in m for m in got), got)
        self.assertEqual(judge(two("2:148:4", "مُوَلَّىٰهَاۖ", "بفتح اللام", "wafi 212", SHAM)), [])

    def test_a_respelling_at_an_unlisted_slot(self):
        """A difference of the muṣḥafs passes at its listed slot alone: وقالوا without the wāw at 2:116:1."""
        self.assertEqual(rasm_problems("2:116:1", "وَقَالُواْ", "قَالُواْ"), [])
        self.assertTrue(rasm_problems("2:91:1", "وَقَالُواْ", "قَالُواْ"))


class SakinAfter(unittest.TestCase):
    """27:66:1 (wafi 336): the sukūn stands before the next word's own hamzah for those who read it so (Ibn Kathīr, Abū ʿAmr,
    Yaʿqūb), and is refused before Ḥafṣ's hamzat al-waṣl."""
    OWN = ["bazzi", "qunbul", "duri_abuamr", "susi", "ibn_wardan", "ibn_jammaz", "ruways", "rawh"]

    def found(self, readers) -> list[str]:
        entries, texts = two("27:66:1", words()["27:66:1"][:-1] + "ۡ", "بسكون لام بل", "wafi 336", readers)
        nxt = farsh.texts(27)["27:66:2"]
        entries += [e for e in farsh.books(27) if "27:66:2" in e["place"]]
        return [m for _, m in FW.sura(27, entries, {**texts, "27:66:2": nxt}) if "ends in a sukūn before a sākin" in m]

    def test_his_own_next_word_opens_on_a_hamzah(self):
        self.assertEqual(self.found(self.OWN), [])

    def test_hafss_next_word_does_not(self):
        self.assertTrue(self.found(["qalun", *self.OWN]))

    def test_the_last_word_meets_nothing(self):
        self.assertFalse(FW.meets_sakin(list(words())[-1], ["qalun"], {}))


if __name__ == "__main__":
    unittest.main()
