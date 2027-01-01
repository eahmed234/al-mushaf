/** Glyph outlines as polygons, and the distance between two of them: for a sign placed by the ink about it (src/layout/) and for the
 *  checks of the drawn page (test/madd_check.ts). */
import type { DrawGlyph } from "./layout/types.ts";
import type { Shaper } from "./shape.ts";

export type Pt = [number, number];
export function outlinePolys(cmds: readonly { type: string; values: number[] }[]): Pt[][] {
  const out: Pt[][] = [];
  let cur: Pt[] = [], px = 0, py = 0;
  const N = 8;
  for (const c of cmds) {
    const v = c.values;
    if (c.type === "M") { if (cur.length) out.push(cur); cur = [[v[0], v[1]]]; [px, py] = [v[0], v[1]]; }
    else if (c.type === "L") { cur.push([v[0], v[1]]); [px, py] = [v[0], v[1]]; }
    else if (c.type === "Q") {
      for (let t = 1; t <= N; t++) {
        const u = t / N, a = (1 - u) ** 2, b = 2 * u * (1 - u), d = u * u;
        cur.push([a * px + b * v[0] + d * v[2], a * py + b * v[1] + d * v[3]]);
      }
      [px, py] = [v[2], v[3]];
    } else if (c.type === "C") {
      for (let t = 1; t <= N; t++) {
        const u = t / N, a = (1 - u) ** 3, b = 3 * u * (1 - u) ** 2, d = 3 * u * u * (1 - u), e = u ** 3;
        cur.push([a * px + b * v[0] + d * v[2] + e * v[4], a * py + b * v[1] + d * v[3] + e * v[5]]);
      }
      [px, py] = [v[4], v[5]];
    } else if (c.type === "Z") { if (cur.length) out.push(cur); cur = []; }
  }
  if (cur.length) out.push(cur);
  return out;
}

/** An SVG path of absolute M / L / Q / C / Z commands (the font's glyph paths, src/madd_shapes.ts) as commands. */
export function pathCommands(d: string): { type: string; values: number[] }[] {
  const out: { type: string; values: number[] }[] = [];
  for (const m of d.matchAll(/([MLQCZ])([^MLQCZ]*)/g)) {
    out.push({ type: m[1], values: (m[2].match(/-?[\d.]+(?:e-?\d+)?/g) ?? []).map(Number) });
  }
  return out;
}

const polyCache = new WeakMap<object, Map<string, Pt[][]>>();   // by font: a glyph number is one font's own
/** A drawn glyph's outline, page px (y down). */
export function drawnPolys(shaper: Pick<Shaper, "glyphCommands">, g: DrawGlyph): Pt[][] {
  const key = g.path ?? `g${g.g}`;
  let m = polyCache.get(shaper);
  if (!m) polyCache.set(shaper, (m = new Map()));
  let ps = m.get(key);
  if (!ps) m.set(key, (ps = outlinePolys(g.path ? pathCommands(g.path) : shaper.glyphCommands(g.g))));
  const sx = g.scale * (g.sx ?? 1);
  return ps.map((p) => p.map(([x, y]) => [g.x + x * sx, g.y - y * g.scale] as Pt));
}

function inside(p: Pt, poly: readonly Pt[]): boolean {
  let c = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if ((yi > p[1]) !== (yj > p[1]) && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) c = !c;
  }
  return c;
}
/** The distance from `p` to the segment a-b where it is `lim` at most, else some number over `lim`, found without working it out:
 *  the square root is taken only of one that can count (most segments are far off, and these two loops are most of a check's time). */
function segWithin(p: Pt, a: Pt, b: Pt, lim: number): number {
  const px = p[0], py = p[1], ax = a[0], ay = a[1], bx = b[0], by = b[1], over = lim + SLACK;
  // (both ends further than that on one side of the point: so is every point between them)
  if ((ax - px > over && bx - px > over) || (px - ax > over && px - bx > over) || (ay - py > over && by - py > over) || (py - ay > over && py - by > over)) return Infinity;
  const dx = bx - ax, dy = by - ay, l = dx * dx + dy * dy;
  const t = l ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / l)) : 0;
  const x = px - ax - t * dx, y = py - ay - t * dy;
  return x * x + y * y > over * over ? Infinity : Math.hypot(x, y);
}
/** px, over any rounding of a distance: what is skipped is further than asked for by more than this. */
const SLACK = 1e-6;
type Box = [x0: number, y0: number, x1: number, y1: number];
const boxOf = (p: readonly Pt[]): Box => {
  let a = Infinity, b = Infinity, c = -Infinity, e = -Infinity;
  for (const [x, y] of p) { if (x < a) a = x; if (x > c) c = x; if (y < b) b = y; if (y > e) e = y; }
  return [a, b, c, e];
};
/** Whether `p` is less than `lim` from the box (0 inside it): `Math.hypot` of the two ways out, which is taken only where
 *  neither one alone, or both at nothing, settles it. */
function nearer(p: Pt, b: Box, lim: number): boolean {
  const dx = Math.max(0, b[0] - p[0], p[0] - b[2]);
  if (dx >= lim) return false;
  const dy = Math.max(0, b[1] - p[1], p[1] - b[3]);
  return dy < lim && (dx === 0 || dy === 0 || Math.hypot(dx, dy) < lim);
}
/** Whether `p` is in the box, its edges with it. */
const boxed = (p: Pt, b: Box) => p[0] >= b[0] && p[0] <= b[2] && p[1] >= b[1] && p[1] <= b[3];

