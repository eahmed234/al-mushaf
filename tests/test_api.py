"""The model's reading API (mushaf_model/api.py): readings, choices, marks, the first half; against KFGQPC."""
import unittest

from mushaf_core.spine import words
from mushaf_model import api

from .needs import sources


class Reading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_hafs_reads_his_own_text(self):
        ws = self.m.read("hafs", "1")
        self.assertEqual([w.text for w in ws], [words()[w.slot] for w in ws])
        self.assertTrue(ws[-1].stop)

    def test_khallad_sakt_al_waqf(self):
        """wafi 106, budur 25: Khallād stopping on an al- word (ٱلۡأَسۡبَابُ 2:166): naql or sakt with sakt on al- in waṣl,
        naql only without it; the plain taḥqīq is refused, by `read` and `switches`. With no sakt and no stop form
        chosen, the stop takes naql by itself (ruled 2026-12-05). Not on شيء (no al-)."""
        default = self.m.read("khallad", "2:166", stop=True)[-1]
        naql = self.m.read("khallad", "2:166", {"sakt_al": "none", "waqf": "naql"}, stop=True)[-1]
        self.assertEqual(naql.waqf, "naql")
        self.assertNotEqual(naql.text, default.text)
        self.m.read("khallad", "2:166", {"sakt_al": "sakt", "waqf": "tahqiq"}, stop=True)
        with self.assertRaisesRegex(ValueError, "taḥrīr"):
            self.m.read("khallad", "2:166", {"sakt_al": "none", "waqf": "tahqiq"}, stop=True)
        with self.assertRaisesRegex(ValueError, "taḥrīr"):
            self.m.switches("khallad", "2:166", stop=True)({"sakt_al": "none", "waqf": "tahqiq"})
        auto = self.m.read("khallad", "2:166", {"sakt_al": "none"}, stop=True)[-1]
        self.assertEqual((auto.waqf, auto.text), ("naql", naql.text))
        self.assertEqual(self.m.switches("khallad", "2:166", stop=True)({"sakt_al": "none"}), {naql.slot: naql.text})

    def test_refs(self):
        self.assertEqual(api.parse_ref("1:1-2:20"), ((1, 1), (2, 20)))
        self.assertEqual(len(api.span("hafs", "2:1-5")), 36)
        self.assertEqual(len(api.span("hafs", "1")), 29)

    def test_spine_projection(self):
        """Ibn Kathīr reads the added من at 9:100 (budur 139); Ḥafṣ doesn't."""
        self.assertIn("9:100:17a", api.span("bazzi", "9:100"))
        self.assertNotIn("9:100:17a", api.span("hafs", "9:100"))

    def test_naql_across_words_reaches_warsh(self):
        w = next(w for w in self.m.read("warsh", "2:10") if w.slot == "2:10:9")
        self.assertEqual([r.chosen for r in w.rules if r.cat == "naql_word"], ["naql"])
        from .shared import kfgqpc_word, same_as_kfgqpc
        self.assertTrue(same_as_kfgqpc(w.text, "warsh", "2:10:9"), (w.text, kfgqpc_word("warsh", "2:10:9")))

    def test_choices_and_taḥrīr(self):
        ch = self.m.choices("warsh", "2:1-20")
        self.assertEqual(list(ch["badal"]), ["qasr", "tawassut", "tul"])
        with self.assertRaisesRegex(ValueError, "taḥrīr"):  # taḥrīr removes combinations
            self.m.read("warsh", "2:1-20", choice={"badal": "tul", "madd_arid": "qasr"})

    def test_a_choice_he_doesnt_have_is_refused(self):
        with self.assertRaises(ValueError):
            self.m.read("hafs", "2:1-5", choice={"ibdal_sakin": "ibdal"})

    def test_farsh_word_takes_its_written_text(self):
        """data/farsh_text: Qālūn's مالك is the written ملك, and the uṣūl run on it."""
        w = next(w for w in self.m.read("qalun", "1:4") if w.slot == "1:4:1")
        self.assertEqual((w.text, w.source), ("مَلِكِ", "farsh_text"))
        self.assertTrue(any(not o["base"] for o in w.farsh))

    def test_rule_at_gives_the_letters_it_changed(self):
        """Rule.at (render slice, 2026-12-01): the letters a rule changed, for marks on a page. Warsh's
        naql in ٱلۡأٓخِرِ changes the lām and the alif; al-Sūsī's idghām kabīr marks both words."""
        from mushaf_core.text import clusters
        w = next(w for w in self.m.read("warsh", "2:8", marks=True) if w.slot == "2:8:8")
        naql = next(r for r in w.rules if r.cat == "naql")
        self.assertEqual(naql.at, [{"slot": "2:8:8", "clusters": [1, 2]}])
        self.assertEqual(clusters(w.text)[1][0], "ل")
        w = next(w for w in self.m.read("susi", "2:120", marks=True) if w.slot == "2:120:13")
        idg = next(r for r in w.rules if r.cat == "idgham_kabir")
        self.assertEqual([a["slot"] for a in idg.at], ["2:120:13", "2:120:14"])

    def test_rule_at_is_empty_where_no_letter_changed(self):
        """A feature-only rule, a rule read as Ḥafṣ, and a rule that only blocks another (the ṣilah
        before أَمۡ stops its naql) mark no letter of their own word's neighbour."""
        ws = {w.slot: w for w in self.m.read("warsh", "2:6", marks=True)}
        rules = {(w.slot, r.cat): r for w in ws.values() for r in w.rules}
        self.assertEqual(rules["2:6:4", "muttasil"].at, [])
        self.assertEqual(rules["2:6:9", "silah_mim"].at, [])
        self.assertEqual([a["slot"] for a in rules["2:6:6", "silah_mim_hamza"].at], ["2:6:6"])
        w = next(w for w in self.m.read("warsh", "2:8") if w.slot == "2:8:8")  # off by default
        self.assertEqual(next(r for r in w.rules if r.cat == "naql").at, [])

    @unittest.expectedFailure   # warsh 2:6:7: want a naql_word record with no letter marked (reported, not applied); the model gives the word no naql_word record
    def test_a_naql_word_that_is_not_applied_is_reported(self):
        """The ṣilah before أَمۡ stops Warsh's naql across the words: the old engine reported the rule on 2:6:7 with `at`
        empty (build/render_slice.md)."""
        ws = {w.slot: w for w in self.m.read("warsh", "2:6", marks=True)}
        rules = {(w.slot, r.cat): r for w in ws.values() for r in w.rules}
        self.assertEqual(rules["2:6:7", "naql_word"].at, [])

    def test_farsh_feature_has_text_and_a_letter(self):
        """Khalaf's ishmām of the ṣād at 1:7:1 (wafi 50): the letters, his uṣūl run on them, and the feature as a
        rule on the ṣād, the shape Rule.at gives uṣūl marks (ruled 2026-12-01: text plus a feature)."""
        w = next(w for w in self.m.read("khalaf_an_hamzah", "1:7") if w.slot == "1:7:1")
        self.assertEqual((w.text, w.source), ("صِرَٰطَ", "farsh_text"))
        f = next(r for r in w.rules if r.cat == api.FARSH_FEATURE)
        self.assertEqual((f.chosen, f.text_visible, f.at), ("ishmam", False, [{"slot": "1:7:1", "clusters": [0]}]))
        self.assertEqual((f.feature["of"], f.feature["into"]), ("ص", "ز"))

    def test_farsh_feature_letter_follows_the_usul(self):
        """The feature's letter is given in the word as read: a ṣilah the uṣūl add before it doesn't move it, and
        Khallād's khulf at 1:6:2 is two choices with the same letters, told apart by the feature."""
        ch = self.m.choices("khallad", "1:6")["farsh:1:6:2"]
        self.assertEqual(len(ch), 2)
        plain, ish = list(ch)
        self.assertEqual(plain.split(" +")[0], ish.split(" +")[0])
        w = next(w for w in self.m.read("khallad", "1:6", choice={"farsh:1:6:2": ish}) if w.slot == "1:6:2")
        self.assertEqual(next(r for r in w.rules if r.cat == api.FARSH_FEATURE).at[0]["clusters"], [2])
        w = next(w for w in self.m.read("khallad", "1:6") if w.slot == "1:6:2")
        self.assertFalse(any(r.cat == api.FARSH_FEATURE for r in w.rules))
        self.assertEqual(api.map_cluster(["قِ", "ي", "لَ"], ["قِ", "ي", "لَ"], 0), 0)
        self.assertEqual(api.map_cluster(["يَ", "أۡ", "مُ", "رُ", "كُ", "مۡ"], ["يَ", "ا", "مُ", "رُ", "كُ", "مُ", "ۥ"], 3), 3)
        self.assertEqual(api.map_cluster(["أَ", "رِ", "نِ"], ["ءَ", "ا", "رِ", "نِ"], 1), 2)

    def test_wanted_is_returned(self):
        """A group whose text still lacks part of the reading (the idghām's shaddah on the next word) says so."""
        w = next(w for w in self.m.read("susi", "4:81") if w.slot == "4:81:7")
        self.assertEqual(w.text, "\u0628\u064e\u064a\u0651\u064e\u062a")  # بَيَّت (KFGQPC al-Dūrī, al-Sūsī)
        self.assertIn("4:81:8", w.wanted)


