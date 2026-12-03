"""data/layout/madinah15.json (render.lines): the Madinah muṣḥaf's line breaks as spine word ids.

The invariants run with plain python3 from the committed file and the spine alone (no network, no venv). The rebuild
and the KFGQPC check need sources/ and skip without it."""
import json
import unittest

from mushaf_data import spine
from mushaf_data.paths import ROOT, SOURCES
from render import lines as L

LAYOUT = ROOT / "data" / "layout" / "madinah15.json"


class Layout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(LAYOUT.read_text(encoding="utf-8"))
        cls.order = list(spine.words())
        cls.pos = {w: k for k, w in enumerate(cls.order)}
        cls.ends = set()
        prev = None
        for it in spine.items():
            if it["kind"] == "word":
                prev = it["id"]
            elif it["kind"] == "ayah_end":
                cls.ends.add(prev)
        cls.rows = [(p["page"], n, r) for p in cls.d["pages"] for n, r in enumerate(p["lines"], 1)]

    def test_pages_and_lines(self):
        self.assertEqual([p["page"] for p in self.d["pages"]], list(range(1, 605)))
        for p in self.d["pages"]:
            self.assertEqual(len(p["lines"]), 8 if p["page"] <= 2 else 15, p["page"])
        types = {}
        for _, _, r in self.rows:
            types[r["type"]] = types.get(r["type"], 0) + 1
        self.assertEqual(types, {"surah_header": 114, "basmalah": 112, "text": 8820})

    def test_every_spine_word_once_in_order(self):
        k = 0
        for page, n, r in self.rows:
            if r["type"] != "text":
                continue
            a, b = self.pos[r["first"]], self.pos[r["last"]]
            self.assertEqual(a, k, (page, n, r))
            self.assertLessEqual(a, b, (page, n, r))
            k = b + 1
        self.assertEqual(k, len(self.order))

    def test_no_ayah_crosses_a_page_and_pages_end_at_ayah_ends(self):
        for p in self.d["pages"]:
            text = [r for r in p["lines"] if r["type"] == "text"]
            self.assertIn(text[-1]["last"], self.ends, p["page"])
            self.assertTrue(text[0]["first"].endswith(":1") and spine.wid(text[0]["first"])[2] == 1, p["page"])

    def test_headers_and_basmalahs(self):
        """Sūrah n's header, then its basmalah (not 1 and 9), then text from n:1:1, across page breaks."""
        seq = [r for _, _, r in self.rows]
        heads = [k for k, r in enumerate(seq) if r["type"] == "surah_header"]
        self.assertEqual([seq[k]["surah"] for k in heads], list(range(1, 115)))
        for k in heads:
            s = seq[k]["surah"]
            nxt = seq[k + 1]
            if s in (1, 9):
                self.assertEqual((nxt["type"], nxt["first"]), ("text", f"{s}:1:1"))
            else:
                self.assertEqual(nxt, {"type": "basmalah", "surah": s, **({"width": nxt["width"]} if "width" in nxt else {})})
                self.assertEqual((seq[k + 2]["type"], seq[k + 2]["first"]), ("text", f"{s}:1:1"))
        for k, r in enumerate(seq):
            if r["type"] == "basmalah":
                self.assertEqual(seq[k - 1]["type"], "surah_header")

    def test_widths(self):
        w = {(p, n): r["width"] for p, n, r in self.rows if "width" in r}
        self.assertTrue(all(0 < x < 1 for x in w.values()))
        self.assertEqual({p for p, _ in w if p <= 2}, {1, 2})
        self.assertEqual(sorted(n for p, n in w if p == 1), list(range(2, 9)))
        self.assertEqual(len(w), 31)
        self.assertEqual(w[(604, 15)], 0.5)

    def test_no_text_of_digitalkhatt(self):
        """The committed file holds ids, types and numbers only: no Arabic character in it."""
        raw = LAYOUT.read_text(encoding="utf-8")
        self.assertFalse([c for c in raw if "؀" <= c <= "ۿ" or "ݐ" <= c <= "ࣿ" or c == "͏"])

    def test_old_method_pages(self):
        """Pages 3 and 19 equal render.layout's result (build/render_slice/, when it is there)."""
        lw = L.line_words(self.d["pages"])
        for p in (3, 19):
            f = ROOT / "build" / "render_slice" / f"hafs15_p{p:03}.json"
            if not f.exists():
                self.skipTest("build/render_slice not made")
            self.assertEqual([x for x in lw[p] if isinstance(x, list)], json.loads(f.read_text(encoding="utf-8"))["lines"])


@unittest.skipUnless(L.TEXT_SRC.exists() and (SOURCES / "kfgqpc/mirror/hafs/hafsData_v18.json").exists(),
                     "sources/ not set up: tools/fetch_sources.py")
class Rebuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout, cls.proof = L.build()

    def test_rebuild_equals_the_committed_file(self):
        self.assertEqual(L.dumps_layout(self.layout), LAYOUT.read_text(encoding="utf-8"))

    def test_proof(self):
        p = self.proof
        self.assertEqual(p["fails"], [])
        self.assertEqual((p["words_walked"], p["left_over"], p["ayah_tokens"]), (77430, 0, 6236))
        self.assertEqual(p["ayah_tokens_not_at_their_end"], [])
        self.assertEqual({w: r["used"] for w, r in p["token_rules"].items()}, {"15:7:1": 1, "27:20:4": 1, "36:22:1": 1})
        self.assertEqual(p["skeleton_differences"]["count"], 1)   # 52:37:7 ٱلۡمُصَيۡطِرُونَ: ص where the spine has س
        self.assertEqual(p["kfgqpc"]["page_agree"], 6236)
        self.assertEqual(p["kfgqpc"]["pages_with_line_differences"], 78)

    def test_planted_drift_is_caught(self):
        """A token rule removed: the walk drifts and the build stops."""
        with self.assertRaises(ValueError):
            L.build(token_rules={"15:7:1": 2, "27:20:4": 2})


if __name__ == "__main__":
    unittest.main()
