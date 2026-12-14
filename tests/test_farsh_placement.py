"""pipeline.farsh_books's placement, fixed at its source (2026-12-02) for the classes of batch 1's errors (sūrahs 7-9),
each from the real row with a planted twin: the same row with the one thing changed that made the error.

  sites      a listed row in every sūrah its sites name (wafi 272's al-Naḥl rows, wafi 203's al-Aʿrāf, wafi 211's
             phrase in al-Aʿrāf, wafi 279's two sites), pending until a sūrah is built, a count checked
  forms      a general row's word in its own form only (نعم, رضوان, تمسوهن, يأمركم, هو, الأذن, أنا, لا خوف)
  order      a row of several places chosen by the order of the page's rows, the other rows of its quote, its ending
  except     a reading that excepts one place ("the second in al-Māʾidah")
"""
import copy
import json
import unittest
from pathlib import Path

from . import needs

OUT = Path(__file__).resolve().parents[1] / "pipeline" / "out" / "farsh"
have_rows = unittest.skipUnless((OUT / "wafi" / "p279.json").exists(), "pipeline/out (the private extractions repo) not present")


def row(book, page, n=None, **match):
    """The page's row n (as pipeline.farsh_books.rows gives it), or the first whose fields are `match`."""
    from pipeline.farsh_books import rows
    rs = rows(book, [page])
    if n is not None:
        return copy.deepcopy(next(r for r in rs if r["row"] == n))
    return copy.deepcopy(next(r for r in rs if all(r.get(k) == v for k, v in match.items())))


class _NoTables:
    """Batch 1's hand fixes for a row taken out while a test runs (the code alone must place it)."""

    def __init__(self, *keys):
        self.keys = keys

    def __enter__(self):
        from pipeline import farsh_books as fb
        self.saved = []
        for k in self.keys:
            for tab in (fb.FORMS, fb.PINS):
                for kk in [kk for kk in tab if kk[:3] == k[:3] and (len(k) == 3 or kk == k)]:
                    self.saved.append((tab, kk, tab.pop(kk)))
        fb._REF.clear()
        fb._LREF.clear()
        return self

    def __exit__(self, *a):
        for tab, k, v in self.saved:
            tab[k] = v


