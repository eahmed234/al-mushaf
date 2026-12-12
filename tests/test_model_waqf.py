"""The waqf stratum of the model (mushaf_model/waqf.py; docs/usul-model.md §6, §8 "Waqf of Ḥamzah"): the form sets of §6
(merging, the product within one madhhab, the options), the initial hamzah after a sākin, and al-Murādī's masāʾil as
(place, count), read from the pages (muradi 185-233). No Arabic is typed here: words come from the spine by slot.
"""
import unittest
from functools import lru_cache
from unittest import mock

from mushaf_model import waqf as Q
from tests.test_model_hamz import offences
from tests.test_model_rules import one_test_per_case, spine


@lru_cache(maxsize=1)
def _order() -> tuple:
    from mushaf_model.sources import words
    order = list(words())
    return order, {s: k for k, s in enumerate(order)}


def _prev_slot(slot: str):
    """The spine word before `slot` in its sūrah (the word read joined to it), or None at a sūrah's start."""
    order, pos = _order()
    k = pos.get(slot)
    if not k or order[k - 1].split(":")[0] != slot.split(":")[0]:
        return None
    return order[k - 1]


def _rawi_word(rawi: str, slot: str):
    """The word at `slot` as the rāwī reads it, before any rule: the variant of his farsh text's group where he has one,
    else the base word."""
    from mushaf_model.base import base
    from mushaf_model.span import read
    from mushaf_model.variants import for_rawi, lookup
    if not for_rawi(rawi, slot):
        return base(slot)
    sub = read(rawi, ":".join(slot.split(":")[:2])).sub
    if slot in sub and sub[slot][0]:
        v = lookup(slot, sub[slot][2]) if sub[slot][2] else None
        return v.segments() if v is not None else None
    return base(slot)


def _strata_a_to_e(rawi: str, slots: list, words: list, stops: set) -> None:
    """The rāwī's strata a-e over the words, with his first value at every site."""
    from mushaf_model.rules import RULES, Passage, run
    from mushaf_model.statements import Params
    run(Passage(words, stops), Params(rawi, slots, {}, words=words), [r for r in RULES if r.stratum != "f"])


# --- the form sets of §6 -----------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def stopped(slot: str, rawi: str):
    """The word at `slot` as the rāwī reads it at a stop, before the waqf stratum: his farsh text's variant where he has
    one (mushaf_model.variants), else the base word, through strata a-e with his values."""
    w = _rawi_word(rawi, slot)
    if w is not None:
        _strata_a_to_e(rawi, [slot], [w], {0})
    return w


def scope(rawi: str) -> str:
    from mushaf_model.statements import load
    return load().values(rawi, "waqf_hamz", "")[0]   # (the waqf_hamz statement)


@spine
class Forms(unittest.TestCase):
    def test_merging(self):
        """A final hamzah after an alif with no image in the rasm: its ḥadhf (rasmī) sounds as the ibdāl with madd or
        qaṣr and is merged into those results (muradi 225); five results (muradi 221). Without merging there would be
        seven."""
        w = stopped("2:13:12", "khalaf_an_hamzah")
        rs = Q.forms(w, "all")
        self.assertEqual(len(rs), 5)
        merged = [r for r in rs if {d.takhfif for ds in r.derivations for d in ds} == {"ibdal", "hadhf"}]
        self.assertEqual(len(merged), 2)
        self.assertEqual(sum(len(r.derivations) for r in rs), 7)
        self.assertEqual(rs[0].labels, ["ibdal_madd"])

    def test_within_one_madhhab(self):
        """هؤلاء for Ḥamzah: 15 on the qiyās and 4 on the rasm, 19 (muradi 225); the mixed product 25 (muradi 226); Hishām
        5 (muradi 225). The rasm's 4 read the first hamzah as its wāw, a medial hamzah after an alif: option
        rasm_letter (wafi 119; 2026-12-08), so 15 by default."""
        w = stopped("2:31:12", "khalaf_an_hamzah")
        self.assertEqual(Q.count(w, "all"), 15)
        self.assertEqual(Q.count(w, "all", rasm_letter=True), 19)
        self.assertEqual(Q.count(w, "all", mixed=True, rasm_letter=True), 25)
        self.assertEqual(Q.count(stopped("2:31:12", "hisham"), "final"), 5)
        for r in Q.forms(w, "all", rasm_letter=True):
            for ds in r.derivations:
                self.assertFalse({d.madhhab for d in ds} >= {"q", "r"}, ds)

    def test_extra_length(self):
        """جزاؤا: 13 with three lengths (his poem, muradi 223-224), 15 with the madd for the sākin (muradi 222)."""
        w = stopped("5:29:12", "khalaf_an_hamzah")
        self.assertEqual(Q.count(w, "all"), 13)
        self.assertEqual(Q.count(w, "all", extra_length=True), 15)

    def test_rawm_has_no_tawassut(self):
        """Rawm takes the sukūn away, so no tawassuṭ with it (muradi 207-208, 222); a broken table that allowed it adds
        results."""
        w = stopped("5:29:12", "khalaf_an_hamzah")
        for r in Q.forms(w, "all"):
            for ds in r.derivations:
                self.assertFalse(any(d.mode == "rawm" and d.length == "tawassut" for d in ds))
        with mock.patch.dict(Q.LENGTHS, {"rawm": ("madd", "tawassut", "qasr")}):
            self.assertGreater(Q.count(w, "all"), 13)

    def test_nothing_to_change(self):
        """A word with no hamzah after its first letter, or Hishām's medial one: one result, the word itself."""
        w = stopped("2:14:16", "hisham")
        rs = Q.forms(w, "final")
        self.assertEqual(len(rs), 1)
        self.assertEqual(rs[0].derivations, [()])
        self.assertEqual(rs[0].labels, ["tahqiq"])


