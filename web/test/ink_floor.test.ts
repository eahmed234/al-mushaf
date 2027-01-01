/**
 * Neighbouring words stand clear (src/layout/lines.ts `INK_FLOOR`, asked by the justifier): two places of the kinds ink_open.json
 * had, and with the floor off each touches again. Needs the page views (`./mushaf build`).
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { INK_FLOOR, inkGap, layoutPage, lineRuns, type DrawList, type PageView } from "../src/layout.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH } from "../src/justify.ts";
import { readerGeometry } from "../src/setting.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView } from "../scripts/node.ts";
import { inkTouches } from "./ink_checks.ts";

const shaper = await loadShaper();
const geometry = readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH);
const draw = (v: PageView) => layoutPage(shaper, v, { style: SLICE_STYLE, geometry });
const off = <T>(f: () => T): T => {
  INK_FLOOR.on = false;
  try { return f(); } finally { INK_FLOOR.on = true; }
};
const PLACES: [kind: string, rawi: string, page: number, a: string, b: string][] = [
  // the round zero of وا over the next word's kāf, on a stretched line whose gaps are wide already
  ["stretched", "hafs", 26, "2:171:3", "2:171:4"],
  // the dash under a waṣl alif against the lām before it, on a line with its gaps at their least
  ["shrunk", "warsh", 460, "39:13:1", "39:13:2"],
];
const touching = (dl: DrawList, a: string, b: string) => inkTouches(shaper, dl).some((t) => t.a === a && t.b === b);
const lineOf = (dl: DrawList, a: string) => dl.lines.findIndex((l) => dl.glyphs.slice(...l.glyphs).some((g) => g.slot === a));

test("a word that met its neighbour stands clear, its line as wide as before; a line with no gap too narrow is as it was", () => {
  for (const [kind, rawi, page, a, b] of PLACES) {
    const v = loadView(rawi, page), is = draw(v), was = off(() => draw(v)), k = lineOf(was, a);
    assert.ok(touching(was, a, b), `${a}, ${kind}: the floor off`);
    assert.ok(!touching(is, a, b), `${a}, ${kind}`);
    assert.ok(Math.abs(is.lines[k].width - was.lines[k].width) < 1e-6, `${a}, ${kind}: the line's width`);
    const same = is.lines.filter((l, i) => JSON.stringify(is.glyphs.slice(...l.glyphs)) === JSON.stringify(was.glyphs.slice(...was.lines[i].glyphs)));
    assert.ok(same.length > 0 && same.length < is.lines.length, `${a}, ${kind}: ${same.length} of ${is.lines.length} lines as before`);
  }
});

test("the floor only widens: a gap already clear is returned as it is", () => {
  const [, rawi, page, a] = PLACES[0];
  const line = loadView(rawi, page).lines.find((l) => l.type === "text" && l.items.some((i) => i.t === "word" && i.slot === a))!;
  const runs = lineRuns(shaper, line), k = runs.findIndex((r) => r.item.t === "word" && r.item.slot === a);
  const need = inkGap(shaper, runs[k], runs[k + 1], 100);
  assert.ok(need > 100, `${need}`);
  assert.equal(inkGap(shaper, runs[k], runs[k + 1], need + 50), need + 50);
  assert.equal(off(() => inkGap(shaper, runs[k], runs[k + 1], 100)), 100);
});
