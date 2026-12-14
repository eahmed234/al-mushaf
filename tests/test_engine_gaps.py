"""The uṣūl gaps closed against KFGQPC's vowels (build/engine_gaps.md), read through the model at real places: naql across
words with the first word's vowel, ṣilah of the mīm al-jamʿ only on a plural pronoun, al-Sūsī's idghām kabīr (the first
letter without tanwīn or shadda), the hāʾ and mīm of the plural pronoun, the yāʾāt al-iḍāfah, iltiqāʾ al-sākinayn, and
al-Sūsī's mutaqāribayn.

Each test names a slot and what the rāwī reads there; a place the rule must not reach is asserted too, so a rule that
spreads to it fails."""
import unittest

from mushaf_model.api import Mushaf

from .shared import kfgqpc_word, same_as_kfgqpc

M = None


def m() -> Mushaf:
    global M
    if M is None:
        M = Mushaf()
    return M


_WORDS: dict = {}


def word(rawi, slot, choice=None, stop=False):
    su, ay = slot.split(":")[:2]
    k = (rawi, f"{su}:{ay}", repr(choice), stop)
    if k not in _WORDS:
        _WORDS[k] = {w.slot: w for w in m().read(rawi, f"{su}:{ay}", choice=choice, stop=stop)}
    return _WORDS[k][slot]


def rule(w, cat):
    return next((r for r in w.rules if r.cat == cat), None)


def cats(w):
    return [r.cat for r in w.rules]


def kfgqpc(test, rawi, *slots, choice=None):
    """Each slot as the rāwī reads it by default is KFGQPC's printed word (the vowel-aware key)."""
    for slot in slots:
        t = word(rawi, slot, choice).text
        test.assertTrue(same_as_kfgqpc(t, rawi, slot), (rawi, slot, t, kfgqpc_word(rawi, slot)))


class NaqlAcrossWords(unittest.TestCase):
    def test_the_sakin_takes_the_hamzahs_vowel(self):
        self.assertEqual(word("warsh", "2:33:9").text, "أَلَمَ")  # fatḥah of the hamzah
        kfgqpc(self, "warsh", "2:33:10")  # (KFGQPC's Warsh: the hamzah gone)
        self.assertEqual(word("warsh", "2:94:1").text, "قُلِ")  # kasrah of the hamzah

    def test_the_waw_of_the_plural_takes_it_over_the_silent_alif(self):
        self.assertEqual(word("warsh", "2:14:8").text, "خَلَوِاْ")

    def test_hamzah_before_its_alif(self):
        self.assertEqual(word("warsh", "2:62:8").text, "مَنَ")
        self.assertEqual(word("warsh", "2:62:9").text, "اٰمَنَ")  # the alif stays, the hamzah goes

    def test_a_tanwin_and_the_default_are_left_alone(self):
        self.assertEqual(word("warsh", "2:10:8").text, "عَذَابٌ")
        self.assertEqual(word("hafs", "2:33:9").text, "أَلَمۡ")


class SilahMim(unittest.TestCase):
    def test_kam_is_not_a_plural_mim(self):
        self.assertIsNone(rule(word("bazzi", "2:211:4"), "silah_mim"))
        self.assertEqual(word("bazzi", "2:211:4").text, word("hafs", "2:211:4").text)
        kfgqpc(self, "bazzi", "2:211:4")

    def test_a_plural_mim_is(self):
        """The positive case the old detector test had: a plural mīm before a mutaḥarrik (عَلَيۡهِمۡ غَيۡرِ 1:7)."""
        self.assertEqual(rule(word("bazzi", "1:7:4"), "silah_mim").chosen, "silah")
        kfgqpc(self, "bazzi", "1:7:4")


class IdghamKabir(unittest.TestCase):
    def test_not_after_a_tanwin_or_a_shadda(self):
        self.assertIsNone(rule(word("susi", "2:79:1"), "idgham_kabir"))  # فويل للذين: wafi 54-55
        self.assertEqual(rule(word("susi", "2:255:27"), "idgham_kabir").chosen, "idgham")  # يعلم ما
        self.assertIsNone(rule(word("susi", "18:37:11"), "idgham_kabir"))  # ثُمَّ مِن: a shaddah (wafi 54-55)
        kfgqpc(self, "susi", "2:79:1", "2:255:27", "18:37:11")