@needs.sources
@have_rows
class Sites(unittest.TestCase):
    def test_a_row_naming_another_sura_is_placed_there_only(self):
        from pipeline.farsh_books import listed_places, site_rows
        # as the reader wrote it (filed under al-Aʿrāf; the row fix of batch 1 refiled it as 16): Ḥafṣ's rafʿ of the last two
        # words in al-Naḥl, sites ["في النحل"]
        hafs_rafc = dict(row("wafi", 272, word="النجوم", readers=["hafs"]), sura=7)
        self.assertEqual([c["sura"] for c in site_rows(hafs_rafc)], [16])
        self.assertTrue(all(p.startswith("16:") for c in site_rows(hafs_rafc) for p in listed_places(c, 16)))
        planted = dict(hafs_rafc, sites=["هنا"])  # the reader's site read as al-Aʿrāf: Ḥafṣ's rafʿ at 7:54
        self.assertEqual([c["sura"] for c in site_rows(planted)], [7])

    def test_a_later_sura_named_in_an_earlier_chapter(self):
        from pipeline.farsh_books import listed_places, pending, site_rows
        ibn_amir = row("wafi", 203, 8)  # both places: al-Baqarah's and al-Aʿrāf's
        cs = {c["sura"]: c for c in site_rows(ibn_amir)}
        self.assertEqual(sorted(cs), [2, 7])
        self.assertEqual(listed_places(cs[7], 7), ["7:161:16"])
        self.assertEqual(sorted(c["sura"] for c in site_rows(dict(ibn_amir, sites=["هنا"]))), [2])  # planted: al-Baqarah only
        later = [p for p in pending({1, 2, 3, 4, 5, 6}) if p["cite"] == "wafi 203" and p["words"] == ibn_amir["words"]]
        self.assertTrue(later and all(7 in p["suras"] for p in later))  # pending until al-Aʿrāf was built

    def test_a_phrase_site_found_in_another_sura(self):
        from pipeline.farsh_books import listed_places, phrase_places, site_rows
        # as the reader wrote it (batch 1's row fix refiled it as 7:143): al-Baqarah, listed, site "أرني أنظر إليك"
        arini = dict(row("wafi", 211, 11), sura=2, ayah=None, where="listed", sites=["أرني أنظر إليك"])
        self.assertEqual([run[0].split(":")[:2] for run in phrase_places("أرني أنظر إليك")], [["7", "143"]])
        (c,) = site_rows(arini)
        self.assertEqual((c["sura"], listed_places(c, 7)), (7, ["7:143:9"]))
        (p,) = site_rows(dict(arini, sites=["أرني كيف"]))  # planted: a phrase of al-Baqarah stays there
        self.assertEqual(p["sura"], 2)

    def test_every_site_and_the_count(self):
        from pipeline.farsh_books import listed_places, site_rows, sites_problems
        lakin = row("wafi", 279, 0)  # two sites, each by its āyah's words
        (c,) = site_rows(lakin)
        self.assertEqual(listed_places(c, 8), ["8:17:3", "8:17:10"])
        udwa = row("wafi", 279, 12)
        (u,) = site_rows(udwa)
        self.assertEqual(listed_places(u, 8), ["8:42:3", "8:42:6"])
        self.assertEqual(sites_problems([u], {id(u): listed_places(u, 8)}, set(), 8), [])
        # planted: one site, and the count "في الموضعين": one place where the row says two
        one = dict(udwa, sites=["في الموضعين"])
        with _NoTables(("wafi", 279, ("بلعدوة", "لدني"))):
            (o,) = site_rows(one)
            probs = sites_problems([o], {id(o): listed_places(o, 8)}, set(), 8)
        self.assertTrue(any("listed_fewer" in p and p["said"] == 2 for p in probs), probs)

    def test_quote_names_the_place_in_the_other_sura(self):
        from pipeline.farsh_books import listed_places, site_rows
        tayr = row("wafi", 235, 4)  # the quote gives al-Māʾidah's place by its āyah's words
        cs = {c["sura"]: c for c in site_rows(tayr)}
        self.assertEqual(listed_places(cs[5], 5), ["5:110:37"])  # not ٱلطَّيۡرِ 5:110:32

    def test_except_the_second_in_al_maidah(self):
        from pipeline.farsh_books import except_places
        shuba = row("wafi", 231, 6)  # ḍamm except al-Māʾidah's second place
        self.assertEqual(except_places(shuba, 5, ["5:2:23", "5:16:6"]), ["5:2:23"])
        self.assertEqual(except_places(dict(shuba, reading="بضم الراء", quote=""), 5, ["5:2:23", "5:16:6"]), ["5:2:23", "5:16:6"])


