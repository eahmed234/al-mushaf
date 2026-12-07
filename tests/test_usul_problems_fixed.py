"""data/usul_problems.yaml's entries fixed from their pages (the orchestrator's audited thaw, 2026-12-02), and checks.usul_listed,
the sweep that reports a listed entry the engine places and never reads."""
import unittest
from types import SimpleNamespace as NS

from checks import usul_listed as ul
from mushaf_data.api import Mushaf

M = Mushaf()
HAMZAH = set("\u0621\u0654\u0623\u0625\u0624\u0626")


def hafs(slot):
    from mushaf_data.spine import words
    return words()[slot]


def no_hamzah(t):
    return not set(t) & HAMZAH


def word(rawi, slot, stop=False):
    su, ay = slot.split(":")[:2]
    return next(w for w in M.read(rawi, f"{su}:{ay}", stop=stop) if w.slot == slot)


def cats(w):
    return {r.cat: list(r.wujuh) for r in w.rules}


class HadhfDamm(unittest.TestCase):
    """Abū Jaʿfar's ḥadhf, idah 108-110: the listed words read, the hamzah on a tatweel included, at a stop too."""

    def test_the_listed_words(self):
        t = word("ibn_wardan", "12:31:8").text                                      # maftūḥah after a fatḥah: مُتَّكًا
        self.assertTrue(no_hamzah(t) and t.endswith("\u0643\u0657\u0627"), t)
        t = word("ibn_jammaz", "9:120:32").text                                     # «يَطَوْنَ مثل يَرَوْنَ»: the fatḥah stays
        self.assertTrue(no_hamzah(t) and "\u0637\u064e\u0648\u06e1" in t, t)
        t = word("ibn_wardan", "12:29:10").text                                     # maksūrah after a kasrah
        self.assertTrue(no_hamzah(t) and "\u0637\u0650\u064a" in t, t)
        t = word("ibn_jammaz", "56:72:6").text                                      # the tatweel seat: the ḍamm moves back
        self.assertTrue(no_hamzah(t) and "\u0634\u064f\u0648" in t, t)
        self.assertEqual(cats(word("ibn_wardan", "56:72:6"))["hadhf_damm"], ["hadhf", "tahqiq"])  # Ibn Wardān's khulf, idah 110

    def test_at_a_stop_and_once(self):
        w = word("ibn_wardan", "12:91:9", stop=True)
        self.assertTrue(no_hamzah(w.text), w.text)
        self.assertEqual(sum(1 for r in word("ibn_jammaz", "56:72:6").rules if r.cat == "hadhf_damm"), 1)

    def test_the_others_keep_it(self):
        self.assertEqual(word("warsh", "12:31:8").text, hafs("12:31:8"))
        self.assertEqual(word("ruways", "12:29:10").text, hafs("12:29:10"))


