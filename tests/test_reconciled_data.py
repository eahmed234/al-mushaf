"""Where the books differ (render/reconciled_data.py, data/reconciled.yaml, the page /decisions/): the file holds against
the engine, a fault in it is found, and `pin` writes `ways` alone. The words the faults are planted in are whatever the
engine reads there today: no reading is stated here."""
import copy
import tempfile
import unittest
from pathlib import Path

from mushaf_core.paths import ROOT
from render import reconciled_data as R
from tests.needs import sources

SAMPLE = """\
# A comment at the head stays.
rules:
  - {title: A rule, text: Its text.}
groups:
  - {id: order, title: Which way comes first}
entries:
# and one before an entry
- id: one
  group: order
  title: A title
  readers: [ibn_wardan]
  places: ['7:58:10']
  question: A question?
  sources:
  - {book: wafi, pages: 12-13, says: Something.}
  - {print: kfgqpc, says: Something.}
  - {other: 'al-Dānī, al-Muqniʿ', pages: '24', says: Something.}
  reading: A reading.
  why: A reason.   # kept
  ruled: 2026-12-27
  words:
  - {rawi: ibn_wardan, at: '7:58:10', key: 'farsh:7:58:10'}
  - rawi: hafs
    at: '1:1:2'   # a block item
"""


def data():
    return R.yamlio.safe_load(SAMPLE)


def with_entry(**change):
    d = data()
    d["entries"][0].update(change)
    return d


def with_source(**source):
    return with_entry(sources=[{"says": "Something.", **source}])


class Shape(unittest.TestCase):
    def said(self, d, part, counts=None):
        got = R.shape(d, counts)
        self.assertTrue(any(part in x for x in got), f"{part!r} not in {got}")

    @sources
    def test_the_sample_is_sound(self):
        self.assertEqual(R.shape(data(), {"wafi": 400}), [])

    @sources
    def test_faults(self):
        self.said(with_source(book="nashr", pages=1), "no such book")
        self.said(with_source(book="wafi", pages="399-401"), "past the book's 400", {"wafi": 400})
        self.assertEqual(R.shape(with_source(book="wafi", pages="399-401"), {}), [], "no book on disk: not asked")
        self.said(with_source(book="wafi", pages="p. 4"), "pages are figures")
        self.said(with_source(book="wafi"), "no `pages`")
        self.said(with_source(print="khalaf_ashir", pages=1), "a print is one of")
        self.said(with_entry(places=["1:1:99"]), "no word 1:1:99")
        self.said(with_entry(readers=["nobody"]), "readers are rāwī ids")
        self.said(with_entry(group="other"), "no group `other`")
        self.said(with_entry(ruled="soon"), "not a date")
        self.said(with_entry(extra=1), "`extra` is not one of its fields")
        self.said(with_entry(why=""), "`why` is not text")
        self.said(with_entry(id="sec-x"), "an id is small letters")
        self.said(with_entry(why="The maintainer said so."), "a maintainer is named")
        self.assertEqual(R.shape(with_entry(title="Sūrat Yūsuf", readers=["all"], places=[], words=[])), [], "the sūrah is no name of a person")
        d = data()
        d["entries"].append(copy.deepcopy(d["entries"][0]))
        self.said(d, "2 entries have this id")
        d = data()
        del d["entries"][0]["reading"]
        self.said(d, "no `reading`")

    def test_every_book_has_its_line(self):
        def wrong(table):
            rows = dict(r.split("\t")[0::4] for r in (ROOT / "tools/books.tsv").read_text(encoding="utf-8").splitlines()[1:] if r)
            return sorted([s for s in rows if s not in table]
                          + [s for s, b in table.items() if s not in rows or (b[3] and b[3] not in rows[s])
                             or (not b[3] and (" ط " in rows[s] or "(ت " in rows[s]))])
        self.assertEqual(wrong(R.BOOK), [])
        planted = {**R.BOOK, "wafi": (*R.BOOK["wafi"][:3], "ط الدار"), "nashr": R.BOOK["idah"]}
        del planted["rawd"]
        self.assertEqual(wrong(planted), ["nashr", "rawd", "wafi"])


