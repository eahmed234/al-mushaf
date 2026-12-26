"""The spine across the twenty: Ḥafṣ is one projection, KFGQPC's eight align with
their projections without gaps."""
import unittest
from unittest import mock

from mushaf_core import spine
from mushaf_core.ruwat import RUWAT

from . import needs


# ما لي, one word of the spine (KFGQPC's v2.0, which it is built from, and its text of 2021), is two in its v3.0
APART = ("27:20:4", "36:22:1")


def against_print(slots) -> list[str]:
    """Where `slots` (the spine slots of a projection) and KFGQPC's own Ḥafṣ print differ: per sūrah the number of words, then
    the letters of each word (checks.spine.letters: marks dropped, hamzah seats folded)."""
    from checks import spine as cs
    W = spine.words()
    by: dict[int, list[str]] = {}
    for k in slots:
        by.setdefault(int(k.split(":")[0]), []).append(k)
    kw = cs.kwords("hafs")
    out = []
    for s in range(1, 115):
        mine, theirs = by.get(s, []), list(kw[s])
        for i in (mine.index(k) for k in APART if k in mine):
            theirs[i:i + 2] = ["".join(theirs[i:i + 2])]
        if len(mine) != len(theirs):
            out.append(f"{s}: {len(mine)} slots, KFGQPC prints {len(theirs)} words")
            continue
        out += [f"{k}: letters differ from KFGQPC's" for k, w in zip(mine, theirs) if cs.letters(W[k]) != cs.letters(w)]
    return out


def slot_problems(d: dict) -> list[str]:
    out = []
    for e in (d.get("added") or []) + (d.get("empty") or []):
        name = e.get("id") or e.get("slot")
        out += [f"{name}: unknown rāwī {r!r}" for r in e["readers"] if r not in RUWAT]
        if not e.get("cite"):
            out.append(f"{name}: no cite")
    out += [f"{a['id']}: `after` {a['after']} is not a spine word" for a in d.get("added") or [] if a["after"] not in spine.words()]
    out += [f"{e['slot']}: not a spine word" for e in d.get("empty") or [] if e["slot"] not in spine.words()]
    return out


@needs.sources
class Projections(unittest.TestCase):
    def test_hafs_is_his_words(self):
        """Ḥafṣ's projection is the spine's words, and (not only that: it is the spine compared with itself) they are, sūrah by
        sūrah and word by word, the words of KFGQPC's own Ḥafṣ print."""
        self.assertEqual(spine.projection("hafs"), list(spine.words()))
        self.assertEqual(against_print(spine.projection("hafs")), [])
        self.assertEqual(len(spine.projection("hafs")), 77430)

    def test_planted_projection_that_is_not_the_print_is_caught(self):
        """A broken input each: a slot dropped, and two slots swapped."""
        proj = list(spine.projection("hafs"))
        dropped = against_print(proj[:5] + proj[6:])
        self.assertEqual(dropped, [f"1: {len([k for k in proj if k.startswith('1:')]) - 1} slots, KFGQPC prints "
                                   f"{len([k for k in proj if k.startswith('1:')])} words"])
        swapped = proj[:]
        swapped[10], swapped[11] = swapped[11], swapped[10]
        out = against_print(swapped)
        self.assertEqual(out, [f"{swapped[10]}: letters differ from KFGQPC's", f"{swapped[11]}: letters differ from KFGQPC's"])

    def test_the_three_places(self):
        bazzi, qalun, hafs = (set(spine.projection(r)) for r in ("bazzi", "qalun", "hafs"))
        self.assertIn("9:100:17a", bazzi)              # تجري من تحتها (budur 139)
        self.assertNotIn("9:100:17a", hafs)
        self.assertNotIn("40:26:13", qalun)            # وأن يظهر (budur 279)
        self.assertNotIn("57:24:10", qalun)            # بحذف لفظ هو (wafi 368, budur 315)
        self.assertIn("57:24:10", bazzi)

    def test_slot_data_is_sound(self):
        d = spine.slot_data()
        # the places the books name: one added slot (9:100:17a) and two empty ones (40:26:13, 57:24:10); pinned:
        # a place added or dropped is a change of data/spine/slots.yaml with its reason in the commit
        self.assertEqual([a["id"] for a in d["added"]], ["9:100:17a"])
        self.assertEqual([e["slot"] for e in d["empty"]], ["40:26:13", "57:24:10"])
        self.assertEqual(slot_problems(d), [])

    def test_planted_slot_data_faults_are_named(self):
        d = spine.slot_data()
        add, emp = d["added"][0], d["empty"][0]
        self.assertEqual(slot_problems({"added": [{**add, "readers": ["nobody"]}], "empty": []}),
                         ["9:100:17a: unknown rāwī 'nobody'"])
        self.assertEqual(slot_problems({"added": [], "empty": [{**emp, "cite": []}]}), ["40:26:13: no cite"])
        self.assertEqual(slot_problems({"added": [{**add, "after": "9:100:999"}], "empty": []}),
                         ["9:100:17a: `after` 9:100:999 is not a spine word"])
        self.assertEqual(slot_problems({"added": [], "empty": [{**emp, "slot": "40:26:999"}]}),
                         ["40:26:999: not a spine word"])

    def test_unknown_rawi_refused(self):
        with self.assertRaises(ValueError):
            spine.projection("hafss")


@needs.sources
class AgainstKFGQPC(unittest.TestCase):
    def test_no_gaps(self):
        from checks import spine as cs
        self.assertEqual(cs.check()["gaps"], [])

    def test_planted_missing_slot_data_is_caught(self):
        """Without the slot data the three places come back as gaps, for the ruwāt the books name."""
        from checks import spine as cs
        try:
            with mock.patch.object(spine, "slot_data", lambda: {"added": [], "empty": []}):
                spine.slots.cache_clear(), spine._projection.cache_clear()
                gaps = {(g["rawi"], g["surah"]) for r in cs.FILES for s in (9, 40, 57) for g in cs.align(r, s)}
        finally:
            spine.slots.cache_clear(), spine._projection.cache_clear()
        self.assertEqual(gaps, {("bazzi", 9), ("qunbul", 9), ("qalun", 57), ("warsh", 57)}
                         | {(r, 40) for r in ("qalun", "warsh", "bazzi", "qunbul", "duri_abuamr", "susi")})

    def test_a_split_token_is_not_a_gap_but_a_lost_word_is(self):
        from checks.spine import same_rasm
        self.assertTrue(same_rasm(["أَوَلَمۡ"], ["أَوَ", "لَمۡ"]))
        self.assertTrue(same_rasm(["وَأَلَّوِ"], ["وَأَن", "لَّوِ"]))
        self.assertFalse(same_rasm(["أَوۡ", "أَن"], ["وَأَن"]))
