/** The signs on a hamzah's seat and the stop forms' signs: their letters, their constants and their places. */
import { type Shaper, HAMZAH_JOIN } from "../shape.ts";
import { MARK, TATWEEL, DAGGER, DOT_SIGN, WAW, HIGH_WAW, HIGH_YA, ALIF_MAQSURA, ALIF, DUAL_JOINING, IMALA, isImala } from "./chars.ts";
import { inkTop, inkMeets } from "./glyphs.ts";
import type { P } from "./types.ts";

/** The tas-hīl dot (U+06EC) on a letter that also carries the small alif (U+0670), in either order. HarfBuzz sorts a
 *  letter's marks by combining class (U+0670 35 before U+06EC 230), so both orders reach the font as one; the font
 *  turns the small alif after a letter that joins nothing into its spacing glyph (raised, about 150-450 units up) and
 *  anchors the dot on that glyph at about 249 units, over its ink: a dot at mid height and no small alif to be seen
 *  (ruled 2026-12-10: Qālūn p493 43:58:2). `pieces` draws them as the prints do (Qālūn pp. 132, 493):
 *  - on an alif (43:58:2; 7:123:3, 20:71:2, 26:49:2): the dot over the alif, the small alif after it as the font
 *    draws it. The letter is shaped as alif, its other marks, U+06EC, CGJ, U+0670: the combining grapheme joiner
 *    stops the sort, so the font anchors the dot on the alif (its own anchor); the joiner's glyph is not drawn.
 *  - on any other letter (a rāʾ: 6:40:2 and the 33 like it): the small alif is the dot's seat. The letter is shaped
 *    with the dot last (the sorted order, so its glyph keeps its own cluster), then the small alif's spacing glyph is
 *    set on the line and the dot centred over its ink `gap` units above it (the print: about 80-100 units).
 *  Only where the two code points stand on one letter, not a tas-hīl dot letter (a tatweel's); no rule. */
export const SEAT = { gap: 90, clear: 20, move: 120 } as const;

/** The letters carrying both the small alif and the tas-hīl dot: letter index → code-point indices of its base, the
 *  small alif and the dot. */
export function seatLetters(cps: readonly string[], letter: readonly number[]): Map<number, { base: number; dagger: number; dot: number }> {
  const out = new Map<number, { base: number; dagger: number; dot: number }>();
  cps.forEach((c, k) => {
    if (MARK.test(c) || c.codePointAt(0) === TATWEEL) return;
    let dagger = -1, dot = -1;
    for (let j = k + 1; j < cps.length && letter[j] === letter[k]; j++) {
      const cp = cps[j].codePointAt(0);
      if (cp === DAGGER) dagger = j;
      else if (cp === DOT_SIGN) dot = j;
    }
    if (dagger >= 0 && dot >= 0) out.set(letter[k], { base: k, dagger, dot });
  });
  return out;
}

/** The tas-hīl dot (U+06EC) on a wāw seat (أؤنبئكم 3:15; the stop forms' و۬): base and dot of each such letter, as
 *  code-point indices (`wawDots`). The font has no anchor for it and leaves the dot on the baseline after the wāw;
 *  `pieces` sets it on the hamzah's place (HAMZAH_PLACE). `WAW_DOT`, a placement `gap` over the wāw's head, is the broken
 *  input of web/test/waw_dot.test.ts. */
export const WAW_DOT = { gap: 90, clear: 40 } as const;
/** The tas-hīl dot (U+06EC) on an alif, with or without the small alif (SEAT): the font anchors it over an alif that
 *  stands alone, but at the foot of one joined to the letter before (يَٰٓا۬يُّهَا, سَا۬لۡتَهُم) and of lām-alif's
 *  (ٱلۡمَلَا۬). Where the font's dot is not over the alif's head, or comes within `clear` of other ink, `pieces` sets it
 *  centred over the alif's stem head (`stemHead`; in lām-alif the alif's own glyph), `gap` above its top or where the
 *  font put it if higher, and higher than any glyph whose ink would come within `clear`. */
