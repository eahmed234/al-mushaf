"""The maintainer's reading rulings (docs/decisions.md, "Reading rulings" and the reading rulings under "Data model"), one
test each, asserting on the engine what the ruling says. Each docstring names the ruling's date and pages as decisions.md
gives them. Words come from the spine by slot; the only Arabic typed here is what the ruling itself writes.

Left out here: rulings marked provisional, not ruled, not built, and those whose words give no value to assert."""
import itertools
import unittest

from mushaf_core import yamlio
from mushaf_core.paths import SPINE
from mushaf_core.ruwat import RUWAT
from mushaf_model.api import Mushaf

from . import needs
from .needs import sources
from .shared import planted


spine = unittest.skipUnless(SPINE.exists(), "sources/ not set up: tools/fetch_sources.py, tools/build_spine.py")
PAUSE = {chr(c) for c in range(0x06D6, 0x06DC)}            # the waqf signs drawn after a word, not part of its reading


def bare(t: str) -> str:
    """The word without its waqf signs, its marks in one order (mushaf_model.text.normalize)."""
    from mushaf_model.text import normalize
    return normalize("".join(c for c in t if c not in PAUSE))


_m = None


def mushaf():
    global _m
    if _m is None:
        from mushaf_model.api import Mushaf
        _m = Mushaf()
    return _m


def ayah(slot: str) -> str:
    return slot.rsplit(":", 1)[0]


def word(rawi: str, slot: str, ref: str | None = None, **kw):
    return next(w for w in mushaf().read(rawi, ref or ayah(slot), **kw) if w.slot == slot)


def options(rawi: str, ref: str, key: str, stop=None) -> list:
    """The ordered wujūh of one choice key (the first is the default)."""
    return list(mushaf().choices(rawi, ref, stop).get(key, {}))


DAMMA, KASRA, FATHA, SHADDA, SUKUN, MADDAH = "\u064f", "\u0650", "\u064e", "\u0651", "\u0652", "\u0653"


def rule(w, cat: str):
    return next(r for r in w.rules if r.cat == cat)


def feature_names(keys: list) -> list:
    """The feature of each farsh choice value, in order (None: the letters alone)."""
    return [k.split(" +", 1)[1].split("@")[0] if " +" in k else None for k in keys]


def hafs(slot: str) -> str:
    from mushaf_model.api import hafs_text
    return hafs_text(slot)


HAMZAHS = set("\u0621\u0623\u0624\u0625\u0626\u0654\u0655")
HARAKAT = {chr(c) for c in range(0x064B, 0x0653)} | {"\u0670"}
SMALL_SIN, TASHIL, TATWEEL, HAMZAH = "\u06dc", "\u06ec", "\u0640", "\u0621"


def marked(text: str, letter: str, marks: str) -> bool:
    """Some letter `letter` of the text carries every one of `marks` (in any order)."""
    from mushaf_model.text import clusters
    return any(c[0] == letter and set(marks) <= set(c[1:]) for c in clusters(text))


PLACES = ("2:128:10", "2:260:5", "4:153:17", "7:143:9", "41:29:5")


def faults(m, rawi: str) -> list[str]:
    """The places where `rawi` does not read ikhtilās, or is offered another farsh reading."""
    out = []
    for slot in PLACES:
        ref = slot.rsplit(":", 1)[0]
        w = next(w for w in m.read(rawi, ref, stop=False) if w.slot == slot)
        names = [r.feature["name"] for r in w.rules if r.cat == "farsh_feature" and r.feature]
        if names != ["ikhtilas"] or f"farsh:{slot}" in m.choices(rawi, ref):
            out.append(slot)
    return out


