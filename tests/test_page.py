"""The page view (render/page.py, schema 5): a reshaping of the API's output that a renderer with no qirāʾāt draws.

Most tests build a page's lines from the spine (any run of words, cut anywhere, even mid-āyah); the real pages take
theirs from data/layout/madinah15.json. All run with plain python3 except the shaping dump and the check that the dot
letter's pattern is checks.sheets.render's, which need the render extras (uharfbuzz, pymupdf; pyproject.toml) and skip without them."""
import importlib.util
import json
import unittest

from mushaf_core import counts as C
from mushaf_core.spine import wid, words
from mushaf_core.text import clusters
from mushaf_model import api
from render import numbering as N
from render import page as P

from tools import fetch_sources

from .needs import sources

venv = unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("pymupdf", "uharfbuzz")),
                           "needs the render extras (pymupdf, uharfbuzz): .venv/bin/pip install -e \".[render]\"")


def page_read(m, rawi: str, lines, **kw):
    """The page's words as the view reads them (`page_span`: from the āyah before, joined to the next page's first word)."""
    ref, stop = P.page_span(rawi, lines)
    return m.read(rawi, ref, stop=stop, **kw)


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
        ws = page_read(self.m, rawi, lines, marks=True)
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
                # āyah ends: Ḥafṣ's 17, 18, 19 end on the page, 20 doesn't; numbered in the rāwī's count (the Madanī
                # akhīr of Warsh and the Madanī awwal of al-Sūsī do not count الٓمٓ 2:1:1: one less)
                last = {a: max((w for w in words() if w.startswith(f"2:{a}:")), key=lambda w: int(w.split(":")[2]))
                        for a in (17, 18, 19)}
                shift = 0 if r in ("hafs", "khallad") else 1
                self.assertEqual([N.numbers(r)[last[a]] for a in (17, 18, 19)], [a - shift for a in (17, 18, 19)])
                self.assertEqual([(it["n"], it["slot"], it["text"]) for it in items(v) if it["t"] == "ayah"],
                                 [(a - shift, last[a], "\u06dd" + str(a - shift).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")))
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
                                       "signs", "ruku", "lines", "rules", "notes"])
            self.assertEqual(v["schema"], 5)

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
        self.assertEqual(f["map"], {"U+0652": "U+06DF", "U+0656": "U+08F2", "U+0657": "U+08F0", "U+065E": "U+08F1",
                                    "U+06E4": "U+034F", "U+06EA": "U+065C"})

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
        v = None
        refused = []
        for cat, wajh in ((c, w) for c, ws in ch.items() if not c.startswith("farsh:") for w in list(ws)[1:]):
            try:
                v = P.view(self.m, "warsh", self.lines, choice={cat: wajh})
                break
            except ValueError:  # a combination taḥrīr forbids
                refused.append((cat, wajh))
        self.assertIsNotNone(v, f"every non-default wajh was refused: {refused}")   # (a view was made and recorded its choice)
        self.assertEqual(v["choice"], {cat: wajh})
        self.assertEqual(self.v["warsh"]["choice"], {})
        # a choice the view is not given is not recorded, and one it refuses raises
        with self.assertRaises(ValueError):
            P.view(self.m, "warsh", self.lines, choice={cat: "no_such_wajh"})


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

    def test_schema_3_signs(self):
        """Ḥizb items before the print's words, the sajdah sign out of `text` at the print's places only, `overline` on
        the print's words; drawn back, Ḥafṣ's words are the API's texts (sajdah page 176, 7:206:11; ḥizb page 5)."""
        from render import marks
        for r, page in (("hafs", 176), ("hafs", 5), ("warsh", 176), ("warsh", 5), ("qalun", 341), ("hafs", 341)):
            lines = P.page_lines(page)
            v = P.view(self.m, r, lines, page=page)
            sig = marks.signs(r)
            self.assertEqual(v["signs"], marks.source(r))
            api_text = {w.slot: w.text for w in page_read(self.m, r, lines)}
            on_page = {b for ln in P.text_words(lines) for b in ln}
            self.assertEqual({it["slot"] for it in items(v) if it["t"] == "hizb"}, sig["hizb"] & on_page, (r, page))
            for ln in v["lines"]:
                its = ln.get("items", [])
                for k, it in enumerate(its):
                    if it["t"] == "hizb":
                        self.assertEqual(it["text"], "\u06de")
                        self.assertEqual(P.base(its[k + 1]["slot"]), it["slot"])   # before its word
                    if it["t"] != "word":
                        continue
                    self.assertNotIn("\u06e9", it["text"] or "")
                    self.assertNotIn("\u06e9", it.get("hafs") or "")
                    self.assertEqual("sajdah" in it, it["slot"] in sig["sajdah"], (r, it["slot"]))
                    self.assertEqual(it.get("overline", False), it["slot"] in sig["overline"], (r, it["slot"]))
                    if r == "hafs":
                        self.assertEqual(P.drawn(it), api_text[it["slot"]])
        # Warsh: no sajdah at Ḥafṣ's 22:77:11 (page 341), his own at 41:37:19; Ḥafṣ the other way
        self.assertNotIn("22:77:11", marks.signs("warsh")["sajdah"])
        self.assertIn("41:37:19", marks.signs("warsh")["sajdah"])
        self.assertNotIn("41:37:19", marks.signs("hafs")["sajdah"])
        self.assertEqual(marks.source("khallad"), {"file": marks.source("hafs")["file"], "own": False})

    def test_schema_2_pause_signs_out_of_text(self):
        """No pause sign (U+06D6-06DB) in a word's `text` or `hafs`; `pause.at` lies in the drawn text; drawn back, the
        text is the API's and the marks cover the clusters Rule.at named (al-Bazzī p2: a ṣilah letter after the sign)."""
        self.assertEqual(P.SCHEMA, 5)
        self.assertEqual(P.PAUSE_SIGNS, frozenset(chr(c) for c in range(0x06D6, 0x06DC)))
        seen = after = 0
        for r, page in (("hafs", 3), ("warsh", 19), ("bazzi", 2), ("khallad", 32)):
            lines = P.page_lines(page)
            v = P.view(self.m, r, lines, page=page)
            self.assertEqual(v["schema"], 5)
            api_text = {w.slot: w.text for w in page_read(self.m, r, lines)}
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

    @unittest.expectedFailure   # bazzi p2 (2:2:5, 2:5:5), warsh p19 (2:121:9): want a pause sign before a ṣilah letter; the model writes the letter first
    def test_a_silah_letter_after_the_pause_sign(self):
        """The old engine put the ṣilah letter after the pause sign (`split_pause`'s docstring); the model keeps the
        sign last, as the spine does, so `pause.at` is len(text) on every word of these pages."""
        after = 0
        for r, page in (("hafs", 3), ("warsh", 19), ("bazzi", 2), ("khallad", 32)):
            lines = P.page_lines(page)
            for it in items(P.view(self.m, r, lines, page=page)):
                if it["t"] == "word" and "pause" in it:
                    t = it["text"] if it["text"] is not None else it["hafs"]
                    after += it["pause"]["at"] < len(t)
        self.assertGreater(after, 0)

    def test_pages_argument(self):
        self.assertEqual(P.parse_pages(["3", "1-2", "19"]), [1, 2, 3, 19])
        with self.assertRaises(ValueError):
            P.parse_pages(["600-605"])


class FontText(unittest.TestCase):
    """What the font is given: the eased yāʾ seat bare with a low dot (web/src/shape.ts `easedYa`), one code point to one."""

    def test_eased_ya(self):
        self.assertEqual(P.font_text("\u0623\u064e\u064a\u06ec\u0646"), "\u0623\u064e\u0649\u065c\u0646")
        self.assertNotEqual("\u064a\u06ec".translate(P.FONT_MAP), P.font_text("\u064a\u06ec"))   # the map alone misses it

    def test_other_seats_and_a_plain_ya_stay(self):
        for w in ("\u0627\u06ec", "\u0648\u06ec", "\u0640\u0650\u06ec", "\u064a\u0627\u06ec"):
            self.assertEqual(P.font_text(w), w)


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

    def test_kashida_alif(self):
        """A tatweel directly under a dagger alif is a stretched joint, as web/src/shape.ts `withKashidaAlif`: the base letter's
        long form (123 units wider), the dagger alif on it; a tatweel with a vowel or a hamzah before the dagger alif is not."""
        import uharfbuzz as hb
        font = hb.Font(hb.Face(hb.Blob(P.FONT.read_bytes())))

        def raw(text):
            buf = hb.Buffer()
            buf.add_str(text)
            buf.guess_segment_properties()
            buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
            hb.shape(font, buf, {})
            return [{"g": i.codepoint, "cl": i.cluster, "ax": p.x_advance, "dx": p.x_offset, "dy": p.y_offset}
                    for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

        ya = font.get_nominal_glyph(0x06E7)
        word = "\u0647\u064e\u0640\u0670\u0645"   # a hāʾ with a fatḥah, the tatweel, the dagger alif, a mīm
        got, plain = P.kashida_alif(raw, ya, word), raw(word)
        self.assertEqual(len(got), len(plain))
        self.assertEqual(sum(g["ax"] for g in got) - sum(g["ax"] for g in plain), 123)
        mark = lambda gs: next(g for g in gs if g["cl"] == 2)
        fatha = lambda gs: next(g for g in gs if g["cl"] == 1)
        self.assertEqual(mark(got)["g"], mark(plain)["g"])
        # the dagger alif keeps its place beside the fatḥah it stood with
        self.assertEqual(mark(got)["dx"] - fatha(got)["dx"], mark(plain)["dx"] - fatha(plain)["dx"])
        self.assertNotEqual(got, plain)
        # the same word shaped by the font alone is the short join (the broken input), and is not what the dump holds
        self.assertEqual(sum(g["ax"] for g in plain), 1136)
        for w in ("\u0647\u064e\u0640\u064e\u0654\u0670\u0645", "\u0647\u064e\u0670\u0645", "\u0647\u064e\u0640\u06e7\u0645"):
            self.assertEqual(P.kashida_alif(raw, ya, w), raw(w), w)

    def test_shape_dump(self):
        lines = P.page_lines(106)
        v = {r: P.view(self.m, r, lines, page=106) for r in ("hafs", "warsh")}
        d = P.shape_dump(v)
        self.assertEqual(P.dumps(d["warsh"]), P.dumps(P.shape_dump(v)["warsh"]))
        texts = {P.drawn(i) for i in word_items(v["warsh"])} | {i["text"] for i in items(v["warsh"]) if i["t"] in ("ayah", "hizb")}
        texts |= set(v["warsh"]["lines"][6]["text"].split(" "))
        self.assertEqual({w["text"] for w in d["warsh"]["words"]}, texts)
        for w in d["warsh"]["words"]:
            self.assertEqual(w["shaped"], P.font_text(w["text"]))
            self.assertTrue(all(0 <= g["cl"] < len(w["shaped"]) and g["g"] for g in w["glyphs"]), w["text"])
            self.assertEqual(w["advance"], sum(g["ax"] for g in w["glyphs"]))
        self.assertEqual(d["warsh"]["font"]["sha256"], v["warsh"]["font"]["sha256"])


class Numbering(unittest.TestCase):
    """Each rāwī's āyah ends and numbers (render.numbering, data/layout/numbering.yaml), against KFGQPC's own prints."""

    PRINTED = ("hafs", "shuba", "warsh", "qalun", "bazzi", "qunbul", "duri_abuamr", "susi")

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def ayahs(self, rawi: str, page: int) -> list[tuple[str, int]]:
        v = P.page_view(self.m, rawi, page)
        self.assertEqual(v["ayah_count"], N.count(rawi))
        out = [(it["slot"], it["n"]) for it in items(v) if it["t"] == "ayah"]
        for it in items(v):
            if it["t"] == "ayah":
                self.assertEqual(it["text"], P.ayah_text(it["n"]))
        return out

    def print_ayahs(self, rawi: str, page: int) -> list[tuple[str, int]]:
        """KFGQPC's verse ends on the page's words, in order (render.numbering's alignment of the print)."""
        k = N.kfgqpc_ends(rawi)["ends"]
        on = [b for ln in P.text_words(P.page_lines(page)) for b in ln]
        return [(b, k[b]) for b in on if b in k]

    def test_mapping_is_derived_from_the_prints(self):
        want = {"hafs": "kufi", "shuba": "kufi", "warsh": "madani2", "qalun": "madani2", "bazzi": "makki",
                "qunbul": "makki", "duri_abuamr": "madani1", "susi": "madani1"}
        for r in self.PRINTED:
            with self.subTest(r):
                self.assertEqual(N.count(r), want[r])
                self.assertEqual(N.derive(r)["best"], want[r])
        others = [r for r in N.table()["ruwat"] if r not in self.PRINTED]
        self.assertEqual(len(others), 12)
        for r in others:
            self.assertEqual((N.count(r), N.entry(r).get("ruling")), ("kufi", "none"))
            self.assertEqual(N.ends(r), N.ends("hafs"))

    def test_numbers_equal_the_prints(self):
        """Every verse end and number of the eight equals KFGQPC's, but al-Sūsī's 71:25 (known_differences)."""
        for r in self.PRINTED:
            with self.subTest(r):
                k = N.kfgqpc_ends(r)
                self.assertEqual((k["uncertain"], k["tiling"]), ([], []))
                self.assertEqual(N.proof(r), {"missing": [], "extra": [], "renumbered": []})
        self.assertEqual([d["slot"] for d in N.entry("susi")["known_differences"]], ["71:25:4"])

    def test_last_verse_of_every_surah(self):
        for r in self.PRINTED:
            with self.subTest(r):
                verses = N.kfgqpc_verses(r)
                self.assertEqual(sorted(verses), list(range(1, 115)))
                self.assertEqual(N.surah_totals(r), {s: len(v) for s, v in verses.items()})

    def test_1_1(self):
        """The basmalah of al-Fātiḥah is verse 1 in the Kūfī and the Makkī only."""
        for r in ("hafs", "bazzi"):
            a = self.ayahs(r, 1)
            self.assertEqual(a[0], ("1:1:4", 1))
            self.assertNotIn("1:7:4", dict(a))
            self.assertEqual(a[-1], ("1:7:9", 7))
        for r in ("warsh", "susi"):
            a = self.ayahs(r, 1)
            self.assertNotIn("1:1:4", dict(a))
            self.assertEqual(a[0], ("1:2:4", 1))
            self.assertEqual(dict(a)["1:7:4"], 6)
            self.assertEqual(a[-1], ("1:7:9", 7))
            self.assertEqual(a, self.print_ayahs(r, 1))
            # the basmalah's words are still drawn, on the same text line, with no end after them
            v = P.page_view(self.m, r, 1)
            first = [it for it in v["lines"][1]["items"]]
            self.assertEqual([it["slot"] for it in first if it["t"] == "word"][:4], ["1:1:1", "1:1:2", "1:1:3", "1:1:4"])

    def test_an_end_hafs_lacks(self):
        """Warsh p42: the Madanī ends a verse after ٱلۡقَيُّومُ 2:255:7, the Kūfī does not; the numbers after it are one more."""
        a, h = self.ayahs("warsh", 42), dict(self.ayahs("hafs", 42))
        self.assertNotIn("2:255:7", h)
        self.assertEqual(a, self.print_ayahs("warsh", 42))
        k = [s for s, _ in a].index("2:255:7")
        self.assertEqual(a[k + 1][1], a[k][1] + 1)
        self.assertEqual(a[k + 1][0], "2:255:50")
        # al-Sūsī p34: 2:219:17 ends a verse for him, not for Ḥafṣ
        s = self.ayahs("susi", 34)
        self.assertIn("2:219:17", dict(s))
        self.assertNotIn("2:219:17", dict(self.ayahs("hafs", 34)))
        self.assertEqual(s, self.print_ayahs("susi", 34))

    def test_an_end_the_rawi_lacks(self):
        """Warsh p2: الٓمٓ 2:1:1 is a verse in the Kūfī only; Warsh's verse 1 ends after 2:2:7. Warsh p31: 2:200:24 too.
        al-Sūsī p34: the page's last word 2:219:26 ends no verse of his: no marker, the verse goes on over the page."""
        a, h = self.ayahs("warsh", 2), self.ayahs("hafs", 2)
        self.assertEqual(h[:2], [("2:1:1", 1), ("2:2:7", 2)])
        self.assertEqual(a[0], ("2:2:7", 1))
        self.assertEqual([n for _, n in a], [n - 1 for _, n in h[1:]])
        self.assertEqual(a, self.print_ayahs("warsh", 2))
        w31 = self.ayahs("warsh", 31)
        self.assertIn("2:200:24", dict(self.ayahs("hafs", 31)))
        self.assertNotIn("2:200:24", dict(w31))
        self.assertEqual(w31, self.print_ayahs("warsh", 31))
        s = self.ayahs("susi", 34)
        self.assertEqual(self.ayahs("hafs", 34)[-1][0], "2:219:26")
        self.assertNotEqual(s[-1][0], "2:219:26")
        self.assertEqual(self.ayahs("susi", 35), self.print_ayahs("susi", 35))

    def test_khulf_overrides_follow_the_print(self):
        for r, slot, end in (("bazzi", "73:15:11", True), ("qunbul", "78:40:4", True), ("bazzi", "91:14:2", False),
                             ("duri_abuamr", "3:92:7", True), ("susi", "3:97:5", False)):
            with self.subTest(r=r, slot=slot):
                c = N.count(r)
                self.assertNotEqual(slot in C.ends(c), end)        # the table's default is the other side
                self.assertEqual(slot in N.ends(r), end)
                self.assertEqual(slot in N.kfgqpc_ends(r)["ends"], end)


class FarshMark(unittest.TestCase):
    """Schema 5: a farsh place is marked only where the reading differs from Ḥafṣ's (ruled 2026-12-04: Yaʿqūb's وَهُوَ
    2:29:16, Ḥafṣ's text, had the farsh bar), and `diff` holds the letters that differ."""

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_diff_ranges(self):
        # تَرۡجِعُونَ against تُرۡجَعُونَ: the tāʾ (vowel) and the jīm (vowel) differ, the rest is the same
        self.assertEqual(P.diff_ranges("تَرۡجِعُونَ", "تُرۡجَعُونَ"), [[0, 2], [4, 6]])
        self.assertEqual(P.diff_ranges("وَهُوَ", "وَهُوَ"), [])
        # a letter Ḥafṣ has and the text lacks: the letter before the gap
        self.assertEqual(P.diff_ranges("مَلِكِ", "مَٰلِكِ"), [[0, 2]])
        # not clean (fewer than half the letters match): the whole word
        self.assertEqual(P.diff_ranges("قُلۡ", "قَالُوا"), [[0, 4]])

    def test_farsh_mark(self):
        same = P.farsh_mark({"t": "word", "slot": "2:29:16", "text": "وَهُوَ"}, khulf=False, differs=set())
        self.assertNotIn("farsh", same)            # broken input for schema 4: it set the flag here
        self.assertTrue(P.farsh_mark({"t": "word", "slot": "x", "text": "وَهُوَ"}, khulf=True, differs=set())["farsh"])
        self.assertTrue(P.farsh_mark({"t": "word", "slot": "x", "text": None, "hafs": "وَهُوَ"}, khulf=False, differs=set())["farsh"])
        it = P.farsh_mark({"t": "word", "slot": "x", "text": "تَرۡجِعُونَ", "hafs": "تُرۡجَعُونَ"}, khulf=False, differs=set())
        self.assertEqual((it["farsh"], it["diff"]), (True, [[0, 2], [4, 6]]))
        # letters a differing rule colours are the rule's, not the farsh's; all of them so: no farsh mark
        it = P.farsh_mark({"t": "word", "slot": "x", "text": "تَرۡجِعُونَ", "hafs": "تُرۡجَعُونَ",
                           "marks": [{"rule": 7, "cp": [[0, 2]]}]}, khulf=False, differs={7})
        self.assertEqual(it["diff"], [[4, 6]])
        it = P.farsh_mark({"t": "word", "slot": "x", "text": "تَرۡجِعُونَ", "hafs": "تُرۡجَعُونَ",
                           "marks": [{"rule": 7, "cp": [[0, 6]]}]}, khulf=False, differs={7})
        self.assertNotIn("farsh", it)
        # a mark of a rule that does not differ covers nothing
        it = P.farsh_mark({"t": "word", "slot": "x", "text": "تَرۡجِعُونَ", "hafs": "تُرۡجَعُونَ",
                           "marks": [{"rule": 7, "cp": [[0, 6]]}]}, khulf=False, differs=set())
        self.assertEqual(it["diff"], [[0, 2], [4, 6]])

    # The marked words of each sample page, by the reason each is marked (`farsh_mark`'s four: letters that differ, no written
    # text, an added word, a farsh choice at the slot): pinned 2026-12-14 from the page views. A page whose count moves is a
    # change to read, not a floor passed.
    MARKED = {("ruways", 5): {("diff",): 1}, ("rawh", 5): {("diff",): 1}, ("warsh", 3): {("diff",): 2},
              ("ibn_wardan", 235): {("diff",): 3}, ("khallad", 1): {("diff",): 1, ("khulf",): 1}, ("hafs", 5): {}}

    def test_real_pages(self):
        from collections import Counter
        for (r, page), want in self.MARKED.items():
            v = P.page_view(self.m, r, page)
            texts = {w.slot: w for w in page_read(self.m, r, P.page_lines(page))}
            got = Counter()
            for it in word_items(v):
                with self.subTest(rawi=r, slot=it["slot"]):
                    if not it.get("farsh"):
                        self.assertNotIn("diff", it)
                        continue
                    khulf = len(self.m.farsh_texts(r, it["slot"])) > 1
                    got[tuple(k for k, ok in (("diff", bool(it.get("diff"))), ("no_text", it["text"] is None),
                                              ("added", bool(it.get("added"))), ("khulf", khulf)) if ok)] += 1
                    for a, b in it.get("diff", []):
                        self.assertTrue(0 <= a < b <= len(it["text"]))
                    self.assertTrue(P.is_farsh(texts[it["slot"]]))
            self.assertEqual(dict(got), want, (r, page))
        words_ = {it["slot"]: it for it in word_items(P.page_view(self.m, "ruways", 5))}
        self.assertNotIn("farsh", words_["2:29:16"])          # وَهُوَ, Ḥafṣ's text
        self.assertEqual(words_["2:28:13"]["diff"], [[0, 2], [4, 6]])


@sources
class VerseOverThePage(unittest.TestCase):
    """A rāwī's verse that runs over the page (the counts other than the Kūfī; log, Upper half 2026-12-03: p34, 85, 258,
    317, 354, 355) is read whole: no stop on the page's last word, and the next page read from that verse's start."""

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_span_follows_the_rawis_count(self):
        ruwat = list(N.table()["ruwat"])
        crossing = {r: {p for p, _ in N.crossing_pages(r)} for r in ruwat}
        for r in ruwat:
            if N.count(r) == "kufi":
                self.assertEqual(crossing[r], set(), r)
        self.assertEqual(sum(map(len, crossing.values())), 26)   # 4 each for Warsh, Qālūn, al-Bazzī, Qunbul; 5 for al-Dūrī, al-Sūsī
        order = list(words())
        nxt = {a: wid(b)[0] for a, b in zip(order, order[1:])}   # the sūrah of the word after
        for p in range(1, 605):
            lines = P.page_lines(p)
            cov = P.covering_ref(lines).split("-")
            first = P.text_words(lines)[0][0]
            opens_surah = wid(first)[1:] == (1, 1)
            for r in ruwat:
                ref, stop = P.page_span(r, lines)
                # (2026-12-12) the page end is read on into the next word, whatever the rāwī's count, unless it ends a sūrah
                self.assertEqual(stop, P.page_stop(r, lines))
                self.assertEqual(stop is None, nxt.get(P.ref_last(lines)) != wid(P.ref_last(lines))[0], (r, p))
                # the ref begins one āyah before the page's first, in the same sūrah, none before a sūrah's first
                want = cov[0] if opens_surah else f"{wid(first)[0]}:{wid(first)[1] - 1}"
                self.assertEqual(ref.split("-")[0], want, (r, p))
                self.assertEqual(ref.split("-")[1], cov[1], (r, p))
        self.assertEqual(P.page_span("susi", P.page_lines(34)), ("2:215-2:219", False))
        self.assertEqual(P.page_span("hafs", P.page_lines(34)), ("2:215-2:219", False))
        self.assertEqual(P.page_span("susi", P.page_lines(35))[0].split("-")[0], "2:219")

    def test_susi_24_36_into_24_37(self):
        """al-Sūsī p354 ends on 24:36:14, no verse end of his: read in waṣl, his idghām kabīr into 24:37:1 (p355), whose
        first letter p355 draws as merged into."""
        whole = {w.slot: w.text for w in self.m.read("susi", "24:36-24:37")}
        stopped = {w.slot: w.text for w in self.m.read("susi", "24:36")}
        alone = {w.slot: w.text for w in self.m.read("susi", "24:37")}
        # what the old page read gave (a stop; the next verse read alone) differs, so the views below catch a revert
        self.assertNotEqual(whole["24:36:14"], stopped["24:36:14"])
        self.assertNotEqual(whole["24:37:1"], alone["24:37:1"])
        v354 = {it["slot"]: it for it in word_items(P.page_view(self.m, "susi", 354))}
        v355 = P.page_view(self.m, "susi", 355)
        w355 = {it["slot"]: it for it in word_items(v355)}
        self.assertEqual(v354["24:36:14"]["text"], P.split_pause(whole["24:36:14"])[0])
        self.assertEqual(w355["24:37:1"]["text"], P.split_pause(whole["24:37:1"])[0])
        self.assertNotIn("24:36:14", w355)                         # context only, not drawn
        idg = [r for r in v355["rules"] if r["cat"] == "idgham_kabir" and r["slot"] == "24:36:14"]
        self.assertEqual([(r["off_page"], r["placed"]) for r in idg], [(True, True)])
        self.assertTrue(any(mk["rule"] == idg[0]["id"] for mk in w355["24:37:1"]["marks"]))

    def test_no_stop_rule_on_a_crossing_page(self):
        """No stop-only rule (madd ʿāriḍ, the hamz at a stop) on the last word where the verse runs on; Warsh's word
        compared with Ḥafṣ read the same way gets no bar (Ḥafṣ's iẓhār there is the same)."""
        for r, p, last in (("susi", 34, "2:219:26"), ("bazzi", 34, "2:219:26"), ("warsh", 85, "4:44:14"),
                           ("susi", 258, "14:24:15"), ("warsh", 354, "24:36:14")):
            with self.subTest(r=r, page=p):
                v = P.page_view(self.m, r, p)
                cats = {x["cat"] for x in v["rules"] if x["slot"] == last}
                self.assertFalse(cats & {"madd_arid", "hamz_waqf_final"}, cats)
                # Ḥafṣ, read without the stop too, has the same iẓhār: no difference, no bar
                self.assertFalse([x for x in v["rules"] if x["slot"] == last and x["cat"] == "idgham_kabir" and x["differs"]])
                # every rāwī's page end is read on, whatever his count (ruled 2026-12-12)
                self.assertIs(P.page_stop("hafs", P.page_lines(p)), False)

    def test_a_read_of_another_span_is_refused(self):
        """Broken input: the page's default (stopped) Ḥafṣ read passed for al-Sūsī p354, or his own read of the Kūfī
        span, raises instead of comparing with the wrong reading."""
        lines = P.page_lines(354)
        stopped = self.m.read("hafs", P.covering_ref(lines))
        with self.assertRaises(ValueError):
            P.view(self.m, "susi", lines, page=354, hafs=stopped)
        with self.assertRaises(ValueError):   # the right ref with a stop on its last word
            P.view(self.m, "susi", lines, page=354, hafs=self.m.read("hafs", P.page_span("susi", lines)[0], marks=True))
        with self.assertRaises(ValueError):
            P.view(self.m, "susi", P.page_lines(355), page=355,
                   words=self.m.read("susi", P.covering_ref(P.page_lines(355)), marks=True))
        P.view(self.m, "susi", lines, page=354, hafs=P.hafs_read(self.m, "susi", lines))   # the right one is taken


@sources
class JunctionAcrossPages(unittest.TestCase):
    """A page end is read as a verse end inside the page is (ruled 2026-12-12): the page's last word joined to the next
    page's first word, the first word read after the last word of the page before, in the same sūrah. Khalaf ʿan Ḥamzah's
    idghām of a tanwīn (67:12:9 into 67:13:1 on 562-563, 9:99 into 9:100:1 on 202-203, 25:32 into 25:33:1 on 362-363),
    al-Sūsī's idghām kabīr (2:105:25 into 2:106:1 on 16-17) and Warsh's naql (3:121:11 into 3:122:1 on 65-66) were read
    with the last word stopped and the next page's first word begun fresh."""

    KHALAF = "khalaf_an_hamzah"
    # (rāwī, last page, its last word, first page, its first word)
    CASES = (("khalaf_an_hamzah", 562, "67:12:9", 563, "67:13:1"), ("khalaf_an_hamzah", 202, "9:99:27", 203, "9:100:1"),
             ("khalaf_an_hamzah", 362, "25:32:15", 363, "25:33:1"), ("susi", 16, "2:105:25", 17, "2:106:1"),
             ("warsh", 65, "3:121:11", 66, "3:122:1"))

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def word(self, rawi: str, page: int, slot: str) -> dict:
        return next(it for it in word_items(P.page_view(self.m, rawi, page)) if it["slot"] == slot)

    def running_text(self, rawi: str, slot: str, after: str | None = None) -> dict:
        """The word as the engine reads it in running text over the verse before the verse of `slot` and the verse itself
        (`slot` the verse's first word) or, for the last word of a verse, over it and the verse after (`after`)."""
        s, a, _ = wid(slot)
        ref = f"{s}:{a - 1}-{s}:{a}" if after is None else f"{s}:{a}-{wid(after)[0]}:{wid(after)[1]}"
        return next(w for w in self.m.read(rawi, ref, marks=True) if w.slot == slot)

    def test_both_words_are_the_running_reading(self):
        for rawi, lp, last, fp, first in self.CASES:
            with self.subTest(rawi=rawi, pages=(lp, fp)):
                self.assertEqual(P.text_words(P.page_lines(lp))[-1][-1], last)
                self.assertEqual(P.text_words(P.page_lines(fp))[0][0], first)
                alone = next(w for w in self.m.read(rawi, ":".join(first.split(":")[:2])) if w.slot == first)
                j_first = self.running_text(rawi, first)
                self.assertNotEqual(P.split_pause(alone.text)[0], P.split_pause(j_first.text)[0])   # the junction gives it something
                self.assertEqual(self.word(rawi, fp, first)["text"], P.split_pause(j_first.text)[0])
                j_last = self.running_text(rawi, last, after=first)
                self.assertEqual(self.word(rawi, lp, last)["text"], P.split_pause(j_last.text)[0])
                # the rules of the last word on its page are the running ones: none that only a stop has
                cats = {r["cat"] for r in P.page_view(self.m, rawi, lp)["rules"] if r["slot"] == last}
                self.assertEqual(cats, {r.cat for r in j_last.rules})
                self.assertFalse(cats & {"madd_arid", "hamz_waqf_final"}, cats)
                self.assertEqual(P.page_span(rawi, P.page_lines(fp))[0].split("-")[0],
                                 f"{wid(first)[0]}:{wid(first)[1] - 1}")
                self.assertFalse(P.page_view(self.m, rawi, lp)["notes"] and
                                 [n for n in P.page_view(self.m, rawi, lp)["notes"] if n["kind"] != "mark_off_page"])

    def test_the_junction_rule_is_carried_and_marked(self):
        """563: the idghām of 67:12:9's tanwīn is an off-page rule of the word before, its letter marked on 67:13:1, and
        562 shows the same rule on its last word."""
        v562, v563 = (P.page_view(self.m, self.KHALAF, p) for p in (562, 563))
        last = "67:12:9"
        on562 = [(r["cat"], r["wajh"]) for r in v562["rules"] if r["slot"] == last and r["cat"] == "idgham_ghunna"]
        off = [r for r in v563["rules"] if r.get("off_page")]
        self.assertEqual([(r["cat"], r["wajh"], r["slot"], r["placed"]) for r in off],
                         [("idgham_ghunna", "bila_ghunna", last, True)])
        self.assertEqual(on562, [(off[0]["cat"], off[0]["wajh"])])
        self.assertEqual([m_["rule"] for m_ in self.word(self.KHALAF, 563, "67:13:1")["marks"]], [off[0]["id"]])
        self.assertNotIn(last, {x["slot"] for x in word_items(v563)})      # context, not drawn
        # al-Sūsī's idghām kabīr of 16-17 is on both pages too, and Ḥafṣ reads the same words alone
        v16, v17 = (P.page_view(self.m, "susi", p) for p in (16, 17))
        self.assertIn(("idgham_kabir", "2:105:25"), {(r["cat"], r["slot"]) for r in v16["rules"]})
        self.assertEqual([(r["cat"], r["slot"]) for r in v17["rules"] if r.get("off_page")], [("idgham_kabir", "2:105:25")])

    def test_a_sura_end_and_a_sura_start_stay_as_they_were(self):
        """No joining crosses two sūrahs: a page that ends a sūrah reads its last word at its stop (the stop-only rules are
        there), a page that opens one begins at its own first āyah and reads its first word as the plain verse."""
        ends = [p for p in range(1, 605) if P.page_stop("hafs", P.page_lines(p)) is None]
        self.assertEqual(len(ends), 50)       # the pages whose last āyah ends its sūrah (604 among them)
        for p in ends:
            lines = P.page_lines(p)
            last = P.text_words(lines)[-1][-1]
            for r in ("hafs", self.KHALAF, "susi", "warsh"):
                self.assertEqual(P.page_stop(r, lines), None, (r, p))
        v = P.page_view(self.m, self.KHALAF, 49)
        self.assertIn("madd_arid", {r["cat"] for r in v["rules"] if r["slot"] == P.text_words(P.page_lines(49))[-1][-1]})
        opens = [p for p in range(2, 605) if wid(P.text_words(P.page_lines(p))[0][0])[1:] == (1, 1)]
        self.assertEqual(len(opens), 49)
        for p in opens:
            lines = P.page_lines(p)
            self.assertEqual(P.page_span(self.KHALAF, lines)[0], P.covering_ref(lines), p)
        slot = P.text_words(P.page_lines(opens[0]))[0][0]
        alone = next(w for w in self.m.read(self.KHALAF, f"{wid(slot)[0]}:1") if w.slot == slot)
        self.assertEqual(self.word(self.KHALAF, opens[0], slot)["text"], P.split_pause(alone.text)[0])
        # the page end that is not a sūrah's is read on for every rāwī, whatever his count
        self.assertTrue(all(P.page_stop(r, P.page_lines(563)) is False for r in ("hafs", self.KHALAF, "susi", "warsh")))


@sources
class WaqfFormMarks(unittest.TestCase):
    """The stale `mark_on_waqf_form` note is gone (the API thaw of 2026-12-03 (B) maps `Rule.at` onto the waqf form):
    Khalaf's pages 36, 273, 275 had one each. Since 2026-12-12 only a sūrah's last word is read at its stop, so the
    pages are those that end a sūrah (321: 20:135:11, 584: 79:46:9). A mark that does not fit the waqf form is still reported."""

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_marks_fit_the_waqf_form(self):
        for p, slot in ((321, "20:135:11"), (584, "79:46:9")):
            with self.subTest(page=p):
                v = P.page_view(self.m, "khalaf_an_hamzah", p)
                self.assertEqual(v["notes"], [])
                w = {it["slot"]: it for it in word_items(v)}[slot]
                for mk in w.get("marks", []):
                    for a, b in mk["cp"]:
                        self.assertTrue(0 <= a < b <= len(w["text"]), (mk, w["text"]))

    def test_a_mark_past_the_waqf_form_is_reported(self):
        """Broken input: a rule's `at` one cluster past the stop word's waqf form → `mark_cluster_out_of_range`."""
        import copy
        lines = P.page_lines(321)
        ref, stop = P.page_span("khalaf_an_hamzah", lines)
        ws = copy.deepcopy(self.m.read("khalaf_an_hamzah", ref, stop=stop, marks=True))
        last = next(w for w in ws if w.slot == "20:135:11")
        self.assertTrue(last.waqf)
        r = next(r for w in ws for r in w.rules if any(a["slot"] == last.slot and a["clusters"] for a in r.at or []))
        for a in r.at:
            if a["slot"] == last.slot:
                a["clusters"] = [len(clusters(last.text))]
        v = P.view(self.m, "khalaf_an_hamzah", lines, page=321, words=ws)
        self.assertEqual([n["kind"] for n in v["notes"]], ["mark_cluster_out_of_range"])


@sources
class RawiVerse(unittest.TestCase):
    """render.numbering.verses: the verse a word is in, in the rāwī's own numbering (the options panel's place keys;
    `verse` in the catalogue): the number of the next āyah end of the sūrah, as web/src/layout.ts `verseOf` reads it."""

    @classmethod
    def setUpClass(cls):
        cls.m = api.Mushaf()

    def test_equals_the_page_ends(self):
        for r, p in (("warsh", 2), ("warsh", 42), ("susi", 34), ("susi", 35), ("bazzi", 1), ("hafs", 34)):
            with self.subTest(rawi=r, page=p):
                its = items(P.page_view(self.m, r, p))
                vs = N.verses(r)
                for k, it in enumerate(its):
                    if it["t"] != "word":
                        continue
                    nxt = next((x["n"] for x in its[k:] if x["t"] == "ayah"
                                and wid(x["slot"])[0] == wid(P.base(it["slot"]))[0]), None)
                    if nxt is not None:
                        self.assertEqual(vs[P.base(it["slot"])], nxt, it["slot"])
        # broken input: the slot's own (Ḥafṣ's) verse is not the rāwī's: Warsh's verse 1 of al-Baqarah ends at 2:2:7
        self.assertEqual((N.verses("warsh")["2:2:1"], N.verses("hafs")["2:2:1"]), (1, 2))
        # al-Sūsī: 2:219:17 ends a verse of his, so 2:219:26 is in his next one (which runs over page 34)
        self.assertEqual(N.verses("susi")["2:219:26"], N.verses("susi")["2:219:17"] + 1)
        self.assertEqual(len(N.verses("warsh")), len(words()))


if __name__ == "__main__":
    unittest.main()
