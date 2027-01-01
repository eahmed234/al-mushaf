/** Lines and pause signs: a line's runs and the fits of it, the pause signs in the gaps and at a line's end, neighbouring words kept clear. */
import { outlineDist } from "../outline.ts";
import { type FeatureRange, type Shaper, pauseGroupGlyph } from "../shape.ts";
import { letterIndex } from "./chars.ts";
import { piecePolys } from "./glyphs.ts";
import { SAKT } from "./sakt.ts";
import { thanksSign, overFont, overSigns, withSignForms } from "./signs.ts";
import { type Item, type Piece, type JustInfoOut, type ViewLine, type PauseMode, type WordItem, type PageView, drawnItem, type Pause, type ViewRule } from "./types.ts";
import { pieces, DOT } from "./word.ts";

// --- lines -------------------------------------------------------------------------------------

/** One run of a line (a word or an āyah end) as shaped, before fitting. */
export interface Run {
  kind: "word" | "ayah" | "hizb";
  item: Item;
  /** The text shaped (a word's text, Ḥafṣ's for a word with none, or the āyah-end string). */
  text: string;
  pieces: Piece[];
  advance: number;
  /** The OpenType features it was shaped with (a fit that re-shapes sets them). */
  features?: FeatureRange[];
  /** A word's item as the view has it (before `drawnItem`), when it differs from `item`. */
  source?: Item;
  /** The least gap after this run, font units before any xScale: its pause sign stands in that gap (`pauseFloor`). */
  gapMin?: number;
}
/** A fitted line: its runs (possibly re-shaped) right to left, the gap after each run but the last, and where the
 *  first run starts, all font units measured leftwards from the right margin. */
export interface Fit {
  runs: Run[];
  gaps: number[];
  start: number;
  /** Horizontal scale of the whole line (glyphs and gaps), default 1. */
  xScale?: number;
  just?: JustInfoOut;
}
export interface FitContext {
  shaper: Shaper;
  /** The font's space advance, font units. */
  space: number;
  /** The line's available width, font units (the line's `width` fraction of the full line when it has one). */
  target: number;
  naturalWidth: number;
  /** The line is centred in its target (a `width` line, a basmalah) rather than set from its right edge. */
  centred: boolean;
  type: ViewLine["type"];
  /** The page and the line (for a fit with per-line tables). */
  page?: number;
  line?: ViewLine;
}
/** A fit; `pause`: where it wants the pause signs (default "gap"). */
export type FitLine = ((runs: Run[], ctx: FitContext) => Fit) & { pause?: PauseMode };

export const it0Of = (run: Run): WordItem | undefined => {
  const it = run.source ?? run.item;
  return it.t === "word" ? it : undefined;
};

/** No justification: natural spacing (the font's space, or a pause sign's floor), right-aligned (centred when the
 *  line is). */
export const fitNatural: FitLine = (runs, { space, target, naturalWidth: nat, centred }) =>
  ({ runs, gaps: runs.slice(0, -1).map((r) => Math.max(space, r.gapMin ?? 0)), start: centred ? (target - nat) / 2 : 0 });

// --- a pause sign follows its word ---------------------------------------------------------------

/** `dropped: false`: a pause sign stays on a word the rāwī's āyah ends on (the broken input of
 *  web/test/pause_signs.test.ts). */
export const END_SIGNS = { dropped: true };
/** The words with a pause sign that an āyah end of the rāwī's count follows, among items in reading order (a ḥizb sign
 *  between is no āyah end; an item with nothing to draw is passed over). */
export function beforeAyahEnd(items: Iterable<Item>): Set<Item> {
  const out = new Set<Item>();
  let last: Item | null = null;
  if (END_SIGNS.dropped) for (const it of items) {
    if (it.t === "empty" || (it.t === "word" && (it.text ?? it.hafs) == null)) continue;
    if (it.t === "ayah" && last?.t === "word" && last.pause) out.add(last);
    last = it;
  }
  return out;
}
const unsigned = (it: Item): Item => {
  const { pause: _, ...rest } = it as WordItem;
  return rest;
};
/** The view with no pause sign on a word the rāwī's āyah ends on: a pause sign is a stop inside an āyah, and the one there
 *  is another count's (the Kūfī's, whose signs every rāwī's words have), where this count has its circle. The view itself
 *  where there is none. */
export function withoutEndSigns<V extends Pick<PageView, "lines">>(view: V): V {
  const drop = beforeAyahEnd(view.lines.flatMap((l) => (l.type === "text" ? l.items : [])));
  if (!drop.size) return view;
  return { ...view, lines: view.lines.map((l) => (l.type !== "text" || !l.items.some((it) => drop.has(it)) ? l : { ...l, items: l.items.map((it) => (drop.has(it) ? unsigned(it) : it)) })) };
}

