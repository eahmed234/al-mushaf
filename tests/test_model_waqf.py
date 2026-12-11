"""The waqf stratum of the new model (mushaf_model/waqf.py; docs/usul-model.md §6, §8 "Waqf of Ḥamzah").

The full proof is `python3 tools/model_parity.py` (parts `waqf` and `oracle`). Here: for each stop form the old engine
offers at an āyah's end, a place found from the old engine's own forms (never typed), the new stratum equal there and a
broken value or input that the comparison catches; the old forms as oracle over a sūrah, and a broken derivation it
catches; the form sets of §6 (merging, the product within one madhhab, the options); and al-Murādī's masāʾil as
(place, count), read from the pages (muradi 185-233). No Arabic is typed here: words come from the spine by slot.
"""
import unittest
from functools import lru_cache
from unittest import mock

from mushaf_model import waqf as Q
from tests.test_model_hamz import offences
from tests.test_model_rules import _mushaf, one_test_per_case, spine, statuses
from tools import model_parity as P


@lru_cache(maxsize=None)
def _last_words() -> dict:
    """āyah → its last spine slot."""
    from mushaf_data.spine import words
    out = {}
    for s in words():
        out[P._ayah(s)] = s
    return out


@lru_cache(maxsize=None)
def ayat_with(rawi: str, label: str, n: int = 3) -> tuple:
    """Up to n āyāt whose last word the old engine (mushaf_data.waqf.forms on the spine word) offers `label` for."""
    from mushaf_data.spine import words
    from mushaf_data.waqf import forms
    out = []
    for ref, slot in _last_words().items():
        labs = [lab for lab, _ in forms(words()[slot], rawi)]
        if label in labs and labs != ["tahqiq"]:
            out.append(ref)
        if len(out) >= n:
            break
    if not out:
        raise AssertionError(f"no āyah ends in a word with {label} for {rawi}")
    return tuple(out)


def _swap(keys_values: dict):
    """A params wrapper giving fixed values for some keys (a broken parameter)."""
    def wrap(params):
        def p(key, i):
            v = params(key, i)
            return keys_values.get(key, v)
        return p
    return wrap


def _stop_status(rawi, ref, choice=None, t=None):
    st = statuses(rawi, ref, choice, t=t)
    slot = _last_words()[ref]
    return st.get(slot, (None,))[0]


def _read(rawi, refs, label):
    """The first of refs where the old engine reads `label` among two forms or more (taḥrīr may refuse it with the
    default choices), else where it reads it alone."""
    alone = None
    for ref in refs:
        try:
            ws = _mushaf().choices(rawi, ref).get("waqf") or {}
        except ValueError:
            continue
        if label in ws:
            return ref, {"waqf": label}
        alone = alone or ref
    return alone or refs[0], {}


@spine
@one_test_per_case("CASES", "test_equal_and_broken", lambda case: case[0] + "__" + case[1])
class Rules(unittest.TestCase):
    """Each stop form the old engine offers at an āyah's end, per rāwī: the new stratum gives its text, and another form of
    the same word given instead differs (a test per case). The forms that occur at no āyah's end (rawm, the rasm wāw and
    yāʾ) are the oracle's (`Oracle`)."""

    CASES = [  # (old label, rāwī)
        ("ibdal_madd", "khalaf_an_hamzah"), ("ibdal_qasr", "khallad"), ("tashil_rawm_madd", "hisham"),
        ("tashil_rawm_qasr", "khalaf_an_hamzah"), ("ibdal", "khallad"), ("tashil", "khalaf_an_hamzah"),
        ("ibdal_ya", "khallad"), ("hadhf", "khalaf_an_hamzah"), ("naql", "hisham"), ("idgham", "khallad"),
        ("tashil_madd", "khalaf_an_hamzah"), ("tashil_qasr", "hisham"), ("tahqiq", "khallad"), ("naql", "khalaf_an_hamzah"),
    ]

    def _test_equal_and_broken(self, label, rawi):
        ref, choice = _read(rawi, ayat_with(rawi, label, 12), label)
        self.assertIn(_stop_status(rawi, ref, choice), ("equal", "boundary", "order"), (ref, label))
        other = next((x for x in (_mushaf().choices(rawi, ref).get("waqf") or {}) if x != label), None)
        # (a word with one stop form: the stop form taken away)
        broken = {"waqf": other} if other else {"waqf_hamz": "none"}
        self.assertEqual(_stop_status(rawi, ref, choice, t=_swap(broken)), "differ", (ref, label, broken))