export const ALIF_DOT = { gap: 60, clear: 30 } as const;
/** The round zero over a wāw seat that is not read (أَبۡنَٰٓوْاْ; decisions.md, "Stop forms keep the rasm"): the font sets it over
 *  the wāw, under the maddah of the letter before; where that letter's sign comes within `clear`, the join before the wāw gets
 *  a tatweel (up to three), as for the sakt. */
export const SEAT_ZERO = { clear: 30 } as const;
/** The tas-hīl dot under a yāʾ seat (drawn as ى and U+065C, `easedYa`): where the font's dot comes within `clear` of
 *  another glyph's ink (a kasrah, a bāʾ's dot), it is set lower, under that ink. */
export const YA_DOT = { clear: 30 } as const;
export function wawDots(cps: readonly string[], letter: readonly number[]): { base: number; dot: number }[] {
  const out: { base: number; dot: number }[] = [];
  cps.forEach((c, dot) => {
    if (c.codePointAt(0) !== DOT_SIGN) return;
    const base = letter.indexOf(letter[dot]);
    if (cps[base].codePointAt(0) === WAW && !cps.some((m, j) => letter[j] === letter[dot] && m.codePointAt(0) === DAGGER)) out.push({ base, dot });
  });
  return out;
}

/** A hamzah below the line on a kashida (U+0640 U+0655: Qālūn's and Warsh's ٱلنَّبِيٓـِٕۧنَ, Qālūn print p. 9). The font
 *  anchors neither it nor its vowel on the kashida and leaves the hamzah on the baseline, inside the stroke. `pieces`
 *  keeps the font's place across (that of the hamzah above) and sets its top as far under the kashida's foot as the font
 *  sets a hamzah above over its head (`HAMZAH_JOIN.usual`), and its kasrah (kasratān) under it where the font sets it
 *  under the alif's (`underHamzah`). The other marks of the kashida (the small yāʾ) stay. Not the IndoPak font, which
 *  places its own. `on: false`: the font's (the broken input of web/test/hamzah_join.test.ts). */
export const HAMZAH_UNDER = { on: true };
const HAMZAH_BELOW = 0x0655, ALIF_HAMZAH_BELOW = "\u0625";
const BELOW_VOWELS = ["\u0650", "\u064d", "\u0656"];
const underCache = new WeakMap<object, Map<string, [number, number] | null>>();
/** Where the font sets vowel `v` under an alif's hamzah: its origin from the hamzah's. */
function underHamzah(shaper: Pick<Shaper, "shapeWord" | "glyphOf">, v: string): [number, number] | null {
  let m = underCache.get(shaper);
  if (!m) underCache.set(shaper, (m = new Map()));
  if (!m.has(v)) {
    const gs = shaper.shapeWord(ALIF_HAMZAH_BELOW + v).glyphs;
    const h = gs.find((g) => g.g === shaper.glyphOf(HAMZAH_BELOW)), o = gs.find((g) => g.g === shaper.glyphOf(v.codePointAt(0)!));
    m.set(v, h && o ? [o.dx - h.dx, o.dy - h.dy] : null);
  }
  return m.get(v)!;
}
/** Sets each kashida's hamzah below, and its vowel, under the stroke (HAMZAH_UNDER). The font's kashida at a word's end
 *  after a lām (ٱلَّٰٓـِٕ; with a hamzah above the font ligates the two) stops short of the lām's tail and over it: it is
 *  brought to it, level and lapped as a kashida and any other letter are. */
