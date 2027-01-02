/**
 * Layer 1: shaping. Wraps harfbuzzjs (HarfBuzz compiled to WASM) and knows nothing about pages, rules or the DOM.
 *
 * - `Shaper.load(bytes, config)` loads the WASM module (first call only) and the font once.
 * - `shapeWord(text, features?)` → `{glyphs: [{g, cl, ax, dx, dy}], advance}`, `cl` a code-point index into
 *   `text` (HarfBuzz cluster level MONOTONE_CHARACTERS over a buffer filled with code points, as
 *   render/shapes.py shapes). Cached per (text, features).
 * - `features`: OpenType features, each optionally limited to a code-point range [start, end) of `text`
 *   (HarfBuzz feature start/end), for the justification pass (cv01–cv18).
 * - `glyphPath(g)`: SVG path data in font units, y up; `glyphCommands(g)`: the same as a command list (for a
 *   painter without an SVG path parser); `inkBounds(g)`: the outline's exact bounds; all cached per glyph id.
 *
 * The font's encoding quirks (code points the text uses that the font maps elsewhere) live in a `FontConfig`, not
 * in the page data.
 */
import type { Piece } from "./layout/types.ts";
import { PAUSE_SHAPES, PAUSE_SIGN_NAMES, type PauseSignName } from "./pause_shapes.ts";

/** Per-font configuration: the font's file name, its expected sha256 (optional) and its code-point remapping. */
export interface FontConfig {
  file: string;
  sha256?: string;
  /** Code point → code point applied before shaping. One to one, so cluster indices still index the original text. */
  map: Readonly<Record<number, number>>;
  /** Signs of the text the font has no glyph for: each is shaped as a sign the font has and drawn in its place. */
  standIn?: Readonly<Record<number, StandIn>>;
}

/** A sign the font lacks: placed by the font as `as` is, and drawn, centred where that glyph's ink is, as the font's own
 *  letters `draw`, `height` units high ("dot": a round dot of that height). Where it would meet another mark of its letter
 *  it moves clear of it, away from the letter; one that stands on the line takes its own width (`SIDE` units each side). */
export interface StandIn {
  as: number;
  draw: "dot" | string;
  height: number;
}

/**
 * DigitalKhatt's New Madina font. The spine keeps KFGQPC v2.0's code points for the open (mutatābiʿ) tanwīn, which
 * this font doesn't map; it has Unicode's open tanwīn (U+08F0–08F2) instead (engine/src/layout.rs `FONT_MAP`, which also
 * lists the other code points mapped here).
 */
export const MADINA: FontConfig = {
  file: "hb-madina.otf",
  sha256: "c99d91d61a17d0a6ecc2f9e7eb565e0977b15ec18b9f4c284c7922c129f4dcbb",
  // + KFGQPC's imālah sign → the font's (U+06EA → U+065C); KFGQPC's sajdah-overline mark, which the font lacks,
  // → U+034F, drawn as nothing; KFGQPC's round zero (a letter never read) → the font's (U+0652 → U+06DF: the font draws
  // U+0652 as a sukūn) (engine/src/layout.rs `FONT_MAP`)
  map: { 0x0652: 0x06df, 0x0656: 0x08f2, 0x0657: 0x08f0, 0x065e: 0x08f1, 0x06e4: 0x034f, 0x06ea: 0x065c },
};

/**
 * DigitalKhatt's IndoPak font, for the text src/indopak.ts writes. It has the signs of the Indo-Pak muṣḥafs alone; the signs
 * of the other readings (imālah, tas-hīl, the small letters of a changed hamzah), the small sīn below a ṣād (Ḥafṣ, 52:37;
 * its own sīn above, set where it sets a kasrah) and the sign قلى are drawn from its own letters.
 */
export const INDOPAK: FontConfig = {
  file: "indopak.otf",
  sha256: "9776e1e17201cb416ad1fb8877c56c424fc54e30962aae2dcc251c849e297752",
  map: { 0x06e1: 0x0652, 0x06e4: 0x034f, 0x06ea: 0x065c },
  standIn: {
    0x065c: { as: 0x0650, draw: "dot", height: 150 },
    0x06e3: { as: 0x0650, draw: "\u06dc", height: 240 },
    0x06ec: { as: 0x0652, draw: "dot", height: 150 },
    0x06e5: { as: 0x06e6, draw: "و", height: 300 },
    0x08f3: { as: 0x0652, draw: "و", height: 300 },
    0x06e7: { as: 0x0652, draw: "\u06e6", height: 220 },
    0x06d7: { as: 0x06d6, draw: "قلى", height: 420 },
  },
};
/** Units between a stand-in and a mark it moved clear of, and beside one that stands on the line. */
const CLEAR = 24, SIDE = 30;
/** The glyph ids of a font's stand-ins: past `SIGN_GLYPH`'s, the code point added. */
const STAND_IN = 0x20000;

/**
 * The tas-hīl dot of an eased hamzah on a yāʾ seat (أئنكم, أئمة, إسرائيل) goes under the seat, and the seat loses its two dots, as
 * KFGQPC (Ibn Kathīr, Abū ʿAmr) and the printed muṣḥafs draw it. The font sets U+06EC on the baseline after the yāʾ, over
 * the next letter; its U+065C is the same dot, low. Drawing only: `text` keeps ي and U+06EC. One code point to one, so
 * clusters and code-point indices still index `text` (render/shapes.py `font_text`, the same rule).
 */
