/** No sign of the stop reads as the next line's (src/stopmarks.ts): no ink of a later line, nearer to it sideways than it is
 *  wide, reaches as high as its lowest point. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { layoutSpaced, readerGeometry } from "../src/setting.ts";
import { LINE_PITCH, textWidthOf } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { MaddData } from "../src/madd_data.ts";
import { stopMarks, wordsToMark, STOP_MARK, type StopMark } from "../src/stopmarks.ts";
import { drawnPolys, outlineDist, type Pt } from "../src/outline.ts";
import type { Shaper } from "../src/shape.ts";
import type { DrawGlyph, DrawList } from "../src/layout.ts";
import { loadShaper } from "../scripts/node.ts";
import { builtMadd, readerPage, servedMadd } from "./madd_built.ts";
import { loadPack, loadStops } from "./packs.ts";

const span = (m: StopMark) => { const xs = m.points.map((p) => p[0]), ys = m.points.map((p) => p[1]); return { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) }; };
/** Of the glyphs of the lines under the sign's word, those that make it read as theirs. Outlines, walked point by point: not the
 *  code's own measure. */
function over(dl: DrawList, shaper: Shaper, m: StopMark, later: readonly DrawGlyph[]): DrawGlyph[] {
  const s = span(m), wide = s.x1 - s.x0;
  return later.filter((g) => drawnPolys(shaper, g).some((p) => p.some(([ax, ay], i) => {
    const [bx, by] = p[(i + 1) % p.length];
    for (let t = 0; t <= 16; t++) {
      const x = ax + ((bx - ax) * t) / 16, y = ay + ((by - ay) * t) / 16;
      if (Math.max(s.x0 - x, x - s.x1) < wide && y < s.y1) return true;
    }
    return false;
  })));
}

test("a mark of the next line that reaches up high is the next line's: the sign does not stand under it", () => {
  // one word on the first line; on the second a small mark high over its end, the word's own slot unknown (a pause sign's)
  const own = [0, -300, 2000, 900], mark = [0, 1300, 500, 1600];
  const rect = ([a, b, c, d]: number[]) => [{ type: "M", values: [a, b] }, { type: "L", values: [c, b] }, { type: "L", values: [c, d] }, { type: "L", values: [a, d] }, { type: "Z", values: [] }];
  const shaper = { inkBounds: (g: number) => (g === 1 ? own : mark), glyphCommands: (g: number) => rect(g === 1 ? own : mark) } as unknown as Shaper;
  const next = { g: 2, x: 100, y: 4000, scale: 1, slot: null } as DrawGlyph;
  const dl = {
    scale: 1, width: 3000, height: 6000, decorations: [],
    glyphs: [{ g: 1, x: 100, y: 1500, scale: 1, slot: "2:1:1" }, next],
    words: [{ slot: "2:1:1", x0: 100, x1: 2100, y0: 300, y1: 2700, line: 1 }],
    lines: [{ n: 1, y: 1500 }, { n: 2, y: 4000 }],
  } as unknown as DrawList;
  const [m] = stopMarks(dl, shaper, new Set(["2:1:1"]), "#000"), s = span(m);
  assert.deepEqual(over(dl, shaper, m, [next]), [], JSON.stringify(s));
  assert.ok(s.x0 >= 100 && s.x1 <= 2100, "still under its word");
  assert.equal(s.x1 - s.x0, 2 * STOP_MARK.half, "at its full size: there is room along the word");
  // broken input: under the word's end, below the mark
  const under = 4000 - 1300 + STOP_MARK.clear;
  assert.deepEqual(over(dl, shaper, { ...m, points: [[170, under], [470, under], [320, under + STOP_MARK.height]] }, [next]), [next]);
});

const RAWI = "duri_kisai", PAGE = 93, SLOT = "4:92:14";
test("on p. 93 as al-Dūrī ʿan al-Kisāʾī reads it no sign reads as the next line's; that of 4:92:14 did", { skip: (!builtMadd(RAWI) || !loadStops(RAWI, PAGE)) && "no packs, madd data or stop data (./mushaf build)" }, async () => {
  const shaper = await loadShaper(), { madd } = await readerPage(new MaddData(servedMadd(RAWI, [PAGE]).get), RAWI, PAGE);
  const dl = layoutSpaced(shaper, madd.view, { style: SLICE_STYLE, geometry: readerGeometry(shaper.upem, textWidthOf("madinah15"), LINE_PITCH, 15), legend: false, ...madd.layout });
  const stops = loadStops(RAWI, PAGE)!, slots = wordsToMark(stops.pages[String(PAGE)], stops.items, loadPack(RAWI, PAGE).view);
  const marks = stopMarks(dl, shaper, slots, "#000");
  assert.ok(slots.has(SLOT) && marks.length === slots.size, `${marks.length} of ${slots.size}`);
  const lineOf = new Map(dl.words.map((w) => [w.slot, w.line]));
  const later = (slot: string) => dl.glyphs.filter((g) => (g.slot !== null ? lineOf.get(g.slot)! : dl.lines.find((l) => l.y > g.y - 700 * dl.scale)!.n) > lineOf.get(slot)!);
  for (const m of marks) {
    assert.deepEqual(over(dl, shaper, m, later(m.slot!)).map((g) => g.slot), [], m.slot);
    const P = [[...m.points, m.points[0]] as Pt[]];
    for (const g of dl.glyphs) assert.ok(outlineDist(P, drawnPolys(shaper, g), 1) > 0, `${m.slot} touches ${g.slot}`);
  }
  // broken input: where it stood until 2026-12-26, under the next line's waqf sign, which was taken for its own line's ink
  const m = marks.find((x) => x.slot === SLOT)!, s = span(m), word = dl.words.find((w) => w.slot === SLOT)!, base = dl.lines.find((l) => l.n === word.line)!.y;
  const feet = later(SLOT).flatMap((g) => drawnPolys(shaper, g).flat()).filter(([x, y]) => x > s.x0 && x < s.x1 && y < base + (word.y1 - word.y0) * 0.62).map(([, y]) => y);
  assert.ok(feet.length, "a mark of the next line stands under the word's end");
  const dy = Math.max(...feet) + STOP_MARK.clear * dl.scale - s.y0;
  assert.ok(over(dl, shaper, { ...m, points: m.points.map(([x, y]): Pt => [x, y + dy]) }, later(SLOT)).length > 0);
});
