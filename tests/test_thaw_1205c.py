"""The third thaw of 2026-12-05 (Eisa's «fix all», the five usul_problems entries; build/thaw_1205c/diff.md). Each test fails on
27360a5, the base (run against build/thaw_1205c/base).

E1 listed_sura3_unapplied: listed entries no detector reaches become occurrences: an imālah entry that tilts the word for any rāwī
(wafi 153-157), at the places pipeline.anchor's pins keep; a naql entry with the hamzah inside the word (idah 120, wafi 109).
E2 munfasil_on_opened_ya_idafa: no munfaṣil on a yāʾ al-iḍāfah the rāwī opens (wafi 74, 185).
E3 jaa_al_badal_free_of_ibdal: at جاء آل the badal's lengths are the tas-hīl's; the ibdāl fixes the length (wafi 94).
E4 alan_badal_one_choice: the lām of آلآن is its own badal choice, bound by budur 146-147's combinations.
E5 idgham_kabir_label_mithlayn: al-Sūsī's merge of two near letters carries the mutaqāribayn case (wafi 53, 62).
"""
import itertools
import unittest

from mushaf_data import usul_tables
from mushaf_data.api import Mushaf
from mushaf_data.usul import apply

M = None


def m() -> Mushaf:
    global M
    if M is None:
        M = Mushaf()
    return M


def word(rawi, slot, choice=None):
    su, ay = slot.split(":")[:2]
    return next(w for w in m().read(rawi, f"{su}:{ay}", choice=choice) if w.slot == slot)


def rule(w, cat):
    return next((r for r in w.rules if r.cat == cat), None)


class E1Imala(unittest.TestCase):
    def test_ibn_dhakwan_mihrab_imran(self):
        # wafi 155: imālah only in the majrūr المحراب (3:39); wafi 154-155: fatḥ and imālah in the manṣūb (3:37) and in عمران
        self.assertEqual(sorted(rule(word("ibn_dhakwan", "3:39:7"), "imala_listed").wujuh), ["imala"])
        for s in ("3:37:14", "3:33:9", "3:35:4"):
            self.assertEqual(sorted(rule(word("ibn_dhakwan", s), "imala_listed").wujuh), ["fath", "imala"], s)
        self.assertEqual(word("ibn_dhakwan", "3:39:7").text, "ٱلۡمِحۡرٜابِ")

    def test_duri_kisai_ansari_and_its_context(self):
        # wafi 154: al-Dūrī ʿan al-Kisāʾī's أنصاري in Āl ʿImrān; the phrase's إلى is context (no imālah rule there)
        self.assertEqual(word("duri_kisai", "3:52:8").text, "أَنصٜارِيٓ")
        self.assertIsNone(rule(word("duri_kisai", "3:52:9"), "imala_listed"))

    def test_pins_keep_misanchors_out(self):
        # idah 140, wafi 152-153: Ḥamzah's taqlīl of القهار is the majrūr's; wafi 156: al-Sūsī's khulf is ترى's, not الملائكة's
        e = next(x for x in usul_tables.tables()["imala"]["listed"] if (x.get("words") or [""])[0] == "القهار")
        self.assertEqual(set(e["places"]), {"14:28:12", "14:48:10", "40:16:15"})
        self.assertEqual(word("khallad", "12:39:9").text, word("hafs", "12:39:9").text)
        self.assertIsNone(rule(word("khallad", "12:39:9"), "imala_listed"))
        self.assertIsNone(rule(word("susi", "39:75:2"), "imala_listed"))
        self.assertIsNone(rule(word("duri_kisai", "42:51:18"), "imala_listed"))

    def test_admission_names_any_rawi(self):
        self.assertTrue({"3:37:14", "3:33:9", "3:52:8", "23:44:4"} <= usul_tables._imala_listed_places())


class E1Naql(unittest.TestCase):
    def test_mil_ibn_wardan(self):
        # idah 120: Ibn Wardān's naql in ملء 3:91; Ibn Jammāz keeps the hamzah
        self.assertEqual(word("ibn_wardan", "3:91:11").text, "مِلُ")
        self.assertEqual(word("ibn_jammaz", "3:91:11").text, "مِلۡءُ")

    def test_rida_as_kfgqpc(self):
        # wafi 109: Nāfiʿ's naql in ردءا 28:34; KFGQPC's Warsh and Qālūn print رِداٗ
        self.assertEqual(word("warsh", "28:34:9").text, "رِدٗا")
        self.assertEqual(word("hafs", "28:34:9").text, "رِدۡءٗا")

    def test_at_the_stop_too(self):
        # «في الحالين» (idah 120): the listed occurrence stands on the stop word
        ws = [("3:91:10", "أَحَدِهِم"), ("3:91:11", "مِلۡءُ")]
        occs = Mushaf._listed_occs(ws, "3:91:11")
        self.assertIn("naql_listed", [o.cat for o in occs])
        self.assertEqual(apply(ws, [o for o in occs if o.cat == "naql_listed"], {"naql_listed": "naql"})["3:91:11"], "مِلُ")


class E2Munfasil(unittest.TestCase):
    def test_opened_ya_has_no_munfasil(self):
        w = word("qalun", "6:161:4")
        self.assertNotIn("\u0653", w.text)  # opened: رَبِّيَ, no maddah
        self.assertIsNone(rule(w, "munfasil"))
        self.assertNotIn("munfasil", m().choices("qalun", "6:161"))
        self.assertIsNotNone(rule(word("hafs", "6:161:4"), "munfasil"))  # Ḥafṣ's sākin yāʾ keeps it

    def test_khulf_follows_the_choice(self):
        key = "ya_idafa_kasr@41:50:19"
        self.assertIsNone(rule(word("qalun", "41:50:19"), "munfasil"))
        self.assertIsNotNone(rule(word("qalun", "41:50:19", {key: "sukun"}), "munfasil"))


class E3JaaAl(unittest.TestCase):
    def test_badal_only_on_the_tashil(self):
        k = "hamzatayn_kal_fath@15:61:2"
        self.assertIsNotNone(rule(word("warsh", "15:61:3", {k: "tashil_thaniya"}), "badal"))
        for w in ("ibdal_thaniya", "ibdal_thaniya_ishba"):
            x = word("warsh", "15:61:3", {k: w, "badal": "tul", "madd_arid": "ishba"})
            self.assertIsNone(rule(x, "badal"), w)
        self.assertEqual(word("warsh", "15:61:3", {k: "ibdal_thaniya"}).text, "الَ")


class E4Alan(unittest.TestCase):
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


    def test_every_alan_place_is_bound(self):
        # a lām with its own key and no constraint would be free of the hamzat al-waṣl (broken input: a third place in alan_places)
        from mushaf_data.constraints import CONSTRAINTS
        named = {k for c in CONSTRAINTS for k in c.get("cats", [])}
        self.assertEqual(usul_tables.alan_places(), {"10:51:7", "10:91:1"})
        for s in usul_tables.alan_places():
            self.assertIn(f"badal@{s}", named)


class E5Kabir(unittest.TestCase):
    def test_mutaqarib_case(self):
        self.assertTrue(rule(word("susi", "41:50:6"), "idgham_kabir").case.startswith("mutaqāribayn"))
        self.assertTrue(rule(word("susi", "10:21:6"), "idgham_kabir").case.startswith("mutaqāribayn"))
        self.assertTrue(rule(word("susi", "2:255:27"), "idgham_kabir").case.startswith("mithlayn"))  # يَعۡلَمُ مَا


if __name__ == "__main__":
    unittest.main()
