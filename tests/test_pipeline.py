"""The extraction pipeline's checks: the validator rejects what it should, the scorer counts
what it should, and the gold set is consistent (needs books/)."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from mushaf_data import yamlio

from mushaf_data.paths import DATA
from mushaf_data.ruwat import RUWAT
from pipeline import score, validate
from pipeline.gold import GOLD

from . import needs


class Readers(unittest.TestCase):
    def test_reader_table_names_real_ruwat(self):
        d = yamlio.safe_load((DATA / "readers.yaml").read_text(encoding="utf-8"))
        for section in d.values():
            for name, ids in section.items():
                self.assertTrue(ids and set(ids) <= set(RUWAT), name)


@needs.books
class Validator(unittest.TestCase):
    def row(self, **k):
        r = {"place": [], "kind": "farsh", "category": None, "readers": ["shuba", "hafs"], "khulf": [],
             "reading": "x", "condition": None, "scope": "here", "quote": "قرأ الكوفيون بفتح الياء وسكون الكاف وتخفيف الذال"}
        r.update(k)
        return r

    def test_good_row(self):
        self.assertEqual(validate.check_row(self.row(), "budur", 21, set()), [])

    def test_planted_invented_quote(self):
        bad = validate.check_row(self.row(quote="قرأ الكوفيون بضم الياء"), "budur", 21, set())
        self.assertIn("quote not on the page", bad)

    def test_planted_khulf_outside_readers(self):
        self.assertIn("khulf not within readers", validate.check_row(self.row(khulf=["warsh"]), "budur", 21, set()))

    def test_planted_unknown_rawi(self):
        self.assertTrue(any(b.startswith("rāwī") for b in validate.check_row(self.row(readers=["asim"]), "budur", 21, set())))


@needs.books
class Gold(unittest.TestCase):
    PAGES = list(range(16, 26))

    def test_spans_are_on_their_pages(self):
        texts = validate.pages("budur")
        for f in sorted((GOLD / "budur").glob("p*.json")):
            for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
                pg, a, b = r["span"]
                self.assertTrue(0 <= a < b <= len(texts[pg]), (f.name, r["span"]))
                self.assertTrue(set(r["khulf"]) <= set(r["readers"]) <= set(RUWAT))

    def test_gold_scores_itself_fully(self):
        s = score.score(GOLD / "budur", self.PAGES)
        self.assertEqual((s["recall"], s["precision"]), (1.0, 1.0))

    def test_planted_wrong_readers_are_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            for f in (GOLD / "budur").glob("p*.json"):
                d = json.loads(f.read_text(encoding="utf-8"))
                if d["page"] == 21:  # يكذبون: one rāwī moved between the two groups
                    for r in d["rows"]:
                        if "2:10:12" in r["place"]:
                            r["readers"] = [x for x in r["readers"] if x != "shuba"] if "hafs" in r["readers"] else r["readers"] + ["shuba"]
                Path(tmp, f.name).write_text(json.dumps(d, ensure_ascii=False))
            s = score.score(Path(tmp), self.PAGES)
        self.assertEqual(len(s["missed"]), 1)  # Shuʿbah's unit moved from one group to the other
        self.assertLess(s["recall"], 1.0)


class FarshBooks(unittest.TestCase):
    """The farsh read from al-Wāfī / al-Īḍāḥ (pilot 2026-11-27): rows name words, anchored here."""

    @needs.sources
    def test_anchor_takes_the_word_the_reading_is_about(self):
        from pipeline.farsh_books import anchor
        row = {"sura": 3, "ayah": None, "word": "قرح", "words": "إن يمسسكم قرح", "where": "here"}
        self.assertEqual(anchor(row), ["3:140:3"])
        row = {"sura": 3, "ayah": None, "word": "يأمركم", "words": "ولا يأمركم", "where": "here"}
        self.assertEqual(anchor(row), ["3:80:2"])

    @needs.sources
    def test_planted_word_not_in_the_sura_is_not_anchored(self):
        """متنا isn't in Āl ʿImrān; مِن is not close enough to stand for it."""
        from pipeline.farsh_books import anchor
        self.assertEqual(anchor({"sura": 3, "ayah": None, "word": "متنا", "words": "متنا", "where": "here"}), [])

    @needs.sources
    def test_anchor_the_variant_word_and_its_limits(self):
        """A row writes the reading it describes (تعملون for يَعۡمَلُونَ, idah 200); a row "wherever it
        occurs" names its first place only; the skeleton's lost hamzah and article don't widen it."""
        from pipeline.farsh_books import anchor
        row = {"sura": 2, "ayah": 144, "word": "تَعْمَلُونَ", "words": "تَعْمَلُونَ", "where": "here"}
        self.assertEqual(anchor(row), ["2:144:34"])
        row = {"sura": 2, "ayah": 96, "word": "يَعْمَلُونَ", "words": "بِمَا يَعْمَلُونَ قُلْ", "where": "here"}
        self.assertEqual(anchor(row), ["2:96:25"])          # the run goes on into 2:97
        row = {"sura": 2, "ayah": 168, "word": "خطوات", "words": "خطوات", "where": "all"}
        self.assertEqual(anchor(row), ["2:168:11", "2:208:10"])
        row = {"sura": 2, "ayah": None, "word": "الأكل", "words": "الأكل", "where": "all"}
        self.assertNotIn("2:20:23", anchor(row))             # planted: كُلِّ is not الأُكُل
        row = {"sura": 3, "ayah": None, "word": "بيوت", "words": "البيوت", "where": "all"}
        self.assertEqual(anchor(row), ["3:49:37", "3:154:55"])
        row = {"sura": 3, "ayah": None, "word": "الميت", "words": "الميت", "where": "all"}
        self.assertNotIn("2:258:23", anchor(row, 2))         # planted: وَأُمِيتُ has a hamzah


