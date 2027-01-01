/** The madd signs and the small letters on a drawn line: the ṭūl sign, and a sign moved clear of the ink about it. */
import { type Shape, maddShape } from "../madd_shapes.ts";
import { MADDAH } from "../madd.ts";
import { type Pt, outlinePoints, outlinePolys, pathCommands, drawnPolys, clearOf } from "../outline.ts";
import { type Shaper, SIGN_GLYPH } from "../shape.ts";
import { letterIndex } from "./chars.ts";
import type { Piece, DrawGlyph } from "./types.ts";

const shapeCache = new WeakMap<object, Shape>();
/** The ṭūl sign (src/madd_shapes.ts), built on the font's maddah (its outline and ink box). */
export function tulShape(shaper: Pick<Shaper, "glyphPath" | "inkBounds">, maddahG: number): Shape {
  let s = shapeCache.get(shaper);
  if (!s) {
    const b = shaper.inkBounds(maddahG);
    s = maddShape({ d: shaper.glyphPath(maddahG) ?? "", box: [b[0], b[1], b[2], b[3]] });
    shapeCache.set(shaper, s);
  }
  return s;
}

/** A maddah on a letter with a sukūn (a līn before a hamzah: شَيۡءٖ), either form: its foot this many font units above the
 *  sukūn's top, as the printed muṣḥaf of Warsh sets it (p. 4, 2:20). The Madinah text never has the two together, so its font
 *  does not place them; the IndoPak font does (اَنِّيْٓ), and its place is kept. */
export const MADD_OVER_SUKUN = 88;
/** Font units a ṭūl sign keeps from the other ink of its word (the next where no place in reach has the first), and the
 *  steps and the furthest it is moved for them. */
export const TUL_CLEAR = [20, 14, 8], TUL_STEP = 12, TUL_REACH = 156;
/** An ordinary maddah is moved the same way where it comes nearer than the ṭūl sign's clearance to other ink: the short form
 *  that stands for the length in the IndoPak script, where the font has room for its long one alone (18:98:11, 37:31:6), and
 *  the few places where the font's own room is less. Where no place of the search's 12-unit
 *  steps has that clearance, either sign takes one between the steps if it is within `TUL_NEAR` of where the steps left it
 *  (up, aside or a little down): most need 2 to 12 units. `on: false`: an ordinary maddah stays down to 10 units from ink
 *  and no place between the steps is looked for (the broken input of web/test/madd_lengths.test.ts). */
export const MADD_CLEARED = { on: true };
export const maddahNear = () => (MADD_CLEARED.on ? TUL_CLEAR[0] : 10);
export const TUL_NEAR = 48, TUL_FINE = 2;
const TUL_MOVES = (() => {
  const out: [number, number][] = [];
  for (let up = 0; up <= TUL_REACH; up += TUL_STEP) for (let x = -TUL_REACH; x <= TUL_REACH; x += TUL_STEP) if (Math.hypot(x, up) <= TUL_REACH) out.push([x, up]);
  return out.sort((a, b) => Math.hypot(...a) - Math.hypot(...b) || b[1] - a[1] || b[0] - a[0]);
})();
const TUL_NEAR_MOVES = (() => {
  const out: [number, number][] = [];
  for (let up = -TUL_NEAR; up <= TUL_NEAR; up += TUL_FINE) for (let x = -TUL_NEAR; x <= TUL_NEAR; x += TUL_FINE) if (Math.hypot(x, up) <= TUL_NEAR) out.push([x, up]);
  return out.sort((a, b) => Math.hypot(...a) - Math.hypot(...b) || b[1] - a[1] || b[0] - a[0]);
})();
/** The madd sign on a small letter (a small wāw or yāʾ, U+06E5-U+06E7, U+08F3). The font sets its maddah right of their ink
 *  (the small wāw's 74 units, the small high yāʾ's 102, and on it): the sign, either form, is centred over the small
 *  letter's ink and only raised from there, never moved aside. Not the dagger alif, whose maddah the font sets within 35
 *  units of it. The same for a hamzah over a standing kasrah in the IndoPak script (`smallUnder`). `on: false`: the font's
 *  place (the broken input of web/test/madd.test.ts and madd_collisions.test.ts). */
export const SMALL_CENTRED = { on: true };
const SMALL_LETTER = /^[\u06e5-\u06e7\u08f3]$/u;
/** The piece that maddah piece `m` is to be centred over, where the font sets it elsewhere: the small letter it stands on
 *  (the character before the maddah among its letter's), or the hamzah over a standing kasrah on a kashida (the IndoPak
 *  script's long ī after a hamzah: Warsh's النَّبِيْٓـ͏ٔ͏ٖٓنَ, whose sign the font sets back over the yāʾ before, on its sukūn). */