const EASED_YA = /[\u064A\u0649][\u064B-\u065F\u0670\u06D6-\u06ED]*\u06EC/g;
export function easedYa(text: string): string {
  return text.includes("\u06EC")
    ? text.replace(EASED_YA, (s) => "\u0649" + s.slice(1).replace("\u06EC", "\u065C"))
    : text;
}

/** The lām-alif whose alif is a hamzah and its own alif is written أٓ in the texts (لِأٓدَمَ, ٱلۡأٓخِرَةِ: KFGQPC's spelling, whose font
 *  draws it so). The prints set the hamzah with its fatḥah between the lām and the alif, and no maddah (muṣḥaf p. 320, 20:116). This
 *  font draws the two code points as they stand, a maddah over a hamzah on the alif, so the word is shaped as the font's own texts
 *  spell the form: a hamzah and a fatḥah on a tatweel, then the alif. A second maddah is the sign of a length (src/madd.ts) and
 *  stands on that alif. Not the IndoPak script, which has a spelling of its own. `on: false`: shaped as it is typed (the broken
 *  input of `web/test/lam_hamzah_alif.test.ts`). */
export const LAM_HAMZAH_ALIF = { on: true };
const LAM_HAMZAH = /(\u0644\p{Mn}*)\u0623\u0653/gu;
/** `text` as it is shaped, and the code point of `text` each of its own stands for; null where it is shaped as it is. */
export function lamHamzahAlif(text: string): { text: string; at: number[] } | null {
  if (!LAM_HAMZAH_ALIF.on || !text.includes("\u0623\u0653")) return null;
  const at: number[] = [];
  let out = "", from = 0, n = 0;
  const take = (t: string) => { for (const c of t) { out += c; at.push(n++); } };
  for (const m of text.matchAll(LAM_HAMZAH)) {
    take(text.slice(from, m.index) + m[1]);
    out += "\u0640\u0654\u034F\u064E\u0627";   // (the CGJ: unsorted, or the two marks would share a cluster)
    at.push(n, n, n, n + 1, n);   // (the fatḥah is the maddah's code point, the rest the hamzah's)
    n += 2;
    from = m.index + m[0].length;
  }
  if (!from) return null;
  take(text.slice(from));
  return { text: out, at };
}

/** Feature ranges over `text` → over a text it is shaped as (`at`: an index of that → the index in `text`). */
export function remapFeatures(fs: readonly FeatureRange[], at: readonly number[]): FeatureRange[] {
  return fs.map((f) => {
    if (f.start === undefined && f.end === undefined) return f;
    const s = f.start ?? 0, e = f.end ?? Infinity;
    let a = at.length, b = 0;
    at.forEach((t, i) => { if (t >= s && t < e) { a = Math.min(a, i); b = Math.max(b, i + 1); } });
    return { ...f, start: a, end: Math.max(a, b) };
  });
}

/** `on: false`: the joint under a dagger alif is the font's own, a short join (the
 *  broken input of `web/test/kashida_alif.test.ts`). */
export const KASHIDA_ALIF = { on: true };

/** A hamzah on a tatweel stands above the join: the font sets its foot at `usual`, 117 or more in every word but one. After the
 *  long kāf of وَمِيكَٰٓـِٔيلَ (2:98:8) it hangs the hamzah and its kasrah lower, the hamzah on the join: a foot under `low` is raised
 *  to `usual`, the marks of its tatweel with it. `on: false`: this, `hamzahJoinAt` and `hamzahBesideAt` are left out (the broken
 *  input of `web/test/hamzah_join.test.ts`). */
export const HAMZAH_JOIN = { on: true, low: 110, usual: 144 };
/** Indices of the tatweels in `cps` with a sukūn and then a hamzah (U+0640 U+06E1 U+0654: يَسۡتَـۡٔذِنُكَ 9:44). The font raises a
 *  hamzah above the join only where it follows the tatweel directly or after a vowel: here it leaves it on the line, touching the
 *  join, where the prints set it clear above (Ḥamzah's print and ʿĀṣim's, muṣḥaf p. 200, 9:83). So the word is shaped with the
 *  hamzah before the sukūn, and each glyph given back its own mark's index (render/shapes.py `hamzah_join`, the same rule). */
export function hamzahJoinAt(cps: readonly number[]): number[] {
  const at: number[] = [];
  for (let i = 0; i + 2 < cps.length; i++) if (cps[i] === 0x0640 && cps[i + 1] === 0x06e1 && cps[i + 2] === 0x0654) at.push(i);
  return at;
}

/** The dagger alif in `cps` with no maddah on it and a tatweel with a hamzah after it (يَٰـَٔادَمُ 2:33:2 read with qaṣr), or -1. The
 *  font piles the hamzah on that alif; with a maddah there it sets it beside the alif, over the join, as the prints do without one
 *  too (Ibn Kathīr's, muṣḥaf p. 6). So the word is shaped with the maddah, whose glyph is then left out (`withoutMaddah`;
 *  render/shapes.py `hamzah_beside`, the same rule). */
