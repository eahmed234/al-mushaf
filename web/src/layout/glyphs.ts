/** Measures on a glyph's outline: where ink reaches, and the parts of a letter a sign or a colour is set by. */
import { outlinePolys, type Pt } from "../outline.ts";
import type { Shaper } from "../shape.ts";
import type { Piece } from "./types.ts";

// A glyph's left connector: the thin stroke on the baseline at its left end (the font's joining stroke is about 87
// units thick, its top at most ~125 units up where a kashida rises into the next letter). Measured on the outline: from
// the ink's left edge, while every vertical cut of the outline is at most JOIN_THICK thick (a body starts where the cut
// thickens: the medial hāʾ's loop at ~67 units, a kashida's tooth) and tops out at most
// JOIN_TOP, in JOIN_STEP steps; it ends at the last cut that is the stroke alone, so no sliver of the body (the tooth's
// tip leaning over the stroke, تَا) is taken with it. Cached per glyph id per shaper.
const JOIN_THICK = 100, JOIN_TOP = 130, JOIN_STEP = 2, JOIN_MIN = 20;
const exitCache = new WeakMap<object, Map<number, number>>();

/** Where glyph `g`'s left connector ends, font units in the glyph's own coordinates; 0 when it has none (its ink does
 *  not start at its origin, or no thin baseline stroke starts there). */
export function exitEnd(src: Pick<Shaper, "glyphCommands" | "inkBounds">, g: number): number {
  let m = exitCache.get(src);
  if (!m) exitCache.set(src, (m = new Map()));
  let v = m.get(g);
  if (v !== undefined) return v;
  v = 0;
  const [x0, , x1] = src.inkBounds(g);
  if (x1 > x0 && Math.abs(x0) <= 30) {
    const polys = outlinePolys(src.glyphCommands(g));
    let x = x0 + JOIN_STEP / 2;
    for (; x < x1; x += JOIN_STEP) {
      const [h, top] = verticalCut(polys, x);
      if (h <= 0 || h > JOIN_THICK || top > JOIN_TOP) break;
    }
    x -= JOIN_STEP;
    if (x - x0 >= JOIN_MIN) v = Math.min(x, x1);
  }
  m.set(g, v);
  return v;
}

/** A toothed letter before a final yāʾ (نِي): the font draws the yāʾ's head with the tooth's glyph, down its left side
 *  and under it. Where that head ends (the tooth's tip), font units; 0 where the glyph is no such one. The prints colour
 *  the head with the yāʾ (Abū Jaʿfar p236 يَٰبُنَيِّ). */
export const TOOTH = /^[\u0626\u0628\u062a\u062b\u0646\u064a\u0649]$/u, FINAL_YA = /^[\u0626\u0649\u064a]$/u, HEAD_BELOW = -60;
export function yaHeadEnd(src: Pick<Shaper, "glyphCommands" | "inkBounds">, g: number): number {
  const [x0, y0, x1] = src.inkBounds(g);
  if (Math.abs(x0) > 30 || y0 > HEAD_BELOW) return 0;
  const tip = outlinePolys(src.glyphCommands(g)).flat().reduce((a, b) => (b[1] > a[1] ? b : a));
  return tip[0] < x1 ? tip[0] : 0;
}

/** The outline's total ink height on the vertical line at x (even-odd) and its highest point there. */
export function verticalCut(polys: readonly Pt[][], x: number): [h: number, top: number] {
  const ys: number[] = [];
  for (const p of polys) {
    for (let i = 0; i < p.length; i++) {
      const [ax, ay] = p[i], [bx, by] = p[(i + 1) % p.length];
      if ((ax <= x && x < bx) || (bx <= x && x < ax)) ys.push(ay + (by - ay) * (x - ax) / (bx - ax));
    }
  }
  ys.sort((a, b) => a - b);
  let h = 0;
  for (let i = 0; i + 1 < ys.length; i += 2) h += ys[i + 1] - ys[i];
  return [h, ys.length ? ys[ys.length - 1] : -Infinity];
}

const stemCache = new WeakMap<object, Map<number, [number, number, number]>>();
/** A stem's head (an alif's): the x span of its ink across the height 85% of its top (under the slanted cut of its
 *  tip), and the top. */
