/** The marks of the page's outer margin: the rukūʿ stacks and the quarters' words. */
import { MARGIN_WORDS } from "../margin_words.ts";
import { type Pt, drawnPolys, outlinePoints, clearOf } from "../outline.ts";
import { outlineBounds, parsePath, type Shaper, PAUSE_GROUP } from "../shape.ts";
import type { Style } from "../style.ts";
import { overCircle } from "./lines.ts";
import { type Geometry, type Item, type PageView, type DrawGlyph, type QuarterDrawn, marginSide, lineTop, type Piece, type RukuDrawn, type RukuMark } from "./types.ts";

/** How far into the page's own white beside its lines the margin of the quarters' words reaches, px: half of it. */
const borrowed = (G: Geometry, right: boolean) => (right ? G.marginRight : G.marginLeft) / 2;

/** A quarter's word: the em of its face (Amiri Bold, `MARGIN_WORDS`) as a part of the text's, one size for every word; and
 *  the most it fills of its line's height (`fill`), which no word reaches at that size. The words are drawn out to one length
 *  (scripts/margin_words.ts `WORD_LENGTH`), 0.96 of the usual line at that size and 0.34 to 0.48 of it thick, about a line
 *  long as the 13-line print draws them (pp. 10, 16, 22, 91).
 *  Under the Indo-Pak divisions every rukūʿ stack, with a word beside it or with none, is drawn at `small` of its size, its numbers moved from the ع until it runs
 *  `tall` of the line's height (the print's stacks are one size, its numbers small and its word about as long as the stack, pp. 10, 50, 295), and each
 *  narrower number set flush with the ع on the text's side, so that the word's tall letters pass it. `apart` is the least between stack and word, and `number` more of it about a
 *  number, so that a letter is not read as a mark on it. `air` is between the text's column and the stacks, a part of the
 *  line's height; `edge` between a word and the page's edge, a part of the text's em; and a word beside a stack slides at most
 *  `slide` of the line from its own line's middle to sit into the stack. */
export const QUARTER = { em: 0.778, fill: 0.99, apart: 0.045, number: 0.025, small: 0.75, tall: 0.8, air: 0.12, edge: 0.11, slide: 0.2, along: 1 };
/** The column a rukūʿ stack is fitted to, px. Under the Indo-Pak divisions it stands next to the text, partly in the white
 *  beside the lines. */
export const RUKU_COL = 56;
/** What the rukūʿ marks add to the margin of the quarters' words (`quarterColumnFor`), px: enough for every word set beside
 *  every stack of the print's places, on each layout (test/view_checks.ts `checkQuarters` draws those of the Madinah pages). */
export const RUKU_BESIDE = 24;
let tallest: number | undefined;
/** The column that holds the words at their size, px, for a text of `fontSize` px on a page with `white` px beside its
 *  lines, half of which the column borrows. The same on every page of a reading, with a word or with none. */
export function quarterColumnFor(fontSize: number, white: number): number {
  tallest ??= Math.max(...Object.values(MARGIN_WORDS).map((d) => { const [, y0, , y1] = outlineBounds(parsePath(d)); return y1 - y0; }));
  return Math.ceil(fontSize * (QUARTER.em * tallest / 1000 + QUARTER.edge) - white / 2);
}

/** The placed run a quarter's word stands beside: the word `slot`, or the āyah end after it. */
export function quarterAt<T extends { it: Item }>(placed: readonly T[], slot: string): T | undefined {
  return placed.findLast((p) => (p.it.t === "word" || p.it.t === "ayah") && p.it.slot.replace(/[a-h]$/, "") === slot);
}

const AR_DIGITS = "٠١٢٣٤٥٦٧٨٩";
const AIN = "\u0639";

/** A number's digits as glyphs, left to right (each digit shaped alone: a run of digits shaped right to left would come
 *  out reversed), font units from the number's left edge; and its ink box. */
