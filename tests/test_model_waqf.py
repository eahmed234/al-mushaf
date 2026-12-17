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


def order(rawi: str) -> str:
    from mushaf_model.statements import load
    return load().values(rawi, "waqf_zaid_order", "")[0]   # (the waqf_zaid_order statement)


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
    (24, 218, "26:61:2", "khalaf_an_hamzah", {}, 5, 2, 2, "tas-hīl with madd or qaṣr (the alif read: the hamzah "
                                                          "medial); the alif's three lengths on the rasm are not read "
                                                          "(budur 232: tas-hīl with madd and qaṣr)"),
    (24, 217, "26:61:2", "hisham", {}, 4, 1, 1, "taḥqīq (medial); the rasm's ibdāl is not read (budur 232 gives "
                                               "Hishām nothing; the Ibn ʿĀmir print has no stop note)"),
    (25, 220, "17:83:6", "khalaf_an_hamzah", {}, 4, 1, 1, "tas-hīl (the alif read); the rasm's alif with three "
                                                         "lengths is not read (budur 188: tas-hīl only)"),
    (29, 227, "60:4:14", "khalaf_an_hamzah", {}, 16, 13, 13, "5 on the qiyās and 8 on the rasm agree; the second rasm "
                                                            "hypothesis (the wāw the first hamzah's image, the alif "
                                                            "the second's: 3) needs both hamzahs read together"),
    (30, 231, "2:14:16", "khalaf_an_hamzah", {"next_letter_image": True, "hadhf_kasr": True, "akhfash_tashil": True},
     16, 9, 16, "tas-hīl, tas-hīl kal-yāʾ, ibdāl yāʾ; ḥadhf with ḍamm or kasr, the wāw as image; × 3, kasr × 1"),
    (32, 232, "3:15:2", "khalaf_an_hamzah", {"akhfash_tashil": True, "rasm_letter": True}, 9, 4, 9,
     "27 × w 3: taḥqīq, tas-hīl, the rasm wāw × tas-hīl kal-wāw, kal-yāʾ, ibdāl yāʾ"),
]
DIFFER = {("8:34:15", "khalaf_an_hamzah"), ("17:83:6", "khalaf_an_hamzah"), ("60:4:14", "khalaf_an_hamzah"),
          ("26:61:2", "khalaf_an_hamzah"), ("26:61:2", "hisham")}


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
        """Of 33 entries, 28 reach the book's count with their page's options, 18 with none (23 before the rasm letter
        after an alif became an option, 2026-12-08; 30 and 20 before the read final alif made the hamzah medial,
        2026-12-16: al-Murādī's rasm branches of تراءى are not read, budur 232)."""
        self.assertEqual(len(self.MASAIL), 33)
        self.assertEqual(sum(c[5] == c[7] for c in self.MASAIL), 28)
        self.assertEqual(sum(c[5] == c[6] for c in self.MASAIL), 18)


# --- the derivations added from the masāʾil, each as a class -------------------------------------------------------------
# (the start of its `Derivation.new`, the option it is behind or None for a default one, a masʾalah's slot, rāwī).
# Each is checked on its masʾalah's word: present by default iff it is a default one, present with its option, and
# taken away (a broken derive) the count with the options changes. The words of each class over the spine are counted
# in docs/history-usul-model.md ("Waqf of Ḥamzah").

