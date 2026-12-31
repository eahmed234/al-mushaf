"""KFGQPC's print as a check: what a difference is under its key and what only a writing convention is (checks/kfgqpc.py),
the eight riwāyāt word by word, and checks.api on the engine. No Arabic of the books is typed here."""
import contextlib
import io
import json
import re
import tempfile
import unittest
import zipfile
from collections import Counter
from pathlib import Path
from unittest import mock

from .needs import sources


def range_diffs(m, rawi: str, kw: dict) -> tuple[set, int]:
    """The slots of 1:1-2:20 where no text the rāwī's reading gives (default, or one switch: checks.api.candidates) is KFGQPC's
    word under the key, or the small wāw / yāʾ differ; and how many words were compared. `kw`: sūrah →
    {slot: KFGQPC's word} (tests/shared.kfgqpc_words)."""
    from checks.api import candidates
    from checks.kfgqpc import key, keys, small
    out, n = set(), 0
    for ref, su in (("1", 1), ("2:1-20", 2)):
        for s, c in candidates(m, rawi, ref).items():
            k = kw[su].get(s)
            if k is None or not c:
                continue
            n += 1
            hit = [x for x in c if key(x) in keys(k)]
            if not hit or small(k) not in {small(x) for x in hit}:
                out.add(s)
    return out, n


# the engine's differences: each a subset of `OLD` (2:1:1 is in data/kfgqpc_explained.yaml)
NOW = {"hafs": set(), "shuba": set(), "warsh": {"2:1:1"}, "qalun": {"2:1:1"}, "bazzi": set(),
       "qunbul": set(), "duri_abuamr": set(), "susi": set()}
# the most that may differ over 1:1-2:20 (2056 words): 14, Ḥafṣ and Shuʿbah at none
OLD = {"hafs": set(), "shuba": set(), "warsh": {"2:1:1", "2:4:10", "2:13:13"}, "qalun": {"2:1:1", "2:13:13"},
       "bazzi": {"2:5:5", "2:13:13", "2:20:4"}, "qunbul": {"2:5:5", "2:13:13", "2:20:4"}, "duri_abuamr": {"2:13:13"},
       "susi": {"1:3:2", "2:13:13"}}


class VowelKey(unittest.TestCase):
    """A vowel is a difference; a writing convention is not."""

    def test_a_vowel_is_a_difference(self):
        from checks.kfgqpc import key, kind
        self.assertNotEqual(key("وَٱلۡأَرۡحَامَ"), key("وَٱلۡأَرۡحَامِ"))
        self.assertEqual(kind(key("وَٱلۡأَرۡحَامَ"), key("وَٱلۡأَرۡحَامِ")), "vowels")
        self.assertNotEqual(key("يَحۡسَبُ"), key("يَحۡسِبُ"))
        self.assertNotEqual(key("عَهۡدِي"), key("عَهۡدِيَ"))  # a sukūn against a vowel
        self.assertNotEqual(key("كَلِمَٰتٗ"), key("كَلِمَٰتٞ"))  # fatḥ against ḍamm tanwīn

    def test_writing_conventions_are_not(self):
        from checks.kfgqpc import key
        self.assertEqual(key("مَرَضٗا"), key("مَرَضاٗ"))        # tanwīn on the alif
        self.assertEqual(key("بَغۡيَۢا"), key("بَغْياَۢ"))        # iqlāb tanwīn on the alif
        self.assertEqual(key("ٱلَّذِينَ"), key("اَ۬لذِينَ"))     # wasla seat and lām al-shamsiyyah
        self.assertEqual(key("وَٱلَّذِينَ"), key("وَاَلَّذِينَ"))
        self.assertEqual(key("لِلَّهِ"), key("لِلهِ"))
        self.assertEqual(key("طَعَامٖ"), key("طَعَامٍ"))        # open and stacked tanwīn
        from checks.kfgqpc import vowels
        self.assertEqual(vowels("ٱلۡهُدَىٰ"), vowels("الْهُد۪ىٰ"))  # the imālah mark stands for the fatḥah


class SmallMarks(unittest.TestCase):
    """The small wāw / yāʾ (a ṣilah, a yāʾ zāʾidah) are not in `key` but are counted by `small`."""

    def test_small(self):
        from checks.kfgqpc import key, small
        self.assertEqual(key("مِنۡهُ"), key("مِنۡهُۥ"))  # the key never saw it
        self.assertNotEqual(small("مِنۡهُ"), small("مِنۡهُۥ"))
        self.assertEqual(small("ٱلدَّاعِۦ"), (0, 1))