@spine
class DataModel(unittest.TestCase):
    def test_rasm_kept_mawallaha(self):
        """The rasm is kept (ruled 2026-12-04, on 2:148:4 مولاها for Ibn ʿĀmir; Ibn ʿĀmir's print p. 23): a dagger alif
        on the dotless yāʾ, مُوَلَّىٰهَا, for both his ruwāt."""
        for r in ("hisham", "ibn_dhakwan"):
            self.assertEqual([bare(t) for t in mushaf().farsh_texts(r, "2:148:4")], [bare("مُوَلَّىٰهَا")], r)
            self.assertEqual(bare(word(r, "2:148:4").text), bare("مُوَلَّىٰهَا"), r)

    def test_place_fixed_wajh_is_its_own_choice(self):
        """A place-fixed wajh is its own choice cat@slot (2026-12-03); Ibn Dhakwān's زَادَ: khulf in the whole
        Qurʾān, imālah only at 2:10 (uṣūl rulings of 2026-12-01, README). The place is its own key with imālah alone; the
        category elsewhere keeps both."""
        ch = mushaf().choices("ibn_dhakwan", "2:10")
        self.assertEqual(list(ch["imala_zad@2:10:4"]), ["imala"])
        self.assertNotIn("imala_zad", ch)
        self.assertEqual(set(options("ibn_dhakwan", "2:247", "imala_zad")), {"fath", "imala"})

    def test_ruus_al_ay_by_count(self):
        """Ruʾūs al-āy by count (2026-12-02; budur 203): Warsh by the Madanī akhīr, al-Dūrī and al-Sūsī by the Baṣrī, each
        with the Madanī awwal as a second wajh; everyone else by the Kūfī (the `count` statement)."""
        from mushaf_model.statements import load
        want = {"warsh": ["madani2", "madani1"], "duri_abuamr": ["basri", "madani1"], "susi": ["basri", "madani1"]}
        self.assertEqual({r: load().values(r, "count", "") for r in RUWAT},
                         {r: want.get(r, ["kufi"]) for r in RUWAT})

    def test_ayah_numbering_per_rawi(self):
        """Āyah numbering per rāwī (ruled 2026-12-03): the eight KFGQPC prints by its numbering (Ḥafṣ and Shuʿbah Kūfī,
        Warsh and Qālūn Madanī akhīr, al-Bazzī and Qunbul Makkī, al-Dūrī and al-Sūsī Madanī awwal); at the khulf places
        Makkī an end after 73:15:11 and 78:40:4, none after 91:14:2; Madanī awwal an end after 3:92:7, none after 3:97:5;
        KFGQPC's al-Sūsī end at 71:25:4 not followed."""
        from render import numbering as N
        want = {"hafs": "kufi", "shuba": "kufi", "warsh": "madani2", "qalun": "madani2", "bazzi": "makki",
                "qunbul": "makki", "duri_abuamr": "madani1", "susi": "madani1"}
        self.assertEqual({r: N.count(r) for r in want}, want)
        for r in ("bazzi", "qunbul"):
            self.assertEqual([s in N.ends(r) for s in ("73:15:11", "78:40:4", "91:14:2")], [True, True, False], r)
        for r in ("duri_abuamr", "susi"):
            self.assertEqual([s in N.ends(r) for s in ("3:92:7", "3:97:5")], [True, False], r)
        self.assertNotIn("71:25:4", N.ends("susi"))

    def test_no_joining_rule_crosses_two_suras(self):
        """No joining rule crosses two sūrahs (2026-12-02; wafi 45, 47), «no connection» the default for all twenty
        (ruled 2026-12-10): the tanwīn ending 101 gives no naql into 102's first hamzah; the word reads as it does at
        the sūrah's start."""
        for r in RUWAT:
            joined = word(r, "102:1:1", "101:11-102:1")
            self.assertEqual(joined.text, mushaf().read(r, "102:1")[0].text, r)

    def test_silah_before_a_suras_end_stays(self):
        """No joining rule crosses two sūrahs (2026-12-02; wafi 45, 47): «a ṣilah before it stays». al-Bazzī's ṣilah of
        the mīm on 47:38's last word read on into 48."""
        w = word("bazzi", "47:38:29", "47:38-48:1")
        self.assertEqual([r.chosen for r in w.rules if r.cat == "silah_mim"], ["silah"])

    def test_tahrir_binds_per_whole_reading(self):
        """A taḥrīr binds per whole reading, not per span (decided 2026-12-08): Warsh's badal and madd ʿāriḍ are refused
        together whatever is read, though 2:8 read on has no madd ʿāriḍ of its own to refuse."""
        from mushaf_model.relations import load
        choice = {"badal": "tul", "madd_arid": "qasr"}
        self.assertEqual(load().check("warsh", choice), ["warsh_badal_arid"])
        self.assertTrue(load().valid("warsh", {**choice, "madd_arid": "ishba"}))
        self.assertNotIn("madd_arid", mushaf().choices("warsh", "2:8", stop=False))
        self.assertTrue(mushaf().read("warsh", "2:8", choice, stop=False))


@spine
class UsulRulings(unittest.TestCase):
    def test_ya_idafa_has_no_as_hafs_wajh(self):
        """data/statements/ya_idafa.yaml rows are read from the page (2026-12-01; wafi 185-192, idah 161-169); `as_hafs`
        is not a wajh."""

        from mushaf_core.paths import DATA
        rows = yamlio.safe_load((DATA / "statements" / "ya_idafa.yaml").read_text(encoding="utf-8"))
        vals = [v for row in rows for vs in (row.get("values") or {}).values() for v in vs]
        self.assertTrue(vals)
        self.assertEqual([v for v in vals if v == "as_hafs"], [])

    def test_ha_mim_jam_two_cases(self):
        """ha_mim_jam case 0 is two cases (2026-12-01): Ḥamzah's ḍamm in عليهم إليهم لديهم (wafi 51); Yaʿqūb's ḍamm of the
        hāʾ of a pronoun after a sākin yāʾ (idah 54-55). So فيهم 2:129:3: Yaʿqūb ḍamm, Ḥamzah kasr."""
        from mushaf_model.text import clusters

        def ha(r, slot):
            return next(c for c in clusters(word(r, slot).text) if c[0] == "\u0647")
        for slot in ("1:7:4", "3:77:20", "3:44:9"):        # عليهم، إليهم، لديهم
            for r in ("khalaf_an_hamzah", "khallad", "ruways", "rawh"):
                self.assertEqual(ha(r, slot), "\u0647" + DAMMA, (slot, r))
        for r in ("ruways", "rawh"):
            self.assertEqual(ha(r, "2:129:3"), "\u0647" + DAMMA, r)
        for r in ("khalaf_an_hamzah", "khallad"):
            self.assertEqual(ha(r, "2:129:3"), "\u0647" + KASRA, r)

    def test_susi_mudgham_ha_loses_its_silah(self):
        """al-Sūsī: the ṣilah of a mudgham hāʾ is dropped and the idghām stands (2026-12-01; wafi 53, 68): 2:37:8-9."""
        w = word("susi", "2:37:8", choice={"idgham_kabir": "idgham"})
        self.assertEqual(rule(w, "idgham_kabir").chosen, "idgham")
        self.assertNotIn("\u06e5", w.text)                    # the small wāw of the ṣilah

    def test_susi_jiti_shayan_idgham_first(self):
        """al-Sūsī's idghām kabīr at 19:27 جئت شيئا: idghām first, iẓhār the other wajh (2026-12-01; budur 200)."""
        self.assertEqual(options("susi", "19:27", "idgham_kabir@19:27:8"), ["idgham", "izhar"])

    def test_ruways_idgham_kabir_only_at_listed_place(self):
        """Ruways: no idghām kabīr except a khulf at the places al-Īḍāḥ lists (2:20) (2026-12-01)."""
        self.assertEqual(set(options("ruways", "2:20", "idgham_kabir@2:20:17")), {"izhar", "idgham"})
        self.assertEqual(options("ruways", "2:120", "idgham_kabir"), ["izhar"])   # al-Sūsī's site 2:120:13


