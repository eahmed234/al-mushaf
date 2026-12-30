"""The engine's interface (mushaf_model/api.py): reading, choices, marks and spans, what it leaves out, and the helpers it
takes from mushaf_core."""
import re
import unittest
from functools import lru_cache
from unittest import mock

from mushaf_core import ruwat, spine as OS, text as OT
from mushaf_core.farsh_features import group_key
from mushaf_core.spine import _projection, wid, words as spine, words as spine_words
from mushaf_model import api, sources, text as T
from mushaf_model.api import span

from .needs import sources as built
from .shared import mushaf, planted, rule, values, word, words


def _ayah(slot):
    return slot.rpartition(":")[0]


@lru_cache(maxsize=1)
def _khulf() -> dict:
    """rāwī → his first farsh word with more than one text (a `farsh:` key)."""
    out = {}
    for s in sources.farsh_texts():
        for r in sources.RUWAT:
            if r not in out and len(mushaf().farsh_texts(r, s)) > 1:
                out[r] = s
    return out


class Reading(unittest.TestCase):
    """Readings, choices and marks, asked of the engine."""
    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_hafs_reads_his_own_text(self):
        ws = self.m.read("hafs", "1")
        self.assertEqual([w.text for w in ws], [spine_words()[w.slot] for w in ws])
        self.assertTrue(ws[-1].stop)

    def test_khallad_sakt_al_waqf(self):
        """wafi 106, budur 25: Khallād stopping on an al- word (ٱلۡأَسۡبَابُ 2:166): naql or sakt with sakt on al- in waṣl,
        naql only without it; the plain taḥqīq is refused, by `read` and `switches`. With no sakt and no stop form
        chosen, the stop takes naql by itself (ruled 2026-12-05). Not on شيء (no al-)."""
        default = self.m.read("khallad", "2:166", stop=True)[-1]
        naql = self.m.read("khallad", "2:166", {"sakt_al": "none", "waqf": "naql"}, stop=True)[-1]
        self.assertEqual((naql.waqf, default.waqf, default.text), ("naql", "naql", naql.text))   # no sakt first: 2026-12-26
        sakt = self.m.read("khallad", "2:166", {"sakt_al": "sakt", "waqf": "tahqiq"}, stop=True)[-1]
        self.assertNotEqual(naql.text, sakt.text)
        with self.assertRaisesRegex(ValueError, "taḥrīr"):
            self.m.read("khallad", "2:166", {"sakt_al": "none", "waqf": "tahqiq"}, stop=True)
        with self.assertRaisesRegex(ValueError, "taḥrīr"):
            self.m.switches("khallad", "2:166", stop=True)({"sakt_al": "none", "waqf": "tahqiq"})
        auto = self.m.read("khallad", "2:166", {"sakt_al": "none"}, stop=True)[-1]
        self.assertEqual((auto.waqf, auto.text), ("naql", naql.text))
        self.assertEqual(self.m.switches("khallad", "2:166", stop=True)({"sakt_al": "sakt"}), {sakt.slot: sakt.text})

    def test_refs(self):
        both = api.span("hafs", "1:1-2:20")
        self.assertEqual((both[0], both[-1].rpartition(":")[0]), ("1:1:1", "2:20"))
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
        """Rule.at: the letters a rule changed, for marks on a page. Warsh's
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
        """The ṣilah before أَمۡ stops Warsh's naql across the words: the rule wanted on 2:6:7 marks no
        letter."""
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
        ish, plain = list(ch)   # (the ishmām first: wafi 50-51)
        self.assertEqual(plain.split(" +")[0], ish.split(" +")[0])
        w = next(w for w in self.m.read("khallad", "1:6") if w.slot == "1:6:2")
        self.assertEqual(next(r for r in w.rules if r.cat == api.FARSH_FEATURE).at[0]["clusters"], [2])
        w = next(w for w in self.m.read("khallad", "1:6", choice={"farsh:1:6:2": plain}) if w.slot == "1:6:2")
        self.assertFalse(any(r.cat == api.FARSH_FEATURE for r in w.rules))

    def test_wanted_is_returned(self):
        """A group whose text still lacks part of the reading (Shuʿbah's kasrah on the tanwīn before 18:96:1) says so."""
        w = next(w for w in self.m.read("shuba", "18:96") if w.slot == "18:96:1")
        self.assertIn("wafi 315", w.wanted)

    def test_a_merged_ta_loses_its_vowel(self):
        w = next(w for w in self.m.read("susi", "4:81") if w.slot == "4:81:7")
        self.assertEqual(w.text, "\u0628\u064e\u064a\u0651\u064e\u062a")  # بَيَّت (KFGQPC al-Dūrī, al-Sūsī)
        self.assertIsNone(w.wanted)   # (the shaddah on 4:81:8 is written there)


@built
class AgainstKFGQPC(unittest.TestCase):
    """The default reading of al-Fātiḥah and al-Baqarah against KFGQPC's prints."""

    def test_al_fatihah_and_al_baqarah(self):
        """Every difference from KFGQPC is explained (data/kfgqpc_explained.yaml): none open."""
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
        letter-only key lets it pass; the vowel-aware one reports it."""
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


@built
class PublicFirstHalf(unittest.TestCase):
    """What a page is made from: the slots, the choices, `farsh_texts` and `stop_word`."""

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_a_passage_and_its_choices(self):
        self.assertEqual(self.m.span("warsh", "2:8-9")[0], "2:8:1")
        self.assertIn("badal", self.m.choices("warsh", "2:8-9"))
        with self.assertRaises(ValueError):                    # a farsh choice the slot doesn't have is still refused
            self.m.read("warsh", "2:9", choice={"farsh:2:9:6": "no such text"})

    def test_farsh_texts_and_stop_word(self):
        self.assertEqual(len(self.m.farsh_texts("warsh", "2:9:6")), 1)   # no khulf there
        from .shared import same_as_kfgqpc
        self.assertTrue(same_as_kfgqpc(next(iter(self.m.farsh_texts("warsh", "2:9:6"))), "warsh", "2:9:6"))  # KFGQPC's Warsh
        self.assertIsNone(self.m.stop_word("warsh", "2:9"))              # Warsh has no waqf form to choose
        self.assertTrue(self.m.stop_word("hisham", "2:9"))               # Hishām's is a word he may change at the stop


@built
class PublicChoices(unittest.TestCase):
    """The stop forms, the word stopped on and the farsh texts."""

    def test_waqf_labels(self):
        """Khallād stopping on the last word of 2:14 is offered three forms, the tas-hīl first (the default)."""
        m = mushaf()
        self.assertEqual(list(m.choices("khallad", "2:14")["waqf"]), ["tashil", "ibdal_ya", "hadhf"])
        self.assertNotIn("waqf", m.choices("khallad", "2:14", stop=False))
        self.assertNotIn("waqf", m.choices("warsh", "2:9"))   # (Warsh's stop changes no hamzah)

    def test_stop_word(self):
        m = mushaf()
        want = spine()["2:14:16"]   # (the last word of 2:14: the default reading leaves its hamzah as Ḥafṣ writes it)
        self.assertEqual(m.stop_word("khallad", "2:14"), want)
        self.assertEqual(m.stop_word("khallad", "2:14", True), want)
        self.assertIsNone(m.stop_word("khallad", "2:14", False))   # read on, not stopped
        self.assertIsNone(m.stop_word("warsh", "2:9"))   # Warsh chooses no stop form

    def test_farsh_texts(self):
        """The farsh texts of a word are what `choices` offers there, in the same order."""
        m = mushaf()
        ch = {k: list(v) for k, v in m.choices("warsh", "39:38").items() if k.startswith("farsh:")}
        self.assertEqual(ch, {"farsh:39:38:10": list(m.farsh_texts("warsh", "39:38:10"))})
        self.assertEqual(len(ch["farsh:39:38:10"]), 2)


@built
class Hidden(unittest.TestCase):
    """A key with two values that no page shows is not offered, and a choice of it is ignored: a munfaṣil on the word
    stopped on, and one on the letter that two hamzahs across words left, where a muttaṣil is offered (`hidden` of
    keys.yaml)."""

    PLACES = (("93:5", None), ("7:34", "7:34:5"))   # (the āyah alone: a munfaṣil on its last word, read at the stop)

    def test_hidden(self):
        m = mushaf()
        for ref, _ in self.PLACES:
            self.assertNotIn("munfasil", m.choices("qalun", ref))
            self.assertNotIn("munfasil", {k for _, k in m.sites("qalun", ref)})
            m.read("qalun", ref, {"munfasil": "not a value"})
        # the munfaṣil of the hāʾ of tanbīh inside a word that two hamzahs also meet on is another letter's: offered
        self.assertIn(("25:17:12", "munfasil"), m.sites("qalun", "25:17"))
        self.assertIn("munfasil", m.choices("qalun", "25:17"))
        with self.assertRaises(ValueError):
            m.read("qalun", "25:17", {"munfasil": "not a value"})

    def test_unhidden(self):
        with planted({"statements/keys.yaml": lambda keys: keys["munfasil"].pop("hidden") and None}) as m:
            for ref, slot in self.PLACES:
                self.assertIn("munfasil", m.choices("qalun", ref))
                if slot:
                    self.assertIn((slot, "munfasil"), m.sites("qalun", ref))


@built
class SuraEnd(unittest.TestCase):
    """A sūrah's last word read on into the next sūrah is not joined to it (decisions.md, «no connection» between two sūrahs):
    20:135:11 keeps the imālah of the ruʾūs as at its end (the alif drops before the next sūrah's sākin only in waṣl, wafi
    155), and Warsh's ṣilah of 47:38:29, which only a hamzah calls (wafi 52), does not come; the ṣilah before a mutaḥarrik
    stays (al-Bazzī). Where the reader joins the two, they do."""

    def test_unjoined(self):
        for rawi in ("duri_abuamr", "susi", "warsh"):
            on, end = (word(rawi, "20:135:11", stop) for stop in (False, True))
            self.assertEqual(on.text, end.text, rawi)
            self.assertEqual([r.cat for r in on.rules], ["imala_ras_ay"], rawi)
        on, end = (word("warsh", "47:38:29", stop) for stop in (False, True))
        self.assertEqual(on.text, end.text)
        self.assertIsNone(rule(on, "silah_mim_hamza"))
        bazzi = word("bazzi", "47:38:29", False)
        self.assertEqual([r.cat for r in bazzi.rules], ["silah_mim"])
        self.assertNotEqual(bazzi.text, word("bazzi", "47:38:29", True).text)   # (the ṣilah stays)

    def test_joined(self):
        susi = words("susi", "20:135-21:1", False, bayn_suratayn="wasl")["20:135:11"]
        self.assertEqual([r.cat for r in susi.rules], ["imala_wasl_sakin"])
        warsh = words("warsh", "47:38-48:1", False, bayn_suratayn="wasl")["47:38:29"]
        self.assertIsNotNone(values(warsh, "silah_mim_hamza"))


@built
class Slots(unittest.TestCase):
    """The passage a rāwī reads: his slots (a word a farsh place adds for him, a word it drops). The places are found from the
    data. No Arabic is typed here."""

    def test_the_slots_of_a_reference(self):
        """The rāwī's words from one āyah to another: over the whole muṣḥaf, those of the shared base
        (mushaf_core.spine)."""
        for r in sources.RUWAT:
            self.assertEqual(span(r, "1:1-114:6"), list(_projection(r)), r)
        ends = {"1": ((1, 1), (1, 7)), "2": ((2, 1), (2, 286)), "114": ((114, 1), (114, 6)),
                "2:255": ((2, 255), (2, 255)), "2:1-20": ((2, 1), (2, 20)), "1:1-2:20": ((1, 1), (2, 20)),
                "9:100": ((9, 100), (9, 100)),
                "9:129": ((9, 129), (9, 129)), "3:0": ((3, 0), (3, 0)), "2:286-300": ((2, 286), (2, 286)),
                "113:5-114:3": ((113, 5), (114, 3))}
        for r in ("hafs", "bazzi", "warsh", "khallad"):
            for ref, (first, last) in ends.items():
                want = [s for s in _projection(r) if first <= wid(s.rstrip("abcdefgh"))[:2] <= last]
                self.assertEqual(span(r, ref), want, (r, ref))
        self.assertEqual((len(span("hafs", "2:1-5")), len(span("hafs", "1"))), (36, 29))

    def test_added_and_dropped_words(self):
        """Ibn Kathīr reads the added من at 9:100 (budur 139), Ḥafṣ does not; a word dropped for a rāwī is not in his
        passage. Without the rows of the data both are as Ḥafṣ's."""
        dropped = sources.slot_data()["empty"][0]
        r, slot = dropped["readers"][0], dropped["slot"]
        for stop in (None, True, False):
            self.assertIn("9:100:17a", words("bazzi", "9:100", stop))
            self.assertNotIn("9:100:17a", words("hafs", "9:100", stop))
            self.assertNotIn(slot, words(r, _ayah(slot), stop))
            self.assertIn(slot, words("hafs", _ayah(slot), stop))
        with planted({"spine/slots.yaml": lambda d: {"added": [], "empty": []}}) as m:
            self.assertEqual(m.span("bazzi", "9:100"), span("hafs", "9:100"))
            self.assertIn(slot, m.span(r, _ayah(slot)))


@built
class FarshTexts(unittest.TestCase):
    """The farsh text he reads at each farsh word: his khulf, the `farsh:` keys and their values in order."""

    def test_each_text_of_a_khulf(self):
        """Each rāwī's khulf is a choice, its first text the one read, and every other is read where it is chosen."""
        def read(r, slot, **choice):
            w = words(r, _ayah(slot), **choice)[slot]
            return w.text, [x.feature for x in w.rules if x.feature], w.wanted
        # (Ibn Jammāz has none: his two ways at 10:81:8 are those of hamzatayn_wasl, not two farsh texts)
        self.assertEqual(set(sources.RUWAT) - set(_khulf()), {"ibn_jammaz"})
        for r, slot in _khulf().items():
            key = f"farsh:{slot}"
            texts = list(mushaf().choices(r, _ayah(slot))[key])
            self.assertEqual(texts, list(mushaf().farsh_texts(r, slot)))
            got = [read(r, slot, **{key: v}) for v in texts]
            self.assertEqual(got[0], read(r, slot), (r, slot))
            self.assertTrue(all(x != got[0] for x in got[1:]), (r, slot))

    def test_the_order_of_the_texts_is_the_files(self):
        """The place's groups in the other order: another default."""
        r, slot = "qalun", _khulf()["qalun"]

        def turned(doc):
            doc[slot]["groups"].reverse()
            for g in doc[slot]["groups"]:
                g.pop("first", None)
        with planted({f"farsh_text/{int(slot.split(':')[0]):03}.yaml": turned}) as m:
            self.assertNotEqual(next(iter(m.farsh_texts(r, slot))), next(iter(mushaf().farsh_texts(r, slot))))
            self.assertNotEqual(words(r, _ayah(slot), m=m)[slot].text, words(r, _ayah(slot))[slot].text)

    def test_a_text_he_does_not_have_is_refused(self):
        r, slot = "warsh", _khulf()["warsh"]
        with self.assertRaises(ValueError):
            words(r, _ayah(slot), **{f"farsh:{slot}": "no such text"})
        with self.assertRaises(ValueError):
            words("no such rāwī", "1")

    def test_a_farsh_word_reads_its_text(self):
        """A rāwī whose group at a farsh place is not Ḥafṣ's reads that group's text; Ḥafṣ reads the muṣḥaf's."""
        for slot in ("2:9:6", "2:10:12"):
            r = next(r for g in sources.farsh_texts()[slot]["groups"] if not g.get("base") for r in g["readers"])
            self.assertEqual(words(r, _ayah(slot))[slot].source, "farsh_text", (r, slot))
            self.assertNotEqual(words("hafs", _ayah(slot))[slot].source, "farsh_text", slot)

    def test_the_books_entries_at_every_place(self):
        """sources.farsh_books has an entry at each slot of its place, not at the first alone."""
        books, many = sources.farsh_books(), 0
        for f in sorted((sources.DATA / "farsh_books").glob("*.yaml")):
            for e in sources.load_yaml(f) or []:
                many += len(e["place"]) > 1
                for s in e["place"]:
                    self.assertIn({**e, "file": f.name}, books[s])
        self.assertGreater(many, 0)


@built
class StoppedSpan(unittest.TestCase):
    """The word he stops on where he chooses a stop form."""

    def test_the_word_stopped_on(self):
        """A stop form is chosen by the ruwāt who change a hamzah at a stop: Hishām does, Warsh does not."""
        ref = _ayah(_khulf()["hisham"])
        self.assertIsNotNone(mushaf().stop_word("hisham", ref))
        self.assertIsNone(mushaf().stop_word("warsh", ref))
        self.assertTrue(list(words("hisham", ref).values())[-1].stop)
        self.assertFalse(list(words("hisham", ref, False).values())[-1].stop)


class Copies(unittest.TestCase):
    """The helpers and loaders of mushaf_model (text.py, sources.py) are those of mushaf_core: over the whole spine each gives the
    same, and a broken copy does not. No Arabic word is typed here."""

    def test_constants(self):
        self.assertEqual((T.TATWEEL, T._RANK), (OT.TATWEEL, OT._RANK))
        self.assertEqual(sources.RUWAT, ruwat.RUWAT)
        self.assertEqual(len(sources.RUWAT), 20)

    @built
    def test_text_helpers(self):
        from tools import book
        forms = set(sources.words().values())
        for w in forms:
            self.assertEqual(T.clusters(w), OT.clusters(w))
            self.assertEqual(T.normalize(w), OT.normalize(w))
            self.assertEqual(T.fold(w), book.fold(w))
        with mock.patch.object(T, "_MARKS", re.compile("[\u064b-\u065f]")):   # (a narrower mark class)
            self.assertTrue(any(T.fold(w) != book.fold(w) for w in forms))

    @built
    def test_loaders(self):
        self.assertEqual(sources.words(), OS.words())
        self.assertEqual(len(sources.words()), 77430)
        self.assertEqual(sources.slot_data(), OS.slot_data())
        item = {"clusters": [{"cps": "U+0628 U+064E"}]}
        self.assertEqual(sources._text(item), OS._text(item))
        with mock.patch.object(sources, "normalize", lambda w: w[::-1]):   # (the spine read again, normalised wrong)
            self.assertNotEqual(sources.words.__wrapped__(), OS.words())

    @built
    def test_the_key_of_a_farsh_text(self):
        """The engine's `farsh:` values are mushaf_core's keys of the place's groups: the text, and its feature."""
        featured = None
        for slot, e in sources.farsh_texts().items():
            groups = [g for g in e["groups"] if g.get("text")]
            featured = featured or next((g for g in groups if g.get("feature")), None)
            for r in {g["readers"][0] for g in groups if g["readers"]}:
                want = {group_key(g) for g in groups if r in g["readers"]}
                self.assertEqual(set(mushaf().farsh_texts(r, slot)), want, (r, slot))
        f = featured["feature"]
        self.assertNotEqual(group_key({**featured, "feature": {**f, "at": f["at"] + 1}}), group_key(featured))


if __name__ == "__main__":
    unittest.main()
