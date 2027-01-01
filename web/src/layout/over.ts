/** The signs set on a page once its words are placed: the squares, the signs over a letter, the line under a letter. */
import { drawnPolys, outlinePoints, type Pt, clearOf } from "../outline.ts";
import { type Shaper, SIGN_SHAPE } from "../shape.ts";
import { letterIndex, MARK } from "./chars.ts";
import { inkMeets } from "./glyphs.ts";
import type { Run } from "./lines.ts";
import { SAKT } from "./sakt.ts";
import type { DrawGlyph, Piece } from "./types.ts";

/** The square under a lām with taghlīẓ (full) or a rāʾ with tarqīq (empty), font units: centred under its letter's ink and as
 *  high as `clear` from all ink of its line lets it stand, its top `top` under the baseline at the highest and its foot
 *  `foot` at the lowest (the bars under a word are at 620). Where the room is not under the letter's middle it goes up to
 *  `aside` to a side: the place that moves it least from the middle and from the line. */
export const SOUND_SIGN = { clear: 40, top: 70, foot: 590, aside: 160, step: 10 } as const;

/** Where a square's centre goes (line units: x from the page's left, y up from the baseline), under a letter whose ink is
 *  centred at `cx`; `ink`: the line's glyphs. null where no place in reach is clear. */
export function placeSquare(src: Pick<Shaper, "glyphCommands" | "inkBounds">, cx: number, ink: readonly { g: number; x: number; y: number; scale: number }[]): { x: number; y: number } | null {
  const S = SOUND_SIGN, h = SIGN_SHAPE.side / 2, C = S.clear;
  const near = ink.filter((q) => {
    const [a, , b] = src.inkBounds(q.g);
    return q.x + b * q.scale > cx - S.aside - h - C && q.x + a * q.scale < cx + S.aside + h + C;
  });
  let best: { x: number; y: number } | null = null, cost = Infinity;
  for (let d = 0; d <= S.aside; d += S.step) for (const x of d ? [cx + d, cx - d] : [cx]) {
    for (let y = -S.top - h; y - h >= -S.foot && d - y < cost; y -= S.step) {
      if (near.some((q) => inkMeets(src, q, x - h - C, x + h + C, y - h - C, y + h + C))) continue;
      best = { x, y }; cost = d - y;
    }
  }
  return best;
}

/** A sign over a letter that the text does not write (`overSigns`: the empty diamond, the small sīn), font units: centred over the
 *  letter's own highest mark, else over its ink, its foot `gap` above all of the letter; from there the least way up or
 *  aside that keeps it `clear` (the first that any place in reach has) from all ink of its line. The letters are never
 *  moved for it (the lines move apart where it needs them to: src/setting.ts). The sīn at the size of Abū Jaʿfar's (`SAKT`). */
export const OVER_SIGN = { gap: 40, clear: [40, 25, 12], pause: 25, reach: 400, step: 20 } as const;
const OVER_MOVES = (() => {
  const out: [number, number][] = [], S = OVER_SIGN;
  for (let up = 0; up <= S.reach; up += S.step) for (let x = -S.reach; x <= S.reach; x += S.step) if (Math.hypot(x, up) <= S.reach) out.push([x, up]);
  return out.sort((a, b) => Math.hypot(...a) - Math.hypot(...b) || b[1] - a[1] || b[0] - a[0]);
})();
/** Sets `sign` (its place not given yet) over the letter whose drawn glyphs are `own`, clear of `ink` (page px), its left edge not left
 *  of `from` (a pause sign after the word at a line's end keeps its distance). False where no place in reach is clear: it is then
 *  left right over its letter. */