class FromThePages(unittest.TestCase):
    def test_warsh_dhib(self):  # wafi 102
        self.assertTrue(no_hamzah(word("warsh", "12:13:10").text))
        self.assertEqual(word("qalun", "12:13:10").text, hafs("12:13:10"))

    def test_abu_amr_taqlil_in_ruya(self):  # wafi 149-150, budur 160-167
        for r in ("duri_abuamr", "susi"):
            self.assertIn("taqlil", sum((v for k, v in cats(word(r, "12:5:5")).items() if k.startswith("imala")), []))
        self.assertEqual(cats(word("warsh", "12:5:5"))["imala_listed"], ["fath", "taqlil"])

    def test_mizjah(self):  # budur 167
        self.assertEqual(cats(word("warsh", "12:88:12"))["imala_listed"], ["fath", "taqlil"])
        self.assertEqual(cats(word("khallad", "12:88:12"))["imala_listed"], ["imala"])
        self.assertEqual(cats(word("qalun", "12:88:12")).get("imala_listed", ["fath"]), ["fath"])

    def test_yaqub_maab(self):  # idah 176, 179, budur 171
        self.assertEqual(word("ruways", "13:36:25").text, hafs("13:36:25") + "\u06e6")
        self.assertEqual(word("warsh", "13:36:25").text, hafs("13:36:25"))

    def test_a_zaidah_kept_in_both_states_at_the_stop(self):
        self.assertTrue(word("bazzi", "13:9:5", stop=True).text.endswith("\u06e6"))
        self.assertTrue(word("ruways", "2:40:13", stop=True).text.endswith("\u06e6"))
        self.assertFalse(word("warsh", "13:9:5", stop=True).text.endswith("\u06e6"))

    def test_warsh_badal_after_the_naql_in_alan(self):  # wafi 76-78
        self.assertEqual(cats(word("warsh", "10:51:7"))["badal"], ["qasr", "tawassut", "tul"])
        self.assertEqual(cats(word("warsh", "2:71:18"))["badal"], ["qasr", "tawassut", "tul"])

    def test_akhadhat_feminine_not_merged(self):  # wafi 137, idah 131-132
        self.assertNotIn("idgham_saghir_word", cats(word("warsh", "7:78:1")))
        self.assertEqual(cats(word("warsh", "2:51:7"))["idgham_saghir_word"], ["idgham"])

    def test_abu_jafar_eases_israil_and_kain(self):  # idah 112 (the entry had a wajh the engine's vocabulary lacked)
        t = word("ibn_jammaz", "2:40:2").text
        self.assertIn("\u06ec", t)
        self.assertNotIn("\u0621", t)
        self.assertIn("\u064a\u06ec", word("ibn_wardan", "3:146:1").text)
        self.assertEqual(word("ruways", "2:40:2").text, hafs("2:40:2"))

    def test_ya_idafa_stores_its_places_only(self):
        from pipeline.anchor import ya_idafa_places
        self.assertEqual(ya_idafa_places(["7:143:9", "7:143:10"]), ["7:143:9"])  # «أرني أنظر»: أنظر is the quote's neighbour
        self.assertEqual(ya_idafa_places(["7:181:2", "7:143:9"]), ["7:143:9"])     # خَلَقۡنَآ, a stray anchor beside a yāʾ word
        self.assertEqual(ya_idafa_places(["43:68:1", "43:68:2"]), ["43:68:1"])     # يَٰعِبَادِ: Ḥafṣ drops the yāʾ, the place kept
        self.assertEqual(ya_idafa_places(["14:31:1", "14:31:2", "14:31:3"]), ["14:31:2"])  # «قل لعبادي الذين»: the yāʾ word

    def test_the_farsh_holds_the_retired_istifham(self):
        import yaml
        from mushaf_data.paths import DATA
        t = yaml.safe_load((DATA / "usul" / "hamzatayn.yaml").read_text(encoding="utf-8"))
        self.assertFalse([x for x in t.get("listed") or [] if x.get("words") in (["العنكبوت"], ["النمل"], ["أعنك لأنت يوسف"])])
        self.assertTrue(word("ibn_wardan", "12:90:2").text.startswith("\u0625\u0650\u0646"))


class Sweep(unittest.TestCase):
    def rule(self, table, wujuh, cat="x"):
        return NS(table=table, cat=cat, wujuh={w: [] for w in wujuh})

    def test_classify(self):
        self.assertEqual(ul.classify([self.rule("imala", ["taqlil"])], "imala", ["taqlil"])[0], "applied")
        self.assertEqual(ul.classify([self.rule("imala", ["fath"])], "imala", ["taqlil"])[0], "other")
        self.assertEqual(ul.classify([self.rule("badal", ["qasr"])], "imala", ["taqlil"])[0], "not_read")
        self.assertEqual(ul.classify([], "hamz_waqf", ["ibdal"], waqf="ibdal")[0], "applied")
        # a listed category's rule has no table of its own: the engine's category map says whose it is
        self.assertEqual(ul.classify([NS(table="", cat="ya_zaida_listed", wujuh={"kept_both": []})], "ya_zaida", ["kept_both"])[0],
                         "applied")

    def test_a_phrase_run_is_one_place(self):
        rows = [{"table": "ya_zaida", "case": "c", "words": "ما كنا نبغ", "rawi": "warsh", "slot": s, "kind": k}
                for s, k in (("18:64:4", "not_read"), ("18:64:5", "not_read"), ("18:64:6", "applied"))]
        ul.runs(rows)
        self.assertEqual([r["kind"] for r in rows], ["context", "context", "applied"])

    def test_the_fixed_entries_are_read(self):
        rows = ul.sweep(["hadhf_damm"], jobs=1)
        self.assertTrue(rows)
        self.assertEqual({r["kind"] for r in rows}, {"applied"})


def rule(w, cat):
    return next((r for r in w.rules if r.cat == cat), None)


