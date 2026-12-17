"""A stop inside a passage: the word after it is still in the passage (rules.Passage), but no rule that reads it as joined
stays on the stopped word (2026-12-17). The idghām with or without the ghunnah (`find_ghunna`: Khalaf's without it wrote
the next word's first letter doubled), the hāʾ and mīm of the plural before a hamzat al-waṣl (`find_ha_jam`: at a stop the
mīm is sākin and the hāʾ is read as before a sākin, wafi 51-52: Ḥamzah's عليهم with ḍamm in both states, Ḥamzah's and
al-Kisāʾī's ḍamm before a sākin in waṣl only, Abū ʿAmr's kasr of the mīm in waṣl only) and the yāʾ al-iḍāfah's case
(`_ya_case`: by the next word's first letter only when it is read). Idghām kabīr and ṣaghīr, iltiqāʾ al-sākinayn, naql,
sakt, two hamzahs across words, the ṣilah of the mīm and Warsh's ṣilah before a hamzah already read only joined words.

Written at a stop as in waṣl, by the muṣḥaf's writing of an āyah's end (not read): the ḍabṭ of a tanwīn or nūn (`dabt`),
the munfaṣil's sign, the ṣilah of a hāʾ between two mutaḥarriks and of a listed hāʾ (rules.py, their docstrings). These
the test leaves out. No Arabic is typed here: words come from the spine and the engine.
"""
import unittest

WRITTEN = {"dabt", "munfasil", "silah_ha_mutaharrik", "silah_ha_listed", "madd_arid"}
# (rāwī, slot, a key read joined on the word): one of each kind
SAMPLE = [
    ("hafs", "2:7:9", "idgham_ghunna"),
    ("khalaf_an_hamzah", "2:7:9", "idgham_ghunna"),        # bila_ghunna: the next word's wāw doubled
    ("hafs", "2:7:12", "idgham_ghunna"),
    ("hafs", "3:4:14", "idgham_ghunna"),
    ("khalaf_an_hamzah", "2:142:8", "ha_jam_sakin_kasra"),
    ("khalaf_an_hamzah", "2:61:38", "ha_jam_sakin_yaa"),
    ("duri_abuamr", "2:61:38", "mim_jam_sakin"),
    ("duri_kisai", "2:167:14", "ha_jam_sakin_yaa"),
    ("hafs", "2:30:24", "ya_idafa_fath"),
    ("hafs", "2:249:19", "ya_idafa_kasr"),
    ("hafs", "2:40:9", "ya_idafa_damm"),
]


def read(rawi: str, slot: str, stop: bool, nxt: bool = True, broken: bool = False):
    """(the word's text, the next word's text or None, the keys asked on the word) with the next word in the passage
    (`nxt`), a stop after the word or not. `broken`: the rules as before 2026-12-17, blind to the stop."""
    from mushaf_model import idgham, rules as R, shape, sources
    from mushaf_model.base import base
    from mushaf_model.rules import RULES, Ctx, Passage, Rule, run
    from mushaf_model.statements import Params
    from mushaf_model.write import write
    from tests.test_model_waqf import _rawi_word
    slots = list(sources.words())
    n = slots[slots.index(slot) + 1]
    ws = [_rawi_word(rawi, slot).copy()] + ([(_rawi_word(rawi, n) or base(n)).copy()] if nxt else [])
    rs = list(RULES)
    if broken:
        class Blind(Ctx):
            stop = property(lambda self: False)
        blind = {idgham.find_ghunna, shape.find_ha_jam, R.find_ya_idafa}
        rs = [Rule(r.name, r.stratum, (lambda f: lambda c: f(Blind(c.passage, c.i)))(r.find), r.act, r.raw)
              if r.find in blind else r for r in rs]
    p = Params(rawi, [slot, n][:len(ws)], {}, words=ws)
    run(Passage(ws, {0} if stop else set()), p, rs)
    return write(ws[0]), (write(ws[1]) if nxt else None), {k for s, k, _, _ in p.asked if s == slot}


class StopInsidePassage(unittest.TestCase):
    def test_joined_reading_has_them(self):
        """The joined reading is unchanged: each sample's key is read in waṣl."""
        for rawi, slot, key in SAMPLE:
            self.assertIn(key, read(rawi, slot, stop=False)[2], (rawi, slot))

    def test_a_stop_reads_no_next_word(self):
        """Stopped on with the next word in the passage: the same keys (but the written ones) as stopped on alone, and
        the next word as it is read after a stop (khalaf 2:7:9: its wāw not doubled)."""
        for rawi, slot, key in SAMPLE:
            t, nt, keys = read(rawi, slot, stop=True)
            _, _, alone = read(rawi, slot, stop=True, nxt=False)
            self.assertEqual(keys - WRITTEN, alone - WRITTEN, (rawi, slot))
            self.assertNotIn(key, keys, (rawi, slot))
        nt = read("khalaf_an_hamzah", "2:7:9", stop=True)[1]
        self.assertNotIn("ّ", nt[:3])

    def test_the_rules_blind_to_the_stop_are_caught(self):
        """The broken input: the three rules as before 2026-12-17 keep their keys on the stopped word."""
        for rawi, slot, key in SAMPLE:
            self.assertIn(key, read(rawi, slot, stop=True, broken=True)[2], (rawi, slot))
        self.assertIn("ّ", read("khalaf_an_hamzah", "2:7:9", stop=True, broken=True)[1][:3])