class EightRiwayat(unittest.TestCase):
    """The eight riwāyāt over 1:1-2:20 differ from the engine where `NOW` says and nowhere else."""
    @classmethod
    def setUpClass(cls):
        from mushaf_model.api import Mushaf
        cls.m = Mushaf()

    def test_eight_riwayat(self):
        from checks.kfgqpc import FILES

        from .shared import kfgqpc_words
        got, n = {}, 0
        for rawi in FILES:
            got[rawi], k = range_diffs(self.m, rawi, {1: kfgqpc_words(rawi, 1), 2: kfgqpc_words(rawi, 2)})
            n += k
        self.assertEqual(n, 2056)
        self.assertEqual(got, NOW)
        for rawi in FILES:
            self.assertLessEqual(NOW[rawi], OLD[rawi], rawi)

    def test_planted_text_error_is_caught(self):
        """One maddah lost in KFGQPC's Warsh that word differs."""
        from .shared import kfgqpc_words
        kw = {1: kfgqpc_words("warsh", 1), 2: dict(kfgqpc_words("warsh", 2))}
        s = next(s for s, w in kw[2].items() if "ٓ" in w and s not in NOW["warsh"] and int(s.split(":")[1]) <= 20)
        kw[2][s] = kw[2][s].replace("ٓ", "", 1)
        self.assertEqual(range_diffs(self.m, "warsh", kw)[0], NOW["warsh"] | {s})


class Load(unittest.TestCase):
    """A file of KFGQPC's is read alike from the mirror's JSON and from its own package (mushaf_core/kfgqpc.py)."""

    def package(self, d, *numbers, names=("a/data.json",)):
        f = Path(d) / "p.zip"
        verses = [{"sura_no": 1, "aya_no": i, "aya_text": "قَالَ\xa0" + n} for i, n in enumerate(numbers, 1)]
        with zipfile.ZipFile(f, "w") as z:
            for n in names:
                z.writestr(n, "\ufeff" + json.dumps(verses))
        return f

    def test_the_number_glyph_is_read_as_digits(self):
        from mushaf_core.kfgqpc import load
        with tempfile.TemporaryDirectory() as d:
            got = [a["aya_text"] for a in load(self.package(d, *(chr(0xFC00 + i) for i in range(12))))]
        self.assertEqual((got[0], got[11]), ("قَالَ\xa0١", "قَالَ\xa0١٢"))

    def test_a_number_joined_to_the_last_word_is_parted(self):
        from mushaf_core.kfgqpc import load
        with tempfile.TemporaryDirectory() as d:
            f = self.package(d, "\ufc00")
            with zipfile.ZipFile(f, "w") as z:
                z.writestr("a.json", json.dumps([{"sura_no": 1, "aya_no": 1, "aya_text": "قَالَ\ufc00"}]))
            self.assertEqual(load(f)[0]["aya_text"], "قَالَ\xa0١")

    def test_planted_wrong_number_and_a_second_text(self):
        from mushaf_core.kfgqpc import load
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "verse 1:2 closes with the number 3"):
                load(self.package(d, "\ufc00", "\ufc02"))
            with self.assertRaisesRegex(ValueError, "2 JSON files"):
                load(self.package(d, "\ufc00", names=("a.json", "b.json")))


class Kept(unittest.TestCase):
    """`load` answers from what it kept only for the same file read by the same reader."""

    def test_a_changed_file_or_reader_is_read_again(self):
        from mushaf_core import kfgqpc
        with tempfile.TemporaryDirectory() as d, mock.patch.object(kfgqpc, "CACHE", Path(d) / "c"), \
                mock.patch.object(kfgqpc, "SOURCES", Path(d)), mock.patch.object(kfgqpc, "_READ", {}):
            f = Path(d) / "p.json"
            write = lambda word: f.write_text(json.dumps([{"sura_no": 1, "aya_no": 1, "aya_text": word}]), encoding="utf-8")
            read = lambda: kfgqpc.load(f)[0]["aya_text"]
            write("a")
            self.assertEqual(read(), "a")
            kfgqpc.load(f)[0]["aya_text"] = "changed by a caller"
            self.assertEqual(read(), "a")
            (kept,) = (Path(d) / "c").iterdir()
            kept.write_text(json.dumps({**json.loads(kept.read_text(encoding="utf-8")), "verses": [{"aya_text": "kept"}]}),
                            encoding="utf-8")                                        # planted: tells a kept answer from a new one
            kfgqpc._READ.clear()
            self.assertEqual(read(), "kept")
            with mock.patch.object(kfgqpc, "_reader_hash", lambda: "another reader"):   # planted
                self.assertEqual(read(), "a")
            write("b")                                                              # planted
            self.assertEqual(read(), "b")
            self.assertEqual(len(list((Path(d) / "c").iterdir())), 1)                   # (one file for a source, replaced)
            with mock.patch.object(kfgqpc, "SOURCES", Path(d) / "elsewhere"):          # not a file of sources/: nothing is kept
                n = len(list((Path(d) / "c").iterdir()))
                write("c")
                self.assertEqual((read(), len(list((Path(d) / "c").iterdir()))), ("c", n))


