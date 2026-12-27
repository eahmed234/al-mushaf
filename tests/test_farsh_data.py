"""What data/farsh_books and data/farsh_text say at single places, each read on the page it names: the reader of an option,
the cite of a place, a word that is not farsh. The checks of every entry are tests/test_farsh_written.py's."""
import unittest

from checks import farsh as kfgqpc_table
from checks import farsh_rasm, farsh_written
from mushaf_core import farsh, yamlio
from mushaf_core.paths import DATA
from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import words
from mushaf_model.api import Mushaf

from . import needs

BOOKS = {n: farsh.books(n) for n in range(1, 115)}
TEXTS = farsh.all_texts()
ABU_JAFAR = ["ibn_wardan", "ibn_jammaz"]


def at(slot: str) -> list[dict]:
    """The options of the place, none where the word is not farsh."""
    return farsh.options(slot, BOOKS[int(slot.split(":")[0])])


def has(slot: str, rawi: str, cite: str, part: str = "") -> bool:
    return any(o["cite"] == cite and rawi in o["readers"] and part in o["reading"] for o in at(slot))


def cites(slot: str, rawi: str) -> list[str]:
    return [o["cite"] for o in at(slot) if rawi in o["readers"]]


def group(slot: str, rawi: str) -> dict:
    return next(g for g in TEXTS[slot]["groups"] if rawi in g["readers"])


class Files(unittest.TestCase):
    def test_every_file_is_in_the_form_it_is_written_in(self):
        for n in range(1, 115):
            f = farsh.path("farsh_books", n)
            self.assertEqual(f.read_text(encoding="utf-8"), farsh.books_text(n, BOOKS[n]), f.name)
            f, t = farsh.path("farsh_text", n), farsh.texts(n)
            self.assertEqual(f.exists(), bool(t), f.name)   # (a sūrah with no farsh word has no file)
            if t:
                self.assertEqual(f.read_text(encoding="utf-8"), farsh.texts_text(n, t), f.name)
        self.assertEqual(len(list((DATA / "farsh_text").glob("*.yaml"))), 105)

    def test_a_file_in_another_form_is_not_equal_to_its_dump(self):
        t = farsh.path("farsh_books", 2).read_text(encoding="utf-8").replace("cite: wafi", "cite:  wafi", 1)
        self.assertNotEqual(t, farsh.books_text(2, farsh.parse(t)))

    def test_a_comment_inside_a_file_is_refused(self):
        self.assertEqual(farsh.parse("# the first line\n- a\n"), ["a"])
        with self.assertRaisesRegex(ValueError, "line 2: a comment"):
            farsh.parse("# the first line\n# lost\n- a\n")

    def test_readers_table_names_real_ruwat(self):
        d = yamlio.safe_load((DATA / "readers.yaml").read_text(encoding="utf-8"))
        for section in d.values():
            for name, ids in section.items():
                self.assertTrue(ids and set(ids) <= set(RUWAT), name)