export function stemHead(src: Pick<Shaper, "glyphCommands" | "inkBounds">, g: number): [number, number, number] {
  let m = stemCache.get(src);
  if (!m) stemCache.set(src, (m = new Map()));
  const hit = m.get(g);
  if (hit) return hit;
  const polys = outlinePolys(src.glyphCommands(g)), [x0, , x1, y1] = src.inkBounds(g);
  let a = Infinity, b = -Infinity;
  const yc = 0.85 * y1;
  for (let x = x0; x <= x1; x += 2) {
    const ys: number[] = [];
    for (const p of polys) for (let i = 0; i < p.length; i++) {
      const [ax, ay] = p[i], [bx, by] = p[(i + 1) % p.length];
      if ((ax <= x && x < bx) || (bx <= x && x < ax)) ys.push(ay + (by - ay) * (x - ax) / (bx - ax));
    }
    ys.sort((u, v) => u - v);
    for (let i = 0; i + 1 < ys.length; i += 2) if (ys[i] <= yc && ys[i + 1] >= yc) { a = Math.min(a, x); b = Math.max(b, x); }
  }
  const out: [number, number, number] = a <= b ? [a, b, y1] : [x0, x1, y1];
  m.set(g, out);
  return out;
}
const headCache = new WeakMap<object, Map<number, [number, number]>>();
/** The x span of a wāw glyph's head: where its outline reaches above 55% of its ink's top (its own units). */
export function wawHead(src: Pick<Shaper, "glyphCommands" | "inkBounds">, g: number): [number, number] {
  let m = headCache.get(src);
  if (!m) headCache.set(src, (m = new Map()));
  const hit = m.get(g);
  if (hit) return hit;
  const polys = outlinePolys(src.glyphCommands(g)), [x0, , x1, y1] = src.inkBounds(g);
  let a = Infinity, b = -Infinity;
  for (let x = x0; x <= x1; x += 4) if (verticalCut(polys, x)[1] >= 0.55 * y1) { a = Math.min(a, x); b = Math.max(b, x); }
  const out: [number, number] = a <= b ? [a, b] : [x0, x1];
  m.set(g, out);
  return out;
}

/** Whether glyph piece `q`'s ink reaches into the rectangle [X0, X1] × [Y0, Y1] (word units, y up), by its outline. */
export function inkMeets(src: Pick<Shaper, "glyphCommands" | "inkBounds">, q: { g: number; x: number; y: number; scale?: number },
  X0: number, X1: number, Y0: number, Y1: number): boolean {
  const sc = q.scale ?? 1, [gx0, gy0, gx1, gy1] = src.inkBounds(q.g);
  const x0 = Math.max((X0 - q.x) / sc, gx0), x1 = Math.min((X1 - q.x) / sc, gx1), y0 = (Y0 - q.y) / sc, y1 = (Y1 - q.y) / sc;
  if (x0 > x1 || gy1 <= y0 || gy0 >= y1) return false;
  let m = profileCache.get(src);
  if (!m) profileCache.set(src, (m = new Map()));
  let polys = m.get(q.g);
  if (!polys) m.set(q.g, (polys = outlinePolys(src.glyphCommands(q.g))));
  for (let x = x0; ; x = Math.min(x + 5, x1)) {
    const ys: number[] = [];
    for (const p of polys) for (let i = 0; i < p.length; i++) {
      const [ax, ay] = p[i], [bx, by] = p[(i + 1) % p.length];
      if ((ax <= x && x < bx) || (bx <= x && x < ax)) ys.push(ay + (by - ay) * (x - ax) / (bx - ax));
    }
    ys.sort((u, v) => u - v);
    for (let i = 0; i + 1 < ys.length; i += 2) if (ys[i] < y1 && ys[i + 1] > y0) return true;
    if (x >= x1) return false;
  }
}
const profileCache = new WeakMap<object, Map<number, Pt[][]>>();
/** The highest ink of glyph `g` over [xa, xb], its own units (sampled on the outline). */
export function inkTop(src: Pick<Shaper, "glyphCommands" | "inkBounds">, g: number, xa: number, xb: number): number {
  let m = profileCache.get(src);
  if (!m) profileCache.set(src, (m = new Map()));
  let polys = m.get(g);
  if (!polys) m.set(g, (polys = outlinePolys(src.glyphCommands(g))));
  const [x0, , x1] = src.inkBounds(g);
  const a = Math.max(xa, x0), b = Math.min(xb, x1);
  let top = -Infinity;
  for (let x = a; x <= b; x += 10) top = Math.max(top, verticalCut(polys, x)[1]);
  if (a <= b) top = Math.max(top, verticalCut(polys, b)[1]);
  return top;
}

/** A piece's outline where it stands (word units, y up). */
export function piecePolys(shaper: Pick<Shaper, "glyphCommands">, p: Piece, x = p.x, y = p.y): Pt[][] {
  let m = profileCache.get(shaper);
  if (!m) profileCache.set(shaper, (m = new Map()));
  let polys = m.get(p.g);
  if (!polys) m.set(p.g, (polys = outlinePolys(shaper.glyphCommands(p.g))));
  return polys.map((c) => c.map(([u, v]): Pt => [x + u * p.scale, y + v * p.scale]));
}
