"""Single words as their pages read them: the farsh texts, which is read first, the rasm's letters, and what the farsh
files say of them. No Arabic of the books is typed here."""
import copy
import re
import unittest
from pathlib import Path

from checks.farsh_rasm import RASM, skeleton
from mushaf_core import yamlio
from mushaf_model import sources
from mushaf_model.api import hafs_text

from . import shared
from .shared import ABU_JAFAR, KHALAF, YAQUB, nfc, word_nfc, word_of


M = shared.mushaf()


def wujuh(rawi: str, slot: str, m=None) -> list[str]:
    """The rāwī's farsh texts at the slot, the default first."""
    return [nfc(t) for t in (m or M).farsh_texts(rawi, slot)]


def file_order(rawi: str, slot: str) -> list[str]:
    """The same in the order of data/farsh_text."""
    return [g["text"] for g in sources.farsh_texts()[slot]["groups"] if rawi in g["readers"]]


ROOT = Path(__file__).resolve().parent.parent
TILTERS = ("khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ishaq", "idris")


class FarshOrder(unittest.TestCase):
    """The wajh the book prefers, or names first, is the default (`first` in data/farsh_text); the others stay after it."""
    # (slot, rāwī): (the default's mark, the pages)
    FIRST = {("2:220:22", "bazzi"): "لَا۬عۡنَتَكُمۡۚ",      # budur 49, wafi 219
             ("3:169:2", "hisham"): "يَحۡسَبَنَّ",          # wafi 240
             ("6:90:6", "ibn_dhakwan"): "ٱقۡتَدِهِۦۗ",      # wafi 262, budur 106
             ("7:165:15", "shuba"): "بَـِٔيسِۭ",            # wafi 276
             ("14:37:17", "hisham"): "أَفۡـِٔـۧدَةٗ",        # wafi 303
             ("43:35:5", "hisham"): "لَمَّا",               # wafi 293
             ("43:19:8", "qalun"): "أَٰـ۬شۡهِدُواْ",         # wafi 357
             ("12:80:2", "bazzi"): "ٱسۡتَٰيَسُواْ",         # wafi 296-297, the five places
             ("12:87:8", "bazzi"): "تَايَسُواْ",
             ("12:110:3", "bazzi"): "ٱسۡتَٰيَسَ",
             ("13:31:20", "bazzi"): "يَايَسِ",
             ("12:23:11", "hisham"): "هِئۡتَ"}             # budur 161, wafi 295

    def test_the_first_wajh_is_read_and_the_other_offered(self):
        for (s, r), want in self.FIRST.items():
            w = wujuh(r, s)
            self.assertEqual((w[0], len(w)), (nfc(want), 2), f"{r} {s}")
        self.assertEqual(len(wujuh("bazzi", "12:87:14")), 2)
        self.assertNotEqual(list(M.farsh_texts("bazzi", "12:87:14")), file_order("bazzi", "12:87:14"))

    def test_without_first_the_file_s_order_stands(self):
        """The planted fault: `first` taken off the groups, every place falls back to the other wajh."""
        def edit(d):
            for e in d.values():
                for g in e["groups"]:
                    g.pop("first", None)
        files = {s.split(":")[0].zfill(3) for s, _ in self.FIRST}
        with shared.planted({f"farsh_text/{f}.yaml": edit for f in files}) as m:
            for (s, r), want in self.FIRST.items():
                self.assertNotEqual(wujuh(r, s, m)[0], nfc(want), f"{r} {s}")

    def test_a_saved_choice_means_the_same_reading(self):
        """A choice is saved as the word's text, a link counts in the file's order (engine/tests/page_keys.rs): neither follows
        the default."""
        for (s, r) in self.FIRST:
            order = file_order(r, s)
            self.assertEqual(sorted(order), sorted(M.farsh_texts(r, s)))
            for t in order:   # (al-Bazzī's ṣilah of the mīm, 2:220:22, is written on either of his)
                self.assertEqual(word_nfc(r, s, **{f"farsh:{s}": t}).replace("مُۥ", "مۡ"), nfc(t), f"{r} {s}")


class FirstEdit(unittest.TestCase):
    """The farsh editor's `first` refuses what gives no order."""
    GROUPS = [{"text": "a", "readers": ["hafs", "hisham"], "khulf": ["hisham"], "base": True},
              {"text": "b", "readers": ["hisham", "qalun"], "khulf": ["hisham"]}]

    def put(self, r, t):
        from tools.editor import _put_first
        groups, errs = copy.deepcopy(self.GROUPS), []
        _put_first(groups, [{"readers": [r], "text": t}], errs.append)
        return groups, errs

    def test_it_names_the_group(self):
        got, errs = self.put("hisham", "b")
        self.assertEqual((errs, got[1]["first"], got[0].get("first")), ([], ["hisham"], None))

    def test_one_reading_or_a_word_not_his_is_refused(self):
        self.assertTrue(self.put("qalun", "b")[1])
        self.assertTrue(self.put("hisham", "c")[1])