@spine
class Places(unittest.TestCase):
    def test_nima_ikhtilas_first(self):
        """نعما 2:271:4, 4:58:18 (2026-12-01; wafi 227): ikhtilās first for Qālūn, al-Dūrī, al-Sūsī, Shuʿbah; iskān the
        other."""
        for slot in ("2:271:4", "4:58:18"):
            for r in ("qalun", "duri_abuamr", "susi", "shuba"):
                keys = options(r, ayah(slot), f"farsh:{slot}")
                self.assertEqual(feature_names(keys), ["ikhtilas", None], (slot, r))
                self.assertTrue(set(keys[1]) & {SUKUN, "\u06e1"}, (slot, r))   # the sukūn (either code point)

    def test_duri_bariikum_yamurukum_yansurukum_iskan_first(self):
        """al-Dūrī's بارئكم / يأمركم / ينصركم stay iskān first (2026-12-01; wafi 202-203)."""
        for slot in ("2:54:13", "2:54:20", "2:67:7", "4:58:3", "3:160:12"):
            keys = options("duri_abuamr", ayah(slot), f"farsh:{slot}")
            self.assertEqual(feature_names(keys), [None, "ikhtilas"], slot)

    def test_tawrah_qalun_fath_first(self):
        """التوراة for Qālūn (2026-12-02): fatḥ first, taqlīl the option (wafi 230's order)."""
        self.assertEqual(options("qalun", "3:3", "imala_tawrah@3:3:10"), ["fath", "taqlil"])

    def test_fabashshir_ibadi_susi(self):
        """فبشر عباد 39:17 for al-Sūsī (2026-12-26, before it 2026-12-02; wafi 197): ḥadhf in both states alone. The open yāʾ is
        not of the ṭarīq of the Shāṭibiyyah, and is not offered."""
        self.assertNotIn("ya_zaida_listed@39:17:12", mushaf().choices("susi", "39:17"))
        self.assertEqual(rule(word("susi", "39:17:12"), "ya_zaida_listed").chosen, "dropped")

    def test_atika_and_diafan(self):
        """آتيك 27:39-40 and ضعافا 4:9 (2026-12-02; wafi 153-154, budur 76, 237, idah 140; order of 2026-12-05): Khalaf ʿan
        Ḥamzah imālah; Khallād fatḥ and imālah, fatḥ first; Khalaf al-ʿĀshir imālah at آتيك, fatḥ at ضعافا."""
        for slot in ("27:39:6", "27:40:8", "4:9:8"):
            key = f"imala_listed@{slot}"
            ref = "27:39-40" if slot.startswith("27") else "4:9"
            self.assertEqual(options("khalaf_an_hamzah", ref, key), ["imala"], slot)
            self.assertEqual(options("khallad", ref, key), ["fath", "imala"], slot)
        for r in ("ishaq", "idris"):
            for slot in ("27:39:6", "27:40:8"):
                self.assertEqual(options(r, "27:39-40", f"imala_listed@{slot}"), ["imala"], (r, slot))
            self.assertEqual(list(rule(word(r, "4:9:8"), "imala_listed").wujuh), ["fath"], r)

    def test_abu_jafar_alif_lam_mim_allah(self):
        """Abū Jaʿfar at الٓمٓ ٱللَّهُ 3:1-2 (2026-12-02; budur 58; and 2026-12-05): the mīm with ishbāʿ only; ٱللَّهُ
        with its hamzah in waṣl, written with a hamzah on the alif (أَللَّهُ)."""
        for r in ("ibn_wardan", "ibn_jammaz"):
            ws = {w.slot: w for w in mushaf().read(r, "3:1-2")}
            self.assertEqual(list(rule(ws["3:1:1"], "madd_lazim_haraka").wujuh), ["ishba"], r)
            self.assertEqual(ws["3:2:1"].text, "\u0623" + FATHA + hafs("3:2:1")[1:], r)

    def test_man_tagha_taqlil_first(self):
        """79:37 من طغى for Abū ʿAmr (2026-12-02; budur 337): taqlīl first, fatḥ second."""
        for r in ("duri_abuamr", "susi"):
            self.assertEqual(options(r, "79:37", "imala_ras_ay@79:37:3"), ["taqlil", "fath"], r)

    def test_aamintum_yaqub(self):
        """ءأمنتم 67:16 for Yaʿqūb (2026-12-02; idah 86-87): Rawḥ taḥqīq of the second hamzah, Ruways tas-hīl."""
        self.assertEqual(list(rule(word("rawh", "67:16:1"), "hamzatayn").wujuh), ["tahqiq"])
        self.assertEqual(list(rule(word("ruways", "67:16:1"), "hamzatayn").wujuh), ["tashil"])

    def test_settled_from_budur(self):
        """Settled from al-Budūr (2026-12-02): 8:11 وينزل Yaʿqūb takhfīf (budur 129); 9:107 والذين Abū Jaʿfar without the
        wāw (budur 139); رءوف 2:143, 2:207, 9:117, 9:128 Yaʿqūb qaṣr, without the wāw after the hamzah (budur 42)."""
        for r in ("ruways", "rawh"):
            self.assertNotIn(SHADDA, word(r, "8:11:6").text, r)
            for slot in ("2:143:44", "2:207:10", "9:117:26", "9:128:13"):
                self.assertNotIn("\u0648", word(r, slot).text, (r, slot))
        for r in ("ibn_wardan", "ibn_jammaz"):
            self.assertEqual(word(r, "9:107:1").text, hafs("9:107:1")[2:], r)   # Ḥafṣ's word less its وَ

    def test_khalaf_ashir_naql_in_fasal(self):
        """10:94 فسأل (2026-12-02; idah 120-121, budur 151): Khalaf al-ʿĀshir's naql in the imperative of السؤال after a
        fāʾ: no hamzah left."""
        for r in ("ishaq", "idris"):
            self.assertEqual(set(word(r, "10:94:8").text) & HAMZAHS, set(), r)

    def test_anni_15_49_fath(self):
        """15:49:3 أنّي (approved 2026-12-03; wafi 185-187, idah 161-168): fatḥ for Qālūn, Warsh, al-Bazzī, Qunbul,
        al-Dūrī, al-Sūsī, Ibn Wardān, Ibn Jammāz."""
        for r in ("qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi", "ibn_wardan", "ibn_jammaz"):
            self.assertEqual(bare(word(r, "15:49:3").text)[-2:], "\u064a" + FATHA, r)

    def test_ya_of_tanbih_munfasil_only(self):
        """The yāʾ of tanbīh (and the hāʾ of tanbīh) is munfaṣil only (ruled 2026-12-04; wafi 73; budur 28, 65): يَٰٓأَيُّهَا،
        يَٰٓأَبَتِ، هَٰٓأَنتُمۡ carry no muttaṣil; هَٰٓؤُلَآءِ keeps the muttaṣil of its last alif."""
        madd = ("munfasil", "muttasil")
        for slot in ("2:21:1", "12:4:5", "3:66:1"):
            self.assertEqual([x.cat for x in word("hafs", slot).rules if x.cat in madd], ["munfasil"], slot)
            for r in ("qalun", "warsh"):
                self.assertEqual([x.cat for x in word(r, slot).rules if x.cat == "muttasil"], [], (r, slot))
        for r in ("hafs", "qalun", "warsh"):
            self.assertEqual(sorted(x.cat for x in word(r, "2:31:12").rules if x.cat in madd), list(madd), r)

    def test_abu_jafar_sakt_on_every_letter_of_the_openings(self):
        """Abū Jaʿfar's sakt on the openings (2026-12-04; idah 188, budur 16): every one of the twenty-nine
        openings and عسق, a single letter too, the small sīn on every letter, the last included."""
        from mushaf_core.spine import words
        openings = [s for s, t in words().items() if s.endswith(":1") and not set(t) & HARAKAT]
        self.assertEqual(len(openings), 30)
        for r in ("ibn_wardan", "ibn_jammaz"):
            for slot in openings:
                letters = sum(1 for c in hafs(slot) if "\u0621" <= c <= "\u064a")
                self.assertEqual(word(r, slot).text.count(SMALL_SIN), letters, (r, slot))