export function hamzahBesideAt(cps: readonly number[]): number {
  return cps.findIndex((c, i) => c === DAGGER && cps[i + 1] === 0x0640 && markRun(cps, i).every((j) => cps[j] !== 0x0653)
    && cps[i + 2] !== undefined && markRun(cps, i + 2).some((j) => j > i + 1 && cps[j] === 0x0654));
}

/** `on: false`: a dagger alif falls on the shaddah of a letter with the imālah's dot (the broken input of
 *  `web/test/indopak.test.ts`). */
export const STACK = { on: true };
/** `on: false`: a sign the font lacks is drawn as the one it is shaped as where HarfBuzz joined its cluster to another mark's (a broken
 *  input of `web/test/indopak.test.ts`). */
export const MERGED = { on: true };
const SHADDA = 0x0651, KASRA = 0x0650, DAGGER = 0x0670, CGJ = 0x034f;
/** The marks on the letter that the mark at `i` is on, by index. */
function markRun(cps: readonly number[], i: number): number[] {
  const mark = (j: number) => j >= 0 && j < cps.length && /^\p{Mn}$/u.test(String.fromCodePoint(cps[j]));
  let a = i, b = i;
  while (mark(a - 1)) a--;
  while (mark(b + 1)) b++;
  return Array.from({ length: b - a + 1 }, (_, k) => a + k);
}

/** Indices of the tatweels (U+0640) in `cps` directly followed by a dagger alif (U+0670). A tatweel that carries a
 *  hamzah or a vowel of its own before the dagger alif (ٱلۡـَٰٔنَ, U+0640 U+064E U+0654 U+0670) is another letter's seat,
 *  and not one of these. */
export function kashidaAlifAt(cps: readonly number[]): number[] {
  const at: number[] = [];
  for (let i = 0; i + 1 < cps.length; i++) if (cps[i] === 0x0640 && cps[i + 1] === 0x0670) at.push(i);
  return at;
}

/**
 * Signs the font has no glyph for, drawn as outlines of our own (ruled 2026-12-17, decisions.md): glyph ids past any
 * font's (OpenType ids stop at 65535), answered by `Shaper.glyphCommands` and so by `glyphPath` and `inkBounds`, which
 * every painter and every measure of ink uses. Each replaces one of the font's round dots and is centred where that dot's
 * ink is centred, so a piece keeps the dot's origin when its glyph is swapped (`layout/word.ts` `pieces`, `SIGN_FORMS`):
 * - `diamond`: the eased hamzah (tas-hīl) where the font draws U+06EC; `diamondLow`: where it draws U+065C (under a yāʾ
 *   seat, `easedYa`, and under an alif). A full square on its corner, `R` units from centre to corner.
 * - `diamondOpen`: ishmām and ikhtilās, over their letter (`layout/signs.ts` `MIXED`): the same with a hole `hole` units from centre
 *   to corner.
 * - `ring`: taqlīl (imālah ṣughrā), in place of U+065C: a circle of radius `ring` × the dot's, with a hole `ringHole` ×
 *   that radius. Imālah kubrā keeps the font's full dot.
 * - `square`, `squareFull`: the rāʾ with tarqīq and the lām with taghlīẓ (decisions.md, "Squares for the lām and the rāʾ"):
 *   a square on its side, `side` units, the first with a hole `sideHole` units wide, the second full. They replace no dot:
 *   `layout/over.ts` sets them under their letter (`SOUND_SIGN`).
 * - `sajdahThanks`: the sajdah sign of a sajdah of thanks (src/sajdahs.ts), empty where the font's U+06E9 is full (`openSajdah`).
 */
export const SIGN_GLYPH = { diamond: 0x10001, diamondLow: 0x10002, ring: 0x10003, square: 0x10004, squareFull: 0x10005, diamondOpen: 0x10006, sajdahThanks: 0x10007 } as const;
export const SIGN_SHAPE = { R: 108, hole: 52, ring: 1, ringHole: 0.56, side: 150, sideHole: 86 };
const SIGN_BASE: Record<number, number> = { [SIGN_GLYPH.diamond]: 0x06ec, [SIGN_GLYPH.diamondLow]: 0x065c, [SIGN_GLYPH.ring]: 0x065c,
  [SIGN_GLYPH.square]: 0x065c, [SIGN_GLYPH.squareFull]: 0x065c, [SIGN_GLYPH.diamondOpen]: 0x06ec, [SIGN_GLYPH.sajdahThanks]: 0x06e9 };
export const isSignGlyph = (g: number) => g in SIGN_BASE;
/** The font's glyph a sign of `SIGN_GLYPH` stands in for (its code point's), else `g` itself. */
export const fontGlyph = (shaper: Pick<Shaper, "glyphOf">, g: number): number => (g in SIGN_BASE ? shaper.glyphOf(SIGN_BASE[g])! : g);

/**
 * The Indo-Pak muṣḥafs' pause signs (src/pause_shapes.ts), several together drawn as one glyph of our own, the same in every
 * font: a `column` (between two words: the first sign lowest, each over the one before) or a `row` (over an āyah's circle: the
 * first at the right), at the font's own size, `columnGap` or `rowGap` units between two. The id holds the signs, four bits
 * each, so it needs no table. The ink's left foot is at the glyph's origin.
 */
