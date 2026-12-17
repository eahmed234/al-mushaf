/**
 * Layer 1: shaping. Wraps harfbuzzjs (HarfBuzz compiled to WASM) and knows nothing about pages, rules or the DOM.
 *
 * - `Shaper.load(bytes, config)` loads the WASM module (first call only) and the font once.
 * - `shapeWord(text, features?)` → `{glyphs: [{g, cl, ax, dx, dy}], advance}`, `cl` a code-point index into
 *   `text` (HarfBuzz cluster level MONOTONE_CHARACTERS over a buffer filled with code points, as
 *   `render/page.py`'s shape dump does). Cached per (text, features).
 * - `features`: OpenType features, each optionally limited to a code-point range [start, end) of `text`
 *   (HarfBuzz feature start/end), for the justification pass (cv01–cv18).
 * - `glyphPath(g)`: SVG path data in font units, y up; `glyphCommands(g)`: the same as a command list (for a
 *   painter without an SVG path parser); `inkBounds(g)`: the outline's exact bounds; all cached per glyph id.
 *
 * The font's encoding quirks (code points the text uses that the font maps elsewhere) live in a `FontConfig`, not
 * in the page data.
 */
import type { ShapeEngine } from "./dkhb.ts";

/** Per-font configuration: the font's file name, its expected sha256 (optional) and its code-point remapping. */
export interface FontConfig {
  file: string;
  sha256?: string;
  /** Code point → code point applied before shaping. One to one, so cluster indices still index the original text. */
  map: Readonly<Record<number, number>>;
}

/**
 * DigitalKhatt's New Madina font. The spine keeps KFGQPC v2.0's code points for the open (mutatābiʿ) tanwīn, which
 * this font doesn't map; it has Unicode's open tanwīn (U+08F0–08F2) instead (render/page.py FONT_MAP, which also
 * lists the other code points mapped here).
 */
export const MADINA: FontConfig = {
  file: "hb-madina.otf",
  sha256: "c99d91d61a17d0a6ecc2f9e7eb565e0977b15ec18b9f4c284c7922c129f4dcbb",
  // + KFGQPC's imālah sign → the font's (U+06EA → U+065C); KFGQPC's sajdah-overline mark, which the font lacks,
  // → U+034F, drawn as nothing; KFGQPC's round zero (a letter never read) → the font's (U+0652 → U+06DF: the font draws
  // U+0652 as a sukūn) (render/page.py FONT_MAP)
  map: { 0x0652: 0x06df, 0x0656: 0x08f2, 0x0657: 0x08f0, 0x065e: 0x08f1, 0x06e4: 0x034f, 0x06ea: 0x065c },
};

/**
 * The tas-hīl dot of an eased hamzah on a yāʾ seat (أئنكم, أئمة, إسرائيل) goes under the seat, and the seat loses its two dots, as
 * KFGQPC (Ibn Kathīr, Abū ʿAmr) and the printed muṣḥafs draw it. The font sets U+06EC on the baseline after the yāʾ, over
 * the next letter; its U+065C is the same dot, low. Drawing only: `text` keeps ي and U+06EC. One code point to one, so
 * clusters and code-point indices still index `text` (render/page.py `font_text`, the same rule).
 */
const EASED_YA = /[\u064A\u0649][\u064B-\u065F\u0670\u06D6-\u06ED]*\u06EC/g;
export function easedYa(text: string): string {
  return text.includes("\u06EC")
    ? text.replace(EASED_YA, (s) => "\u0649" + s.slice(1).replace("\u06EC", "\u065C"))
    : text;
}

/**
 * Signs the font has no glyph for, drawn as outlines of our own (ruled 2026-12-17, decisions.md): glyph ids past any
 * font's (OpenType ids stop at 65535), answered by `Shaper.glyphCommands` and so by `glyphPath` and `inkBounds`, which
 * every painter and every measure of ink uses. Each replaces one of the font's round dots and is centred where that dot's
 * ink is centred, so a piece keeps the dot's origin when its glyph is swapped (`layout.ts` `pieces`, `SIGN_FORMS`):
 * - `diamond`: the eased hamzah (tas-hīl) where the font draws U+06EC; `diamondLow`: where it draws U+065C (under a yāʾ
 *   seat, `easedYa`, and under an alif). A square on its corner, `R` units from centre to corner, with a hole `hole`
 *   units from centre to corner.
 * - `ring`: taqlīl (imālah ṣughrā), in place of U+065C: a circle of radius `ring` × the dot's, with a hole `ringHole` ×
 *   that radius. Imālah kubrā keeps the font's full dot.
 */
export const SIGN_GLYPH = { diamond: 0x10001, diamondLow: 0x10002, ring: 0x10003 } as const;
export const SIGN_SHAPE = { R: 108, hole: 52, ring: 1, ringHole: 0.56 };
const SIGN_BASE: Record<number, number> = { [SIGN_GLYPH.diamond]: 0x06ec, [SIGN_GLYPH.diamondLow]: 0x065c, [SIGN_GLYPH.ring]: 0x065c };
export const isSignGlyph = (g: number) => g in SIGN_BASE;
/** The font's glyph a sign of `SIGN_GLYPH` stands in for (its code point's), else `g` itself. */
export const fontGlyph = (shaper: Pick<Shaper, "glyphOf">, g: number): number => (g in SIGN_BASE ? shaper.glyphOf(SIGN_BASE[g])! : g);

