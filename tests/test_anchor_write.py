"""data/usul is edited by hand; `python3 -m pipeline.anchor --write` recomputes the listed entries' places in place.

On the committed tables it must change nothing (they are anchored), and it must restore places a hand edit lost.
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from mushaf_data import yamlio
from mushaf_data.paths import DATA
from pipeline import anchor
from tests import needs


@needs.sources
class AnchorWrite(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()) / "usul"
        shutil.copytree(DATA / "usul", self.dir)

    def tearDown(self):
        shutil.rmtree(self.dir.parent)

    def test_the_committed_tables_are_unchanged(self):
        self.assertEqual(anchor.write(self.dir), [])

    def test_lost_places_come_back_and_the_header_stays(self):
        f = self.dir / "hadhf_damm.yaml"
        text = f.read_text(encoding="utf-8")
        t = yamlio.safe_load(text)
        entry = next(x for x in t["listed"] if x.get("places"))
        want = list(entry["places"])
        entry["places"] = []                                    # the planted error: a hand edit dropped the places
        f.write_text(anchor.header(text) + anchor.dump(t), encoding="utf-8")
        self.assertEqual(anchor.write(self.dir), ["hadhf_damm.yaml"])
        back = f.read_text(encoding="utf-8")
        self.assertEqual(back, text)
        self.assertTrue(back.startswith("# hadhf_damm:"))
        self.assertEqual(next(x for x in yamlio.safe_load(back)["listed"] if x["words"] == entry["words"])["places"], want)


if __name__ == "__main__":
    unittest.main()