@sources
class AgainstKFGQPC(unittest.TestCase):
    def test_al_fatihah_and_al_baqarah(self):
        """Every difference from KFGQPC is explained (data/kfgqpc_explained.yaml): none open (it was a ratio, > 0.97)."""
        from checks.api import explained

        from .shared import kfgqpc_check as check  # checks.api.check, once per run for a default Mushaf while nothing is patched
        m = api.Mushaf()
        ex = explained()
        for rawi in ("warsh", "qalun", "susi"):
            for s in (1, 2):
                r = check(rawi, s, m)
                self.assertEqual(r.get("unaligned", 0), 0)
                self.assertGreater(r.get("agree", 0), 0)
                self.assertEqual([x for x in r["rows"] if (x[0], x[1]) not in ex], [], (rawi, s))

    def test_planted_vowel_error_is_caught(self):
        """KFGQPC's Ḥafṣ with one final vowel changed (وَٱلۡأَرۡحَامَ → وَٱلۡأَرۡحَامِ, 4:1:23): the
        letter-only key let it pass; the vowel-aware one reports it."""
        from unittest import mock

        from checks import api as checks_api
        from .shared import kfgqpc_check
        m = api.Mushaf()
        base = kfgqpc_check("hafs", 4, m)  # checks.api.check, once per run while nothing is patched (the planted run below patches)
        real = checks_api.kwords("hafs")

        def planted(rawi):
            kw = {s: list(ws) for s, ws in real.items()}
            i = next(i for i, w in enumerate(kw[4]) if w.startswith("وَٱلۡأَرۡحَام"))
            self.assertTrue(kw[4][i].rstrip("ۚۖۗۘۙۛۜ").endswith("َ"))
            kw[4][i] = kw[4][i].replace("َ", "ِ") if kw[4][i].count("َ") == 1 else kw[4][i][::-1].replace("َ", "ِ", 1)[::-1]
            return kw

        with mock.patch.object(checks_api, "kwords", planted):
            r = checks_api.check("hafs", 4, m)
        self.assertEqual(r["differ"], base.get("differ", 0) + 1)
        self.assertEqual(r["agree"], base["agree"] - 1)
        self.assertTrue(any(row[1] == "4:1:23" for row in r["rows"]))


if __name__ == "__main__":
    unittest.main()


@sources
class PublicFirstHalf(unittest.TestCase):
    """render.pack and render.page use `prepare`, `farsh_texts` and `stop_word`, not the engine's private methods."""

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_prepare_is_reads_first_half(self):
        p = self.m.prepare("warsh", "2:8-9")
        self.assertEqual(p.slots[0], "2:8:1")
        self.assertIn("badal", p.avail)
        with self.assertRaises(ValueError):                    # a farsh choice the slot doesn't have is still refused
            self.m.prepare("warsh", "2:9", choice={"farsh:2:9:6": "no such text"})

    def test_farsh_texts_and_stop_word(self):
        self.assertEqual(len(self.m.farsh_texts("warsh", "2:9:6")), 1)   # no khulf there
        from .shared import same_as_kfgqpc
        self.assertTrue(same_as_kfgqpc(next(iter(self.m.farsh_texts("warsh", "2:9:6"))), "warsh", "2:9:6"))  # KFGQPC's Warsh
        self.assertIsNone(self.m.stop_word("warsh", "2:9"))              # Warsh has no waqf form to choose
        self.assertTrue(self.m.stop_word("hisham", "2:9"))               # Hishām's is a word he may change at the stop