# --- al-Murādī's masāʾil (muradi 185-233) ------------------------------------------------------------------------------
# (n, page, slot, rāwī, options, the book's count of the stop on the word, the model's count with no option, its count
# with `options`, note). `options` are the ones the page's count takes (mushaf_model.waqf.OPTIONS: a derivation the book
# gives with a reservation, off by default); where even with them the model's count is not the book's (`DIFFER`), the
# model's is recorded and the note says what the page derives that the model does not; the code is not bent to the
# book. «× w»: the book's count multiplies a waṣl choice on an earlier hamzah (sakt, naql: muradi 207, 224, 232), the
# relation layer's (§6 step 5, not built): the count here is the book's divided by it.

MASAIL = [
    (5, 190, "4:92:30", "khalaf_an_hamzah", {}, 3, 3, 3, "marfūʿ: ibdāl × iskān, rawm, ishmām on the nūn"),
    (5, 190, "9:10:4", "khalaf_an_hamzah", {}, 2, 2, 2, "majrūr: ibdāl × iskān, rawm"),
    (9, 193, "6:10:2", "khalaf_an_hamzah", {}, 1, 1, 1, "one sound by three routes"),
    (10, 194, "6:67:2", "khalaf_an_hamzah", {}, 2, 2, 2, "ibdāl alif; tas-hīl with rawm"),
    (11, 194, "16:5:5", "khalaf_an_hamzah", {}, 3, 3, 3, "naql × three modes; ḥadhf merges (forms listed, no number)"),
    (17, 203, "9:98:13", "khalaf_an_hamzah", {}, 4, 4, 4, "majrūr: naql and idghām × iskān, rawm"),
    (18, 203, "2:178:20", "khalaf_an_hamzah", {}, 6, 6, 6, "marfūʿ: naql and idghām × three modes"),
    (18, 204, "2:20:24", "khalaf_an_hamzah", {}, 4, 4, 4, "majrūr"),
    (19, 204, "2:22:11", "khalaf_an_hamzah", {}, 2, 2, 2, "tas-hīl with madd or qaṣr (forms listed)"),
    (21, 206, "4:23:37", "khalaf_an_hamzah", {"rasm_letter": True}, 12, 6, 12,
     "tas-hīl or the rasm yāʾ × two lengths × three modes; the rasm yāʾ an option since 2026-12-08 (wafi 119)"),
    (23, 209, "5:18:7", "khalaf_an_hamzah", {"rasm_letter": True}, 24, 12, 24,
     "2 × 4 × three modes on the hāʾ; the rasm wāw of the second an option (wafi 119)"),
    (26, 223, "5:29:12", "khalaf_an_hamzah", {}, 13, 13, 13, "his poem: three lengths"),
    (26, 222, "5:29:12", "khalaf_an_hamzah", {"extra_length": True}, 15, 13, 15, "four lengths"),
    (27, 224, "10:15:24", "khalaf_an_hamzah", {}, 10, 10, 10, ""),
    (27, 224, "10:15:24", "khalaf_an_hamzah", {"extra_length": True}, 11, 10, 11, ""),
    (27, 224, "20:130:14", "khalaf_an_hamzah", {}, 10, 10, 10, "30 × w 3 (naql, sakt, neither on the first hamzah)"),
    (28, 225, "2:31:12", "khalaf_an_hamzah", {"rasm_letter": True}, 19, 15, 19,
     "within one madhhab: 15 + 4, the 4 on the rasm wāw of the first hamzah (an option: wafi 119)"),
    (28, 226, "2:31:12", "khalaf_an_hamzah", {"mixed": True, "rasm_letter": True}, 25, 15, 25,
     "the mixed product: 5 × 5"),
    (28, 225, "2:31:12", "hisham", {}, 5, 5, 5, "ḥadhf merges"),
    # the twelve the model lacked before 2026-12-08 (docs/history-usul-model.md, "Waqf of Ḥamzah", the masāʾil)
    (1, 185, "19:74:9", "khalaf_an_hamzah", {}, 3, 3, 3, "ibdāl; idghām after it; the rasm's ḥadhf: all from the qaṣīd"),
    (2, 186, "17:60:10", "khalaf_an_hamzah", {}, 3, 3, 3, "the same; the idghām of the wāw into the yāʾ by wafi 117 "
                                                          "(muradi 186: outside the qaṣīd)"),
    (3, 187, "18:10:12", "khalaf_an_hamzah", {"tahqiq_sakin": True}, 2, 1, 2, "taḥqīq: outside the qaṣīd"),
    (12, 195, "2:67:13", "khalaf_an_hamzah", {}, 2, 2, 2, "naql; the rasm wāw (the nāẓim's choice); on his own farsh word"),
    (13, 199, "3:174:8", "khalaf_an_hamzah", {}, 8, 8, 8, "naql × modes, madd or qaṣr with iskān and ishmām; idghām × modes"),
    (14, 199, "24:35:28", "khalaf_an_hamzah", {}, 8, 8, 8, "the same, of the yāʾ"),
    (20, 205, "4:142:13", "khalaf_an_hamzah", {"next_letter_image": True}, 12, 6, 12,
     "tas-hīl, or the wāw as the hamzah's image, × the alif's two lengths × the three of the stop"),
    (22, 208, "8:34:15", "khalaf_an_hamzah", {"rasm_letter": True}, 20, 6, 12,
     "60 × w 3; the rasm wāw an option (wafi 119); the view that the hamzah has no image (ḥadhf, three lengths with "
     "iskān and ishmām, two with rawm: 8) is not derived: muradi 209 refuses it in 5:18's word, the same class, so it "
     "is the word's rasm, not the class's"),
    (24, 218, "26:61:2", "khalaf_an_hamzah", {}, 5, 5, 5, "tas-hīl with madd or qaṣr (the alif restored); the alif's "
                                                          "three lengths (the rasm)"),
    (24, 217, "26:61:2", "hisham", {}, 4, 4, 4, "taḥqīq (medial on the qiyās); the alif's three lengths (the rasm)"),
    (25, 220, "17:83:6", "khalaf_an_hamzah", {}, 4, 2, 2, "tas-hīl (the alif restored); on the rasm the alif with "
                                                         "madd, qaṣr and tawassuṭ, where the model has the ibdāl alone"),
    (29, 227, "60:4:14", "khalaf_an_hamzah", {}, 16, 13, 13, "5 on the qiyās and 8 on the rasm agree; the second rasm "
                                                            "hypothesis (the wāw the first hamzah's image, the alif "
                                                            "the second's: 3) needs both hamzahs read together"),
    (30, 231, "2:14:16", "khalaf_an_hamzah", {"next_letter_image": True, "hadhf_kasr": True, "akhfash_tashil": True},
     16, 9, 16, "tas-hīl, tas-hīl kal-yāʾ, ibdāl yāʾ; ḥadhf with ḍamm or kasr, the wāw as image; × 3, kasr × 1"),
    (32, 232, "3:15:2", "khalaf_an_hamzah", {"akhfash_tashil": True, "rasm_letter": True}, 9, 4, 9,
     "27 × w 3: taḥqīq, tas-hīl, the rasm wāw × tas-hīl kal-wāw, kal-yāʾ, ibdāl yāʾ"),
]
DIFFER = {("8:34:15", "khalaf_an_hamzah"), ("17:83:6", "khalaf_an_hamzah"), ("60:4:14", "khalaf_an_hamzah")}


