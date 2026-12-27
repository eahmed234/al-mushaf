"""The rāʾ and the lām as they are read (wafi 161-173, idah 146-147, dabba 257-260). Words are named by slot: no Arabic
is typed here but single letters. What makes a rāʾ or a lām one of Warsh's, over every word of the muṣḥaf:
engine/tests/ra_lam.rs; that a page draws nothing for them: engine/tests/page.rs."""
import unittest

from mushaf_model import relations
from mushaf_model.sources import RUWAT

from . import needs
from .shared import mushaf, planted, word, words

TF, TQ, TG = "tafkhim", "tarqiq", "taghliz"
KEYS = ("tarqiq_ra", "taghliz_lam")
SIX = ("2:200:10", "18:70:12", "18:71:15", "18:83:9", "18:90:15", "20:99:13", "20:100:8", "20:113:14", "21:48:7",
       "25:22:9", "25:53:14", "25:54:9", "33:41:6", "37:3:2", "37:168:4", "65:10:16", "77:5:2")
SUSI_NAME = {"2:55:9": "2:55", "9:94:18": "9:94", "9:105:4": "9:105"}
REPEATED = ("2:231:13", "6:6:19", "9:107:4", "11:52:10", "18:18:19", "33:13:25", "33:16:4", "71:6:5", "71:9:7",
            "71:11:4")
BADAL = ("qasr", "tawassut", "tul")


def aya(slot: str) -> str:
    return slot.rpartition(":")[0]


def said(w) -> dict:
    """key → (the wajh read, the wujūh) of the rāʾ's and lām's rules on the word."""
    return {r.cat: (r.chosen, list(r.wujuh)) for r in w.rules if r.cat in KEYS}


def records(rawi: str, slot: str, choice=None, stop=None, m=None) -> dict:
    """Those of the word read in its āyah."""
    return said(word(rawi, slot, stop, m, **choice or {}))


def stopped(rawi: str, slot: str, choice=None) -> dict:
    """Those of the word at a stop on it."""
    return said(words(rawi, slot, True, **choice or {})[slot])


def letters(rawi: str, slot: str, letter: str) -> list:
    """The wujūh of each `letter` of the word, in order, its āyah read on."""
    return [tuple(x["values"]) for x in mushaf().letters(rawi, aya(slot)) if (x["slot"], x["letter"]) == (slot, letter)]


def at_stop(rawi: str, slot: str, rawm: bool) -> list:
    """Those of each rāʾ of the word at a stop on it."""
    got = mushaf().letters(rawi, slot, stop=True, rawm=rawm)
    return [tuple(x["values"]) for x in got if (x["slot"], x["letter"]) == (slot, "ر")]


