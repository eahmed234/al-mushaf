/** A word's marks against its ink and each other: the steps that move them once its signs are placed. */
import { type Pt, outlinePoints, outlineDist, outlinePolys, drawnPolys, clearOf } from "../outline.ts";
import { type Shaper, fontGlyph } from "../shape.ts";
import { letterIndex, MARK, SMALL_SIN, TATWEEL, IMALA } from "./chars.ts";
import { piecePolys } from "./glyphs.ts";
import { pointsOf, TUL_CLEAR, TUL_STEP, TUL_FINE, tulMove } from "./maddah.ts";
import { signsAt } from "./seats.ts";
import type { Piece, DrawGlyph } from "./types.ts";

/** The kasrah and low mīm of an iqlāb on a word's last jīm, ḥāʾ or khāʾ (زَوۡجِۭ 22:5:68, لَمۡحِۭ 54:50:5, إِصۡلَٰحِۭ 4:114:14)
 *  stand under the whole letter, as the font writes the pair under another: the kasrah `gap` font units under the letter's
 *  foot, centred on the bottom of its bowl, the mīm from it as under a bāʾ. The letter's dot stands where it does with no mark
 *  under it (the font lifts it to make room in the bowl). The maintainer's ruling on the look, the same in both scripts (the
 *  IndoPak script writes the vowel as kasratan).
 *  `on: false`: the font's places, in the bowl (the broken input of web/test/bowl_iqlab.test.ts). */
export const BOWL_IQLAB = { on: true, gap: 50 };
const BOWL_LETTER = /^[\u062c-\u062e]$/u;
export function underBowl(shaper: Shaper, cps: readonly string[], ps: Piece[]): void {
  const mim = cps.indexOf("\u06ed");
  if (mim < 0 || !BOWL_IQLAB.on) return;
  const letter = letterIndex(cps), lt = letter[mim], at = letter.indexOf(lt);
  const kasrah = cps.findIndex((c, j) => (c === "\u0650" || c === "\u064d") && letter[j] === lt);
  if (kasrah < 0 || !BOWL_LETTER.test(cps[at]) || lt !== Math.max(...letter)) return;
  const base = ps.find((q) => q.ch === at && !q.over), k = ps.find((q) => q.ch === kasrah), m = ps.find((q) => q.ch === mim);
  if (!base || !k || !m) return;
  /** A shaped word's glyphs where they stand. */
  const placed = (text: string) => {
    let x = 0;
    return shaper.shapeWord(text).glyphs.map((g) => { const q = { g: g.g, cl: g.cl, ax: g.ax, x: x + g.dx, y: g.dy }; x += g.ax; return q; });
  };
  const dot = ps.find((q) => q !== base && q.over && q.ch === at);
  if (dot) {
    // (the two marks come after the letter, so its index is the same without them)
    const bare = placed(cps.filter((_, j) => j !== kasrah && j !== mim).join(""));
    const b = bare.find((g) => g.cl === at && g.ax > 0), d = bare.find((g) => g.cl === at && g.ax === 0 && g.g === dot.g);
    if (b && d) Object.assign(dot, { x: base.x + d.x - b.x, y: base.y + d.y - b.y });
  }
  const [, foot] = shaper.inkBounds(base.g);
  // the middle of the bowl's bottom: of the outline's points near the letter's foot
  const low = shaper.glyphCommands(base.g).flatMap((c) => c.values.flatMap((v, i) => (i % 2 === 0 && c.values[i + 1] < foot + 30 ? [v] : [])));
  const [x0, , x1, top] = shaper.inkBounds(k.g);
  k.x = base.x + (Math.min(...low) + Math.max(...low)) / 2 - (x0 + x1) / 2;
  k.y = base.y + foot - BOWL_IQLAB.gap - top;
  // the mīm from the kasrah as under a bāʾ: under it in the Madinah font, beside it and lower in the IndoPak one (whose
  // kasratan under a jīm is another glyph, so the two are found by their places in the text)
  const pair = placed(`\u0628${cps[kasrah]}\u06ed`), pk = pair.find((g) => g.cl === 1), pm = pair.find((g) => g.cl === 2);
  if (pk && pm) Object.assign(m, { x: k.x + pm.x - pk.x, y: k.y + pm.y - pk.y });
}

