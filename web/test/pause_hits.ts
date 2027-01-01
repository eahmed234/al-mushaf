/** The pause-sign collision check, for the tests and scripts/pause_collisions.ts. */
import { PAUSE_SIGN } from "../src/layout/lines.ts";
import type { DrawList, DrawGlyph } from "../src/layout/types.ts";
import type { Shaper } from "../src/shape.ts";

/** A pause sign drawn too near another glyph: the sign's slot, the other glyph's slot (null: an āyah end or a mark),
 *  the distance between the two ink boxes (font units; negative: overlapping), and the sign's page box (px). */
export interface PauseHit { slot: string | null; other: string | null; g: number; otherG: number; dist: number; box: [number, number, number, number] }
/** Every pause sign of a draw list (`mark: "pause"`, or in "word" mode a glyph of U+06D6-U+06DB in the text) whose ink
 *  box comes within `min` font units of another glyph's ink box (the larger of the horizontal and vertical
 *  separations, as `saktFault` measures). Boxes, not outlines: a glyph's box can be wider than its ink, never
 *  narrower. */
export function pauseCollisions(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, dl: Pick<DrawList, "glyphs" | "scale">, min = PAUSE_SIGN.clear / 2): PauseHit[] {
  const signs = new Set<number>();
  for (let cp = 0x06d6; cp <= 0x06db; cp++) { const g = shaper.glyphOf(cp); if (g !== undefined) signs.add(g); }
  const box = (d: DrawGlyph): [number, number, number, number] | null => {
    const [a, b, c, e] = shaper.inkBounds(d.g);
    if (a === c) return null;
    const sx = d.scale * (d.sx ?? 1);
    return [d.x + a * sx, d.y - e * d.scale, d.x + c * sx, d.y - b * d.scale];
  };
  const boxes = dl.glyphs.map(box);
  const out: PauseHit[] = [];
  dl.glyphs.forEach((d, i) => {
    if (!(d.mark === "pause" || (d.mark === undefined && signs.has(d.g)))) return;
    const p = boxes[i];
    if (!p) return;
    let worst: PauseHit | null = null;
    dl.glyphs.forEach((o, j) => {
      const q = boxes[j];
      if (j === i || !q) return;
      const dx = Math.max(q[0] - p[2], p[0] - q[2]), dy = Math.max(q[1] - p[3], p[1] - q[3]);
      const dist = Math.max(dx, dy) / dl.scale;
      if (dist < min && (!worst || dist < worst.dist)) worst = { slot: d.slot, other: o.slot, g: d.g, otherG: o.g, dist, box: p };
    });
    if (worst) out.push(worst);
  });
  return out;
}