@sources
class Held(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = R.Mushaf()

    def pinned(self):
        d = data()
        for w in d["entries"][0]["words"]:
            w["ways"] = R.ask(self.m, w)[0]
        return d

    def said(self, d, part):
        got = R.problems(d, self.m)
        self.assertTrue(any(part in x for x in got), f"{part!r} not in {got}")

    def test_what_is_pinned_holds_and_what_moved_is_said(self):
        d = self.pinned()
        ways = d["entries"][0]["words"][0]["ways"]
        self.assertEqual(R.problems(d, self.m), [])
        self.assertEqual(len(ways), 2, "the planted faults below need a word read two ways")
        for planted in (ways[::-1], [ways[0], {**ways[1], "text": ways[0]["text"]}], ways[:1]):
            bad = self.pinned()
            bad["entries"][0]["words"][0]["ways"] = planted
            self.said(bad, "entry one, ibn_wardan at 7:58:10: the reading has moved: read the entry again")
        self.said(data(), "not pinned")

    def test_a_key_the_engine_does_not_offer(self):
        d = self.pinned()
        d["entries"][0]["words"][0]["key"] = "imala_ra@7:58:10"
        self.said(d, "the engine offers no choice `imala_ra@7:58:10` here")

    def test_absent(self):
        d = self.pinned()
        w = d["entries"][0]["words"][0]
        offered = w["ways"][1]["value"]
        w["absent"] = [offered]
        self.said(d, f"`{offered}` is offered, and the entry says it is not")
        w["absent"] = ["sukun"]
        self.assertEqual(R.problems(d, self.m), [])
        # a key with no choice left at all: the value is absent, and the one text is pinned
        w["key"] = "imala_ra@7:58:10"
        w["ways"] = R.ask(self.m, w)[0]
        self.assertEqual((list(w["ways"][0]), R.problems(d, self.m)), (["text"], []))

    def test_the_passage(self):
        self.assertEqual(R.passage({"at": "3:2:1"}), "3:1-3:2", "an āyah's first word is read on from the āyah before")
        self.assertEqual(R.passage({"at": "3:1:1"}), "3:1")
        self.assertEqual(R.passage({"at": "3:2:2"}), "3:2")
        self.assertEqual(R.passage({"at": "3:2:2", "stop": True}), "3:2:1-3:2:2")

    def test_pin_writes_ways_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "r.yaml"
            f.write_text(SAMPLE, encoding="utf-8")
            changed, bad = R.pin(f, self.m)
            text = f.read_text(encoding="utf-8")
            self.assertEqual((len(changed), bad), (2, []))
            self.assertEqual(R.problems(R.load(f), self.m), [])
            without = R.load(f)
            for w in without["entries"][0]["words"]:
                del w["ways"]
            self.assertEqual(without, data())
            kept = [x for x in SAMPLE.splitlines() if not x.lstrip().startswith("- {rawi")]
            self.assertEqual([x for x in text.splitlines() if "ways:" not in x], kept, "comments, order and wording")
            self.assertEqual(R.pin(f, self.m), ([], []))
            self.assertEqual(f.read_text(encoding="utf-8"), text)
            # a reading that has moved since: pinned anew in its place
            first, second = R.load(f)["entries"][0]["words"][0]["ways"]
            f.write_text(text.replace(R.flow([first, second]), R.flow([second, first])), encoding="utf-8")
            self.assertEqual(len(R.pin(f, self.m)[0]), 1)
            self.assertEqual(f.read_text(encoding="utf-8"), text)

    def test_the_pages_data(self):
        b, bad = R.bundle(self.pinned(), self.m)
        e = b["entries"][0]
        self.assertEqual(bad, [])
        self.assertEqual((e["places"][0]["surah"], e["places"][0]["ayah"], e["places"][0]["name"]), (7, 58, "Al-Aʿrāf"))
        self.assertEqual([x["slug"] for x in b["books"]], ["wafi"])
        self.assertEqual(b["others"], [{"name": "al-Dānī, al-Muqniʿ", "edition": "ed. Qamḥāwī, al-Kulliyyāt al-Azhariyyah"}])
        d = self.pinned()
        d["entries"][0]["sources"][2]["other"] = "A work"
        self.assertIn("no printing for `A work`", R.bundle(d, self.m)[1][0])

    def test_a_ways_name(self):
        self.assertIsNotNone(R.way_name("fath", "imala"))
        self.assertEqual(R.way_name("fath+fath", "imala"), f"{R.way_name('fath', 'imala')} + {R.way_name('fath', 'imala')}")
        self.assertIsNone(R.way_name("no_such_value", "imala"))

    def test_the_file(self):
        """data/reconciled.yaml as it is. A reading that moved names its entry: read it, then `pin`."""
        self.assertEqual(R.problems(R.load(), self.m, R.page_counts()), [])


if __name__ == "__main__":
    unittest.main()