@spine
@one_test_per_case("MASAIL", "test_masalah", lambda case: f"{case[0]}_{case[2].replace(':', '_')}_{case[3]}"
                   + ("_" + "_".join(case[4]) if case[4] else ""))
class Masail(unittest.TestCase):
    """The count of the stop on the word (Q.count: each distinct result × the stop's own modes and madd ʿāriḍ) at each
    masʾalah's place, with no option and with the options its page takes; the latter is the book's count but in
    `DIFFER`."""

    MASAIL = MASAIL

    def _test_masalah(self, n, page, slot, rawi, options, book, default, with_options, note):
        w = stopped(slot, rawi)
        self.assertEqual(Q.count(w, scope(rawi)), default, (n, page, book, note))
        self.assertEqual(Q.count(w, scope(rawi), **options), with_options, (n, page, book, options, note))
        self.assertEqual(with_options == book, (slot, rawi) not in DIFFER, (n, page, book, note))

    def test_most_agree(self):
        """Of 33 entries, 30 reach the book's count with their page's options, 20 with none (23 before the rasm letter
        after an alif became an option, 2026-12-08)."""
        self.assertEqual(len(self.MASAIL), 33)
        self.assertEqual(sum(c[5] == c[7] for c in self.MASAIL), 30)
        self.assertEqual(sum(c[5] == c[6] for c in self.MASAIL), 20)


