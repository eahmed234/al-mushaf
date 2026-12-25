/** The signs under the words a stop changes (src/stopmarks.ts), on a drawn page, and what is shared or reported
 *  (src/share.ts). Each with an input it must refuse. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { STOP_MARK, stopMarks, waysOf, wordsToMark, type StopMark } from "../src/stopmarks.ts";
import { ayahLink, ISSUES, linkSite, marksAyah, reportBody, reportUrl, shareText, useLinkSite, type Report } from "../src/share.ts";
import type { DrawList } from "../src/layout.ts";
import type { StopRow } from "../src/stops.ts";
import type { Shaper } from "../src/shape.ts";
import { layoutSpaced, readerGeometry } from "../src/setting.ts";
import { LINE_PITCH, textWidthOf } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { MaddData } from "../src/madd_data.ts";
import { drawnPolys, outlineDist, type Pt } from "../src/outline.ts";
import { loadShaper } from "../scripts/node.ts";
import { builtMadd, readerPage, servedMadd } from "./madd_built.ts";
import { loadStops } from "./packs.ts";

const row = (labels: (string | null)[], own?: string[]): StopRow =>
  ({ f: labels.map((l) => [l, [], {}]), ...(own ? { o: ["key", own] } : {}) }) as unknown as StopRow;

test("a word is signed where its stop has a name or ways of its own, not where the stop is the plain one", () => {
  assert.equal(waysOf(row(["tashil_rawm", "ibdal"])), 2);
  assert.equal(waysOf(row(["ibdal"])), 1);
  assert.equal(waysOf(row([null], ["a", "b", "c"])), 3);
  assert.equal(waysOf(row([null])), 0);
  assert.equal(waysOf(row([null], ["a"])), 0);
  assert.equal(waysOf(undefined), 0);
  assert.deepEqual([...wordsToMark({ stops: { "1:1:1": row([null]), "1:1:2": row(["ibdal"]) } })], ["1:1:2"]);
});

/** Two lines of two words, each word one glyph of ink `box`. */
const page = (box: [number, number, number, number], next: [number, number, number, number]) => {
  const glyph = (g: number, x: number, y: number) => ({ g, x, y, scale: 1 });
  const dl = {
    scale: 1, width: 5000, height: 6000,
    glyphs: [glyph(1, 2600, 1500), glyph(1, 100, 1500), glyph(2, 2600, 4000), glyph(2, 100, 4000)],
    decorations: [],
    words: [{ slot: "2:1:1", x0: 2600, x1: 4600, y0: 300, y1: 2700, line: 1 }, { slot: "2:1:2", x0: 100, x1: 2100, y0: 300, y1: 2700, line: 1 }],
    lines: [{ n: 1, y: 1500 }, { n: 2, y: 4000 }],
  } as unknown as DrawList;
  const rect = ([a, b, c, d]: number[]) => [{ type: "M", values: [a, b] }, { type: "L", values: [c, b] }, { type: "L", values: [c, d] }, { type: "L", values: [a, d] }, { type: "Z", values: [] }];
  return { dl, shaper: { inkBounds: (g: number) => (g === 1 ? box : next), glyphCommands: (g: number) => rect(g === 1 ? box : next) } as unknown as Shaper };
};
const spans = (m: StopMark) => { const xs = m.points.map((p) => p[0]), ys = m.points.map((p) => p[1]); return { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) }; };

test("the sign stands under its own word, clear of its ink", () => {
  const { dl, shaper } = page([0, -300, 2000, 900], [0, -300, 2000, 900]);
  const [m, ...more] = stopMarks(dl, shaper, new Set(["2:1:2"]), "#000");
  assert.equal(more.length, 0);
  assert.equal(m.slot, "2:1:2");
  const s = spans(m);
  assert.ok(s.x0 >= 100 && s.x1 <= 2100, JSON.stringify(s));
  assert.equal(s.x1 - s.x0, 2 * STOP_MARK.half);
  assert.ok(s.y0 >= 1500 + 300 + STOP_MARK.clear, "below the ink that comes down from the line");
  // no word asked for: no sign; a word the page has not: none either
  assert.deepEqual(stopMarks(dl, shaper, new Set(), "#000"), []);
  assert.deepEqual(stopMarks(dl, shaper, new Set(["9:9:9"]), "#000"), []);
});

test("where the next line reaches up under the word's end, the sign moves along the word", () => {
  const flat = page([0, -300, 2000, 900], [0, -300, 2000, 900]), high = page([0, -300, 2000, 900], [0, -300, 700, 2000]);
  const a = spans(stopMarks(flat.dl, flat.shaper, new Set(["2:1:2"]), "#000")[0]), b = spans(stopMarks(high.dl, high.shaper, new Set(["2:1:2"]), "#000")[0]);
  assert.ok(b.x0 > a.x0, "moved toward the word's start");
  assert.ok(b.x0 >= 100 + 700 + STOP_MARK.clear, "clear of the ink that reaches up");
  assert.ok(b.x1 <= 2100, "still under its word");
});