class UsulPass(unittest.TestCase):
    """The uṣūl pass of 2026-12-07 (Eisa's thaw): data/usul_problems.yaml's entries fixed from their pages. Each test fails on
    419c3f0 unless it says otherwise."""

    def test_rid_abu_jafar(self):  # abu_jafar_rid_tanwin_alif, idah 119, wafi 109: the naql and an alif for the tanwīn
        for r in ("ibn_wardan", "ibn_jammaz"):
            t = word(r, "28:34:9").text
            self.assertTrue(no_hamzah(t) and t.endswith("\u064e\u0627"), (r, t))
        self.assertTrue(word("warsh", "28:34:9").text.endswith("\u0657\u0627"))  # Nāfiʿ keeps the tanwīn

    def test_aajami(self):  # hamzatayn_aajami_idkhal, wafi 85, 89
        for r in ("qalun", "duri_abuamr", "susi"):
            self.assertEqual(rule(word(r, "41:44:9"), "hamzatayn_listed").chosen, "tashil_idkhal", r)
        t = word("hisham", "41:44:9").text                               # Hishām drops the first hamzah
        self.assertEqual(rule(word("hisham", "41:44:9"), "hamzatayn_listed").chosen, "isqat_ula")
        self.assertTrue(t.startswith("\u0623\u064e") and sum(c in HAMZAH for c in t) == 1, t)

    def test_ada_ula(self):  # naql_ada_ula_partial, wafi 107-108: the tanwīn merges into the lām; Qālūn's hamzah on the wāw
        w = word("qalun", "53:50:4")
        self.assertEqual(rule(w, "hamz_mufrad_listed").chosen, "hamz_sakina_for_waw")
        self.assertIn("\u0624\u06e1", w.text)
        for r in ("warsh", "duri_abuamr"):
            t = word(r, "53:50:4").text
            self.assertTrue(no_hamzah(t) and "\u0644\u0651" in t, (r, t))
        t = word("warsh", "3:198:21").text  # after a tanwīn, an article inside its word takes no shaddah (passes on 419c3f0)
        self.assertEqual(t.count("\u0651"), 1, t)

    def test_luluu_56_23(self):  # ibdal_sakin_luluu_56_23_unplaced, wafi 102: Shuʿbah's first hamzah, every occurrence
        t = word("shuba", "56:23:2").text
        self.assertNotIn("\u0624", t)
        self.assertEqual(rule(word("shuba", "56:23:2"), "ibdal_sakin_ayn").chosen, "ibdal")
        self.assertIn("\u0624", word("hafs", "56:23:2").text)

    def test_bazzi_silah_before_tashdid(self):  # madd_lazim_silah_bazzi_tashdid, wafi 225-226
        self.assertTrue(word("bazzi", "80:10:2").text.endswith("\u06e5\u0653"))

    def test_farsh_wa_an_40_26(self):  # silah_mim_hamza_next_word_farsh, wafi 52, 354: the farsh's وَأَن
        self.assertTrue(word("duri_abuamr", "40:26:14").text.startswith("\u0648"))
        self.assertFalse(word("hafs", "40:26:14").text.startswith("\u0648"))
        self.assertIsNone(rule(word("warsh", "40:26:12"), "silah_mim_hamza"))
        self.assertIsNotNone(rule(word("hafs", "40:26:12"), "silah_mim_hamza"))

    def test_yaltakum(self):  # hamz_mufrad_yaltakum_added_hamzah, wafi 102-103, budur 302
        for r in ("duri_abuamr", "ruways", "rawh"):
            self.assertFalse(no_hamzah(word(r, "49:14:20").text), r)
        t = word("susi", "49:14:20").text
        self.assertTrue(no_hamzah(t) and "\u064e\u0627" in t, t)
        self.assertTrue(no_hamzah(word("hafs", "49:14:20").text))

    def test_ya_zaida_places(self):  # ya_zaida_places_not_applied, wafi 194-195
        self.assertIn("\u06e6", word("qalun", "27:36:8").text)
        for r in ("hisham", "rawh"):  # dropped; Rawḥ's at the stop only
            self.assertNotIn("\u06e6", word(r, "27:36:8").text, r)
        self.assertEqual(rule(word("qalun", "54:8:3"), "ya_zaida_listed").chosen, "kept_wasl")
        self.assertIn("\u06e6", word("qalun", "54:8:3").text)
        self.assertNotIn("\u06e6", word("hafs", "54:8:3").text)

    def test_yasin_nun(self):  # idgham_saghir_yasin_nun_not_applied, wafi 136-137: the label on the opening
        self.assertEqual(rule(word("warsh", "36:1:1"), "idgham_saghir_word").chosen, "idgham")
        self.assertEqual(rule(word("qalun", "36:1:1"), "idgham_saghir_word").chosen, "izhar")
        self.assertEqual(rule(word("shuba", "68:1:1"), "idgham_saghir_word").chosen, "idgham")

    def test_akhadhtuha(self):  # idgham_saghir_akhadhtuha_unpinned, wafi 137
        self.assertIn("\u062a\u0651", word("qalun", "22:48:9").text)
        for r in ("hafs", "bazzi"):
            self.assertNotIn("\u062a\u0651", word(r, "22:48:9").text, r)

    def test_kalimatayn_after_farsh_hamzah(self):  # hamzatayn_kalimatayn_after_farsh_hamzah, wafi 95-96: passes on 419c3f0
        self.assertNotIn("\u0625", word("qalun", "19:7:2").text)
        self.assertIn("\u0625", word("hisham", "19:7:2").text)


if __name__ == "__main__":
    unittest.main()
