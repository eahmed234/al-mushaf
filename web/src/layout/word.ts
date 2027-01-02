/** The placement of a word: its glyphs as drawn (`pieces`), every sign of it set (docs/render.md, "How each sign is placed"). */
import { type Shaper, type FeatureRange, fontGlyph, SIGN_GLYPH } from "../shape.ts";
import { letterIndex, TATWEEL, DOT_SIGN, SMALL_SIN, ALIF, CGJ, IMALA, DAGGER, isImala, NO_JOIN, ZERO, WAW, DUAL_JOINING } from "./chars.ts";
import { inkMeets, stemHead } from "./glyphs.ts";
import { MADDAH_OWN, DOT_STACK, STACKED, underBowl, clearMarks, stackOnDot } from "./marks.ts";
import { placeSakt } from "./sakt.ts";
import { JOINED_DOT, seatLetters, wawDots, seatSmalls, joinedDots, KASHIDA_DRAWN, hamzahsUnder, SEAT, ALIF_DOT, placeOnHamzah, YA_DOT, smallOf, DOT_BELOW, DAGGER_IMALA, DAGGER_SHADDAH, IMALA_CLEAR, SEAT_ZERO } from "./seats.ts";
import { signForms, SIGN_FORMS } from "./signs.ts";
import type { Piece, P } from "./types.ts";

/** The dot's placing: gap to its neighbours, scale, height of its middle, and the least opening of its slot. */
export const DOT = { gap: 80, dotScale: 0.85, dotMid: 230, vowelGap: 50, minOpen: 0 } as const;
/** The standing dot (drawn as the diamond, `SIGN_FORMS`) kept `clear` units from the ink of every other letter, its
 *  marks too, by opening its slot further (`signFaults` asks 20). */
export const STAND_DOT = { clear: 25 } as const;
/** The vowels drawn below a standing dot (its letter's kasrah or kasratān, ٱلۡبِغَآـِ۬ and the rawm of هَٰٓؤُلَآءِ); the rest
 *  go above it. */
export const LOW_VOWELS = new Set([0x0650, 0x064d]);
const lowDotCache = new WeakMap<object, number>();
/** The imālah sign (U+065C) of a standing dot letter (an eased hamzah with imālah, رٜـٜ۬ا: budur 107; the Ḥamzah print
 *  p. 137 sets the imālah dot under the hamzah, on the line's low dots): its height under a kashida, from the font. */
function lowDotY(shaper: Pick<Shaper, "shapeWord" | "glyphOf">): number {
  let y = lowDotCache.get(shaper);
  if (y === undefined) {
    const g = shaper.glyphOf(0x065c);
    y = shaper.shapeWord("\u0640\u065c").glyphs.find((q) => q.g === g)?.dy ?? -260;
    lowDotCache.set(shaper, y);
  }
  return y;
}
const ZWNJ = "\u200c";

/** The word's glyphs as drawn and its advance, font units. `dot`: the word's tas-hīl dot letters as [start, end)
 *  code-point ranges (the page view's `dot`); `taqlil`: its imālah signs read as taqlīl (the item's, `SIGN_FORMS`).
 *  A shaper that keeps its placed words (`Shaper.placed`) places each once; what it gives is not to be changed. */
