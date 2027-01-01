/** The small wāw or yāʾ over a kept seat (layout/seats.ts HAMZAH_PLACE: on the hamzah's place) and the tas-hīl dot below an alif (U+065C), in the
 *  stop forms that keep the rasm (docs/decisions.md 2026-12-16). The words are every such stop form the engine writes
 *  (seat_small_reference.json, from engine/examples/stop_references.rs) and every word of the exported views with a small letter
 *  on such a seat. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { letterIndex, pieces, SMALL_ON_SEAT, seatSmalls, type Piece } from "../src/layout.ts";
import { seatSmallFault } from "./faults.ts";
import { loadShaper, loadView, viewFiles } from "../scripts/node.ts";
import { fontGlyph } from "../src/shape.ts";

const shaper = await loadShaper();
const words: string[] = JSON.parse(readFileSync(new URL("./seat_small_reference.json", import.meta.url), "utf8"));
const has = (t: string) => { const c = Array.from(t); return seatSmalls(c, letterIndex(c)).length > 0; };
const inView: string[] = [];
for (const { rawi, page } of viewFiles()) for (const l of loadView(rawi, page).lines) if (l.type === "text")
  for (const it of l.items) if (it.t === "word" && it.text && has(it.text)) inView.push(it.text);
const onSeat = [...words.filter(has), ...new Set(inView)];
const DOT_BELOW = /اٜ/u;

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
const box = (q: Piece) => { const [a, b, c, d] = shaper.inkBounds(q.g); return [q.x + a * q.scale, q.y + b * q.scale, q.x + c * q.scale, q.y + d * q.scale]; };
/** The dot below an alif (or lām-alif): under its letter's ink, within its width, touching no other glyph. */
function dotFault(text: string, ps: readonly Piece[]): string | null {
  const cps = Array.from(text), letter = letterIndex(cps), dot = shaper.glyphOf(0x065c);
  for (let j = 0; j < cps.length; j++) {
    if (cps[j] !== "ٜ" || cps[j - 1] !== "ا") continue;
    // (the dot drawn as the eased hamzah's diamond, SIGN_FORMS: found by the font's glyph it stands in for)
    const o = ps.find((q) => q.letter === letter[j] && fontGlyph(shaper, q.g) === dot), b = ps.find((q) => q.ch === letter.indexOf(letter[j]))
      ?? ps.find((q) => q.letter === letter[j] && fontGlyph(shaper, q.g) !== dot);
    if (!o || !b) return `${text}: no dot or no alif`;
    const [x0, y0, x1, y1] = box(o), [b0, b1y, b1] = box(b);
    if (y1 > b1y + 1) return `${text}: the dot is not below its alif`;
    if ((x0 + x1) / 2 < b0 || (x0 + x1) / 2 > b1) return `${text}: the dot is off its alif`;
    for (const q of ps) {
      if (q === o) continue;
      const [a0, c0, a1, c1] = box(q);
      if (a1 > x0 && a0 < x1 && c1 > y0 && c0 < y1) return `${text}: the dot overlaps glyph ${q.g}`;
    }
  }
  return null;
}

test("every seat and sign pair the engine writes occurs here", () => {
  const pairs = new Set(onSeat.flatMap((t) => { const c = Array.from(t);
    return seatSmalls(c, letterIndex(c)).map((s) => c[s.base] + c[s.small]); }));
  for (const p of ["ىࣳ", "وۧ", "اۧ"]) assert.ok(pairs.has(p), `no ${p}`);
  assert.ok(words.some((t) => DOT_BELOW.test(t)) && words.some((t) => /ل[ً-ْ]*اٜ/u.test(t)));
});

test("the small letter is over its seat, clear of the rest, in every word", () => {
  for (const t of onSeat) assert.equal(seatSmallFault(shaper, t, pieces(shaper, t).pieces), null);
});

test("the dot below an alif is under it, lām-alif too", () => {
  for (const t of words.filter((w) => DOT_BELOW.test(w))) assert.equal(dotFault(t, pieces(shaper, t).pieces), null);
});

/** The broken input's placement (SMALL_ON_SEAT): centred over the seat's ink, `gap` over the
 *  seat and its own marks. */
function lifted(text: string): Piece[] {
  const cps = Array.from(text), ps = pieces(shaper, text).pieces.map((p) => ({ ...p }));
  for (const s of seatSmalls(cps, letterIndex(cps))) {
    const b = ps.find((q) => q.ch === s.base)!, g = shaper.glyphOf(cps[s.small].codePointAt(0)!), o = ps.find((q) => q.letter === b.letter && q.g === g);
    if (!o) continue;
    const [bx0, , bx1, by1] = shaper.inkBounds(b.g), [ox0, oy0, ox1] = shaper.inkBounds(o.g);
    let top = b.y + by1;
    for (const q of ps) if (q !== o && q !== b && q.letter === b.letter && q.y + shaper.inkBounds(q.g)[1] > 0) top = Math.max(top, q.y + shaper.inkBounds(q.g)[3]);
    o.scale = 1; o.x = b.x + (bx0 + bx1) / 2 - (ox0 + ox1) / 2; o.y = top + SMALL_ON_SEAT.gap - oy0;
  }
  return ps;
}

test("broken input: the font's own placement, the lifted placement before, a small letter moved off, a dot moved up, are caught", () => {
  const up = onSeat.map((t) => seatSmallFault(shaper, t, lifted(t)));
  assert.ok(up.filter((f) => f !== null && /hamzah's place/.test(f)).length > onSeat.length / 2, "the lifted placement passes");
  const caught = onSeat.filter((t) => seatSmallFault(shaper, t, raw(t)) !== null);
  assert.ok(caught.some((t) => t.includes("وۧ")) && caught.some((t) => t.includes("ىࣳ")), "raw placement passes");
  const t = onSeat[0], c = Array.from(t), { small } = seatSmalls(c, letterIndex(c))[0], g = shaper.glyphOf(c[small].codePointAt(0)!);
  assert.match(seatSmallFault(shaper, t, pieces(shaper, t).pieces.map((p) => (p.g === g ? { ...p, x: p.x - 80 } : p)))!, /hamzah's place|within 20/);
  assert.ok(words.some((w) => DOT_BELOW.test(w) && dotFault(w, raw(w)) !== null), "the font's dot passes");
  const d = words.find((w) => DOT_BELOW.test(w))!, dg = shaper.glyphOf(0x065c);
  assert.match(dotFault(d, pieces(shaper, d).pieces.map((p) => (fontGlyph(shaper, p.g) === dg ? { ...p, y: p.y + 600 } : p)))!, /not below|overlaps/);
});
