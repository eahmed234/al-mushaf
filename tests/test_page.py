"""The page view (render/page.py, schema 1): a reshaping of the API's output that a renderer with no qirāʾāt draws.

Most tests build a page's lines from the spine (any run of words, cut anywhere, even mid-āyah); the real pages take
theirs from data/layout/madinah15.json. All run with plain python3 except the shaping dump and the check that the dot
letter's pattern is checks.sheets.render's, which need ../mushaf/.venv (uharfbuzz, pymupdf) and skip without it."""
import importlib.util
import json
import unittest

from mushaf_data import api
from mushaf_data.spine import words
from mushaf_data.text import clusters
from render import page as P

from tools import fetch_sources

from .needs import sources

venv = unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("pymupdf", "uharfbuzz")),
                           "needs ../mushaf/.venv (pymupdf, uharfbuzz)")


def items(v: dict) -> list[dict]:
    return [it for ln in v["lines"] for it in ln.get("items", [])]


def lines_of(first: str, last: str, per: int = 9) -> list[list[str]]:
    """Spine words from `first` to `last`, `per` to a line."""
    order = list(words())
    run = order[order.index(first):order.index(last) + 1]
    return [run[i:i + per] for i in range(0, len(run), per)]


def word_items(v: dict) -> list[dict]:
    return [it for it in items(v) if it["t"] == "word"]


def cp_to_clusters(text: str, cp: list[list[int]]) -> set[int]:
    """Code-point ranges → the cluster indices they cover (each range must cover whole clusters)."""
    off, k = {}, 0
    for i, c in enumerate(clusters(text)):
        off[k] = i
        k += len(c)
    off[k] = len(clusters(text))
    out = set()
    for s, e in cp:
        assert s in off and e in off, (text, s, e)
        out.update(range(off[s], off[e]))
    return out