@spine
class Rulings20261205(unittest.TestCase):
    def test_walanajziyanna_nun_first(self):
        """Order of wujūh (2026-12-05): Ibn Dhakwān's ولنجزين 16:96 nūn first (budur 182) — Ḥafṣ's word first."""
        keys = options("ibn_dhakwan", "16:96", "farsh:16:96:8")
        self.assertEqual(len(keys), 2)
        self.assertEqual(keys[0], hafs("16:96:8"))
        self.assertNotEqual(keys[1], hafs("16:96:8"))

    def test_suqah_amarah_first_on_the_rasm(self):
        """Ibn Wardān's سقاة / عمرة 9:19 first (2026-12-05; idah 269, budur 134), written on the rasm's letters: the letter
        the wajh does not read carries the round zero, U+0652 (the rasm's marks, ruled 2026-12-05)."""
        for slot, unread in (("9:19:2", "\u064a"), ("9:19:4", "\u0627")):
            keys = options("ibn_wardan", "9:19", f"farsh:{slot}")
            self.assertEqual(len(keys), 2, slot)
            self.assertNotEqual(keys[0], hafs(slot), slot)
            self.assertEqual(keys[1], hafs(slot), slot)
            self.assertIn(unread + SUKUN, keys[0], slot)

    def test_warsh_araytum_tashil_first(self):
        """Warsh's أرأيتم tas-hīl first (2026-12-05): the first text has the tas-hīl dot (U+06EC), the second not."""
        for slot in ("6:46:2", "10:50:2"):
            keys = options("warsh", ayah(slot), f"farsh:{slot}")
            self.assertEqual([TASHIL in k for k in keys], [True, False], slot)

    def test_khallad_stop_on_al_takes_naql(self):
        """Khallād stopping on an al- word with no sakt and no stop form chosen: the app takes naql by itself, it does not
        refuse (2026-12-05; wafi 106, budur 24-25). 2:166's last word."""
        m = mushaf()
        auto = m.read("khallad", "2:166", {"sakt_al": "none"}, stop=True)[-1]
        naql = m.read("khallad", "2:166", {"sakt_al": "none", "waqf": "naql"}, stop=True)[-1]
        self.assertEqual((auto.waqf, auto.text), ("naql", naql.text))

    def test_khallad_sakt_with_the_plain_sad(self):
        """Khallād's sakt on al- and shayʾ goes with the plain ṣād of 1:6:2, and no sakt with its ishmām (2026-12-26; dabba 162
        n. 1), in one passage and in the whole reading. The planted twin: without the row nothing is refused."""
        def refused(m) -> set:
            return {(sakt, way) for sakt in ("sakt", "none") for way, key in ways.items()
                    if m.ask("refused_by", rawi="khallad", choice={"sakt_al": sakt, "farsh:1:6:2": key})}

        def fails(m, choice) -> bool:
            try:
                m.read("khallad", "1:1-2:20", choice)
            except ValueError:
                return True
            return False
        m = mushaf()
        ishmam, plain = m.choices("khallad", "1:6")["farsh:1:6:2"]
        ways = {"ishmam": ishmam, "plain": plain}
        self.assertEqual(refused(m), {("sakt", "ishmam"), ("none", "plain")})
        self.assertEqual([fails(m, c) for c in ({}, {"sakt_al": "sakt"}, {"farsh:1:6:2": plain},
                                                {"sakt_al": "sakt", "farsh:1:6:2": plain})], [False, True, True, False])
        with planted({"relations/implications.yaml": lambda rows: [r for r in rows if r["id"] != "khallad_sakt_al_sirat"]}) as p:
            self.assertEqual(refused(p), set())

    def test_kisai_reads_one_of_two_words_with_a_dammah(self):
        """al-Kisāʾī's two at 55:56:5 and 55:74:2: a ḍammah at one and a kasrah at the other, either way round, the default
        al-Dūrī's ḍammah first and Abū al-Ḥārith's second (2026-12-30; wafi 365-366, budur 311). The planted twin: without
        the row the like pairs are read."""
        words = ("55:56:5", "55:74:2")

        def read(m, rawi, choice):
            try:
                got = {w.slot: w.text for w in m.read(rawi, "55:56-55:74", choice)}
            except ValueError:
                return None
            return tuple("\u0645" + DAMMA in got[s] for s in words)

        def pairs(m, rawi):
            offered = [m.choices(rawi, "55:56-55:74")[f"farsh:{s}"] for s in words]
            return [read(m, rawi, {f"farsh:{s}": w for s, w in zip(words, pair)}) for pair in itertools.product(*offered)]
        m = mushaf()
        for rawi, default in (("duri_kisai", (True, False)), ("abul_harith", (False, True))):
            self.assertEqual(read(m, rawi, {}), default, rawi)
            self.assertCountEqual(pairs(m, rawi), [None, None, (True, False), (False, True)], rawi)
        with planted({"relations/implications.yaml": lambda rows: [r for r in rows if r["id"] != "kisai_yatmith"]}) as p:
            self.assertCountEqual(pairs(p, "duri_kisai"), [(a, b) for a in (True, False) for b in (True, False)])

    def test_hafs_four_sakt_places_are_farsh(self):
        """Ḥafṣ's four sakt places are farsh (2026-12-05; wafi 310, budur 190): farsh rows for the other nineteen, no uṣūl
        rule. عوجا 18:1:11, مرقدنا 36:52:6, من راق 75:27:2, بل ران 83:14:2."""
        for slot in ("18:1:11", "36:52:6", "75:27:2", "83:14:2"):
            for r in RUWAT:
                w = word(r, slot, stop=False)
                self.assertEqual([x.cat for x in w.rules if "sakt" in x.cat], [], (slot, r))
                self.assertEqual([f["base"] for f in w.farsh], [r == "hafs"], (slot, r))

    def test_no_basmalah_wujuh_between_suras(self):
        """The basmalah between sūrahs: no wujūh for now (2026-12-05)."""
        for r in RUWAT:
            self.assertEqual([k for k in mushaf().choices(r, "1:7-2:1") if "basmal" in k], [], r)

    def test_hafiza_allah_raf(self):
        """4:34 حفظ الله: Yaʿqūb and Khalaf al-ʿĀshir read rafʿ (2026-12-05; budur 79): the Name's last vowel a ḍammah."""
        for r in ("ruways", "rawh", "ishaq", "idris"):
            t = word(r, "4:34:21").text
            self.assertEqual([c for c in t if c in (DAMMA, FATHA, KASRA)][-1], DAMMA, r)

    def test_rasm_open_slots_as_the_rawis_print(self):
        """The rasm's open slots take the rāwī's own print's spelling (2026-12-05): سراط for Qunbul and Ruways a ṣād with a
        small sīn; Ibn Dhakwān's عاقدتم 5:89 a dagger alif; Qunbul's ولأدراكم 10:16 the alif with the round zero (U+0652,
        the rasm's marks); حيي 8:42 the small yāʾ."""
        for r, slot, letter, marks in (("qunbul", "1:6:2", "\u0635", SMALL_SIN), ("ruways", "16:121:6", "\u0635", SMALL_SIN),
                                       ("ibn_dhakwan", "5:89:10", "\u0639", "\u0670"), ("qunbul", "10:16:8", "\u0627", SUKUN),
                                       ("qalun", "8:42:29", TATWEEL, "\u06e7")):
            t = word(r, slot).text
            self.assertTrue(marked(t, letter, marks), (r, slot, t))