function numberGlyphs(shaper: Shaper, n: number): { gs: { g: number; x: number }[]; x0: number; x1: number; y0: number; y1: number } {
  const gs: { g: number; x: number }[] = [];
  let x = 0, y0 = Infinity, y1 = -Infinity, x0 = Infinity, x1 = -Infinity;
  for (const d of String(n)) {
    const sh = shaper.shapeWord(AR_DIGITS[+d]);
    for (const g of sh.glyphs) {
      const [bx0, by0, bx1, by1] = shaper.inkBounds(g.g);
      gs.push({ g: g.g, x: x + g.dx });
      x0 = Math.min(x0, x + g.dx + bx0); x1 = Math.max(x1, x + g.dx + bx1);
      y0 = Math.min(y0, by0); y1 = Math.max(y1, by1);
    }
    x += sh.advance + (shaper.inkBounds(sh.glyphs[0].g)[2] - shaper.inkBounds(sh.glyphs[0].g)[0]) * 0.25;
  }
  return { gs, x0, x1, y0, y1 };
}

/** Where an āyah's end has both signs over its circle and a rukūʿ's small ع, the two stand side by side as in the print, the
 *  signs at the right: how far the middle of each is from the circle's, font units. */
export function besideRuku(shaper: Shaper, view: PageView, style: Style, rukuOn: boolean, it: Item, signs: number): { signs: number; ain: number } {
  if (!rukuOn || it.t !== "ayah" || !view.ruku!.marks[it.slot]) return { signs: 0, ain: 0 };
  const [a, , c] = shaper.inkBounds(shaper.shapeWord(AIN).glyphs[0].g), ain = (c - a) * style.ruku.textScale, gap = PAUSE_GROUP.rowGap;
  return { signs: (ain + gap) / 2, ain: -(signs + gap) / 2 };
}

/** The quarters' words of a page: each written sideways in the margin (`marginSide`) beside the line that has its word (or the
 *  āyah end after it), its letters' tops towards the text, as the 13-line Indo-Pak print writes them: down the right margin,
 *  up the left. Where a rukūʿ stack (`stacks`, its glyphs) is beside it, the word is set into the stack's shape, as near the
 *  text as their outlines let it (pp. 10, 35): slid along the stack, at most `QUARTER.slide` past its line, the tops of its
 *  letters between the numbers and the ع. Nothing where the page has not the word. */