class HaMimJam(unittest.TestCase):
    def test_the_ha_after_a_yaa_before_a_mutaharrik(self):
        self.assertEqual(rule(word("khallad", "1:7:4"), "ha_jam_yaa").chosen, "damm_ha")
        self.assertEqual(word("khallad", "1:7:4").text, "عَلَيۡهُمۡ")
        self.assertIsNone(rule(word("khallad", "2:2:5"), "ha_jam_yaa"))  # فِيهِ: only the three words (wafi 51)

    def test_before_a_sakin_the_ha_and_the_mim(self):
        w = word("duri_abuamr", "2:61:38")  # عَلَيۡهِمُ ٱلذِّلَّةُ
        self.assertEqual([r.cat for r in w.rules], ["ha_jam_sakin_yaa", "mim_jam_sakin"])
        self.assertEqual(w.text, "عَلَيۡهِمِ")  # his kasr of the mīm
        self.assertEqual(word("hafs", "2:61:38").text, "عَلَيۡهِمُ")

    def test_the_mim_follows_the_ha(self):
        """itbāʿ: the mīm takes the hāʾ's vowel. Ruways and Rawḥ (mim_jam_sakin itbāʿ): ḍamm of the hāʾ after a yāʾ (2:61:38),
        kasr after a kasrah (2:93:17)."""
        for r in ("ruways", "rawh"):
            w = word(r, "2:61:38")
            self.assertEqual((rule(w, "ha_jam_sakin_yaa").chosen, rule(w, "mim_jam_sakin").chosen), ("damm_ha", "itbaa"), r)
            self.assertEqual(w.text, "عَلَيۡهُمُ", r)
            w = word(r, "2:93:17")
            self.assertEqual(rule(w, "mim_jam_sakin").chosen, "itbaa", r)
            self.assertEqual(w.text, "قُلُوبِهِمِ", r)
        w = word("duri_abuamr", "2:93:17")
        self.assertEqual(cats(w), ["ha_jam_sakin_kasra", "mim_jam_sakin"])
        kfgqpc(self, "duri_abuamr", "2:93:17", "2:61:38")


