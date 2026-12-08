"""The imālah stratum of the new model (mushaf_model/imala.py; docs/usul-model.md §5.3 (d), §8 "Imālah stratum").

The full proof is `python3 tools/model_parity.py`. Here, for each imālah category, places where the old engine applies it
(found from the old engine's own occurrences, never typed), the new pipeline equal there, and a broken parameter or a
broken input (a base word that lost a tag, the wrong verse count, a stop taken away) that the comparison catches. No
Arabic and no place is typed here.
"""
import unittest
from functools import lru_cache
from unittest import mock

from mushaf_model import base as B
from mushaf_model import decode as D
from tests.test_model_hamz import case_name, differs, offences, places, warm_places
from tests.test_model_rules import _mushaf, _words, one_test_per_case, spine, tamper
from tools import model_parity as P

# a broken value for each: the default's opposite
FLIP = {"fath": "imala", "taqlil": "fath", "imala": "fath"}
FLIP_RAA = {"fath": "imala_both", "imala_both": "fath", "imala_hamza": "fath", "imala_rah": "fath", "taqlil_both": "fath"}


@spine
@one_test_per_case("CASES", "test_equal_and_broken", case_name)
class Rules(unittest.TestCase):
    """Each case where the old engine has it: equal, and a broken value differs (a test per case)."""

    CASES = [  # (keys, rāwī, the default value looked for: None = not fath; "*" = any)
        (("imala_ra",), "duri_abuamr", None),
        (("imala_ya",), "khalaf_an_hamzah", None),
        (("imala_ya_ra",), "warsh", None),
        (("imala_alif_tanith",), "duri_abuamr", None),
        (("imala_ras_ay",), "warsh", None),
        (("imala_ras_ay_ha",), "susi", None),
        (("imala_wasl_sakin",), "susi", "*"),
        (("imala_wasl_sakin_ra",), "susi", "*"),
        (("imala_kafirin",), "duri_kisai", None),
        (("imala_nas",), "duri_abuamr", "*"),
        (("imala_jaa_shaa",), "khallad", None),
        (("imala_zad",), "khallad", None),
        (("imala_fiil",), "khallad", None),
        (("imala_duri_kisai",), "duri_kisai", None),
        (("imala_tawrah",), "duri_abuamr", "*"),
        (("imala_raa",), "khallad", None),
        (("imala_raa_sakin",), "khallad", "*"),
        (("imala_raa_pronoun",), "ibn_dhakwan", "*"),
        (("imala_listed",), "duri_kisai", None),
        (("imala_adra",), "duri_abuamr", "*"),
        (("imala_fawatih_ra",), "warsh", None),
        (("imala_fawatih_ha_mim",), "duri_abuamr", None),
        (("imala_fawatih_ta",), "shuba", None),
    ]

    def _test_equal_and_broken(self, keys, rawi, value):
        refs = places(rawi, keys, value)
        for ref in refs:
            self.assertEqual(differs(rawi, ref), set(), ref)
        flip = FLIP_RAA if keys[0].startswith("imala_raa") else FLIP
        self.assertTrue(any(differs(rawi, ref, t=tamper(set(keys), flip=flip)) for ref in refs), refs)

    def test_hafs_broken(self):
        """Ḥafṣ reads fatḥ everywhere but his own مجراها, which is in his base word (the spine); imālah given to him
        elsewhere does not give the spine back."""
        self.assertFalse(P.part_hafs([11])["bad"])
        self.assertTrue(P.part_hafs([11], tamper=tamper({"imala_ra", "imala_ya"}, "imala"))["bad"])


def _lose(*tags):
    """A base word that lost these tags (or every tag starting with one ending in ':')."""
    real = B.base

    def gone(t):
        return any(t == x or (x.endswith(":") and t.startswith(x)) for x in tags)

    def lost(slot):
        w = real(slot)
        return w.but([s.but(tags=frozenset(t for t in s.tags if not gone(t))) for s in w])
    return mock.patch.object(B, "base", lost)


@lru_cache(maxsize=None)
def _tagged(tag: str, n: int = 6) -> tuple:
    """Up to n āyāt whose words carry a tag (from the base words, never typed)."""
    out = []
    for slot in _words():
        if any(tag in x.tags or any(t.startswith(tag) for t in x.tags) for x in B.base(slot)):
            ref = ":".join(slot.split(":")[:2])
            if ref not in out:
                out.append(ref)
            if len(out) >= n:
                break
    return tuple(out)