export function hamzahsUnder(shaper: Shaper, ps: P[], cps: readonly string[], letter: readonly number[]): void {
  if (!HAMZAH_UNDER.on || shaper.config.standIn) return;
  const hz = shaper.glyphOf(HAMZAH_BELOW)!, tw = shaper.glyphOf(TATWEEL)!, [tx0, ty0, tx1, ty1] = shaper.inkBounds(tw);
  /** The height of a glyph's join at its left end. */
  const level = (q: P) => { const x = shaper.inkBounds(q.g)[0] + 8; return q.y + inkTop(shaper, q.g, x, x); };
  cps.forEach((c, j) => {
    const lt = letter[j];
    if (c.codePointAt(0) !== HAMZAH_BELOW || cps[letter.indexOf(lt)].codePointAt(0) !== TATWEEL) return;
    const mine = ps.filter((q) => q.letter === lt), h = mine.find((q) => q.g === hz), stroke = mine.find((q) => q.ax > 0);
    if (!h || !stroke) return;
    const before = ps.filter((q) => q.ax > 0 && q.letter < lt).at(0);   // (the glyphs run from the word's left)
    if (before && Math.abs(level(before) - level(stroke)) > 10) {
      const dx = before.x + shaper.inkBounds(before.g)[0] + (tx1 - tx0 - shaper.advanceOf(tw)) - (stroke.x + shaper.inkBounds(stroke.g)[2]);
      const dy = level(before) - level(stroke);
      stroke.x += dx; stroke.y += dy; h.x += dx;
    }
    h.y = stroke.y + ty0 - (HAMZAH_JOIN.usual - ty1) - shaper.inkBounds(hz)[3];
    const under = [h];
    for (const v of BELOW_VOWELS) {
      const o = mine.find((q) => q.g === shaper.glyphOf(v.codePointAt(0)!)), at = o && underHamzah(shaper, v);
      if (o && at) { o.x = h.x + at[0]; o.y = h.y + at[1]; under.push(o); }
    }
    // the tail of a letter after it may come back under the stroke (ـِٕي): the two go right, along it
    const C = HAMZAH_PLACE.clear, near = (o: P) => {
      const [x0, y0, x1, y1] = shaper.inkBounds(o.g);
      return ps.some((q) => q.letter > lt && inkMeets(shaper, q, o.x + x0 - C, o.x + x1 + C, o.y + y0 - C, o.y + y1 + C));
    };
    for (let t = 0; t < HAMZAH_PLACE.nudge && under.some(near); t += 5) for (const o of under) o.x += 5;
  });
}

/** A hamzah's seat kept at a stop, read as another letter (engine/src/rules/waqf/derive.rs; decisions.md, "Stop
 *  forms keep the rasm"): the seat (ى, و or ا) with the small wāw (U+08F3) or small yāʾ (U+06E7) over it (`seatSmalls`;
 *  not where the letter also carries the small alif, يَٰحَسۡرَتَىَٰۧ). The font's anchors put the small yāʾ after a wāw on the
 *  next letter, and the small wāw on a yāʾ's tooth against the alif before it; `pieces` sets each on the hamzah's place
 *  (HAMZAH_PLACE). `SMALL_ON_SEAT`, a placement `gap` over its seat and its marks, is the
 *  broken input of web/test/seat_small.test.ts. */
export const SMALL_ON_SEAT = { gap: 50, clear: 30 } as const;
/** The tas-hīl dot below an alif (U+065C after a bare alif, a kasr hamzah's tas-hīl in a stop form; the font's imālah
 *  dot): the font sets it right of the alif, under the letter before; `pieces` centres it under the alif. Where the ink
 *  of a letter before it (the wāw's tail of وَاٜبۡرَٰهِيمَ, وَاٜذَا) comes within `clear` of it (by the outlines), it is
 *  lowered until its top is `clear` under that letter's foot, by `drop` at most, and only if still too near is room made
 *  after that letter (room alone read as a word gap after the wāw). Lām-alif keeps the font's. */