class FarshBooksCombine(unittest.TestCase):
    """al-Fātiḥah to Āl ʿImrān from the books (2026-11-27): general rows carry over, conditions hold."""

    @needs.sources
    def test_general_rows_keep_their_conditions(self):
        from pipeline.farsh_books import before_ok, prefix_ok
        cond = "بإسكان الهاء إذا قرنت بالواو أو الفاء أو اللام"
        self.assertTrue(prefix_ok(cond, "وَهُوَ"))
        self.assertFalse(prefix_ok(cond, "هُوَ"))            # planted: a bare هو is not covered (wafi 201)
        alif = "بإثبات ألف أنا وصلا قبل همزة قطع مضمومة أو مفتوحة"
        self.assertTrue(before_ok(alif, "أُحۡيِۦ"))
        self.assertFalse(before_ok(alif, "مَعَكُم"))         # planted: no hamzah after أنا (wafi 222)
        idah = "إسكان الهاء بعد الواو والفاء واللام"
        self.assertTrue(prefix_ok(idah, "فَهُوَ"))
        self.assertFalse(prefix_ok(idah, "هُوَ"))            # planted: Abū Jaʿfar's bare هو (idah 192)

    def test_usul_words_and_cover(self):
        from pipeline.farsh_books import usul_covers, usul_row
        row = {"book": "wafi", "page": 51, "words": "عليهم", "reading": "بضم الهاء وقفا ووصلا"}
        self.assertTrue(usul_row(row).startswith("ha_mim_jam"))
        self.assertIsNone(usul_row({**row, "page": 200}))   # planted: a page the table doesn't cite
        self.assertTrue(usul_covers("2:61:52", "ٱلنَّبِيِّـۧنَ", "ibn_wardan", "بالهمز").startswith("hamz_mufrad"))
        self.assertIsNone(usul_covers("2:61:52", "ٱلنَّبِيِّـۧنَ", "qalun", "بالهمز"))  # planted: not in the table
        self.assertIsNone(usul_covers("2:10:12", "يَكۡذِبُونَ", "ruways", "بضم الياء"))  # planted: al-Qaṣaṣ's yāʾ

    def test_durrah_fill_where_al_idah_speaks(self):
        """The aṣl fill (idah 226) yields where al-Īḍāḥ names the rāwī elsewhere at the word."""
        import yaml

        def at(slot):
            f = DATA / "farsh_books" / f"{int(slot.split(':')[0]):03d}.yaml"
            return [o for e in yamlio.safe_load(f.read_text(encoding="utf-8")) if slot in e["place"] for o in e["options"]]
        self.assertEqual(at("1:7:4"), [])                   # hāʾ al-jamʿ: uṣūl (ha_mim_jam, idah 54-55)
        tarja = [o["cite"] for o in at("3:109:10") if "ruways" in o["readers"] and not o.get("base")]
        self.assertEqual(tarja, ["idah 191"])               # not Abū ʿAmr's (wafi 219)
        wahuwa = [o["reading"] for o in at("2:85:19") if "ruways" in o["readers"]]
        self.assertFalse(any("بإسكان" in r for r in wahuwa))  # idah 192: ḍamm, not wafi 201's iskān
        nabi = [o for o in at("2:61:52") if "ibn_wardan" in o["readers"]]
        self.assertTrue(nabi and all(o.get("base") for o in nabi))  # as Ḥafṣ; hamz_mufrad (idah 115)
        # each thing the entries speak of gets its aṣl option (ونكفر 2:271: the nūn, then the jazm)
        nukaffir = sorted(o["reading"] for o in at("2:271:13") if "ibn_wardan" in o["readers"])
        self.assertEqual(nukaffir, ["بالنون", "بجزم الراء"])
        # al-Īḍāḥ's own rows reach their words (2:144 idah 200; 2:229 idah 215), not the aṣl fill
        self.assertEqual([o["cite"] for o in at("2:144:34") if "rawh" in o["readers"]], ["idah 200"])
        self.assertEqual([o["cite"] for o in at("2:229:18") if "ishaq" in o["readers"]], ["idah 215"])
        # pinned by the quote, and Abū Jaʿfar's وكأين from the uṣūl chapter (idah 112)
        self.assertTrue(any(o["cite"] == "wafi 211" and "hafs" in o["readers"] for o in at("2:140:2")))
        self.assertEqual([o["cite"] for o in at("3:146:1") if "ibn_wardan" in o["readers"]], ["idah 112"])
        self.assertEqual(at("2:24:2"), [])                  # the sakt row of الم is uṣūl, not لَّمۡ's farsh
        basat = [o for o in at("2:245:14") if "khallad" in o["readers"]]
        self.assertTrue(len(basat) == 2 and all("khallad" in o["khulf"] for o in basat))  # wafi 220

    @needs.sources
    def test_against_kfgqpc_nothing_contradicted_in_al_imran(self):
        from checks import farsh
        try:
            farsh.FARSH = DATA / "farsh_books"
            r = farsh.check(3)
        finally:
            farsh.FARSH = DATA / "farsh"
        self.assertGreaterEqual(len(r["both"]), 230)
        self.assertEqual(r["table_only"], [])