@spine
@one_test_per_case("LOST", "test_lost_tags", lambda case: case[0].rstrip(":"))
class BrokenInputs(unittest.TestCase):
    """A base word that lost one of the imālah tags: the case or the site changes, and the comparison catches it (a
    test per tag)."""

    LOST = [  # (the tag lost, rāwī, keys, the default value looked for, the choice read)
        ("faala", "duri_abuamr", ("imala_alif_tanith",), None, None),
        # (al-Sūsī's khulf after a rāʾ, wafi 156: his second wajh; without the tag the case is the plain one)
        ("stem_ra", "susi", ("imala_wasl_sakin_ra",), "*", {"imala_wasl_sakin_ra": "imala"}),
        ("alif_end", "susi", ("imala_wasl_sakin",), "*", None),
        ("imala:", "khalaf_an_hamzah", ("imala_ya",), None, None),
        ("imala_hamza", "khallad", ("imala_raa",), None, None),
    ]

    def _test_lost_tags(self, tag, rawi, keys, value, choice):
        refs = places(rawi, keys, value)
        for ref in refs:
            self.assertEqual(differs(rawi, ref, choice=choice), set(), ref)
        with _lose(tag):
            self.assertTrue(any(differs(rawi, ref, choice=choice) for ref in refs), refs)

    def test_never_mumal(self):
        """The five words never tilted (wafi 142-143): without the tag, Ḥamzah's ruwāt would tilt them."""
        refs = _tagged("never_mumal")
        for ref in refs:
            self.assertEqual(differs("khalaf_an_hamzah", ref), set(), ref)
        with _lose("never_mumal"):
            self.assertTrue(any(differs("khalaf_an_hamzah", ref) for ref in refs))

    def test_the_stop_only_class(self):
        """A ى after a tanwīn is tilted at a stop only: equal where an āyah stops on one, and the stop's class lost
        differs."""
        refs = [r for r in _tagged("imala_stop:", 40)
                if any("imala_stop:" in " ".join(x.tags) for x in B.base(self._last(r)))][:4]
        self.assertTrue(refs)
        for ref in refs:
            self.assertEqual(differs("khalaf_an_hamzah", ref), set(), ref)
        with _lose("imala_stop:"):
            self.assertTrue(any(differs("khalaf_an_hamzah", ref) for ref in refs))

    @staticmethod
    def _last(ref):
        return [s for s in _words() if ":".join(s.split(":")[:2]) == ref][-1]


@spine
class Count(unittest.TestCase):
    """The ruʾūs al-āy of the eleven sūrahs by the verse count the reading follows (Passage.count): Warsh's own count
    (mushaf_data.api.RAS_COUNT). The new rules given the Kūfī count instead (the old engine keeps Warsh's), a word that
    ends an āyah in one count only changes case and differs."""

    def test_the_readings_count(self):
        from mushaf_data.cases import ELEVEN
        hit = []
        for slot in _words():
            if int(slot.split(":")[0]) not in ELEVEN:
                continue
            tags = set().union(*(x.tags for x in B.base(slot)))
            if any(t.startswith("imala:imala_ya") for t in tags) and \
                    ("ras_ay:madani2" in tags) != ("ras_ay:kufi" in tags):
                hit.append(slot)
        self.assertTrue(hit)
        refs = sorted({":".join(s.split(":")[:2]) for s in hit})[:6]
        for ref in refs:
            self.assertEqual(differs("warsh", ref), set(), ref)
        from mushaf_model import rules
        real = rules.Passage
        with mock.patch.object(rules, "Passage", lambda words, stops, count="kufi": real(words, stops)):
            st = [differs("warsh", ref) for ref in refs]
        self.assertTrue(any(st), refs)