/** The outline of a sign of `SIGN_GLYPH`, centred on (cx, cy), the base dot's radius `r` (font units, y up). The hole
 *  runs the other way round, so it is empty under the nonzero rule (SVG and canvas default) and the even-odd one. */
export function signOutline(g: number, cx: number, cy: number, r: number): PathCommand[] {
  const M = (x: number, y: number) => ({ type: "M", values: [x, y] }), L = (x: number, y: number) => ({ type: "L", values: [x, y] });
  const Z = { type: "Z", values: [] as number[] };
  if (g === SIGN_GLYPH.ring) {
    const circle = (R: number, cw: boolean): PathCommand[] => {
      const k = 0.5522847498 * R, s = cw ? -1 : 1;   // four cubic quarters
      return [M(cx + R, cy),
        { type: "C", values: [cx + R, cy + s * k, cx + k, cy + s * R, cx, cy + s * R] },
        { type: "C", values: [cx - k, cy + s * R, cx - R, cy + s * k, cx - R, cy] },
        { type: "C", values: [cx - R, cy - s * k, cx - k, cy - s * R, cx, cy - s * R] },
        { type: "C", values: [cx + k, cy - s * R, cx + R, cy - s * k, cx + R, cy] }, Z];
    };
    const R = r * SIGN_SHAPE.ring;
    return [...circle(R, false), ...circle(R * SIGN_SHAPE.ringHole, true)];
  }
  const d = (R: number, cw: boolean): PathCommand[] => cw
    ? [M(cx, cy + R), L(cx + R, cy), L(cx, cy - R), L(cx - R, cy), Z]
    : [M(cx, cy + R), L(cx - R, cy), L(cx, cy - R), L(cx + R, cy), Z];
  return [...d(SIGN_SHAPE.R, false), ...d(SIGN_SHAPE.hole, true)];
}

/** One shaped glyph, as in the shape dump: glyph id, cluster (code-point index), advance and offsets in font units. */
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
  private hb: HB;
  private font: InstanceType<HB["Font"]>;
  private shapes = new Map<string, Shaped>();
  private paths = new Map<number, string>();
  private commands = new Map<number, readonly PathCommand[]>();
  private bounds = new Map<number, Bounds>();
  /** TRIAL (off unless given): another engine for `shapeWord` only (dkhb.ts, DigitalKhatt's own build). */
  private engine?: ShapeEngine;

  private constructor(hb: HB, bytes: Uint8Array, config: FontConfig, engine?: ShapeEngine) {
    this.hb = hb;
    this.config = config;
    const face = new hb.Face(new hb.Blob(bytes));
    this.font = new hb.Font(face);
    this.upem = face.upem;
    this.engine = engine;
    this.hbVersion = engine ? `${engine.version} (shaping; outlines ${hb.versionString()})` : hb.versionString();
  }

  /** `engine`: a trial only; without it (the default) everything is stock harfbuzzjs. */
  static async load(bytes: Uint8Array | ArrayBuffer, config: FontConfig = MADINA, engine?: ShapeEngine): Promise<Shaper> {
    const hb = await harfbuzz();
    return new Shaper(hb, bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes), config, engine);
  }

  /** The font's glyph for a code point (after the config's map), or undefined. */
  glyphOf(cp: number): number | undefined {
    return this.font.nominalGlyph(this.config.map[cp] ?? cp);
  }

  advanceOf(g: number): number {
    return this.font.glyphHAdvance(g);
  }

  /** The word shaped as the dump does: the config's map applied, code points in, character-level clusters. */
  shapeWord(text: string, features?: readonly FeatureRange[]): Shaped {
    const key = features?.length ? text + "\u0000" + JSON.stringify(features) : text;
    let s = this.shapes.get(key);
    if (s) return s;
    const hb = this.hb;
    const cps = Array.from(easedYa(text), (c) => {
      const cp = c.codePointAt(0)!;
      return this.config.map[cp] ?? cp;
    });
    if (this.engine) {
      const glyphs = this.engine.shape(cps, features);
      s = { glyphs, advance: glyphs.reduce((a, g) => a + g.ax, 0) };
      this.shapes.set(key, s);
      return s;
    }
    const buf = new hb.Buffer();
    buf.addCodePoints(cps);
    buf.guessSegmentProperties();
    buf.setClusterLevel(hb.ClusterLevel.MONOTONE_CHARACTERS);
    const feats = features?.map((f) => new hb.Feature(f.tag, f.value, f.start ?? 0, f.end ?? 0xffffffff));
    hb.shape(this.font, buf, feats);
    const glyphs = buf.getGlyphInfosAndPositions().map((i) => ({
      g: i.codepoint,
      cl: i.cluster,
      ax: i.xAdvance ?? 0,
      dx: i.xOffset ?? 0,
      dy: i.yOffset ?? 0,
    }));
    s = { glyphs, advance: glyphs.reduce((a, g) => a + g.ax, 0) };
    this.shapes.set(key, s);
    return s;
  }

  glyphCommands(g: number): readonly PathCommand[] {
    let c = this.commands.get(g);
    if (!c && isSignGlyph(g)) {   // a sign of our own (SIGN_GLYPH), on its base dot's ink centre
      const [x0, y0, x1, y1] = this.inkBounds(this.glyphOf(SIGN_BASE[g])!);
      c = signOutline(g, (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2);
      this.commands.set(g, c);
    }
    if (!c) {
      c = this.font.glyphToJson(g) as PathCommand[];
      this.commands.set(g, c);
    }
    return c;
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