@needs.sources
class WarshRa(unittest.TestCase):
    def one(self, slot, want, **kw):
        self.assertEqual(records("warsh", slot, **kw).get("tarqiq_ra"), want, slot)

    def test_after_a_ya_or_a_kasrah(self):
        """wafi 161-162: a yāʾ sākinah, a kasrah next to it, over a sākin; in waṣl, with a tanwīn or not."""
        for slot in ("2:148:6", "2:26:31", "2:59:5", "2:17:17", "2:4:10", "18:18:12", "18:22:27", "2:77:7", "94:2:3",
                     "3:37:14", "55:27:6", "2:256:2", "11:35:8", "53:14:2", "2:68:17"):
            self.one(slot, (TQ, [TQ]), stop=False)

    def test_no_cause(self):
        """wafi 162-163, 165-166: a prefix's kasrah, hamzat al-waṣl's, the article between; a sākin of istiʿlāʾ between;
        istiʿlāʾ after, next to the rāʾ or over an alif."""
        for slot in ("11:97:10", "2:265:13", "17:93:13", "74:7:1", "4:128:2", "12:21:6", "13:30:17", "2:61:32",
                     "2:286:24", "30:30:5", "18:96:19", "51:2:2", "7:157:26", "1:6:2", "4:128:8", "6:35:5", "18:78:3",
                     "75:28:3", "38:18:7", "39:29:10"):
            self.one(slot, None, stop=False)

    def test_the_kha_does_not_stop_it(self):
        for slot in ("2:85:22", "2:217:19", "9:13:7", "71:18:5"):
            self.one(slot, (TQ, [TQ]), stop=False)

    def test_words_named(self):
        """wafi 163-164: tafkhīm alone in the names and the repeated rāʾ."""
        for s in ("89:7:1", *REPEATED):
            self.one(s, None, stop=False)

    def test_two_wujuh(self):
        """wafi 164-165: the six words and ḥayrān, tafkhīm first (the print of his riwāyah has tafkhīm in the line and
        tarqīq as the second wajh in its margin)."""
        for s in (*SIX, "6:71:23"):
            self.one(s, (TF, [TF, TQ]), stop=False)

    def test_dhikran_and_the_badal(self):
        """dabba 257: with tawassuṭ of the badal, tafkhīm alone."""
        R = relations.load()
        for s in SIX:
            bad = {(b, v) for b in BADAL for v in (TF, TQ)
                   if not R.valid("warsh", {"badal": b, f"tarqiq_ra@{s}": v})}
            self.assertEqual(bad, {("tawassut", TQ)}, s)
        with self.assertRaises(ValueError):
            mushaf().read("warsh", "2:200", {"badal": "tawassut", "tarqiq_ra@2:200:10": TQ})

    def test_bi_shararin(self):
        """wafi 164, dabba 258: both rāʾs with tarqīq for Warsh, in waṣl and at a stop; for the others the first
        tafkhīm, the second tafkhīm at a stop with sukūn, tarqīq with rawm. No other word has the first by the kasrah
        after it."""
        s = "77:32:3"
        self.assertEqual(letters("warsh", s, "ر"), [(TQ,), (TQ,)])
        self.assertEqual(letters("hafs", s, "ر"), [(TF,), (TQ,)])
        self.assertEqual(records("warsh", "4:95:8"), {})
        for rawm, second in ((False, TF), (True, TQ)):
            self.assertEqual(at_stop("hafs", s, rawm), [(TF,), (second,)])
            self.assertEqual(at_stop("warsh", s, rawm), [(TQ,), (TQ,)])

    def test_the_last_ra_at_a_stop(self):
        """wafi 168-170: at a stop with sukūn every reader reads by what is before it, so Warsh's word has no record;
        with rawm as in waṣl. A rāʾ with the tanwīn of fatḥ keeps its vowel at the stop."""
        self.assertEqual(records("warsh", "2:20:25", stop=False)["tarqiq_ra"], (TQ, [TQ]))
        self.assertEqual(records("warsh", "2:20:25"), {})
        self.assertEqual(at_stop("hafs", "2:20:25", False), [(TQ,)])
        self.assertEqual(at_stop("hafs", "2:20:25", True), [(TF,)])
        self.assertEqual(at_stop("warsh", "2:20:25", True), [(TQ,)])
        self.assertEqual(records("warsh", "17:30:12"), {"tarqiq_ra": (TQ, [TQ])})