/** A small alif on its kashida between a standing dot and a wāw (بُرَـ۬ـٰٓوُاْ, the stop of Khalaf and Khallād on 60:4:14)
 *  stands over the dot, its maddah over it: the dot where it was, the alif centred `gap` units over it, the maddah centred
 *  over the alif at the font's height from it. Over the wāw, where the font sets them, they read as the wāw's. The
 *  maintainer's ruling on the look. The indices returned are what it placed. `on: false`: the font's places (the broken
 *  input of web/test/dot_stack.test.ts). */
export const DOT_STACK = { on: true, gap: 50 };
export const STACKED = /\u0640\u06ec\u0640(?:\u0653\u0670|\u0670\u0653?)\u0648/u;   // (the two marks in either order)
export function stackOnDot(shaper: Pick<Shaper, "inkBounds" | "glyphOf">, cps: readonly string[], ps: Piece[]): number[] {
  const at = DOT_STACK.on ? cps.join("").search(STACKED) : -1;
  if (at < 0) return [];
  // (the two marks are told by their glyphs: written maddah first, both are pieces of the kashida's place)
  const sign = shaper.glyphOf(0x0653), on = (q: Piece) => q.over && q.ch >= at + 2 && q.ch <= at + 4;
  const dot = ps.findIndex((q) => q.ch === at + 1), alif = ps.findIndex((q) => on(q) && q.g !== sign);
  if (dot < 0 || alif < 0) return [];
  const d = ps[dot], was = ps[alif];
  const [a, , c, top] = shaper.inkBounds(d.g), [e, foot, g] = shaper.inkBounds(was.g);
  const x = d.x + ((a + c) / 2) * d.scale - ((e + g) / 2) * was.scale;
  const y = d.y + top * d.scale + DOT_STACK.gap - foot * was.scale;
  ps[alif] = { ...was, x, y };
  const maddah = ps.findIndex((q) => on(q) && q.g === sign);
  if (maddah < 0) return [alif];
  const m = ps[maddah], [m0, , m1] = shaper.inkBounds(m.g);
  ps[maddah] = { ...m, x: x + ((e + g) / 2) * was.scale - ((m0 + m1) / 2) * m.scale, y: y + m.y - was.y };
  return [alif, maddah];
}

/** A word's marks stand clear (unit `forms`, web/test/form_checks.ts): where a piece with no advance of its own (a mark, a
 *  dot, a sign) meets another piece of its word by their outlines, a mark is moved the least that leaves it `clear` units
 *  (the first of them it can have) from every other piece, by at most `reach`, in steps of `step`. No letter moves and the
 *  advance stays. A mark above its letter never moves down, one below never up; sideways it goes by `aside` at most, its
 *  middle no further than `slack` further outside its own letter's ink than it was; it stays inside the word's ink across,
 *  and keeps its side of every mark it stands over or under. A dot moves only where no mark's move does, and never for a
 *  pinned sign. Pinned, never moved: the signs the placements before set (`signsAt`), the sakt's sīn, a hamzah on a
 *  kashida, and the maddah (with a līn's sukūn), which the line places after this; a maddah left touching at the end is set
 *  by `MADDAH_OWN`. A vowel of a seat whose hamzah a sign stands for goes over that sign (بِاَ), however far, as `placeOnHamzah`
 *  sets it. A word in which nothing meets is left as it is. Not the IndoPak font, which places its own. `on: false`: the
 *  font's places (the broken input of web/test/mark_clear.test.ts). */
export const MARK_CLEAR = { on: true, clear: [20, 10], reach: 280, step: 4, slack: 20, aside: 160 };
/** A maddah that meets its own letter once the other marks are moved is placed here (`clearMarks`), the maintainer's
 *  ruling on the look; not a līn's. `between: false`: the way the line would move it (`tulMove`), up beside the arm.
 *  `on: false`: it stays where the font sets it, for the line to move where madd signs are drawn (both are broken inputs
 *  of web/test/mark_clear.test.ts). */
