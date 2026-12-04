/**
 * The marks drawn as text and bars, checked against each other and the text (web/scripts/mark_overlaps.ts,
 * web/test/marks_layout.test.ts). Boxes in page px; a glyph by its outline (sampled every 10 font units), so a bar
 * passing under a letter's box but clear of its ink is not counted. Text widths are estimated (no DOM): `TEXT_W` of
 * the font size per character, an upper bound for the sans-serif labels.
 */
import { outlinePolys, TEXT_W, type DrawList, type Pt } from "./layout.ts";
import type { Shaper } from "./shape.ts";

export { TEXT_W };
/** Two bars of different words on one level must stand this far apart end to end, px on the 1040 px page (a word
 *  gap is some 6 px: closer, neighbouring bars read as one line). */
export const BAR_GAP = 6;
/** The overlap kinds counted. */
export const KINDS = ["label-label", "label-bar", "label-glyph", "legend-legend", "bar-bar", "bar-glyph"] as const;
export type OverlapKind = (typeof KINDS)[number];
export interface Overlap { kind: OverlapKind; slot: string | null; other: string | null; box: Box }
type Box = [x0: number, y0: number, x1: number, y1: number];

/** A label decoration's box, page px (estimated width; the baseline at `y`). */
export function labelBox(d: { x: number; y: number; text: string; size: number; anchor: "start" | "middle" | "end" }): Box {
  const w = Array.from(d.text).length * d.size * TEXT_W;
  const x0 = d.anchor === "start" ? d.x : d.anchor === "middle" ? d.x - w / 2 : d.x - w;
  return [x0, d.y - d.size * 0.8, x0 + w, d.y + d.size * 0.25];
}
const meets = (a: Box, b: Box, gap = 0) => a[0] < b[2] + gap && b[0] < a[2] + gap && a[1] < b[3] + gap && b[1] < a[3] + gap;

const polyCache = new WeakMap<object, Map<number, Pt[][]>>();
/** Whether glyph `g`'s ink reaches into the font-unit rectangle [x0, x1] × [y0, y1] (y up). */
export function inkIn(src: Pick<Shaper, "glyphCommands">, g: number, x0: number, x1: number, y0: number, y1: number): boolean {
  let m = polyCache.get(src);
  if (!m) polyCache.set(src, (m = new Map()));
  let polys = m.get(g);
  if (!polys) m.set(g, (polys = outlinePolys(src.glyphCommands(g))));
  for (let x = x0; x <= x1 + 1e-9; x += Math.max(1, Math.min(10, x1 - x0))) {
    const ys: number[] = [];
    for (const p of polys) for (let i = 0; i < p.length; i++) {
      const [ax, ay] = p[i], [bx, by] = p[(i + 1) % p.length];
      if ((ax <= x && x < bx) || (bx <= x && x < ax)) ys.push(ay + (by - ay) * (x - ax) / (bx - ax));
    }
    ys.sort((u, v) => u - v);
    for (let i = 0; i + 1 < ys.length; i += 2) if (ys[i] < y1 && ys[i + 1] > y0) return true;
  }
  return false;
}

/**
 * The overlaps on a draw list: a bar label (a "label" decoration with `role` "bar", or before roles, anchored in the
 * middle) over another label, a bar other than its own, or a glyph's ink; a legend entry (swatch and text) over
 * another; two bars of different words on one level closer than `barGap` px (`BAR_GAP`) end to end; a bar over a glyph's ink.
 */
export function markOverlaps(shaper: Pick<Shaper, "glyphCommands" | "inkBounds">, dl: Pick<DrawList, "glyphs" | "decorations" | "scale">, barGap = BAR_GAP): Overlap[] {
  const out: Overlap[] = [];
  const labels = dl.decorations.filter((d) => d.kind === "label");
  const barLabels = labels.filter((d) => (d.role ?? (d.anchor === "middle" ? "bar" : undefined)) === "bar");
  const bars = dl.decorations.filter((d) => d.kind === "bar");
  const barBox = (b: (typeof bars)[number]): Box => [b.x1, b.y - b.width / 2, b.x2, b.y + b.width / 2];
  const gl = dl.glyphs.map((g) => {
    const [a, b, c, e] = shaper.inkBounds(g.g);
    const sx = g.scale * (g.sx ?? 1);
    return { g, box: (a === c ? null : [g.x + a * sx, g.y - e * g.scale, g.x + c * sx, g.y - b * g.scale]) as Box | null };
  });
  /** A glyph's ink in a page box. */
  const glyphIn = (q: { g: (typeof dl.glyphs)[number]; box: Box | null }, r: Box) => {
    if (!q.box || !meets(q.box, r)) return false;
    const sx = q.g.scale * (q.g.sx ?? 1);
    return inkIn(shaper, q.g.g, (r[0] - q.g.x) / sx, (r[2] - q.g.x) / sx, (q.g.y - r[3]) / q.g.scale, (q.g.y - r[1]) / q.g.scale);
  };
  const lb = barLabels.map((d) => ({ d, box: labelBox(d) }));
  // the bar a label belongs to: centred over it, its label distance above
  const own = (d: (typeof barLabels)[number]) => bars.find((b) => Math.abs((b.x1 + b.x2) / 2 - d.x) < 0.01 && d.y > b.y && d.y - b.y < 30 && b.colour === d.colour);
  lb.forEach(({ d, box }, i) => {
    const mine = own(d);
    for (let j = i + 1; j < lb.length; j++) if (meets(box, lb[j].box)) out.push({ kind: "label-label", slot: mine?.slot ?? null, other: own(lb[j].d)?.slot ?? null, box });
    for (const b of bars) if (b !== mine && meets(box, barBox(b))) out.push({ kind: "label-bar", slot: mine?.slot ?? null, other: b.slot, box });
    const hit = gl.find((q) => glyphIn(q, box));
    if (hit) out.push({ kind: "label-glyph", slot: mine?.slot ?? null, other: hit.g.slot, box });
  });
  // legend entries: a swatch rect and the label after it, both in the legend's rows
  const legendLabels = labels.filter((d) => (d.role ?? (d.anchor === "start" && d.size === 12 ? "legend" : undefined)) === "legend");
  const entries = legendLabels.map((d) => {
    const t = labelBox(d);
    return [Math.min(t[0], d.x - 16), t[1], t[2], t[3]] as Box;
  });
  entries.forEach((e, i) => { for (let j = i + 1; j < entries.length; j++) if (meets(e, entries[j])) out.push({ kind: "legend-legend", slot: null, other: null, box: e }); });
  bars.forEach((b, i) => {
    for (let j = i + 1; j < bars.length; j++) {
      const c = bars[j];
      if (c.slot === b.slot || Math.abs(c.y - b.y) > (b.width + c.width) / 2) continue;
      if (b.x1 < c.x2 + barGap && c.x1 < b.x2 + barGap) out.push({ kind: "bar-bar", slot: b.slot, other: c.slot, box: barBox(b) });
    }
    const hit = gl.find((q) => glyphIn(q, barBox(b)));
    if (hit) out.push({ kind: "bar-glyph", slot: b.slot, other: hit.g.slot, box: barBox(b) });
  });
  return out;
}