export function pieces(shaper: Shaper, text: string, features?: readonly FeatureRange[], p = DOT,
  dot: readonly (readonly [number, number])[] = [], taqlil: readonly (readonly [number, number])[] = []): { pieces: Piece[]; advance: number } {
  const kept = p === DOT ? shaper.placed : undefined;
  if (!kept) return placeWord(shaper, text, features, p, dot, taqlil);
  const key = (MADDAH_OWN.on ? "" : "\u0001") + (MADDAH_OWN.between ? "" : "\u0003") + (JOINED_DOT.on ? "" : "\u0002") + (features?.length || dot.length || taqlil.length ? JSON.stringify([text, features ?? [], dot, taqlil]) : text);
  let w = kept.get(key);
  if (!w) kept.set(key, (w = placeWord(shaper, text, features, p, dot, taqlil)));
  return w;
}
function placeWord(shaper: Shaper, text: string, features: readonly FeatureRange[] | undefined, p: typeof DOT,
  dot: readonly (readonly [number, number])[], taqlil: readonly (readonly [number, number])[]): { pieces: Piece[]; advance: number } {
  const cps = Array.from(text);
  const letter = letterIndex(cps);
  const tatweel = shaper.glyphOf(TATWEEL);
  const dotG = shaper.glyphOf(DOT_SIGN)!;
  const sinG = shaper.glyphOf(SMALL_SIN);
  // the signs drawn as outlines of our own (SIGN_FORMS): swapped for the font's dots as shaped, before any placement
  const forms = signForms(cps, letter, taqlil);
  const isDot = (g: number) => fontGlyph(shaper, g) === dotG;
  // the standing dot: the diamond's ink where it is drawn so (an eased hamzah on a kashida, always)
  const [dx0, dy0, dx1, dy1] = shaper.inkBounds(SIGN_FORMS.on ? SIGN_GLYPH.diamond : dotG);
  const dotW = (dx1 - dx0) * p.dotScale, dotH = (dy1 - dy0) * p.dotScale;
  const dotBottom = p.dotMid - dotH / 2, dotTop = p.dotMid + dotH / 2;
  // the small alif and the tas-hīl dot on one letter (SEAT): on an alif, reordered for the font; else set by hand
  const seats = seatLetters(cps, letter);
  // each such letter goes to the font in one order, whichever was typed (a sort by HarfBuzz would merge the two marks'
  // clusters): on an alif, the dot before a CGJ and the small alif after it; else the dot last (the sorted order)
  const onWaw = wawDots(cps, letter);
  const onSeat = seatSmalls(cps, letter);
  const reorder = new Map<number, number[]>(), onDagger: { dagger: number; dot: number }[] = [];
  for (const [lt, s] of seats) {
    const alif = cps[s.base].codePointAt(0) === ALIF, marks: number[] = [];
    for (let j = s.base + 1; j < cps.length && letter[j] === lt; j++) if (j !== (alif ? s.dagger : s.dot)) marks.push(j);
    reorder.set(lt, alif ? [s.base, ...marks, -1, s.dagger] : [s.base, ...marks, s.dot]);  // -1: the CGJ
    if (!alif) onDagger.push(s);
  }

  // the dot letters drawn as a kashida with the dot on it (JOINED_DOT): shaped with their tatweel, joined
  const joined = JOINED_DOT.on ? joinedDots(cps, letter) : new Set<number>();
  // shape the word, with `kash[k]` tatweels after letter k (room for the sakt signs; none otherwise)
  const shapeWith = (kash: ReadonlyMap<number, number>) => {
    // wrap each standalone-dot letter in ZWNJs; `at` maps the shaped text's code points back to `text`'s
    const src: string[] = [], at: number[] = [], added = new Set<number>(), joiner = new Set<number>();
    let last = 0;
    const put = (k: number) => {
      const end = k + 1 === cps.length || letter[k + 1] !== letter[k];
      const reo = reorder.get(letter[k]);
      if (!reo) { src.push(cps[k]); at.push(k); }
      else if (end) {
        // the whole letter at its last code point, in the order above
        const dagger = reo[reo.length - 1];
        for (const j of reo) {
          if (j < 0) { joiner.add(src.length); src.push(CGJ); at.push(dagger); }
          else { src.push(cps[j]); at.push(j); }
        }
      }
      const n = kash.get(letter[k]) ?? 0;
      if (n && end) {
        const b = letter.indexOf(letter[k]);  // (the tatweel counts as its letter's base: its colour, not a mark)
        for (let j = 0; j < n; j++) { added.add(src.length); src.push(String.fromCodePoint(TATWEEL)); at.push(b); }
      }
    };
    for (const [s, e] of dot) {
      if (joined.has(letter[s])) continue;   // (no break in the joining)
      for (let k = last; k < s; k++) put(k);
      src.push(ZWNJ); at.push(s);
      for (let k = s; k < e; k++) put(k);
      src.push(ZWNJ); at.push(e - 1);
      last = e;
    }
    for (let k = last; k < cps.length; k++) put(k);
    const wrapped = src.length !== cps.length || at.some((t, i) => t !== i);
    const feats = wrapped && features ? remapFeatures(features, at) : features;
    const shaped = shaper.shapeWord(wrapped ? src.join("") : text, feats);
    const dotLetters = new Set<number>();
    // (a tatweel is a dot letter's only where its letter carries the tas-hīl dot: KASHIDA_DRAWN)
    const hasDot = (lt: number) => !joined.has(lt) && (!KASHIDA_DRAWN.on || cps.some((c, j) => letter[j] === lt && c.codePointAt(0) === DOT_SIGN));
    for (const g of shaped.glyphs) if (g.g === tatweel && !added.has(g.cl) && hasDot(letter[at[g.cl]])) dotLetters.add(letter[at[g.cl]]);
    // pass 1: zero-width slots in place of the dot letters' tatweels
    const ps: P[] = [];
    const slotAt = new Map<number, number>();
    let x = 0;
    for (const g of shaped.glyphs) {
      const ch = at[g.cl], lt = letter[ch];
      if (g.g === tatweel && dotLetters.has(lt) && !added.has(g.cl)) {
        slotAt.set(lt, ps.length);
        continue;
      }
      if (joiner.has(g.cl) && g.ax === 0) continue;  // the CGJ's glyph (SEAT): nothing to draw
      const f = forms.get(ch);
      ps.push({ g: f !== undefined && fontGlyph(shaper, f) === g.g ? f : g.g, x: x + g.dx, y: g.dy, letter: lt, ax: g.ax, ch, free: g.g === sinG && g.dx === 0 && g.dy === 0,
        kash: added.has(g.cl) });
      x += g.ax;
    }
    hamzahsUnder(shaper, ps, cps, letter);
    // the small alif as the dot's seat (SEAT): its spacing glyph on the line, the dot centred over it
    for (const s of onDagger) {
      const d = ps.find((q) => q.ch === s.dagger), o = ps.find((q) => q.ch === s.dot);
      if (!d || !o) continue;
      const [ax0, ay0, ax1, ay1] = shaper.inkBounds(d.g);
      if (d.ax > 0) d.y = -ay0;
      const [ox0, oy0, ox1, oy1] = shaper.inkBounds(o.g);
      o.x = d.x + (ax0 + ax1) / 2 - (ox0 + ox1) / 2;
      o.y = d.y + ay1 + SEAT.gap - oy0;
      // clear of every other glyph (`SEAT.clear` from its ink, no box over the sign's): the nearest place over the small
      // alif, the sign's centre over its ink and its foot no lower, by `move` units at most (the diamond, larger than
      // the dot was, under the fatḥah of the rāʾ before it: أَرَٰ۬يۡتَكُمُۥ)
      const C = SEAT.clear, x0 = o.x, y0 = o.y;
      const free = () => !ps.some((q) => {
        if (q === o || q === d) return false;
        const [a, b, c, e] = shaper.inkBounds(q.g).map((v) => v * (q.scale ?? 1));
        if (a === c) return false;
        return (q.x + c > o.x + ox0 && q.x + a < o.x + ox1 && q.y + e > o.y + oy0 && q.y + b < o.y + oy1) ||
          inkMeets(shaper, q, o.x + ox0 - C, o.x + ox1 + C, o.y + oy0 - C, o.y + oy1 + C);
      });
      if (!free()) {
        const half = (ax1 - ax0) / 2, tries: [number, number][] = [];
        for (let dy = 0; dy <= SEAT.move; dy += 5) for (let dx = -half; dx <= half; dx += 5) tries.push([dx, dy]);
        tries.sort((u, v) => Math.hypot(...u) - Math.hypot(...v));
        const ok = tries.find(([dx, dy]) => { o.x = x0 + dx; o.y = y0 + dy; return free(); });
        if (!ok) { o.x = x0; o.y = y0; }
      }
    }
    for (let j = 1; j < cps.length; j++) {   // the tas-hīl dot over an alif: on its hamzah's place (HAMZAH_PLACE)
      if (cps[j].codePointAt(0) !== DOT_SIGN || cps[letter.indexOf(letter[j])].codePointAt(0) !== ALIF) continue;
      const lt = letter[j], b = ps.find((q) => q.ch === letter.indexOf(lt)), o = ps.find((q) => q.ch === j);
      if (!b || !o) continue;
      if (seats.has(lt)) {   // with the small alif (SEAT): over the alif's stem head (ALIF_DOT)
        const [h0, h1, top] = stemHead(shaper, b.g), [ox0, oy0, ox1, oy1] = shaper.inkBounds(o.g), C = ALIF_DOT.clear;
        const near = (q: P) => q !== o && q !== b && inkMeets(shaper, q, o.x + ox0 - C, o.x + ox1 + C, o.y + oy0 - C, o.y + oy1 + C);
        if (o.y + oy0 >= b.y + top && o.x + ox1 > b.x + h0 && o.x + ox0 < b.x + h1 && !ps.some(near)) continue;
        o.x = b.x + (h0 + h1) / 2 - (ox0 + ox1) / 2;
        o.y = Math.max(o.y, b.y + top + ALIF_DOT.gap - oy0);
        continue;
      }
      x += placeOnHamzah(shaper, ps, cps, letter, o, b, lt);
    }
    for (let j = 1; j < cps.length; j++) {   // the tas-hīl dot under a yāʾ seat (YA_DOT)
      const bc = cps[letter.indexOf(letter[j])].codePointAt(0);
      if (cps[j].codePointAt(0) !== DOT_SIGN || (bc !== 0x064a && bc !== 0x0649)) continue;
      const b = ps.find((q) => q.ch === letter.indexOf(letter[j])), o = ps.find((q) => q.ch === j);
      if (!b || !o) continue;
      const [ox0, oy0, ox1, oy1] = shaper.inkBounds(o.g), C = YA_DOT.clear;
      for (let t = 0; t < 4; t++) {
        const X0 = o.x + ox0 - C, X1 = o.x + ox1 + C, Y0 = o.y + oy0 - C, Y1 = o.y + oy1 + C;
        const hit = ps.find((q) => q !== o && q !== b && inkMeets(shaper, q, X0, X1, Y0, Y1));
        if (!hit) break;
        o.y = hit.y + shaper.inkBounds(hit.g)[1] * (hit.scale ?? 1) - C - oy1 - 1;
      }
    }
    for (const s of onWaw) {   // the dot over its wāw: on its hamzah's place (HAMZAH_PLACE)
      const w = ps.find((q) => q.ch === s.base), o = ps.find((q) => q.ch === s.dot);
      if (w && o) x += placeOnHamzah(shaper, ps, cps, letter, o, w, letter[s.base]);
    }
    for (const s of onSeat) {   // the small letter over its kept seat: on its hamzah's place (HAMZAH_PLACE)
      const b = ps.find((q) => q.ch === s.base), o = smallOf(shaper, ps, cps, s);
      if (b && o) x += placeOnHamzah(shaper, ps, cps, letter, o, b, letter[s.base]);
    }
    for (let j = 1; j < cps.length; j++) {   // the tas-hīl dot below an alif (DOT_BELOW); lām-alif: the font's own
      if (cps[j].codePointAt(0) !== IMALA || cps[j - 1].codePointAt(0) !== ALIF) continue;
      const b = ps.find((q) => q.ch === j - 1), o = ps.find((q) => q.ch === j && q !== b);
      if (!b || !o) continue;
      const ink = (q: P) => shaper.inkBounds(q.g);
      const [bx0, , bx1] = ink(b), [ox0, oy0, ox1, oy1] = ink(o), C = DOT_BELOW.clear;
      o.x = b.x + (bx0 + bx1) / 2 - (ox0 + ox1) / 2;
      const meets = () => ps.find((q) => q !== o && q !== b &&
        inkMeets(shaper, q, o.x + ox0 - C, o.x + ox1 + C, o.y + oy0 - C, o.y + oy1 + C));
      let hit = meets();
      if (hit && hit.letter < b.letter) {   // lower: its top `clear` under the foot of the letter before (by `drop` at most)
        const drop = Math.min(DOT_BELOW.drop, o.y + oy1 - (hit.y + ink(hit)[1] - C));
        if (drop > 0) o.y -= drop;
        hit = meets();
      }
      if (hit && hit.letter < b.letter) {   // still within `clear`: room after that letter
        let need = 0;
        for (let t = 0; t < 40 && hit; t++) { need += 10; for (const q of ps) if (q.letter <= hit.letter) q.x += 10; hit = meets(); }
        x += need;
      }
    }
    for (let j = 1; DAGGER_IMALA.on && j < cps.length; j++) {   // a letter's imālah sign beside its small alif (DAGGER_IMALA)
      if (cps[j].codePointAt(0) !== IMALA) continue;
      const bi = letter.indexOf(letter[j]), bc = cps[bi].codePointAt(0);
      if (bc === ALIF || bc === TATWEEL) continue;
      // (by glyph and letter, not cluster: HarfBuzz reorders the marks and may merge their clusters, رٰٜٓ as the views
      // have it)
      const di = cps.findIndex((m, k) => letter[k] === letter[j] && m.codePointAt(0) === DAGGER), ig = shaper.glyphOf(IMALA);
      const b = ps.find((q) => q.ch === bi && q.ax > 0), mine = ps.filter((q) => q !== b && q.letter === letter[j]);
      const o = mine.find((q) => fontGlyph(shaper, q.g) === ig), d = mine.find((q) => q.ax > 0);   // (the small alif as its own spacing glyph)
      if (di < 0 || !d || !b || !o) continue;
      const rest = cps.filter((_, k) => k !== di), lt = (cl: number) => letter[cl >= di ? cl + 1 : cl];
      const bare = shaper.shapeWord(rest.join(""));
      let bx = 0, gb: { x: number; y: number; g: number } | undefined, go: typeof gb;
      for (const g of bare.glyphs) {
        if (lt(g.cl) === letter[j] && g.ax > 0 && !gb) gb = { x: bx + g.dx, y: g.dy, g: g.g };
        if (lt(g.cl) === letter[j] && g.g === ig) go = { x: bx + g.dx, y: g.dy, g: g.g };
        bx += g.ax;
      }
      if (!gb || !go) continue;
      const cx = (g: number) => { const [a, , c] = shaper.inkBounds(g); return (a + c) / 2; };
      o.x = b.x + cx(b.g) + (go.x - gb.x - cx(gb.g));
      o.y = b.y + (go.y - gb.y);
    }
    for (let j = 1; DAGGER_SHADDAH.on && !shaper.config.standIn && j < cps.length; j++) {   // a small alif on its letter's shaddah (DAGGER_SHADDAH)
      if (cps[j].codePointAt(0) !== DAGGER) continue;
      const bi = letter.indexOf(letter[j]), has = (c: number) => cps.some((m, k) => letter[k] === letter[j] && m.codePointAt(0) === c);
      if (!has(0x0651) || !has(IMALA) || has(0x064e)) continue;
      const shape = shaper.shapeWord(cps.map((c, k) => (letter[k] === letter[j] && isImala(c) ? "\u064e" : c)).join("")), b = ps.find((q) => q.ch === bi && q.ax > 0);
      const own = (cl: number) => letter[cl] === letter[j];
      let x0 = 0, bx: number | undefined, by = 0;
      const at = new Map<number, { x: number; y: number }>();
      for (const g of shape.glyphs) {
        if (own(g.cl) && g.ax > 0 && bx === undefined) { bx = x0 + g.dx; by = g.dy; }
        if (own(g.cl) && g.ax === 0) at.set(g.g, { x: x0 + g.dx, y: g.dy });
        x0 += g.ax;
      }
      if (!b || bx === undefined) continue;
      // (by glyph, not cluster, as above; the shaddah and the dots stand where they stood, and the imālah sign is not moved)
      for (const q of ps) {
        const to = q !== b && q.letter === letter[j] ? at.get(q.g) : undefined;
        if (to) { q.x = b.x + to.x - bx; q.y = b.y + to.y - by; }
      }
    }
    if (IMALA_CLEAR.on) {   // clear of all ink and apart from the other signs (IMALA_CLEAR)
      const ig = shaper.glyphOf(IMALA), C = IMALA_CLEAR.clear, A = IMALA_CLEAR.apart;
      // (the standing dot letters' pieces are set in pass 2: left out here)
      const dotLts = new Set<number>();
      for (const g of shaped.glyphs) if (g.g === tatweel && !added.has(g.cl)) dotLts.add(letter[at[g.cl]]);
      const signs = cps.flatMap((c, j) => {
        const bc = cps[letter.indexOf(letter[j])].codePointAt(0);
        if (!isImala(c) || bc === ALIF || dotLts.has(letter[j])) return [];   // (a kashida's: سَحِّـٰٜرٍ)
        const o = ps.find((q) => q.letter === letter[j] && fontGlyph(shaper, q.g) === ig);
        return o ? [o] : [];
      });
      for (const o of signs) {
        const [ox0, oy0, ox1, oy1] = shaper.inkBounds(o.g);
        const near = (q: P, d: number) => inkMeets(shaper, q, o.x + ox0 - d, o.x + ox1 + d, o.y + oy0 - d, o.y + oy1 + d);
        const inkHit = () => ps.find((q) => q !== o && fontGlyph(shaper, q.g) !== ig && !dotLts.has(q.letter) && near(q, C));
        // (room cannot be opened inside a joined stroke without cutting it, وَنٜـٜٔا: `joined` is enough there)
        const free = (l: number) => NO_JOIN.test(cps[letter.indexOf(l)]);
        const signHit = () => ps.find((q) => q !== o && fontGlyph(shaper, q.g) === ig && !dotLts.has(q.letter) &&
          near(q, free(Math.min(q.letter, o.letter)) ? A : IMALA_CLEAR.joined));
        const y0 = o.y;
        for (let k = 0; k < IMALA_CLEAR.drop && inkHit(); k += 5) o.y -= 5;
        if (inkHit()?.letter === o.letter) o.y = y0;   // (its own letter in the way all the way down: the font's)
        for (let t = 0; t < 40; t++) {
          const hit = inkHit() ?? signHit();
          if (!hit || hit.letter === o.letter) break;
          const upTo = Math.min(hit.letter, o.letter);   // room after the letter on the right of the two
          for (const q of ps) if (q.letter <= upTo) q.x += 10;
          x += 10;
        }
      }
    }
    return { ps, x, slotAt };
  };
  let { ps, x, slotAt } = shapeWith(new Map());
  // the round zero of a wāw seat (أَبۡنَٰٓوْاْ) that a sign of the letter before comes within `clear` of (its maddah, its small
  // alif): a tatweel after that letter, up to three (SEAT_ZERO). (The IndoPak font has the code point as the sukūn)
  const seatZeros = shaper.config.map[ZERO] === undefined ? [] : cps.flatMap((c, j) => {
    const b = letter.indexOf(letter[j]);
    return c.codePointAt(0) === ZERO && cps[b].codePointAt(0) === WAW && letter[b] > 0 ? [j] : [];
  });
  if (seatZeros.length) {
    const kash = new Map<number, number>();
    // (not after a small alif that will stand over the dot, DOT_STACK: nothing of it is left by the wāw, and its kashida
    // joins no letter before it, so a tatweel there is a stroke on its own that makes the wāw look joined)
    const stacked = DOT_STACK.on ? cps.join("").search(STACKED) : -1;
    for (let t = 0; t < 3; t++) {
      let grow = false;
      for (const j of seatZeros) {
        const o = ps.find((q) => q.ch === j), lt = letter[j] - 1;
        if (stacked >= 0 && letter.indexOf(lt) === stacked + 2) continue;
        if (!o || !(DUAL_JOINING.test(cps[letter.indexOf(lt)]) || cps[letter.indexOf(lt)].codePointAt(0) === TATWEEL)) continue;
        const [ox0, oy0, ox1, oy1] = shaper.inkBounds(o.g), C = SEAT_ZERO.clear;
        if (ps.some((q) => q.letter === lt && q.ax === 0 && inkMeets(shaper, q, o.x + ox0 - C, o.x + ox1 + C, o.y + oy0 - C, o.y + oy1 + C))) {
          kash.set(lt, (kash.get(lt) ?? 0) + 1);
          grow = true;
        }
      }
      if (!grow) break;
      ({ ps, x, slotAt } = shapeWith(kash));
    }
  }
  // a small sīn the font left on the baseline: each over its own letter, with room around it (SAKT)
  if (sinG !== undefined && ps.some((q) => q.free)) ({ ps, x } = placeSakt(shaper, sinG, cps, letter, shapeWith));
  // pass 2: open each slot just enough to keep `gap` from both neighbours' ink
  const dotX = new Map<number, number>();
  for (const [lt, k] of [...slotAt].sort((a, b) => a[1] - b[1])) {
    const slotX = k < ps.length ? ps[k].x : x;
    let left: P | undefined, right: P | undefined;
    for (let j = k - 1; j >= 0; j--) if (ps[j].ax > 0) { left = ps[j]; break; }
    for (let j = k; j < ps.length; j++) if (ps[j].ax > 0) { right = ps[j]; break; }
    const L = left ? left.x + shaper.inkBounds(left.g)[2] : slotX;
    const R = right ? right.x + shaper.inkBounds(right.g)[0] : slotX;
    const need = Math.max(p.minOpen, dotW + 2 * p.gap - (R - L));
    for (let j = k; j < ps.length; j++) ps[j].x += need;
    x += need;
    let at = (L + R + need - dotW) / 2;
    // the dot itself: `STAND_DOT.clear` from every other letter's ink, marks too (the diamond reaches further than the
    // round dot did: the small alif on the kashida after it, بُرَـ۬ـٰو۬اْ), else the slot opened further
    for (let t = 0; SIGN_FORMS.on && t < 40; t++) {
      const C = STAND_DOT.clear;
      if (!ps.some((q) => q.letter !== lt && inkMeets(shaper, q, at - C, at + dotW + C, dotBottom - C, dotTop + C))) break;
      for (let j = k; j < ps.length; j++) ps[j].x += 10;
      x += 10; at += 5;
    }
    // its imālah sign (at the low dots' height): `clear` from all ink (IMALA_CLEAR), else the slot opened further
    const sg = ps.find((q) => q.letter === lt && cps[q.ch] !== undefined && isImala(cps[q.ch]) && fontGlyph(shaper, q.g) === shaper.glyphOf(IMALA));
    if (sg && IMALA_CLEAR.on) {
      const [vx0, vy0, vx1, vy1] = shaper.inkBounds(sg.g), C = IMALA_CLEAR.clear, gy = lowDotY(shaper);
      for (let t = 0; t < 40; t++) {
        const gx = at + dotW / 2 - (vx0 + vx1) / 2;
        if (!ps.some((q) => q.letter !== lt && inkMeets(shaper, q, gx + vx0 - C, gx + vx1 + C, gy + vy0 - C, gy + vy1 + C))) break;
        for (let j = k; j < ps.length; j++) ps[j].x += 10;
        x += 10; at += 5;
      }
    }
    dotX.set(lt, at);
  }
  // the joined dot letters' strokes: the middle and the top of each
  const strokes = new Map([...joined].flatMap((lt): [number, { mid: number; top: number }][] => {
    const on = ps.filter((q) => q.g === tatweel && q.letter === lt);
    if (!on.length) return [];
    return [[lt, { mid: (Math.min(...on.map((q) => q.x)) + Math.max(...on.map((q) => q.x + q.ax))) / 2,
      top: Math.max(...on.map((q) => q.y + shaper.inkBounds(q.g)[3])) }]];
  }));
  const out: Piece[] = ps.map((q) => {
    let gx = q.x, gy = q.y, sc = q.scale ?? 1;
    const dx = dotX.get(q.letter), stroke = q.g === tatweel ? undefined : strokes.get(q.letter);
    if (stroke && isDot(q.g)) {   // on the stroke, as high over it as a standing dot's vowel keeps from the dot
      sc = p.dotScale;
      gx = stroke.mid - dotW / 2 - dx0 * sc;
      gy = stroke.top + p.vowelGap - dy0 * sc;
    } else if (stroke) {   // its kasrah: under the stroke where the font sets it, under the dot
      const [vx0, , vx1] = shaper.inkBounds(q.g);
      gx = stroke.mid - (vx0 + vx1) / 2;
    }
    if (dx !== undefined && isDot(q.g)) {
      sc = p.dotScale;
      gx = dx - dx0 * sc;
      gy = dotBottom - dy0 * sc;
    } else if (dx !== undefined) {   // its vowel: a kasrah below the dot, any other above it
      const [vx0, vy0, vx1, vy1] = shaper.inkBounds(q.g);
      gx = dx + dotW / 2 - (vx0 + vx1) / 2;
      const c = cps[q.ch].codePointAt(0)!;
      gy = c === 0x065c ? lowDotY(shaper)   // the imālah sign: where the font sets it under a kashida, the dot over it
        : LOW_VOWELS.has(c) ? dotBottom - p.vowelGap - vy1 : dotTop + p.vowelGap - vy0;
    }
    return { g: q.g, x: gx, y: gy, scale: sc, ch: q.ch, letter: q.letter, ...(q.ax === 0 ? { over: true as const } : {}) };
  });
  underBowl(shaper, cps, out);
  // (the last step: it moves only what the placements above left touching, and not the stack)
  clearMarks(shaper, cps, out, stackOnDot(shaper, cps, out));
  return { pieces: out, advance: x };
}

/** Feature ranges over `text` → over the ZWNJ-wrapped text (`at`: wrapped index → text index). */
function remapFeatures(fs: readonly FeatureRange[], at: readonly number[]): FeatureRange[] {
  return fs.map((f) => {
    if (f.start === undefined && f.end === undefined) return f;
    const s = f.start ?? 0, e = f.end ?? Infinity;
    let a = at.length, b = 0;
    at.forEach((t, i) => { if (t >= s && t < e) { a = Math.min(a, i); b = Math.max(b, i + 1); } });
    return { ...f, start: a, end: Math.max(a, b) };
  });
}