/** The runs of a view line, unfitted (a header has none: it is drawn as a band). With `pause` "gap", a word with a
 *  pause sign and a run after it gets that gap's floor (`gapMin`). */
export function lineRuns(shaper: Shaper, line: ViewLine, pause: PauseMode = "gap"): Run[] {
  const runs: Run[] = [];
  if (line.type === "basmalah") {
    for (const w of line.text.split(" ")) {
      const { pieces: pcs, advance } = pieces(shaper, w);
      runs.push({ kind: "word", item: { t: "word", slot: `basmalah:${line.surah}`, text: w }, text: w, pieces: pcs, advance });
    }
    return runs;
  }
  if (line.type !== "text") return runs;
  const ended = beforeAyahEnd(line.items);
  for (const it0 of line.items) {
    const it = it0.t === "word" ? drawnItem((ended.has(it0) ? unsigned(it0) : it0) as WordItem, pause) : it0;
    let text: string | null | undefined;
    if (it.t === "word") text = it.text ?? it.hafs;
    else if (it.t === "ayah" || it.t === "hizb") text = it.text;
    if (text == null) continue;
    const dot = it.t === "word" && it.text != null ? it.dot : undefined;
    const taqlil = it.t === "word" && it.text != null ? it.taqlil : undefined;
    const { pieces: full, advance } = pieces(shaper, text, undefined, DOT, dot, taqlil), pcs = it.t === "word" && it.thanks ? thanksSign(shaper, full) : full;
    runs.push({ kind: it.t === "ayah" ? "ayah" : it.t === "hizb" ? "hizb" : "word", item: it, text, pieces: pcs, advance, ...(it !== it0 ? { source: it0 } : {}) });
  }
  for (let k = 0; k + 1 < runs.length; k++) {
    const it = runs[k].item;
    const need = Math.max(it.t === "word" && it.pause ? pauseFloor(shaper, runs[k], runs[k + 1], it.pause) : 0, rowFloor(shaper, runs[k], runs[k + 1]));
    if (need > 0 || (it.t === "word" && it.pause)) runs[k].gapMin = need;
  }
  return runs;
}

/** A line's width at its natural spacing: the runs' advances, and between each two the font's space (or the gap's
 *  floor, `gapMin`, where larger). */
export function naturalWidth(runs: readonly Run[], space: number): number {
  return runs.reduce((a, r, k) => a + r.advance + (k + 1 < runs.length ? Math.max(space, r.gapMin ?? 0) : 0), 0);
}

// --- pause signs in the gap ---------------------------------------------------------------------

/** The pause sign drawn apart (the module's docstring): its foot `foot` font units over the baseline (the alif is 783
 *  high; the font sets the sign at 800-920 over the last letter), at `scale` of the font's size, `clear` units sideways
 *  from every glyph of either word that reaches above `reach` units (so it stands between the words, not over a
 *  letter's body: only a low tail or a mark under the line may run under it). At a line's end as between two words:
 *  after the word, `clear` from its ink there. */
export const PAUSE_SIGN = { foot: 850, clear: 80, scale: 1, reach: 200 } as const;
const PAUSE_CP = /^[\u06d6-\u06db]$/u;
/** The Indo-Pak muṣḥafs' signs, as their print sets them: in the gap after the word like the app's own, but low, their foot
 *  `foot` units over the baseline and at least `under` over any ink of either word, several in a column;
 *  at a line's end still after the word, in room kept for them (`tailRoom`). At an āyah's end over its circle, `over` units
 *  over its ink, several in a row, the first at the right; `beside` units sideways from a word that reaches as high. */
export const INDOPAK_PAUSE = { foot: 220, under: 60, over: 60, beside: 60 } as const;
/** The sign's glyph and ink box, font units, its origin on the baseline (the box as the font draws it, scaled), and the height
 *  of its foot. */