class HaMimJamYaqub(unittest.TestCase):
    """ha_mim_jam's case 0 (Ḥamzah's three words, wafi 51) and case 1 (Yaʿqūb's rule, idah 54-55), split 2026-12-01."""
    # idah 55's examples: a plural (فيهم، يزكيهم، فيوفيهم، مثليهم، صياصيهم، جنتيهم), a feminine plural (عليهن، إليهن، فيهن،
    # أيديهن), a dual (فيهما، عليهما), each after a sākin yāʾ
    YES = ["2:129:3", "3:164:15", "3:57:6", "3:13:16", "33:26:8", "34:16:7", "2:228:33", "12:31:5", "4:127:7", "60:12:25",
           "34:22:19", "2:229:31"]
    # the limits: the singular (عليه، إليه، فيه، نصليه، لديه، نؤتيه), a moving yāʾ (أيديَهم), no yāʾ (بهم، لهم، أرجلهم، أبوهما)
    NO = ["2:158:14", "2:28:12", "2:19:5", "4:30:7", "18:91:5", "4:74:19", "4:91:22", "5:38:4", "2:15:3", "2:11:3", "29:55:8",
          "18:82:13", "2:102:36", "24:2:11"]

    def test_the_rule_takes_the_pages_scope(self):
        for rawi in ("ruways", "rawh"):
            for slot in self.YES:
                w = word(rawi, slot)
                self.assertEqual(rule(w, "ha_jam_yaqub").chosen, "damm_ha", (rawi, slot))
                self.assertIn("\u0647\u064f", w.text, (rawi, slot))  # (Rawḥ's farsh نُوَفِّيهِمۡ at 3:57 is a farsh reading)
                self.assertNotIn("\u0647\u0650", w.text, (rawi, slot))

    def test_the_rule_leaves_the_stated_exclusions(self):
        for slot in self.NO:
            for rawi in ("ruways", "rawh"):
                w = word(rawi, slot)
                self.assertIsNone(rule(w, "ha_jam_yaqub"), (rawi, slot))
                self.assertEqual(w.text, word("hafs", slot).text, (rawi, slot))
        # Ḥamzah's three words are the first case's, not this one's
        self.assertIsNone(rule(word("ruways", "1:7:4"), "ha_jam_yaqub"))
        self.assertIsNotNone(rule(word("ruways", "1:7:4"), "ha_jam_yaa"))
        # before a hamzat waṣl the plural is the sākin-case's (cases 4, 5)
        self.assertIsNone(rule(word("ruways", "2:246:21"), "ha_jam_yaqub"))

    def test_the_damm_on_each_form_and_who_reads_it(self):
        for r in ("hafs", "khallad", "ishaq"):
            self.assertEqual(word(r, "2:129:3").text, "فِيهِمۡ")
        for r in ("khallad", "khalaf_an_hamzah"):  # Ḥamzah: kasr in the others (idah 57)
            self.assertEqual(rule(word(r, "2:129:3"), "ha_jam_yaqub").chosen, "kasr_ha")
        for r in ("ibn_wardan", "ibn_jammaz", "ishaq", "idris"):  # idah 57: kasr in everything Yaʿqūb damms
            self.assertIn("\u0647\u0650", word(r, "2:129:3").text, r)

    @unittest.expectedFailure  # ibn_wardan, ibn_jammaz at 2:129:3: no ha_jam_yaqub record (expected chosen kasr_ha, as Ishāq and Idrīs have)
    def test_abu_jafars_kasr_is_recorded(self):
        for r in ("ibn_wardan", "ibn_jammaz"):
            self.assertEqual(rule(word(r, "2:129:3"), "ha_jam_yaqub").chosen, "kasr_ha", r)

    def test_the_singular_keeps_its_kasrah(self):
        for r in ("ruways", "rawh"):
            self.assertEqual(word(r, "2:158:14").text, "عَلَيۡهِ")


