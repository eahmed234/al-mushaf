"""The imālah at a stop: al-Kisāʾī's hāʾ al-taʾnīth, تراءا, and the words whose sign a stop adds, keeps or must not lose.
No Arabic word is typed here: the words come from the spine and the engine."""
import unittest

from mushaf_core.ruwat import RUWAT
from mushaf_core.spine import words as spine
from mushaf_model.api import hafs_text
from mushaf_model.relations import load
from mushaf_model.text import IMALA, letters

from . import needs
from .needs import sources
from .shared import mushaf, planted, rule, stopped, values, word, word_of, words


HA, ALL = "imala_ha_tanith", "imala_ha_tanith_all"


def keys(w) -> dict:
    """The keys of this imālah the word was asked: the value read."""
    return {r.cat: r.chosen for r in w.rules if r.cat.startswith(HA)}


# slot → the class of its word (None: no site), with what it shows (wafi 158-160; budur 25-26)
CASES = {
    "104:1:4": HA,      # one of the fifteen (zāy)
    "2:7:9": HA,        # one of the fifteen (wāw), budur 25's own example
    "2:31:8": HA,       # kāf after a kasrah
    "2:94:6": HA,       # rāʾ after a kasrah
    "36:57:3": HA,      # hāʾ after a kasrah
    "96:16:3": HA,      # hamzah after a kasrah
    "3:49:16": HA,      # hamzah after a sākin yāʾ
    "15:78:4": HA,      # kāf after a sākin yāʾ
    "3:13:27": HA,      # rāʾ, a sākin between it and the kasrah
    "2:148:2": HA,      # hāʾ, a sākin between it and the kasrah
    "2:259:19": HA,     # hamzah after a kasrah, the alif between never read
    "4:12:56": ALL,     # hamzah after a fatḥah
    "20:120:9": ALL,    # rāʾ after a fatḥah
    "9:1:1": ALL,       # hamzah, an alif between it and the fatḥah
    "7:66:10": ALL,     # hāʾ, an alif between
    "8:7:12": ALL,      # kāf, a sākin wāw between it and the fatḥah
    "2:195:9": ALL,     # kāf after a ḍammah
    "38:19:2": ALL,     # rāʾ, a wāw between it and the ḍammah
    "5:3:15": ALL,      # the ten: ḥāʾ
    "69:1:1": ALL,      # qāf
    "2:26:9": ALL,      # ḍād
    "101:1:1": ALL,     # ʿayn
    "2:275:28": ALL,    # ẓāʾ
    "2:138:1": ALL,     # ghayn
    "2:3:5": None,      # after an alif (a dagger alif)
    "3:3:10": None,     # after an alif (a dagger alif on a yāʾ)
    "69:20:5": None,    # the hāʾ of sakt
    "2:35:14": None,    # هذه
    "11:91:4": None,    # a hāʾ of the root
    "3:35:2": None,     # the tāʾ of a verb (not on the open-tāʾ list)
    "2:218:12": HA,     # an open tāʾ: mīm
    "28:9:4": ALL,      # an open tāʾ: rāʾ after a ḍammah
    "30:30:5": HA,      # an open tāʾ: rāʾ, a sākin between (its place statement adds fatḥ)
}


def class_faults(m=None) -> list:
    """The CASES whose key at al-Kisāʾī's stop is not the expected one."""
    got = {s: next(iter(keys(stopped("abul_harith", s, m))), None) for s in CASES}
    return [(s, want, got[s]) for s, want in CASES.items() if got[s] != want]


def with_letters(**lists):
    """The planted fault: other lists of letters (data/statements/lexicon.yaml)."""
    return planted({"statements/lexicon.yaml": lambda t: t["ha_tanith"]["letters"].update(lists)})


OPEN_NOT = ("2:207:7", "23:36:1", "53:19:2", "38:3:8", "27:60:13")   # stopped on with hāʾ (wafi 180), after an alif
KISAI = ("abul_harith", "duri_kisai")


def tilted_letters(w) -> list[int]:
    return [k for k, c in enumerate(letters(w.text)) if IMALA in c]


