/**
 * The words a stop changes in more than its last vowel and the length of its madd (Ḥamzah's and Hishām's hamzahs, the hāʾ of
 * the silence, al-Kisāʾī's hāʾ al-taʾnīth, an imālah read only at a stop): which they are, by the stop data and the page's own
 * words, and the small sign under each, so that the reader sees them before he stops.
 * The sign is a filled triangle under the word's end, a shape that nothing else on the page has, so it is read in black and
 * white too. No DOM.
 */
import { signValues, type Decoration, type DrawList, type Item, type WordBox } from "./layout.ts";
import { clearOf, drawnPolys, outlinePoints, type Pt } from "./outline.ts";
import type { Shaper } from "./shape.ts";
import type { Pack, PackItem } from "./pack.ts";
import { merged, type StopBundle, type StopPage, type StopRow } from "./stops.ts";

/** How many ways a word is stopped on: the forms with a name, or the values of its own option. 0 where the stop is the plain one. */
export function waysOf(row: StopRow | null | undefined): number {
  if (!row) return 0;
  const named = row.f.filter((f) => f[0] !== null).length;
  return Math.max(named ? row.f.length : 0, (row.o?.[1].length ?? 0) > 1 ? row.o![1].length : 0);
}
/** The imālah and taqlīl signs of a word's text (the tas-hīl dot under an alif is none: `signValues`). */
const imalas = (it: PackItem) => signValues(it as unknown as Item, new Map()).size;
/** Whether the stop draws on the word an imālah or taqlīl that it has not as it is read joined: al-Kisāʾī's of the hāʾ
 *  al-taʾnīth, and one of an alif that is read only at a stop (20:4:6). `joined` is the word on the page. The signs of the
 *  text are counted, not the rules, which can be renamed at a stop with nothing read otherwise (23:44:4). */
export function imalaAtStop(row: StopRow, joined: PackItem, items: StopBundle["items"]): boolean {
  const at = row.f[row.d ?? 0]?.[2]?.[joined.slot!];
  return at !== undefined && imalas(merged(joined, items[at])) > imalas(joined);
}

/** The words of a page to mark. `view`: the page's words read joined, the pack's default, which the stop data's items are
 *  set against. */
export function wordsToMark(page: Pick<StopPage, "stops">, items: StopBundle["items"], view: Pick<Pack["view"], "lines">): Set<string> {
  const joined = new Map(view.lines.flatMap((l) => l.items ?? []).filter((it) => it.t === "word").map((it) => [it.slot!, it] as const));
  return new Set(Object.entries(page.stops)
    .filter(([slot, row]) => waysOf(row) > 0 || (joined.has(slot) && imalaAtStop(row, joined.get(slot)!, items)))
    .map(([slot]) => slot));
}

/** The sign, font units: half its width, its height, the white round it, and the least where the place is tight; and the
 *  smaller sizes, as parts of it, where no place takes it whole. */
export const STOP_MARK = { half: 150, height: 190, clear: 70, least: 35, smaller: [0.85, 0.7] } as const;
export type StopMark = Extract<Decoration, { kind: "poly" }>;

/** Where each sign stands: under the word's end, below its ink and its bars; moved toward the word's start where the next line's ink
 *  or another word's bar would touch it. Where the letters' boxes leave no such place, the nearest one that their outlines do; a word
 *  with none has it under its end all the same.
 *  A sign that would read as the next line's, or that the above left on ink, is placed anew: a sign reads so where ink of a later line, nearer to it sideways than
 *  the sign is wide, reaches as high as its lowest point (or within the least white under it). Its new place is one that does not,
 *  clear of all ink: along the word with the full white, else with the least, else a smaller sign (`STOP_MARK.smaller`). */