@spine
class LaterRulings(unittest.TestCase):
    def test_tattabian_ibn_dhakwan(self):
        """10:89:7, Ibn Dhakwān (ruled 2026-12-07; wafi 288): with the light nūn the alif is madd aṣlī, qaṣr, no madd sign;
        with the shaddah (the others) madd lāzim, ṭūl."""
        h = hafs("10:89:7")
        self.assertEqual(word("ibn_dhakwan", "10:89:7").text, h.replace(MADDAH, "").replace("\u0646" + SHADDA, "\u0646"))
        self.assertIn(MADDAH, word("hisham", "10:89:7").text)

    def test_idkhal_in_aajami(self):
        """The idkhāl of Qālūn and Abū ʿAmr in أأعجمي 41:44 (2026-12-07; wafi 89, budur 284): their KFGQPC words."""
        from tests.shared import kfgqpc_word, same_as_kfgqpc
        for r in ("qalun", "duri_abuamr", "susi"):
            t = word(r, "41:44:9").text
            self.assertTrue(same_as_kfgqpc(t, r, "41:44:9"), (r, t, kfgqpc_word(r, "41:44:9")))

    test_idkhal_in_aajami = sources(test_idkhal_in_aajami)

    def test_rasm_letter_after_alif_off_by_default(self):
        """The rasm letter of a medial hamzah after an alif is an option, off by default (ruled 2026-12-08; muradi 206,
        208, 225): 4:23:37 for Khalaf ʿan Ḥamzah has the tas-hīl alone, where a final hamzah's rasm letter (5:29:12) is
        offered. That the option adds it: engine/tests/stops.rs."""
        def forms(slot):
            return options("khalaf_an_hamzah", slot, "waqf", stop=True)
        self.assertEqual(forms("4:23:37"), ["tashil_madd", "tashil_qasr"])
        self.assertIn("rasm_madd", forms("5:29:12"))

    def test_qalun_silah_of_the_mim_is_one_choice(self):
        """Qālūn's ṣilah of the mīm is one choice (ruled 2026-12-09; wafi 51): `silah_mim` alone is offered, the ṣilah
        before a hamzah follows it; his default sukūn; Warsh keeps the two keys."""
        self.assertIn("silah_mim", mushaf().choices("qalun", "2:6"))
        self.assertNotIn("silah_mim_hamza", mushaf().choices("qalun", "2:6"))
        self.assertLessEqual({"silah_mim", "silah_mim_hamza"}, set(mushaf().choices("warsh", "2:6")))
        for v in ("sukun", "silah"):
            w = word("qalun", "2:6:6", choice={"silah_mim": v})
            self.assertEqual(rule(w, "silah_mim_hamza").chosen, v)
        self.assertEqual(rule(word("qalun", "2:6:6"), "silah_mim_hamza").chosen, "sukun")

    def test_badal_with_waw_or_ya(self):
        """Badal after a hamzah with a wāw or a yāʾ (ruled 2026-12-09, done 2026-12-11; wafi 75-76): Warsh's 20:48:3 has
        the badal with his three wujūh; a hamzah kept after a sākin ṣaḥīḥ in its word gives no site (7:18:4, 37:24:3)."""
        self.assertEqual(set(rule(word("warsh", "20:48:3"), "badal").wujuh), {"qasr", "tawassut", "tul"})
        for slot in ("7:18:4", "37:24:3"):
            self.assertEqual([x.cat for x in word("warsh", slot).rules if x.cat == "badal"], [], slot)

    def test_abu_jafar_nabi_as_hafs(self):
        """Five places of 18-114 against the prints, 1 (the maintainer, 2026-12-12; 2026-12-13; idah 115, wafi 204, his print p307,
        p308, p338, p450): Abū Jaʿfar reads نبي as Ḥafṣ, not with Nāfiʿ's hamz."""
        for slot in ("19:41:8", "19:51:10", "19:30:8", "19:49:14", "19:53:7", "19:54:11", "19:56:8", "22:52:8",
                     "25:31:4", "37:112:3", "43:6:4", "43:7:4"):
            for r in ("ibn_wardan", "ibn_jammaz"):
                self.assertEqual(word(r, slot).text, word("hafs", slot).text, (slot, r))

    def test_turjaun_first_letter_ties(self):
        """43:85:13 (2026-12-12; idah 359 fn 4; wafi 358; prints p495): Khalaf tied to Ruways and Abū Jaʿfar to Rawḥ in the
        verb's first letter; al-Budūr 291 has the two letters the other way round, so the two differ."""
        first = {r: word(r, "43:85:13").text[0] for r in ("ishaq", "idris", "ruways", "rawh", "ibn_wardan", "ibn_jammaz")}
        self.assertNotEqual(first["ruways"], first["rawh"])
        self.assertEqual((first["ishaq"], first["idris"]), (first["ruways"], first["ruways"]))
        self.assertEqual((first["ibn_wardan"], first["ibn_jammaz"]), (first["rawh"], first["rawh"]))

    def test_li_yahaba_on_the_alif(self):
        """19:19:6 (2026-12-12; wafi 317, idah 306; prints p306): the yāʾ reading typed on Ḥafṣ's alif with a small yāʾ
        above it, no round zero on the alif."""
        t = word("warsh", "19:19:6").text
        self.assertEqual((marked(t, "\u0627", "\u06e7"), marked(t, "\u0627", SUKUN)), (True, False), t)

    def test_allai_one_spelling(self):
        """The tas-hīl of the word at 33:4:12, 58:2:12, 65:4:1, 65:4:12 (2026-12-12; wafi 342; Warsh's print p418, p542,
        p558) has one spelling, 33:4:12's."""
        base = set(mushaf().farsh_texts("warsh", "33:4:12"))
        self.assertEqual(len(base), 1)
        self.assertEqual(set(mushaf().farsh_texts("warsh", "58:2:12")), base)
        for slot in ("65:4:1", "65:4:12"):
            self.assertEqual(set(mushaf().farsh_texts("warsh", slot)), {hafs(slot)[:2] + t for t in base}, slot)

    def test_ya_hasrata_ya_on_the_rasm(self):
        """39:56:4 (2026-12-10; idah 353; the print of Abū Jaʿfar p464): the added yāʾ is the word's last letter, on the rasm
        after the small alif, with its fatḥah for both, or its sukūn and the madd sign for Ibn Wardān; no small high yāʾ."""
        fath, sukun = "\u0670\u064a\u064e", "\u0670\u0653\u064a\u06e1"
        for r, ends in (("ibn_wardan", [fath, sukun]), ("ibn_jammaz", [fath])):
            texts = list(mushaf().farsh_texts(r, "39:56:4"))
            self.assertEqual(len(texts), len(ends), r)
            for t, end in zip(texts, ends):
                self.assertTrue(t.endswith(end) and "\u06e7" not in t, (r, t))

    def test_lanunjiyannahu_bare_nun(self):
        """29:32:10 (2026-12-12; wafi 304, idah 248; the prints p400): the nūn before the light jīm written bare, as the
        prints of Ḥamzah, al-Kisāʾī and Yaʿqūb have it."""
        from mushaf_model.text import clusters
        for r in ("khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ruways", "rawh"):
            cs = clusters(word(r, "29:32:10").text)
            j = next(i for i, c in enumerate(cs) if c[0] == "\u062c")
            self.assertEqual((cs[j - 1], SHADDA in cs[j]), ("\u0646", False), r)

    def test_nafi_hamzah_typed_on_the_join(self):
        """Typing only (2026-12-13; Warsh's print p308, p60): Nāfiʿ's hamzah between the yāʾ and a following letter is
        typed on the join (tatweel), not as a standalone letter."""
        for slot in ("19:41:8", "19:51:10", "19:54:11", "19:56:8", "3:80:6", "4:163:8", "19:30:8", "3:81:5"):
            for r in ("qalun", "warsh"):
                t = word(r, slot).text
                self.assertEqual((HAMZAH in t, TATWEEL in t), (False, True), (slot, r, t))

    def test_idgham_saghir_two_defaults(self):
        """Idghām ṣaghīr across two words: two defaults (the maintainer, 2026-12-12). Qālūn at 7:176:20 and 11:42:14 idghām first,
        then iẓhār (wafi 137; budur 127, 156). 69:28-29 both wujūh, the default as KFGQPC prints for the eight (sakt:
        Ḥafṣ, Shuʿbah, al-Bazzī, Qunbul; idghām: Qālūn, al-Dūrī, al-Sūsī), sakt first for the others that keep the
        hāʾ in waṣl (the sakt is the iẓhār: wafi 135), and for Warsh (2026-12-26: wafi 110; budur 327)."""
        for slot in ("7:176:20", "11:42:14"):
            self.assertEqual(options("qalun", ayah(slot), f"idgham_saghir@{slot}", stop=False), ["idgham", "izhar"], slot)
        idgham = {"qalun", "duri_abuamr", "susi"}
        dropped = {"khalaf_an_hamzah", "khallad", "ruways", "rawh"}   # no hāʾ in waṣl: farsh 69:28:4 (wafi 372)
        for r in RUWAT:
            if r in dropped:
                continue
            want = ["idgham", "izhar"] if r in idgham else ["izhar", "idgham"]
            self.assertEqual(options(r, "69:28-29", "idgham_saghir@69:28:4"), want, r)

    def test_warsh_maliyah_with_kitabiyah(self):
        """Warsh: the iẓhār of 69:28 with no naql at 69:19-20, its idghām with the naql (2026-12-26; wafi 110; budur 327). The planted
        twin: without the row nothing is refused."""
        def refused(m) -> set:
            return {(naql, way) for naql in ("none", "naql") for way in ("izhar", "idgham") if m.ask(
                "refused_by", rawi="warsh", choice={"naql_word@69:20:1": naql, "idgham_saghir@69:28:4": way})}
        self.assertEqual(refused(mushaf()), {("none", "idgham"), ("naql", "izhar")})
        with self.assertRaises(ValueError):
            mushaf().read("warsh", "69:19-29", {"naql_word@69:20:1": "naql"})
        with planted({"relations/implications.yaml": lambda rows: [r for r in rows if r["id"] != "warsh_maliyah"]}) as p:
            self.assertEqual(refused(p), set())