export const PAUSE_GROUP = { columnGap: 30, rowGap: 50, most: 4 } as const;
const COLUMN = 0x40000, ROW = 0x50000;
const SIGN_LIST = Object.keys(PAUSE_SIGN_NAMES) as PauseSignName[];
const SIGN_AT = new Map(SIGN_LIST.map((n, i) => [String.fromCodePoint(PAUSE_SIGN_NAMES[n]), i + 1]));
export function pauseGroupGlyph(signs: string, how: "column" | "row"): number {
  const cs = Array.from(signs), at = cs.map((c) => SIGN_AT.get(c) ?? 0);
  if (!cs.length || cs.length > PAUSE_GROUP.most || at.includes(0)) throw new Error(`not Indo-Pak pause signs: ${JSON.stringify(signs)}`);
  return (how === "row" ? ROW : COLUMN) + at.reduce((a, n, k) => a + (n << (4 * k)), 0);
}
function pauseGroupOutline(g: number): PathCommand[] {
  const row = g >= ROW, { columnGap, rowGap } = PAUSE_GROUP;
  const signs: PathCommand[][] = [];
  for (let code = g & 0xffff; code; code >>= 4) signs.push(parsePath(PAUSE_SHAPES[SIGN_LIST[(code & 15) - 1]]));
  const boxes = signs.map(outlineBounds), wide = Math.max(...boxes.map(([a, , c]) => c - a));
  const total = boxes.reduce((n, [a, , c]) => n + c - a, 0) + rowGap * (signs.length - 1);
  let x = total, y = 0;   // a row's right end so far, a column's foot
  return signs.flatMap((cmds, k) => {
    const [x0, y0, x1, y1] = boxes[k], w = x1 - x0;
    const left = row ? x - w : (wide - w) / 2, foot = y;
    if (row) x -= w + rowGap; else y += y1 - y0 + columnGap;
    return cmds.map((c) => ({ type: c.type, values: c.values.map((v, i) => (i % 2 ? foot + v - y0 : left + v - x0)) }));
  });
}
/** Path data as `scripts/pause_shapes.ts` and `scripts/margin_words.ts` write it (absolute commands, numbers apart by one
 *  space). */
export function parsePath(d: string): PathCommand[] {
  return Array.from(d.matchAll(/([A-Z])([^A-Z]*)/g), ([, type, nums]) => ({ type, values: nums ? nums.split(" ").map(Number) : [] }));
}

/** A circle of radius R about (cx, cy), four cubic quarters; `cw`: the other way round, for a hole. */
function circle(cx: number, cy: number, R: number, cw: boolean): PathCommand[] {
  const k = 0.5522847498 * R, s = cw ? -1 : 1;
  return [{ type: "M", values: [cx + R, cy] },
    { type: "C", values: [cx + R, cy + s * k, cx + k, cy + s * R, cx, cy + s * R] },
    { type: "C", values: [cx - k, cy + s * R, cx - R, cy + s * k, cx - R, cy] },
    { type: "C", values: [cx - R, cy - s * k, cx - k, cy - s * R, cx, cy - s * R] },
    { type: "C", values: [cx + k, cy - s * R, cx + R, cy - s * k, cx + R, cy] }, { type: "Z", values: [] }];
}

/** The outline of a sign of `SIGN_GLYPH`, centred on (cx, cy), the base dot's radius `r` (font units, y up). The hole
 *  runs the other way round, so it is empty under the nonzero rule (SVG and canvas default) and the even-odd one. */
export function signOutline(g: number, cx: number, cy: number, r: number): PathCommand[] {
  const M = (x: number, y: number) => ({ type: "M", values: [x, y] }), L = (x: number, y: number) => ({ type: "L", values: [x, y] });
  const Z = { type: "Z", values: [] as number[] };
  if (g === SIGN_GLYPH.ring) {
    const R = r * SIGN_SHAPE.ring;
    return [...circle(cx, cy, R, false), ...circle(cx, cy, R * SIGN_SHAPE.ringHole, true)];
  }
  if (g === SIGN_GLYPH.square || g === SIGN_GLYPH.squareFull) {
    const box = (R: number, cw: boolean): PathCommand[] => cw
      ? [M(cx - R, cy - R), L(cx - R, cy + R), L(cx + R, cy + R), L(cx + R, cy - R), Z]
      : [M(cx - R, cy - R), L(cx + R, cy - R), L(cx + R, cy + R), L(cx - R, cy + R), Z];
    return [...box(SIGN_SHAPE.side / 2, false), ...(g === SIGN_GLYPH.square ? box(SIGN_SHAPE.sideHole / 2, true) : [])];
  }
  const d = (R: number, cw: boolean): PathCommand[] => cw
    ? [M(cx, cy + R), L(cx + R, cy), L(cx, cy - R), L(cx - R, cy), Z]
    : [M(cx, cy + R), L(cx - R, cy), L(cx, cy - R), L(cx + R, cy), Z];
  return [...d(SIGN_SHAPE.R, false), ...(g === SIGN_GLYPH.diamondOpen ? d(SIGN_SHAPE.hole, true) : [])];
}

/** The font's sajdah sign (an outer frame, its inside, and a full shape in the middle) as one frame with that shape for its hole:
 *  the same size at the same place. The hole runs the other way round, as `signOutline`'s. */
