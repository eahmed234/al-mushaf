"""al-Futūḥ's footnote farsh (checks.futuh.footnotes) and the filler of its jamʿ labels
(checks.futuh.fill), on the examples of Eisa's label rulings (STATUS, Decisions, 2026-11-29). Each
test has a planted error that it must catch. Needs ../mushaf."""
import copy
import unittest

from . import needs

DURRAH = {"ibn_wardan", "ibn_jammaz", "ruways", "rawh", "ishaq", "idris"}


@needs.futuh
class Footnotes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from checks.futuh import footnotes as F
        cls.F = F

    def parse(self, fid, vol, text=None):
        fn = dict(self.F.footnotes(vol)[fid])
        if text is not None:
            fn["text"] = text
        out = []
        for it in self.F.items(fn):
            self.F.statements(it)
            out.append((it, self.F.groups(it)))
        return out

    def test_named_and_the_rest(self):
        """7:26 وَلِبَاسَ (v2 p186): Nāfiʿ, Ibn ʿĀmir, al-Kisāʾī, Abū Jaʿfar with the fatḥ and its
        bracketed word; "والباقون" the other twelve; the verse cut off, cited as ش."""
        (it, gs), *_ = self.parse("v2-p186-fn1", 2)
        self.assertEqual(it.verses[:1], ["ش"])
        fath = next(g for g in gs if g["words"])
        self.assertEqual(set(fath["readers"]), {"qalun", "warsh", "hisham", "ibn_dhakwan", "abul_harith", "duri_kisai",
                                                "ibn_wardan", "ibn_jammaz"})
        rest = next(g for g in gs if not g["words"])
        self.assertEqual(len(rest["readers"]), 12)
        self.assertNotIn("ش:", it.body)

    def test_planted_name(self):
        """The same footnote with Ḥamzah dropped from the ḍamm group: he falls to "والباقون", and the
        rest no longer matches the footnote's own list of them ("وهم المدنيان …"), which is reported."""
        text = self.F.footnotes(2)["v2-p186-fn1"]["text"].replace("وعاصم وحمزة", "وعاصم")
        (it, gs), *_ = self.parse("v2-p186-fn1", 2, text)
        fath = next(g for g in gs if g["words"])
        self.assertIn("khallad", fath["readers"])
        self.assertTrue(any(p.startswith("rest listed") for p in it.problems), it.problems)
        (it, gs), *_ = self.parse("v2-p186-fn1", 2)
        self.assertFalse(it.problems)

    def test_sihab_leaves_the_durrah_possible(self):
        """صحاب in the footnote itself (7:3 تَذَكَّرُونَ, v2 p163; 3:115, v1 p349): Ḥamzah, al-Kisāʾī, Ḥafṣ
        surely, the Durrah three only possibly, in that group and in "والباقون"."""
        for fid, vol in (("v2-p163-fn1", 2), ("v1-p349-fn1", 1)):
            (it, gs), *_ = self.parse(fid, vol)
            sihab = next(g for g in gs if "hafs" in g["readers"])
            self.assertEqual(set(sihab["readers"]), {"hafs", "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai"})
            self.assertEqual(set(sihab["maybe"]), DURRAH)
            rest = next(g for g in gs if g is not sihab)
            self.assertEqual(set(rest["maybe"]), DURRAH)
            self.assertFalse(DURRAH & set(rest["readers"]))

    def test_two_head_words(self):
        """"(يَفۡعَلُواْ)، (يُكۡفَرُوهُ) قرأها صحاب …": one item about two words, each bracket its own."""
        (it, gs), = self.parse("v1-p349-fn1", 1)
        self.assertEqual(len(it.brackets), 2)
        rest = next(g for g in gs if g["words"])
        self.assertEqual(len(rest["words"]), 2)

    def test_khulf(self):
        """7:176 يلهث ذلك (v2 p289): "ولقالون الخلف" puts Qālūn in the iẓhār group and the rest, with khulf."""
        (it, gs), *_ = self.parse("v2-p289-fn1", 2)
        both = [g for g in gs if "qalun" in g["readers"]]
        self.assertEqual(len(both), 2)
        self.assertTrue(all("qalun" in g["khulf"] for g in both))

    def test_anchor(self):
        """A head printed as the variant still finds its word, one letter off (نُشُرًا / بُشۡرًا), and
        not where two words are one letter off."""
        slots = [("7:57:7", "بُشۡرَۢا"), ("7:57:8", "بَيۡنَ")]
        self.assertEqual(self.F.anchor(["نُشُرَۢا"], slots), [])
        self.assertEqual(self.F.anchor(["نُشُرَۢا"], slots, near=True), ["7:57:7"])
        self.assertEqual(self.F.anchor(["بَيۡنَ"], slots), ["7:57:8"])

    def test_text_records_read(self):
        """Footnotes the extractor emits as text records after the table are read too."""
        fn = self.F.footnotes(1)["v1-p349-fn1"]
        self.assertTrue(fn.get("from_text"))


