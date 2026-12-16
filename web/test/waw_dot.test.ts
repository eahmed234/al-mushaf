/** The tas-hīl dot on a wāw seat (layout.ts WAW_DOT): centred over the wāw, as KFGQPC (al-Bazzī, al-Dūrī) and the prints (p51)
 *  draw 3:15, clear of every other glyph, alone and as the line's fit shapes the word. The words are read from the
 *  exported views. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { letterIndex, lineRuns, naturalWidth, pieces, wawDots, wawFault, type Piece } from "../src/layout.ts";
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

test("broken input: the font's own placement, and a dot moved off its wāw, are caught", () => {
  for (const f of found) assert.match(wawFault(shaper, f.text, raw(f.text))!, /not above its wāw/);
  const { text } = found[0], cps = Array.from(text), { dot } = wawDots(cps, letterIndex(cps))[0];
  assert.match(wawFault(shaper, text, pieces(shaper, text).pieces.map((p) => (p.ch === dot ? { ...p, x: p.x - 80 } : p)))!, /off its wāw/);
});