class YaIdafa(unittest.TestCase):
    def test_listed_entries_name_who_opens(self):
        """wafi 188: Nāfiʿ alone opens بناتي إن … ستجدني إن (3:52:8 أنصاري إلى); Abū ʿAmr leaves his rule."""
        at = lambda r, s="3:52:8": list(next(x for x in word(r, s).rules if x.cat.startswith("ya_idafa")).wujuh)  # noqa: E731
        self.assertEqual(at("qalun"), ["opened"])
        self.assertEqual(at("warsh"), ["opened"])
        self.assertEqual(at("duri_abuamr"), ["sukun"])
        self.assertEqual(at("hafs"), ["sukun"])
        self.assertEqual(at("ibn_wardan"), ["opened"])  # = Qālūn (idah 161, 167)
        # wafi 188: Ibn Kathīr, Shuʿbah, Ḥamzah and al-Kisāʾī are sākin at وأمي إلهين (5:116:11); everyone else opens
        self.assertEqual(at("hafs", "5:116:11"), ["opened"])
        self.assertEqual(at("bazzi", "5:116:11"), ["sukun"])

    # one place of each class that no listed or place statement names (the class's own rule reaches it)
    KASR, FATH, LAM = "2:249:19", "2:30:24", "2:258:16"   # مِنِّيٓ إِلَّا, إِنِّيٓ أَعۡلَمُ, رَبِّيَ ٱلَّذِي

    def test_the_classes_rows(self):
        """The old profile rows of each class (wafi 185-192, idah 161, 167), read at a place of the class's own rule."""
        at = lambda r, s, cat: list(rule(word(r, s), cat).wujuh)  # noqa: E731
        # before hamzat al-qaṭʿ maksūrah (wafi 188): Nāfiʿ and Abū ʿAmr open, the others are sākin
        self.assertEqual(at("warsh", self.KASR, "ya_idafa_kasr"), ["opened"])
        self.assertEqual(at("duri_abuamr", self.KASR, "ya_idafa_kasr"), ["opened"])
        self.assertEqual(at("hafs", self.KASR, "ya_idafa_kasr"), ["sukun"])
        self.assertEqual(at("bazzi", self.KASR, "ya_idafa_kasr"), ["sukun"])
        # before hamzat al-qaṭʿ maftūḥah (wafi 185): Nāfiʿ, Ibn Kathīr, Abū ʿAmr open
        self.assertEqual(at("bazzi", self.FATH, "ya_idafa_fath"), ["opened"])
        self.assertEqual(at("shuba", self.FATH, "ya_idafa_fath"), ["sukun"])
        # before hamzat waṣl with the lām (wafi 189): Ḥamzah sākin, the rest open
        self.assertEqual(at("shuba", self.LAM, "ya_idafa_lam"), ["opened"])
        self.assertEqual(at("khallad", self.LAM, "ya_idafa_lam"), ["sukun"])

    def test_abu_jafar_other_class(self):
        """Abū Jaʿfar reads like Qālūn in every class (idah 161, 167): sākin in the class before other letters. (Every place of
        that class in the sūrahs looked at is a listed one, so the class's own statement is read.)"""
        from mushaf_model.statements import read_dir
        case = next(st for st in read_dir()[0] if st["rule"] == "ya_idafa_other" and st.get("kind") == "case")
        self.assertEqual(case["values"]["ibn_wardan"], ["sukun"])

    def test_every_row_cites_a_page(self):
        """No ya_idafa statement leaves a rāwī it names without a cite, and none cites `as_hafs` (ruled 2026-12-01)."""
        from mushaf_model.statements import read_dir
        bad = []
        for st in read_dir()[0]:
            if not (st["rule"].startswith("ya_idafa") or st["rule"] == "table:ya_idafa"):
                continue
            c = st.get("cite")
            for r in st.get("values") or {}:
                if r == "default":
                    continue
                cs = c.get(r) if isinstance(c, dict) else c
                if not cs or "as_hafs" in cs:
                    bad.append((st["id"], st["rule"], r, cs))
        self.assertEqual(bad, [])

    def test_a_listed_run_starts_at_its_first_word(self):
        """نعمتي التي: the yāʾ word is the first; ٱلَّتِيٓ is not the pronoun's yāʾ."""
        self.assertIsNotNone(rule(word("warsh", "2:40:4"), "ya_idafa_lam"))
        self.assertEqual(word("warsh", "2:40:4").text, "نِعۡمَتِيَ")
        self.assertFalse([r for r in word("warsh", "2:40:5").rules if r.cat.startswith("ya_idafa")])

    def test_rows_are_read_from_the_page_and_as_hafs_is_not_a_wajh(self):
        """ruled 2026-12-01: every row's wajh is the page's (wafi 185-192); never a wajh `spine`."""
        for rawi in ("warsh", "hafs", "bazzi", "shuba", "khallad", "ibn_wardan"):
            for w in m().read(rawi, "2:40", stop=False):
                for r in w.rules:
                    self.assertNotIn("spine", r.wujuh, (rawi, w.slot, r.cat))

    def test_ya_idafa_opened_or_sukun_at_a_place(self):
        # بَيۡتِي 2:125:18: al-Bazzī's sukūn against Ḥafṣ's opened yāʾ; عَهۡدِي 2:124:18: Shuʿbah opens it (wafi 189), Ḥafṣ is sākin
        self.assertEqual(word("bazzi", "2:125:18").text, "بَيۡتِي")
        self.assertEqual(word("hafs", "2:125:18").text, "بَيۡتِيَ")
        self.assertEqual(list(rule(word("shuba", "2:124:18"), "ya_idafa_lam").wujuh), ["opened"])
        self.assertEqual(word("shuba", "2:124:18").text, "عَهۡدِيَ")
        self.assertEqual(word("hafs", "2:124:18").text, "عَهۡدِي")