class FarshBooksNisaToAnam(unittest.TestCase):
    """Sūrahs 4-6 from the books (2026-11-28): FORMS and PINS read on the page, and the rows they
    stopped reaching the wrong words (planted: the word each one used to take)."""

    def at(self, slot):
        import yaml
        f = DATA / "farsh_books" / f"{int(slot.split(':')[0]):03d}.yaml"
        return [o for e in yamlio.safe_load(f.read_text(encoding="utf-8")) if slot in e["place"] for o in e["options"]]

    @needs.sources
    def test_forms(self):
        from pipeline.farsh_books import anchor
        rusul = {"book": "wafi", "page": 251, "sura": 5, "ayah": None, "word": "رسلنا", "words": "رسلنا", "where": "all"}
        self.assertNotIn("2:119:2", anchor(rusul, 2))       # planted: أَرۡسَلۡنَٰكَ is not رُسُلُنَا (wafi 251)
        self.assertIn("5:32:30", anchor(rusul, 5))            # وَلَقَدۡ جَآءَتۡهُمۡ رُسُلُنَا
        dual = {"book": "wafi", "page": 243, "sura": 4, "ayah": None, "word": "اللذين", "words": "اللذين", "where": "all"}
        self.assertEqual(anchor(dual, 2), [])               # planted: ٱلَّذِينَ is not the dual
        self.assertEqual(anchor(dual, 41), ["41:29:6"])
        araayta = {"book": "wafi", "page": 257, "sura": 6, "ayah": None, "word": "أرأيت", "words": "أرأيت", "where": "all"}
        self.assertEqual(anchor(araayta, 4), [])            # planted: رَأَيۡتَ 4:61 has no istifhām
        self.assertEqual(anchor(araayta, 6), ["6:40:2", "6:46:2", "6:47:2"])
        waadna = {"book": "wafi", "page": 202, "sura": 2, "ayah": None, "word": "واعدنا", "words": "واعدنا", "where": "all"}
        self.assertEqual(anchor(waadna, 4), [])             # planted: وَعَدَ / وَأَعَدَّ have no alif

    def test_pins(self):
        self.assertTrue(any(o["cite"] == "wafi 247" for o in self.at("4:77:47")))
        self.assertEqual(self.at("4:49:13"), [])            # planted: 4:49 يُظۡلَمُونَ فَتِيلًا is not 4:77's
        self.assertTrue(any(o["cite"] == "wafi 266" and o["readers"] == ["hafs"] for o in self.at("6:128:2")))
        self.assertFalse(any(o["cite"] == "wafi 266" for o in self.at("6:22:2")))
        # a dict pin: two rows with the same words, each at its own word (wafi 256 ولدار الآخرة)
        self.assertEqual({o["cite"] for o in self.at("6:32:7")} | {o["cite"] for o in self.at("6:32:8")}, {"wafi 256"})
        # a pin of two places ("فلأمه معا هنا", idah 231) is not ambiguous
        self.assertTrue(any(o["cite"] == "idah 231" for o in self.at("4:11:41")))
        self.assertTrue(any(o["cite"] == "idah 231" for o in self.at("4:11:47")))
        # wafi 250 "الباقون بالنون في الموضعين": each place's rest (Ḥafṣ reads the nūn at 4:162)
        self.assertTrue(any("hafs" in o["readers"] and o["reading"] == "بالنون" for o in self.at("4:162:24")))

    def test_pins_the_writers_found(self):
        """Table errors the farsh-text writers reported (2026-11-28), each read on the page."""
        self.assertTrue(any(o["cite"] == "wafi 243" and "khallad" in o["readers"] for o in self.at("4:11:47")))
        self.assertFalse(any(o["cite"] == "wafi 210" for o in self.at("4:54:13")))   # planted: not "the last three"
        self.assertTrue(any(o["cite"] == "wafi 210" and o["readers"] == ["hisham"] for o in self.at("4:163:13")))
        self.assertEqual(self.at("6:99:37"), [])                                       # planted: أَثۡمَرَ, not ثَمَرِهِۦٓ
        self.assertTrue(any(o["cite"] == "wafi 263" for o in self.at("6:99:35")))
        self.assertEqual(self.at("5:3:17"), [])                                        # planted: the verb أَكَلَ (idah 209)
        yaqub = [o["cite"] for o in self.at("4:136:9") if "ruways" in o["readers"]]
        self.assertEqual(yaqub, ["idah 236"])                                          # his own row, not the aṣl fill

    def test_the_al_futuh_check_found(self):
        """Table gaps checks.futuh.farsh_text showed (2026-11-28): wafi 251's "حيث وقع" rows quoting one
        place reach the word's other places; idah 241 fn 3 is Abū Jaʿfar's ٱلۡأَوۡلَيَٰنِ (read on the PDF)."""
        for slot in ("5:62:9", "5:63:9"):
            self.assertTrue(any(o["cite"] == "wafi 251" and "bazzi" in o["readers"] for o in self.at(slot)), slot)
        self.assertTrue(any(o["cite"] == "wafi 251" and o["readers"] == ["qalun", "warsh"] for o in self.at("5:45:12")))
        aj = [o for o in self.at("5:107:14") if "ibn_wardan" in o["readers"]]
        self.assertTrue(aj and all("الأوليان" in o["reading"] for o in aj))

    def test_imala_of_raa_is_not_farsh(self):
        """رأى's imālah (wafi 259-261) is left to the imālah table; it had reached رَأۡيَ 3:13."""
        self.assertEqual(self.at("3:13:17"), [])

    @needs.sources
    def test_against_kfgqpc_nothing_contradicted(self):
        from checks import farsh
        try:
            farsh.FARSH = DATA / "farsh_books"
            # al-Anʿām 333 → 331 (2026-12-01): 6:34:21 نَبَإِي left wafi 204's النبيء (UNPIN); Warsh's and Qālūn's KFGQPC
            # print differed there only by its yāʾ (ے), which counts at a listed word
            for s, n in ((4, 158), (5, 115), (6, 331)):
                r = farsh.check(s)
                self.assertGreaterEqual(len(r["both"]), n, s)
                self.assertEqual(r["table_only"], [], s)
        finally:
            farsh.FARSH = DATA / "farsh"