ADDED = [
    ("idghām after the ibdāl", None, "19:74:9", "khalaf_an_hamzah"),
    ("ḥadhf of a sākin hamzah with no image", None, "19:74:9", "khalaf_an_hamzah"),
    ("taḥqīq of a final hamzah sākin", "tahqiq_sakin", "18:10:12", "khalaf_an_hamzah"),
    ("the rasm letter of a hamzah after a sākin", None, "2:67:13", "khalaf_an_hamzah"),
    ("madd of the madd letter with naql", None, "3:174:8", "khalaf_an_hamzah"),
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

        def broken(segs, hz, extra_length=False, order="takhfif_first", **o):   # the derivation taken away
            return [d for d in real(segs, hz, extra_length, order, **o) if not (d.new and d.new.startswith(prefix))]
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
    from mushaf_core.spine import words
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


# --- the rulings of 2026-12-12 on the stop on a hamzah (decisions.md, Reading rulings; zaid_letters.yaml) -------------

def _labels(slot: str, rawi: str = "khalaf_an_hamzah", prev=None) -> list:
    """The stop forms' labels in the engine's order (choices.stop_forms, with the word before where given)."""
    from tools.print_audit import stop_forms
    return [lab for lab, _ in stop_forms(stopped(slot, rawi), scope(rawi), rawi, prev, order(rawi))]


def _first(slot: str, rawi: str = "khalaf_an_hamzah") -> list:
    return Q.forms(stopped(slot, rawi), scope(rawi), order=order(rawi))[0].labels


def _taqdim_tahqiq(segs, hz, extra_length=False, order="takhfif_first", **o):
    """A broken derive: the taḥqīq of a hamzah after a zāʾid moved first, as before the rulings."""
    ds = REAL_DERIVE(segs, hz, extra_length, order, **o)
    return [d for d in ds if d.takhfif == "tahqiq"] + [d for d in ds if d.takhfif != "tahqiq"]


REAL_DERIVE = Q.derive


def _real_values():
    from mushaf_model.statements import Statements
    return Statements.values


REAL_VALUES = _real_values()


@spine
class ZaidTable(unittest.TestCase):
    """Letters of و ف ب ل ك س before a hamzah are zāʾid as far as data/statements/zaid_letters.yaml says (wafi 122-123;
    a root letter: wafi 122, muradi 74, 144): a hamzah after a root letter has no taḥqīq."""

    ROOT = ["2:90:1", "2:61:36", "22:45:11", "76:5:5"]   # a root letter first; after a zāʾid wāw (n 1); ك of the root

    def test_root_letter_no_tahqiq(self):
        for slot in self.ROOT:
            w = stopped(slot, "khalaf_an_hamzah")
            self.assertFalse(any(h.zaid for h in Q.spots(w, "all")), slot)
            self.assertNotIn("tahqiq", _labels(slot), slot)

    def test_the_old_guess_offers_it(self):
        """The broken input: every written candidate taken for zāʾid (the stripping of و ف ب ل ك س before the
        table) offers the kept hamzah on the root letter's word."""
        with mock.patch.object(Q, "zaid_count", lambda cls: Q._written_prefix(cls)):
            for slot in self.ROOT:
                self.assertIn("tahqiq", _labels(slot), slot)

    def test_unlisted_form_refused(self):
        w = stopped("2:90:1", "khalaf_an_hamzah")
        with mock.patch.object(Q, "zaid_table", lambda: {"prefix": {"zaid": {}, "root": {}}}):
            with self.assertRaises(Q.Unsupported):
                Q.spots(w, "all")

    def test_validator(self):
        """zaid_letters.yaml checked against the words: a candidate not listed, a count above the written letters, a
        root entry without a cite or not fewer than written, a form no word has, a madd form not listed."""
        from mushaf_model.statements import meta
        from mushaf_model.validate import candidate_forms, zaid_problems
        import copy
        forms = candidate_forms()
        table = meta("zaid_letters")
        self.assertEqual(zaid_problems(table, forms), [])
        f = Q.word_form(Q.clusters(stopped("2:90:1", "khalaf_an_hamzah")))
        g = Q.word_form(Q.clusters(stopped("2:23:9", "khalaf_an_hamzah")))
        h = Q.word_form(Q.clusters(stopped("9:37:2", "khalaf_an_hamzah")))

        def broken(fn):
            t = copy.deepcopy(table)
            fn(t)
            return zaid_problems(t, forms)
        self.assertTrue(any("not listed" in x for x in broken(lambda t: t["prefix"]["root"].pop(f))))
        self.assertTrue(any("letters are written" in x for x in broken(lambda t: t["prefix"]["zaid"].update({g: 2}))))
        self.assertTrue(any("no cite" in x for x in broken(lambda t: t["prefix"]["root"][f].pop("cite"))))
        self.assertTrue(any("not fewer" in x for x in broken(lambda t: t["prefix"]["root"][f].update(zaid=1))))
        nowhere = "\u0621" * 3
        self.assertTrue(any("no word's form" in x for x in broken(lambda t: t["prefix"]["zaid"].update({nowhere: 1}))))
        self.assertTrue(any("not listed" in x for x in broken(lambda t: t["madd"]["zaid"].remove(h))))
        self.assertEqual(zaid_problems(None, forms), ["zaid_letters.yaml: missing (read by mushaf_model/waqf.py)"])


@spine
class Rulings(unittest.TestCase):
    """Rulings 1-5 and 7 of 2026-12-12 (decisions.md): where the books differ the takhfīf is the default, the other
    reading offered after it."""

    def test_1_sakin_after_zaid(self):
        """فأتوا: the ibdāl first, then the taḥqīq (wafi 123; muradi 155)."""
        self.assertEqual(_labels("2:23:9"), ["ibdal", "tahqiq"])
        with mock.patch.object(Q, "derive", _taqdim_tahqiq):
            self.assertEqual(_labels("2:23:9")[0], "tahqiq")

    def test_1_after_hamzat_al_wasl(self):
        """The sākin hamzah after hamzat al-waṣl, the word before ending in a vowel: the ibdāl into that vowel's letter,
        then the taḥqīq (wafi 123; muradi 159-160). Read alone (no word before) there is no such class."""
        for slot, letter in (("18:96:16", "ا"), ("2:283:16", "ي"), ("9:49:4", "و")):
            prev, w = joined(slot, "khalaf_an_hamzah")
            hz = Q.spots(w, "all", prev)
            self.assertTrue(hz and hz[0].zaid, slot)
            ds = Q.derive(w, hz[0])
            self.assertEqual([(d.takhfif, d.letter) for d in ds], [("ibdal", letter), ("tahqiq", None)], slot)
            self.assertEqual(_labels(slot, prev=prev), ["ibdal", "tahqiq"], slot)
            self.assertFalse(any(h.zaid for h in Q.spots(w, "all")), slot)      # the broken input: no word before

    def test_2_idh(self):
        """يومئذ: the tas-hīl first, then the taḥqīq (wafi 116, 122 n. 1; muradi 144-145)."""
        self.assertEqual(_labels("3:167:20"), ["tashil", "tahqiq"])
        with mock.patch.object(Q, "derive", _taqdim_tahqiq):
            self.assertEqual(_labels("3:167:20")[0], "tahqiq")

    def test_3_vowelled_after_zaid(self):
        """بإذن, هؤلاء's first: Khallād the takhfīf first, the taḥqīq after (muradi 143-156; wafi 122-123; budur 45, 48);
        Khalaf the taḥqīq first (the Ḥamzah print, p. 615: decisions.md 2026-12-16), from the statement
        `waqf_zaid_order`, not a name in the rule."""
        self.assertEqual(order("khallad"), "takhfif_first")
        self.assertEqual(order("khalaf_an_hamzah"), "tahqiq_first")
        self.assertEqual(_first("2:97:10", "khallad"), ["tashil"])
        self.assertEqual(_labels("2:97:10", "khallad")[-1], "tahqiq")
        self.assertTrue(_first("2:31:12", "khallad")[0].startswith("tashil_madd+"))
        self.assertEqual(_first("2:97:10"), ["tahqiq"])
        self.assertEqual(_labels("2:97:10"), ["tahqiq", "tashil"])
        self.assertTrue(_first("2:31:12")[0].startswith("tahqiq+"))
        # (the other rulings stay as they were for Khalaf: فأتوا the ibdāl first, يومئذ the tas-hīl first; pp. 4, 72)
        self.assertEqual(_labels("2:23:9")[0], "ibdal")
        self.assertEqual(_labels("3:167:20")[0], "tashil")
        with mock.patch.object(Q, "derive", _taqdim_tahqiq):              # broken: the taḥqīq first for both
            self.assertEqual(_first("2:97:10", "khallad"), ["tahqiq"])
        from mushaf_model import statements as ST
        with mock.patch.object(ST.Statements, "values", lambda self, r, k, s, **kw: ["takhfif_first"]
                               if k == "waqf_zaid_order" else REAL_VALUES(self, r, k, s, **kw)):
            self.assertEqual(_first("2:97:10"), ["tashil"])                  # broken: the statement not read

    def test_3_order_reaches_the_offered_forms(self):
        """The rāwī's order reaches the stop forms offered (choices.of) and the stratum's default."""
        for rawi, first in (("khalaf_an_hamzah", "tahqiq"), ("khallad", "tashil")):
            C, P, k = _cut_choices("2:97:10", rawi)
            self.assertEqual(C.forms[0][0], first, rawi)
            self.assertEqual(_offered_problems("2:97:10", rawi), [], rawi)

    def test_3_not_the_article_nor_istifham(self):
        """Not named by the ruling: after the lām of the article and after the hamzah of istifhām the taḥqīq stays
        first."""
        self.assertEqual(Q.derive(stopped("2:4:10", "khalaf_an_hamzah"),
                                  Q.spots(stopped("2:4:10", "khalaf_an_hamzah"), "all")[0])[0].takhfif, "tahqiq")
        hz = Q.spots(stopped("3:15:2", "khalaf_an_hamzah"), "all")
        self.assertEqual(Q.derive(stopped("3:15:2", "khalaf_an_hamzah"), hz[0])[0].takhfif, "tahqiq")

    def test_4_zaid_madd_letter(self):
        """النسيء: the idghām first, then the naql (wafi 115; budur 145); السوء, a root wāw, keeps the naql first."""
        self.assertEqual(_labels("9:37:2"), ["idgham", "idgham_rawm", "naql", "naql_rawm"])
        self.assertEqual(_labels("3:174:8")[0], "naql")
        with mock.patch.object(Q, "madd_zaid", lambda cls: False):            # the broken input: taken for a root letter
            self.assertEqual(_labels("9:37:2")[0], "naql")

    def test_5_ruya(self):
        """الرؤيا: the ibdāl, then the wāw merged into the yāʾ as a second stop form with its label (wafi 117); رئيا's
        merge of like letters is not this ruling's and stays unlabelled."""
        self.assertEqual(_labels("17:60:10"), ["ibdal", "idgham"])
        self.assertEqual(_labels("19:74:9"), ["ibdal"])

    def test_6_rasm_waw_stays(self):
        """5:18:5 and 40:47:6: the rasm wāw of a final hamzah after an alif among the default forms (ruling 6)."""
        for slot in ("5:18:5", "40:47:6"):
            self.assertIn("rasm_madd", _labels(slot), slot)
        self.assertNotIn("rasm_madd", _labels("2:13:12"))   # (a word with no rasm wāw)

    def test_7_unequal_after_equal(self):
        """هؤلاء: the two tas-hīls with equal lengths first, the unequal pairs offered after them (budur 65; muradi 225),
        no longer refused; within the group of the first hamzah's takhfīf, which Khallād reads before its taḥqīq and
        Khalaf after it (ruling 3)."""
        unequal = ["tashil_madd+tashil_rawm_qasr", "tashil_qasr+tashil_rawm_madd"]
        labs = _labels("2:31:12")                                          # Khalaf: the taḥqīq group, then the takhfīf
        self.assertEqual(labs[-2:], unequal)
        self.assertTrue(labs[0].startswith("tahqiq+"))
        self.assertIn("tashil_madd+tashil_rawm_madd", labs[:-2])
        labs = _labels("2:31:12", "khallad")                               # Khallād: the takhfīf group first
        tq = [i for i, x in enumerate(labs) if x.startswith("tahqiq+")]
        self.assertEqual(labs[tq[0] - 2:tq[0]], unequal)
        self.assertEqual(tq, list(range(tq[0], len(labs))))
        self.assertTrue(labs[0].startswith("tashil_madd+"))
        with mock.patch.object(Q, "_unequal", lambda c: False):            # the broken input: no order by equality
            self.assertNotEqual(_labels("2:31:12")[-2:], unequal)


def _cut_choices(slot: str, rawi: str, alone: bool = False):
    """choices.of_run on the āyah of `slot` cut after it (tools/print_audit.cut): from the word before it (read joined),
    or from the word itself with `alone` (a start at that word). (Choices, its Span, the stop's index)."""
    from mushaf_model import choices as CH
    from tools import print_audit as PA
    ref = ":".join(slot.split(":")[:2])
    P0 = PA.read_span(rawi, ref)
    k = P0.slots.index(slot)
    P = PA.cut(P0, k, k if alone else max(k - 1, 0))
    ws, p, hits = CH._run(P, rawi, {})
    return CH.of_run(rawi, ref, None, {}, P, ws, p, hits), P, len(P.slots) - 1


def _untagged(segs) -> list:
    return [x.but(tags=frozenset()) for x in segs]


def _offered_problems(slot: str, rawi: str = "khalaf_an_hamzah", alone: bool = False) -> list:
    """Where the offered stop forms (Choices.forms) are not the stratum's: not the labelled forms derived with the word
    before as the waqf rules read it, the first not the default, or a label the stratum refuses or reads otherwise."""
    from mushaf_model import choices as CH
    C, P, k = _cut_choices(slot, rawi, alone)
    ws0, _, _ = CH._run(P, rawi, {})
    w, prev = C.stop_text, (ws0[k - 1] if k else None)    # (the word before as the passage's rules read it)
    want = [Q.label(tuple(d for _, d in c))
            for c in Q.combos(w, C.stop_scope, prev=prev, order=C.stop_order, **Q.ALL_OPTIONS)]
    want = list(dict.fromkeys(x for x in want if x is not None))
    out = []
    labs = [lab for lab, _ in C.forms]
    if labs != want:
        out.append(("offered", labs, want))
    if C.forms and Q.apply(w, C.forms[0][1]) != Q.forms(w, C.stop_scope, prev=prev, order=C.stop_order)[0].segments:
        out.append(("default", labs[0]))
    for lab, combo in C.forms:
        ws, _, hits = CH._run(P, rawi, {}, waqf={P.stop_word: lab}, upto_stop=False)
        if any(h.error for h in hits if h.word == k) or _untagged(ws[k]) != _untagged(Q.apply(w, combo)):
            out.append(("refused", lab))
    return out


@spine
class OfferedIsDerived(unittest.TestCase):
    """The stop forms offered (choices.stop_forms) come from the input the waqf stratum reads: the word with the word
    before it (rules.Ctx.prv, choices.word_before). Read joined: a hamzah after hamzat al-waṣl (2:283:16, 12:59:5,
    18:96:16) and a first hamzah after a sākin (2:84:2, the `initial` class)."""

    PLACES = ["2:283:16", "12:59:5", "18:96:16", "2:84:2", "2:90:1"]

    def test_offered_labels_are_the_derived_ones(self):
        for slot in self.PLACES:
            self.assertEqual(_offered_problems(slot), [], slot)
        self.assertIn("ibdal", [lab for lab, _ in _cut_choices("2:283:16", "khallad")[0].forms])
        self.assertTrue(any(lab.startswith("naql") for lab, _ in _cut_choices("2:84:2", "khalaf_an_hamzah")[0].forms))

    def test_a_start_at_the_word(self):
        """Read alone (a start at the word: no word before) the hamzah after hamzat al-waṣl keeps its old class, one
        form, and what is offered is what the stratum reads."""
        for slot in ("2:283:16", "18:96:16"):
            self.assertEqual(_offered_problems(slot, alone=True), [], slot)
            self.assertEqual([lab for lab, _ in _cut_choices(slot, "khalaf_an_hamzah", alone=True)[0].forms],
                             ["tashil"], slot)

    def test_broken_input_without_the_word_before(self):
        """The broken input: the forms offered on the word alone, as before 2026-12-16, disagree with the stratum."""
        from mushaf_model import choices as CH
        with mock.patch.object(CH, "word_before", lambda P, ws, k: None):
            for slot in ("2:283:16", "2:84:2"):
                self.assertTrue(_offered_problems(slot), slot)


@lru_cache(maxsize=1)
def _hamzah_words() -> tuple:
    """Every word the model reads that has a hamzah (the spine's and every farsh text's), decoded."""
    from mushaf_model.decode import decode
    from mushaf_model.sources import farsh_texts, words
    from mushaf_model.validate import HAMZAHS
    texts = {t for t in words().values() if set(t) & HAMZAHS} | \
        {g["text"] for e in farsh_texts().values() for g in e.get("groups") or [] if g.get("text") and set(g["text"]) & HAMZAHS}
    out = []
    for t in sorted(texts):
        try:
            out.append(decode(t))
        except Exception:   # (a text the decoder refuses is a variants.problems entry)
            continue
    return tuple(out)


def _rasm_problems(limit: int | None = None) -> list:
    """Every stop form of every hamzah word, both scopes (the final hamzah, all), alone and after a word ending in each
    vowel and in a sākin (the hamzat al-waṣl and initial classes), both orders: the forms that do not keep the rasm."""
    from mushaf_model.decode import decode
    from mushaf_model.sources import words
    prevs = [None] + [decode(words()[x]) for x in ("2:283:15", "10:79:2", "18:96:15", "2:140:13")]
    out = []
    for w in _hamzah_words()[:limit]:
        for sc in ("final", "all"):
            for pv in prevs:
                for o in Q.ORDERS if sc == "all" else Q.ORDERS[:1]:
                    out += [(w, sc, x) for x in Q.rasm_problems(w, sc, pv, o)]
    return out


@spine
class KeepsRasm(unittest.TestCase):
    """The stop form keeps the word's rasm: no rasm letter added, dropped or replaced (decisions.md, "Stop forms keep
    the rasm"; print pp. 49, 72, 111-112, 218, 300, 303). The one change listed: the alif of a fatḥ tanwīn
    (waqf.rasm_problems)."""

    def test_every_form_keeps_the_rasm(self):
        self.assertGreater(len(_hamzah_words()), 5000)
        self.assertEqual(_rasm_problems(), [])

    def test_the_signs(self):
        """10:79:3 the yāʾ seat bare with the small wāw; 2:283:16 the wāw with the small yāʾ; 18:96:16 a small alif
        where the hamzah stood on the line, on no kashida (ٱٰ), and 9:44:2 on the kashida where the rasm has one; 3:167:20 the yāʾ seat with the dot; 10:83:12 the dot below the alif; 18:58:19 and 2:67:13 the seat
        of a naql kept with the round zero (print pp. 218, 49, 303, 72, 218, 300, 10)."""
        from mushaf_model.write import write
        want = {"10:79:3": "\u0649\u08f3", "2:283:16": "\u0648\u06e7", "18:96:16": "\u0671\u0670", "9:44:2": "\u0640\u0670",
                "3:167:20": "\u064a\u06ec", "10:83:12": "\u0627\u065c"}
        for slot, sign in want.items():
            prev, w = joined(slot, "khalaf_an_hamzah")
            first = write(Q.forms(w, "all", prev=prev)[0].segments)
            self.assertIn(sign, first, slot)
        prev, w = joined("18:96:16", "khalaf_an_hamzah")
        self.assertNotIn("\u0640", write(Q.forms(w, "all", prev=prev)[0].segments), "18:96:16: a kashida added")
        # broken input: the small alif always on a kashida (the writer before 2026-12-16) is caught
        old = Q._letter
        with mock.patch.object(Q, "_letter", lambda h, letter, vowel=None: [[Q.Seg(small="alif", tatweel=True, vowel=vowel)]]
                               if letter == "ا" and not Q._seat(h) else old(h, letter, vowel)):
            self.assertIn("\u0640", write(Q.forms(w, "all", prev=prev)[0].segments))
        for slot in ("18:58:19", "2:67:13"):
            prev, w = joined(slot, "khalaf_an_hamzah")
            naql = [c for c in Q.combos(w, "all", prev=prev) if Q.label(tuple(d for _, d in c)) == "naql"][0]
            self.assertIn("\u0652", write(Q.apply(w, naql)), slot)

    def test_broken_inputs(self):
        """Broken: the letter of the ibdāl written in place of its seat (as before 2026-12-16); a naql's seat dropped;
        the eased hamzah's seat replaced by a kashida."""
        from mushaf_model.segments import Seg
        with mock.patch.object(Q, "small_on_seat", lambda seat, letter, vowel=None: [Seg(rasm=letter, vowel=vowel)]):
            self.assertTrue(_rasm_problems(400))
        with mock.patch.object(Q, "_unread", lambda h: []):
            self.assertTrue(_rasm_problems())
        real = Q._tashil
        with mock.patch.object(Q, "_tashil", lambda seat, v=None, hv=None: real(None if seat != "ا" else seat, v, hv)):
            self.assertTrue(_rasm_problems(400))


class Source(unittest.TestCase):
    def test_waqf_rules_name_no_rawi_and_no_place(self):
        import inspect
        self.assertEqual(offences(inspect.getsource(Q)), [])


if __name__ == "__main__":
    unittest.main()


# --- a final alif that is read: the hamzah before it is medial ------------------------------------------------------------
# رءا (budur 107: no stop rule; the Ḥamzah print marks its hamzah for tas-hīl at 6:76), تبوءا (budur 150: taḥqīq for all
# but Ḥamzah, who eases it at the stop), ونأى (budur 188: tas-hīl only), تراءى (budur 232: tas-hīl with madd and qaṣr);
# the medial hamzah after a fatḥah eased (wafi 116), after an alif eased (wafi 114). Hishām changes only a final hamzah
# (wafi 116), so these keep their hamzah for him.
READ_ALIF = [("6:76:5", 1), ("12:24:8", 1), ("18:53:1", 1), ("10:87:6", 1), ("17:83:6", 1), ("41:51:6", 1),
             ("26:61:2", 2)]


@spine
class ReadAlif(unittest.TestCase):
    def forms(self, slot, rawi):
        from mushaf_model.choices import stop_forms
        from mushaf_model.statements import load
        w = stopped(slot, rawi)
        return stop_forms(w, scope(rawi), rawi, None, load().values(rawi, "waqf_zaid_order", "")[0])

    def test_hisham_keeps_the_hamzah(self):
        for slot, _ in READ_ALIF:
            self.assertEqual([lab for lab, _ in self.forms(slot, "hisham")], ["tahqiq"], slot)

    def test_hamzah_eases_it_as_medial(self):
        for rawi in ("khalaf_an_hamzah", "khallad"):
            for slot, n in READ_ALIF:
                labs = [lab for lab, _ in self.forms(slot, rawi)]
                self.assertEqual(len(labs), n, (slot, rawi, labs))
                self.assertTrue(labs and all(lab and lab.startswith("tashil") for lab in labs), (slot, rawi, labs))

    def test_broken_input_the_alif_passed_over(self):
        """The rule before (a read final alif passed over, the hamzah final) gives Hishām an ibdāl and Ḥamzah more."""
        def old(cls):
            k = len(cls) - 1
            while k > 0 and (Q._plain(cls[k], "ا") or cls[k][0].small in ("waw", "ya")) and not Q._vowel(cls[k]) \
                    and not any(s.madd for s in cls[k]) and not any(s.shadda for s in cls[k]):
                k -= 1
            return k
        with mock.patch.object(Q, "_last_real", old):
            self.assertNotEqual([lab for lab, _ in self.forms("6:76:5", "hisham")], ["tahqiq"])
            self.assertFalse(all(lab.startswith("tashil") for lab, _ in self.forms("6:76:5", "khallad")))

    def test_tanwin_and_silent_alif_still_passed_over(self):
        """A fatḥ tanwīn's alif (شَيۡـًٔا 2:229, سُوٓءًا 4:110) and a silent alif (جَزَٰٓؤُاْ 5:29) are still passed over: the
        hamzah is the word's last letter read."""
        for slot in ("2:229:15", "4:110:3", "5:29:12"):
            cls = Q.clusters(stopped(slot, "hisham"))
            self.assertTrue(Q._is_hamzah(cls[Q._last_real(cls)]), slot)


@lru_cache(maxsize=1)
def _imala_slots() -> tuple:
    """Every spine word with an imālah class (base tags `imala:` or `imala_stop:`), and the next word of its sūrah."""
    from mushaf_model.base import base
    from mushaf_model.sources import words
    order = list(words())
    nxt = {x: y for x, y in zip(order, order[1:]) if x.split(":")[0] == y.split(":")[0]}
    out = []
    for slot in order:
        b = base(slot)
        if b and any(t.startswith(("imala:", "imala_stop:")) for s in b for t in s.tags):
            out.append((slot, nxt.get(slot)))
    return tuple(out)


def _marks(ws) -> set:
    """The clusters carrying the imālah sign (letters: a changed hamzah keeps its cluster)."""
    return {k for k, c in enumerate(Q.clusters(ws)) if any(s.imala for s in c)}


def imala_at_stop_faults(rawis) -> list:
    """Imālah at the stop against waṣl, for every word with an imālah class: (1) the stopped word against the same word read
    joined to the next one (its rāwī's text, his first values): no imālah lost, and one gained only by a stop-only class
    (`imala_stop:` tags: هُدٗى, the hamzah of تراءا) or where waṣl joins the word to a sākin (an alif or the rāʾ verb's
    hamzah tilted only at the stop: wafi 155-156, budur 107); (2) every waqf stop form (Ḥamzah, Hishām) against the
    stopped word: the imālah stays on its letter, on the eased hamzah, or on the letter before where naql or idghām gives
    it the hamzah's fatḥah (budur 107, 189, 232, 247)."""
    from mushaf_model.choices import stop_forms
    from mushaf_model.write import write
    out = []
    for rawi in rawis:
        sc = scope(rawi)
        for slot, nx in _imala_slots():
            a = _rawi_word(rawi, slot)
            if a is None:
                continue
            a, b = list(a), list(a)
            n = _rawi_word(rawi, nx) if nx else None
            if n:
                _strata_a_to_e(rawi, [slot, nx], [a, list(n)], set())
                _strata_a_to_e(rawi, [slot, nx], [b, list(n)], {0})
            else:
                _strata_a_to_e(rawi, [slot], [a], set())   # (a sūrah's last word: read alone, at a stop either way)
                _strata_a_to_e(rawi, [slot], [b], {0})
            wa, wb = _marks(a), _marks(b)
            stop_only = any(t.startswith("imala_stop:") for s in b for t in s.tags)
            if wa - wb or (wb - wa and not stop_only and not (n and n[0].wasl)):
                out.append(f"{rawi} {slot}: waṣl {write(a)}, stop {write(b)}")
            if sc in (None, "", "none") or not Q.spots(b, sc, None):
                continue
            for lab, c in stop_forms(b, sc, rawi, None, order(rawi)):
                f = Q.apply(b, c)
                if len(Q.clusters(f)) != len(Q.clusters(b)):
                    continue   # (a hamzah dropped or merged away: its letter's place is not kept)
                moved = {h.cl: h.cl - 1 for h, dv in c if dv.takhfif in ("naql", "idgham")}
                if _marks(f) != {moved.get(k, k) for k in wb}:
                    out.append(f"{rawi} {slot} {lab}: stopped {write(b)}, form {write(f)}")
    return out


@spine
class ImalaAtStop(unittest.TestCase):
    """The stop keeps the imālah (budur 107: رأى stopped on as before a moving letter, the rāʾ and the hamzah; 232:
    تراءا's hamzah at the stop; 189: ونأى, Khalaf's nūn and hamzah, Khallād's hamzah; 247: السوأى after naql or
    idghām)."""

    def test_every_rawi_every_word(self):
        from mushaf_model.sources import RUWAT
        self.assertEqual(imala_at_stop_faults([r if isinstance(r, str) else r[0] for r in RUWAT]), [])

    def test_the_three_kinds_for_both_ruwat_of_hamzah(self):
        from mushaf_model.choices import stop_forms
        want = {("6:76:5", "khalaf_an_hamzah"): 2, ("6:77:2", "khalaf_an_hamzah"): 2, ("6:76:5", "khallad"): 2,
                ("6:77:2", "khallad"): 2, ("26:61:2", "khalaf_an_hamzah"): 2, ("26:61:2", "khallad"): 2,
                ("17:83:6", "khalaf_an_hamzah"): 2, ("17:83:6", "khallad"): 1}
        for (slot, rawi), n in want.items():
            w = stopped(slot, rawi)
            forms = stop_forms(w, scope(rawi), rawi, None, order(rawi))
            self.assertTrue(forms, (slot, rawi))
            for lab, c in forms:
                f = Q.apply(w, c)
                self.assertEqual(sum(1 for s in f if s.imala), n, (slot, rawi, lab))
                self.assertTrue(any(s.imala and s.tashil for s in f), (slot, rawi, lab))   # the eased hamzah's own

    def test_broken_inputs_caught(self):
        """The rāʾ verb with no case at a stop (the rule before), and a waqf form that drops the eased hamzah's imālah."""
        from mushaf_model import imala as I
        old_case = I._case

        def no_stop_case(ctx, cls, at, tags):
            return None if cls in ("raa_verb", "raa_verb_pronoun") and ctx.stop else old_case(ctx, cls, at, tags)
        with mock.patch.object(I, "_case", no_stop_case):
            self.assertTrue(any(" 6:76:5" in f for f in imala_at_stop_faults(["khalaf_an_hamzah"])))
        old_apply = Q.apply
        with mock.patch.object(Q, "apply", lambda segs, combo: [s.but(imala=False) if s.tashil else s
                                                                 for s in old_apply(segs, combo)]):
            self.assertTrue(any("17:83:6" in f for f in imala_at_stop_faults(["khallad"])))