# --- the derivations added from the masāʾil, each as a class -------------------------------------------------------------
# (the start of its `Derivation.new`, the option it is behind or None for a default one, a masʾalah's slot, rāwī).
# Each is checked on its masʾalah's word: present by default iff it is a default one, present with its option, and
# taken away (a broken derive) the count with the options changes. The words of each class over the spine are counted
# in docs/history-usul-model.md ("Waqf of Ḥamzah").

ADDED = [
    ("idghām after the ibdāl", None, "19:74:9", "khalaf_an_hamzah"),
    ("the wāw of the ibdāl merged into a yāʾ", None, "17:60:10", "khalaf_an_hamzah"),
    ("ḥadhf of a sākin hamzah with no image", None, "19:74:9", "khalaf_an_hamzah"),
    ("taḥqīq of a final hamzah sākin", "tahqiq_sakin", "18:10:12", "khalaf_an_hamzah"),
    ("the rasm letter of a hamzah after a sākin", None, "2:67:13", "khalaf_an_hamzah"),
    ("madd of the madd letter with naql", None, "3:174:8", "khalaf_an_hamzah"),
    (Q.ALIF_RESTORED, None, "26:61:2", "khalaf_an_hamzah"),
    (Q.ALIF_RESTORED, None, "26:61:2", "hisham"),
    ("the wāw after the hamzah as its image", "next_letter_image", "4:142:13", "khalaf_an_hamzah"),
    ("the wāw after the hamzah as its image", "next_letter_image", "2:14:16", "khalaf_an_hamzah"),
    ("ḥadhf keeping the kasrah", "hadhf_kasr", "2:14:16", "khalaf_an_hamzah"),
    ("tas-hīl toward the letter of the vowel before", "akhfash_tashil", "2:14:16", "khalaf_an_hamzah"),
    ("taḥqīq after the hamzah of istifhām", None, "3:15:2", "khalaf_an_hamzah"),
    ("the rasm letter of a medial hamzah after a vowel", "rasm_letter", "3:15:2", "khalaf_an_hamzah"),
    ("the rasm letter of a medial hamzah after an alif", "rasm_letter", "4:23:37", "khalaf_an_hamzah"),
    ("the rasm letter of a medial hamzah after an alif", "rasm_letter", "5:18:7", "khalaf_an_hamzah"),
]


def _has(w, rawi, prefix, **opts) -> bool:
    return any(d.new and d.new.startswith(prefix)
               for r in Q.forms(w, scope(rawi), **opts) for ds in r.derivations for d in ds)


@spine
@one_test_per_case("ADDED", "test_added", lambda case: f"{ADDED.index(case):02}_{case[1] or 'default'}_"
                   f"{case[2].replace(':', '_')}_{case[3]}")
class Added(unittest.TestCase):
    ADDED = ADDED

    def _test_added(self, prefix, option, slot, rawi):
        w = stopped(slot, rawi)
        self.assertEqual(_has(w, rawi, prefix), option is None, (prefix, "default" if option is None else option))
        opts = {option: True} if option else {}
        self.assertTrue(_has(w, rawi, prefix, **opts))
        every = {k: True for k in Q.OPTIONS if k != "mixed"}
        real = Q.derive

        def broken(segs, hz, extra_length=False, **o):   # the derivation taken away
            return [d for d in real(segs, hz, extra_length, **o) if not (d.new and d.new.startswith(prefix))]
        with mock.patch.object(Q, "derive", broken):
            less = Q.count(w, scope(rawi), **every)
        self.assertLess(less, Q.count(w, scope(rawi), **every), prefix)


