/**
 * The page's setting on a screen: how far apart the lines stand, and what is left round them.
 *
 * The letters' size follows from the page's width and the width from the screen, so the only free measure is the line
 * pitch. `pagePitch` takes it from the reading area: the print's own (LINE_PITCH) where the height decides the page's size,
 * as on a wide screen, so that the letters are as large as they can be; more, up to PITCH_MAX, where the width decides it,
 * as on a phone, so that the lines fill the height and no strip is left empty under them.
 *
 * On some pages a deep letter, or the bar under a word, stands right over a high mark and the print's pitch would let them
 * touch. `lineNeeds` measures it on the outlines, and `lineShifts` opens that gap and takes the room from the other gaps
 * of the page, a hair each: the page keeps its height.
 */
import { layoutPage, outlinePolys, type DrawGlyph, type DrawList, type Geometry, type LayoutOptions, type PageView, type Pt } from "./layout.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH, madinaGeometry } from "./justify.ts";
import { pathCommands } from "./outline.ts";
import type { Shaper } from "./shape.ts";

/** The widest pitch: beyond it the lines no longer read as one page. */
export const PITCH_MAX = 2400;
/** The page as laid out: px wide, with 20 px margins at each side. */
export const PAGE_PX = 1040, MARGIN_PX = 20;
/** The lines of a muṣḥaf page: the Madinah print's, where a layout names no other (src/edition.ts). */
export const ROWS = 15;
/** Space over the first line box and under the last, font units: room for the highest mark of a first line (1,373 over
 *  the baseline, p. 581) and the deepest (802 under it, p. 294), of all pages of Ḥafṣ and Warsh, with some to spare. */
export const PAGE_TOP = 260, PAGE_BOTTOM = 400;
/** The least white between a line's ink and the next's, font units. */
export const LINE_CLEAR = 60;

/** The line pitch, font units, for a page drawn `w` × `h` CSS px at most (its margins counted in). In steps of 20 units,
 *  rounded down, so that a browser bar sliding away does not lay the page out again for a pixel. */
export function pagePitch(w: number, h: number, textWidth = DEFAULT_TEXT_WIDTH, rows = ROWS): number {
  if (!(w > 0) || !(h > 0)) return LINE_PITCH;
  const units = h / w * textWidth * PAGE_PX / (PAGE_PX - 2 * MARGIN_PX);
  const p = Math.floor((units - PAGE_TOP - PAGE_BOTTOM) / rows / 20) * 20;
  return Math.min(PITCH_MAX, Math.max(LINE_PITCH, p));
}

/** The reader's page at a pitch: madinaGeometry with the margins of a screen, a short page (1 and 2) in the middle. */
export function readerGeometry(upem: number, textWidth: number, pitch: number, rows = ROWS): Geometry {
  const g = madinaGeometry(PAGE_PX, upem, textWidth, pitch), u = g.fontSize / upem;
  return { ...g, top: PAGE_TOP * u, bottom: PAGE_BOTTOM * u, rows };
}

const COL = 20;   // font units per column
/** The ink of columns `from`, `from + 1`, …: the lowest and the highest point of each (NaN where it has none). */
interface Cols { from: number; lo: Float64Array; hi: Float64Array }
const cache = new WeakMap<object, Map<number | string, Cols>>();
/** A glyph's ink per COL-unit column: its lowest and highest point, from its outline (that of its own where it is drawn with
 *  one: the ṭūl sign, taller than the maddah it is made of). */
function columns(src: Pick<Shaper, "glyphCommands">, { g, path }: Pick<DrawGlyph, "g" | "path">): Cols {
  let m = cache.get(src);
  if (!m) cache.set(src, (m = new Map()));
  const key = path ?? g, hit = m.get(key);
  if (hit) return hit;
  const at = new Map<number, [lo: number, hi: number]>();
  for (const p of outlinePolys(path ? pathCommands(path) : src.glyphCommands(g)) as Pt[][]) {
    p.forEach(([ax, ay], i) => {
      const [bx, by] = p[(i + 1) % p.length];
      const steps = Math.max(1, Math.ceil(Math.abs(bx - ax) / (COL / 2)));
      for (let t = 0; t <= steps; t++) {
        const x = Math.floor((ax + (bx - ax) * t / steps) / COL), y = ay + (by - ay) * t / steps, c = at.get(x);
        if (!c) at.set(x, [y, y]); else { if (y < c[0]) c[0] = y; if (y > c[1]) c[1] = y; }
      }
    });
  }
  const xs = [...at.keys()], from = Math.min(...xs), n = xs.length ? Math.max(...xs) - from + 1 : 0;
  const out: Cols = { from, lo: new Float64Array(n).fill(NaN), hi: new Float64Array(n).fill(NaN) };
  for (const [x, [lo, hi]] of at) { out.lo[x - from] = lo; out.hi[x - from] = hi; }
  m.set(key, out);
  return out;
}

/** The furthest a line's ink reaches in each column of the page, -Infinity where it has none; it grows to the columns asked for. */
class Reach {
  from = 0;
  to = new Float64Array(0);
  /** Room for the columns a to b. */
  room(a: number, b: number): void {
    const n = this.to.length, end = this.from + n, more = n || 256;   // (twice as long at least, so that a line grows it a few times)
    if (n && a >= this.from && b < end) return;
    const from = n && a >= this.from ? this.from : a - more, to = new Float64Array((n && b < end ? end : b + 1 + more) - from).fill(-Infinity);
    if (n) to.set(this.to, this.from - from);
    this.from = from;
    this.to = to;
  }
  put(x: number, d: number): void {
    if (d > this.to[x - this.from]) this.to[x - this.from] = d;
  }
}