export function openSajdah(font: readonly PathCommand[]): PathCommand[] {
  const parts: PathCommand[][] = [];
  for (const c of font) if (c.type === "M") parts.push([c]); else parts.at(-1)?.push(c);
  if (parts.length !== 3) throw new Error(`the font's sajdah sign has ${parts.length} outlines, not 3`);
  return [...parts[0], ...reversed(parts[2])];
}
/** One closed outline, the other way round. */
function reversed(part: readonly PathCommand[]): PathCommand[] {
  const segs = part.filter((c) => c.type !== "Z"), end = (c: PathCommand) => c.values.slice(-2);
  const out: PathCommand[] = [{ type: "M", values: end(segs.at(-1)!) }];
  for (let i = segs.length - 1; i > 0; i--) {
    const v = segs[i].values, back: number[] = [];
    for (let k = v.length - 4; k >= 0; k -= 2) back.push(v[k], v[k + 1]);   // its control points, last first
    out.push({ type: segs[i].type, values: [...back, ...end(segs[i - 1])] });
  }
  return [...out, { type: "Z", values: [] }];
}

/** One shaped glyph, as in render/shapes.py's file: glyph id, cluster (code-point index), advance and offsets in font units. */
export interface Glyph {
  g: number;
  cl: number;
  ax: number;
  dx: number;
  dy: number;
}

export interface Shaped {
  glyphs: readonly Glyph[];
  advance: number;
}

/** An OpenType feature, on the whole text or on code points [start, end) of it. */
export interface FeatureRange {
  tag: string;
  value: number;
  start?: number;
  end?: number;
}

export type Bounds = readonly [x0: number, y0: number, x1: number, y1: number];
export type PathCommand = { type: string; values: number[] };

/** What a painter needs from the font: nothing else. */
export interface GlyphSource {
  upem: number;
  glyphPath(g: number): string;
  glyphCommands(g: number): readonly PathCommand[];
}

type HB = typeof import("harfbuzzjs");
let hbModule: Promise<HB> | null = null;

/** The harfbuzzjs module (its WASM instantiated on first import). */
export function harfbuzz(): Promise<HB> {
  hbModule ??= import("harfbuzzjs");
  return hbModule;
}

export class Shaper implements GlyphSource {
  readonly config: FontConfig;
  readonly upem: number;
  readonly hbVersion: string;
  /** The words `pieces` (layout/word.ts) has placed, kept where this is set: for a run over every page, whose words repeat.
   *  Not for a run that changes a constant of the drawing between pages. */
  placed?: Map<string, { pieces: Piece[]; advance: number }>;
  /** The most words kept, shaped or placed: over it all are let go and shaped again as they are asked for. A line's stretching is
   *  in a word's key, so page after page there are always new ones (70,000 in 1,700 pages, about 2.5 KB each). */
  keep = 25_000;
  /** How many words are kept now. */
  get kept(): number { return this.shapes.size; }
  private hb: HB;
  private font: InstanceType<HB["Font"]>;
  /** The one buffer words are shaped in, emptied for each: one of its own for every word stays in HarfBuzz's memory until the
   *  browser gathers it, and that memory never shrinks. */
  private buffer?: InstanceType<HB["Buffer"]>;
  private shapes = new Map<string, Shaped>();
  private paths = new Map<number, string>();
  private commands = new Map<number, readonly PathCommand[]>();
  private bounds = new Map<number, Bounds>();
  /** The font's glyph of a hamzah on a tatweel, as it is after a letter; -1: it has none. */
  private joinHamzah?: number;
  private constructor(hb: HB, bytes: Uint8Array, config: FontConfig) {
    this.hb = hb;
    this.config = config;
    const face = new hb.Face(new hb.Blob(bytes));
    this.font = new hb.Font(face);
    this.upem = face.upem;
    this.hbVersion = hb.versionString();
  }

