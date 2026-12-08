"""The idghām stratum and the word-shape leftovers of the new model (mushaf_model/idgham.py, shape.py;
docs/usul-model.md §5.3 (a), (c), §8 "Idghām stratum").

The full proof is `python3 tools/model_parity.py`. Here, for each rule, places where the old engine applies it (found
from the old engine's own occurrences, never typed), the new pipeline equal there, and a broken parameter or a broken
input that the comparison catches. No Arabic and no place is typed here.
"""
import unittest
from unittest import mock

from mushaf_model import base as B
from mushaf_model import idgham as I
from tests.test_model_hamz import case_name, differs, offences, places, warm_places
from tests.test_model_rules import _mushaf, one_test_per_case, spine, tamper
from tools import model_parity as P


@spine
@one_test_per_case("CASES", "test_equal_and_broken", case_name)
class Rules(unittest.TestCase):
    """Each rule where the old engine applies it: equal, and a broken value differs (a test per case)."""

    CASES = [  # (rule's keys, rāwī, the broken value, the default value looked for: None = not the first wajh)
        (("idgham_kabir",), "susi", "izhar", "idgham"),
        (("idgham_kabir_mim",), "susi", "izhar", "ikhfa_mim"),
        (("idgham_kabir_word",), "susi", "izhar", "idgham"),
        (("idgham_saghir_word",), "duri_abuamr", "izhar", "idgham"),
        (("idgham_ghunna",), "khalaf_an_hamzah", "ghunna", None),
        (("iltiqa_sakinayn",), "qalun", "kasr", None),
        (("ha_jam_sakin_yaa", "ha_jam_sakin_kasra"), "khalaf_an_hamzah", "kasr_ha", None),
        (("mim_jam_sakin",), "duri_abuamr", "damm_mim", None),
        (("ha_jam_yaa",), "khalaf_an_hamzah", "kasr_ha", None),
        (("ha_jam_yaqub",), "ruways", "kasr_ha", None),
        (("ya_zaida_listed",), "ruways", "dropped", None),
    ]

    def _test_equal_and_broken(self, keys, rawi, broken, value):
        refs = places(rawi, keys, value)
        for ref in refs:
            self.assertEqual(differs(rawi, ref), set(), ref)
        self.assertTrue(any(differs(rawi, ref, t=tamper(set(keys), broken)) for ref in refs), refs)


@spine
class Dabt(unittest.TestCase):
    """The ḍabṭ of the nūn sākinah and tanwīn is written by the rule from the next word's first letter (base words
    carry it neutral): Ḥafṣ's spine comes back, and a broken rule or a lost tag does not give it."""

    def test_a_broken_class_is_seen(self):
        with mock.patch.object(I, "next_class", lambda n: "izhar"):
            self.assertTrue(P.part_hafs([2])["bad"])

    def test_the_basmalah_tag(self):
        """Without before_basmalah a sūrah's last tanwīn reads the next sūrah's first letter, not the basmalah's bāʾ."""
        real = B.base

        def lost(slot):
            w = real(slot)
            return w.but([s.but(tags=s.tags - {"before_basmalah"}) for s in w])
        with mock.patch.object(B, "base", lost):
            self.assertTrue(P.part_hafs([112, 113])["bad"])

    def test_naql_leaves_the_tanwin_closed(self):
        """Warsh's naql into a tanwīn: the next word's first letter is the hamzah's seat, so the tanwīn keeps the ḍabṭ
        of a hamzah (the old engine left it as it was). Read as any other alif, it would open."""
        refs = places("warsh", ("naql_word",), "naql")
        for ref in refs:
            self.assertEqual(differs("warsh", ref), set(), ref)
        real = I.next_class
        with mock.patch.object(I, "next_class", lambda n: real(n.but(tags=frozenset())) if n is not None else real(n)):
            self.assertTrue(any(differs("warsh", ref) for ref in refs))


@spine
class Order(unittest.TestCase):
    def test_kept_yaa_before_the_idgham(self):
        """A kept yāʾ zāʾidah (stratum a) ends the word, so al-Sūsī's idghām kabīr (stratum c) does not merge the
        letter before it into the next word; dropped, that letter meets the next word and may merge."""
        for ref in places("susi", ("ya_zaida_listed",), None, n=20):
            if differs("susi", ref, t=tamper({"ya_zaida_listed"}, "dropped")) and not differs("susi", ref):
                return
        self.fail("no place where the kept yāʾ matters")