class NoFarsh(unittest.TestCase):
    """Words the books' statements do not reach: no entry in either file."""
    WHY = {
        "2:282:67": "idah 220: the fatḥ is the word before's (2:282:66)",
        "2:20:23": "the statement of الأكل is not of this word", "7:125:2": "wafi 222: the word is أنا, not this one",
        "2:258:23": "idah 203-205 name the words of الميت by their places; this is not among them",
        "3:199:4": "wafi 241: Hishām's added bāʾ is at 3:184:11",
        "3:160:2": "idah 195, wafi 202-203 speak of the rāʾ's vowel: this one is jussive",
        "9:14:6": "idah 195, wafi 202-203: jussive too", "47:7:7": "idah 195, wafi 202-203: jussive too",
        "22:54:16": "wafi 301 lists Ibn Kathīr's stops with the yāʾ: this is not among them",
        "1:7:4": "idah 54-55: the hāʾ of the plural is uṣūl",
        "2:24:2": "the sakt on الم is uṣūl, not this لم's",
        "3:13:17": "wafi 259-261: the imālah of رأى is not this word's",
        "4:49:13": "wafi 247 is 4:77's",
        "5:2:32": "idah 239's word is أن (5:2:31)",
        "5:3:17": "wafi 224, idah 209: the noun, not the verb",
        "6:99:37": "wafi 263's word is the noun before it (6:99:35)",
        "7:23:7": "wafi 275's word is 7:149:14", "7:28:15": "wafi 202-203: a word with a pronoun",
        "7:51:4": "wafi 201: the pronoun هو", "7:73:30": "no statement of a page reaches it",
        "9:58:9": "wafi 231: the noun رضوان", "9:49:4": "idah 209: the noun الأذن",
        "4:122:21": "wafi 201: the verb قيل, not the noun", "6:34:21": "wafi 204: النبيء, not this word",
        "8:40:9": "wafi 271: the particle نعم",
    }

    def test_no_entry_and_no_text(self):
        for s, why in self.WHY.items():
            self.assertIn(s, words())
            self.assertEqual(at(s), [], f"{s}: {why}")
            self.assertNotIn(s, TEXTS, f"{s}: {why}")

    def test_an_entry_all_read_as_hafs_has_no_text(self):
        """9:70:12 (wafi 210): the last two of the sūrah are Hishām's (9:114), so here all twenty read the yāʾ."""
        self.assertTrue(at("9:70:12") and all(o.get("base") for o in at("9:70:12")))
        self.assertNotIn("9:70:12", TEXTS)

    def test_the_place_beside_it_has_one(self):
        for s in ("2:282:66", "4:77:47", "5:2:31", "6:99:35", "7:149:14", "9:61:7", "9:114:4", "4:61:2", "7:44:20", "13:4:21"):
            self.assertTrue(at(s) and s in TEXTS, s)

    def test_a_statement_not_of_this_place(self):
        """The place is farsh, and this cite is not what is said of it."""
        for s, cite in (("6:22:2", "wafi 266"), ("4:54:13", "wafi 210"), ("2:119:2", "wafi 251")):
            self.assertFalse(any(o["cite"] == cite for o in at(s)), s)


