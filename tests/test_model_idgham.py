"""The idghām stratum and the word-shape leftovers of the model (mushaf_model/idgham.py, shape.py; docs/usul-model.md §5.3
(a), (c), §8 "Idghām stratum"): the ḍabṭ of the nūn sākinah and tanwīn comes back as the spine's, a broken class or a lost
tag does not give it, and the code names no rāwī and no place.
"""
import unittest
from unittest import mock

from mushaf_model import base as B
from mushaf_model import idgham as I
from mushaf_model import records
from tests.test_model_hamz import offences
from tests.test_model_rules import hafs_bad, spine


@spine
class Dabt(unittest.TestCase):
    """The ḍabṭ of the nūn sākinah and tanwīn is written by the rule from the next word's first letter (base words
    carry it neutral): Ḥafṣ's spine comes back, and a broken rule or a lost tag does not give it."""

    def test_a_broken_class_is_seen(self):
        self.assertEqual(hafs_bad(["2:1-30"]), [])
        with mock.patch.object(I, "next_class", lambda n: "izhar"), records.fresh():
            self.assertTrue(hafs_bad(["2:1-30"]))

    def test_the_basmalah_tag(self):
        """Without before_basmalah a sūrah's last tanwīn reads the next sūrah's first letter, not the basmalah's bāʾ."""
        real = B.base

        def lost(slot):
            w = real(slot)
            return w.but([s.but(tags=s.tags - {"before_basmalah"}) for s in w])
        self.assertEqual(hafs_bad(["112", "113"]), [])
        with mock.patch.object(B, "base", lost), records.fresh():
            self.assertTrue(hafs_bad(["112", "113"]))


class Source(unittest.TestCase):
    def test_rules_name_no_rawi_and_no_place(self):
        import inspect
        from mushaf_model import idgham, shape
        for mod in (idgham, shape):
            with self.subTest(mod=mod.__name__):
                self.assertEqual(offences(inspect.getsource(mod)), [])


if __name__ == "__main__":
    unittest.main()