export function smallUnder(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, run: readonly Piece[], m: Piece, cps: readonly string[]): Piece | undefined {
  const letter = letterIndex(cps), at = cps.findIndex((c, j) => c === MADDAH && letter[j] === m.letter);
  if (at >= 4 && cps[at - 1] === "\u0656" && cps.slice(at - 4, at).includes("\u0654")) {
    const top = (q: Piece) => q.y + shaper.inkBounds(q.g)[3] * q.scale;
    return run.filter((q) => q.letter === m.letter && q !== m).sort((a, b) => top(b) - top(a))[0];   // (the hamzah stands highest)
  }
  if (at < 1 || !SMALL_LETTER.test(cps[at - 1])) return undefined;
  const g = shaper.glyphOf(cps[at - 1].codePointAt(0)!);
  return run.find((q) => q.letter === m.letter && q.g === g);
}
const signPoints = new WeakMap<object, Map<number | string, Pt[]>>();
/** Points along the sign's outline where it is drawn, page px (those of its shape kept, by font). */
export function pointsOf(shaper: Pick<Shaper, "glyphCommands">, sign: DrawGlyph): Pt[] {
  let of = signPoints.get(shaper);
  if (!of) signPoints.set(shaper, (of = new Map()));
  const key = sign.path ?? sign.g;
  let P = of.get(key);
  if (!P) of.set(key, (P = outlinePoints(outlinePolys(sign.path ? pathCommands(sign.path) : shaper.glyphCommands(sign.g)), 10)));
  return P.map(([x, y]) => [sign.x + x * sign.scale * (sign.sx ?? 1), sign.y - y * sign.scale] as Pt);
}
/** Where a ṭūl sign goes, font units from its place by the font's maddah (right, up): nowhere where it is clear there, else the
 *  least way up or aside that is. The font leaves room for its maddah alone, and the upright of
 *  the sign reaches into it (the shaddah after the alif in the IndoPak font, the small sīn of Abū Jaʿfar's الٓمٓصٓ).
 *  `upOnly`: no way aside (a sign centred on a small letter, `SMALL_CENTRED`). */
export function tulMove(shaper: Pick<Shaper, "glyphCommands">, sign: DrawGlyph, others: readonly DrawGlyph[], near = TUL_CLEAR[0], upOnly = false): [number, number] {
  const s = sign.scale;
  const at = pointsOf(shaper, sign), ink = others.flatMap((o) => drawnPolys(shaper, o));
  if (near < TUL_CLEAR[0] && clearOf(at, ink, near * s, [[0, 0]])) return [0, 0];
  const find = (list: readonly (readonly [number, number])[], min: number): [number, number] | null => {
    const m = clearOf(at, ink, min * s, list.filter(([x]) => !upOnly || !x).map(([x, up]) => [x * s, -up * s] as Pt));
    return m && [m[0] / s, -m[1] / s];
  };
  let got: [number, number] = [0, 0];
  for (const min of TUL_CLEAR) {
    const m = find(TUL_MOVES, min);
    if (m && min === TUL_CLEAR[0]) return m;
    if (m) { got = m; break; }
  }
  if (!MADD_CLEARED.on) return got;
  // no step has the first clearance: a place between the steps, about where the search settled
  const about = TUL_NEAR_MOVES.map(([x, up]): [number, number] => [got[0] + x, got[1] + up]).sort((a, b) => Math.hypot(...a) - Math.hypot(...b) || b[1] - a[1] || b[0] - a[0]);
  return find(about, TUL_CLEAR[0]) ?? got;
}
/** `on: false`: each sign held to its own word alone (the broken input of web/test/madd_collisions.test.ts). */
export const LINE_CLEARED = { on: true };
/** A madd sign against the ink of its line outside its own word (`line[from, to)` is the word): the word's own is seen to as
 *  the sign is placed, this once the whole line is drawn. Where another word's ink or a pause sign comes nearer than `near`
 *  font units (the round zero of يَرَوَاْ under Warsh's maddah of آٰيَةٗ, 54:2:2-3, p. 528), the sign goes the least way up or
 *  aside that is clear of all of the line's ink (`tulMove`); else it stays. `box`: a glyph's ink box in its own frame. */
export function clearOfLine(shaper: Pick<Shaper, "glyphCommands">, sign: DrawGlyph, line: readonly DrawGlyph[], [from, to]: readonly [number, number],
  box: (g: DrawGlyph) => readonly number[], near: number, upOnly: boolean): void {
  const across = (g: DrawGlyph) => {
    const [a, , b] = box(g), sx = g.scale * (g.sx ?? 1);
    return [g.x + a * sx, g.x + b * sx];
  };
  const [l, r] = across(sign), within = (reach: number) => (o: DrawGlyph) => {
    const [a, b] = across(o);
    return o !== sign && a < r + reach * sign.scale && b > l - reach * sign.scale;
  };
  const others = line.filter((o, i) => (i < from || i >= to) && within(near)(o));
  if (!others.length) return;
  if (clearOf(pointsOf(shaper, sign), others.flatMap((o) => drawnPolys(shaper, o)), near * sign.scale, [[0, 0]])) return;
  const [mx, up] = tulMove(shaper, sign, line.filter(within(TUL_REACH + TUL_CLEAR[0])), near, upOnly);
  sign.x += mx * sign.scale; sign.y -= up * sign.scale;
}
/** A tas-hīl dot over a maddah that has no place clear of it and of the letter (ءَا۬مَنتُم in the IndoPak script, the maddah
 *  between the small alif and its dot: 7:123:3, p. 165): the sign is placed as if the dot were not there, and the dot goes up
 *  over it, the least that clears it, `TUL_NEAR` at most. `word`: the word's glyphs, the sign among them. */
export function liftDot(shaper: Pick<Shaper, "glyphCommands">, sign: DrawGlyph, word: readonly DrawGlyph[], near: number, upOnly: boolean): void {
  const s = sign.scale;
  const clear = (dot: DrawGlyph) => clearOf(pointsOf(shaper, sign), drawnPolys(shaper, dot), TUL_CLEAR[0] * s, [[0, 0]]) !== null;
  for (const dot of word) {
    if (dot.g !== SIGN_GLYPH.diamond || dot.y >= sign.y || clear(dot)) continue;
    const [mx, up] = tulMove(shaper, sign, word.filter((o) => o !== sign && o !== dot), near, upOnly);
    sign.x += mx * s; sign.y -= up * s;
    for (let by = TUL_FINE; by <= TUL_NEAR; by += TUL_FINE) if (clear({ ...dot, y: dot.y - by * s })) { dot.y -= by * s; break; }
  }
}
/** Font units an Indo-Pak pause sign lifted over a ṭūl sign keeps from it, at the least. */
export const TUL_UNDER_PAUSE = 24;
