/**
 * The maddah's second form against its neighbours (src/madd.ts): each form-B sign (`DrawGlyph.maddB`) against
 * every other glyph drawn on the page, the line above included and the marks of its own word, by their outlines. The
 * pause signs' check is the model (`pauseCollisions`: within `min` font units, 40 = half `PAUSE_SIGN.clear`); outlines,
 * not boxes, since a maddah's box always meets its own letter's. The same measure of the ordinary maddahs is the
 * baseline the font itself sets.
 */
import { outlinePolys, type DrawGlyph, type DrawList, type Pt } from "./layout.ts";
import type { Shaper } from "./shape.ts";

/** An SVG path of absolute M / L / Q / C / Z commands (the font's glyph paths, src/madd_shapes.ts) as commands. */
export function pathCommands(d: string): { type: string; values: number[] }[] {
  const out: { type: string; values: number[] }[] = [];
  for (const m of d.matchAll(/([MLQCZ])([^MLQCZ]*)/g)) {
    out.push({ type: m[1], values: (m[2].match(/-?[\d.]+(?:e-?\d+)?/g) ?? []).map(Number) });
  }
  return out;
}

const polyCache = new Map<string, Pt[][]>();
/** A drawn glyph's outline, page px (y down). */
export function drawnPolys(shaper: Pick<Shaper, "glyphCommands">, g: DrawGlyph): Pt[][] {
  const key = g.path ?? `g${g.g}`;
  let ps = polyCache.get(key);
  if (!ps) polyCache.set(key, (ps = outlinePolys(g.path ? pathCommands(g.path) : shaper.glyphCommands(g.g))));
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
function segDist(p: Pt, a: Pt, b: Pt): number {
  const dx = b[0] - a[0], dy = b[1] - a[1], l = dx * dx + dy * dy;
  const t = l ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l)) : 0;
  return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
}
/** The distance between two outlines (0 where they meet or overlap), px. With `below`, a distance that is not below it
 *  may be given as Infinity: pieces whose boxes are `below` apart or more are not measured (the answer under `below` is
 *  exact). */
export function outlineDist(A: readonly Pt[][], B: readonly Pt[][], below = Infinity): number {
  const box = (p: readonly Pt[]) => { let a = Infinity, b = Infinity, c = -Infinity, e = -Infinity; for (const [x, y] of p) { if (x < a) a = x; if (x > c) c = x; if (y < b) b = y; if (y > e) e = y; } return [a, b, c, e]; };
  const bb = B.map(box);
  let best = Infinity;
  A.forEach((a) => {
    const [ax0, ay0, ax1, ay1] = box(a);
    B.forEach((b, k) => {
      const [bx0, by0, bx1, by1] = bb[k];
      if (Math.hypot(Math.max(0, ax0 - bx1, bx0 - ax1), Math.max(0, ay0 - by1, by0 - ay1)) >= Math.min(best, below)) return;
      if (a.some((p) => inside(p, b)) || b.some((p) => inside(p, a))) { best = 0; return; }
      for (const p of a) for (let i = 0; i < b.length; i++) best = Math.min(best, segDist(p, b[i], b[(i + 1) % b.length]));
      for (const p of b) for (let i = 0; i < a.length; i++) best = Math.min(best, segDist(p, a[i], a[(i + 1) % a.length]));
    });
  });
  return best;
}

export interface Clearance {
  /** Signs measured. */
  n: number;
  /** Within `min` font units of another glyph, and of those, touching it. */
  within: number;
  touching: number;
  /** The closest, font units. */
  min: number;
  hits: { slot: string | null; other: string | null; otherG: number; dist: number }[];
}

/** The signs `which` picks against every other glyph of the page, by outline, in font units. */
export function clearance(shaper: Pick<Shaper, "glyphCommands" | "inkBounds">, dl: Pick<DrawList, "glyphs" | "scale">,
  which: (g: DrawGlyph) => boolean, min = 40): Clearance {
  const reach = (min + 1) * dl.scale;
  const box = (g: DrawGlyph): [number, number, number, number] => {
    const [a, b, c, e] = shaper.inkBounds(g.g);
    const sx = g.scale * (g.sx ?? 1);
    return [g.x + Math.min(a, -200) * sx, g.y - (e + 300) * g.scale, g.x + Math.max(c, 500) * sx, g.y - b * g.scale];
  };
  const boxes = dl.glyphs.map(box);
  const out: Clearance = { n: 0, within: 0, touching: 0, min: Infinity, hits: [] };
  dl.glyphs.forEach((g, i) => {
    if (!which(g)) return;
    out.n++;
    const P = drawnPolys(shaper, g);
    let best = Infinity, hit: Clearance["hits"][number] | null = null;
    dl.glyphs.forEach((o, j) => {
      if (j === i) return;
      const p = boxes[i], q = boxes[j];
      if (q[0] - p[2] > reach || p[0] - q[2] > reach || q[1] - p[3] > reach || p[1] - q[3] > reach) return;
      const d = outlineDist(P, drawnPolys(shaper, o), best * dl.scale) / dl.scale;   // (exact below `best`)
      if (d < best) { best = d; hit = { slot: g.slot, other: o.slot, otherG: o.g, dist: d }; }
    });
    out.min = Math.min(out.min, best);
    if (best < min && hit) { out.within++; if (best === 0) out.touching++; out.hits.push(hit); }
  });
  return out;
}