@needs.sources
class EveryReader(unittest.TestCase):
    def test_firq(self):
        for r in RUWAT:
            self.assertEqual(records(r, "26:63:11"), {"tarqiq_ra": (TF, [TF, TQ])}, r)

    def test_misr_and_al_qitr_at_a_stop(self):
        """wafi 169: two wujūh for all, Warsh among them; in waṣl nothing to choose."""
        for r in RUWAT:
            for s in ("10:87:8", "12:21:5", "12:99:10", "43:51:10"):
                self.assertEqual(stopped(r, s), {"tarqiq_ra": (TF, [TF, TQ])}, (r, s))
            self.assertEqual(stopped(r, "34:12:10"), {"tarqiq_ra": (TQ, [TQ, TF])}, r)
        for s in ("12:21:5", "34:12:10"):
            self.assertEqual(records("warsh", s), {}, s)

    def test_the_others_have_no_record(self):
        """A reader who reads as Ḥafṣ, one wajh, has no record: over the āyāt read (Warsh has records in each), only
        firq."""
        for r in [x for x in RUWAT if x != "warsh"]:
            got = [w.slot for ref in ("26:60-66", "77:30-34", "97:4-5", "18:69-71") for w in mushaf().read(r, ref)
                   for _ in said(w)]
            self.assertEqual(got, ["26:63:11"], r)

    def test_a_sakin_ra(self):
        """wafi 165-166: tarqīq after its word's kasrah, tafkhīm where a letter of istiʿlāʾ follows it in the word,
        after an ʿāriḍ kasrah and after a fatḥah; istiʿlāʾ in the next word changes nothing (31:18:2)."""
        for r in ("hafs", "warsh", "ibn_wardan"):
            self.assertEqual(letters(r, "2:49:5", "ر"), [(TQ,)], r)
            for s in ("6:7:6", "9:122:10", "78:21:4", "24:50:5", "2:20:2"):
                self.assertEqual(letters(r, s, "ر")[0], (TF,), (r, s))
            self.assertEqual(letters(r, "31:18:2", "ر"), [(TQ,)], r)

    def test_the_name(self):
        """wafi 173: by the vowel before it, in its word or the word before."""
        for s, want in (("1:1:2", TQ), ("1:2:2", TQ), ("2:20:16", TG), ("2:20:21", TG), ("2:26:2", TG), ("14:10:4", TQ),
                        ("112:1:3", TG), ("8:32:3", TG), ("3:26:2", TQ), ("10:59:14", TG)):
            self.assertEqual(letters("hafs", s, "ل")[-1], (want,), s)
        self.assertEqual(letters("warsh", "6:114:2", "ل")[-1], (TG,))   # (the Name after a rāʾ with tarqīq)


