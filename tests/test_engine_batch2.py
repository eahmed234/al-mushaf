"""Engine rules sūrahs 10-11 exposed (batch 2, 2026-12-02), each from its page; the KFGQPC print agrees where it covers the rāwī."""
import unittest

from checks.kfgqpc import key
from mushaf_core.spine import words
from mushaf_model.api import Mushaf

from .shared import kfgqpc_word, same_as_kfgqpc

IMALA, MADDAH = "\u065c", "\u0653"


class Batch2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def text(self, rawi, ref, slot, choice=None):
        return next(w.text for w in self.m.read(rawi, ref, stop=False, choice=choice) if w.slot == slot)

    def kfgqpc(self, rawi, ref, slot, choice=None):
        """The word as read (under `choice`: the wujūh KFGQPC's print reads) is KFGQPC's printed word (vowel-aware key)."""
        t = self.text(rawi, ref, slot, choice)
        self.assertTrue(same_as_kfgqpc(t, rawi, slot), (rawi, slot, t, kfgqpc_word(rawi, slot)))

    def test_fawatih_ra(self):
        """wafi 284: the alif of الر / المر tilted for Abū ʿAmr, Ibn ʿĀmir, Shuʿbah, Ḥamzah, al-Kisāʾī; Warsh bayna bayna; idah 143-144:
        Yaʿqūb and Abū Jaʿfar open; Khalaf his aṣl."""
        for r in ("duri_abuamr", "shuba", "hisham", "khallad", "warsh", "ishaq"):
            self.assertIn(IMALA, self.text(r, "10:1", "10:1:1"), r)
        for r in ("qalun", "bazzi", "hafs", "ibn_wardan", "ruways"):
            self.assertNotIn(IMALA, self.text(r, "11:1", "11:1:1"), r)

    def test_adra(self):
        """wafi 285: أدرى «حيث ورد وكيف نزل» for Abū ʿAmr, Ibn Dhakwān (khulf), Shuʿbah, Ḥamzah, al-Kisāʾī (KFGQPC's Shuʿbah prints it)."""
        self.assertIn(IMALA, self.text("shuba", "10:16", "10:16:9"))
        self.assertNotIn(IMALA, self.text("hafs", "10:16", "10:16:9"))
        self.assertNotIn(IMALA, self.text("ibn_dhakwan", "10:16", "10:16:9"))  # his first wajh, fatḥ
        self.assertIn(IMALA, self.text("ibn_dhakwan", "10:16", "10:16:9", {"imala_adra": "imala"}))

    def test_alan(self):
        """wafi 87, 107: Nāfiʿ's naql in آلآن; the ibdāl then takes madd or qaṣr (KFGQPC: Qālūn ءَآلَٰنَ, Warsh ءَالَٰنَ)."""
        self.assertEqual(key(self.text("qalun", "10:51", "10:51:7")), key("ءَآلَٰنَ"))
        self.assertEqual(key(self.text("warsh", "10:51", "10:51:7", {"hamzatayn_wasl@10:51:7": "wasl_ibdal_qasr"})), key("ءَالَٰنَ"))
        self.assertEqual(self.text("hafs", "10:91", "10:91:1"), words()["10:91:1"])

    def test_two_hamzahs_only_zukhruf(self):
        """idah 89: the istifhām's آلهتنا is al-Zukhruf's; 11:53 بتاركي آلهتنا has one hamzah."""
        self.assertEqual(self.text("ibn_wardan", "11:53", "11:53:9"), words()["11:53:9"])

    def test_silah_after_farsh(self):
        """wafi 68 (the third state, every qāriʾ): بِهِ before Abū ʿAmr's ءآلسحر stands between two mutaḥarriks (KFGQPC's al-Dūrī بِهِۦٓ)."""
        self.assertTrue(self.text("duri_abuamr", "10:81", "10:81:7").startswith("بِهِۦ"))
        self.kfgqpc("duri_abuamr", "10:81", "10:81:7", {"munfasil": "tawassut"})  # (his print's munfaṣil: tawassuṭ)
        self.assertEqual(self.text("hafs", "10:81", "10:81:7"), "بِهِ")

    def test_tarik_not_imala(self):
        """تَارِكُۢ 11:12: the kāf with its tanwīn is not a pronoun after the rāʾ (KFGQPC's Warsh, al-Dūrī)."""
        self.assertNotIn(IMALA, self.text("duri_abuamr", "11:12", "11:12:2"))
        for r in ("duri_abuamr", "warsh"):
            self.kfgqpc(r, "11:12", "11:12:2")

    def test_ibdal_no_madd_before_mutaharrik(self):
        """ءَأَلِدُ 11:72, Warsh's ibdāl: no lāzim madd before a mutaḥarrik (KFGQPC ءَالِدُ); ءَأَنذَرۡتَهُمۡ keeps it."""
        self.assertEqual(key(self.text("warsh", "11:72", "11:72:3", {"hamzatayn": "ibdal"})), key("ءَالِدُ"))
        self.assertIn(MADDAH, self.text("warsh", "2:6", "2:6:6", {"hamzatayn": "ibdal"})[:4])
        self.kfgqpc("warsh", "2:6", "2:6:6", {"hamzatayn": "ibdal"})

    def test_rasm_alif_before_second_hamzah(self):
        """نَشَٰٓؤُاْ إِنَّكَ 11:87: two hamzahs across words though an alif of the rasm stands between (KFGQPC eases the second)."""
        self.assertNotEqual(self.text("qalun", "11:87", "11:87:17"), words()["11:87:17"])
        for r in ("qalun", "warsh", "duri_abuamr"):
            self.kfgqpc(r, "11:87", "11:87:17")
        self.assertEqual(self.text("hafs", "11:87", "11:87:17"), words()["11:87:17"])


    def test_khalaf_naql_sal(self):
        """idah 120-121: Khalaf al-ʿĀshir's naql in the imperative of السؤال after a wāw or a fāʾ, wherever it comes; Abū Jaʿfar and
        Yaʿqūb keep the hamzah (budur 151 at 10:94)."""
        for ref, slot in (("4:32", "4:32:18"), ("7:163", "7:163:1"), ("10:94", "10:94:8")):
            self.assertEqual(self.text("ishaq", ref, slot), self.text("duri_kisai", ref, slot), slot)
            self.assertEqual(self.text("ruways", ref, slot), words()[slot], slot)

    def test_ayati_alladhina(self):
        """wafi 190: Ibn ʿĀmir and Ḥamzah keep the yāʾ of «آياتي الذين يتكبرون» (7:146) sākin; Qālūn opens it."""
        self.assertFalse(self.text("hisham", "7:146", "7:146:3").endswith("\u064e"))
        self.assertTrue(self.text("qalun", "7:146", "7:146:3").endswith("\u064e"))

    def test_sawaat(self):
        """wafi 83: Warsh's wāw in سوءات, qaṣr or tawassuṭ; tawassuṭ only with the badal's tawassuṭ."""
        self.assertEqual(list(self.m.choices("warsh", "7:20")["lin_hamz@7:20:10"]), ["qasr", "tawassut"])
        base = {"madd_arid": "ishba", "imala_alif_tanith": "taqlil"}
        self.m.read("warsh", "7:26", choice={**base, "lin_hamz@7:26:8": "tawassut", "badal": "tawassut"})
        with self.assertRaises(ValueError):
            self.m.read("warsh", "7:26", choice={**base, "lin_hamz@7:26:8": "tawassut", "badal": "tul"})


if __name__ == "__main__":
    unittest.main()
