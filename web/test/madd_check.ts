/**
 * The maddah's second form against its neighbours (src/madd.ts): each form-B sign (`DrawGlyph.maddB`) against
 * every other glyph drawn on the page, the line above included and the marks of its own word, by their outlines. The
 * pause signs' check is the model (`pauseCollisions`: within `min` font units, 40 = half `PAUSE_SIGN.clear`); outlines,
 * not boxes, since a maddah's box always meets its own letter's.
 */
import type { DrawGlyph, DrawList } from "../src/layout.ts";
import { drawnPolys, outlineDist } from "../src/outline.ts";
import type { Shaper } from "../src/shape.ts";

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
  const outlines: ReturnType<typeof drawnPolys>[] = [];   // (a glyph beside two signs is outlined once)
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
      const d = outlineDist(P, outlines[j] ??= drawnPolys(shaper, o), best * dl.scale) / dl.scale;   // (exact below `best`)
      if (d < best) { best = d; hit = { slot: g.slot, other: o.slot, otherG: o.g, dist: d }; }
    });
    out.min = Math.min(out.min, best);
    if (best < min && hit) { out.within++; if (best === 0) out.touching++; out.hits.push(hit); }
  });
  return out;
}