@spine
class BrokenInputs(unittest.TestCase):
    """The scope of the stop (which hamzahs it changes) is the stratum's input: taken away, or widened for Hishām, the
    stopped word differs."""

    def test_no_stop_form(self):
        ref, choice = _read("khalaf_an_hamzah", ayat_with("khalaf_an_hamzah", "ibdal_madd"), "ibdal_madd")
        self.assertEqual(_stop_status("khalaf_an_hamzah", ref, choice), "equal")
        self.assertEqual(_stop_status("khalaf_an_hamzah", ref, choice, t=_swap({"waqf_hamz": "none"})), "differ")

    def test_hisham_given_the_medial_hamzah(self):
        """Hishām changes the final hamzah only (wafi 116-117): an āyah ending in a word with a medial one only, read with
        Ḥamzah's scope, differs."""
        from mushaf_data.spine import words
        from mushaf_model.decode import decode
        ref = next(r for r, s in _last_words().items()
                   if Q.spots(decode(words()[s]), "all") and not Q.spots(decode(words()[s]), "final"))
        self.assertIn(_stop_status("hisham", ref), ("equal", "boundary", "order"))
        self.assertEqual(_stop_status("hisham", ref, t=_swap({"waqf_hamz": "all", "waqf": ""})), "differ")

    def test_an_unknown_form_is_unsupported(self):
        ref, choice = _read("khallad", ayat_with("khallad", "ibdal_madd"), "ibdal_madd")
        self.assertEqual(_stop_status("khallad", ref, choice, t=_swap({"waqf": "no_such_form"})), "skip:unsupported")


@spine
class Oracle(unittest.TestCase):
    """The old waqf.forms as oracle (tools/model_parity.py `waqf_oracle`): over sūrah 2, every old form is a new
    combination with the old text, and every new result's difference has a reason; a derivation broken to write the madd
    sign for qaṣr is caught as `differ`."""

    def test_surah_2(self):
        r = P.waqf_oracle(["khalaf_an_hamzah", "hisham"], [2])
        for rawi in r:
            self.assertGreater(r[rawi]["words"], 100)
            self.assertEqual(r[rawi]["why"]["differ"], 0, r[rawi]["ex"].get("differ"))
            self.assertGreater(r[rawi]["count"]["equal"], 0)

    def test_broken_derivation(self):
        real = Q.derive

        def broken(segs, hz, extra_length=False, **o):
            out = real(segs, hz, extra_length, **o)
            fa = next((d.rep for d in out if d.old == "ibdal_madd"), None)
            return [Q.Derivation(d.takhfif, d.madhhab, d.mode, d.length, d.letter, d.old, d.new, d.cite, fa)
                    if d.old == "ibdal_qasr" and fa else d for d in out]
        with mock.patch.object(Q, "derive", broken):
            r = P.waqf_oracle(["hisham"], [2])
        self.assertGreater(r["hisham"]["why"]["differ"], 0)


@spine
class FaultImalaVowel(unittest.TestCase):
    """`fault:imala_vowel` (tools/model_parity.py ORACLE): the old function moves no vowel by naql from a hamzah whose
    fatḥah is drawn as the imālah sign. It holds only where the new letter has that hamzah's own vowel: a naql broken to
    give another vowel there is still a plain difference."""

    def test_counted_and_broken(self):
        r = P.waqf_oracle(["khallad"], [30])["khallad"]
        self.assertEqual(r["why"]["fault:imala_vowel"], 1)
        self.assertEqual(r["why"]["differ"], 0)
        real = Q.derive

        def broken(segs, hz, extra_length=False, **o):
            out = real(segs, hz, extra_length, **o)
            if hz.vowel != "a":
                return out
            return [Q.Derivation(d.takhfif, d.madhhab, d.mode, d.length, d.letter, d.old, d.new, d.cite,
                                 tuple(tuple(x.but(vowel="i") if x.vowel == "a" and j == 0 and i == 0 else x
                                             for j, x in enumerate(c)) for i, c in enumerate(d.rep)))
                    if d.takhfif == "naql" else d for d in out]
        with mock.patch.object(Q, "derive", broken):
            r = P.waqf_oracle(["khallad"], [30])["khallad"]
        self.assertGreater(r["why"]["differ"], 0)