export function placeOver(shaper: Pick<Shaper, "glyphCommands" | "inkBounds">, sign: DrawGlyph, own: readonly DrawGlyph[], ink: readonly DrawGlyph[], from = -Infinity): boolean {
  const s = sign.scale / (sign.g < 0x10000 ? SAKT.scale : 1), sx = sign.scale * (sign.sx ?? 1), [a, b, c] = shaper.inkBounds(sign.g);
  const box = (o: DrawGlyph) => { const [x0, , x1, y1] = shaper.inkBounds(o.g), k = o.scale * (o.sx ?? 1); return { cx: o.x + ((x0 + x1) / 2) * k, top: o.y - y1 * o.scale }; };
  const top = own.map(box).reduce((m, q) => (q.top < m.top ? q : m));
  sign.x = top.cx - ((a + c) / 2) * sx;
  sign.y = top.top - OVER_SIGN.gap * s + b * sign.scale;
  const R = (OVER_SIGN.reach + 700) * s;
  const by = ink.filter((o) => { const q = box(o); return Math.abs(q.cx - top.cx) < 2 * R && Math.abs(q.top - top.top) < 2 * R; });
  const near = by.filter((o) => o.mark !== "pause").flatMap((o) => drawnPolys(shaper, o));
  // (a pause sign by its whole box, as `pauseCollisions` reads it: the sign beside it, not in its crook)
  const whole = (o: DrawGlyph) => { const [x0, y0, x1, y1] = shaper.inkBounds(o.g), k = o.scale * (o.sx ?? 1); return [o.x + x0 * k, o.y - y1 * o.scale, o.x + x1 * k, o.y - y0 * o.scale]; };
  const [l, t, r, d] = whole(sign), pauses = by.filter((o) => o.mark === "pause").map(whole), min0 = OVER_SIGN.pause * s;
  const at = drawnPolys(shaper, sign).flatMap((p) => outlinePoints([p], 10 * s));
  const moves = OVER_MOVES.map(([x, up]) => [x * s, -up * s] as Pt)
    .filter(([x, y]) => (x === 0 || l + x >= from) && pauses.every((q) => Math.max(q[0] - r - x, l + x - q[2], q[1] - d - y, t + y - q[3]) >= min0));
  for (const min of OVER_SIGN.clear) {
    const m = clearOf(at, near, min * s, moves);
    if (m) { sign.x += m[0]; sign.y += m[1]; return true; }
  }
  return false;
}

/** Whether `sign`'s middle is beyond `pause`'s ink, on the side away from its word (to its left). */
export function pastPause(shaper: Pick<Shaper, "inkBounds">, sign: DrawGlyph, pause: DrawGlyph): boolean {
  const [a, , c] = shaper.inkBounds(sign.g), [p] = shaper.inkBounds(pause.g);
  return sign.x + ((a + c) / 2) * sign.scale * (sign.sx ?? 1) < pause.x + p * pause.scale * (pause.sx ?? 1);
}

/** The small ḍammah of a tanwīn before a sākin, as the prints set it (al-Kisāʾī's p. 86 and p. 264, their key p. 609): a ḍammah of
 *  `scale` on the upper of the tanwīn's two strokes, `gap` from it, font units. Over a letter the strokes stay. Under one it
 *  stands between the letter and the strokes, which go down with it, the least way (`reach` at most, `aside` to a side, which
 *  counts `sideways` times as far) that is `clear` of all other ink of the line, as `OVER_SIGN`. */
export const TANWIN_DAMM = { scale: 0.85, gap: 24, clear: OVER_SIGN.clear, reach: 640, aside: 160, sideways: 3, step: 20 } as const;
/** Sets `sign` on `tanwin`, the drawn glyph of its strokes, clear of `ink` (page px; `s` px a unit); `low`: the tanwīn is under its
 *  letter. False where no place in reach is clear: the strokes are then left where they were. */