class LoadWord(unittest.TestCase):
    """KFGQPC's v3.0 is a Word file: its verses, their numbers and its new letters (mushaf_core/kfgqpc.py)."""

    def read(self, *surahs, fill=True):
        """`load` of a Word file with these paragraphs, and a one-verse sūrah for each that lacks to 114 (`fill`)."""
        from mushaf_core.kfgqpc import load
        w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        ps = list(surahs) + ["name", "قَالَ\xa0\u06dd١"] * ((114 - len(surahs)) if fill else 0)
        body = "".join(f'<w:p><w:pPr><w:tabs><w:tab w:val="left"/></w:tabs></w:pPr><w:r><w:t>{p}</w:t></w:r></w:p>' for p in ps)
        body = body.replace("|", "</w:t></w:r><w:r><w:br/></w:r><w:r><w:t>")
        with tempfile.TemporaryDirectory() as d:
            with zipfile.ZipFile(Path(d) / "w.docx", "w") as z:
                z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body>{body}</w:body></w:document>')
            with zipfile.ZipFile(Path(d) / "p.zip", "w") as z:
                z.write(Path(d) / "w.docx", "a/text.docx")
                z.writestr("a/font.ttf", "")
            return load(Path(d) / "p.zip")

    def test_verses_and_surahs(self):
        got = self.read("قَالَ|قَالُواْ\xa0\u06dd١ قُلْ\xa0\u06dd٢")
        self.assertEqual(got[:3], [{"sura_no": 1, "aya_no": 1, "aya_text": "قَالَ قَالُواْ\xa0١"}, {"sura_no": 1, "aya_no": 2, "aya_text": "قُلْ\xa0٢"},
                                   {"sura_no": 2, "aya_no": 1, "aya_text": "قَالَ\xa0١"}])
        self.assertEqual((len(got), got[-1]["sura_no"]), (115, 114))

    def test_new_letters_as_the_older_texts_write_them(self):
        from mushaf_core.kfgqpc import v3
        for new, old in (("\u0870\u06ec", "\u0627\u064e\u06ec"), ("\u0872\u0888", "\u0627\u064f\u06df"), ("\u0874\u065c", "\u0627\u0650\u06ea"),
                         ("\u0876\u064e", "\u0627\u064e\u06ec"), ("\u0879\u0650", "\u0627\u0650\u06ea"), ("\u0878\u064e", "\u0627\u064e\u06df"),
                         ("\u0887\u064e\u0627", "\u0627\u064e\u06df"), ("\u0648\u0652\u0887", "\u0648\u0652\u06df"), ("\u08f0\u08f1\u08f2", "\u0657\u065e\u0656"),
                         ("\u08cc", "\u06d6"), ("\u06d1\u08c9", "\u06e7\u06e6"), ("\u0871\u06ec", "\u0627\u064e\u06ec"),
                         ("\u0875\u06ec", "\u0627\u0650\u06ec"), ("\u0633\u200d\u0654", "\u0633\u0654")):
            self.assertEqual(v3(new), old, ascii(new))

    def test_a_surahs_name_after_the_verses_before(self):
        """Qālūn's file has some names in the paragraph of the verses before; after one the next verse is 1."""
        got = self.read("قَالَ\xa0\u06dd١ سُورَةُ البَقَرَةِ", "قَالَ\xa0\u06dd١ قُلْ\xa0\u06dd٢")
        self.assertEqual([(a["sura_no"], a["aya_no"], a["aya_text"]) for a in got[:3]], [(1, 1, "قَالَ\xa0١"), (2, 1, "قَالَ\xa0١"), (2, 2, "قُلْ\xa0٢")])
        with self.assertRaisesRegex(ValueError, "verse 2 after 1:0"):      # planted: the verses go on after a name
            self.read("قَالَ\xa0\u06dd١ سُورَةُ البَقَرَةِ", "قُلْ\xa0\u06dd٢")
        with self.assertRaisesRegex(ValueError, "words after 1:1 with no number"):   # planted: a verse's words, not a name
            self.read("قَالَ\xa0\u06dd١ سُورَةٌ أَنزَلْنَٰهَا")

    def test_planted_faults(self):
        ok = "قَالَ\xa0\u06dd١ قُلْ\xa0\u06dd٢"
        for wrong, said in ((ok.replace("٢", "٣"), "verse 3 after 1:1"), (ok + " قُلْ", "words after 1:2 with no number"),
                            (ok.replace("قُلْ", "قُل\u08d4"), r"1:2 has U\+08D4"), ("قَالَ\xa0١", "a number with no verse sign")):
            with self.assertRaisesRegex(ValueError, said):
                self.read(wrong)
        with self.assertRaisesRegex(ValueError, "1 sūrahs, not 114"):
            self.read(ok, fill=False)