export const DOT_BELOW = { clear: 25, drop: 300 } as const;
/** The imālah sign of a letter that also carries a small alif (تَرٰٜٓءَا 26:61:2): the font sets that small alif as a
 *  spacing glyph after the letter and hangs the sign on it, on the letter's tail (`on: false`, the broken
 *  input of web/test/stop_signs.test.ts). `pieces` sets it where the font sets it on the same letter without the small
 *  alif (تَرٜـ), measured from the letter's glyph, as رٜءٜا has it and the prints (Ḥamzah print p. 370). */
export const DAGGER_IMALA = { on: true };
/** The small alif of a letter with a shaddah and no fatḥah, its imālah sign in the fatḥah's place (ٱلۡغَفّٰٜر 40:42:15): the font
 *  sets it on the shaddah, and a maddah under the two. `pieces` sets the two where the font sets them with the fatḥah,
 *  beside the shaddah, measured from the letter's glyph, as the print has it (Abū ʿAmr's, p. 472). Not the IndoPak font,
 *  which stacks every such alif. `on: false`: the font's place (the broken input of web/test/forms.test.ts). */
export const DAGGER_SHADDAH = { on: true };
/** An imālah or taqlīl sign (U+065C; KFGQPC's U+06EA) of a letter other than an alif or a kashida, from the right of
 *  the word: lowered until its ink is `clear` units from all other ink of the word (by the outlines), by `drop` at most
 *  (the font sets a hamzah's sign on the rāʾ's tail before it, رٜءٜا, and its sign under a joined rāʾ, تَرٜءَا, touches
 *  the tail); where that is not enough, or another sign is within `apart` (`joined` where the letters between are joined), room is made on the line between its letter
 *  and the other's, 10 units at a time, so each sign stays under its own letter (Ḥamzah print p. 137: two low dots side
 *  by side). `signFaults` checks every such sign, and the standing dot's, against all ink and every other sign. */
export const IMALA_CLEAR = { on: true, clear: 10, drop: 220, apart: 150, joined: 40 };
/** al-lāʾī's eased hamzah has no seat in the rasm, only the lām and the yāʾ (Abū Jaʿfar's two, 33:4:12, 58:2:12, 65:4:1,
 *  65:4:12, and Ḥamzah's stops on the word): a plain kashida (the text's tatweel) joins the two and the standing dot
 *  sits on it, centred, the letter's kasrah under the stroke. The maintainer's ruling on the look; every
 *  other standing dot stands alone between letters that do not join across it. `on: false`: that, here too (the broken
 *  input of web/test/stop_signs.test.ts). */
export const JOINED_DOT = { on: true };
/** The letters that are such a dot: a tatweel with U+06EC between a lām and the word's last letter, a yāʾ. */
export function joinedDots(cps: readonly string[], letter: readonly number[]): Set<number> {
  const out = new Set<number>(), base = (lt: number) => cps[letter.indexOf(lt)], last = Math.max(...letter);
  cps.forEach((c, j) => {
    const lt = letter[j];
    if (c === "\u06ec" && base(lt) === "\u0640" && lt > 0 && base(lt - 1) === "\u0644" && lt + 1 === last && base(last) === "\u064a") out.add(lt);
  });
  return out;
}
/** A kashida that carries a small letter and no tas-hīl dot (تُـࣳوِيهِ 70:13: Abū Jaʿfar's ibdāl, the high wāw on the
 *  kashida as his print p569 sets it; the stop forms' ـُࣳ, ـَۧ) is drawn: where the font leaves its tatweel glyph alone,
 *  only a dot letter's tatweel (U+06EC on it) gives way to the dot's slot. `on: false`: every tatweel of the word's own
 *  read as a dot letter's (a gap in the stroke: the broken input of `web/test/kashida_small.test.ts`). */