type Drawn = Pick<DrawList, "lines" | "glyphs" | "decorations" | "scale">;

/** Between each line and the next, the pitch at which their ink would just touch, font units. A bar under a word is ink of
 *  its line, and so is a sūrah header's frame. */
export function lineNeeds(src: Pick<Shaper, "glyphCommands">, dl: Drawn): number[] {
  const u = dl.scale;
  const ink = dl.lines.map((ln) => {
    const down = new Reach(), up = new Reach();
    for (let i = ln.glyphs[0]; i < ln.glyphs[1]; i++) {
      const q = dl.glyphs[i], s = q.scale / u, sx = s * (q.sx ?? 1), x0 = q.x / u, y0 = (ln.y - q.y) / u;   // (y up from the line)
      const { from, lo, hi } = columns(src, q), n = lo.length;
      if (!n) continue;
      const a = Math.floor((x0 + from * COL * sx) / COL), b = Math.floor((x0 + (from + n - 1) * COL * sx) / COL);
      down.room(Math.min(a, b), Math.max(a, b));
      up.room(Math.min(a, b), Math.max(a, b));
      for (let k = 0; k < n; k++) {
        if (lo[k] !== lo[k]) continue;   // (NaN: no ink)
        const x = Math.floor((x0 + (from + k) * COL * sx) / COL);
        down.put(x, -(y0 + lo[k] * s));
        up.put(x, y0 + hi[k] * s);
      }
    }
    return { down, up };
  });
  for (const b of dl.decorations) {
    if (b.kind === "frame") {
      const li = dl.lines.findIndex((l) => b.y < l.y && l.y < b.y + b.h);
      if (li < 0) continue;
      const { down, up } = ink[li], above = (dl.lines[li].y - b.y) / u, under = (b.y + b.h - dl.lines[li].y) / u;
      const x0 = Math.floor(b.x / u / COL), x1 = Math.floor((b.x + b.w) / u / COL);
      up.room(x0, x1);
      down.room(x0, x1);
      for (let x = x0; x <= x1; x++) { up.put(x, above); down.put(x, under); }
    }
    if (b.kind !== "bar") continue;
    let li = dl.lines.length - 1;
    while (li > 0 && dl.lines[li].y > b.y) li--;
    const d = (b.y + b.width / 2 - dl.lines[li].y) / u, { down } = ink[li], x0 = Math.floor(b.x1 / u / COL), x1 = Math.floor(b.x2 / u / COL);
    if (x1 >= x0) down.room(x0, x1);
    for (let x = x0; x <= x1; x++) down.put(x, d);
  }
  return ink.slice(1).map(({ up }, i) => {
    const { down } = ink[i];
    let need = 0;
    for (let x = Math.max(down.from, up.from - 1); x < Math.min(down.from + down.to.length, up.from + up.to.length + 1); x++) {
      const d = down.to[x - down.from], k = x - up.from;
      for (let e = k - 1; e <= k + 1; e++) if (d + up.to[e] > need) need = d + up.to[e];   // (undefined past the ends: never more)
    }
    return need;
  });
}

/** How far each line moves down from the even pitch, font units, so that every gap is at least its need and `clear`;
 *  null where the even pitch does. The first and the last line stay: the other gaps give what a tight one takes, evenly,
 *  none below its own need. (Where not even that is enough, the even pitch: no page needs it.) */
export function lineShifts(needs: readonly number[], pitch: number, clear = LINE_CLEAR): number[] | null {
  const least = needs.map((x) => (x > 0 ? x + clear : 0));
  if (least.every((x) => x <= pitch)) return null;
  const total = pitch * least.length;
  if (least.reduce((a, x) => a + x, 0) > total) return null;
  // the level L with Σ max(L, least) = total: settled by leaving out, one after another, the gaps wider than it
  let open = least.map((_, i) => i), level = pitch;
  for (;;) {
    const held = least.reduce((a, x, i) => a + (open.includes(i) ? 0 : x), 0);
    level = (total - held) / open.length;
    const keep = open.filter((i) => least[i] <= level);
    if (keep.length === open.length) break;
    open = keep;
  }
  const out = [0];
  least.forEach((x, i) => out.push(out[i] + Math.max(level, x) - pitch));
  out[out.length - 1] = 0;
  return out;
}

/** The geometry with the page's tight lines moved apart, or null where none is: `dl` laid out at `g`. */
function clearLines(src: Pick<Shaper, "glyphCommands">, dl: Drawn, g: Geometry): Geometry | null {
  const shift = lineShifts(lineNeeds(src, dl), g.lineHeight / dl.scale);
  return shift && { ...g, shift: shift.map((x) => x * dl.scale) };
}

/** A page laid out with its tight lines moved apart: laid out once on the even pitch, and again where a gap needs more
 *  (the words' shapes are kept, so the second time is a fraction of the first). */
export function layoutSpaced(shaper: Shaper, view: PageView, opt: LayoutOptions): DrawList {
  const dl = layoutPage(shaper, view, opt);
  const g = clearLines(shaper, dl, opt.geometry);
  return g ? layoutPage(shaper, view, { ...opt, geometry: g }) : dl;
}