@sources
class SixTexts(unittest.TestCase):
    WORDS = {"hafs": 77432, "shuba": 77432, "warsh": 77427, "qalun": 77427, "bazzi": 77429, "susi": 77427}

    def test_no_number_is_left_as_a_word(self):
        """A number, and v3.0's sign and letters: none stays among the words the checks compare."""
        from checks.kfgqpc import FILES
        from checks.spine import kwords
        self.assertEqual({r for r, f in FILES.items() if f.endswith("-3.0.zip")}, set(self.WORDS))
        for r, n in self.WORDS.items():
            with self.subTest(r):
                words = [w for ws in kwords(r).values() for w in ws]
                self.assertEqual([w for w in words if re.search("[\ufb50-\ufdff٠-٩\u06dd\u0870-\u088f\u08a0-\u08ff]", w)], [])
                self.assertEqual(len(words), n)


@sources
class OnTheModel(unittest.TestCase):
    """The planted-error check on the model's facade (one final vowel of KFGQPC's Ḥafṣ changed is reported)."""

    def test_planted_vowel(self):
        from checks import api as A
        from mushaf_model.api import Mushaf
        m = Mushaf()
        base = A.check("hafs", 1, m)
        real = A.kwords("hafs")
        self.assertEqual(base.get("differ", 0), 0)

        def planted(rawi):
            kw = {s: list(ws) for s, ws in real.items()}
            # a word whose final vowel is a fatḥah (pause signs aside) → a kasrah (the key reads the final vowel)
            pause = "ۖۗۘۙۚۛۜ"
            i = next(i for i, w in enumerate(kw[1]) if w.rstrip(pause).endswith("َ"))
            j = kw[1][i].rindex("َ")
            kw[1][i] = kw[1][i][:j] + "ِ" + kw[1][i][j + 1:]
            return kw
        with mock.patch.object(A, "kwords", planted):
            r = A.check("hafs", 1, m)
        self.assertEqual(r.get("differ", 0), 1)
        self.assertEqual(r["agree"], base["agree"] - 1)


class BelowTheKashida(unittest.TestCase):
    """A hamzah above a kashida and one below it have one key, and `below` parts them; on a wāw or yāʾ it says nothing."""

    def test_below(self):
        from checks.kfgqpc import below, key
        for marks in ("\u0650{}", "{}\u0650", "\u0653\u0650{}\u06e7"):   # (the vowel before the hamzah or after it)
            above, under = ("\u0643\u0640" + marks.format(h) + "\u0646" for h in ("\u0654", "\u0655"))
            self.assertEqual(key(above), key(under))
            self.assertEqual((below(above), below(under)), (0, 1))
        self.assertEqual(below("\u0644\u0640\u064e\u0648\u0655"), 0)      # a wāw's, after a kashida of its own

    @sources
    def test_planted_hamzah(self):
        """Nāfiʿ's 19:58:7 is below in KFGQPC's text and the engine's, 104:7:4 above in Ḥafṣ's: the other way in each is reported."""
        from checks import api as A

        from .shared import mushaf
        for rawi, surah, slot, own, other in (("qalun", 19, "19:58:7", "\u0655", "\u0654"), ("hafs", 104, "104:7:4", "\u0654", "\u0655")):
            with self.subTest(rawi):
                before = [x[1] for x in A.check(rawi, surah, mushaf())["rows"]]
                self.assertNotIn(slot, before)
                kw = {s: list(ws) for s, ws in A.kwords(rawi).items()}
                i = next(i for i, w in enumerate(kw[surah]) if "\u0640" + own in w)
                kw[surah][i] = kw[surah][i].replace(own, other)
                with mock.patch.object(A, "kwords", lambda _, kw=kw: kw):
                    r = A.check(rawi, surah, mushaf())
                self.assertEqual(r["below_differ"], 1)
                self.assertEqual({x[1] for x in r["rows"]} - set(before), {slot})