@needs.sources
@have_rows
class Forms(unittest.TestCase):
    """General rows ("حيث وقع"), FORMS of batch 1 taken out: the code alone reaches the word's own form."""

    def test_naam_the_particle(self):
        from pipeline import farsh_books as fb
        naam = row("wafi", 271, word="نعم")
        with _NoTables(("wafi", 271, "قلونعم")):
            self.assertEqual(fb.anchor(naam, 7), ["7:44:20", "7:114:2"])  # both places, not the quoted one alone
            self.assertEqual(fb.anchor(naam, 8) + fb.anchor(naam, 3), [])  # not وَنِعۡمَ 8:40, ٱلۡأَنۡعَٰمِ 3:14
            saved = fb._pattern
            try:  # planted: without the vowels of the word's letters, وَنِعۡمَ is نعم
                fb._pattern = lambda *a, **k: None
                fb._REF.clear()
                self.assertIn("8:40:9", fb.anchor(naam, 8))
            finally:
                fb._pattern = saved
                fb._REF.clear()

    def test_the_ending_the_book_writes(self):
        from pipeline import farsh_books as fb
        ridwan = row("wafi", 231, 6)
        tamassu = row("wafi", 220, word="تمسوهن")
        amur = row("wafi", 203, words="يأمركم")
        with _NoTables(("wafi", 231, "رضون"), ("wafi", 220, "تمسوهن"), ("wafi", 202), ("wafi", 203)):
            self.assertNotIn("9:58:9", fb.anchor(ridwan, 9))  # the verb رَضُواْ
            self.assertEqual(fb.anchor(tamassu, 7), [])        # تَمَسُّوهَا
            self.assertNotIn("7:28:15", fb.anchor(amur, 7))    # a bare يَأۡمُرُ
            self.assertFalse(fb._ends_ok("رضوان", "رَضُواْ"))
            self.assertTrue(fb._ends_ok("رضوان", "رِضۡوَٰنٗا"))
            self.assertTrue(fb._ends_ok("بيوت", "بُيُوتِكُمۡ"))  # planted the other way: Ḥafṣ may add a pronoun

    def test_short_words_by_their_letters(self):
        from pipeline import farsh_books as fb
        huwa = row("wafi", 201, word="هو")
        udhun = row("idah", 209, 0)
        ana = row("wafi", 222, 18)
        with _NoTables(("wafi", 201), ("idah", 209, "لذن"), ("wafi", 222)):
            self.assertNotIn("7:51:4", fb.anchor(huwa, 7))     # لَهۡوٗا
            self.assertIn("7:57:1", fb.anchor(huwa, 7))        # وَهُوَ
            got = fb.anchor(udhun, 9)
            self.assertEqual(got, ["9:61:7", "9:61:9"])        # not the verb ٱئۡذَن 9:49, nor أَذَٰن 9:3
            ps = fb.anchor(ana, 7)
            self.assertIn("7:143:39", ps)                     # وَأَنَا۠
            self.assertNotIn("7:125:2", ps)                   # إِنَّآ
        self.assertTrue(fb._letters_same("أنا", "وَأَنَا۠"))
        self.assertFalse(fb._letters_same("أنا", "إِنَّآ") and fb._pattern("إِنَّآ", "أنا") == fb._pattern("أَنَا۠", "أنا"))
        self.assertFalse(fb._letters_same("مت", "كَلِمَتُ"))  # planted: كل is not a prefix

    def test_la_khawf_wherever(self):
        from pipeline import farsh_books as fb
        yaqub = row("idah", 194, 2)  # "لَا خَوْفٌ عَلَيْهِمْ" حيث وقع, Yaʿqūb
        with _NoTables(("idah", 194)):
            ps = fb.anchor(yaqub, 7)
        self.assertEqual(ps, ["7:35:14", "7:49:11"])  # فَلَا خَوۡفٌ too; not خَوۡفٗا 7:56 (the reading is about the fāʾ)


@needs.sources
@have_rows
class Order(unittest.TestCase):
    def test_the_rows_order_and_the_quote(self):
        from pipeline import farsh_books as fb
        with _NoTables(("wafi", 269, ("تذكرون",)), ("wafi", 275, ("وتغفر", "لن"))):
            rs = [r for r in fb.rows("wafi", [269, 270, 275]) if r["sura"] == 7 and r["where"] == "here"]
            infos, anchors = {}, {}
            for r in rs:
                anchors[id(r)], infos[id(r)] = fb.anchor_full(r, 7)
            tadh = next(r for r in rs if r["words"] == "تذكرون")
            self.assertEqual(len(anchors[id(tadh)]), 3)  # 7:3, 7:57, 7:201
            fb.order_window(rs, anchors, infos, set(), 7)
            self.assertEqual(anchors[id(tadh)], ["7:3:14"])
            # planted: the same row without its neighbours on the page stays ambiguous
            lone = {**tadh}
            a2, i2 = {id(lone): fb.anchor_full(lone, 7)[0]}, {id(lone): fb.anchor_full(lone, 7)[1]}
            fb.order_window([lone], a2, i2, set(), 7)
            self.assertEqual(len(a2[id(lone)]), 3)
            # وتغفر لنا: 7:149's وَيَغۡفِرۡ matches the book's words more closely than 7:23's تَغۡفِرۡ
            tagh = next(r for r in rs if r["words"] == "وتغفر لنا")
            self.assertEqual(anchors[id(tagh)], ["7:23:7"])
            q = infos[id(tagh)]["q"]
            self.assertGreater(q["7:149:14"], q["7:23:7"])


