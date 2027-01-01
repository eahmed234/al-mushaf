/**
 * The stop of Khalaf and Khallād on 60:4:14 (p. 549): the small alif and its maddah stand over the standing dot, not over
 * the wāw (src/layout/marks.ts `DOT_STACK`). With the step off they are over the wāw, where the font sets them.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { DOT_STACK, pieces, type Piece } from "../src/layout.ts";
import { loadShaper } from "../scripts/node.ts";
import { touches } from "./form_checks.ts";

const shaper = await loadShaper();
const WITH = "\u0628\u064f\u0631\u064e\u0640\u06ec\u0640\u0653\u0670\u0648\u064f\u0627\u0652", WITHOUT = "بُرَـ۬ـٰوُاْ";
const SWAPPED = "\u0628\u064f\u0631\u064e\u0640\u06ec\u0640\u0670\u0653\u0648\u064f\u0627\u0652";   // (the two marks the other way round)
const off = <T>(f: () => T): T => {
  DOT_STACK.on = false;
  try { return f(); } finally { DOT_STACK.on = true; }
};
const box = (p: Piece) => { const [a, b, c, d] = shaper.inkBounds(p.g); return [p.x + a * p.scale, p.y + b * p.scale, p.x + c * p.scale, p.y + d * p.scale]; };
const mid = (p: Piece) => (box(p)[0] + box(p)[2]) / 2;
function parts(text: string, ps: readonly Piece[]) {
  const cps = Array.from(text), dot = cps.indexOf("\u06ec"), sign = shaper.glyphOf(0x0653);
  const on = (p: Piece) => p.over && p.ch > dot && p.ch < cps.indexOf("و");   // (the kashida's marks, told by their glyphs)
  return {
    dot: ps.find((p) => p.ch === dot)!, alif: ps.find((p) => on(p) && p.g !== sign)!, maddah: ps.find((p) => on(p) && p.g === sign),
    waw: ps.find((p) => cps[p.ch] === "و")!, damma: ps.filter((p) => cps[p.ch] === "\u064f").sort((a, b) => a.x - b.x)[0],
  };
}

test("the small alif stands over the dot, the maddah over it, nothing over the wāw but its ḍammah", () => {
  for (const text of [WITH, SWAPPED, WITHOUT]) {
    const is = pieces(shaper, text), s = parts(text, is.pieces), was = off(() => pieces(shaper, text)), w = parts(text, was.pieces);
    assert.ok(Math.abs(mid(s.alif) - mid(s.dot)) < 1 && box(s.alif)[1] > box(s.dot)[3], `${text}: ${box(s.alif)} over ${box(s.dot)}`);
    assert.ok(box(s.alif)[0] > box(s.waw)[2], `${text}: the alif clear of the wāw, to its right`);
    if (s.maddah) assert.ok(Math.abs(mid(s.maddah) - mid(s.alif)) < 1 && box(s.maddah)[1] > box(s.alif)[3], `${text}: ${box(s.maddah)}`);
    assert.deepEqual(touches(shaper, text, is.pieces), [], text);
    assert.deepEqual([s.dot.x, s.dot.y, is.advance], [w.dot.x, w.dot.y, was.advance], `${text}: the dot and the width as before`);
    assert.ok(mid(w.alif) < box(w.waw)[2], `${text}: the step off, the alif over the wāw`);
    // the ḍammah where the font sets it over a wāw with no small alif before it
    const bare = text.replace(/ـ(?:\u0653\u0670|\u0670\u0653?)/u, ""), b = parts(bare, pieces(shaper, bare).pieces);
    assert.deepEqual([s.damma.x - s.waw.x, s.damma.y - s.waw.y], [b.damma.x - b.waw.x, b.damma.y - b.waw.y], text);
  }
});

test("a wāw with the round zero has no stroke before it: the small alif is not there to be cleared", () => {
  // (SEAT_ZERO lengthens the join before such a wāw when the letter before crowds the zero; here that letter joins nothing)
  for (const text of ["\u0628\u064f\u0631\u064e\u0640\u06ec\u0640\u0653\u0670\u0648\u0652\u0627\u0652", "بُرَـ۬ـٰٓوْاْ", "بُرَـ۬ـٰوْاْ"]) {
    const cps = Array.from(text), stroke = (ps: readonly Piece[]) => ps.filter((p) => !p.over && cps[p.ch] === "ـ" && box(p)[2] > box(p)[0]).length;
    const is = pieces(shaper, text), was = off(() => pieces(shaper, text));
    assert.equal(stroke(is.pieces), 0, `${text}: a stroke is drawn`);
    assert.equal(stroke(was.pieces), 1, `${text}: the step off, the tatweel that clears the zero`);
    assert.deepEqual(touches(shaper, text, is.pieces), [], text);
  }
});