class ExitStatus(unittest.TestCase):
    """`python -m checks.api` fails on an open word and on a stale entry of the explained register. The jobs' results and the
    register are planted: no sūrah is read."""

    ENTRY = {("warsh", "3:1:1"): "planted_group"}

    def run_main(self, rows: list, ex: dict, unaligned: int = 0) -> str:
        """What the run exits with over (warsh, sūrah 3) where its one job gives `rows` and the register is `ex`; "" for 0."""
        from checks import api as A
        opened = sum((x[0], x[1]) not in ex for x in rows)
        res = Counter({"differ": len(rows), "explained": len(rows) - opened, "open": opened, "unaligned": unaligned})
        out = io.StringIO()
        with mock.patch("sys.argv", ["api", "--quick", "--jobs", "1"]), mock.patch.object(A, "_init"), \
                mock.patch.object(A, "_job", return_value=(res, rows)), mock.patch.object(A, "explained", return_value=ex), \
                contextlib.redirect_stdout(out):
            try:
                A.main()
            except SystemExit as e:
                return f"{out.getvalue()}{e.code}"
        return ""

    def row(self, slot: str) -> tuple:
        return ("warsh", slot, "hafs", "engine", "print")

    def test_explained_words_pass(self):
        self.assertEqual(self.run_main([self.row("3:1:1")], self.ENTRY), "")

    def test_unaligned_words_are_the_listed_ones(self):
        from checks import api as A
        got = self.run_main([self.row("3:1:1")], self.ENTRY, unaligned=1)   # (none is listed in sūrah 3)
        self.assertIn("unaligned words, not as UNALIGNED lists them: warsh sūrah 3: 1 unaligned, 0 listed", got)
        with mock.patch.object(A, "UNALIGNED", {3: {"warsh": 1}}):
            self.assertEqual(self.run_main([self.row("3:1:1")], self.ENTRY, unaligned=1), "")
            self.assertIn("warsh sūrah 3: 0 unaligned, 1 listed", self.run_main([self.row("3:1:1")], self.ENTRY))   # mended: the line goes

    def test_planted_open_word_fails(self):
        got = self.run_main([self.row("3:1:1"), self.row("3:1:2")], self.ENTRY)
        self.assertIn("checks.api failed: 1 open, 0 stale,", got)

    def test_planted_stale_entry_fails(self):
        got = self.run_main([self.row("3:1:1")], {**self.ENTRY, ("warsh", "3:9:9"): "planted_stale"})
        self.assertIn("stale entry of data/kfgqpc_explained.yaml, explains no word: warsh 3:9:9 (planted_stale)", got)
        self.assertIn("checks.api failed: 0 open, 1 stale,", got)

    def test_an_entry_outside_the_run_is_not_stale(self):
        other = {("warsh", "4:1:1"): "another_surah", ("qalun", "3:1:1"): "another_rawi"}
        self.assertEqual(self.run_main([self.row("3:1:1")], {**self.ENTRY, **other}), "")


class KeyConventions(unittest.TestCase):
    """The writing conventions the key reads as one."""

    def test_conventions(self):
        from checks.kfgqpc import key, keys
        self.assertEqual(key("إِبۡرَٰهِـۧمَ"), key("إِبۡرَٰهِيمَ"))
        self.assertEqual(key("وَلِلَّهِ"), key("وَلِلهِ"))
        self.assertEqual(key("وَيَبۡصُۜطُ"), key("وَيَبۡسُطُ"))
        self.assertEqual(key("أَٰى۪نَّكُمۡ"), key("أَٰي۬نَّكُمۡ"))
        self.assertIn(key("يَسۡتَأۡخِرُونَ"), keys("يَسْتَٰٔخِرُونَ"))
        self.assertNotEqual(key("وَلِلَّهِ"), key("وَلَهُ"))  # planted


class ArticleAndAlif(unittest.TestCase):
    """The key on a tanwīn on the alif (9:10), on the article's alif and on آ precomposed."""

    def test_check_keys(self):
        from checks.kfgqpc import key
        self.assertEqual(key("اِلّٗا"), key("اِلّاٗ"))  # 9:10: KFGQPC's tanwīn on the alif; not an article's lām
        self.assertEqual(key("وَٱلَّذِينَ"), key("وَاَلَّذِينَ"))  # the article's still is
        self.assertEqual(key("ءَآلذَّكَرَيۡنِ"), key("ءَآلذَّكَرَيۡنِ"))  # آ precomposed


if __name__ == "__main__":
    unittest.main()
