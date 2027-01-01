/** The tas-hīl dot on a wāw seat (layout/seats.ts WAW_DOT): centred over the wāw's head, as KFGQPC (al-Bazzī, al-Dūrī) and the
 *  prints (p51) draw 3:15, clear of every other glyph's ink, alone and as the line's fit shapes the word. The words are
 *  read from the exported views, and the stop forms with the dot on a wāw seat from the engine
 *  (waw_dot_reference.json, made by engine/examples/stop_references.rs). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { inkMeets, letterIndex, lineRuns, naturalWidth, pieces, WAW_DOT, wawDots, wawHead, type Piece } from "../src/layout.ts";
import { wawFault } from "./faults.ts";
import { fitMadina, fitWidth, madinaGeometry } from "../src/justify.ts";
import { loadShaper, loadView, viewFiles } from "../scripts/node.ts";

const shaper = await loadShaper();
const has = (t: string) => { const c = Array.from(t); return wawDots(c, letterIndex(c)).length > 0; };
const found: { rawi: string; page: number; slot: string; text: string }[] = [];
for (const { rawi, page } of viewFiles()) {
  if (page !== 51 && page !== 453 && page !== 529) continue;
  for (const l of loadView(rawi, page).lines) if (l.type === "text")
    for (const it of l.items) if (it.t === "word" && it.text && has(it.text)) found.push({ rawi, page, slot: it.slot, text: it.text });
}
const stops: string[] = JSON.parse(readFileSync(new URL("./waw_dot_reference.json", import.meta.url), "utf8"));
/** The placement before 2026-12-16: the dot centred over the wāw's whole ink, tail included, and never moved for a
 *  neighbour. */
function centredOnBox(text: string): Piece[] {
  const cps = Array.from(text), ps = pieces(shaper, text).pieces.map((p) => ({ ...p }));
  for (const s of wawDots(cps, letterIndex(cps))) {
    const w = ps.find((q) => q.ch === s.base)!, o = ps.find((q) => q.ch === s.dot)!;
    const [wx0, , wx1, wy1] = shaper.inkBounds(w.g), [ox0, oy0, ox1] = shaper.inkBounds(o.g);
    o.x = w.x + (wx0 + wx1) / 2 - (ox0 + ox1) / 2;
    o.y = w.y + wy1 + 90 - oy0;
  }
  return ps;
}
/** The placement of 2026-12-16 before the hamzah's place (WAW_DOT): over the wāw's head, `gap` above its ink, raised over
 *  any sign before it within `clear` (a maddah). */
function lifted(text: string): Piece[] {
  const cps = Array.from(text), ps = pieces(shaper, text).pieces.map((p) => ({ ...p }));
  for (const s of wawDots(cps, letterIndex(cps))) {
    const w = ps.find((q) => q.ch === s.base)!, o = ps.find((q) => q.ch === s.dot)!;
    const [, , , wy1] = shaper.inkBounds(w.g), [ox0, oy0, ox1, oy1] = shaper.inkBounds(o.g), [h0, h1] = wawHead(shaper, w.g);
    o.scale = 1; o.x = w.x + (h0 + h1) / 2 - (ox0 + ox1) / 2; o.y = w.y + wy1 + WAW_DOT.gap - oy0;
    const C = WAW_DOT.clear;
    for (let t = 0; t < 8; t++) {
      const hit = ps.find((q) => q !== o && q !== w && q.letter < w.letter &&
        inkMeets(shaper, q, o.x + ox0 - C, o.x + ox1 + C, o.y + oy0 - C, o.y + oy1 + C));
      if (!hit) break;
      o.y = hit.y + shaper.inkBounds(hit.g)[3] * hit.scale + C - oy0 + 1;
    }
  }
  return ps;
}
/** The font's own drawing, positions as HarfBuzz gives them. */
function raw(text: string): Piece[] {
  const letter = letterIndex(Array.from(text));
  let x = 0;
  return shaper.shapeWord(text).glyphs.map((g) => {
    const p = { g: g.g, x: x + g.dx, y: g.dy, scale: 1, ch: g.cl, letter: letter[g.cl] };
    x += g.ax;
    return p;
  });
}

test("the dot is over its wāw at every place, alone and fitted to its line", () => {
  assert.ok(found.some((f) => f.slot === "3:15:2" && f.rawi === "warsh") && found.some((f) => f.rawi === "qalun"));
  const geometry = madinaGeometry(1040, shaper.upem, fitWidth(false));
  const s = geometry.fontSize / shaper.upem, space = shaper.shapeWord(" ").advance;
  for (const f of found) {
    const p = pieces(shaper, f.text);
    assert.equal(wawFault(shaper, f.text, p.pieces), null, `${f.rawi} ${f.slot}`);
    assert.equal(p.advance, shaper.shapeWord(f.text).advance, "the word's width is the font's");
    const view = loadView(f.rawi, f.page);
    const line = view.lines.find((l) => l.type === "text" && l.items.some((it) => it.t === "word" && it.slot === f.slot))!;
    if (line.type !== "text") continue;
    const runs0 = lineRuns(shaper, line);
    const target = (geometry.width - geometry.marginLeft - geometry.marginRight) / s * (line.width ?? 1);
    const fit = fitMadina(runs0, { shaper, space, target, naturalWidth: naturalWidth(runs0, space), centred: line.width !== undefined,
      type: line.type, page: view.page, line });
    const run = fit.runs.find((r) => r.item.t === "word" && r.item.slot === f.slot)!;
    assert.equal(wawFault(shaper, run.text, run.pieces), null, `${f.rawi} ${f.slot} in its line`);
  }
});

test("the dot is on its hamzah's place and clear of the rest in every stop form with it", () => {
  assert.ok(stops.length > 100);
  for (const t of stops) assert.equal(wawFault(shaper, t, pieces(shaper, t).pieces), null);
});

test("broken input: the placements before (over the whole ink; lifted over a maddah), and a dot moved onto its neighbour, are caught", () => {
  const all = [...stops, ...found.map((f) => f.text)];
  const old = all.map((t) => wawFault(shaper, t, centredOnBox(t)));
  assert.ok(old.every((f) => f !== null), "a dot over the whole ink passes");
  const up = all.filter((t) => /\u0653\u0648\u06ec/u.test(t)).map((t) => wawFault(shaper, t, lifted(t)));
  assert.ok(up.length > 10 && up.every((f) => f !== null && /hamzah's place/.test(f)), "a dot lifted over the maddah passes");
  const t = stops.find((w) => /\u0648\u06ec\u0647\u064f/u.test(w))!, cps = Array.from(t), { dot } = wawDots(cps, letterIndex(cps))[0];
  const ps = pieces(shaper, t).pieces, damma = ps.find((p) => p.ch === cps.indexOf("\u064f", dot))!;
  assert.match(wawFault(shaper, t, ps.map((p) => (p.ch === dot ? { ...p, x: damma.x, y: damma.y + 60 } : p)))!, /hamzah's place|within 20/);
});

test("broken input: the font's own placement, and a dot moved off its wāw, are caught", () => {
  for (const f of found) assert.match(wawFault(shaper, f.text, raw(f.text))!, /hamzah's place|not above/);
  const { text } = found[0], cps = Array.from(text), { dot } = wawDots(cps, letterIndex(cps))[0];
  assert.match(wawFault(shaper, text, pieces(shaper, text).pieces.map((p) => (p.ch === dot ? { ...p, x: p.x - 80 } : p)))!, /hamzah's place/);
});
