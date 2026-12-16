"""The imālah stratum of the model (mushaf_model/imala.py; docs/usul-model.md §5.3 (d), §8 "Imālah stratum"): the decoder reads the
imālah sign written after a dagger alif, and the code names no rāwī and no place. A broken input to each.
"""
import unittest

from mushaf_model import decode as D
from tests.test_model_hamz import offences
from tests.test_model_rules import _words, spine


def status(old: str, new: str) -> str:
    """equal (the same text); order (the same segments and signs, the marks in another order); boundary (the same
    segments, a pause sign or overline differs); differ."""
    from mushaf_model.decode import Undecodable, decode
    if new == old:
        return "equal"
    try:
        a, b = decode(old), decode(new)
    except Undecodable:
        return "differ"
    if [x.but(order=None) for x in a] != [x.but(order=None) for x in b]:
        return "differ"
    if any(getattr(a, k) != getattr(b, k) for k in a.BOUNDARY):
        return "boundary"
    return "order"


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
        self.assertEqual(status(old, new), "order")
        # the broken input: the letter keeps its fatḥah, so the sign is the small alif's, and the texts differ
        bs = D.decode(broken)
        self.assertTrue(next(s for s in bs if s.imala).small)
        self.assertEqual(status(broken, new), "differ")


class Source(unittest.TestCase):
    def test_rules_name_no_rawi_and_no_place(self):
        import inspect
        from mushaf_model import imala
        self.assertEqual(offences(inspect.getsource(imala)), [])


if __name__ == "__main__":
    unittest.main()
