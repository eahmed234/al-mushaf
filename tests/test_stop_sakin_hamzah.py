"""A stop on a word with a sākin hamzah inside it: read as in waṣl (mushaf_model/hamz.py `find_ibdal_sakin`). Warsh changes
the sākin hamzah that is the word's fāʾ "in waṣl and waqf", the īwāʾ words excepted (wafi 99); al-Sūsī's excepted kinds
keep the hamzah as the other readers do (wafi 100-101); Abū Jaʿfar's sākin hamzah at a stop, his exceptions with it
(idah 102-103); budur 17 "وصلا ووقفا". Until 2026-12-17 a flat rule of the stop (`ibdal_sakin_waqf`) gave these four
ruwāt ibdāl of every such hamzah at a stop, the waṣl exceptions and the ʿayn and lām of Warsh with it (and the stop
lost the waṣl ibdāl of al-Kisāʾī's, Khalaf al-ʿĀshir's and Shuʿbah's listed words, الذئب and لؤلؤ). A hamzah vowelled
in waṣl, sākin only at the stop, is not this rule's (idah 103: Abū Jaʿfar keeps it).

The test reads every spine word with a sākin hamzah after its first letter, for each of the four, at a stop on it and in
waṣl before the next word (strata a-e: the stop forms of stratum f are Ḥamzah's and Hishām's), and holds the hamzahs
the two keep to be the same. No Arabic is typed here: words come from the spine and the engine.
"""
import unittest
from functools import lru_cache

FOUR = ("warsh", "susi", "ibn_wardan", "ibn_jammaz")
HAMZ = set("ءأؤئإٔ")


def kept(text: str) -> int:
    return sum(c in HAMZ for c in text)


@lru_cache(maxsize=None)
def sakin_slots() -> tuple:
    """(slot, next slot in its sūrah or None) for every spine word with a sākin hamzah after its first segment."""
    from mushaf_model import sources
    from mushaf_model.base import base
    slots = list(sources.words())
    out = []
    for i, s in enumerate(slots):
        w = base(s)
        if any(g.hamzah is not None and g.sukun for g in w[1:]):
            n = slots[i + 1] if i + 1 < len(slots) and slots[i + 1].split(":")[0] == s.split(":")[0] else None
            out.append((s, n))
    return tuple(out)


def readings(rawi: str, items, flat: bool = False) -> dict:
    """slot → (waṣl text, stop text). `flat`: the broken input, the rule before 2026-12-17 (ibdāl at every stop)."""
    from mushaf_model import hamz
    from mushaf_model.base import base
    from mushaf_model.rules import RULES, Passage, Rule, run
    from mushaf_model.statements import Params
    from mushaf_model.write import write
    from tests.test_model_waqf import _rawi_word
    rules = [r for r in RULES if r.stratum != "f"]
    if flat:
        rules = [Rule(r.name, r.stratum, r.find, lambda c, s, v: hamz.act_ibdal_sakin(c, s, "ibdal" if c.stop else v), r.raw)
                 if r.name == "ibdal_sakin" else r for r in rules]
    out = {}
    for slot, nxt in items:
        w = _rawi_word(rawi, slot)
        if not w or nxt is None:
            continue
        ws = [w.copy(), (_rawi_word(rawi, nxt) or base(nxt)).copy()]
        run(Passage(ws, set()), Params(rawi, [slot, nxt], {}, words=ws), rules)
        st = [w.copy()]
        run(Passage(st, {0}), Params(rawi, [slot], {}, words=st), rules)
        out[slot] = (write(ws[0]), write(st[0]))
    return out


class StopAsWasl(unittest.TestCase):
    def test_the_four(self):
        items = sakin_slots()
        self.assertGreater(len(items), 1000)
        for r in FOUR:
            bad = {s: v for s, v in readings(r, items).items() if kept(v[0]) != kept(v[1])}
            self.assertEqual(bad, {}, r)

    def test_the_flat_rule_is_caught(self):
        """The broken input: ibdāl at every stop. Warsh's īwāʾ word (the listed taḥqīq of 79:39), his lām (2:33:3), al-Sūsī's
        jazm (4:133:2) and the five kinds' 19:74:9, Abū Jaʿfar's exception (2:33:3) read with ibdāl at a stop."""
        items = [x for x in sakin_slots() if x[0] in ("79:39:4", "2:33:3", "4:133:2", "19:74:9")]
        for r, slots in (("warsh", {"79:39:4", "2:33:3"}), ("susi", {"4:133:2", "19:74:9", "2:33:3"}), ("ibn_wardan", {"2:33:3"})):
            got = readings(r, [x for x in items if x[0] in slots], flat=True)
            self.assertEqual({s for s, v in got.items() if kept(v[0]) != kept(v[1])}, slots, r)

    def test_the_listed_ibdal_of_others(self):
        """الذئب 12:13 for al-Kisāʾī's two (wafi 102) and Khalaf al-ʿĀshir's (idah 115), لؤلؤ 22:23 for Shuʿbah (wafi 102):
        ibdāl at a stop as in waṣl."""
        items = [x for x in sakin_slots() if x[0] in ("12:13:10", "22:23:19")]
        for r, s in (("duri_kisai", "12:13:10"), ("abul_harith", "12:13:10"), ("ishaq", "12:13:10"), ("idris", "12:13:10"),
                     ("shuba", "22:23:19")):
            wasl, stop = readings(r, [x for x in items if x[0] == s])[s]
            self.assertEqual(kept(stop), kept(wasl), r)
            self.assertLess(kept(stop), kept(readings("hafs", [x for x in items if x[0] == s])[s][1]), r)