class IltiqaSakinayn(unittest.TestCase):
    """Iltiqāʾ al-sākinayn (wafi 213-216, idah 206), 2026-12-01: a final sākin before a hamzat waṣl that opens with ḍamm,
    whose third letter has a lāzim ḍamm; the places of sūrahs 1-6 are listed in build/iltiqa_mutaqarib.md."""
    HAFS = {"2:173:13": "iltiqa_sakinayn", "4:66:5": "iltiqa_sakinayn", "4:66:8": "iltiqa_sakinayn_aw",
            "5:3:51": "iltiqa_sakinayn", "5:49:1": "iltiqa_sakinayn", "5:117:8": "iltiqa_sakinayn", "6:10:1": "iltiqa_sakinayn",
            "6:145:30": "iltiqa_sakinayn", "6:65:21": "iltiqa_sakinayn_tanwin", "6:99:32": "iltiqa_sakinayn_tanwin"}

    HAFS_1_6 = {**HAFS, "4:49:14": "iltiqa_sakinayn_tanwin"}

    def test_the_places_of_sura_1_to_6(self):
        for slot, cat in self.HAFS.items():
            self.assertIsNotNone(rule(word("hafs", slot), cat), (slot, cat))
        # exactly these: no other word of sūrahs 1-6 carries an iltiqāʾ rule for Ḥafṣ
        got = {w.slot: r.cat for s in range(1, 7) for w in m().read("hafs", str(s), stop=False) for r in w.rules
               if r.cat.startswith("iltiqa")}
        self.assertEqual(got, self.HAFS_1_6)
        w = word("hafs", "4:66:5")
        self.assertEqual([r.cat for r in w.rules if r.cat.startswith("iltiqa")], ["iltiqa_sakinayn"])

    def test_the_excluded_kinds_do_not_fire(self):
        # the first condition: a hamzat waṣl that opens with fatḥ (the article) is not one (wafi 215): قل الروح 17:85
        self.assertFalse([r for r in word("hafs", "17:85:4").rules if r.cat.startswith("iltiqa")])
        # an ʿāriḍ ḍamm (wafi 215): أَنِ ٱمۡشُواْ 38:6
        self.assertFalse([r for r in word("hafs", "38:6:4").rules if r.cat.startswith("iltiqa")])

    def test_the_transform_sets_the_vowel(self):
        # wafi 214: ḍamm for Nāfiʿ, Ibn Kathīr, Ibn ʿĀmir, al-Kisāʾī; kasr for Ḥamzah, ʿĀṣim, Abū ʿAmr
        self.assertEqual(word("qalun", "2:173:13").text, "فَمَنُ")
        self.assertEqual(word("hafs", "2:173:13").text, "فَمَنِ")
        self.assertEqual(word("susi", "4:66:8").text, "أَوُ")  # Abū ʿAmr's ḍamm in أو (wafi 216)
        self.assertEqual(word("hafs", "4:66:8").text, "أَوِ")

    def test_the_tables_rows(self):
        from mushaf_core.ruwat import RUWAT
        # wafi 214: kasr for Ḥamzah, ʿĀṣim, Abū ʿAmr; idah 206: Yaʿqūb kasr. Exactly these eight read kasr alone at 2:173:13
        kasr = sorted(r for r in RUWAT if (x := rule(word(r, "2:173:13"), "iltiqa_sakinayn")) and list(x.wujuh) == ["kasr"])
        self.assertEqual(kasr, sorted(["hafs", "shuba", "khalaf_an_hamzah", "khallad", "duri_abuamr", "susi", "ruways", "rawh"]))
        # idah 206: Yaʿqūb's kasr in قل (قُلِ ٱدۡعُواْ 17:110, 7:195)
        for s in ("17:110:1", "7:195:20"):
            self.assertEqual(list(rule(word("ruways", s), "iltiqa_sakinayn_qul").wujuh), ["kasr"], s)
        self.assertEqual(list(rule(word("ruways", "4:66:8"), "iltiqa_sakinayn_aw").wujuh), ["damm"])
        self.assertEqual(list(rule(word("ibn_dhakwan", "6:65:21"), "iltiqa_sakinayn_tanwin").wujuh), ["kasr"])
        self.assertEqual(list(rule(word("hisham", "6:65:21"), "iltiqa_sakinayn_tanwin").wujuh), ["damm"])
        # Ibn Dhakwān's two khulf places are listed entries (wafi 216); the tanwīn of other places is his kasr
        self.assertEqual(list(rule(word("ibn_dhakwan", "7:49:7"), "iltiqa_sakinayn_tanwin").wujuh), ["damm", "kasr"])
        self.assertEqual(list(rule(word("ibn_dhakwan", "14:26:5"), "iltiqa_sakinayn_tanwin").wujuh), ["damm", "kasr"])