@needs.sources
class Lam(unittest.TestCase):
    def test_warsh(self):
        """wafi 170-171: with fatḥ after ṣād, ṭāʾ, ẓāʾ with fatḥ or sukūn; not the lām's other vowels, nor theirs."""
        for s in ("2:3:5", "2:227:3", "2:20:11", "97:5:4", "2:160:4", "5:33:14", "2:59:3"):
            self.assertEqual(records("warsh", s, stop=False).get("taghliz_lam"), (TG, [TG]), s)
        for s in ("16:48:10", "11:1:6", "39:16:4", "81:4:3"):
            self.assertNotIn("taghliz_lam", records("warsh", s, stop=False), s)

    def test_an_alif_between(self):
        """wafi 172: both, the taghlīẓ first; at 2:233 the tarqīq first (the next test)."""
        for s in ("4:128:13", "20:86:14", "21:44:6", "57:16:21"):
            self.assertEqual(records("warsh", s)["taghliz_lam"], (TG, [TG, TQ]), s)
        self.assertEqual(records("warsh", "2:233:36")["taghliz_lam"], (TQ, [TQ, TG]))

    def test_2_233_and_its_badal(self):
        """budur 50: five of the six, the taghlīẓ barred with the badal's qaṣr, so that the qaṣr of the default has the tarqīq
        (2026-12-27). The planted twins: without the row nothing is refused; with the taghlīẓ first the āyah's own default is."""
        key = "taghliz_lam@2:233:36"

        def refused(m) -> set:
            return {(b, v) for b in BADAL for v in (TG, TQ) if m.ask("refused_by", rawi="warsh", choice={"badal": b, key: v})}

        def fails(m, choice) -> bool:
            try:
                m.read("warsh", "2:233", choice)
            except ValueError:
                return True
            return False
        self.assertEqual(refused(mushaf()), {("qasr", TG)})
        got = [fails(mushaf(), c) for c in ({}, {key: TG}, {"badal": "tawassut", key: TG}, {"badal": "tul", key: TG}, {"badal": "tul"})]
        self.assertEqual(got, [False, True, False, False, False])
        with planted({"relations/implications.yaml": lambda rows: [r for r in rows if r["id"] != "warsh_fisalan_2_233_36"]}) as m:
            self.assertEqual(refused(m), set())

        def first(rows):
            next(r for r in rows if r["where"].get("place") == ["2:233:36"])["values"]["warsh"].reverse()
        with planted({"statements/taghliz_lam.yaml": first}) as m:
            self.assertTrue(fails(m, {}))

    def test_the_last_lam_at_a_stop(self):
        """wafi 172: two wujūh at the stop alone."""
        for s in ("2:27:14", "2:249:2", "6:119:11", "7:118:3", "13:21:8", "13:25:14", "16:58:5", "38:20:5", "43:17:8"):
            self.assertEqual(records("warsh", s)["taghliz_lam"], (TG, [TG]), s)
            self.assertEqual(stopped("warsh", s)["taghliz_lam"], (TG, [TG, TQ]), s)
            self.assertEqual(stopped("warsh", s, {f"taghliz_lam@{s}": TQ})["taghliz_lam"][0], TQ, s)

    def test_before_an_alif_from_a_ya(self):
        """wafi 172: taghlīẓ with fatḥ, tarqīq with taqlīl; the ruʾūs al-āy taqlīl and tarqīq."""
        for s in ("17:18:16", "84:12:1", "88:4:1", "92:15:2", "111:3:1"):
            w = word("warsh", s)
            key = next(r for r in w.rules if r.cat.startswith("imala") and list(r.wujuh) == ["fath", "taqlil"]).cat
            key = next(k for k in mushaf().choices("warsh", aya(s)) if k.split("@")[0] == key)
            self.assertEqual(records("warsh", s, {key: "fath"}).get("taghliz_lam"), (TG, [TG]), s)
            c = {key: "taqlil"} | ({"badal": "tul"} if "badal" in mushaf().choices("warsh", aya(s)) else {})
            self.assertNotIn("taghliz_lam", records("warsh", s, c), s)
        for s in ("75:31:4", "87:15:4", "96:10:3"):
            self.assertNotIn("taghliz_lam", records("warsh", s), s)

    def test_susis_name(self):
        """wafi 156, 173; dabba 260: tafkhīm with fatḥ, both with imālah."""
        for s, ref in SUSI_NAME.items():
            self.assertEqual(records("susi", s)["taghliz_lam"], (TG, [TG, TQ]), s)
            for im, v, ok in (("fath", TG, 1), ("fath", TQ, 0), ("imala", TG, 1), ("imala", TQ, 1)):
                c = {"imala_wasl_sakin_ra": im, f"taghliz_lam@{s}": v}
                if ok:
                    mushaf().read("susi", ref, choice=c)
                else:
                    with self.assertRaises(ValueError):
                        mushaf().read("susi", ref, choice=c)
            self.assertEqual(records("duri_abuamr", s), {}, s)


@needs.sources
class NothingIsWritten(unittest.TestCase):
    def test_no_text_moves(self):
        """Every wajh of the two keys leaves every word's text as the default's."""
        for ref, c in (("18:70-71", {"tarqiq_ra@18:70:12": TQ, "tarqiq_ra@18:71:15": TQ}),
                       ("20:86", {"taghliz_lam@20:86:14": TQ})):
            self.assertEqual(mushaf().switches("warsh", ref)(c), {}, ref)


@needs.sources
class Faults(unittest.TestCase):
    def test_a_reader_as_hafs_is_silent(self):
        """The planted fault: a key asked of every reader and not only where they part (`only_where`) gives Ḥafṣ a rule
        at each of Warsh's words."""
        self.assertEqual(records("hafs", "2:17:17"), {})

        def everywhere(keys):
            del keys["tarqiq_ra"]["only_where"]
        with planted({"statements/keys.yaml": everywhere}) as m:
            self.assertIn("tarqiq_ra", records("hafs", "2:17:17", m=m))


if __name__ == "__main__":
    unittest.main()