class FarshBooksAnchorDrop(unittest.TestCase):
    """The alif filter judges a listed row's places by the row's own word, not the quote's longest
    (wafi 250's شنآن in "ولا يجرمنكم شنآن قوم" was placed nowhere, 2026-12-01), and `combine` reports
    every row of its sūrah it places nowhere."""

    ROW = {"book": "wafi", "page": 250, "sura": 5, "ayah": None, "word": "شنآن", "words": "ولا يجرمنكم شنآن قوم",
           "where": "listed", "sites": None, "readers": ["shuba", "hisham", "ibn_dhakwan"], "khulf": [],
           "reading": "بتسكين النون", "condition": None, "quote": "x"}

    @needs.sources
    def test_listed_row_keeps_its_own_words_places(self):
        from pipeline.farsh_books import anchor
        self.assertEqual(anchor(self.ROW), ["5:2:29", "5:8:11"])

    @needs.sources
    def test_planted_alif_the_words_lack_is_still_left_out(self):
        """What the filter was written for (e39caa7): مت is not مَّاتَ 3:144, يحسب not يُحَاسِبۡكُم 2:284,
        and a longer word with an alif in the quote doesn't let them in."""
        from pipeline.farsh_books import anchor
        base = {"book": "wafi", "page": 999, "ayah": None, "where": "all"}
        self.assertNotIn("3:144:11", anchor({**base, "sura": 3, "word": "مت", "words": "مت"}))
        self.assertNotIn("2:284:15", anchor({**base, "sura": 2, "word": "يحسب", "words": "يحسب"}))
        self.assertNotIn("2:284:15", anchor({**base, "sura": 2, "word": "يحسب", "words": "يحسب الكافرين"}))

    def _combine_with(self, row):
        import pipeline.farsh_books as fb
        rows, extra = fb.rows, fb.EXTRA
        try:
            fb.rows = lambda slug, pages: [dict(row)] if slug == row["book"] else []
            fb.EXTRA = []
            return fb.combine(row["sura"])
        finally:
            fb.rows, fb.EXTRA = rows, extra

    @needs.sources
    def test_combine_reports_a_listed_row_placed_nowhere(self):
        row = {**self.ROW, "sura": 1, "word": "زيتون", "words": "زيتون", "page": 999}
        places, problems = self._combine_with(row)
        self.assertEqual(places, [])
        self.assertTrue(any("unplaced_listed" in p for p in problems), problems)

    @needs.sources
    def test_planted_placed_row_is_not_reported(self):
        places, problems = self._combine_with(self.ROW)
        self.assertEqual(sorted(w for e in places for w in e["place"]), ["5:2:29", "5:8:11"])
        self.assertFalse(any(k.startswith("unplaced") for p in problems for k in p), problems)