class Statements(unittest.TestCase):
    """data/farsh_books at single places: (slot, rāwī, cite, a word of the reading)."""
    SAID = [
        ("2:98:8", "qalun", "wafi 207", "بإثبات الهمز"), ("2:124:3", "hisham", "wafi 210", "بفتح الهاء"),
        ("2:140:2", "hafs", "wafi 211", ""), ("3:80:2", "susi", "wafi 202", "بإسكان"),
        ("3:80:2", "duri_abuamr", "wafi 203", "اختلاس"), ("4:11:41", "ruways", "idah 231", ""),
        ("4:11:47", "ruways", "idah 231", ""), ("4:11:47", "khallad", "wafi 243", ""), ("4:77:47", "hafs", "wafi 247", ""),
        ("4:162:24", "hafs", "wafi 250", "بالنون"), ("4:163:13", "hisham", "wafi 210", ""),
        ("5:2:29", "shuba", "wafi 250", "بتسكين"), ("5:8:11", "shuba", "wafi 250", "بتسكين"),
        ("5:32:30", "duri_abuamr", "wafi 251", ""), ("5:45:12", "qalun", "wafi 251", ""), ("5:62:9", "bazzi", "wafi 251", ""),
        ("5:63:9", "bazzi", "wafi 251", ""), ("5:110:37", "qalun", "wafi 235", "طائرا"), ("6:99:35", "khallad", "wafi 263", ""),
        ("6:128:2", "hafs", "wafi 266", ""), ("7:143:9", "susi", "wafi 211", "بسكون"), ("7:149:14", "khallad", "wafi 275", "بـتاء"),
        ("7:161:16", "hisham", "wafi 203", "بتاء"), ("7:188:23", "qalun", "wafi 222", "بإثبات"),
        ("8:17:10", "khallad", "wafi 279", ""), ("8:17:11", "khallad", "wafi 279", "برفع"), ("8:37:1", "khallad", "wafi 240", "بضم"),
        ("8:42:6", "bazzi", "wafi 279", "بكسر"), ("9:64:4", "bazzi", "wafi 206", "بتخفيف"), ("9:100:18", "bazzi", "wafi 283", ""),
        # al-Īḍāḥ's, for the three
        ("2:54:13", "ruways", "idah 195", "بإتمام"), ("2:54:20", "ruways", "idah 195", "بإتمام"),
        ("2:259:42", "rawh", "idah 153", "بحذف الهاء"), ("4:58:18", "ibn_wardan", "idah 219", "بإسكان العين"),
        ("5:2:31", "ruways", "idah 239", "بفتح الهمزة"), ("6:90:6", "rawh", "idah 153", "بحذف الهاء"),
        ("6:98:7", "ishaq", "idah 251", "بفتح القاف"), ("7:35:14", "ruways", "idah 194", "بفتح"),
        ("9:117:12", "ibn_wardan", "idah 208", "بضم"),
    ]
    NOT_SAID = [
        ("2:54:13", "ruways", "wafi 202", ""), ("2:54:20", "ruways", "wafi 202", ""), ("2:259:42", "rawh", "wafi 223", "بإثبات"),
        ("3:33:7", "hisham", "wafi 210", "بفتح الهاء"), ("4:58:18", "ibn_wardan", "wafi 227", ""),
        ("5:2:29", "shuba", "idah 239", ""), ("5:8:11", "shuba", "idah 239", ""), ("5:2:31", "ruways", "wafi 250", "بكسر"),
        ("6:98:7", "ishaq", "idah 251", "بكسر"), ("7:180:8", "duri_kisai", "wafi 277", "بفتح"), ("8:9:11", "qunbul", "wafi 278", "بفتح"),
    ]

    # a statement made of a word wherever it stands: every place it reaches
    REACHES = {
        "idah 197": ["2:96:25"], "idah 210": ["2:168:11", "2:208:10"], "idah 213": ["3:49:37", "3:154:55"],
        "wafi 238": ["3:140:3"], "idah 189": ["3:167:4", "4:77:5"], "wafi 210": ["4:125:12", "9:114:4", "9:114:20", "19:41:4"],
        "wafi 231": ["5:2:23"], "wafi 257": ["6:40:2", "6:46:2", "6:47:2"], "wafi 269": ["7:3:14"],
        "wafi 271": ["7:44:20", "7:114:2"], "idah 194": ["7:35:14", "7:49:11"], "wafi 222": ["7:143:39"],
        "wafi 279": ["8:17:3", "8:42:3"], "wafi 251": ["9:61:7", "9:61:9"], "idah 301": ["18:86:10"], "wafi 243": ["41:29:6"],
    }

    def test_a_statement_reaches_every_place_of_its_word(self):
        for cite, slots in self.REACHES.items():
            for s in slots:
                self.assertTrue(any(o["cite"] == cite for o in at(s)) and s in TEXTS, (cite, s))
        self.assertTrue(all(o.get("base") for o in at("5:16:6")))   # wafi 231: Shuʿbah leaves the second one of the sūrah

    def test_said(self):
        for x in self.SAID:
            self.assertTrue(has(*x), x)

    def test_not_said(self):
        for x in self.NOT_SAID:
            self.assertFalse(has(*x), x)

    def test_who_alone_reads_it(self):
        for s, cite, rs in (("6:128:2", "wafi 266", ["hafs"]), ("4:163:13", "wafi 210", ["hisham"]), ("5:45:12", "wafi 251", ["qalun", "warsh"])):
            self.assertTrue(any(o["cite"] == cite and o["readers"] == rs for o in at(s)), s)

    def test_the_one_cite_of_a_rawi(self):
        """Where al-Īḍāḥ names the rāwī, his reading rests on it and not on his aṣl (idah 226)."""
        for s, r, want in (("2:144:34", "rawh", "idah 200"), ("2:229:18", "ishaq", "idah 215"), ("3:146:1", "ibn_wardan", "idah 112"),
                           ("4:136:9", "ruways", "idah 236")):
            self.assertEqual(cites(s, r), [want], s)
        self.assertEqual([o["cite"] for o in at("3:109:10") if "ruways" in o["readers"] and not o.get("base")], ["idah 191"])
        self.assertEqual({o["cite"] for s in ("6:32:7", "6:32:8") for o in at(s)}, {"wafi 256"})

    def test_huwa_for_ruways(self):
        """idah 192: with the ḍamm, not the iskān of wafi 201."""
        mine = [o["reading"] for o in at("2:85:19") if "ruways" in o["readers"]]
        self.assertTrue(mine and not any("بإسكان" in x for x in mine))

    def test_the_two_things_said_of_nukaffir(self):
        """2:271:13: the nūn, then the jazm (wafi 227)."""
        self.assertEqual(sorted(o["reading"] for o in at("2:271:13") if "ibn_wardan" in o["readers"]), ["بالنون", "بجزم الراء"])

    def test_khallad_has_both_at_2_245(self):
        mine = [o for o in at("2:245:14") if "khallad" in o["readers"]]   # wafi 220
        self.assertTrue(len(mine) == 2 and all("khallad" in o["khulf"] for o in mine))

    def test_al_awlayan_of_abu_jafar(self):
        mine = [o for o in at("5:107:14") if "ibn_wardan" in o["readers"]]   # idah 241 fn 3
        self.assertTrue(mine and all("الأوليان" in o["reading"] for o in mine))

    def test_an_usul_rule_gives_abu_jafars_reading(self):
        """idah 110: the word is his hamz_mufrad's; the entry says so."""
        e = next(e for e in BOOKS[2] if "2:260:30" in e["place"])
        self.assertIn("ibn_wardan", e["usul"])

    def test_base_where_hafs_has_two(self):
        """An option is `base` only where all its readers read Ḥafṣ's word: his second wajh (30:54 wafi 281, 52:37 wafi 364) is
        not, since others read it alone."""
        self.assertEqual(shared_second(e for es in BOOKS.values() for e in es), [])
        self.assertFalse(next(o for o in at("30:54:5") if "qalun" in o["readers"] and "hafs" in o["readers"]).get("base"))

    def test_a_shared_second_wajh_marked_base_is_caught(self):
        two = [{"readers": ["shuba", "hafs"], "khulf": ["hafs"], "reading": "a", "base": True},
               {"readers": ["qalun", "hafs"], "khulf": ["hafs"], "reading": "b", "base": True}]
        self.assertEqual(shared_second([{"place": ["30:54:5"], "options": two}]), [("30:54:5", "b")])