export const MADDAH_OWN = { on: true, between: true };
const MARKS_BELOW = /^[\u064d\u0650\u0655\u0656\u065c\u06e3\u06ea\u06ed\u08f2]$/u;
const MARKS_ABOVE = /^[\u064b\u064c\u064e\u064f\u0651-\u0654\u0657\u0658\u065e\u0670\u06d6-\u06dc\u06df-\u06e2\u06e4\u06e7\u06e8\u06eb\u08f0\u08f1\u08f3]$/u;
const meetCache = new WeakMap<object, Map<string, boolean>>();
const movedCache = new WeakMap<object, Map<string, [number, number, number][]>>();
/** The moves tried, shortest first, of equal ones the more upright. */
let markMoves: { key: string; moves: Pt[] } | undefined;
function movesTried(): Pt[] {
  const R = MARK_CLEAR.reach, S = MARK_CLEAR.step, key = `${R} ${S}`;
  if (markMoves?.key !== key) {
    const moves: Pt[] = [], n = Math.floor(R / S);
    for (let i = -n; i <= n; i++) for (let j = -n; j <= n; j++) if ((i || j) && Math.hypot(i, j) * S <= R) moves.push([i * S, j * S]);
    moves.sort((u, v) => Math.hypot(...u) - Math.hypot(...v) || Math.abs(u[0]) - Math.abs(v[0]) || v[1] - u[1] || v[0] - u[0]);
    markMoves = { key, moves };
  }
  return markMoves.moves;
}

/** Whether the outlines `marks`, moved by (dx, dy), stand `clear` units from all of `others` and inside none: asked of
 *  points `clear / 2` apart along the marks' edges. The same answer as outline.ts `clearOf`, quicker over the thousands of
 *  moves of a search: the others' edges are sorted into squares once, and where no point is near an edge one point of
 *  each outline tells whether it is inside. */
function clearance(marks: readonly (readonly Pt[][])[], others: readonly Pt[][], clear: number): (dx: number, dy: number) => boolean {
  const CELL = 40, at = (i: number, j: number) => i * 100_000 + j;
  const cells = new Map<number, [number, number, number, number][]>();
  const points = marks.flatMap((m) => outlinePoints(m, clear / 2)), starts = marks.flatMap((m) => m.map((c) => c[0]));
  // (only the edges a moved mark can come to)
  const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]), R = MARK_CLEAR.reach + clear, A = MARK_CLEAR.aside + clear;
  const x0 = Math.min(...xs) - A, x1 = Math.max(...xs) + A, y0 = Math.min(...ys) - R, y1 = Math.max(...ys) + R;
  for (const q of others) q.forEach(([ax, ay], k) => {
    const [bx, by] = q[k + 1 === q.length ? 0 : k + 1], edge: [number, number, number, number] = [ax, ay, bx, by];
    if ((ax < x0 && bx < x0) || (ax > x1 && bx > x1) || (ay < y0 && by < y0) || (ay > y1 && by > y1)) return;
    // (in every square it could be `clear` from a point of)
    for (let i = Math.floor((Math.min(ax, bx) - clear) / CELL); i <= Math.floor((Math.max(ax, bx) + clear) / CELL); i++) {
      for (let j = Math.floor((Math.min(ay, by) - clear) / CELL); j <= Math.floor((Math.max(ay, by) + clear) / CELL); j++) {
        const c = cells.get(at(i, j));
        if (c) c.push(edge);
        else cells.set(at(i, j), [edge]);
      }
    }
  });
  const near = (x: number, y: number) => cells.get(at(Math.floor(x / CELL), Math.floor(y / CELL)))?.some(([ax, ay, bx, by]) => {
    const ux = bx - ax, uy = by - ay, l = ux * ux + uy * uy;
    const t = l ? Math.max(0, Math.min(1, ((x - ax) * ux + (y - ay) * uy) / l)) : 0;
    return (x - ax - t * ux) ** 2 + (y - ay - t * uy) ** 2 < clear * clear;
  }) ?? false;
  const within = (x: number, y: number, q: readonly Pt[]) => {
    let c = false;
    for (let i = 0, j = q.length - 1; i < q.length; j = i++) {
      const [xi, yi] = q[i], [xj, yj] = q[j];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
    }
    return c;
  };
  return (dx, dy) => {
    // the point that was near last is tried first: most moves fail on it too
    const k = points.findIndex(([x, y]) => near(x + dx, y + dy));
    if (k > 0) points.unshift(...points.splice(k, 1));
    return k < 0 && !starts.some(([x, y]) => others.some((q) => within(x + dx, y + dy, q)));
  };
}