def stop_faults(ruwat=RUWAT, m=None) -> list:
    """Against CASES, for each rāwī: at a stop the two ruwāt tilt the letter before the hāʾ where both madhhabs do,
    and offer the other madhhab's sites fatḥ first (imālah when chosen); nobody else has a site; in waṣl, no site."""
    after = dict(zip(spine(), list(spine())[1:]))
    out = []
    for slot, cls in CASES.items():
        if cls is None or slot == "30:30:5":
            continue
        k = len(letters(spine()[slot])) - 2
        for r in ruwat:
            mine = r in KISAI
            w = stopped(r, slot, m)
            want = ([k] if mine and cls == HA else [], {cls: "imala" if cls == HA else "fath"} if mine else {})
            if (tilted_letters(w), keys(w)) != want:
                out.append((r, slot, "stop"))
            if mine and cls == ALL:
                w = stopped(r, slot, m, **{ALL: "imala"})
                if (tilted_letters(w), keys(w)) != ([k], {ALL: "imala"}):
                    out.append((r, slot, "the second madhhab"))
            if keys(words(r, f"{slot}-{after[slot]}", False, m)[slot]):
                out.append((r, slot, "waṣl"))
    return out


SLOT = "26:61:2"
RAA, HAMZAH = 1, 2   # (the clusters of the spine's word: tāʾ, rāʾ with the dagger alif, hamzah, alif)


def tilted(text: str) -> list[int]:
    return [k for k, c in enumerate(letters(text)) if IMALA in c]


TILT_RAA = ("khalaf_an_hamzah", "khallad", "ishaq", "idris")
TILT_HAMZAH_AT_STOP = TILT_RAA + ("abul_harith", "duri_kisai")
AT_STOP = f"imala_listed_stop@{SLOT}"
THERE = {"qasr": "fath", "tawassut": "taqlil", "tul": "fath"}   # another word of the dhawāt al-yāʾ with each badal


def span(rawi, ref, slot, stop):
    from .shared import mushaf as m
    return next(w for w in m().read(rawi, ref, stop=stop) if w.slot == slot)


@sources
class HaTanithClasses(unittest.TestCase):
    """al-Kisāʾī's imālah of the letter before hāʾ al-taʾnīth at a stop (wafi 157-160, 180; budur 25-26; decisions.md,
    2026-12-20).

    - Which hāʾ: a final ة, or a final ت with a vowel on a word of `ha_tanith_open` (al-Kisāʾī stops on it with hāʾ: wafi
      158, 180; budur at each place); not a hāʾ of the root, of sakt or of a pronoun, nor هذه (wafi 158), all written ه.
    - The two madhhabs (wafi 160; budur 25-26). Both tilt the fifteen letters, and ء ك ه ر after a kasrah or a sākin yāʾ,
      joined or with a sākin between (key `imala_ha_tanith`). Only the second, every letter but the alif, tilts the ten but the
      alif and ء ك ه ر otherwise (key `imala_ha_tanith_all`): offered fatḥ first, the first madhhab being the one both books
      prefer (wafi 160; budur 25). Neither tilts after an alif (wafi 160). 30:30:5 has its own key, imālah and fatḥ (the
      sākin between is a letter of istiʿlāʾ: wafi 159; budur 248).

    What the pattern says of a word with an alif put before its ة, or a tāʾ on or off the list: engine/tests/patterns.rs."""

    def test_every_case(self):
        self.assertEqual(class_faults(), [])

    def test_broken_letters_caught(self):
        """The rāʾ among the fifteen (no kasrah needed), the qāf not among the ten."""
        with with_letters(akhar="ءكه", fifteen="فجثتزينبلذودشمسر") as m:
            self.assertIn(("20:120:9", ALL, HA), class_faults(m))
        with with_letters(ten="حضغاطعصخظ") as m:
            self.assertIn(("69:1:1", ALL, None), class_faults(m))

    def test_open_ta(self):
        """An open tāʾ is a site only on the list; on it, after an alif, none (wafi 160, 180)."""
        for s in OPEN_NOT:
            self.assertEqual(keys(stopped("abul_harith", s)), {}, s)

        def edit(t):   # (the broken input: the noun off the list)
            t["ha_tanith_open"].remove("2:218:12")
        with planted({"statements/tags.yaml": edit}) as m:
            self.assertEqual(class_faults(m), [("2:218:12", HA, None)])


@sources
class HaTanithAtStop(unittest.TestCase):
    """At a stop only, for al-Kisāʾī's two ruwāt only (`waqf_ha_tanith`); never in waṣl."""

    def test_every_rawi(self):
        self.assertEqual(stop_faults(), [])

    def test_broken_gate_caught(self):
        """The planted fault: the gate off for one of the two (no site), on for Ḥafṣ (a site)."""
        def edit(rows):
            v = next(r for r in rows if r["rule"] == "waqf_ha_tanith")["values"]
            v["hafs"], v["abul_harith"] = v["abul_harith"], v["default"]
        with planted({"statements/fixed.yaml": edit}) as m:
            bad = stop_faults(("abul_harith", "hafs", "duri_kisai"), m)
        self.assertIn(("abul_harith", "104:1:4", "stop"), bad)
        self.assertIn(("hafs", "104:1:4", "stop"), bad)
        self.assertNotIn("duri_kisai", {r for r, *_ in bad})

    def test_fitra(self):
        """30:30:5: imālah first, fatḥ second, a key of its own (wafi 159; budur 248)."""
        from mushaf_model.statements import load
        for r in KISAI:
            a = load().resolve(r, HA, "30:30:5")
            self.assertEqual((a.values, a.key), (["imala", "fath"], f"{HA}@30:30:5"))
            self.assertEqual(tilted_letters(stopped(r, "30:30:5", **{f"{HA}@30:30:5": "fath"})), [])
            self.assertEqual(tilted_letters(stopped(r, "30:30:5")), [2])