def shared_second(entries) -> list[tuple[str, str]]:
    """Options marked `base` that hold Ḥafṣ by khulf after his first, and have a reader who does not read the first."""
    out = []
    for e in entries:
        his = [o for o in e["options"] if o.get("base") and "hafs" in o["khulf"]]
        out += [(e["place"][0], o["reading"]) for o in his[1:] if not set(o["readers"]) <= set(his[0]["readers"])]
    return out


class Texts(unittest.TestCase):
    """data/farsh_text at single places."""

    def test_ashar_of_abu_jafar(self):
        """idah 270: the sukūn on the ʿayn in the three, and the alif of اثنا drawn out (his print, pp. 192, 235)."""
        for s, t in (("9:36:7", "عۡشَرَ"), ("12:4:9", "عۡشَرَ"), ("9:36:6", "\u0671\u062b\u06e1\u0646\u064e\u0627\u0653")):
            self.assertEqual((group(s, "ibn_wardan")["text"], group(s, "ibn_wardan")["readers"]), (t, ABU_JAFAR), s)

    def test_ibn_wardans_two_at_9_19(self):
        """idah 269, in Ḥafṣ's letters: the one not read has the round zero (U+0652; U+06DF is another sign in KFGQPC's)."""
        for s, t in (("9:19:2", "سُقَايْةَ"), ("9:19:4", "وَعَمَاْرَةَ")):
            got = [g["text"] for g in TEXTS[s]["groups"] if "ibn_wardan" in g["readers"] and not g.get("base")]
            self.assertEqual(got, [t], s)

    def test_nabi_of_abu_jafar_is_as_hafs(self):
        """idah 115, budur 36, 71, 109, 120: with the yāʾ, not Nāfiʿ's hamz."""
        for s in ("2:91:24", "3:146:3", "6:112:4", "7:94:6"):
            self.assertTrue(group(s, "ibn_wardan").get("base"), s)
            self.assertFalse(group(s, "qalun").get("base"), s)
        self.assertTrue(all(o.get("base") for o in at("2:61:52") if "ibn_wardan" in o["readers"]))

    def test_ibrahim_of_hisham_in_baraah(self):
        self.assertNotEqual(group("9:114:4", "hisham")["text"], TEXTS["9:114:4"]["hafs"])   # wafi 210

    def test_ishmam_of_a_sakin_sad_before_a_dal(self):
        """wafi 247: every ṣād sākinah before a dāl, for Ḥamzah and al-Kisāʾī (idah: Ruways and Khalaf)."""
        for s in ("6:46:23", "6:157:28", "6:157:35"):
            g = next(g for g in TEXTS[s]["groups"] if g.get("feature"))
            self.assertEqual(g["readers"], ["khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ruways", "ishaq", "idris"], s)

    @needs.sources
    def test_raf_of_the_name_at_4_34(self):
        """4:34:21 (budur 79; the prints of Yaʿqūb and Khalaf, p. 84): the ḍammah; Abū Jaʿfar's fatḥah."""
        for r, v in (("ruways", "\u064f"), ("rawh", "\u064f"), ("ishaq", "\u064f"), ("idris", "\u064f"), ("ibn_wardan", "\u064e")):
            w = next(w for w in Mushaf().read(r, "4:34") if w.slot == "4:34:21")
            self.assertEqual(w.text[-3:], "\u0647" + v + "\u06da", r)

    # slot → (rāwī, marks his text has as his print writes them, a spelling that leaves the rasm)
    RASM = {"1:6:2": ("qunbul", "صۜ", "ٱلسِّرَٰطَ"), "16:121:6": ("ruways", "صۜ", "سِرَٰطٖ"), "5:89:10": ("ibn_dhakwan", "عَٰ", "عَاقَدتُّمُ"),
            "10:16:8": ("qunbul", "اْ", "وَلَ"), "8:42:29": ("qalun", "ـۧ", "حَيِيَ"), "19:19:6": ("warsh", "اَۧ", "لِيَهَبَ"),
            "9:19:2": ("ibn_wardan", "يْ", "سُقَاةَ"), "9:19:4": ("ibn_wardan", "اْ", "وَعَمَرَةَ")}

    def test_spelt_with_marks_on_hafss_letters(self):
        for s, (r, marks, full) in self.RASM.items():
            mine = [g["text"] for g in TEXTS[s]["groups"] if r in g["readers"]]
            self.assertTrue(any(marks in t for t in mine), s)
            for t in mine:
                self.assertEqual(farsh_rasm.problems(s, words()[s], t), [], s)
            self.assertTrue(farsh_rasm.problems(s, words()[s], full), s)