class FarshBooksPilotFixes(unittest.TestCase):
    """The books' table at the places the footnote pilot found wrong (2026-12-01), each read on the page;
    the planted side: the reading the table had given."""

    def at(self, slot):
        f = DATA / "farsh_books" / f"{int(slot.split(':')[0]):03d}.yaml"
        return [o for e in yamlio.safe_load(f.read_text(encoding="utf-8")) if slot in e["place"] for o in e["options"]]

    def has(self, slot, rawi, cite, part=""):
        return any(o["cite"] == cite and rawi in o["readers"] and part in o["reading"] for o in self.at(slot))

    def test_seven_from_al_wafi(self):
        for slot in ("5:2:29", "5:8:11"):                                       # wafi 250, placed now
            self.assertTrue(self.has(slot, "shuba", "wafi 250", "بتسكين"), slot)
            self.assertFalse(self.has(slot, "shuba", "idah 239"), slot)          # planted: "as Ḥafṣ"
        self.assertTrue(self.has("5:110:37", "qalun", "wafi 235", "طائرا"))     # wafi 235 "في الموضعين"
        self.assertTrue(self.has("3:80:2", "susi", "wafi 202", "بإسكان"))       # wafi 202-203 "حيث ذكرت"
        self.assertTrue(self.has("3:80:2", "duri_abuamr", "wafi 203", "اختلاس"))
        self.assertTrue(self.has("2:98:8", "qalun", "wafi 207", "بإثبات الهمز"))   # placed now (FORMS)
        self.assertTrue(self.has("2:124:3", "hisham", "wafi 210", "بفتح الهاء"))   # al-Baqarah's spelling
        self.assertFalse(self.has("3:33:7", "hisham", "wafi 210", "بفتح الهاء"))   # planted: not Āl ʿImrān

    def test_durrah_from_al_idah(self):
        for slot in ("2:54:13", "2:54:20"):                                     # idah 195
            self.assertTrue(self.has(slot, "ruways", "idah 195", "بإتمام"), slot)
            self.assertFalse(self.has(slot, "ruways", "wafi 202"), slot)         # planted: al-Sūsī's sukūn
        self.assertTrue(self.has("2:259:42", "rawh", "idah 153", "بحذف الهاء"))
        self.assertFalse(self.has("2:259:42", "rawh", "wafi 223", "بإثبات"))    # planted: his aṣl's hāʾ
        self.assertTrue(self.has("6:90:6", "rawh", "idah 153", "بحذف الهاء"))
        self.assertTrue(self.has("4:58:18", "ibn_wardan", "idah 219", "بإسكان العين"))
        self.assertFalse(self.has("4:58:18", "ibn_wardan", "wafi 227"))         # planted: Nāfiʿ's as aṣl
        self.assertTrue(self.has("5:2:31", "ruways", "idah 239", "بفتح الهمزة"))
        self.assertFalse(self.has("5:2:31", "ruways", "wafi 250", "بكسر"))      # planted: Abū ʿAmr's as aṣl
        self.assertEqual(self.at("5:2:32"), [])                                   # the row's word is أن, not صدوكم
        self.assertTrue(self.has("6:98:7", "ishaq", "idah 251", "بفتح القاف"))  # fn 1 "والباقيان كرويس" (PDF)
        self.assertFalse(self.has("6:98:7", "ishaq", "idah 251", "بكسر"))
        f = DATA / "farsh_books" / "002.yaml"
        e = next(e for e in yamlio.safe_load(f.read_text(encoding="utf-8")) if "2:260:30" in e["place"])
        self.assertIn("ibn_wardan", e.get("usul") or {})                          # idah 110: hamz_mufrad's
        self.assertFalse(any("ibn_wardan" in (o.get("as_asl") or []) for o in e["options"]))