export function quarterMarks(shaper: Shaper, view: PageView, G: Geometry, style: Style, words: ReadonlyMap<string, string>,
  placed: { li: number; n: number; it: Item }[], stacks: readonly DrawGlyph[], glyphs: DrawGlyph[], warnings: string[]): QuarterDrawn[] {
  const col = G.quarterCol ?? 0, right = marginSide(G, view.page) === "right", outer = Math.max(G.outer ?? 0, col);
  // a stack's ink as the word keeps clear of it: its ع as drawn, and each number as its box, `QUARTER.number` wider all round
  const ain = shaper.shapeWord(AIN).glyphs[0].g, about = G.lineHeight * QUARTER.number;
  const stackPolys = stacks.flatMap((g): Pt[][] => {
    if (g.g === ain) return drawnPolys(shaper, g);
    const [a, b, c, d] = shaper.inkBounds(g.g);
    const l = g.x + a * g.scale - about, r = g.x + c * g.scale + about, t = g.y - d * g.scale - about, u = g.y - b * g.scale + about;
    return [[[l, t], [r, t], [r, u], [l, u]]];
  });
  const out: QuarterDrawn[] = [];
  for (const [slot, word] of words) {
    const at = quarterAt(placed, slot);
    if (!at) continue;
    if (col <= 0) { warnings.push(`quarter after ${slot}: no margin (Geometry.quarterCol), its word is not drawn`); continue; }
    const shape = MARGIN_WORDS[word];
    if (!shape) { warnings.push(`quarter after ${slot}: no outline of ${word} (scripts/margin_words.ts)`); continue; }
    // the whole word as one outline, font units, turned about the middle of its ink
    const cmds = parsePath(shape);
    const [x0, y0, x1, y1] = outlineBounds(cmds), mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
    const path = cmds.map((c) => c.type + c.values.flatMap((u, i, all) => {
      if (i % 2) return [];
      const a = u - mx, b = all[i + 1] - my;
      return (right ? [-b, a] : [b, -a]).map((n) => +n.toFixed(2));
    }).join(" ")).join("");
    // (`from`, `to`: how far out from the text's side of the page: alone, the word is in the middle of its column and the
    // borrowed white, the page's edge clear of it)
    const edge = G.fontSize * QUARTER.edge, from = -borrowed(G, right), to = col - edge;
    const k = Math.min(G.fontSize * QUARTER.em / 1000, G.lineHeight * QUARTER.fill / (x1 - x0), (to - from) / (y1 - y0));
    const hw = (y1 - y0) / 2 * k, hh = (x1 - x0) / 2 * k;
    const xAt = (u: number) => (right ? G.width + u : -u);
    let cx = xAt((from + to) / 2), cy = lineTop(G, at.li) + G.lineHeight / 2;
    // (its outline is drawn, not the glyph `g`, which is only one the font has)
    const sign: DrawGlyph = { g: shaper.glyphOf(0x0627)!, path, x: cx, y: cy, scale: k, colour: style.ink, slot: null, mark: "quarter" };
    const slide = Math.round(G.lineHeight * QUARTER.slide), apart = G.lineHeight * QUARTER.apart;
    const beside = stackPolys.filter((q) => q.some(([, y]) => y > cy - hh - slide - apart) && q.some(([, y]) => y < cy + hh + slide + apart));
    if (beside.length) {
      // as near the text as it can stand, and as near its own line's middle: the place along the stack where the two
      // together are least, a px along it (`QUARTER.along`) against a px out from the text
      const inner = G.lineHeight * QUARTER.air - (right ? G.marginRight : G.marginLeft);
      sign.x = xAt(inner + hw);
      const points = outlinePoints(drawnPolys(shaper, sign), 1.5), most = Math.floor(outer - edge - inner - 2 * hw);
      // (a px more than `apart`: the word's outline is measured at points 1.5 px apart)
      const clear = (u: number, d: number) => !!clearOf(points, beside, apart + 1, [[right ? u : -u, d]]);
      /** How far out the word at `d` along the stack must stand, where under `limit`; else `limit`. */
      const nearest = (d: number, limit: number) => {
        if (!clear(limit - 1, d)) return limit;   // (further out is never nearer a stack)
        let lo = 0, hi = limit - 1;
        while (lo < hi) { const mid = (lo + hi) >> 1; if (clear(mid, d)) hi = mid; else lo = mid + 1; }
        return lo;
      };
      let best = most + 1, along = 0, cost = Infinity;
      for (let d = 0; d <= slide; d += 2) for (const at of d ? [d, -d] : [0]) {
        // (further out than this, the place is no better than one already found)
        const limit = Math.min(most + 1, Math.ceil(cost - QUARTER.along * d));
        if (limit <= 0) continue;
        const u = nearest(at, limit);
        if (u < limit) { best = u; along = at; cost = u + QUARTER.along * d; }
      }
      if (best > most) warnings.push(`quarter after ${slot}: no room beside the rukūʿ mark, its word is over it`);
      cx = xAt(inner + hw + Math.min(best, most));
      cy += along;
      sign.x = cx;
      sign.y = cy;
    }
    glyphs.push(sign);
    out.push({ slot, line: at.n, word, box: { x0: cx - hw, x1: cx + hw, y0: cy - hh, y1: cy + hh } });
  }
  return out;
}

/** The rukūʿ marks of a page (the module's docstring): the small ع over each mark's āyah end (or word end), and the
 *  margin stacks. Glyphs are pushed after the text's. */