export function stopMarks(dl: DrawList, shaper: Pick<Shaper, "inkBounds" | "glyphCommands">, slots: ReadonlySet<string>, colour: string): StopMark[] {
  const u = dl.scale, half = STOP_MARK.half * u, tall = STOP_MARK.height * u, clear = STOP_MARK.clear * u;
  const boxes = dl.glyphs.map((g) => {
    const [x0, y0, x1, y1] = shaper.inkBounds(g.g), k = g.scale * (g.sx ?? 1);
    return { x0: g.x + x0 * k, x1: g.x + x1 * k, top: g.y - y1 * g.scale, foot: g.y - y0 * g.scale };
  });
  const slotOf: (string | null)[] = dl.glyphs.map((g) => g.slot);
  for (const d of dl.decorations) if (d.kind === "bar") {
    boxes.push({ x0: Math.min(d.x1, d.x2), x1: Math.max(d.x1, d.x2), top: d.y - d.width, foot: d.y + d.width });
    slotOf.push(d.slot);
  }
  const lineOf = new Map(dl.lines.map((l) => [l.n, l]));
  // the line each piece of ink is on: its word's; for what is no word's (an āyah end, a pause sign between words) the first whose
  // baseline is not far above its foot; for a sūrah header's frame and the sajdah's line the first whose baseline is under its top
  const lineBySlot = new Map(dl.words.map((w) => [w.slot, w.line]));
  const lineUnder = (y: number) => dl.lines.find((l) => l.y > y)?.n ?? Infinity;
  const boxLine = boxes.map((b, i) => (slotOf[i] !== null ? lineBySlot.get(slotOf[i]!) : undefined) ?? lineUnder(b.foot - 700 * u));
  const rect = (x0: number, x1: number, top: number, foot: number): Pt[] => [[x0, top], [x1, top], [x1, foot], [x0, foot], [x0, top]];
  const shapes = dl.decorations.flatMap((d) => {
    const b = d.kind === "rule" ? [d.x1, d.x2, d.y - d.width / 2, d.y + d.width / 2]
      : d.kind === "frame" || d.kind === "rect" ? [d.x, d.x + d.w, d.y, d.y + d.h]
      : d.kind === "poly" && !d.slot ? [Math.min(...d.points.map((p) => p[0])), Math.max(...d.points.map((p) => p[0])), Math.min(...d.points.map((p) => p[1])), Math.max(...d.points.map((p) => p[1]))]
      : null;
    return b ? [{ x0: b[0], x1: b[1], top: b[2], foot: b[3], line: lineUnder(b[2]) }] : [];
  });
  const polysOf = (i: number): Pt[][] => (i < dl.glyphs.length ? drawnPolys(shaper, dl.glyphs[i]) : [rect(boxes[i].x0, boxes[i].x1, boxes[i].top, boxes[i].foot)]);
  // the box of what is drawn: a maddah in its second form is an outline of its own (`DrawGlyph.path`), a little off its
  // glyph's box, and is measured only where that box comes within `tall` of what is asked
  const outlined = new Map<number, (typeof boxes)[number]>();
  const drawn = (i: number) => {
    if (!dl.glyphs[i]?.path) return boxes[i];
    let b = outlined.get(i);
    if (!b) {
      const p = polysOf(i).flat(), xs = p.map((q) => q[0]), ys = p.map((q) => q[1]);
      outlined.set(i, (b = { x0: Math.min(...xs), x1: Math.max(...xs), top: Math.min(...ys), foot: Math.max(...ys) }));
    }
    return b;
  };
  const about = (b: (typeof boxes)[number], x0: number, x1: number, foot: number) => b.x1 >= x0 - tall && b.x0 <= x1 + tall && b.top < foot + tall;
  /** The ink of the lines under the word's that is near it and begins above `foot`, and then, between `a` and `b`, the highest
   *  point of that ink (Infinity: none). */
  const laterInk = (w: WordBox, foot: number) => {
    const a0 = w.x0 - 3 * half, b0 = w.x1 + 3 * half;
    const here = (s: { x0: number; x1: number; top: number }) => s.x1 >= a0 && s.x0 <= b0 && s.top < foot;
    const inks = [
      ...boxes.flatMap((s, i) => (boxLine[i] > w.line && about(s, a0, b0, foot) && here(drawn(i)) ? [{ ...drawn(i), polys: polysOf(i) }] : [])),
      ...shapes.filter((s) => s.line > w.line && here(s)).map((s) => ({ ...s, polys: [rect(s.x0, s.x1, s.top, s.foot)] })),
    ];
    const roof = (a: number, b: number) => {
      let top = Infinity;
      for (const s of inks) {
        if (s.x1 < a || s.x0 > b || s.top >= top) continue;
        for (const p of s.polys) for (let j = 0; j < p.length; j++) {
          const [x, y] = p[j], [X, Y] = p[(j + 1) % p.length], lo = Math.min(x, X), hi = Math.max(x, X);
          if (hi < a || lo > b || Math.min(y, Y) >= top) continue;
          const at = (to: number) => y + ((Y - y) * (Math.min(Math.max(to, lo), hi) - x)) / (X - x);
          top = Math.min(top, X === x ? Math.min(y, Y) : Math.min(at(a), at(b)));
        }
      }
      return top;
    };
    return { inks, roof };
  };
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
    let { x, y } = best, stuck = false;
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
      else stuck = true;
    }
    let size = 1, later: ReturnType<typeof laterInk> | undefined;
    const foot = y + tall + STOP_MARK.least * u;
    const under = () => (later ??= laterInk(w, Math.max(base + w.y1 - w.y0, foot)));
    /** The lowest a sign of size `k` at `x` may reach: the least white over the later lines' ink within the sign's own width. */
    const roof = (x: number, k: number) => under().roof(x - 3 * half * k, x + 3 * half * k) - STOP_MARK.least * u;
    // (by the boxes first: most signs have no box of a later line near them, and no outline is read for those)
    const boxed = (s: { x0: number; x1: number; top: number }) => s.x1 >= x - 3 * half && s.x0 <= x + 3 * half && s.top < foot;
    const astray = (boxes.some((s, i) => boxLine[i] > w.line && about(s, x - 3 * half, x + 3 * half, foot) && boxed(drawn(i))) || shapes.some((s) => s.line > w.line && boxed(s))) && y + tall > roof(x, 1);
    if (astray || stuck) {
      const low = Math.min(dl.height, base + (w.y1 - w.y0) * 0.8), top = base + STOP_MARK.least * u, step = half / 4;
      const inReach = boxes.flatMap((b, i) => (boxLine[i] <= w.line && b.x1 > w.x0 - half && b.x0 < w.x1 + half && b.foot > base - tall && b.top < low + tall ? [i] : []));
      const others = [...inReach.map(polysOf).flat(), ...under().inks.flatMap((s) => s.polys)];
      const end = w.x0 + half + clear, cost = ([px, py]: Pt) => Math.abs(px) + py * 0.5;
      const sizes: [number, number][] = [[1, STOP_MARK.clear], [1, STOP_MARK.least], ...STOP_MARK.smaller.map((k): [number, number] => [k, STOP_MARK.least])];
      for (const [k, white] of sizes) {
        const h = half * k, from = w.x0 + h + clear, to = Math.max(from, w.x1 - h - clear), places: Pt[] = [];
        for (let px = from; px <= to; px += step) {
          const deep = Math.min(low, roof(px, k));
          for (let py = top; py + tall * k <= deep; py += step) places.push([px - end, py - base]);
        }
        const own: Pt[] = [[end - h, base], [end + h, base], [end, base + tall * k], [end - h, base]];
        const found = clearOf(outlinePoints([own], h / 4), others, white * u, places.sort((a, b) => cost(a) - cost(b)));
        if (found) { x = end + found[0]; y = base + found[1]; size = k; break; }
      }
    }
    out.push({ kind: "poly", points: [[x - half * size, y], [x + half * size, y], [x, y + tall * size]], fill: colour, stroke: null, width: 0, slot: w.slot });
  }
  return out;
}