@sources
class PageView(unittest.TestCase):
    # mid-āyah at both ends: 2:17:5 … 2:20:6 (2:17-20 are read; the page keeps its words)
    MID = ("2:17:5", "2:20:6")

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()
        cls.lines = lines_of(*cls.MID)
        cls.v = {r: P.view(cls.m, r, cls.lines) for r in ("hafs", "warsh", "susi", "khallad")}

    def check_marks(self, rawi: str, v: dict, lines):
        """Every range lies in its word's text and covers exactly the clusters Rule.at named there."""
        ws = self.m.read(rawi, P.covering_ref(lines), marks=True)
        here = {base for ln in P.text_words(lines) for base in ln}
        on_page = {w.slot for w in ws if P.base(w.slot) in here}
        expected = []   # (rule row, its Rule), in the order the view numbers rules
        for w in ws:
            for r in w.rules:
                if w.slot in on_page or any(a["slot"] in on_page and a["clusters"] for a in r.at):
                    expected.append((w.slot, r))
        self.assertEqual([(x["slot"], x["cat"], x["wajh"]) for x in v["rules"]],
                         [(s, r.cat, r.chosen) for s, r in expected])
        got = {}
        for it in word_items(v):
            it = P.drawn_item(it)   # schema 2: the ranges index the text without its pause sign; Rule.at the API's text
            for mk in it.get("marks", []):
                for s, e in mk["cp"]:
                    self.assertTrue(0 <= s < e <= len(it["text"]), (it, mk))
                got[(mk["rule"], it["slot"])] = cp_to_clusters(it["text"], mk["cp"])
        want = {}
        for row, (_, r) in zip(v["rules"], expected):
            for a in r.at:
                if a["slot"] in on_page and a["clusters"]:
                    want[(row["id"], a["slot"])] = set(a["clusters"])
            self.assertEqual(row["placed"], any(k[0] == row["id"] for k in want))
        self.assertEqual(got, want)

    def test_marks_are_the_clusters_rule_at_named(self):
        for r, v in self.v.items():
            with self.subTest(r):
                self.check_marks(r, v, self.lines)

    def test_mid_ayah_page_keeps_only_its_words(self):
        for r, v in self.v.items():
            with self.subTest(r):
                its = word_items(v)
                self.assertEqual(its[0]["slot"], self.MID[0])
                self.assertEqual(its[-1]["slot"], self.MID[1])
                self.assertEqual(v["ref"], f"{self.MID[0]}-{self.MID[1]}")
                # the page's words are the API's own words for the āyahs read, cut to the page, in order
                api_ws = [w for w in self.m.read(r, "2:17-20") if P.base(w.slot) in {b for ln in self.lines for b in ln}]
                self.assertEqual([(i["slot"], P.drawn(i)) for i in its], [(w.slot, w.text) for w in api_ws])
                self.assertEqual("".join(P.drawn(i) for i in its), "".join(w.text for w in api_ws))
                # āyah ends: 17, 18, 19 end on the page, 20 doesn't
                last = {a: max((w for w in words() if w.startswith(f"2:{a}:")), key=lambda w: int(w.split(":")[2]))
                        for a in (17, 18, 19)}
                self.assertEqual([(it["n"], it["slot"], it["text"]) for it in items(v) if it["t"] == "ayah"],
                                 [(a, last[a], "\u06dd" + str(a).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")))
                                  for a in (17, 18, 19)])

    def test_hafs_differs_nowhere(self):
        self.assertFalse([x for x in self.v["hafs"]["rules"] if x["differs"]])
        self.assertFalse([i for i in word_items(self.v["hafs"]) if "hafs" in i])
        self.assertTrue([x for x in self.v["warsh"]["rules"] if x["differs"]])

    def test_hafs_given_only_where_the_text_differs(self):
        hafs = {i["slot"]: i["text"] for i in word_items(self.v["hafs"])}
        for i in word_items(self.v["warsh"]):
            self.assertEqual("hafs" in i, i["text"] != hafs[i["slot"]], i)
            if "hafs" in i:
                self.assertEqual(i["hafs"], hafs[i["slot"]])

    def test_deterministic_and_round_trips(self):
        for r, v in self.v.items():
            again = P.view(self.m, r, self.lines)
            self.assertEqual(P.dumps(v), P.dumps(again))
            self.assertEqual(json.loads(P.dumps(v)), v)
            self.assertEqual(list(v), ["schema", "rawi", "layout", "page", "ref", "ayah_count", "choice", "font",
                                       "lines", "rules", "notes"])
            self.assertEqual(v["schema"], 2)

    def test_bars_are_the_rules_that_differ_and_placed_no_letter(self):
        for r, v in self.v.items():
            with self.subTest(r):
                want = {}
                for x in v["rules"]:
                    if x["differs"] and not x["placed"] and not x.get("off_page"):
                        want.setdefault(x["slot"], []).append(x["id"])
                got = {it["slot"]: it["bars"] for it in word_items(v) if "bars" in it}
                self.assertEqual(got, want)
        self.assertTrue(any("bars" in it for it in word_items(self.v["warsh"])))

    def test_font_block(self):
        f = self.v["hafs"]["font"]
        self.assertEqual(f["file"], "hb-madina.otf")
        self.assertEqual(f["sha256"], fetch_sources.sha(P.FONT))
        self.assertEqual(f["map"], {"U+0656": "U+08F2", "U+0657": "U+08F0", "U+065E": "U+08F1", "U+06E4": "U+034F",
                                    "U+06EA": "U+065C"})

    def test_mark_landing_off_the_page(self):
        """A page cut between two words one rule marks: Warsh's naql (owned by the second word, a mark in the first)
        and al-Sūsī's idghām kabīr (owned by the first, a mark in the second). The page starts on the second word: the
        range in the first is dropped with a note, and a rule owned by the first comes in as off_page."""
        order = list(words())
        for rawi, cat in (("warsh", "naql_word"), ("susi", "idgham_kabir")):
            with self.subTest(rawi):
                ws = self.m.read(rawi, "2:1-60", marks=True)
                w, r = next((w, r) for w in ws for r in w.rules
                            if r.cat == cat and {a["slot"] for a in r.at} - {w.slot} and w.slot != "2:1:1")
                other = sorted({a["slot"] for a in r.at} - {w.slot})[0]
                a, b = sorted([w.slot, other], key=order.index)
                lines = lines_of(b, order[order.index(b) + 20])
                v = P.view(self.m, rawi, lines)
                self.check_marks(rawi, v, lines)
                row = next(x for x in v["rules"] if x["cat"] == cat and x["slot"] == w.slot)
                self.assertEqual(row.get("off_page", False), w.slot == a)
                self.assertTrue(row["placed"])
                self.assertIn({"kind": "mark_off_page", "rule": row["id"], "slot": a}, v["notes"])

    def test_added_slot(self):
        """Ibn Kathīr's مِن at 9:100:17a (spine/slots.yaml `added`; none in sūrahs 1-6): its own word item, after
        9:100:17, with `added`."""
        v = P.view(self.m, "bazzi", lines_of("9:100:10", "9:100:24"))
        its = word_items(v)
        k = [i["slot"] for i in its].index("9:100:17a")
        self.assertEqual(its[k - 1]["slot"], "9:100:17")
        self.assertTrue(its[k]["added"])
        self.assertNotIn("hafs", its[k])
        self.assertEqual(its[k]["text"], next(w.text for w in self.m.read("bazzi", "9:100") if w.slot == "9:100:17a"))
        self.assertNotIn("9:100:17a", [i["slot"] for i in word_items(P.view(self.m, "hafs", lines_of("9:100:10", "9:100:24")))])

    def test_empty_slot(self):
        """40:26:13 is empty for Warsh (none in sūrahs 1-6): an "empty" item with Ḥafṣ's text, no word."""
        lines = lines_of("40:26:8", "40:26:18")
        v = P.view(self.m, "warsh", lines)
        items = [it for ln in v["lines"] for it in ln["items"]]
        e = next(it for it in items if it["slot"] == "40:26:13")
        self.assertEqual(e, {"t": "empty", "slot": "40:26:13",
                             "hafs": next(w.text for w in self.m.read("hafs", "40:26") if w.slot == "40:26:13")})
        self.assertNotIn("40:26:13", [i["slot"] for i in word_items(v)])
        self.check_marks("warsh", v, lines)

    def test_choice_is_recorded(self):
        ch = self.m.choices("warsh", "2:17-20")
        for cat, wajh in ((c, w) for c, ws in ch.items() if not c.startswith("farsh:") for w in list(ws)[1:]):
            try:
                v = P.view(self.m, "warsh", self.lines, choice={cat: wajh})
                break
            except ValueError:  # a combination taḥrīr forbids
                continue
        self.assertEqual(v["choice"], {cat: wajh})
        self.assertEqual(self.v["warsh"]["choice"], {})


@sources
class RealPages(unittest.TestCase):
    """Pages from data/layout/madinah15.json."""

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_pages(self):
        for page, ref in ((3, "2:6:1-2:16:11"), (19, "2:120:1-2:126:30")):
            lines = P.page_lines(page)
            for r in ("hafs", "warsh", "susi"):
                with self.subTest(page=page, rawi=r):
                    v = P.page_view(self.m, r, page, lines=lines)
                    self.assertEqual((v["page"], v["ref"], len(v["lines"])), (page, ref, 15))
                    self.assertEqual(v["notes"], [])
                    if r == "hafs":
                        self.assertFalse([x for x in v["rules"] if x["differs"]])
                    PageView.check_marks(self, r, v, lines)

    def test_header_and_basmalah_mid_page(self):
        """Page 106: al-Nisāʾ ends on line 5, al-Māʾidah's header and basmalah are lines 6-7."""
        v = P.page_view(self.m, "warsh", 106)
        self.assertEqual([ln["type"] for ln in v["lines"]][4:8], ["text", "surah_header", "basmalah", "text"])
        h, b = v["lines"][5], v["lines"][6]
        self.assertEqual((h["n"], h["surah"]), (6, 5))
        self.assertEqual(h["name"], P.surah_names()[5])
        self.assertEqual(b, {"n": 7, "type": "basmalah", "surah": 5,
                             "text": " ".join(words()[f"1:1:{k}"] for k in range(1, 5))})
        self.assertEqual(v["lines"][7]["items"][0]["slot"], "5:1:1")

    def test_centred_lines_and_short_pages(self):
        v = P.page_view(self.m, "hafs", 1)
        self.assertEqual(len(v["lines"]), 8)
        self.assertEqual(v["lines"][0]["type"], "surah_header")
        self.assertEqual([ln.get("width") for ln in v["lines"][1:]], [0.475, 0.665, 0.855, 0.95, 0.855, 0.665, 0.38])
        v = P.page_view(self.m, "hafs", 604)
        self.assertEqual(v["lines"][-1]["width"], 0.5)

    def test_dot_ranges(self):
        """Ibn Wardān's 2:122:2 on page 19: the tatweel + U+06EC letter as a code-point range."""
        v = P.page_view(self.m, "ibn_wardan", 19)
        its = [it for it in word_items(v) if "dot" in it]
        self.assertEqual([it["slot"] for it in its], ["2:122:2"])
        for it in its:
            for s_, e in it["dot"]:
                seg = it["text"][s_:e]
                self.assertEqual(seg[0], "\u0640")
                self.assertIn("\u06ec", seg)
        self.assertFalse([it for it in word_items(P.page_view(self.m, "hafs", 19)) if "dot" in it])

    def test_schema_2_pause_signs_out_of_text(self):
        """No pause sign (U+06D6-06DB) in a word's `text` or `hafs`; `pause.at` lies in the drawn text; drawn back, the
        text is the API's and the marks cover the clusters Rule.at named (al-Bazzī p2: a ṣilah letter after the sign)."""
        self.assertEqual(P.SCHEMA, 2)
        self.assertEqual(P.PAUSE_SIGNS, frozenset(chr(c) for c in range(0x06D6, 0x06DC)))
        seen = after = 0
        for r, page in (("hafs", 3), ("warsh", 19), ("bazzi", 2), ("khallad", 32)):
            lines = P.page_lines(page)
            v = P.view(self.m, r, lines, page=page)
            self.assertEqual(v["schema"], 2)
            api_text = {w.slot: w.text for w in self.m.read(r, P.covering_ref(lines))}
            for it in items(v):
                for f in ("text", "hafs"):
                    self.assertFalse(set(it.get(f) or "") & P.PAUSE_SIGNS, (r, it))
                if it["t"] != "word":
                    continue
                self.assertEqual(P.drawn(it) if it["text"] is not None else it["text"], api_text[it["slot"]])
                if "pause" in it:
                    seen += 1
                    t = it["text"] if it["text"] is not None else it["hafs"]
                    self.assertTrue(0 < it["pause"]["at"] <= len(t), it)
                    self.assertIn(it["pause"]["mark"], P.PAUSE_SIGNS)
                    if it["pause"]["at"] < len(t):
                        after += 1
                        self.assertIn(t[it["pause"]["at"]], "\u06e5\u06e6", it)   # a small wāw / yāʾ of ṣilah
            if r == "bazzi":
                PageView.check_marks(self, r, v, lines)
        self.assertGreater(seen, 10)
        self.assertGreater(after, 0)

    def test_pages_argument(self):
        self.assertEqual(P.parse_pages(["3", "1-2", "19"]), [1, 2, 3, 19])
        with self.assertRaises(ValueError):
            P.parse_pages(["600-605"])


@sources
@venv
class Shaping(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_dot_letter_is_the_sheets_pattern(self):
        from checks.sheets.render import _DOT_LETTER, DK
        self.assertEqual(P.DOT_LETTER.pattern, _DOT_LETTER.pattern)
        self.assertEqual(P.FONT, DK)

    def test_shape_dump(self):
        lines = P.page_lines(106)
        v = {r: P.view(self.m, r, lines, page=106) for r in ("hafs", "warsh")}
        d = P.shape_dump(v)
        self.assertEqual(P.dumps(d["warsh"]), P.dumps(P.shape_dump(v)["warsh"]))
        texts = {P.drawn(i) for i in word_items(v["warsh"])} | {i["text"] for i in items(v["warsh"]) if i["t"] == "ayah"}
        texts |= set(v["warsh"]["lines"][6]["text"].split(" "))
        self.assertEqual({w["text"] for w in d["warsh"]["words"]}, texts)
        for w in d["warsh"]["words"]:
            self.assertEqual(w["shaped"], w["text"].translate(P.FONT_MAP))
            self.assertTrue(all(0 <= g["cl"] < len(w["shaped"]) and g["g"] for g in w["glyphs"]), w["text"])
            self.assertEqual(w["advance"], sum(g["ax"] for g in w["glyphs"]))
        self.assertEqual(d["warsh"]["font"]["sha256"], v["warsh"]["font"]["sha256"])


if __name__ == "__main__":
    unittest.main()
