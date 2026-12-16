"""The hāʾ of the plural and dual pronoun (usul_problems ha_jam_yaqub_misses, ha_jam_hamzah_bare_mim, ha_jam_hamzah_dual;
the thaw of 2026-12-04).

YaqubHa: Yaʿqūb's hāʾ (idah 54-60): the mīm with no sukūn sign, the dual before a hamzat waṣl, Ruways' fifteen
dropped-yāʾ places (idah 56).
HamzahHa: Ḥamzah's عليهم، إليهم، لديهم (wafi 51), the same bare-mīm cause."""
import unittest

from mushaf_core.spine import words
from mushaf_model.api import Mushaf


M = Mushaf()


def word(rawi, slot, stop=False):
    su, ay = slot.split(":")[:2]
    return next(w for w in M.read(rawi, f"{su}:{ay}", stop=stop) if w.slot == slot)


def cats(w):
    return {r.cat: r.chosen for r in w.rules}


class YaqubHa(unittest.TestCase):
    DAMM = "هُ"

    def test_bare_mim(self):
        # عَلَيۡهِم بِٱلۡإِثۡمِ 2:85, تَأۡتِيهِم مِّنۡ 6:4: no sukūn sign on the mīm
        for rawi in ("ruways", "rawh"):
            for s in ("2:85:12", "4:69:10", "6:4:2", "6:138:23", "9:103:6", "15:14:3"):
                self.assertIn(self.DAMM, word(rawi, s).text, (rawi, s))

    def test_dual_before_wasl(self):
        self.assertIn(self.DAMM, word("rawh", "5:23:8").text)

    def test_ruways_dropped_ya(self):
        fifteen = ["7:38:30", "7:169:15", "7:203:3", "9:14:5", "9:70:2", "10:39:8", "15:3:4", "20:133:8", "24:32:11", "29:51:2",
                   "33:68:2", "37:11:1", "37:149:1", "40:7:25", "40:9:1"]
        for s in fifteen:
            self.assertIn(self.DAMM, word("ruways", s).text, s)
            self.assertNotIn(self.DAMM, word("rawh", s).text, s)
            self.assertNotIn(self.DAMM, word("ibn_wardan", s).text, s)
        self.assertTrue(word("rawh", "15:3:4").text.endswith("مِ"))   # Rawḥ's mīm follows his kasr (idah 58-60)
        for rawi in ("ruways", "rawh", "hafs"):                                    # «ومن يولهم» 8:16: kasr (idah 56)
            self.assertEqual(word(rawi, "8:16:2").text, words()["8:16:2"])
        for rawi in ("hafs", "warsh", "khallad"):                                  # the anchoring noise is gone (فوقهم)
            self.assertEqual(word(rawi, "5:66:13").text, words()["5:66:13"])


class HamzahHa(unittest.TestCase):
    """ha_jam_hamzah_bare_mim (wafi 51): Ḥamzah ḍamms عليهم، إليهم، لديهم in both states; a mīm with no sukūn sign is sākin."""
    DAMM, KASR = "هُ", "هِ"
    SLOTS = ("2:85:12", "4:69:10", "5:66:8", "6:6:18")           # عليهم / إليهم before a bāʾ or a mīm: no sukūn sign

    def test_hamzah_damm_others_kasr(self):
        for s in self.SLOTS:
            for rawi in ("khalaf_an_hamzah", "khallad"):
                w = word(rawi, s)
                self.assertIn(self.DAMM, w.text, (rawi, s))
                self.assertEqual(cats(w).get("ha_jam_yaa"), "damm_ha")
            for rawi in ("hafs", "ishaq", "idris", "ibn_wardan", "duri_kisai"):     # Khalaf al-ʿĀshir kasr before a mutaḥarrik (idah 54)
                w = word(rawi, s)
                self.assertIn(self.KASR, w.text, (rawi, s))                       # (Abū Jaʿfar's ṣilah of the mīm aside)
                self.assertNotIn(self.DAMM, w.text, (rawi, s))
                self.assertEqual(cats(w).get("ha_jam_yaa"), "kasr_ha")
        self.assertIn(self.DAMM, word("khallad", "1:7:4").text)                    # the sukūn-signed mīm, as before

    DUALS = ("2:229:31", "2:230:16", "2:233:43", "4:128:11", "5:23:8", "7:22:11", "20:121:8", "37:119:2")

    def test_dual_kasr(self):
        # ha_jam_hamzah_dual: wafi 51 names the three plural words only; Ḥamzah's print leaves عَلَيۡهِمَا 5:23 plain
        for s in self.DUALS:
            for rawi in ("khalaf_an_hamzah", "khallad"):
                w = word(rawi, s)
                self.assertNotIn(self.DAMM, w.text, (rawi, s))
                self.assertEqual(cats(w).get("ha_jam_yaqub"), "kasr_ha", (rawi, s))
            self.assertIn(self.DAMM, word("ruways", s).text, s)                    # Yaʿqūb's ḍamm stays (idah 55)

    def test_entry_not_anchored_at_the_dual(self):
        """Ḥamzah's listed entry of عليهم، إليهم، لديهم (wafi 51) has its 264 places and none of the eight duals (the old
        anchor's skeleton dropped the dual's alif and took all eight)."""
        from mushaf_model.statements import read_dir
        e = [st for st in read_dir()[0] if st["rule"] == "table:ha_mim_jam" and st.get("kind") == "listed"
             and set(st.get("values") or {}) >= {"khalaf_an_hamzah", "khallad"}]
        self.assertEqual(len(e), 1)
        places = set(e[0]["where"]["place"])
        self.assertEqual(len(places), 264)
        self.assertFalse(places & set(self.DUALS))

    def test_the_three_words_only(self):
        """The old detector cases at real places: the three words before a mutaḥarrik carry ha_jam_yaa (عَلَيۡهِم بِٱلۡإِثۡمِ 2:85,
        عَلَيۡهِمۡ غَيۡرِ 1:7); فِيهِمۡ (not one of the three, 2:129:3) and the dual عَلَيۡهِمَا (2:229:31) do not."""
        for s in ("2:85:12", "1:7:4"):
            self.assertIn("ha_jam_yaa", cats(word("khallad", s)), s)
        for s in ("2:129:3", "2:229:31"):
            self.assertNotIn("ha_jam_yaa", cats(word("khallad", s)), s)


if __name__ == "__main__":
    unittest.main()