  static async load(bytes: Uint8Array | ArrayBuffer, config: FontConfig = MADINA): Promise<Shaper> {
    const hb = await harfbuzz();
    return new Shaper(hb, bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes), config);
  }

  /** The font's glyph for a code point (after the config's map), or undefined. */
  glyphOf(cp: number): number | undefined {
    const c = this.config.map[cp] ?? cp;
    return this.config.standIn?.[c] ? STAND_IN + c : this.font.nominalGlyph(c);
  }

  advanceOf(g: number): number {
    return this.font.glyphHAdvance(g);
  }

  /** The word shaped as render/shapes.py does: the config's map applied, code points in, character-level clusters. A tatweel
   *  directly under a dagger alif is drawn as a stretched joint (`kashidaAlifAt`, `withKashidaAlif`), and a hamzah with a
   *  sukūn on a tatweel stands above the join (`hamzahJoinAt`). */
  shapeWord(text: string, features?: readonly FeatureRange[]): Shaped {
    const key = (LAM_HAMZAH_ALIF.on ? "" : "\u0005") + (KASHIDA_ALIF.on ? "" : "\u0001") + (STACK.on ? "" : "\u0002") + (MERGED.on ? "" : "\u0003") + (HAMZAH_JOIN.on ? "" : "\u0004") + (features?.length ? text + "\u0000" + JSON.stringify(features) : text);
    let s = this.shapes.get(key);
    if (s) return s;
    const lam = this.config.standIn ? null : lamHamzahAlif(text);
    if (lam && features) features = remapFeatures(features, lam.at);
    const cps = Array.from(easedYa(lam?.text ?? text), (c) => {
      const cp = c.codePointAt(0)!;
      return this.config.map[cp] ?? cp;
    });
    const joins = HAMZAH_JOIN.on ? hamzahJoinAt(cps) : [];
    for (const i of joins) [cps[i + 1], cps[i + 2]] = [cps[i + 2], cps[i + 1]];
    const own = this.config.standIn;
    const asked = own ? cps.map((c) => own[c]?.as ?? c) : cps;
    const beside = HAMZAH_JOIN.on && !own ? hamzahBesideAt(cps) : -1;
    let glyphs = (beside >= 0 && this.withoutMaddah(cps, beside, features)) || this.shapeCps(asked, features);
    if (own && STACK.on) glyphs = this.stacked(glyphs, cps, asked, features);
    // the font's mark gives its place to the sign it stands in for
    if (own) glyphs = this.standIns(glyphs, cps);
    const at = KASHIDA_ALIF.on && !own ? kashidaAlifAt(cps) : [];
    if (at.length) glyphs = this.withKashidaAlif(cps, at, glyphs, features);
    if (joins.length) glyphs = glyphs.map((g) => (joins.includes(g.cl - 2) ? { ...g, cl: g.cl - 1 } : joins.includes(g.cl - 1) ? { ...g, cl: g.cl + 1 } : g));
    if (HAMZAH_JOIN.on && !own) glyphs = this.hamzahsUp(glyphs, cps);
    if (lam) glyphs = glyphs.map((g) => ({ ...g, cl: lam.at[g.cl] }));
    s = { glyphs, advance: glyphs.reduce((a, g) => a + g.ax, 0) };
    if (this.shapes.size >= this.keep) { this.shapes.clear(); this.placed?.clear(); }
    this.shapes.set(key, s);
    return s;
  }

  /** The word as the font sets it with a maddah on the mark at `i`, that sign left out (`hamzahBesideAt`); null where the font has
   *  joined it to another's. */
  private withoutMaddah(cps: readonly number[], i: number, features?: readonly FeatureRange[]): Glyph[] | null {
    const later = (at: number | undefined) => (at !== undefined && at > i ? at + 1 : at);
    const all = this.shapeCps([...cps.slice(0, i + 1), 0x0653, ...cps.slice(i + 1)], features?.map((f) => ({ ...f, start: later(f.start), end: later(f.end) })));
    const rest = all.filter((g) => g.cl !== i + 1);
    return all.length === rest.length + 1 ? rest.map((g) => (g.cl > i ? { ...g, cl: g.cl - 1 } : g)) : null;
  }

  /** The hamzahs the font hangs too low on their tatweel, raised (`HAMZAH_JOIN`). */
  private hamzahsUp(glyphs: Glyph[], cps: readonly number[]): Glyph[] {
    const hamzah = (this.joinHamzah ??= this.shapeCps([0x0628, 0x064e, 0x0640, 0x0654]).find((g) => g.ax === 0 && g.cl === 2)?.g ?? -1);
    for (const h of glyphs) if (h.g === hamzah && cps[h.cl] === 0x0640 && h.dy < HAMZAH_JOIN.low) {
      const up = HAMZAH_JOIN.usual - h.dy, marks = [h.cl, ...markRun(cps, h.cl + 1)];
      glyphs = glyphs.map((g) => (g.ax === 0 && marks.includes(g.cl) ? { ...g, dy: g.dy + up } : g));
    }
    return glyphs;
  }

  /** Code points in, glyphs out, no text preparation. */
  private shapeCps(cps: readonly number[], features?: readonly FeatureRange[]): Glyph[] {
    const hb = this.hb;
    const buf = (this.buffer ??= new hb.Buffer());
    buf.reset();
    buf.addCodePoints(cps as number[]);
    buf.guessSegmentProperties();
    buf.setClusterLevel(hb.ClusterLevel.MONOTONE_CHARACTERS);
    const feats = features?.map((f) => new hb.Feature(f.tag, f.value, f.start ?? 0, f.end ?? 0xffffffff));
    hb.shape(this.font, buf, feats);
    return buf.getGlyphInfosAndPositions().map((i) => ({
      g: i.codepoint,
      cl: i.cluster,
      ax: i.xAdvance ?? 0,
      dx: i.xOffset ?? 0,
      dy: i.yOffset ?? 0,
    }));
  }

  /**
   * A tatweel directly under a dagger alif (U+0640 U+0670: Hishām's إِبۡرَٰهَـٰمَ, Warsh's يَسۡتَـٰخِرُونَ) is a stretched joint
   * in the prints. The font does not draw one: its ccmp ligates the pair into the dagger alif alone, and the letter
   * before is shaped plain. It does stretch the joint (the letter before takes its long form, 123 units wider, its marks
   * carried with it) when the tatweel is followed by the small yāʾ (U+06E7: Ḥafṣ's إِبۡرَٰهِـۧمَ). So the word is shaped
   * with U+06E7 in the dagger alif's place (one code point to one: clusters and indices are unchanged) and the dagger
   * alif's glyph, as the font sets it in the plain shaping, put on the small yāʾ's place, moved by what its base moved
   * (the base's advance, offset and rise): over the letter's body, where the font sets it. Where the font gives no such
   * pair of shapings (no ligated dagger alif, no small yāʾ, a base no wider) the plain shaping stays.
   */
  private withKashidaAlif(cps: readonly number[], at: readonly number[], plain: Glyph[], features?: readonly FeatureRange[]): Glyph[] {
    const yaG = this.glyphOf(0x06e7);
    const alt = cps.slice();
    for (const i of at) alt[i + 1] = 0x06e7;
    const kash = this.shapeCps(alt, features);
    if (kash.length !== plain.length) return plain;
    const base = (gs: Glyph[], k: number) => gs.slice(k + 1).find((g) => g.ax > 0);
    const out = kash.slice();
    for (const i of at) {
      const k = plain.findIndex((g) => g.cl === i && g.ax === 0);
      if (k < 0 || kash[k].cl !== i || kash[k].g !== yaG) return plain;
      const b0 = base(plain, k), b1 = base(kash, k);
      if (!b0 || !b1 || b1.ax <= b0.ax) return plain;
      out[k] = { ...plain[k], dx: plain[k].dx + (b1.ax - b0.ax) + (b1.dx - b0.dx), dy: plain[k].dy + (b1.dy - b0.dy) };
    }
    return out;
  }

  glyphCommands(g: number): readonly PathCommand[] {
    let c = this.commands.get(g);
    if (!c && isSignGlyph(g)) {   // a sign of our own (SIGN_GLYPH), on its base dot's ink centre
      const [x0, y0, x1, y1] = this.inkBounds(this.glyphOf(SIGN_BASE[g])!);
      c = g === SIGN_GLYPH.sajdahThanks ? openSajdah(this.glyphCommands(this.glyphOf(SIGN_BASE[g])!)) : signOutline(g, (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2);
      this.commands.set(g, c);
    }
    if (!c && g >= COLUMN) {
      c = pauseGroupOutline(g);
      this.commands.set(g, c);
    }
    if (!c && g >= STAND_IN) {
      c = this.standInOutline(this.config.standIn![g - STAND_IN]);
      this.commands.set(g, c);
    }
    if (!c) {
      c = this.font.glyphToJson(g) as PathCommand[];
      this.commands.set(g, c);
    }
    return c;
  }

  /** The signs over a letter that has a sign drawn in below it, where the font sets them without that sign. It sets a dagger alif on
   *  the shaddah only where the two follow each other; the kasrah that the imālah's dot is shaped as comes between them (تَزَكّٰٜى), and
   *  the dagger alif would fall on the shaddah. The dot itself stays where the font sets the kasrah. */
  private stacked(glyphs: Glyph[], cps: readonly number[], asked: readonly number[], features?: readonly FeatureRange[]): Glyph[] {
    const low = cps.map((c) => this.config.standIn![c]?.as === KASRA);
    if (!cps.some((c, i) => c === DAGGER && markRun(cps, i).some((j) => low[j]) && markRun(cps, i).some((j) => cps[j] === SHADDA))) return glyphs;
    const bare = this.shapeCps(asked.map((c, i) => (low[i] ? CGJ : c)), features);
    // (U+034F in the dot's place, one code point for one: the same glyphs in the same order, but for that one)
    if (bare.length !== glyphs.length) return glyphs;
    return glyphs.map((g, k) => (g.ax === 0 && !low[g.cl] && bare[k].g === g.g && bare[k].cl === g.cl ? bare[k] : g));
  }

  /** The stand-ins' glyphs in the places the font gave the glyphs they stand in for (`StandIn`). A maddah goes clear of its
   *  letter's dots: the font does not expect one over a nūn (تَتَّبِعَنٖٓ, with the yāʾ that is read and not written). */
  private standIns(glyphs: readonly Glyph[], cps: readonly number[]): Glyph[] {
    const own = this.config.standIn!;
    // two marks of a letter that HarfBuzz sorts (a small alif and the tas-hīl dot shaped as a sukūn, أَرٰ۬يْتَ) are one cluster, the
    // earlier one's: the sign's glyph gets its own back
    glyphs = glyphs.map((g) => {
      if (!MERGED.on || g.ax > 0 || own[cps[g.cl]]) return g;
      const of = markRun(cps, g.cl).filter((i) => own[cps[i]] && g.g === this.font.nominalGlyph(own[cps[i]].as));
      return of.length === 1 && !markRun(cps, g.cl).some((i) => cps[i] === own[cps[of[0]]].as) && !glyphs.some((o) => o.cl === of[0]) ? { ...g, cl: of[0] } : g;
    });
    const out = glyphs.map((g) => (own[cps[g.cl]] && g.g === this.font.nominalGlyph(own[cps[g.cl]].as) ? { ...g, g: STAND_IN + cps[g.cl] } : { ...g }));
    const maddah = this.font.nominalGlyph(0x0653), dots = (g: Glyph) => !/^\p{Mn}$/u.test(String.fromCodePoint(cps[g.cl]));
    out.forEach((s, k) => {
      if (s.g < STAND_IN && s.g !== maddah) return;
      const [x0, y0, x1, y1] = this.inkBounds(s.g);
      if (s.ax > 0) {   // on the line: its width, its marks (before it in the list) moved to its middle
        const less = s.ax - (x1 - x0 + 2 * SIDE);
        s.ax -= less;
        s.dx = SIDE - x0;
        for (let j = k - 1; j >= 0 && out[j].ax === 0; j--) out[j].dx -= less / 2;
        return;
      }
      // the marks of its letter: those beside it in the list with no advance
      const marks: Glyph[] = [];
      for (const d of [-1, 1]) for (let j = k + d; out[j] && out[j].ax === 0; j += d) marks.push(out[j]);
      const up = y0 + s.dy > 0;
      for (let n = 0; n < marks.length; n++) {
        const hit = marks.find((m) => {
          if (s.g === maddah && !dots(m)) return false;
          const [a, b, c, e] = this.inkBounds(m.g);
          return a < c && m.dx + a < s.dx + x1 && m.dx + c > s.dx + x0 && m.dy + b < s.dy + y1 && m.dy + e > s.dy + y0;
        });
        if (!hit) break;
        const [, b, , e] = this.inkBounds(hit.g);
        s.dy = up ? hit.dy + e + CLEAR - y0 : hit.dy + b - CLEAR - y1;
      }
    });
    return out;
  }

  /** A stand-in's outline: its letters' (or a dot's), at its height, centred on the ink of the mark it is placed as. */
  private standInOutline(s: StandIn): PathCommand[] {
    const [bx0, by0, bx1, by1] = this.inkBounds(this.font.nominalGlyph(s.as)!), cx = (bx0 + bx1) / 2, cy = (by0 + by1) / 2;
    if (s.draw === "dot") return circle(cx, cy, s.height / 2, false);
    const drawn: PathCommand[] = [];
    let x = 0;
    for (const p of this.shapeCps(Array.from(s.draw, (c) => c.codePointAt(0)!))) {
      for (const c of this.glyphCommands(p.g)) drawn.push({ type: c.type, values: c.values.map((v, i) => v + (i % 2 ? p.dy : x + p.dx)) });
      x += p.ax;
    }
    const [x0, y0, x1, y1] = outlineBounds(drawn), k = s.height / (y1 - y0);
    return drawn.map((c) => ({ type: c.type, values: c.values.map((v, i) => (i % 2 ? cy + (v - (y0 + y1) / 2) * k : cx + (v - (x0 + x1) / 2) * k)) }));
  }

  /** SVG path data, font units, y up, coordinates rounded to 0.01 unit. */
  glyphPath(g: number): string {
    let p = this.paths.get(g);
    if (p === undefined) {
      p = this.glyphCommands(g)
        .map((c) => c.type + c.values.map((v) => +v.toFixed(2)).join(" "))
        .join("");
      this.paths.set(g, p);
    }
    return p;
  }

  /** The outline's exact bounds (curve extrema, like fontTools' BoundsPen); [0, 0, 0, 0] for an empty glyph. */
  inkBounds(g: number): Bounds {
    let b = this.bounds.get(g);
    if (!b) {
      b = outlineBounds(this.glyphCommands(g));
      this.bounds.set(g, b);
    }
    return b;
  }
}

