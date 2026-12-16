"""Listed entries no detector reaches become occurrences (usul_problems listed_sura3_unapplied; the third thaw of 2026-12-05,
each test fails on 27360a5): an imālah entry that tilts the word for any rāwī (wafi 153-157), at the places the entries' pins keep; a naql entry with the hamzah inside the word (idah 120, wafi 109)."""
import unittest

from mushaf_model.api import Mushaf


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
        self.assertEqual(word("khallad", "12:39:9").text, word("hafs", "12:39:9").text)
        self.assertIsNone(rule(word("khallad", "12:39:9"), "imala_listed"))
        self.assertIsNone(rule(word("susi", "39:75:2"), "imala_listed"))
        self.assertIsNone(rule(word("duri_kisai", "42:51:18"), "imala_listed"))

    def test_the_qahhar_entry_has_its_three_places(self):
        """idah 140, wafi 153: Ḥamzah's taqlīl of القهار, the majrūr: the entry's places exactly 14:48:10, 40:16:15 and 14:28:12
        (the entry the old table held under القهار), and the rule on each of them."""
        from mushaf_model.statements import read_dir
        e = [st for st in read_dir()[0] if st["rule"] == "table:imala" and "40:16:15" in ((st.get("where") or {}).get("place") or [])]
        self.assertEqual(len(e), 1)
        self.assertEqual(set(e[0]["where"]["place"]), {"14:28:12", "14:48:10", "40:16:15"})
        for s in ("14:28:12", "14:48:10", "40:16:15"):   # (read under its own key there, imala_ra)
            self.assertTrue([r for r in word("khallad", s).rules if r.table == "imala"], s)

    def test_admission_names_any_rawi(self):
        """An entry no detector reaches becomes an occurrence whatever rāwī it names: the four places of the old test carry the
        listed imālah for a rāwī the entry names."""
        for r, s in (("ibn_dhakwan", "3:37:14"), ("ibn_dhakwan", "3:33:9"), ("duri_kisai", "3:52:8"), ("duri_kisai", "23:44:4")):
            self.assertIsNotNone(rule(word(r, s), "imala_listed"), (r, s))


class ListedNaql(unittest.TestCase):
    def test_mil_ibn_wardan(self):
        # idah 120: Ibn Wardān's naql in ملء 3:91; Ibn Jammāz keeps the hamzah
        self.assertEqual(word("ibn_wardan", "3:91:11").text, "مِلُ")
        self.assertEqual(word("ibn_jammaz", "3:91:11").text, "مِلۡءُ")

    # (The old test_at_the_stop_too stopped on 3:91:11 (idah 120, «في الحالين»), which is inside its āyah; the API stops only at
    # the end of a reference of whole āyāt, so it is not restored.)

    def test_rida_as_kfgqpc(self):
        # wafi 109: Nāfiʿ's naql in ردءا 28:34; KFGQPC's Warsh and Qālūn print رِداٗ
        self.assertEqual(word("warsh", "28:34:9").text, "رِدٗا")
        self.assertEqual(word("hafs", "28:34:9").text, "رِدۡءٗا")


if __name__ == "__main__":
    unittest.main()