@needs.sources
class OutsideTheTariq(unittest.TestCase):
    """The ways the pages put outside the ṭarīq of the Shāṭibiyyah are not offered (the maintainer, 2026-12-27): ten rāwī-and-place
    pairs, eleven ways taken off. raʾā before a sākin is one pair for each rāwī, at the six places of wafi 261, joined."""
    RAA = ("6:77:2", "6:78:2", "16:85:2", "16:86:2", "18:53:1", "33:22:2")
    ONE = {("hisham", "20:75:2"): ("silah_ha_listed", "silah"),              # not qaṣr: wafi 70, budur 205
           ("hisham", "39:7:13"): ("silah_ha_listed", "none"),               # not sukūn: budur 274
           ("hisham", "7:195:24"): ("ya_zaida_listed", "kept_both"),         # not dropped: wafi 195, budur 127
           ("hisham", "12:23:11"): ("farsh", "هِئۡتَ"),                        # not the ḍamm of the tāʾ: budur 161
           ("ibn_dhakwan", "6:90:6"): ("farsh", "ٱقۡتَدِهِۦۗ"),                  # not without ishbāʿ: wafi 262, budur 106
           ("ibn_dhakwan", "30:19:14"): ("farsh", "تَخۡرُجُونَ"),               # not ḍamm then fatḥ: budur 248
           ("bazzi", "28:78:6"): ("ya_idafa_fath", "sukun"),                 # wafi 187, budur 243
           ("qunbul", "28:78:6"): ("ya_idafa_fath", "opened"),
           **{("shuba", s): ("imala_raa_sakin", "imala_rah") for s in RAA},  # not the hamzah: wafi 261, budur 107, 182
           **{("susi", s): ("imala_raa_sakin", "fath") for s in RAA}}        # neither letter

    def faults(self, m) -> set:
        """The pairs with another way than the one, or with a choice of it."""
        out = set()
        for (r, s), (cat, want) in self.ONE.items():
            w = m.read(r, s, stop=False)[0]
            got = w.text if cat == "farsh" else rule(w, cat).chosen
            offered = [k for k, v in m.choices(r, ayah(s), stop=False).items()
                       if k in (cat, f"{cat}@{s}", f"farsh:{s}") and len(v) > 1]
            if bare(got) != bare(want) or offered:
                out.add((r, s))
        return out

    def test_one_way_each(self):
        self.assertEqual(self.faults(mushaf()), set())

    def test_a_way_put_back_is_seen(self):
        """The broken inputs: the second way back in its row, for each statement and each farsh place."""
        def back(value_of, *places):
            def edit(rows):
                for r in rows:
                    if r["id"] in places or set(places) & set((r.get("where") or {}).get("place") or ()):
                        for k, v in value_of.items():
                            if k in r["values"]:
                                r["values"][k] = r["values"][k] + v
            return edit

        def second(place, rawi, other):
            """The rāwī put beside another in his group too, a khulf."""
            def edit(rows):
                for g in rows[place]["groups"]:
                    if other in g["readers"]:
                        g["readers"].append(rawi)
                    if rawi in g["readers"]:
                        g.setdefault("khulf", []).append(rawi)
            return edit
        with planted({"statements/silah_ha.yaml": back({"hisham": ["sukun"]}, "39:7:13", "20:75:2"),
                      "statements/ya_zaida.yaml": back({"hisham": ["dropped"]}, "7:195:24"),
                      "statements/ya_idafa.yaml": back({"bazzi": ["opened"], "qunbul": ["sukun"]}, "28:78:6"),
                      "statements/imala.yaml": back({"shuba": ["imala_both"], "susi": ["imala_rah"]}, "imala_raa_sakin"),
                      "farsh_text/006.yaml": second("6:90:6", "ibn_dhakwan", "hisham"),
                      "farsh_text/012.yaml": second("12:23:11", "hisham", "bazzi"),
                      "farsh_text/030.yaml": second("30:19:14", "ibn_dhakwan", "hisham")}) as m:
            self.assertEqual(self.faults(m), set(self.ONE))