export const KASHIDA_DRAWN = { on: true };
export function seatSmalls(cps: readonly string[], letter: readonly number[]): { base: number; small: number }[] {
  const out: { base: number; small: number }[] = [];
  cps.forEach((c, small) => {
    const cp = c.codePointAt(0);
    if (cp !== HIGH_WAW && cp !== HIGH_YA) return;
    const base = letter.indexOf(letter[small]), b = cps[base].codePointAt(0);
    if (b !== ALIF_MAQSURA && b !== WAW && b !== ALIF) return;
    if (cps.some((m, j) => letter[j] === letter[small] && m.codePointAt(0) === DAGGER)) return;
    out.push({ base, small });
  });
  return out;
}

/** The small letter's glyph: by its code point, or, where HarfBuzz merged its cluster into the vowel's before it
 *  (بِاَۧسۡمَآ), by its glyph on its letter. */
export function smallOf<Q extends { ch: number; g: number; letter: number }>(shaper: Pick<Shaper, "glyphOf">, ps: readonly Q[],
  cps: readonly string[], s: { base: number; small: number }): Q | undefined {
  const g = shaper.glyphOf(cps[s.small].codePointAt(0)!);
  const lt = ps.find((q) => q.ch === s.base)?.letter;
  return ps.find((q) => q.ch === s.small && q.g === g) ?? ps.find((q) => q.letter === lt && q.g === g) ??
    ps.find((q) => q.ch === s.small);
}

/** A sign that stands for a hamzah on a kept seat (the tas-hīl dot over a wāw or an alif, the small wāw or yāʾ over a
 *  seat: decisions.md, "Stop forms keep the rasm") is set where the hamzah itself stands: the font shapes the same word
 *  with its full hamzah there (ؤ أ ئ for و ا ى/ي, that letter's sign, vowel and sukūn left out), and the sign's ink is
 *  centred on that hamzah's (`fullHamzah`), on the seat's head and low, as the prints set the hamzah (أحباؤه, p. 111);
 *  the seat's own vowel, which stands over the hamzah, is raised over the sign.
 *  Where it then comes within `clear` of other ink it is first drawn at `shrink` size, then moved by up to `nudge` units
 *  (never lifted over a maddah or a ḍammah), and last given room on the line: after its seat where the glyph it meets is
 *  a later letter's (the seats here join nothing on their left), after the letter before where that one joins nothing on
 *  its left. It keeps `seat` units from its seat's own ink. `signFaults` holds it within `near` units of the hamzah's
 *  centre (the farthest nudge, diagonally). */
export const HAMZAH_PLACE = { clear: 25, seat: 10, shrink: 0.85, nudge: 30, near: 45 } as const;
const SEAT_HAMZAH: Record<number, number> = { 0x0648: 0x0624, 0x0627: 0x0623, 0x0649: 0x0626, 0x064a: 0x0626 };
const LEFT_OUT = /^[\u064b-\u0652\u06e1\u06ec\u08f3\u06e7\u065c]$/u;
const hamzahCache = new WeakMap<object, Map<string, { g: number; cx: number; cy: number } | null>>();
/** The font's hamzah on letter `lt`'s seat in the word written with its full hamzah there: the seat glyph the font draws
 *  then, and the hamzah's ink centre from that glyph's origin; null where the letter is no seat (`HAMZAH_PLACE`). */