class FarshTextFeatures(unittest.TestCase):
    """Text plus a feature (Eisa, 2026-12-01): every farsh_text group has letters; a reading they can't show
    carries a feature from a closed set on a letter its text has. Each check with its planted twin."""

    HAFS = "قِيلَ"  # قِيلَ
    CASE = {"hafs": HAFS, "options": [{}, {}], "before_sakin": False}

    def groups(self, ish):
        rest = [r for r in RUWAT if r not in ("hisham", "ruways")]
        return {"groups": [{"readers": rest, "text": self.HAFS, "base": True, "options": [2]},
                           {"readers": ["hisham", "ruways"], "options": [1], **ish}]}

    def errs(self, ish):
        from pipeline.farsh_text import check
        return check(self.CASE, self.groups(ish))

    def test_feature_on_the_hafs_letters(self):
        ok = {"text": self.HAFS, "feature": {"name": "ishmam", "at": 0, "of": "ِ", "into": "ُ"}}
        self.assertEqual(self.errs(ok), [])

    def test_planted_null_text(self):
        self.assertTrue(any("no text" in e for e in self.errs({"text": None})))

    def test_planted_twin_without_its_feature(self):
        e = self.errs({"text": self.HAFS})  # the same letters and no feature: merge it, or say what differs
        self.assertTrue(any("non-base group has the Ḥafṣ text" in x for x in e), e)

    def test_planted_feature_outside_the_set(self):
        e = self.errs({"text": self.HAFS, "feature": {"name": "tashil", "at": 0}})
        self.assertTrue(any("not one of" in x for x in e), e)

    def test_planted_letter_the_text_lacks(self):
        e = self.errs({"text": self.HAFS, "feature": {"name": "ishmam", "at": 3, "of": "ِ", "into": "ُ"}})
        self.assertTrue(any("not in the text" in x for x in e), e)

    def test_planted_of_not_on_its_letter(self):
        e = self.errs({"text": self.HAFS, "feature": {"name": "ishmam", "at": 2, "of": "ِ", "into": "ُ"}})
        self.assertTrue(any("is not in letter 2" in x for x in e), e)

    def test_planted_ishmam_without_of_into_and_ikhtilas_on_a_sakin(self):
        self.assertTrue(any("missing" in x for x in self.errs({"text": self.HAFS, "feature": {"name": "ishmam", "at": 0}})))
        e = self.errs({"text": self.HAFS, "feature": {"name": "ikhtilas", "at": 1}})  # the yāʾ has no vowel
        self.assertTrue(any("no vowel" in x for x in e), e)
        self.assertEqual(self.errs({"text": self.HAFS, "feature": {"name": "ikhtilas", "at": 2}}), [])

    def test_planted_two_groups_reading_the_same(self):
        from pipeline.farsh_text import check
        d = self.groups({"text": self.HAFS, "feature": {"name": "ikhtilas", "at": 2}})
        d["groups"].append({"readers": [], "text": self.HAFS, "feature": {"name": "ikhtilas", "at": 2}, "options": []})
        self.assertTrue(any("read the same" in x for x in check(self.CASE, d)))

    def test_planted_feature_on_the_base(self):
        from pipeline.farsh_text import check
        d = self.groups({"text": self.HAFS, "feature": {"name": "ikhtilas", "at": 2}})
        d["groups"][0]["feature"] = {"name": "ikhtilas", "at": 2}
        self.assertTrue(any("base group has a feature" in x for x in check(self.CASE, d)))

    def test_the_data_has_no_null_text(self):
        for f in sorted((DATA / "farsh_text").glob("*.yaml")):
            for slot, e in (yamlio.safe_load(f.read_text(encoding="utf-8")) or {}).items():
                for g in e["groups"]:
                    self.assertTrue(g.get("text"), slot)

    @needs.sources
    def test_anchor_fixes_read_on_the_page(self):
        """wafi 201: the noun قِيلٗا (4:122) has no ishmām; wafi 204's النبيء is not نَبَإِي (6:34)."""
        from pipeline.farsh_books import anchor
        qil = {"book": "wafi", "page": 201, "sura": 2, "ayah": None, "word": "قيل", "words": "قيل", "where": "all"}
        self.assertEqual(anchor(qil, 4), ["4:61:2", "4:77:5"])  # planted: 4:122:21 قِيلٗا
        self.assertIn("3:167:4", anchor(qil, 3))                # وَقِيلَ
        nabi = {"book": "wafi", "page": 204, "sura": 2, "ayah": None, "word": "النبيء", "words": "النبيء", "where": "all"}
        self.assertNotIn("6:34:21", anchor(nabi, 6))           # planted: نَبَإِي
        self.assertIn("6:112:4", anchor(nabi, 6))

    @needs.sources
    def test_ishmam_of_every_sakin_sad_before_a_dal(self):
        """wafi 247: Ḥamzah's and al-Kisāʾī's ishmām of "كل صاد … ساكنة ووقعت قبل دال", not only the ومن أصدق the row quotes;
        a moving ṣād (صَدَقَةٗ) or one before another letter (فَٱصۡفَحۡ) is not it."""
        from mushaf_data.spine import words
        from pipeline.farsh_books import anchor
        r = {"book": "wafi", "page": 247, "sura": 4, "ayah": None, "word": "أصدق", "words": "ومن أصدق", "where": "all"}
        self.assertEqual(anchor(r, 6), ["6:46:23", "6:157:28", "6:157:35"])
        self.assertEqual(anchor(r, 2), [])                       # planted: صَدَقَةٖ, صَدَقُواْ, فَٱصۡفَحۡ…
        self.assertTrue(all("\u0635\u06e1" in words()[w] for w in anchor(r, 8) + anchor(r, 16)))
        g = next(g for g in yamlio.safe_load((DATA / "farsh_text" / "006.yaml").read_text(encoding="utf-8"))["6:46:23"]["groups"]
                 if g.get("feature"))
        self.assertTrue({"khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ruways", "ishaq", "idris"} == set(g["readers"]))