# --- the form sets of §6 -----------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def stopped(slot: str, rawi: str):
    """The word at `slot` as the rāwī reads it at a stop, before the waqf stratum: his farsh text's variant where he has
    one (mushaf_model.variants), else the base word, through strata a-e with his values (the adapter)."""
    return P.stopped_word(_mushaf(), rawi, slot)   # (the oracle's own input)


def scope(rawi: str) -> str:
    return P.waqf_scope(rawi)   # (the waqf_hamz statement)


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

    def test_every_old_label_is_a_combination(self):
        """The adapter's way in: every label the old engine offers for a word names one combination (mixed ones too)."""
        from mushaf_data.waqf import forms
        from mushaf_model.write import write
        for slot in ("2:31:12", "5:29:12", "2:14:16", "2:20:24", "10:4:8"):
            w = stopped(slot, "khalaf_an_hamzah")
            labs = {Q.label(tuple(d for _, d in c)) for c in Q.combos(w, "all", mixed=True, extra_length=True)}
            for lab, _ in forms(write(w), "khalaf_an_hamzah"):
                self.assertIn(lab, labs, slot)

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
    from mushaf_model.rules import RULES, Passage, run
    m, ps = _mushaf(), P._prev_slot(slot)
    prev, w = P.rawi_word(m, rawi, ps), P.rawi_word(m, rawi, slot)
    run(Passage([prev, w], {1}), P.make_params(m, rawi, [ps, slot], [prev, w]), [r for r in RULES if r.stratum != "f"])
    return prev, w


@lru_cache(maxsize=None)
def _initial_slots(rawi: str = "khalaf_an_hamzah") -> tuple:
    """(a word of sūrah 2 opening with a hamzah after a sākin, with no other hamzah; one after the mīm al-jamʿ)."""
    from mushaf_data.spine import words
    from mushaf_model.hamz import _opens_with_hamzah, _sakin_end
    plain = after_mim = None
    for slot in words():
        if not slot.startswith("2:") or P._prev_slot(slot) is None:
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
        self.assertEqual(rs[1].labels, ["naql+tahqiq"])            # (mushaf_data.waqf.forms_initial's label)

    def test_not_without_the_word_before_nor_for_the_final_hamzah_only(self):
        slot, _ = _initial_slots()
        prev, w = joined(slot, "khalaf_an_hamzah")
        self.assertEqual(Q.spots(w, "all"), [])                    # after a stop: nothing read joined
        self.assertEqual(Q.spots(w, "final", prev), [])            # (Hishām's scope)

    def test_not_after_mim_jam(self):
        _, slot = _initial_slots()
        prev, w = joined(slot, "khalaf_an_hamzah")
        self.assertNotIn("initial", [h.position for h in Q.spots(w, "all", prev)])

    def test_oracle_and_a_broken_naql(self):
        """The oracle compares these words with mushaf_data.waqf.forms_initial: 0 differ; a naql broken to keep the
        hamzah's seat is caught."""
        r = P.waqf_oracle(["khallad"], [2])["khallad"]
        self.assertGreater(r["count"]["initial"], 0)
        self.assertEqual(r["why"]["differ"], 0, r["ex"].get("differ"))
        real = Q.derive

        def broken(segs, hz, extra_length=False, **o):
            out = real(segs, hz, extra_length, **o)
            return [Q.Derivation(d.takhfif, d.madhhab, d.mode, d.length, d.letter, d.old, d.new, d.cite,
                                 (tuple(Q.clusters(segs)[0]),), initial=True)
                    if d.initial and d.takhfif == "naql" else d for d in out]
        with mock.patch.object(Q, "derive", broken):
            r = P.waqf_oracle(["khallad"], [2])["khallad"]
        self.assertGreater(r["why"]["differ"], 0)


class Source(unittest.TestCase):
    def test_waqf_rules_name_no_rawi_and_no_place(self):
        import inspect
        self.assertEqual(offences(inspect.getsource(Q)), [])


def warm() -> None:
    """The āyah-final words' old forms every case here looks its places up in."""
    for label, rawi in Rules.CASES:
        try:
            ayat_with(rawi, label)
        except AssertionError:
            pass


if __name__ == "__main__":
    unittest.main()