class Options(unittest.TestCase):
    def test_off_by_default_and_named(self):
        """Every option is off unless asked (no keyword: the same as each one False), and a name not in OPTIONS is
        refused (a misspelt option would otherwise be silently off)."""
        import inspect
        for f in (Q.combos, Q.forms, Q.count):
            for name, prm in inspect.signature(f).parameters.items():
                if name in Q.OPTIONS:
                    self.assertIs(prm.default, False, (f.__name__, name))
        hz = Q.Hamzah(1, "final", None, "a", None)
        with self.assertRaises(ValueError):
            Q.derive([], hz, tahqiq_sakn=True)


@spine
class RawisOwnWord(unittest.TestCase):
    """The forms (and the oracle's input) are taken on the word as the rāwī reads it: at 2:67:13 his farsh text has a
    hamzah Ḥafṣ's word lacks. The broken input, Ḥafṣ's base word through his strata, has no hamzah to change there."""

    def test_farsh_word(self):
        from mushaf_model.base import base
        self.assertTrue(Q.spots(stopped("2:67:13", "khalaf_an_hamzah"), "all"))
        self.assertFalse(Q.spots(base("2:67:13"), "all"))


def joined(slot: str, rawi: str):
    """(the word before, the word) as the rāwī reads them joined, with a stop after the word, through strata a-e."""
    ps = _prev_slot(slot)
    prev, w = _rawi_word(rawi, ps), _rawi_word(rawi, slot)
    _strata_a_to_e(rawi, [ps, slot], [prev, w], {1})
    return prev, w


@lru_cache(maxsize=None)
def _initial_slots(rawi: str = "khalaf_an_hamzah") -> tuple:
    """(a word of sūrah 2 opening with a hamzah after a sākin, with no other hamzah; one after the mīm al-jamʿ)."""
    from mushaf_data.spine import words
    from mushaf_model.hamz import _opens_with_hamzah, _sakin_end
    plain = after_mim = None
    for slot in words():
        if not slot.startswith("2:") or _prev_slot(slot) is None:
            continue
        prev, w = joined(slot, rawi)
        if not w or not _opens_with_hamzah(w):
            continue
        j = _sakin_end(prev)
        if j is None:
            continue
        if "mim_jam" in prev[j].tags:
            after_mim = after_mim or slot
        elif plain is None and not any(Q._is_hamzah(c) for c in Q.clusters(w)[1:]):
            plain = slot
        if plain and after_mim:
            return plain, after_mim
    raise AssertionError("no such words in sūrah 2")


@spine
class Initial(unittest.TestCase):
    """The stop on a word opening with a hamzah after the sākin that ends the word before (wafi 105-107; budur 21; muradi
    72-73): taḥqīq (with or without the sakt as in waṣl: the sakt_mafsul site's) and naql, both default, taḥqīq first;
    only read joined to the word before, only for a reader who changes the medial hamzah; not after the mīm al-jamʿ (wafi
    105 n. 1)."""

    def test_two_default_forms(self):
        slot, _ = _initial_slots()
        prev, w = joined(slot, "khalaf_an_hamzah")
        hz = Q.spots(w, "all", prev)
        self.assertEqual([h.position for h in hz], ["initial"])
        ds = Q.derive(w, hz[0])
        self.assertEqual([d.takhfif for d in ds], ["tahqiq", "naql"])
        rs = Q.forms(w, "all", prev=prev)
        self.assertEqual(len(rs), 2)
        self.assertEqual(rs[0].segments, list(w))                 # taḥqīq first: the word unchanged
        self.assertNotEqual(rs[1].segments, list(w))
        self.assertEqual(rs[1].labels, ["naql+tahqiq"])            # (the label of the form)

    def test_not_without_the_word_before_nor_for_the_final_hamzah_only(self):
        slot, _ = _initial_slots()
        prev, w = joined(slot, "khalaf_an_hamzah")
        self.assertEqual(Q.spots(w, "all"), [])                    # after a stop: nothing read joined
        self.assertEqual(Q.spots(w, "final", prev), [])            # (Hishām's scope)

    def test_not_after_mim_jam(self):
        _, slot = _initial_slots()
        prev, w = joined(slot, "khalaf_an_hamzah")
        self.assertNotIn("initial", [h.position for h in Q.spots(w, "all", prev)])


class Source(unittest.TestCase):
    def test_waqf_rules_name_no_rawi_and_no_place(self):
        import inspect
        self.assertEqual(offences(inspect.getsource(Q)), [])


if __name__ == "__main__":
    unittest.main()
