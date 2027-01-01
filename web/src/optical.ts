/**
 * Word spacing by the ink, not by the letters' boxes. The font's space is the same after every letter, but a final yāʾ
 * sweeps back under the next word, a wāw or a rāʾ leans into it, and two alifs stand face to face: with one space width
 * some words look glued to the next and others adrift. `opticalOffsets` measures the white between each two words over
 * the height of the letters and gives each gap a little more or less than its share, so that the white looks even.
 * The offsets of a line add up to nothing: its width is unchanged.
 */
import type { Run } from "./layout/lines.ts";
import { outlinePolys, type Pt } from "./outline.ts";
import type { Shaper } from "./shape.ts";

type Src = Pick<Shaper, "glyphCommands" | "inkBounds">;

/** The heights looked at, font units: from under the tails of wāw and yāʾ to the alif's top (783), in bands. The marks
 *  over and under the letters are not counted: the eye reads the space between words off the letters. */
export const OPTICAL = {
  from: -200, to: 780, band: 70,
  /** White beyond this in one band counts no more: an open side (over a wāw, under a rāʾ) is not a wide space. */
  cap: 260,
  /** How much of the difference is made up (1: all of it), and the most one gap moves. */
  strength: 0.6, most: 70,
} as const;
const BANDS = Math.round((OPTICAL.to - OPTICAL.from) / OPTICAL.band);

const cache = new WeakMap<object, Map<number, Float64Array>>();
/** A glyph's ink per 10-unit row between its own bottom and top: [leftmost, rightmost] pairs, from its outline. */
function rowsOf(src: Src, g: number): Float64Array {
  let m = cache.get(src);
  if (!m) cache.set(src, (m = new Map()));
  const hit = m.get(g);
  if (hit) return hit;
  const [, y0, , y1] = src.inkBounds(g);
  const n = Math.max(1, Math.ceil((y1 - y0) / 10));
  const out = new Float64Array(2 * n);
  for (let k = 0; k < n; k++) { out[2 * k] = Infinity; out[2 * k + 1] = -Infinity; }
  const put = (x: number, y: number) => {
    const k = Math.min(n - 1, Math.max(0, Math.floor((y - y0) / 10)));
    out[2 * k] = Math.min(out[2 * k], x); out[2 * k + 1] = Math.max(out[2 * k + 1], x);
  };
  for (const p of outlinePolys(src.glyphCommands(g)) as Pt[][]) {
    p.forEach(([ax, ay], i) => {
      const [bx, by] = p[(i + 1) % p.length];
      const steps = Math.max(1, Math.ceil(Math.abs(by - ay) / 5));
      for (let t = 0; t < steps; t++) put(ax + (bx - ax) * t / steps, ay + (by - ay) * t / steps);
    });
  }
  m.set(g, out);
  return out;
}

/** The white inside a run at each end, per band: from its left edge to its ink, and from its ink to its right edge
 *  (negative where the ink leans out); `Infinity` in a band with no ink. */
export function whites(src: Src, run: Pick<Run, "pieces" | "advance">): { left: number[]; right: number[] } {
  const L = new Array<number>(BANDS).fill(Infinity), R = new Array<number>(BANDS).fill(-Infinity);
  for (const p of run.pieces) {
    if (p.over) continue;
    const [bx0, by0, bx1] = src.inkBounds(p.g);
    if (bx0 === bx1) continue;
    const rows = rowsOf(src, p.g);
    for (let k = 0; 2 * k < rows.length; k++) {
      if (rows[2 * k] === Infinity) continue;
      const b = Math.floor((p.y + (by0 + k * 10 + 5) * p.scale - OPTICAL.from) / OPTICAL.band);
      if (b < 0 || b >= BANDS) continue;
      L[b] = Math.min(L[b], p.x + rows[2 * k] * p.scale);
      R[b] = Math.max(R[b], p.x + rows[2 * k + 1] * p.scale);
    }
  }
  return { left: L, right: R.map((x) => run.advance - x) };
}

/** Per gap of a line, font units to add to its width (they add up to 0): less where the letters already leave white
 *  between the two words, more where they reach for each other. `space`: the space width they are measured at. */
export function opticalOffsets(src: Src, runs: readonly Pick<Run, "pieces" | "advance">[], space: number): number[] {
  if (runs.length < 3) return new Array(Math.max(0, runs.length - 1)).fill(0);
  const ws = runs.map((r) => whites(src, r));
  const seen = ws.slice(1).map((next, k) => {
    let sum = 0;
    for (let b = 0; b < BANDS; b++) sum += Math.min(OPTICAL.cap, Math.max(0, space + ws[k].left[b] + next.right[b]));
    return sum / BANDS;
  });
  const mean = (xs: readonly number[]) => xs.reduce((a, x) => a + x, 0) / xs.length;
  const m = mean(seen);
  const raw = seen.map((x) => Math.max(-OPTICAL.most, Math.min(OPTICAL.most, OPTICAL.strength * (m - x))));
  const off = mean(raw);   // (the limit can leave a remainder)
  return raw.map((x) => x - off);
}