@needs.sources
class AgainstKfgqpc(unittest.TestCase):
    """The table of the farsh places against KFGQPC's eight: (pairs both have, pairs only KFGQPC differs at, pairs only the table
    has). A count changes only with a reason in the commit; al-Baqarah's is tests/test_farsh_kfgqpc.py's. (al-Anʿām's 18 only of
    KFGQPC's became 16 with Warsh's v3.0: v2.1 wrote a second alif in the word of 6:143:10 and 6:144:8, آٰ, v3.0 a maddah. With the
    v3.0 of al-Sūsī and Qālūn: 6:122:1, 7:98:1 and 7:100:1 are one word; 8:64:1, 8:65:1, 8:70:1 and 9:73:1 have no direction mark at their
    end; and one more differs, 7:196:2, its first yāʾ written full, as Warsh's.)"""
    COUNTS = {3: (272, 8, 0), 4: (166, 23, 0), 5: (131, 15, 0), 6: (334, 15, 0), 7: (177, 20, 4), 8: (88, 3, 0), 9: (123, 14, 0)}
    # KFGQPC's letters do not show it: Ḥafṣ's ṣād with a small sīn is read as the ṣād the others read
    ONLY_TABLE = {("7:69:22", r) for r in ("shuba", "warsh", "qalun", "bazzi")}

    def test_counts(self):
        for n, want in self.COUNTS.items():
            r = kfgqpc_table.check(n)
            self.assertEqual((len(r["both"]), len(r["kfgqpc_only"]), len(r["table_only"])), want, n)
            self.assertEqual(set(map(tuple, r["table_only"])), self.ONLY_TABLE if n == 7 else set(), n)


class Judged(unittest.TestCase):
    def test_every_place_passes_the_checks(self):
        out: list[str] = []
        self.assertEqual(farsh_written.run(range(1, 115), out.append), 0, "\n".join(out[:20]))
        self.assertEqual(out, ["2930 farsh places, 0 problems"])

    def test_no_stale_rasm_listing(self):
        """Every slot of checks/farsh_rasm.py's RASM has a text that leaves Ḥafṣ's skeleton."""
        for s in farsh_rasm.RASM:
            d = TEXTS[s]
            self.assertTrue(any(farsh_rasm.skeleton(g["text"]) != farsh_rasm.skeleton(d["hafs"]) for g in d["groups"]), s)
        for s in ("7:161:18", "71:25:2"):   # Abū ʿAmr's خطايا has the two teeth of every muṣḥaf (2026-12-26; al-Tabyīn 579-580, 1232)
            self.assertNotIn(s, farsh_rasm.RASM)
            self.assertEqual(farsh_rasm.skeleton(group(s, "susi")["text"]), farsh_rasm.skeleton(TEXTS[s]["hafs"]), s)


if __name__ == "__main__":
    unittest.main()