@needs.futuh
class Fill(unittest.TestCase):
    """The filler on the rulings' own examples, one piece at a time."""

    @classmethod
    def setUpClass(cls):
        from checks.futuh import fill as F
        from checks.futuh.footnotes import entries, surah_rows
        cls.F, cls.entries, cls.surah_rows = F, staticmethod(entries), staticmethod(surah_rows)
        cls.cache = {}

    def box(self, surah, page, slot, prior=False, mutate=None):
        key = (surah, page, slot, prior)
        if key not in self.cache:
            rows = self.surah_rows(surah)
            segs = {r.segment for r in rows if r.id.startswith(page) and any(w.id == slot for w in r.full)}
            seg_rows = [r for r in rows if r.segment in segs]
            fe = self.entries(surah, rows)[0]
            pr = [e for k in range(1, surah) for e in self.entries(k)[0] if e["source"] == "footnote"] if prior else []
            self.cache[key] = (seg_rows, fe, pr)
        seg_rows, fe, pr = self.cache[key]
        if mutate:
            seg_rows = mutate(copy.deepcopy(seg_rows))
        boxes, _ = self.F.fill(surah, seg_rows, fe, pr)
        return {r.id: (b.members[r.id], b.maybe[r.id], r) for b in boxes for r in b.rows}

    def test_ruling_1_several_rows(self):
        """2:29 (v1 pp68-69): al-Dūrī ʿan Abī ʿAmr, named with qaṣr ("قالون واندرج البصريان"), is also in
        "قالون واندرج من اندرج: بالتوسط" by his tawassuṭ, with Ibn ʿĀmir and ʿĀṣim."""
        b = self.box(2, "v1-p068", "2:29:3")
        tawassut = [rid for rid, (m, _, r) in b.items() if "بالتوسط" in r.label and r.label.startswith("قالون واندرج من اندرج")]
        self.assertTrue(tawassut)
        m = b[tawassut[0]][0]
        self.assertTrue({"duri_abuamr", "hisham", "ibn_dhakwan", "shuba", "hafs"} <= m, m)
        qasr = [rid for rid, (m, _, r) in b.items() if r.label.startswith("قالون واندرج البصريان")]
        self.assertIn("duri_abuamr", b[qasr[0]][0])

    def test_ruling_2_unlisted(self):
        """5:5 وَهُوَ (v1 p540): Ibn ʿĀmir, ʿĀṣim, Yaʿqūb and Isḥāq, in no row, go to Ibn Kathīr's row;
        the iskān readers to Qālūn's (possibly: the farsh is carried from an earlier footnote)."""
        b = self.box(5, "v1-p540", "5:5:39", prior=True)
        ibn_kathir = next(v for v in b.values() if v[2].label.startswith("ابن كثير: بضم هاء"))
        got = ibn_kathir[0] | ibn_kathir[1]
        self.assertTrue({"hisham", "ibn_dhakwan", "shuba", "hafs", "ruways", "rawh", "ishaq"} <= got, got)
        self.assertFalse({"duri_abuamr", "susi", "duri_kisai"} & got)
        qalun = next(v for v in b.values() if v[2].label.startswith("قالون واندرج من اندرج: بإسكان"))
        self.assertTrue({"duri_abuamr", "susi", "duri_kisai", "ibn_wardan"} <= qalun[0] | qalun[1])

    def test_ruling_3_other_wajh(self):
        """37:157 (v5 p120): Qālūn, named in the ṣilah rows, is in "الجميع عدا من سيأتي" by his iskān."""
        b = self.box(37, "v5-p120", "37:157:2")  # (v5-p120-r5)
        row1 = next(v for v in b.values() if v[2].label.startswith("الجميع عدا من سيأتي"))
        self.assertIn("qalun", row1[0])

    def test_engine_gap_bridged(self):
        """1:7 عَلَيۡهُمۡ: the engine has no hāʾ of عليهم (ha_mim_jam), so Rawḥ and Khallād would fit
        "الجميع عدا من سيأتي" (عَلَيۡهِمۡ). The rows that surely name them print the ḍamm, which stands in."""
        b = self.box(1, "v1-p049", "1:7:4")
        row1 = next(v for v in b.values() if v[2].label.startswith("الجميع عدا من سيأتي"))
        self.assertFalse({"rawh", "khallad", "ruways", "khalaf_an_hamzah"} & (row1[0] | row1[1]))
        self.assertIn("qalun", row1[0])  # his iskān (ruling 3)

        def unname(rows):  # planted: Rawḥ's own row no longer names him, so nothing shows his ḍamm
            for r in rows:
                if "rawh" in (r.ruwat or []) or "rawh" in r.ruwat_min:
                    r.ruwat = [x for x in r.ruwat or [] if x != "rawh"]
                    r.ruwat_min = [x for x in r.ruwat_min if x != "rawh"]
            return rows

        b = self.box(1, "v1-p049", "1:7:4", mutate=unname)
        row1 = next(v for v in b.values() if v[2].label.startswith("الجميع عدا من سيأتي"))
        self.assertIn("rawh", row1[0] | row1[1])


if __name__ == "__main__":
    unittest.main()