class MutaqaribaynSusi(unittest.TestCase):
    """al-Sūsī's idghām of the mutaqāribayn across two words (wafi 59-65), 2026-12-01."""

    def test_pairs_from_the_pages(self):
        for slot in ("2:200:14", "2:35:10"):  # ل into ر; ث into ش (wafi 63): the first word loses its last vowel
            self.assertEqual(word("susi", slot).text, word("hafs", slot).text.rstrip("\u064f"), slot)
        for slot in ("2:200:14", "2:35:10", "2:30:22"):
            self.assertEqual(rule(word("susi", slot), "idgham_kabir").chosen, "idgham", slot)

    def test_a_letter_with_a_place_list_only_at_its_places(self):
        # ح into ع only at 3:185 (wafi 61); ذبح على النصب (5:3) is iẓhār
        self.assertEqual(rule(word("susi", "3:185:11"), "idgham_kabir").chosen, "idgham")
        self.assertIsNone(rule(word("susi", "5:3:40"), "idgham_kabir"))

    def test_a_hāʾs_silah_is_not_counted(self):
        """wafi 53, ghayth-1 40, budur 53: جاوزه هو is merged and the ṣilah goes."""
        self.assertEqual(word("susi", "2:249:31").text, "جَاوَزَه")
        self.assertEqual(word("duri_abuamr", "2:249:31").text, "جَاوَزَهُۥ")  # al-Dūrī: iẓhār, the ṣilah stays

    def test_a_taa_marbutah_before_a_taa(self):
        """ruled 2026-12-01 (budur 130-337): ٱلنَّخۡلَةِ تُسَٰقِطۡ merges."""
        self.assertEqual(word("susi", "19:25:4").text, word("hafs", "19:25:4").text.rstrip("\u0650"))  # the tāʾ's kasrah goes
        self.assertEqual(rule(word("susi", "19:25:4"), "idgham_kabir").chosen, "idgham")

    def test_the_hamzah_is_left_out(self):
        """ruled 2026-12-01: two hamzahs across words follow the two-hamzahs tables, never the idghām kabīr (جَآءَ ءَالَ 15:61)."""
        self.assertIsNone(rule(word("susi", "15:61:2"), "idgham_kabir"))

    def test_19_27_idgham_first(self):
        """ruled 2026-12-01: at 19:27 جِئۡتِ شَيۡـٔٗا al-Sūsī's khulf has idghām first (the default)."""
        self.assertEqual(list(rule(word("susi", "19:27:8"), "idgham_kabir").wujuh), ["idgham", "izhar"])
        # (and his ibdāl of the sākin hamzah; the jīm's shaddah is the dāl of لقد merged into it, the idghām ṣaghīr
        # of قد before ج, wafi 131; KFGQPC's al-Sūsī prints لَقَد جِّيت)
        self.assertEqual(word("susi", "19:27:8").text, "\u062c\u0651\u0650\u064a\u062a")   # جِّيت
        self.assertEqual(word("susi", "19:27:8", {"idgham_kabir@19:27:8": "izhar"}).text, "\u062c\u0651\u0650\u064a\u062a\u0650")

    def test_the_tables_row(self):
        self.assertEqual(list(rule(word("susi", "2:255:27"), "idgham_kabir").wujuh), ["idgham"])
        self.assertEqual(list(rule(word("duri_abuamr", "2:255:27"), "idgham_kabir").wujuh), ["izhar"])
        self.assertEqual(list(rule(word("susi", "3:36:9"), "idgham_kabir_mim").wujuh), ["ikhfa_mim"])

    # The old unit cases (made-up slots through the detector), at the real places the old test or its page named. Each is
    # the rule present or absent, and both words as KFGQPC's al-Sūsī prints them.
    def merged(self, a, b, cat="idgham_kabir", chosen="idgham"):
        self.assertEqual(rule(word("susi", a), cat).chosen, chosen, a)
        kfgqpc(self, "susi", a, b)

    def kept(self, a):
        self.assertFalse([r for r in word("susi", a).rules if r.cat.startswith("idgham_kabir")], a)
        kfgqpc(self, "susi", a)

    def test_pairs_from_the_old_unit_cases(self):
        self.merged("24:45:2", "24:45:3")    # خَلَقَ كُلَّ: ق into ك (wafi 61)
        self.merged("2:200:14", "2:200:15")  # يَقُولُ رَبَّنَآ: ل into ر
        self.merged("3:36:9", "3:36:10", "idgham_kabir_mim", "ikhfa_mim")  # أَعۡلَمُ بِمَا: م before ب hidden, no shaddah
        self.merged("2:35:10", "2:35:11")    # حَيۡثُ شِئۡتُمَا: ث into ش (wafi 63)
        self.merged("2:52:5", "2:52:6")      # بَعۡدِ ذَٰلِكَ: د into ذ, kasrah after a sākin (wafi 62)
        self.merged("3:14:1", "3:14:2")      # زُيِّنَ لِلنَّاسِ: ن into ل after a vowelled letter

    def test_stops_and_conditions(self):
        """wafi 57-64: the stops (tanwīn, shaddah, the addressee's tāʾ) and the conditions on each letter."""
        self.kept("34:46:19")                # نَذِيرٞ لَّكُم: tanwīn (wafi 60)
        self.kept("2:200:9")                 # أَشَدَّ ذِكۡرٗا: shaddah
        self.kept("28:45:8")                 # كُنتَ ثَاوِيٗا: the addressee's tāʾ (wafi 60)
        self.kept("62:11:8")                 # وَتَرَكُوكَ قَآئِمٗا: ك into ق only after a mutaḥarrik (wafi 61)
        self.kept("38:30:2")                 # لِدَاوُۥدَ سُلَيۡمَٰنَ: a fatḥah dāl after a sākin (wafi 62)
        self.kept("2:178:33")                # بَعۡدَ ذَٰلِكَ
        self.merged("16:91:9", "16:91:10")   # بَعۡدَ تَوۡكِيدِهَا: except into tāʾ (wafi 62)
        self.kept("16:50:1")                 # يَخَافُونَ رَبَّهُم: ن after a sākin (wafi 64)
        self.merged("2:133:25", "2:133:26")  # وَنَحۡنُ لَهُۥ: except نحن
        self.kept("3:35:4")                  # عِمۡرَٰنَ رَبِّ: after a dagger alif (a sākin)
        self.merged("3:38:5", "3:38:6")      # قَالَ رَبِّ: a fatḥah lām after a sākin, except قال (wafi 64)
        self.merged("19:24:7", "19:24:8")    # جَعَلَ رَبُّكِ

    def test_the_waw_and_yaa_of_a_mithlayn(self):
        self.merged("2:249:32", "2:249:33")  # هُوَ وَٱلَّذِينَ (wafi 57)
        self.merged("2:254:10", "2:254:11")  # يَأۡتِيَ يَوۡمٞ (wafi 58)

    def test_inside_one_word(self):
        self.merged("2:21:6", "2:21:6", "idgham_kabir_word")    # خَلَقَكُمۡ (wafi 59)
        self.kept("2:63:3")                                      # مِيثَٰقَكُمۡ: a sākin before the qāf
        self.kept("20:132:10")                                   # نَرۡزُقُكَ: no mīm
        self.merged("2:200:3", "2:200:3", "idgham_kabir_word")  # مَّنَٰسِكَكُمۡ

    def test_a_silah_before_another_letter(self):
        self.merged("19:65:8", "19:65:9")    # لِعِبَٰدَتِهِۦ هَلۡ: merged, the ṣilah goes
        self.kept("10:68:8")                 # لَهُۥ مَا: a ṣilah before another letter, nothing
        self.kept("26:22:2")                 # نِعۡمَةٞ تَمُنُّهَا: a tanwīn still stops a tāʾ marbūṭah


if __name__ == "__main__":
    unittest.main()