export function fullHamzah(shaper: Pick<Shaper, "shapeWord" | "glyphOf" | "inkBounds">, cps: readonly string[],
  letter: readonly number[], lt: number): { g: number; cx: number; cy: number } | null {
  const src: string[] = [];
  let at = -1;
  const b = letter.indexOf(lt), h = SEAT_HAMZAH[cps[b]?.codePointAt(0) ?? 0];
  if (!h) return null;
  cps.forEach((c, j) => {
    if (j === b) { at = src.length; src.push(String.fromCodePoint(h)); }
    else if (!(letter[j] === lt && LEFT_OUT.test(c))) src.push(c);
  });
  const key = src.join("") + "|" + at;
  let m = hamzahCache.get(shaper);
  if (!m) hamzahCache.set(shaper, (m = new Map()));
  if (m.has(key)) return m.get(key)!;
  const hz = shaper.glyphOf(0x0654);
  let x = 0, seat: { g: number; x: number; y: number } | undefined, mark: { g: number; x: number; y: number } | undefined;
  for (const g of shaper.shapeWord(src.join("")).glyphs) {
    if (g.cl === at) {
      if (g.g === hz) mark = { g: g.g, x: x + g.dx, y: g.dy };
      else if (!seat) seat = { g: g.g, x: x + g.dx, y: g.dy };
    }
    x += g.ax;
  }
  let out: { g: number; cx: number; cy: number } | null = null;
  if (seat && mark) {
    const [a0, b0, a1, b1] = shaper.inkBounds(mark.g);
    out = { g: seat.g, cx: mark.x + (a0 + a1) / 2 - seat.x, cy: mark.y + (b0 + b1) / 2 - seat.y };
  }
  m.set(key, out);
  return out;
}

/** Sets sign `o` of seat `b` (letter `lt`) on the hamzah's place (HAMZAH_PLACE); the room it makes is added to the
 *  word's advance through the returned width. */
export function placeOnHamzah(shaper: Shaper, ps: P[], cps: readonly string[], letter: readonly number[], o: P, b: P, lt: number): number {
  const hz = fullHamzah(shaper, cps, letter, lt);
  if (!hz) return 0;
  const ink = (q: P) => shaper.inkBounds(q.g);
  // the seat as drawn may be another glyph of the letter (another joining form): aligned on its ink's right edge
  const cx = hz.g === b.g ? b.x + hz.cx : b.x + ink(b)[2] - (shaper.inkBounds(hz.g)[2] - hz.cx), cy = b.y + hz.cy;
  const C = HAMZAH_PLACE.clear;
  const set = (sc: number, dx: number, dy: number) => {
    const [ox0, oy0, ox1, oy1] = ink(o);
    o.scale = sc;
    o.x = cx + dx - (ox0 + ox1) / 2 * sc;
    o.y = cy + dy - (oy0 + oy1) / 2 * sc;
  };
  const seatMeets = () => {   // (its own seat: not touched either)
    const [ox0, oy0, ox1, oy1] = ink(o), sc = o.scale ?? 1, S = HAMZAH_PLACE.seat;
    return inkMeets(shaper, b, o.x + ox0 * sc - S, o.x + ox1 * sc + S, o.y + oy0 * sc - S, o.y + oy1 * sc + S);
  };
  const others = () => {
    const [ox0, oy0, ox1, oy1] = ink(o), sc = o.scale ?? 1;
    return ps.find((q) => q !== o && q !== b && inkMeets(shaper, q, o.x + ox0 * sc - C, o.x + ox1 * sc + C, o.y + oy0 * sc - C, o.y + oy1 * sc + C));
  };
  const meets = () => (seatMeets() ? b : others());
  set(1, 0, 0);
  // the seat's own vowel stands over its hamzah (لِأُمِّهِ): raised clear of the sign in its place
  for (const q of ps) {
    if (q === o || q === b || q.letter !== lt || q.ax !== 0) continue;
    const [ox0, oy0, ox1, oy1] = ink(o), [, qy0] = ink(q);
    if (inkMeets(shaper, q, o.x + ox0 - C, o.x + ox1 + C, o.y + oy0 - C, o.y + oy1 + C)) q.y = o.y + oy1 + C + 1 - qy0;
  }
  if (!meets()) return 0;
  set(HAMZAH_PLACE.shrink, 0, 0);
  if (!meets()) return 0;
  const N = HAMZAH_PLACE.nudge, tries: [number, number][] = [];
  for (let dx = -N; dx <= N; dx += 5) for (let dy = -N; dy <= N; dy += 5) tries.push([dx, dy]);
  tries.sort((u, v) => Math.hypot(...u) - Math.hypot(...v));
  for (const [dx, dy] of tries) { set(HAMZAH_PLACE.shrink, dx, dy); if (!meets()) return 0; }
  // room on the line, from the nearest place clear of its seat
  set(HAMZAH_PLACE.shrink, 0, 0);
  for (const [dx, dy] of tries) { set(HAMZAH_PLACE.shrink, dx, dy); if (!seatMeets()) break; }
  let room = 0;
  for (let t = 0; t < 60; t++) {
    const hit = others();
    if (!hit) break;
    if (hit.letter > lt) { for (const q of ps) if (q.letter <= lt) q.x += 10; }
    else if (hit.letter < lt && !DUAL_JOINING.test(cps[letter.indexOf(hit.letter)])) { for (const q of ps) if (q.letter <= hit.letter) q.x += 10; }
    else break;
    room += 10;
  }
  return room;
}