@sources
class HaTanithStatements(unittest.TestCase):
    """The first madhhab is the default (wafi 160; budur 25)."""

    def test_default_madhhab_first(self):
        """The first madhhab is the default: fatḥ first where the two differ (wafi 160; budur 25)."""
        from mushaf_model.statements import load
        for r in KISAI:
            self.assertEqual(load().values(r, ALL, "101:1:1"), ["fath", "imala"])
            self.assertEqual(load().values(r, HA, "104:1:4"), ["imala"])
        self.assertEqual(load().values("hafs", ALL, "101:1:1"), ["fath"])

    def test_reading_and_choices(self):
        """Through the API: a sūrah's last word, and the option offered fatḥ first."""
        m = mushaf()
        w = m.read("abul_harith", "104:9")[-1]
        self.assertEqual([(x.cat, x.chosen) for x in w.rules if x.cat.startswith(HA)], [(HA, "imala")])
        self.assertEqual([x.cat for x in m.read("hafs", "104:9")[-1].rules if x.cat.startswith(HA)], [])
        self.assertEqual(list(m.choices("duri_kisai", "80:42")[ALL]), ["fath", "imala"])


@needs.sources
class Taraa(unittest.TestCase):
    """تراءا 26:61:2 (decisions.md, 2026-12-17; budur 232, wafi 146-148): the rāʾ's imālah is read in both states by Ḥamzah and
    Khalaf al-ʿĀshir (`imala_listed`), the hamzah's only at a stop, a key of its own (`imala_listed_stop`): Ḥamzah, al-Kisāʾī
    and Khalaf al-ʿĀshir tilt it, Warsh reads fatḥ or taqlīl of it, tied to his badal as in dhawāt al-yāʾ (budur 232: qaṣr
    with fatḥ, tawassuṭ with taqlīl, ṭūl with both). In waṣl Warsh and al-Kisāʾī read fatḥ alone."""

    def test_the_clusters(self):
        cls = letters(hafs_text(SLOT))
        self.assertEqual((cls[RAA][0], cls[HAMZAH][0]), ("ر", "ء"))

    def test_wasl(self):
        """The rāʾ in waṣl: Ḥamzah and Khalaf; Warsh and al-Kisāʾī fatḥ alone (budur 232), no hamzah tilted."""
        for r in RUWAT:
            w = word(r, SLOT)
            self.assertEqual(tilted(w.text), [RAA] if r in TILT_RAA else [], r)
            self.assertIsNone(rule(w, "imala_listed_stop"), r)
        self.assertEqual(values(word("warsh", SLOT), "imala_listed"), ["fath"])

    def test_at_a_stop(self):
        for r in RUWAT:
            w = stopped(r, SLOT)
            want = ([RAA] if r in TILT_RAA else []) + ([HAMZAH] if r in TILT_HAMZAH_AT_STOP else [])
            self.assertEqual(tilted(w.text), want, r)
            self.assertIsNotNone(rule(w, "imala_listed_stop"), r)

    def test_warsh_at_a_stop(self):
        """fatḥ first, taqlīl of the hamzah alone (wafi 148; budur 232); his rāʾ is not tilted, nor may it be."""
        self.assertEqual(values(stopped("warsh", SLOT), "imala_listed_stop"), ["fath", "taqlil"])
        self.assertEqual(tilted(stopped("warsh", SLOT, badal="tul", **{AT_STOP: "taqlil"}).text), [HAMZAH])
        with self.assertRaises(ValueError):
            stopped("warsh", SLOT, imala_listed="taqlil")

    ROW = "warsh_badal_dhawat_ya_26_61_2"
    FOUR = [("qasr", "fath"), ("tawassut", "taqlil"), ("tul", "fath"), ("tul", "taqlil")]
    SIX = [(b, i) for b in ("qasr", "tawassut", "tul") for i in ("fath", "taqlil")]

    def read(self, m=None) -> list[tuple[str, str]]:
        """The pairs of badal and imālah a stop on the word reads, the āyahs before it from 26:52 read with it."""
        def ok(b, i):
            try:
                stopped("warsh", SLOT, m, badal=b, **{AT_STOP: i})
                (m or mushaf()).read("warsh", f"26:52:1-{SLOT}", {"badal": b, AT_STOP: i, "imala_alif_tanith": THERE[b]}, True)
            except ValueError as e:
                self.assertIn("taḥrīr", str(e))
                return False
            return True
        return [x for x in self.SIX if ok(*x)]

    def test_warsh_badal_tie(self):
        """budur 232's four wujūh: qaṣr with fatḥ, tawassuṭ with taqlīl, ṭūl with fatḥ and taqlīl; also in a passage with
        another word of the dhawāt al-yāʾ (26:52:3), read as its badal has it."""
        valid = load().valid
        self.assertEqual([x for x in self.SIX if valid("warsh", {"badal": x[0], AT_STOP: x[1]})], self.FOUR)
        self.assertEqual(self.read(), self.FOUR)

    def test_the_tie_under_another_key(self):
        """The broken input: the row names the key without its place, which no reading has."""
        def bare(rows):
            next(r for r in rows if r["id"] == self.ROW)["over"][1]["key"] = "imala_listed_stop"
        with planted({"relations/implications.yaml": bare}) as m:
            self.assertEqual(self.read(m), self.SIX)


