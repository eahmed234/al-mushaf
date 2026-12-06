"""Listed entries no detector reaches become occurrences (usul_problems listed_sura3_unapplied; the third thaw of 2026-12-05,
each test fails on 27360a5): an imālah entry that tilts the word for any rāwī (wafi 153-157), at the places pipeline.anchor's
pins keep; a naql entry with the hamzah inside the word (idah 120, wafi 109)."""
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


def word(rawi, slot, choice=None, stop=None):
    su, ay = slot.split(":")[:2]
    return next(w for w in m().read(rawi, f"{su}:{ay}", choice=choice, stop=stop) if w.slot == slot)


def rule(w, cat):
    return next((r for r in w.rules if r.cat == cat), None)


class ListedImala(unittest.TestCase):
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


class ListedNaql(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
