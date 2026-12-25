/**
 * The words a stop changes in more than its last vowel (Ḥamzah's and Hishām's hamzahs, the hāʾ of the silence, al-Kisāʾī's hāʾ
 * al-taʾnīth): which they are, by the stop data, and the small sign under each, so that the reader sees them before he stops.
 * The sign is a filled triangle under the word's end, a shape that nothing else on the page has, so it is read in black and
 * white too. No DOM.
 */
import type { Decoration, DrawList } from "./layout.ts";
import { clearOf, drawnPolys, outlinePoints, type Pt } from "./outline.ts";
import type { Shaper } from "./shape.ts";
import type { StopPage, StopRow } from "./stops.ts";

/** How many ways a word is stopped on: the forms with a name, or the values of its own option. 0 where the stop is the plain one. */
export function waysOf(row: StopRow | null | undefined): number {
  if (!row) return 0;
  const named = row.f.filter((f) => f[0] !== null).length;
  return Math.max(named ? row.f.length : 0, (row.o?.[1].length ?? 0) > 1 ? row.o![1].length : 0);
}
/** The words of a page to mark. */
export const wordsToMark = (page: Pick<StopPage, "stops">): Set<string> =>
  new Set(Object.entries(page.stops).filter(([, row]) => waysOf(row) > 0).map(([slot]) => slot));

/** The sign, font units: half its width, its height, the white round it, and the least where the place is tight. */
export const STOP_MARK = { half: 150, height: 190, clear: 70, least: 35 } as const;
export type StopMark = Extract<Decoration, { kind: "poly" }>;

/** Where each sign stands: under the word's end, below its ink and its bars; moved toward the word's start where the next line's ink
 *  or another word's bar would touch it. Where the letters' boxes leave no such place, the nearest one that their outlines do; a word
 *  with none has it under its end all the same. */
export function stopMarks(dl: DrawList, shaper: Pick<Shaper, "inkBounds" | "glyphCommands">, slots: ReadonlySet<string>, colour: string): StopMark[] {
  const u = dl.scale, half = STOP_MARK.half * u, tall = STOP_MARK.height * u, clear = STOP_MARK.clear * u;
  const boxes = dl.glyphs.map((g) => {
    const [x0, y0, x1, y1] = shaper.inkBounds(g.g), k = g.scale * (g.sx ?? 1);
    return { x0: g.x + x0 * k, x1: g.x + x1 * k, top: g.y - y1 * g.scale, foot: g.y - y0 * g.scale };
  });
  for (const d of dl.decorations) if (d.kind === "bar") boxes.push({ x0: Math.min(d.x1, d.x2), x1: Math.max(d.x1, d.x2), top: d.y - d.width, foot: d.y + d.width });
  const lineOf = new Map(dl.lines.map((l) => [l.n, l]));
  const out: StopMark[] = [];
  for (const w of dl.words) {
    if (!slots.has(w.slot)) continue;
    const base = lineOf.get(w.line)!.y, mid = base + (w.y1 - w.y0) * 0.62;
    const at = (x: number) => {
      const near = boxes.filter((b) => b.x1 > x - half - clear && b.x0 < x + half + clear);
      // what stands on this line reaches down from it; what stands on the next begins under its middle
      const y = Math.max(base + clear * 2, ...near.filter((b) => b.top < mid && b.foot > base).map((b) => b.foot + clear));
      return { x, y, free: !near.some((b) => b.top >= mid && b.top < y + tall + clear) && y + tall < Math.min(dl.height, base + (w.y1 - w.y0) * 0.75) };
    };
    const from = w.x0 + half + clear, to = Math.max(from, w.x1 - half - clear);
    let best = at(from);
    if (!best.free) for (let x = from + half; x <= to; x += half) { const c = at(x); if (c.free) { best = c; break; } }
    let { x, y } = best;
    if (!best.free) {
      const top = base + STOP_MARK.least * u, low = Math.min(dl.height, base + (w.y1 - w.y0) * 0.8) - tall, step = half / 2, places: Pt[] = [];
      for (let py = top; py <= low; py += step) for (let px = from; px <= to; px += step) places.push([px - x, py - y]);
      const cost = ([dx, dy]: Pt) => Math.abs(dx) + Math.max(0, y + dy - base) * 0.5;
      const inReach = boxes.flatMap((b, i) => (b.x1 > from - 2 * half && b.x0 < to + 2 * half && b.foot > base - tall && b.top < low + 2 * tall ? [i] : []));
      const others = inReach.flatMap((i) => (i < dl.glyphs.length ? drawnPolys(shaper, dl.glyphs[i])
        : [[[boxes[i].x0, boxes[i].top], [boxes[i].x1, boxes[i].top], [boxes[i].x1, boxes[i].foot], [boxes[i].x0, boxes[i].foot], [boxes[i].x0, boxes[i].top]] as Pt[]]));
      const own: Pt[] = [[x - half, y], [x + half, y], [x, y + tall], [x - half, y]];
      const moved = clearOf(outlinePoints([own], half / 4), others, STOP_MARK.least * u, places.sort((a, b) => cost(a) - cost(b)));
      if (moved) { x += moved[0]; y += moved[1]; }
    }
    out.push({ kind: "poly", points: [[x - half, y], [x + half, y], [x, y + tall]], fill: colour, stroke: null, width: 0, slot: w.slot });
  }
  return out;
}