export function pauseGlyph(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, pause: Pause): { g: number; box: [number, number, number, number]; foot: number } {
  const { mark } = pause, cp = mark.codePointAt(0)!;
  if (pause.set) {
    const g = pauseGroupGlyph(mark, "column");
    return { g, box: [...shaper.inkBounds(g)] as [number, number, number, number], foot: INDOPAK_PAUSE.foot };
  }
  if (!PAUSE_CP.test(mark)) throw new Error(`not a pause sign: U+${cp.toString(16)}`);
  const g = shaper.glyphOf(cp);
  if (g === undefined) throw new Error(`the font has no glyph for U+${cp.toString(16)}`);
  const k = PAUSE_SIGN.scale;
  const [a, b, c, d] = shaper.inkBounds(g);
  return { g, box: [a * k, b * k, c * k, d * k], foot: PAUSE_SIGN.foot };
}
/** The ink of a run's glyphs whose boxes reach into heights [y0, y1]: [leftmost, rightmost] x, font units from the
 *  run's left edge; null where none does. */
function bandInk(shaper: Pick<Shaper, "inkBounds">, pcs: readonly Piece[], y0: number, y1: number): [number, number] | null {
  let L = Infinity, R = -Infinity;
  for (const p of pcs) {
    const [a, b, c, d] = shaper.inkBounds(p.g);
    if (a === c) continue;
    if (p.y + d * p.scale < y0 || p.y + b * p.scale > y1) continue;
    L = Math.min(L, p.x + a * p.scale); R = Math.max(R, p.x + c * p.scale);
  }
  return Number.isFinite(L) ? [L, R] : null;
}
/** The heights the sign keeps clear of sideways: from `reach` (for a low sign, `INDOPAK_PAUSE.under` below its foot) to its
 *  top and `clear`. */
function pauseBand(box: readonly number[], foot: number): [number, number] {
  return [Math.min(PAUSE_SIGN.reach, foot - INDOPAK_PAUSE.under), foot + box[3] - box[1] + PAUSE_SIGN.clear];
}
/** The least gap between run `a` (whose sign it is) and run `b` after it (to its left) that leaves the sign `clear`
 *  units sideways from both runs' glyphs reaching above `reach`: the sign's width and twice `clear`, less the white
 *  each run has there at its edge (its whole advance where it has none). Font units, ≥ 0. */
export function pauseFloor(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, a: Run, b: Run, pause: Pause): number {
  const { box, foot } = pauseGlyph(shaper, pause);
  const [y0, y1] = pauseBand(box, foot);
  const ia = bandInk(shaper, a.pieces, y0, y1), ib = bandInk(shaper, b.pieces, y0, y1);
  const whiteA = ia ? ia[0] : a.advance, whiteB = ib ? b.advance - ib[1] : b.advance;
  return Math.max(0, box[2] - box[0] + 2 * PAUSE_SIGN.clear - whiteA - whiteB);
}
/** The glyph over an āyah's circle: the Indo-Pak signs in a row, or the app's own sign (the 16-line print's mīm). */
export const overCircle = (shaper: Pick<Shaper, "glyphOf" | "inkBounds">, pause: Pause): number =>
  pause.set ? pauseGroupGlyph(pause.mark, "row") : pauseGlyph(shaper, pause).g;
/** The signs over an āyah's circle: their glyph, its ink's width, and the height of their foot. */
export function rowOver(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, run: Run): { g: number; w: number; y0: number; y1: number } | null {
  if (run.item.t !== "ayah" || !run.item.pause) return null;
  const g = overCircle(shaper, run.item.pause), [a, b, c, d] = shaper.inkBounds(g);
  const foot = Math.max(...run.pieces.map((p) => p.y + shaper.inkBounds(p.g)[3] * p.scale)) + INDOPAK_PAUSE.over;
  return { g, w: c - a, y0: foot, y1: foot + d - b };
}
/** The least gap between two runs that keeps the signs over an āyah's circle, where they are wider than it, clear of the other
 *  run's ink at their height. Font units, 0 where neither has any. */
function rowFloor(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, a: Run, b: Run): number {
  let need = 0;
  for (const [ay, other, left] of [[a, b, false], [b, a, true]] as const) {
    const r = rowOver(shaper, ay);
    if (!r) continue;
    const ink = bandInk(shaper, other.pieces, r.y0 - INDOPAK_PAUSE.over, r.y1 + INDOPAK_PAUSE.over);
    const white = !ink ? other.advance : left ? ink[0] : other.advance - ink[1];
    need = Math.max(need, (r.w - ay.advance) / 2 + INDOPAK_PAUSE.beside - white);
  }
  return need;
}
// --- neighbouring words stand clear ---------------------------------------------------------------

/** The least distance between the ink of two neighbouring runs of a justified line, font units before any xScale (which
 *  narrows glyphs and gaps alike, so what is clear before it is clear after it): a mark that overhangs its word, the round
 *  zero of وا over the next word's kāf (2:171:3-4), the dash under a waṣl alif against the descender before it (Warsh's
 *  قُلِ اِنَّمَا). `on: false`: the gaps as the spacing sets them (the broken input of web/test/ink_floor.test.ts). */