@needs.sources
class DuriArina(unittest.TestCase):

    def test_ikhtilas_alone(self):
        self.assertEqual(faults(Mushaf(), "duri_abuamr"), [])

    def test_another_reading_is_caught(self):
        self.assertEqual(faults(Mushaf(), "susi"), list(PLACES))   # al-Sūsī: sukūn (wafi 211)


@needs.sources
class Rulings20261227(unittest.TestCase):
    def test_ibn_wardan_yakhruju_fathah_first(self):
        """Ibn Wardān at 7:58: the fatḥah of the yāʾ first, the ḍammah after it (idah 259 n. 4; his print, p. 158; budur 118 has the
        other order). The planted twin: without `first` the ḍammah is his default."""
        def first(m) -> list:
            keys = list(m.choices("ibn_wardan", "7:58")["farsh:7:58:10"])
            self.assertEqual(len(keys), 2)
            return [keys[0] == hafs("7:58:10"), next(w for w in m.read("ibn_wardan", "7:58") if w.slot == "7:58:10").text == keys[0]]
        self.assertEqual(first(mushaf()), [True, True])

        def without(t):
            for g in t["7:58:10"]["groups"]:
                g.pop("first", None)
        with planted({"farsh_text/007.yaml": without}) as m:
            self.assertEqual(first(m), [False, True])

    def test_warsh_does_not_stop_with_the_ibdal_of_araayta(self):
        """The planted twin of engine/tests/madd_letters.rs: without `joined_only` the ibdāl is offered at the stop and read there."""
        slot, key = "25:43:1", "farsh:25:43:1"
        ibdal = list(mushaf().choices("warsh", slot, False)[key])[1]

        def at_stop(m) -> list:
            texts = [m.read("warsh", slot, c, True)[0].text for c in ({}, {key: ibdal})]
            return [key in m.choices("warsh", slot, True), texts[0] != texts[1]]
        self.assertEqual(at_stop(mushaf()), [False, False])
        with planted({"statements/waqf_rasm.yaml": lambda t: t.update(joined_only=[])}) as m:
            self.assertEqual(at_stop(m), [True, True])


if __name__ == "__main__":
    unittest.main()