@spine
class Decoder(unittest.TestCase):
    """The old engine writes the imālah sign after a dagger alif and takes the fatḥah off (KFGQPC writes it before the
    dagger). The decoder reads that sign as the letter's (the fatḥah's place), keeping the order; a sign after a dagger
    whose letter still has its fatḥah stays the small alif's."""

    def _word(self):
        from mushaf_model.write import IMALA, VOWEL
        for slot, w in _words().items():
            k = w.find(VOWEL["a"] + "ٰ")
            if k > 0:
                return w[:k] + "ٰ" + IMALA + w[k + 2:], w[:k] + VOWEL["a"] + "ٰ" + IMALA + w[k + 2:]
        self.fail("no dagger after a fatḥah in the spine")

    def test_sign_after_the_dagger(self):
        from mushaf_model.write import write
        old, broken = self._word()
        segs = D.decode(old)
        self.assertEqual(write(segs), old)
        j = next(j for j, s in enumerate(segs) if s.imala)
        self.assertFalse(segs[j].small)
        new = write(segs.but([s.but(order=None) for s in segs]))
        self.assertEqual(P.status(old, new), "order")
        # the broken input: the letter keeps its fatḥah, so the sign is the small alif's, and the texts differ
        bs = D.decode(broken)
        self.assertTrue(next(s for s in bs if s.imala).small)
        self.assertEqual(P.status(broken, new), "differ")


@spine
class Sites(unittest.TestCase):
    def test_imala_sites_agree(self):
        """On a sample, every imālah site is the old engine's occurrence (and the reverse)."""
        for rawi, ref in (("khalaf_an_hamzah", "2:1-60"), ("warsh", "20"), ("susi", "2:1-60"), ("duri_kisai", "53")):
            sites = []
            P.compare(_mushaf(), rawi, ref, sites=sites)
            bad = [x for x in sites if x[1] == "imala"]
            self.assertEqual(bad, [], (rawi, ref))

    def test_a_broken_find_is_seen(self):
        """A broken input: every imālah class taken off the base words; the old engine's sites are then old only."""
        sites = []
        with _lose("imala:"):
            P.compare(_mushaf(), "khalaf_an_hamzah", "2:1-20", sites=sites)
        self.assertIn("imala", {x[1] for x in sites})


@spine
class StopMadd(unittest.TestCase):
    """The munfaṣil before the next āyah's hamzah is written on an āyah's last word read at a stop, as KFGQPC writes the
    waṣl form there (rules.find_munfasil). The old engine keeps the spine's sign whatever the rāwī's munfaṣil:
    fault:stop_madd where the rāwī's is qaṣr. A broken value for a rāwī whose sign the old text rightly has is still a
    plain difference."""

    def _refs(self):
        from mushaf_model.rules import last_sounding
        out = []
        for slot, w in _words().items():
            s, a, k = slot.split(":")
            segs = D.decode(w)
            j = last_sounding(segs)
            if j is not None and segs[j].madd and segs[j].hamzah is None and P._next_hamzah(slot) \
                    and not any(x.startswith(f"{s}:{a}:") for x in [self._next(slot)]):
                out.append(f"{s}:{a}")
            if len(out) >= 3:
                break
        self.assertTrue(out)
        return out

    @staticmethod
    def _next(slot):
        order = list(_words())
        return order[order.index(slot) + 1]

    def test_fault_and_broken(self):
        refs = self._refs()
        st = [v for r in refs for s, v, *_ in P.compare(_mushaf(), "qalun", r) if s == self._last(r)]
        self.assertIn("fault:stop_madd", st)
        for r in refs:
            self.assertEqual(differs("hafs", r), set(), r)
        broken = [v for r in refs for s, v, *_ in P.compare(_mushaf(), "hafs", r, tamper=tamper({"munfasil"}, "qasr"))
                  if s == self._last(r)]
        self.assertIn("differ", broken)
        self.assertNotIn("fault:stop_madd", broken)

    @staticmethod
    def _last(ref):
        return [s for s in _words() if ":".join(s.split(":")[:2]) == ref][-1]


def warm() -> None:
    """As test_model_hamz.warm, for the cases here (tools/test.py calls it before forking the model modules)."""
    warm_places([(rawi, keys, value) for keys, rawi, value in Rules.CASES]
                + [(rawi, keys, value) for _, rawi, keys, value, _ in BrokenInputs.LOST])


class Source(unittest.TestCase):
    def test_rules_name_no_rawi_and_no_place(self):
        import inspect
        from mushaf_model import imala
        self.assertEqual(offences(inspect.getsource(imala)), [])


if __name__ == "__main__":
    unittest.main()