/** Whether an edge of `a` crosses one of `b`. Two outlines can cross with no corner of either inside the other (two thin
 *  strokes, as a plus), which neither `inside` nor a corner's distance shows. Only the edges that reach the part the two
 *  boxes share are tried. */
function crossing(a: readonly Pt[], ab: Box, b: readonly Pt[], bb: Box): boolean {
  const x0 = Math.max(ab[0], bb[0]), y0 = Math.max(ab[1], bb[1]), x1 = Math.min(ab[2], bb[2]), y1 = Math.min(ab[3], bb[3]);
  if (x0 > x1 || y0 > y1) return false;
  const edges = (p: readonly Pt[]) => {
    const out: number[] = [];
    for (let i = 0; i < p.length; i++) {
      const [px, py] = p[i], [qx, qy] = p[i + 1 === p.length ? 0 : i + 1];
      if ((px < x0 && qx < x0) || (px > x1 && qx > x1) || (py < y0 && qy < y0) || (py > y1 && qy > y1)) continue;
      out.push(px, py, qx, qy);
    }
    return out;
  };
  const ea = edges(a);
  if (!ea.length) return false;
  const eb = edges(b);
  for (let i = 0; i < ea.length; i += 4) {
    const ax = ea[i], ay = ea[i + 1], dx = ea[i + 2] - ax, dy = ea[i + 3] - ay;
    for (let j = 0; j < eb.length; j += 4) {
      const cx = eb[j], cy = eb[j + 1], ex = eb[j + 2] - cx, ey = eb[j + 3] - cy;
      // (each edge's ends on the two sides of the other: an end on the other edge is a distance of nothing, found as one)
      const s1 = dx * (cy - ay) - dy * (cx - ax), s2 = dx * (cy + ey - ay) - dy * (cx + ex - ax);
      if (!((s1 > 0 && s2 < 0) || (s1 < 0 && s2 > 0))) continue;
      const s3 = ex * (ay - cy) - ey * (ax - cx), s4 = ex * (ay + dy - cy) - ey * (ax + dx - cx);
      if ((s3 > 0 && s4 < 0) || (s3 < 0 && s4 > 0)) return true;
    }
  }
  return false;
}

/** The distance between two outlines (0 where they meet, overlap or cross), px. With `below`, a distance that is not below it
 *  may be given as Infinity: pieces whose boxes are `below` apart or more are not measured (the answer under `below` is
 *  exact). */
export function outlineDist(A: readonly Pt[][], B: readonly Pt[][], below = Infinity): number {
  const bb = B.map(boxOf);
  let best = Infinity;
  // (a point is measured only where the other's box is nearer than what is known, and is inside only where it is in the box)
  const near = (ps: readonly Pt[], q: readonly Pt[], qb: Box) => {
    for (const p of ps) {
      if (!nearer(p, qb, Math.min(best, below))) continue;
      for (let i = 0; i < q.length; i++) {
        const d = segWithin(p, q[i], q[i + 1 === q.length ? 0 : i + 1], best);
        if (d < best) best = d;
      }
    }
  };
  const within = (ps: readonly Pt[], q: readonly Pt[], qb: Box) => ps.some((p) => boxed(p, qb) && inside(p, q));
  for (const a of A) {
    const ab = boxOf(a);
    for (let k = 0; k < B.length; k++) {
      const b = B[k], [bx0, by0, bx1, by1] = bb[k];
      if (Math.hypot(Math.max(0, ab[0] - bx1, bx0 - ab[2]), Math.max(0, ab[1] - by1, by0 - ab[3])) >= Math.min(best, below)) continue;
      if (within(a, b, bb[k]) || within(b, a, ab) || crossing(a, ab, b, bb[k])) return 0;
      near(a, b, bb[k]);
      near(b, a, ab);
    }
  }
  return best;
}

/** An outline as points no further apart than `step` along its edges, those within `step / 2` of another left out: enough to tell
 *  whether it stands clear of others (`clearOf`). */
export function outlinePoints(polys: readonly Pt[][], step: number): Pt[] {
  const seen = new Map<string, Pt>();
  for (const p of polys) p.forEach(([ax, ay], i) => {
    const [bx, by] = p[(i + 1) % p.length], n = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) / step));
    for (let k = 0; k < n; k++) {
      const x = ax + ((bx - ax) * k) / n, y = ay + ((by - ay) * k) / n, key = `${Math.round((2 * x) / step)},${Math.round((2 * y) / step)}`;
      if (!seen.has(key)) seen.set(key, [x, y]);
    }
  });
  return [...seen.values()];
}
/** Of the moves (px, y down), the first that takes the points at least `min` from every outline of `others`; null where none does. */
export function clearOf(points: readonly Pt[], others: readonly Pt[][], min: number, moves: readonly Pt[]): Pt | null {
  const box = boxOf(points), reach = min + Math.max(0, ...moves.map((m) => Math.hypot(...m)));
  const O = others.map((q) => ({ q, b: boxOf(q) })).filter(({ b }) => Math.hypot(Math.max(0, box[0] - b[2], b[0] - box[2]), Math.max(0, box[1] - b[3], b[1] - box[3])) < reach);
  const meets = (p: Pt) => O.some(({ q, b }) => nearer(p, b, min) && (inside(p, q) || q.some((v, i) => segWithin(p, v, q[i + 1 === q.length ? 0 : i + 1], min) < min)));
  // the point that met last is tried first: most moves fail on it too (a search of a thousand moves is otherwise slow)
  const tried = [...points];
  return moves.find(([dx, dy]) => {
    const i = tried.findIndex(([x, y]) => meets([x + dx, y + dy]));
    if (i > 0) tried.unshift(...tried.splice(i, 1));
    return i < 0;
  }) ?? null;
}