export function rukuMarks(shaper: Shaper, view: PageView, G: Geometry, style: Style, s: number,
  placed: { li: number; n: number; y: number; it: Item; xl: number; xr: number; pieces: Piece[]; s: number }[],
  glyphs: DrawGlyph[], stackInk: DrawGlyph[], worded: ReadonlySet<number | undefined>, warnings: string[]): RukuDrawn[] {
  const R = style.ruku;
  const marks = view.ruku!.marks;
  const ain = shaper.shapeWord(AIN).glyphs[0].g;
  const [ax0, ay0, ax1, ay1] = shaper.inkBounds(ain);
  const push = (g: number, x: number, y: number, k: number) =>
    glyphs.push({ g, x, y, scale: k, colour: R.colour, slot: null, mark: "ruku" });
  const inkTop = (pcs: Piece[]) => Math.max(...pcs.map((p) => p.y + shaper.inkBounds(p.g)[3] * p.scale));
  const out: RukuDrawn[] = [];
  const perLine = new Map<number, { slot: string; m: RukuMark; li: number; n: number; at: number }[]>();
  for (const [slot, m] of Object.entries(marks)) {
    // the word's run (its last on the page: an added word of the same slot comes after it), then what follows it
    let k = -1;
    placed.forEach((p, i) => { if (p.it.t === "word" && p.it.slot.replace(/[a-h]$/, "") === slot) k = i; });
    const ay = placed.findIndex((p) => p.it.t === "ayah" && p.it.slot === slot);
    if (k < 0 && ay < 0) { warnings.push(`rukūʿ after ${slot}: the word is not drawn on this page`); continue; }
    const over: "ayah" | "end" = ay >= 0 ? "ayah" : "end";
    const p = placed[ay >= 0 ? ay : k];
    // the small ع: centred over the āyah-end run, or over the word's left (last) end; its ink bottom `gap` above the
    // run's ink top
    const ks = s * R.textScale;
    const top = p.y - inkTop(p.pieces) * s;
    const row = over === "ayah" && p.it.t === "ayah" && p.it.pause ? shaper.inkBounds(overCircle(shaper, p.it.pause)) : null;
    const cx = over === "ayah" ? (p.xl + p.xr) / 2 + (row ? besideRuku(shaper, view, style, true, p.it, row[2] - row[0]).ain * s : 0) : p.xl + ((ax1 - ax0) * ks) / 2;
    push(ain, cx - ((ax0 + ax1) / 2) * ks, top - R.textGap * s + ay0 * ks, ks);
    const l = perLine.get(p.li) ?? [];
    l.push({ slot, m, li: p.li, n: p.n, at: ay >= 0 ? ay : k });
    perLine.set(p.li, l);
    out.push({ slot, line: p.n, over, box: { x0: 0, x1: 0, y0: 0, y1: 0 } });
  }
  const outer = G.outer ?? 0;
  if (outer <= 0) {
    if (out.length) warnings.push("rukūʿ marks: no outer margin (Geometry.outer), the margin signs are not drawn");
    return out;
  }
  // the margin stack, font units at scale 1 (y up from the ع's baseline): the number above, the ع, the number below
  const side = marginSide(G, view.page);
  // (under the Indo-Pak divisions the stacks stand next to the text, in the white beside the lines, and the margin is also
  // the quarters' words': `quarterMarks`)
  const colW = G.quarterCol ? RUKU_COL : outer;
  const white = side === "right" ? G.marginRight : G.marginLeft, inner = G.lineHeight * QUARTER.air - white;
  const colX0 = side === "right" ? G.width : -colW;
  const LH = G.lineHeight, ink0 = glyphs.length;
  for (const [li, ms0] of perLine) {
    const ms = [...ms0].sort((a, b) => a.at - b.at);   // reading order
    const boxTop = lineTop(G, li);
    // stacks side by side, centred in the column; scaled so they fit the column's width and the line box's height
    const stacks = ms.map(({ m }) => {
      const above = numberGlyphs(shaper, m.in_surah), inside = numberGlyphs(shaper, m.ayat);
      const below = m.in_juz == null ? null : numberGlyphs(shaper, m.in_juz);
      const d = R.digitScale, di = R.insideScale, gap = R.stackGap;
      // the extent with the numbers at `size`: the frame (R.frameScale) fits the stack and places the ع; the numbers
      // are drawn at R.digitScale, `gap` from the ع as at any size
      const extent = (size: number) => {
        const aH = (above.y1 - above.y0) * size, bH = below ? (below.y1 - below.y0) * size : 0;
        return {
          top: ay1 + gap + aH, bottom: below ? ay0 - gap - bH : ay0,
          w: Math.max(ax1 - ax0, (above.x1 - above.x0) * size, below ? (below.x1 - below.x0) * size : 0),
        };
      };
      const frame = extent(R.frameScale), drawn = extent(d);
      // y offsets (up) relative to the ع's baseline
      const yAbove = ay1 + gap - above.y0 * d;
      const yBelow = below ? ay0 - gap - below.y1 * d : 0;
      return { above, inside, below, d, di, yAbove, yBelow, frame, top: drawn.top, bottom: drawn.bottom, w: frame.w };
    });
    const totalW = stacks.reduce((a, q) => a + q.w, 0) + R.sideGap * (stacks.length - 1);
    const maxH = Math.max(...stacks.map((q) => q.frame.top - q.frame.bottom));
    // (a stack taller than its line box stays in it where the next line has one too)
    const tall = perLine.has(li - 1) || perLine.has(li + 1) ? Math.min(R.height, 0.9) : R.height;
    // (under the Indo-Pak divisions every stack is the smaller one, with a word beside it or with none, as the print draws
    // them at one size; its numbers moved from the ع until it runs `QUARTER.tall` of the line)
    const small = !!G.quarterCol, carries = worded.has(li);
    const k = Math.min(LH * tall / maxH, (colW * 0.8) / totalW) * (small ? QUARTER.small : 1);
    if (small) for (const q of stacks) {
      const more = Math.max(0, LH * QUARTER.tall / k - (q.top - q.bottom)) / 2;
      q.yAbove += more;
      q.top += more;
      if (q.below) { q.yBelow -= more; q.bottom -= more; }
      q.frame = { ...q.frame, top: q.frame.top + more, bottom: q.frame.bottom - (q.below ? more : 0) };
    }
    // (centred in the column; with the quarters' words, next to the text, as the print has them, so that a word can stand
    // beside them)
    let x = !G.quarterCol ? colX0 + (colW - totalW * k) / 2 : side === "right" ? G.width + inner : -inner - totalW * k;
    // the marks of one line stand in reading order from the text outwards
    const order = side === "right" ? stacks : [...stacks].reverse();
    const slots = side === "right" ? ms : [...ms].reverse();
    order.forEach((q, j) => {
      const cx = x + (q.w * k) / 2;
      // the stack centred in the line box (its frame: the ع stands where it stands at any size of the numbers)
      const base = boxTop + LH / 2 + ((q.frame.top + q.frame.bottom) / 2) * k;
      push(ain, cx - ((ax0 + ax1) / 2) * k, base, k);
      const num = (ng: ReturnType<typeof numberGlyphs>, sc: number, yUp: number, xc: number) => {
        const left = xc - ((ng.x0 + ng.x1) / 2) * sc * k;
        for (const g of ng.gs) push(g.g, left + g.x * sc * k, base - yUp * k, sc * k);
      };
      // (beside a word, a narrow number keeps to the text's side of the ع, flush with it, so that the word's tall letters
      // pass it)
      const toText = (ng: ReturnType<typeof numberGlyphs>) => (carries ? (side === "right" ? -1 : 1) * Math.max(0, (ax1 - ax0) - (ng.x1 - ng.x0) * q.d) / 2 * k : 0);
      num(q.above, q.d, q.yAbove, cx + toText(q.above));
      if (q.below) num(q.below, q.d, q.yBelow, cx + toText(q.below));
      // the āyāt count in the ع's head: the head is the upper part of the glyph, its mouth to the left
      const hx = ax0 + (ax1 - ax0) * R.insideX, hy = ay1 - (ay1 - ay0) * R.insideY;
      const ins = q.inside;
      num(ins, q.di, hy - ((ins.y0 + ins.y1) / 2) * q.di, cx + (hx - (ax0 + ax1) / 2) * k);
      const d = out.find((o) => o.slot === slots[j].slot)!;
      d.box = { x0: x, x1: x + q.w * k, y0: base - q.top * k, y1: base - q.bottom * k };
      x += (q.w + R.sideGap) * k;
    });
  }
  stackInk.push(...glyphs.slice(ink0));
  return out;
}
