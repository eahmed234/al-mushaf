/** The sakt's small sīn over its letter (`SAKT`). */
import type { Shaper } from "../shape.ts";
import { DUAL_JOINING, RIGHT_JOINING, PAUSE } from "./chars.ts";
import { inkTop } from "./glyphs.ts";
import type { P } from "./types.ts";

/** The small high sīn (U+06DC), Abū Jaʿfar's sakt on the openings' letters: the font anchors it over a final alif or a
 *  sukūn (عِوَجَاۜ، بَلۡۜ) but not over a maddah or a bare letter (الٓمٓ، طه), where HarfBuzz leaves it at the pen on the
 *  baseline. `pieces` then sets each sīn over its own letter, as the Abū Jaʿfar print draws it (pp. 2, 235 at 500 dpi):
 *  centred on the letter's ink, `gap` units above the letter and its own marks (a maddah; not the pause sign), at
 *  `scale` of the font's size; every sīn of the word so, even one the font anchors (طه's hāʾ), so they match. Where a
 *  sīn would come within `clear` units of another glyph (a neighbour's sīn, maddah or body), the letters get room
 *  rather than the sign moving off its letter: a tatweel in the join between them (joined letters), else `step` units
 *  of space, repeated up to `tries` times. A pause sign stands left of them, its foot level with the highest sīn's and
 *  `pauseClear` units from any glyph at that height, past the word's end if need be. */
export const SAKT = { gap: 45, scale: 0.7, clear: 90, pauseClear: 120, step: 40, tries: 24 } as const;

/** The first sīn (in reading order) within `C` units of another glyph (not its own letter's, nor a pause sign: those
 *  are set clear of the signs), and that glyph: a base by its outline's top under the sīn, a mark by its box. */
export function saktHit(shaper: Pick<Shaper, "glyphCommands" | "inkBounds">, ps: readonly P[], sins: readonly P[], k: number,
  C: number, pause: (q: P) => boolean): { q: P; o: P } | undefined {
  for (const q of [...sins].sort((a, b) => a.letter - b.letter)) {
    const [sx0, sy0, sx1, sy1] = shaper.inkBounds(q.g).map((v) => v * (q.scale ?? k));
    const X0 = q.x + sx0 - C, X1 = q.x + sx1 + C, Y0 = q.y + sy0 - C, Y1 = q.y + sy1 + C;
    for (const o of ps) {
      if (o === q || o.kash || pause(o) || o.letter === q.letter) continue;
      const sc = o.scale ?? 1;
      const [ox0, oy0, ox1, oy1] = shaper.inkBounds(o.g).map((v) => v * sc);
      if (o.x + ox1 <= X0 || o.x + ox0 >= X1 || o.y + oy0 >= Y1) continue;
      const top = o.ax > 0 && sc === 1 ? o.y + inkTop(shaper, o.g, X0 - o.x, X1 - o.x) : o.y + oy1;
      if (top > Y0) return { q, o };
    }
  }
  return undefined;
}

/** Abū Jaʿfar's sakt signs (SAKT): every small sīn of the word over its own letter, and room between letters where a
 *  sīn would come within `clear` of another glyph. `shapeWith(kash)` shapes the word with tatweels after some letters. */
export function placeSakt(shaper: Shaper, sinG: number, cps: readonly string[], letter: readonly number[],
  shapeWith: (kash: ReadonlyMap<number, number>) => { ps: P[]; x: number }): { ps: P[]; x: number } {
  const k = SAKT.scale, C = SAKT.clear;
  const [sx0, sy0, sx1, sy1] = shaper.inkBounds(sinG).map((v) => v * k);
  const kash = new Map<number, number>(), room = new Map<number, number>();
  const nLetters = letter.length ? letter[letter.length - 1] + 1 : 0;
  const baseOf = (lt: number) => cps[letter.indexOf(lt)];
  const joins = (lt: number) => lt + 1 < nLetters && DUAL_JOINING.test(baseOf(lt)) &&
    (DUAL_JOINING.test(baseOf(lt + 1)) || RIGHT_JOINING.test(baseOf(lt + 1)));
  const pause = (q: P) => PAUSE.test(cps[q.ch]);
  let ps: P[] = [], x = 0;
  for (let t = 0; ; t++) {
    ({ ps, x } = shapeWith(kash));
    // space after letter j moves letters 0..j (right of it) rightwards
    for (const q of ps) for (const [j, v] of room) if (j >= q.letter) q.x += v;
    for (const v of room.values()) x += v;
    // each sīn over its own letter: centred on the base's ink, above the letter and its own marks
    const sins = ps.filter((q) => q.g === sinG);
    for (const q of sins) {
      const mine = ps.filter((o) => o.letter === q.letter && o.g !== sinG && !o.kash && !pause(o));
      const base = mine.find((o) => o.ax > 0) ?? mine[mine.length - 1];
      if (!base) continue;
      const [bx0, , bx1] = shaper.inkBounds(base.g);
      q.scale = k;
      q.x = base.x + (bx0 + bx1) / 2 - (sx0 + sx1) / 2;
      q.y = Math.max(...mine.map((o) => o.y + shaper.inkBounds(o.g)[3])) + SAKT.gap - sy0;
    }
    // a pause sign stands left of the signs, its foot level with the highest sīn's (as the print sets ج after الٓرۜ،
    // صٓۜ، طسٓۜ), clear of every glyph at that height; the word widens on its left if it passes the word's end
    const pauses = ps.filter(pause);
    if (pauses.length && sins.length) {
      const foot = Math.max(...sins.map((q) => q.y + sy0));
      const box = (r: P) => shaper.inkBounds(r.g).map((v) => v * (r.scale ?? 1));
      for (const o of pauses) {
        const [, oy0, , oy1] = box(o);
        o.y = foot - oy0;
        const Y0 = o.y + oy0 - SAKT.pauseClear, Y1 = o.y + oy1 + SAKT.pauseClear;
        const near = ps.filter((r) => !pause(r) && !r.kash && r.y + box(r)[3] > Y0 && r.y + box(r)[1] < Y1);
        const left = Math.min(...(near.length ? near : ps.filter((r) => !pause(r))).map((r) => r.x + box(r)[0]));
        o.x = left - SAKT.pauseClear - box(o)[2];
      }
      const under = -Math.min(0, ...pauses.map((o) => o.x + box(o)[0]));
      if (under > 0) { for (const r of ps) r.x += under; x += under; }
    }
    const hit = saktHit(shaper, ps, sins, k, C, pause);
    if (!hit || t === SAKT.tries) break;  // (left as it is after `tries`: no word of the Qurʾān needs as many)
    const { q, o } = hit;
    const j = Math.min(q.letter, o.letter);
    if (joins(j)) kash.set(j, (kash.get(j) ?? 0) + 1);
    else room.set(j, (room.get(j) ?? 0) + SAKT.step);
  }
  return { ps, x };
}