/** Moves the marks of a word that meet other pieces of it (`MARK_CLEAR`), in place. */
export function clearMarks(shaper: Shaper, cps: readonly string[], ps: Piece[], held: readonly number[] = []): void {
  if (!MARK_CLEAR.on || shaper.config.standIn) return;
  type Box = [number, number, number, number];
  const boxOf = (p: Piece): Box => {
    const [a, b, c, d] = shaper.inkBounds(p.g);
    return [p.x + a * p.scale, p.y + b * p.scale, p.x + c * p.scale, p.y + d * p.scale];
  };
  const boxes = ps.map(boxOf), inked = boxes.map((b) => b[2] > b[0]);
  let kept = meetCache.get(shaper);
  if (!kept) meetCache.set(shaper, (kept = new Map()));
  // (two glyphs the same way apart meet or not whatever word they are in: measured once)
  const meet = (i: number, j: number) => {
    const a = ps[i], b = ps[j], p = boxes[i], q = boxes[j];
    if (q[0] > p[2] || p[0] > q[2] || q[1] > p[3] || p[1] > q[3]) return false;
    const key = `${a.g} ${a.scale} ${b.g} ${b.scale} ${b.x - a.x} ${b.y - a.y}`;
    let m = kept.get(key);
    if (m === undefined) kept.set(key, (m = outlineDist(piecePolys(shaper, a, 0, 0), piecePolys(shaper, b, b.x - a.x, b.y - a.y), 1e-9) === 0));
    return m;
  };
  const touching = () => {
    const out: [number, number][] = [];
    for (let i = 0; i < ps.length; i++) {
      if (!inked[i]) continue;
      for (let j = i + 1; j < ps.length; j++) if (inked[j] && (ps[i].over || ps[j].over) && meet(i, j)) out.push([i, j]);
    }
    return out;
  };
  let pairs = touching();
  if (!pairs.length) return;
  // a word met again (a page drawn again, a line's trial settings) is moved as before, not searched again
  let done = movedCache.get(shaper);
  if (!done) movedCache.set(shaper, (done = new Map()));
  const asked = `${MADDAH_OWN.on} ${MADDAH_OWN.between} ${cps.join("")} ${ps.map((p) => `${p.g},${p.x},${p.y},${p.scale}`).join(" ")}`;
  const before = done.get(asked);
  if (before) {
    for (const [i, x, y] of before) ps[i] = { ...ps[i], x, y };
    return;
  }
  const was = ps.slice();
  const keep = () => {
    if (done.size >= 5000) done.clear();
    done.set(asked, ps.flatMap((p, i): [number, number, number][] => (p === was[i] ? [] : [[i, p.x, p.y]])));
  };

  const word = boxes.filter((_, i) => inked[i]).reduce<Box>((m, b) => [Math.min(m[0], b[0]), Math.min(m[1], b[1]), Math.max(m[2], b[2]), Math.max(m[3], b[3])],
    [Infinity, Infinity, -Infinity, -Infinity]);
  /** The ink of a mark's own letter: its pieces with an advance, else those of the nearest letter before that has one. */
  const body = (m: Piece): Box | null => {
    for (let lt = m.letter; lt >= 0; lt--) {
      const own = boxes.filter((_, i) => inked[i] && !ps[i].over && ps[i].letter === lt);
      if (own.length) return own.reduce((u, b) => [Math.min(u[0], b[0]), Math.min(u[1], b[1]), Math.max(u[2], b[2]), Math.max(u[3], b[3])]);
    }
    return null;
  };
  const midY = (i: number) => (boxes[i][1] + boxes[i][3]) / 2;
  /** 1: the mark is over its letter (it may go up), -1: under it, 0: neither way up or down. */
  const side = (i: number): number => {
    const b = body(ps[i]), c = cps[ps[i].ch];
    if (!b) return 0;
    const mid = (b[1] + b[3]) / 2;
    if (MARKS_BELOW.test(c)) return boxes[i][1] > mid ? 0 : -1;
    if (MARKS_ABOVE.test(c)) return boxes[i][3] < mid ? 0 : 1;
    // (a dot, or a sign whose glyph HarfBuzz gave another's place in the text: the side it sticks out of its letter on; of a
    // letter with no glyph of its own, a kashida in another's stroke, the side of the line)
    if (!ps.some((p, j) => inked[j] && !p.over && p.letter === ps[i].letter)) return midY(i) > 0 ? 1 : -1;
    return boxes[i][3] - b[3] > b[1] - boxes[i][1] ? 1 : -1;
  };
  /** A letter's dots: its own character's, not a mark written after it. */
  const dot = (i: number) => { const c = cps[ps[i].ch]; return !MARK.test(c) && !/^[\u0640\u06e5\u06e6]$/u.test(c); };

  // the signs the placements above pin (`signsAt`, `signFaults`; SAKT's sīn) stay; `hamzahs` are those standing for a
  // hamzah on its seat (HAMZAH_PLACE)
  const pinned = new Set<number>(held), hamzahs: number[] = [], letter = letterIndex(cps), sin = shaper.glyphOf(SMALL_SIN);
  // (and a hamzah on a kashida, by its ink's size in any of its glyphs: HAMZAH_JOIN's and HAMZAH_UNDER's)
  const size = (g: number) => { const [a, b, c, d] = shaper.inkBounds(g); return `${c - a} ${d - b}`; }, hz = size(shaper.glyphOf(0x0654)!);
  // (and the maddah, which the line places: tulMove, MADD_CLEARED; a līn's with its sukūn, MADD_OVER_SUKUN)
  const maddah = shaper.glyphOf(0x0653), sukun = shaper.glyphOf(0x06e1);
  ps.forEach((p, i) => {
    if ((p.g === sin && p.scale !== 1) || (p.over && cps[letter.indexOf(p.letter)].codePointAt(0) === TATWEEL && size(p.g) === hz) ||
      p.g === maddah || (p.g === sukun && ps.some((q) => q.g === maddah && q.letter === p.letter))) pinned.add(i);
  });
  for (const s of signsAt(cps, letter)) {
    const low = s.side === "below", g = shaper.glyphOf(low ? IMALA : cps[s.sign].codePointAt(0)!);
    ps.forEach((p, i) => {
      if (p.letter !== letter[s.sign] || fontGlyph(shaper, p.g) !== g) return;
      pinned.add(i);
      if (/^(small (wāw|yāʾ)|tas-hīl dot \/ (alif|wāw))/u.test(s.kind)) hamzahs.push(i);
    });
  }
  const freeOf = (i: number, clear: number) => clearance([piecePolys(shaper, ps[i])], ps.flatMap((p, j) => (inked[j] && j !== i ? piecePolys(shaper, p) : [])), clear);
  /** A seat's own vowel stands over its hamzah, so over the sign in the hamzah's place (بِاَ), as `placeOnHamzah` raises
   *  one that meets the sign: the move there, however far, and the shortest on from there, never down, that is clear
   *  (a kāf's arm: لِاَۧكۡثَرِ); null where mark `i` is no such vowel. */
  const overHamzah = (i: number): Pt | null => {
    const h = hamzahs.find((j) => ps[j].letter === ps[i].letter);
    if (h === undefined || !MARKS_ABOVE.test(cps[ps[i].ch])) return null;
    const clear = MARK_CLEAR.clear[0], dy = boxes[h][3] + clear + 1 - boxes[i][1];
    if (dy <= 0) return null;
    const free = freeOf(i, clear), [x0, , x1] = boxes[i];
    for (const [ex, ey] of [[0, 0] as Pt, ...movesTried()]) {
      if (ey >= 0 && Math.abs(ex) <= MARK_CLEAR.aside && x0 + ex >= word[0] && x1 + ex <= word[2] && free(ex, dy + ey)) return [ex, dy + ey];
    }
    return null;
  };
  /** The shortest move under `under` units that takes mark `i` `clear` units from all other pieces; null where none does. */
  const search = (i: number, clear: number, under: number): Pt | null => {
    const dir = side(i), b = body(ps[i]), [x0, , x1] = boxes[i], mid = (x0 + x1) / 2;
    const outside = (x: number) => (b ? Math.max(0, b[0] - x, x - b[2]) : 0);
    // the marks it stands over or under, or would once moved across: it keeps its side of each
    const stacked = ps.flatMap((o, j) => (o.over && inked[j] && j !== i ? [{ box: boxes[j], up: Math.sign(midY(i) - midY(j)) }] : []));
    const free = freeOf(i, clear);
    for (const move of movesTried()) {
      const [dx, dy] = move;
      if (Math.hypot(dx, dy) >= under) break;
      if (Math.abs(dx) <= MARK_CLEAR.aside && (dir ? dy * dir >= 0 : dy === 0) && x0 + dx >= word[0] && x1 + dx <= word[2] &&
        outside(mid + dx) <= outside(mid) + MARK_CLEAR.slack &&
        stacked.every((o) => !(x1 + dx > o.box[0] && x0 + dx < o.box[2]) || !o.up || Math.sign(midY(i) + dy - (o.box[1] + o.box[3]) / 2) === o.up) &&
        free(dx, dy)) return move;
    }
    return null;
  };

  for (let t = 0; pairs.length && t < 8; t++) {
    const movers = [...new Set(pairs.flat())].filter((i) => ps[i].over && !pinned.has(i));
    let best: { i: number; move: Pt } | undefined;
    for (const i of movers) {
      const move = best ? null : overHamzah(i);
      if (move) best = { i, move };
    }
    for (const dots of [false, true]) {
      for (const clear of MARK_CLEAR.clear) {
        if (best) break;
        for (const i of movers.filter((m) => dot(m) === dots && !(dots && pairs.some((p) => p.includes(m) && p.some((q) => pinned.has(q)))))) {
          const move = search(i, clear, best ? Math.hypot(...best.move) : Infinity);
          if (move) best = { i, move };
        }
      }
    }
    if (!best) break;   // (left touching: forms_open.json has it)
    const { i, move: [dx, dy] } = best;
    ps[i] = { ...ps[i], x: ps[i].x + dx, y: ps[i].y + dy };
    boxes[i] = boxOf(ps[i]);
    pairs = touching();
  }
  // a maddah still on its own letter's ink is placed here, not left to the line: the font's place is on the arm of the
  // long kāf of وَمِيكَٰٓـِٔيلَ (2:98:8). Not a līn's (with its sukūn): the line places those. Where the next letter carries a
  // sign (that word's hamzah), the maddah goes into the room between them: centred between the middle of that sign and
  // the arm's leftmost ink, as low as `TUL_CLEAR` from all ink allows (over the small alif). Else the line's way (`tulMove`)
  const onArm = (i: number, j: number) => ps[i].g === maddah && !ps[j].over && ps[j].letter === ps[i].letter &&
    !ps.some((q) => q.g === sukun && q.letter === ps[i].letter);
  if (MADDAH_OWN.on) for (const i of new Set(pairs.flatMap(([a, b]) => (onArm(a, b) ? [a] : onArm(b, a) ? [b] : [])))) {
    const flat = (p: Piece): DrawGlyph => ({ g: p.g, x: p.x, y: -p.y, scale: p.scale, colour: "", slot: null });
    const sign = flat(ps[i]), others = ps.flatMap((p, j) => (j !== i && inked[j] ? [flat(p)] : []));
    const box = (p: Piece) => {
      const [a, b, c, d] = shaper.inkBounds(p.g);
      return [p.x + a * p.scale, p.y + b * p.scale, p.x + c * p.scale, p.y + d * p.scale];
    };
    const next = ps.filter((p, j) => inked[j] && p.over && p.letter === ps[i].letter + 1 && box(p)[1] > 0).sort((a, b) => box(b)[3] - box(a)[3])[0];
    const body = ps.filter((p, j) => inked[j] && !p.over && p.letter === ps[i].letter);
    let [mx, up] = [0, 0];
    if (next && MADDAH_OWN.between) {
      // the arm: the letter's ink in the upper half of its height
      const half = Math.max(...body.map((p) => box(p)[3])) / 2;
      const arm = Math.min(...body.flatMap((p) => outlinePoints(outlinePolys(shaper.glyphCommands(p.g)), 10)
        .filter(([, y]) => p.y + y * p.scale > half).map(([x]) => p.x + x * p.scale)));
      const [a, , c] = box(next), [l, , r] = box(ps[i]);
      mx = ((a + c) / 2 + arm) / 2 - (l + r) / 2;
      // down from over the letter until the next step would be too near
      const at = pointsOf(shaper, sign), ink = others.flatMap((o) => drawnPolys(shaper, o));
      const free = (y: number) => clearOf(at, ink, TUL_CLEAR[0] * ps[i].scale, [[mx, -y]]) !== null;
      // (by the line's step first, then finely: what stands in the way is thicker than a step)
      for (up = 2 * half - box(ps[i])[1]; free(up - TUL_STEP);) up -= TUL_STEP;
      while (free(up - TUL_FINE)) up -= TUL_FINE;
    } else {
      const [x, y] = tulMove(shaper, sign, others);
      [mx, up] = [x * ps[i].scale, y * ps[i].scale];
    }
    ps[i] = { ...ps[i], x: ps[i].x + mx, y: ps[i].y + up };
  }
  keep();
}
