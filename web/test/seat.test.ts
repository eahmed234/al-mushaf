/** The small alif (U+0670) with the tas-hīl dot (U+06EC) on one letter (layout/seats.ts SEAT; ruled 2026-12-10, Qālūn p493
 *  43:58:2): HarfBuzz sorts the two marks into one order and the font anchors the dot on the small alif's glyph at mid
 *  height, over its ink. `pieces` draws them as the prints do (build/tashil_alif/): on an alif the dot over the alif
 *  and the small alif after it; on another letter the small alif on the line with the dot over it. The words are read
 *  from the exported views (both contexts the engine writes), never typed here. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { letterIndex, lineRuns, naturalWidth, pieces, seatLetters, type Piece } from "../src/layout.ts";
import { seatFault } from "./faults.ts";
import { fitMadina, fitWidth, madinaGeometry } from "../src/justify.ts";
import { loadShaper, loadView, viewFiles } from "../scripts/node.ts";

const shaper = await loadShaper();
const DAGGER = "ٰ", DOT = "۬", ALIF = "ا";

/** Every word of the exported views with a letter carrying both marks: its view, line and item. */
type Found = { rawi: string; page: number; slot: string; text: string; dot?: [number, number][] };
const found: Found[] = [];
for (const { rawi, page } of viewFiles()) {
  const view = loadView(rawi, page);
  for (const l of view.lines) {
    if (l.type !== "text") continue;
    for (const it of l.items) {
      if (it.t !== "word" || !it.text || !it.text.includes(DOT) || !it.text.includes(DAGGER)) continue;
      const cps = Array.from(it.text);
      if (seatLetters(cps, letterIndex(cps)).size) found.push({ rawi, page, slot: it.slot, text: it.text, dot: it.dot });
    }
  }
}
const onAlif = (f: Found) => { const cps = Array.from(f.text); return [...seatLetters(cps, letterIndex(cps)).values()].some((s) => cps[s.base] === ALIF); };
/** The word with the two marks of each such letter in the other order (a word may be typed in either: 43:58:2 has U+06EC first, as KFGQPC). */
const swapped = (text: string) => text.replace(new RegExp(`${DAGGER}${DOT}|${DOT}${DAGGER}`, "gu"), (m) => m === DAGGER + DOT ? DOT + DAGGER : DAGGER + DOT);
/** The font's own drawing: the word shaped as it is, positions as HarfBuzz gives them (before SEAT). */
function raw(text: string): Piece[] {
  const letter = letterIndex(Array.from(text));
  let x = 0;
  return shaper.shapeWord(text).glyphs.map((g) => {
    const p = { g: g.g, x: x + g.dx, y: g.dy, scale: 1, ch: g.cl, letter: letter[g.cl] };
    x += g.ax;
    return p;
  });
}

test("the views hold both contexts: the pair on an alif and on another letter", () => {
  assert.ok(found.length >= 145, `${found.length} words`);
  assert.ok(found.some(onAlif) && found.some((f) => !onAlif(f)));
});

test("every such word: the dot over its seat, the small alif after the alif or on the line, as shaped and as its line's fit shapes it", () => {
  const geometry = madinaGeometry(1040, shaper.upem, fitWidth(false));
  const s = geometry.fontSize / shaper.upem, space = shaper.shapeWord(" ").advance;
  const pages = new Map<string, Found[]>();
  for (const f of found) pages.set(`${f.rawi}:${f.page}`, [...(pages.get(`${f.rawi}:${f.page}`) ?? []), f]);
  let fitted = 0;
  for (const [key, fs] of pages) {
    const [rawi, page] = key.split(":");
    const view = loadView(rawi, +page);
    for (const f of fs) {
      assert.equal(seatFault(shaper, f.text, pieces(shaper, f.text, undefined, undefined, f.dot ?? []).pieces), null);
      const line = view.lines.find((l) => l.type === "text" && l.items.some((it) => it.t === "word" && it.slot === f.slot))!;
      if (line.type !== "text") continue;
      const runs0 = lineRuns(shaper, line);
      const target = (geometry.width - geometry.marginLeft - geometry.marginRight) / s * (line.width ?? 1);
      const fit = fitMadina(runs0, { shaper, space, target, naturalWidth: naturalWidth(runs0, space), centred: line.width !== undefined,
        type: line.type, page: view.page, line });
      const run = fit.runs.find((r) => r.item.t === "word" && r.item.slot === f.slot)!;
      assert.equal(seatFault(shaper, run.text, run.pieces), null, `${key} ${f.slot}`);
      fitted++;
    }
  }
  assert.equal(fitted, found.length);
});

test("both mark orders draw the same, and as wide as the font shapes the word", () => {
  for (const f of found) {
    const sw = swapped(f.text);
    assert.notEqual(sw, f.text, f.slot);
    const a = pieces(shaper, f.text), b = pieces(shaper, sw);
    assert.equal(seatFault(shaper, sw, b.pieces), null);
    assert.deepEqual(a.pieces.map((p) => [p.g, p.x, p.y]), b.pieces.map((p) => [p.g, p.x, p.y]), f.slot);
    assert.equal(a.advance, shaper.shapeWord(f.text).advance, `${f.slot}: the word's width is the font's`);
  }
});

test("broken input: the font's own placement (the dot at mid height on the small alif) is caught, in both contexts", () => {
  // (in the order the font sorts the two marks into, each glyph keeps its own place in the text; in the other it gives both one)
  const sorted = (t: string) => t.replace(new RegExp(`${DOT}${DAGGER}`, "gu"), DAGGER + DOT);
  const alif = sorted(found.find(onAlif)!.text), other = sorted(found.find((f) => !onAlif(f))!.text);
  assert.match(seatFault(shaper, alif, raw(alif)) ?? "", /not above its alif|off its alif|overlaps/);
  assert.match(seatFault(shaper, other, raw(other)) ?? "", /not on the line|overlaps|not above/);
});

test("broken input: a dot moved back level with the small alif, a small alif left raised, a small alif before its alif", () => {
  const alif = found.find(onAlif)!, other = found.find((f) => !onAlif(f))!;
  const at = (t: string, cp: string) => Array.from(t).indexOf(cp);
  const a = pieces(shaper, alif.text).pieces, o = pieces(shaper, other.text).pieces;
  const aDot = at(alif.text, DOT), aDag = at(alif.text, DAGGER), oDag = at(other.text, DAGGER);
  const dag = a.find((p) => p.ch === aDag)!;
  assert.match(seatFault(shaper, alif.text, a.map((p) => (p.ch === aDot ? { ...p, x: dag.x, y: dag.y + 100 } : p))) ?? "", /not above|off its alif|overlaps/);
  assert.match(seatFault(shaper, other.text, o.map((p) => (p.ch === oDag ? { ...p, y: p.y + 150 } : p))) ?? "", /not on the line|overlaps|not above/);
  assert.match(seatFault(shaper, alif.text, a.map((p) => (p.ch === aDag ? { ...p, x: p.x + 400 } : p))) ?? "", /not after its alif|overlaps/);
});