export function placeDamma(shaper: Pick<Shaper, "glyphCommands" | "inkBounds">, sign: DrawGlyph, tanwin: DrawGlyph, low: boolean, ink: readonly DrawGlyph[], s: number): boolean {
  const T = TANWIN_DAMM, [a, b, c] = shaper.inkBounds(sign.g), [ta, , tc, td] = shaper.inkBounds(tanwin.g), tk = tanwin.scale * (tanwin.sx ?? 1);
  sign.x = tanwin.x + ((ta + tc) / 2) * tk - ((a + c) / 2) * sign.scale;
  sign.y = tanwin.y - td * tanwin.scale + b * sign.scale - T.gap * s;
  const points = (g: DrawGlyph) => drawnPolys(shaper, g).flatMap((p) => outlinePoints([p], 10 * s));
  // down onto the slope of the upper stroke
  const strokes = drawnPolys(shaper, tanwin), own = points(sign);
  let on = 0;
  while (on < td && clearOf(own, strokes, T.gap * s, [[0, (on + 4) * s]])) on += 4;
  sign.y += on * s;
  const at = points(sign), both = low ? [...at, ...points(tanwin)] : at;
  const box = (o: DrawGlyph) => { const [x0, y0, x1, y1] = shaper.inkBounds(o.g), k = o.scale * (o.sx ?? 1); return [o.x + x0 * k, o.y - y1 * o.scale, o.x + x1 * k, o.y - y0 * o.scale]; };
  const [l, t, r, d] = box(tanwin), R = (T.reach + 400) * s;
  const near = ink.filter((o) => { if (o === tanwin) return false; const q = box(o); return q[2] > l - R && q[0] < r + R && q[3] > t - R && q[1] < d + R; }).flatMap((o) => drawnPolys(shaper, o));
  const moves: Pt[] = [];
  for (let y = 0; y <= T.reach; y += T.step) for (let x = -T.aside; x <= T.aside; x += T.step) moves.push([x * s, (low ? y : -y) * s]);
  const far = ([x, y]: Pt) => Math.abs(x) * T.sideways + Math.abs(y);
  moves.sort((p, q) => far(p) - far(q) || q[0] - p[0]);
  // (over the letter the ḍammah moves alone, so not into its strokes)
  const free = low ? moves : moves.filter((m) => clearOf(at, strokes, (T.gap - 1) * s, [m]));
  for (const min of T.clear) {
    const m = clearOf(both, near, min * s, free);
    if (!m) continue;
    for (const g of low ? [sign, tanwin] : [sign]) { g.x += m[0]; g.y += m[1]; }
    return true;
  }
  return false;
}

/** The line under a letter (`Style.letterLine`), font units: `short` its least length (an alif's own ink is a third of it), its
 *  middle `gap` under all the word's ink over it and `level` under the baseline at the highest. */
export const LETTER_LINE = { short: 220, gap: 90, level: 240 } as const;
/** The lines under the letters any code point of which is `on`, neighbours as one: from `x0` to `x1` from the run's left, `y` under
 *  the baseline; `cp`: the first such code point. */
export function letterSpans(shaper: Pick<Shaper, "inkBounds">, run: Pick<Run, "text" | "pieces">, on: readonly boolean[]): { x0: number; x1: number; y: number; cp: number }[] {
  const cps = Array.from(run.text), letter = letterIndex(cps), out: { x0: number; x1: number; cp: number; last: number }[] = [];
  for (let j = 0; j < cps.length; j++) {
    if (!on[j] || out.at(-1)?.last === letter[j]) continue;
    const own = run.pieces.filter((p) => p.letter === letter[j]);
    const inkOf = (ps: readonly Piece[]) => ps.map((p) => { const [a, , b] = shaper.inkBounds(p.g); return [p.x + a * p.scale, p.x + b * p.scale]; }).filter(([a, b]) => b > a);
    // the letter's own ink, without its dots and signs; a letter that is a sign alone (the eased hamzah's diamond, 13:5:5; a small
    // alif on a kashida that is no glyph, 9:83:7): the sign's
    const ink = [own.filter((p) => !p.over && !MARK.test(cps[p.ch])), own.filter((p) => !p.over), own].map(inkOf).find((q) => q.length) ?? [];
    if (!ink.length) continue;
    let x0 = Math.min(...ink.map((q) => q[0])), x1 = Math.max(...ink.map((q) => q[1]));
    const short = (LETTER_LINE.short - (x1 - x0)) / 2;
    if (short > 0) { x0 -= short; x1 += short; }
    const prev = out.at(-1);
    if (prev && prev.last === letter[j] - 1) { prev.x0 = Math.min(prev.x0, x0); prev.x1 = Math.max(prev.x1, x1); prev.last = letter[j]; }
    else out.push({ x0, x1, cp: j, last: letter[j] });
  }
  return out.map(({ x0, x1, cp }) => {
    const over = run.pieces.map((p) => { const [a, b, c] = shaper.inkBounds(p.g); return [p.x + a * p.scale, p.x + c * p.scale, p.y + b * p.scale]; }).filter(([a, c]) => c > a && c > x0 && a < x1);
    return { x0, x1, cp, y: Math.max(LETTER_LINE.level, LETTER_LINE.gap - Math.min(...over.map((q) => q[2]))) };
  });
}