/** The signs a stop form sets on a kept seat or a letter of its own, each with the side of its letter it belongs on
 *  (`signFaults`): the tas-hīl dot over an alif (`ALIF_DOT`), a wāw (`WAW_DOT`), a small alif (`SEAT`) or on a kashida
 *  (the standing dot), under a yāʾ (drawn as U+065C, `easedYa`) or an alif (U+065C, `DOT_BELOW`); the small wāw and yāʾ
 *  over their seat (`SMALL_ON_SEAT`); the small alif and the round zero over a kept wāw or yāʾ (or ى). */
export interface SignAt { kind: string; sign: number; base: number; side: "above" | "below" }
export function signsAt(cps: readonly string[], letter: readonly number[]): SignAt[] {
  const out: SignAt[] = [];
  const name: Record<string, string> = { "\u0627": "alif", "\u0648": "wāw", "\u064a": "yāʾ", "\u0649": "yāʾ", "\u0640": "kashida" };
  cps.forEach((c, j) => {
    const cp = c.codePointAt(0)!, base = letter.indexOf(letter[j]), b = cps[base], bn = name[b] ?? "other";
    if (j === base) return;
    const hasDagger = cps.some((m, k) => letter[k] === letter[j] && m.codePointAt(0) === DAGGER);
    if (cp === DOT_SIGN) {
      if (bn === "yāʾ") out.push({ kind: "tas-hīl dot / yāʾ", sign: j, base, side: "below" });
      else if (bn === "alif") out.push({ kind: `tas-hīl dot / alif${hasDagger ? " + small alif" : ""}`, sign: j, base, side: "above" });
      else if (bn === "wāw" || bn === "kashida") out.push({ kind: `tas-hīl dot / ${bn}`, sign: j, base, side: "above" });
      else if (hasDagger) out.push({ kind: "tas-hīl dot / small alif", sign: j, base, side: "above" });
    } else if (cp === IMALA && bn === "alif") out.push({ kind: "dot below / alif", sign: j, base, side: "below" });
    else if (isImala(c)) out.push({ kind: `imālah sign / ${bn === "kashida" ? "kashida" : `letter${hasDagger ? " + small alif" : ""}`}`, sign: j, base, side: "below" });
    else if ((cp === HIGH_WAW || cp === HIGH_YA) && (bn === "alif" || bn === "wāw" || bn === "yāʾ") && !hasDagger)
      out.push({ kind: `small ${cp === HIGH_WAW ? "wāw" : "yāʾ"} / ${bn}`, sign: j, base, side: "above" });
    else if (cp === DAGGER && (bn === "wāw" || bn === "yāʾ" || bn === "kashida")) out.push({ kind: `small alif / ${bn}`, sign: j, base, side: "above" });
    else if (cp === 0x0652 && (bn === "wāw" || bn === "yāʾ")) out.push({ kind: `round zero / ${bn}`, sign: j, base, side: "above" });
  });
  return out;
}