export const INK_FLOOR = { on: true, clear: 20 };
const nearCache = new WeakMap<object, Map<string, boolean>>();
type Inked = { p: Piece; x0: number; x1: number; y0: number; y1: number };
/** A run's pieces that have ink, `dx` to the right; not its maddahs, which the line places after this (`tulMove`,
 *  `clearOfLine`), over the neighbours it then has. */
function inked(shaper: Pick<Shaper, "inkBounds" | "glyphOf">, pcs: readonly Piece[], dx: number): Inked[] {
  const out: Inked[] = [], maddah = shaper.glyphOf(0x0653);
  for (const p of pcs) {
    const [a, b, c, d] = shaper.inkBounds(p.g);
    if (c > a && p.g !== maddah) out.push({ p, x0: dx + p.x + a * p.scale, x1: dx + p.x + c * p.scale, y0: p.y + b * p.scale, y1: p.y + d * p.scale });
  }
  return out;
}
/** The gap that run `a` and run `b` after it (to its left) need between them, in place of `gap`: `gap` itself where their
 *  outlines stand `INK_FLOOR.clear` units apart there, else the least wider one at which they do. A floor alone: it never
 *  narrows a gap. Boxes first: most pairs of words are settled by them. */
export function inkGap(shaper: Pick<Shaper, "inkBounds" | "glyphCommands" | "glyphOf">, a: Pick<Run, "pieces">, b: Pick<Run, "pieces" | "advance">, gap: number): number {
  if (!INK_FLOOR.on) return gap;
  const C = INK_FLOOR.clear, B = inked(shaper, b.pieces, -b.advance);
  let right = -Infinity;
  for (const q of B) right = Math.max(right, q.x1);
  const pairs: [Inked, Inked, number][] = [];   // of a, of b, and the gap from which their boxes are clear
  for (const p of inked(shaper, a.pieces, 0)) {
    if (right + C - p.x0 <= gap) continue;
    for (const q of B) {
      const clear = q.x1 + C - p.x0;
      if (clear > gap && p.y0 - q.y1 < C && q.y0 - p.y1 < C) pairs.push([p, q, clear]);
    }
  }
  if (!pairs.length) return gap;
  let kept = nearCache.get(shaper);
  if (!kept) nearCache.set(shaper, (kept = new Map()));
  const near = ([p, q]: [Inked, Inked, number], g: number): boolean => {
    if (Math.hypot(Math.max(0, p.x0 - q.x1 + g, q.x0 - g - p.x1), Math.max(0, p.y0 - q.y1, q.y0 - p.y1)) >= C) return false;
    // (two glyphs the same way apart are as near whatever words they are in: measured once)
    const dx = q.p.x - b.advance - g - p.p.x, dy = q.p.y - p.p.y, key = `${C} ${p.p.g} ${p.p.scale} ${q.p.g} ${q.p.scale} ${dx} ${dy}`;
    let is = kept.get(key);
    if (is === undefined) {
      if (kept.size >= 100_000) kept.clear();
      kept.set(key, (is = outlineDist(piecePolys(shaper, p.p, 0, 0), piecePolys(shaper, q.p, dx, dy), C) < C));
    }
    return is;
  };
  let g = gap;
  for (let again = true; again;) {
    again = false;
    for (const pair of pairs) {
      if (pair[2] <= g || !near(pair, g)) continue;
      let lo = g, hi = pair[2];   // (near at `lo`, clear at `hi`)
      while (hi - lo > 1) {
        const mid = (lo + hi) / 2;
        if (near(pair, mid)) lo = mid; else hi = mid;
      }
      g = hi;
      again = true;
    }
  }
  return g;
}

/** The app's own sign at a line's end. `after: false`: it stands over the word's end, its left edge at the word's
 *  leftmost ink. `room: false`: no room is kept for it, and it hangs past the text's edge (the broken inputs of
 *  web/test/layout.test.ts and over_signs.test.ts). The Indo-Pak signs are after their word with room kept either way. */
export const LINE_END_PAUSE = { after: true, room: true };
/** The left edge of the sīn of a sakt of run `a`'s word where `placeOver` first puts it, centred over the highest glyph of
 *  its letter (of two sakts, the leftmost): font units from the run's left; null where the word has none. `rules`: the
 *  view's; `xs`: the line's horizontal scale, which moves the letters and leaves the sīn its width. */