class ListedAtAStop(unittest.TestCase):
    """A listed word keeps its imālah when stopped on: the stop's sukūn does not take away what is tilted in waṣl (wafi 155),
    every reader stops on his own aṣl (wafi 155-157), and the ruʾūs al-āy وأحيا, عقباها are listed tilted (budur 309,
    344). `LOST` is the āyah-end places a listed entry reaches only through its case at a stop."""
    LOST = {"53:44:4": ("warsh", "duri_abuamr", "susi", "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai",
                        "ishaq", "idris"),
            "91:15:3": ("duri_abuamr", "susi", "khalaf_an_hamzah", "khallad", "abul_harith", "duri_kisai", "ishaq", "idris"),
            "26:130:4": ("duri_kisai",), "38:21:7": ("ibn_dhakwan",), "55:27:6": ("ibn_dhakwan",),
            "55:78:6": ("ibn_dhakwan",), "88:5:4": ("hisham",)}

    @staticmethod
    def lost(wasl: str, stop: str) -> bool:
        return bool(tilted(wasl)) and not tilted(stop)

    def test_kept_at_a_stop(self):
        for slot, ruwat in self.LOST.items():
            for rawi in ruwat:
                way = {"warsh": "taqlil", "ibn_dhakwan": "imala"}.get(rawi)   # (not his first at every one of them)
                choice = {f"imala_listed@{slot}": way} if way else {}
                a, b = word(rawi, slot, stop=False, **choice), word(rawi, slot, stop=True, **choice)
                self.assertTrue(tilted(a.text), (rawi, slot))
                self.assertFalse(self.lost(a.text, b.text), (rawi, slot))

    def test_at_the_surah_end(self):
        for rawi in ("khalaf_an_hamzah", "abul_harith", "ishaq"):
            self.assertTrue(tilted(words(rawi, "91")["91:15:3"].text), rawi)

    def test_a_lost_sign_is_caught(self):
        # the untilted word at the stop (Ḥafṣ's) against the tilted one in waṣl
        self.assertTrue(self.lost(word("ishaq", "53:44:4", stop=False).text, word("hafs", "53:44:4", stop=True).text))


class ShubaStopImala(unittest.TestCase):
    """Shuʿbah with Ḥamzah and al-Kisāʾī: imālah of 20:58:14 and 75:36:5 at the stop only (wafi 146)."""
    PLACES = (("20:58:14", "20:58-20:59"), ("75:36:5", "75:36-75:37"))

    def test_at_the_stop(self):
        for s, _ in self.PLACES:
            self.assertEqual(rule(word_of("shuba", s, stop=True), "imala_ras_ay").chosen, "imala", s)
            self.assertEqual(word_of("shuba", s, stop=True).text, word_of("khallad", s, stop=True).text, s)
            # the check bites: Ḥafṣ stops with fatḥ, another text
            self.assertNotEqual(word_of("hafs", s, stop=True).text, word_of("shuba", s, stop=True).text, s)

    def test_wasl_unchanged(self):
        for s, ref in self.PLACES:
            w = span("shuba", ref, s, False)
            self.assertIsNone(rule(w, "imala_ya"), s)
            self.assertIsNone(rule(w, "imala_ras_ay"), s)
            self.assertEqual(w.text, span("hafs", ref, s, False).text, s)


if __name__ == "__main__":
    unittest.main()