@needs.books
class BudurStage(unittest.TestCase):
    """The al-Budūr stage (ruled 2026-12-02): the tool finds the three settled places' sentences, and the verdict check rejects
    a verdict that quotes the book or gives no span, each with its planted twin."""

    def test_settled_places_found(self):
        from checks.budur_lookup import lookup
        for slot, page in (("8:11:6", 129), ("9:107:1", 139), ("9:128:13", 42)):  # رءوف: stated once, at 2:143
            self.assertIn(page, [h["page"] for h in lookup(slot)["hits"]], slot)

    def test_verdict_check(self):
        import tempfile
        from checks import budur_lookup as bl
        saved = bl.WORK, bl.VERDICTS
        with tempfile.TemporaryDirectory() as d:
            try:
                packet = [{"slot": "8:11:6", "kind": "differ", "hafs": "", "books": [], "footnote": [],
                           "rub_pages": [127, 130], "candidates": []}]
                good = {"slot": "8:11:6", "verdict": "books", "page": 129, "start": 294, "end": 353, "note": "Yaqub takhfif"}
                for v, ok in ((good, True), (dict(good, start=None), False),
                              (dict(good, note="كتب الطالب درسه في الصباح ثم خرج إلى السوق مع أخيه"), False)):
                    bl.WORK = Path(d) / "w"
                    bl.WORK.mkdir(exist_ok=True)
                    (bl.WORK / "t.json").write_text(json.dumps(packet))
                    bl.VERDICTS = Path(d) / "v"
                    bl.VERDICTS.mkdir(exist_ok=True)
                    (bl.VERDICTS / "t.json").write_text(json.dumps({"verdicts": [v]}))
                    self.assertEqual(not bl.check_verdicts("t")["bad"], ok, v)
            finally:
                bl.WORK, bl.VERDICTS = saved


@needs.sources
@have_rows
class FollowUps(unittest.TestCase):
    """The audit's follow-ups (2026-12-02), each read on its page."""

    def test_hisham_ibrahim_last_two_of_baraah(self):
        from pipeline.farsh_books import listed_places, site_rows
        r = row("wafi", 210, 3)  # the last two of Barāʾah: 9:114's two, not 9:70
        (c,) = site_rows(r)
        self.assertEqual(listed_places(c, 9), ["9:114:4", "9:114:20"])
        (p,) = site_rows(dict(r, sites=["في التوبة"]))  # planted: the restriction lost
        self.assertEqual(listed_places(p, 9), ["9:70:12", "9:114:4", "9:114:20"])


class FollowUpsData(unittest.TestCase):
    """The audit's follow-ups (2026-12-02) as the committed data holds them: reads only data/farsh_text, so it needs neither
    the spine nor the readers' rows."""

    def test_the_data_follows(self):
        from mushaf_core import yamlio
        from mushaf_core.paths import DATA
        t9 = yamlio.safe_load((DATA / "farsh_text" / "009.yaml").read_text(encoding="utf-8"))
        self.assertNotIn("9:70:12", t9)  # all twenty read the yāʾ form there
        self.assertTrue(any("hisham" in g["readers"] and g["text"] != t9["9:114:4"]["hafs"] for g in t9["9:114:4"]["groups"]))
        # idah 115 and al-Budūr (36, 71, 109, 120): Abū Jaʿfar reads the indefinite نبي / أنبياء with the yāʾ, as Ḥafṣ
        for su, slot in ((2, "2:91:24"), (3, "3:146:3"), (6, "6:112:4"), (7, "7:94:6")):
            t = yamlio.safe_load((DATA / "farsh_text" / f"{su:03d}.yaml").read_text(encoding="utf-8"))[slot]
            base = next(g for g in t["groups"] if g.get("base"))
            self.assertIn("ibn_wardan", base["readers"], slot)
            self.assertNotIn("ibn_wardan", next(g for g in t["groups"] if "qalun" in g["readers"])["readers"], slot)


if __name__ == "__main__":
    unittest.main()