// (pages where the letters' boxes leave a sign no room: by eye and by `outlineDist`, 2026-12-25)
const TIGHT = [4, 89, 132, 175], RAWI = "khalaf_an_hamzah";
test("on the page as it is read no sign touches a letter or leaves the page", { skip: (!builtMadd(RAWI) || !loadStops(RAWI, 4)) && "no packs, madd data or stop data (./mushaf build)" }, async () => {
  const shaper = await loadShaper(), data = new MaddData(servedMadd(RAWI, TIGHT).get);
  let signs = 0, moved = 0;
  for (const page of TIGHT) {
    const { madd } = await readerPage(data, RAWI, page);
    assert.equal(madd.state, "on");
    const dl = layoutSpaced(shaper, madd.view, { style: SLICE_STYLE, geometry: readerGeometry(shaper.upem, textWidthOf("madinah15"), LINE_PITCH, 15), legend: false, ...madd.layout });
    const slots = wordsToMark(loadStops(RAWI, page)!.pages[String(page)]);
    const touching = (ms: readonly StopMark[]) => ms.filter((m) => {
      const P = [[...m.points, m.points[0]] as Pt[]], s = spans(m);
      if (s.x0 < 0 || s.x1 > dl.width || s.y1 > dl.height) return true;
      return dl.glyphs.some((g) => {
        const [a, b, c, e] = shaper.inkBounds(g.g), k = g.scale * (g.sx ?? 1);
        return g.x + a * k < s.x1 && g.x + c * k > s.x0 && g.y - e * g.scale < s.y1 && g.y - b * g.scale > s.y0 && outlineDist(P, drawnPolys(shaper, g)) === 0;
      });
    }).map((m) => m.slot);
    const ms = stopMarks(dl, shaper, slots, "#000");
    assert.equal(ms.length, slots.size);
    assert.deepEqual(touching(ms), [], `page ${page}`);
    signs += ms.length;
    // broken input: every sign under its word's end whatever is there
    moved += touching(ms.map((m) => { const w = dl.words.find((x) => x.slot === m.slot)!, y = dl.lines.find((l) => l.n === w.line)!.y, u = dl.scale; return { ...m, points: [[w.x0, y], [w.x0 + 300 * u, y], [w.x0 + 150 * u, y + 190 * u]] }; })).length;
  }
  assert.ok(signs > 50, `${signs} signs`);
  assert.ok(moved > 5, `${moved} touch where they are not moved`);
});

test("a link to an āyah opens it marked, and carries nothing of the sender's", () => {
  const link = ayahLink("http://localhost:8795", "khalaf_an_hamzah", "2:255:1");
  assert.equal(link, "http://localhost:8795/#r=khalaf_an_hamzah&at=2:255:1&ay=1");
  assert.equal(marksAyah(new URL(link).hash), true);
  for (const h of ["#r=warsh&at=2:255:1", "#r=warsh&day=1", "#r=warsh&ay=10", ""]) assert.equal(marksAyah(h), false, h);
  // in the app the site's address, never the app's own
  useLinkSite("https://site.example/");
  assert.equal(linkSite("https://localhost"), "https://site.example");
  assert.ok(ayahLink("https://localhost", "warsh", "1:1:1").startsWith("https://site.example/#"));
  useLinkSite("");
  assert.equal(shareText({ words: ["a", "b"], sign: "1", place: "P 1", rawi: "R", link: "L" }), "a b 1\nP 1 · R\nL");
  assert.equal(shareText({ words: ["a"], sign: null, place: "P", rawi: "R", link: "L" }), "a\nP · R\nL");
});

test("a report names the place and what is on the screen, and goes only to the project's form", () => {
  const r: Report = { rawi: "Warsh ʿan Nāfiʿ", page: "page 42, 15 lines", place: "Āyah 2:255 · word 3 [2:255:3]", word: "x & y", choices: [], stop: null, shown: "madinah script", version: "v" };
  const url = new URL(reportUrl(r));
  assert.equal(url.origin + url.pathname, ISSUES);
  assert.deepEqual([...url.searchParams.keys()], ["title", "body"]);
  assert.equal(url.searchParams.get("body"), reportBody(r));
  assert.match(reportBody(r), /Word: x & y\nChoices: the default reading\nShown in/);
  assert.match(reportBody({ ...r, choices: ["a: b"], stop: "ibdāl" }), /Choices: a: b\nStopped on: ibdāl\n/);
});