@spine
class Faults(unittest.TestCase):
    def _fault_place(self):
        for ref in places("khalaf_an_hamzah", ("idgham_ghunna",), None, n=6):
            st = {s: v for s, v, *_ in P.compare(_mushaf(), "khalaf_an_hamzah", ref)}
            hit = [s for s, v in st.items() if v == "fault:ghunna_alif"]
            if hit:
                return ref, hit[0]
        self.fail("no fault:ghunna_alif place")

    def test_ghunna_alif(self):
        """The wāw or yāʾ after a fatḥ tanwīn and its alif: Khalaf's idghām without ghunnah (wafi 138) doubles it, the
        old detector misses it; under its heading. A rāwī with ghunnah given bila_ghunna there is a plain difference."""
        ref, slot = self._fault_place()
        st = {s: v for s, v, *_ in P.compare(_mushaf(), "khallad", ref, tamper=tamper({"idgham_ghunna"}, "bila_ghunna"))}
        self.assertEqual(st[slot], "differ")


    def test_dabt(self):
        """The ḍabṭ before a next letter the reading changed (or a farsh text typed with Ḥafṣ's): the old text breaks
        the nūn sākinah's rules against its own neighbour, the new keeps them; under its heading. A broken ḍabṭ rule
        (the iqlāb before a throat letter, the iẓhār before the rest) is a plain difference."""
        for sura in range(114, 0, -1):
            st = {s: v for s, v, *_ in P.compare(_mushaf(), "qalun", str(sura))}
            hit = [s for s, v in st.items() if v == "fault:dabt"]
            if hit:
                break
        else:
            self.fail("no fault:dabt place")
        real = I.next_class
        with mock.patch.object(I, "next_class", lambda n: "iqlab" if real(n) == "izhar" else "izhar"):
            st = {s: v for s, v, *_ in P.compare(_mushaf(), "qalun", str(sura))}
        self.assertNotIn("fault:dabt", [st[s] for s in hit])
        self.assertIn("differ", [st[s] for s in hit])


def warm() -> None:
    """As test_model_hamz.warm, for the places looked up here (tools/test.py calls it before forking the model
    modules)."""
    warm_places([(rawi, keys, value) for keys, rawi, _, value in Rules.CASES]
                + [("warsh", ("naql_word",), "naql"), ("susi", ("ya_zaida_listed",), None, None, 20),
                   ("khalaf_an_hamzah", ("idgham_ghunna",), None, None, 6)])


@spine
class Sites(unittest.TestCase):
    def test_idgham_sites_agree(self):
        """On a sample, every idghām and shape rule's site is the old engine's occurrence, but where an earlier rule
        changed the word («after R»)."""
        mine = {"idgham_kabir", "idgham_kabir_word", "idgham_saghir_word", "ghunna", "iltiqa", "ha_jam", "ya_zaida"}
        for rawi, ref in (("susi", "2:1-40"), ("khalaf_an_hamzah", "2:1-40"), ("ruways", "2:1-40")):
            sites = []
            P.compare(_mushaf(), rawi, ref, sites=sites)
            bad = [x for x in sites if x[1] in mine and " after " not in x[2] and x[1] != "ghunna"]
            self.assertEqual(bad, [], (rawi, ref))

    def test_a_broken_find_is_seen(self):
        """A broken input: every vowel taken off the words' last letters; the old engine has idghām kabīr sites the new
        rule then misses."""
        real = B.base

        def broken(slot):
            w = real(slot)
            return w.but(list(w[:-1]) + [w[-1].but(vowel=None, tanwin=None)]) if w else w
        sites = []
        with mock.patch.object(B, "base", broken):
            P.compare(_mushaf(), "susi", "2:1-10", sites=sites)
        self.assertIn("idgham_kabir", {x[1] for x in sites})


class Source(unittest.TestCase):
    def test_rules_name_no_rawi_and_no_place(self):
        import inspect
        from mushaf_model import idgham, shape
        for mod in (idgham, shape):
            with self.subTest(mod=mod.__name__):
                self.assertEqual(offences(inspect.getsource(mod)), [])


if __name__ == "__main__":
    unittest.main()