/** Exact bounds of an outline of lines, quadratic and cubic Béziers. */
export function outlineBounds(cmds: readonly PathCommand[]): Bounds {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const add = (x: number, y: number) => {
    if (x < x0) x0 = x;
    if (x > x1) x1 = x;
    if (y < y0) y0 = y;
    if (y > y1) y1 = y;
  };
  let cx = 0, cy = 0;
  for (const { type, values: v } of cmds) {
    if (type === "M" || type === "L") {
      cx = v[0]; cy = v[1];
      add(cx, cy);
    } else if (type === "Q") {
      for (const t of quadExtrema(cx, v[0], v[2]).concat(quadExtrema(cy, v[1], v[3]))) {
        const u = 1 - t;
        add(u * u * cx + 2 * u * t * v[0] + t * t * v[2], u * u * cy + 2 * u * t * v[1] + t * t * v[3]);
      }
      cx = v[2]; cy = v[3];
      add(cx, cy);
    } else if (type === "C") {
      for (const t of cubicExtrema(cx, v[0], v[2], v[4]).concat(cubicExtrema(cy, v[1], v[3], v[5]))) {
        const u = 1 - t;
        add(
          u * u * u * cx + 3 * u * u * t * v[0] + 3 * u * t * t * v[2] + t * t * t * v[4],
          u * u * u * cy + 3 * u * u * t * v[1] + 3 * u * t * t * v[3] + t * t * t * v[5],
        );
      }
      cx = v[4]; cy = v[5];
      add(cx, cy);
    }
  }
  return x0 === Infinity ? [0, 0, 0, 0] : [x0, y0, x1, y1];
}

function quadExtrema(p0: number, p1: number, p2: number): number[] {
  const d = p0 - 2 * p1 + p2;
  if (d === 0) return [];
  const t = (p0 - p1) / d;
  return t > 0 && t < 1 ? [t] : [];
}

function cubicExtrema(p0: number, p1: number, p2: number, p3: number): number[] {
  // derivative: 3(a t² + b t + c)
  const a = -p0 + 3 * p1 - 3 * p2 + p3;
  const b = 2 * (p0 - 2 * p1 + p2);
  const c = p1 - p0;
  const out: number[] = [];
  if (Math.abs(a) < 1e-12) {
    if (b !== 0) out.push(-c / b);
  } else {
    const disc = b * b - 4 * a * c;
    if (disc >= 0) {
      const r = Math.sqrt(disc);
      out.push((-b + r) / (2 * a), (-b - r) / (2 * a));
    }
  }
  return out.filter((t) => t > 0 && t < 1);
}