export function sinLeft(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, a: Run, rules: readonly ViewRule[], xs = 1): number | null {
  const it = a.item;
  if (it.t !== "word" || it.text == null) return null;
  const font = overFont(shaper), own = rules.filter((r) => r.slot === it.slot), letters = letterIndex(Array.from(a.text));
  let left: number | null = null;
  for (const sin of overSigns(font, a.text, it.marks ?? [], own)) {
    if (sin.g !== font.sin) continue;
    let top = -Infinity, mid = 0;
    for (const p of a.pieces) {
      if (p.letter !== letters[sin.at]) continue;
      const [x0, , x1, y1] = shaper.inkBounds(p.g);
      if (p.y + y1 * p.scale > top) { top = p.y + y1 * p.scale; mid = p.x + ((x0 + x1) / 2) * p.scale; }
    }
    const [x0, , x1] = shaper.inkBounds(sin.g);
    left = Math.min(left ?? Infinity, mid - ((x1 - x0) / 2) * SAKT.scale / xs);
  }
  return left;
}
/** The room at a line's end for the pause sign after its last word, font units (0 where it has none): the sign's width
 *  and `clear`, less the white the word has there at its edge at the sign's height; with the app's own sign, past a
 *  sakt's sīn as well (`sinLeft`; `rules`: the view's, `xs`: the line's horizontal scale). The line is fitted to that
 *  much less. */
export function tailRoom(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, runs: readonly Run[], rules: readonly ViewRule[] = [], xs = 1): number {
  const a = runs[runs.length - 1], it = a?.item;
  if (it?.t !== "word" || !it.pause || (!it.pause.set && !LINE_END_PAUSE.room)) return 0;
  const { box, foot } = pauseGlyph(shaper, it.pause);
  const ink = bandInk(shaper, a.pieces, ...pauseBand(box, foot)), sin = it.pause.set ? null : sinLeft(shaper, a, rules, xs);
  return Math.max(0, box[2] - box[0] + PAUSE_SIGN.clear - Math.min(ink ? ink[0] : 0, sin ?? Infinity));
}
/** Where the sign of run `a` is drawn: its glyph origin, font units, x from `a`'s left edge (negative: into the gap),
 *  y up from the baseline. In a gap of `gap` units before run `b`: centred between the two runs' ink over the
 *  baseline, then moved to keep `clear` from both runs' glyphs above `reach` (the gap's floor makes room for that). With
 *  no `b` (the line's end): after the word, in the room of `tailRoom`, `clear` from its ink at the sign's height and from
 *  `sin`, the left edge of a sakt's sīn (`sinLeft`). */
export function placePause(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, a: Run, b: Run | null, gap: number, pause: Pause, sin: number | null = null): { g: number; x: number; y: number } {
  const { g, box, foot: at } = pauseGlyph(shaper, pause);
  const w = box[2] - box[0];
  const C = PAUSE_SIGN.clear;
  const [y0, y1] = pauseBand(box, at);
  const ia = bandInk(shaper, a.pieces, y0, y1);
  if (!b) {
    const ink = ia ? ia[0] : 0;
    if (!pause.set && !LINE_END_PAUSE.after) return { g, x: ink - box[0], y: at - box[1] };
    return { g, x: Math.min(ink, sin ?? Infinity) - C - w - box[0], y: at - box[1] };
  }
  const upA = bandInk(shaper, a.pieces, 1, Infinity), upB = bandInk(shaper, b.pieces, 1, Infinity);
  const aUp = upA ? upA[0] : 0, bUp = -gap - b.advance + (upB ? upB[1] : b.advance);
  let x0 = (aUp + bUp) / 2 - w / 2;
  const ib = bandInk(shaper, b.pieces, y0, y1);
  if (ia && x0 + w > ia[0] - C) x0 = ia[0] - C - w;
  if (ib && x0 < -gap - b.advance + ib[1] + C) x0 = -gap - b.advance + ib[1] + C;
  return { g, x: x0 - box[0], y: at - box[1] };
}

/** The widest natural text line of some views (a `width` line scaled up to the full line), font units (to pick a font size from). */
export function widestLine(shaper: Shaper, views: readonly PageView[]): number {
  const sp = shaper.shapeWord(" ").advance;
  // a line with a `width` must fit its share of the line: it counts as natural width / width
  return Math.max(...views.map((v) => withSignForms(withoutEndSigns(v))).flatMap((v) => v.lines.filter((l) => l.type === "text")
    .map((l) => { const rs = lineRuns(shaper, l); return (naturalWidth(rs, sp) + tailRoom(shaper, rs, v.rules)) / (l.width ?? 1); })), 1);
}