class ShubahLadunni(unittest.TestCase):
    """18:76:12: Shuʿbah's sākin dāl with ishmām (wafi 313), then the ikhtilās of its ḍammah (budur 195)."""

    def test_two_wujuh_the_ishmam_first(self):
        self.assertEqual([k.partition(" +")[2].partition("@")[0] for k in M.farsh_texts("shuba", "18:76:12")],
                         ["ishmam", "ikhtilas"])
        self.assertEqual(len(M.farsh_texts("qalun", "18:76:12")), 1)

    def test_a_cite_of_another_book_is_refused(self):
        from mushaf_core.farsh import CITE
        self.assertTrue(CITE.match("budur 195"))
        self.assertFalse(CITE.match("print 293"))


class RasmOverPrint(unittest.TestCase):
    """The rasm decides over a print (ruled 2026-12-17): 7:141:2 for Ibn ʿĀmir with the alif of the Shāmī muṣḥafs (al-Muqniʿ,
    ed. Qamḥāwī pp. 108, 115), 71:25:2 for Abū ʿAmr with the two teeth of every muṣḥaf (p. 24)."""

    def test_the_letters_of_the_mushafs(self):
        for r in ("hisham", "ibn_dhakwan"):
            self.assertEqual(skeleton(word_nfc(r, "7:141:2")), skeleton("انجاكم"), r)
        for r in ("duri_abuamr", "susi"):
            self.assertEqual(skeleton(word_nfc(r, "71:25:2")), skeleton(hafs_text("71:25:2")), r)

    def test_the_prints_letters_are_not_them(self):
        """The planted fault: the words as the prints write them, the text before."""
        self.assertNotEqual(skeleton("أَنجَىٰكُم"), skeleton("انجاكم"))
        self.assertNotEqual(skeleton("خَطَٰيَٰهُمۡ"), skeleton(hafs_text("71:25:2")))

    def test_every_entry_cites_a_rasm_book_or_says_why_not(self):
        def bare(table):
            return [s for s, c in table.items() if not re.search(r"al-Muqniʿ|al-Tabyīn|al-Nashr|rasm books", c)]
        self.assertEqual(bare(RASM), [])
        self.assertEqual(bare({**RASM, "2:116:1": "without wāw (wafi 208)"}), ["2:116:1"])


class FarshWanted(unittest.TestCase):
    """4:81:7's `wanted` says what the text lacks, for those who read it so (idah 69)."""

    def test_who_has_it(self):
        for r in ("duri_abuamr", "susi", "khalaf_an_hamzah", "khallad"):
            self.assertIn("4:81:8", word_of(r, "4:81:7").wanted or "", r)
        for r in YAQUB + KHALAF + ABU_JAFAR:
            self.assertIsNone(word_of(r, "4:81:7").wanted, r)

    def test_an_empty_one_is_refused(self):
        from mushaf_core import farsh
        d = farsh.texts(4)["4:81:7"]
        opts = farsh.options("4:81:7", farsh.books(4))
        self.assertEqual(farsh.place_problems("4:81:7", d, opts), [])
        next(g for g in d["groups"] if "wanted" in g)["wanted"] = ""
        self.assertIn("`wanted` must say", " ".join(farsh.place_problems("4:81:7", d, opts)))


class FarshOfTheThree(unittest.TestCase):
    """Abū Jaʿfar's ḍamm of the sīn at every place of idah 209's list; 8:60:10 Ruways alone (idah 42, 267)."""

    def test_usr_yusr_every_place_of_the_list(self):
        places = ("2:185:31", "2:185:35", "2:280:4", "9:117:12", "18:73:10", "18:88:13", "51:3:2", "65:4:28", "65:7:24",
                  "65:7:25", "87:8:2", "92:7:2", "92:10:2", "94:5:3", "94:5:4", "94:6:3", "94:6:4")
        for s in places:
            self.assertIn("سۡ", word_of("hafs", s).text, s)
            for r in ABU_JAFAR:
                self.assertIn("سُ", word_of(r, s).text, (r, s))
            for r in YAQUB + KHALAF:
                self.assertIn("سۡ", word_of(r, s).text, (r, s))

    def test_turhibun_ruways_alone(self):
        s = "8:60:10"
        self.assertNotEqual(word_of("ruways", s).text, word_of("hafs", s).text)
        self.assertEqual(word_of("rawh", s).text, word_of("hafs", s).text)
        book = yamlio.safe_load((ROOT / "data/farsh_books/008.yaml").read_text(encoding="utf-8"))
        entry = next(e for e in book if "8:60:10" in e["place"])
        own = [o for o in entry["options"] if not o.get("base")]
        self.assertEqual([o["readers"] for o in own], [["ruways"]])


class TushrikunOfAlRum(unittest.TestCase):
    """Tāʾ of address in يشركون: one place in al-Rūm, 30:40 (wafi 286; budur 249), not 30:33 nor 30:35."""
    # wafi 286 is said of 30:40:22 alone: breaks if data/farsh_books gives it to 30:33:18 or 30:35:10
    def test_one_place(self):
        for r in TILTERS:
            self.assertNotEqual(word_of(r, "30:40:22").text, word_of("hafs", "30:40:22").text, r)
            for s in ("30:33:18", "30:35:10"):
                self.assertEqual(word_of(r, s).text, word_of("hafs", s).text, (r, s))


if __name__ == "__main__":
    unittest.main()
