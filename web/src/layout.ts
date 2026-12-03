/**
 * Layer 2: layout. Page view (schema 0, render/page.py) + geometry + style → a draw list of plain data in page
 * coordinates (px, y down). No DOM, no HarfBuzz types: it calls the shaper and returns numbers, so it can run
 * wherever the shaper does.
 *
 * - Lines are right to left: the first item starts at the right margin. Inter-word space is the font's space
 *   glyph advance. Lines are right-aligned at their natural width; `fitLine` is where justification plugs in.
 * - Āyah ends are drawn as U+06DD followed by the number in Arabic-Indic digits, shaped together (render/slice.py).
 * - `empty` items draw nothing and take no space.
 * - Marks: a glyph whose cluster lies in a mark's `cp` range takes the rule's colour, for rules with
 *   `differs: true` only. A rule that differs but isn't `placed` becomes a bar under its word labelled `cat:wajh`;
 *   a `farsh` word gets a dashed bar. A word with `text: null` is drawn from `hafs` in the style's grey.
 * - The standalone tas-hīl dot letter (tatweel + U+06EC) is drawn as checks/sheets/render.py `Renderer.pieces`
 *   does: shaped between ZWNJs, the tatweel not drawn, the dot scaled and centred between its neighbours' ink.
 */
import type { FeatureRange, Shaper } from "./shape.ts";
import { ruleColour, type Style } from "./style.ts";

// --- the page view, schema 0 -------------------------------------------------------------------

export interface Mark {
  rule: number;
  cp: [number, number][];
}
export type Item =
  | { t: "word"; slot: string; text: string | null; hafs?: string | null; added?: boolean; farsh?: boolean; marks?: Mark[] }
  | { t: "empty"; slot: string; hafs: string | null }
  | { t: "ayah"; n: number };
export interface ViewLine {
  n: number;
  type: string;
  items: Item[];
}
export interface ViewRule {
  id: number;
  cat: string;
  wajh: string;
  slot: string;
  differs: boolean;
  text_visible: boolean;
  placed: boolean;
  off_page?: boolean;
}
export interface PageView {
  schema: number;
  rawi: string;
  layout: string;
  page: number;
  ref: string;
  ayah_count: string;
  choice: Record<string, unknown>;
  lines: ViewLine[];
  rules: ViewRule[];
  notes: { kind: string; [k: string]: unknown }[];
}

// --- the draw list -----------------------------------------------------------------------------

/** One glyph: drawn at (x, y) page px, font units scaled by `scale` (y up in the font, so the painter flips y). */
export interface DrawGlyph {
  g: number;
  x: number;
  y: number;
  scale: number;
  colour: string;
  /** The word's slot; null for an āyah end. */
  slot: string | null;
  /** The rule that coloured it. */
  rule?: number;
}
export type Decoration =
  | { kind: "bar"; x1: number; x2: number; y: number; colour: string; width: number; dash: readonly [number, number] | null; label: string; slot: string; rule?: number }
  | { kind: "label"; x: number; y: number; text: string; size: number; colour: string; anchor: "start" | "middle" | "end"; font: string }
  | { kind: "rect"; x: number; y: number; w: number; h: number; colour: string };
export interface DrawLine {
  n: number;
  /** Baseline, page px. */
  y: number;
  /** Ink run extent on the page, px (x0 left end, x1 right end). */
  x0: number;
  x1: number;
  /** Width at natural spacing, font units (words + āyah ends + one space between each). */
  naturalWidth: number;
}
export interface LegendEntry {
  colour: string;
  label: string;
  how: "letter" | "word bar";
}
export interface DrawList {
  width: number;
  height: number;
  /** px per font unit. */
  scale: number;
  glyphs: DrawGlyph[];
  decorations: Decoration[];
  lines: DrawLine[];
  legend: LegendEntry[];
  warnings: string[];
}

export interface Geometry {
  width: number;
  marginRight: number;
  marginLeft: number;
  /** Top of the first line box, px. */
  top: number;
  lineHeight: number;
  /** Baseline position inside a line box, as a fraction of lineHeight. */
  baseline: number;
  fontSize: number;
  /** Space below the last line before the legend, px. */
  legendGap: number;
}

/** render/slice.py's page: 1040 px wide, 20 px margins, lines 2300 font units apart, baseline at 0.75. */
export function sliceGeometry(pxPerUnit: number, upem = 1000): Geometry {
  return {
    width: 1040, marginRight: 20, marginLeft: 20, top: 60, lineHeight: 2300 * pxPerUnit, baseline: 0.75,
    fontSize: pxPerUnit * upem, legendGap: 30,
  };
}

// --- shaping a word as drawn (the tas-hīl dot) ------------------------------------------------

/** A glyph of a word as drawn, font units relative to the word's left edge; `ch` is a code-point index into the
 *  word's text, `letter` the index of its letter (base + following marks). */
export interface Piece {
  g: number;
  x: number;
  y: number;
  scale: number;
  ch: number;
  letter: number;
}

/** checks/sheets/render.py `Renderer.pieces` defaults. */
export const DOT = { gap: 80, dotScale: 0.85, dotMid: 230, vowelGap: 50, minOpen: 0 } as const;
const DOT_LETTER = /ـ[ً-ٰٟۖ-ۭ]*۬[ً-ٰٟۖ-ۭ]*/gu;
const MARK = /^\p{Mn}$/u;
const ZWNJ = "‌";

/** Letter index per code point: a base and the marks (category Mn) after it (mushaf_data.text.clusters). */
export function letterIndex(cps: readonly string[]): number[] {
  const out: number[] = [];
  let k = -1;
  for (const c of cps) {
    if (!(MARK.test(c) && k >= 0)) k++;
    out.push(k);
  }
  return out;
}

/** The word's glyphs as drawn and its advance, font units. */
export function pieces(shaper: Shaper, text: string, features?: readonly FeatureRange[], p = DOT): { pieces: Piece[]; advance: number } {
  const cps = Array.from(text);
  // code-point index of each UTF-16 index, for the regex's matches
  const cpAt: number[] = [];
  cps.forEach((c, i) => { for (let u = 0; u < c.length; u++) cpAt.push(i); });
  cpAt.push(cps.length);
  // wrap each standalone-dot letter in ZWNJs; `at` maps the shaped text's code points back to `text`'s
  const src: string[] = [], at: number[] = [];
  let last = 0;
  for (const m of text.matchAll(DOT_LETTER)) {
    const s = cpAt[m.index!], e = cpAt[m.index! + m[0].length];
    for (let k = last; k < s; k++) { src.push(cps[k]); at.push(k); }
    src.push(ZWNJ); at.push(s);
    for (let k = s; k < e; k++) { src.push(cps[k]); at.push(k); }
    src.push(ZWNJ); at.push(e - 1);
    last = e;
  }
  for (let k = last; k < cps.length; k++) { src.push(cps[k]); at.push(k); }
  const wrapped = src.length !== cps.length;
  const feats = wrapped && features ? remapFeatures(features, at) : features;
  const shaped = shaper.shapeWord(wrapped ? src.join("") : text, feats);
  const letter = letterIndex(cps);
  const tatweel = shaper.glyphOf(0x0640);
  const dot = shaper.glyphOf(0x06ec)!;

  const [dx0, dy0, dx1, dy1] = shaper.inkBounds(dot);
  const dotW = (dx1 - dx0) * p.dotScale, dotH = (dy1 - dy0) * p.dotScale;
  const dotBottom = p.dotMid - dotH / 2, dotTop = p.dotMid + dotH / 2;
  const dotLetters = new Set<number>();
  for (const g of shaped.glyphs) if (g.g === tatweel) dotLetters.add(letter[at[g.cl]]);

  // pass 1: zero-width slots in place of the dot letters' tatweels
  type P = { g: number; x: number; y: number; letter: number; ax: number; ch: number };
  const ps: P[] = [];
  const slotAt = new Map<number, number>();
  let x = 0;
  for (const g of shaped.glyphs) {
    const ch = at[g.cl], lt = letter[ch];
    if (g.g === tatweel && dotLetters.has(lt)) {
      slotAt.set(lt, ps.length);
      continue;
    }
    ps.push({ g: g.g, x: x + g.dx, y: g.dy, letter: lt, ax: g.ax, ch });
    x += g.ax;
  }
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
    dotX.set(lt, (L + R + need - dotW) / 2);
  }
  const out: Piece[] = ps.map((q) => {
    let gx = q.x, gy = q.y, sc = 1;
    const dx = dotX.get(q.letter);
    if (dx !== undefined && q.g === dot) {
      sc = p.dotScale;
      gx = dx - dx0 * sc;
      gy = dotBottom - dy0 * sc;
    } else if (dx !== undefined) {
      const [vx0, vy0, vx1] = shaper.inkBounds(q.g);
      gx = dx + dotW / 2 - (vx0 + vx1) / 2;
      gy = dotTop + p.vowelGap - vy0;
    }
    return { g: q.g, x: gx, y: gy, scale: sc, ch: q.ch, letter: q.letter };
  });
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

// --- lines -------------------------------------------------------------------------------------

/** One run of a line (a word or an āyah end) as shaped, before fitting. */
export interface Run {
  kind: "word" | "ayah";
  item: Item;
  /** The text shaped (a word's text, Ḥafṣ's for a word with none, or the āyah-end string). */
  text: string;
  pieces: Piece[];
  advance: number;
}
/** A fitted line: its runs (possibly re-shaped) right to left, the gap after each run but the last, and where the
 *  first run starts, all font units measured leftwards from the right margin. */
export interface Fit {
  runs: Run[];
  gaps: number[];
  start: number;
}
export interface FitContext {
  shaper: Shaper;
  /** The font's space advance, font units. */
  space: number;
  /** The line's available width, font units. */
  target: number;
  naturalWidth: number;
}
export type FitLine = (runs: Run[], ctx: FitContext) => Fit;

/** No justification: natural spacing, right-aligned. */
export const fitNatural: FitLine = (runs, { space }) => ({ runs, gaps: runs.slice(1).map(() => space), start: 0 });

const AR_DIGITS = "٠١٢٣٤٥٦٧٨٩";
export function ayahText(n: number): string {
  return "۝" + String(n).replace(/[0-9]/g, (d) => AR_DIGITS[+d]);
}

export interface LayoutOptions {
  style: Style;
  geometry: Geometry;
  /** Draw rule colours, bars and the legend (default true). */
  marks?: boolean;
  fitLine?: FitLine;
  legend?: boolean;
}

/** The runs of a view line, unfitted. */
export function lineRuns(shaper: Shaper, line: ViewLine): Run[] {
  const runs: Run[] = [];
  for (const it of line.items) {
    let text: string | null | undefined;
    if (it.t === "word") text = it.text ?? it.hafs;
    else if (it.t === "ayah") text = ayahText(it.n);
    if (text == null) continue;
    const { pieces: pcs, advance } = pieces(shaper, text);
    runs.push({ kind: it.t === "ayah" ? "ayah" : "word", item: it, text, pieces: pcs, advance });
  }
  return runs;
}

export function naturalWidth(runs: readonly Run[], space: number): number {
  return runs.reduce((a, r) => a + r.advance, 0) + space * Math.max(0, runs.length - 1);
}

/** The widest natural line of some views, font units (to pick a font size the way render/slice.py does). */
export function widestLine(shaper: Shaper, views: readonly PageView[]): number {
  const sp = shaper.shapeWord(" ").advance;
  return Math.max(...views.flatMap((v) => v.lines.map((l) => naturalWidth(lineRuns(shaper, l), sp))));
}

export function layoutPage(shaper: Shaper, view: PageView, opt: LayoutOptions): DrawList {
  const { style, geometry: G } = opt;
  const marks = opt.marks ?? true;
  const fit = opt.fitLine ?? fitNatural;
  const s = G.fontSize / shaper.upem;
  const space = shaper.shapeWord(" ").advance;
  const target = (G.width - G.marginLeft - G.marginRight) / s;
  const rules = new Map(view.rules.map((r) => [r.id, r]));

  // bars per word slot: the rules of that word that differ but placed no letter, then farsh
  const bars = new Map<string, { colour: string; label: string; dash: boolean; rule?: number }[]>();
  const legend = new Map<string, LegendEntry>();
  if (marks) {
    for (const r of view.rules) {
      if (!r.differs || r.placed || r.off_page) continue;
      const colour = ruleColour(style, r.cat, r.wajh);
      const label = `${r.cat}:${r.wajh}`;
      push(bars, r.slot, { colour, label, dash: false, rule: r.id });
    }
  }

  const glyphs: DrawGlyph[] = [];
  const decorations: Decoration[] = [];
  const lines: DrawLine[] = [];
  const warnings: string[] = [];
  view.lines.forEach((line, li) => {
    const y = G.top + (li + G.baseline) * G.lineHeight;
    const runs0 = lineRuns(shaper, line);
    const nat = naturalWidth(runs0, space);
    const f = fit(runs0, { shaper, space, target, naturalWidth: nat });
    const right = G.width - G.marginRight;
    let x = right - f.start * s;
    if (style.lineNumbers) {
      const ln = style.lineNumbers;
      decorations.push({ kind: "label", x: ln.x, y: Math.round(y), text: String(line.n), size: ln.size, colour: ln.colour, anchor: "start", font: style.bar.labelFont });
    }
    f.runs.forEach((run, i) => {
      x -= run.advance * s;
      const it = run.item;
      const slot = it.t === "word" ? it.slot : null;
      // colour per code point
      const colourAt: (string | undefined)[] = [], ruleAt: (number | undefined)[] = [];
      let base = style.ink;
      if (it.t === "word") {
        if (it.text == null) base = style.missing;
        if (marks && it.text != null) {
          for (const m of it.marks ?? []) {
            const r = rules.get(m.rule);
            if (!r?.differs) continue;
            const c = ruleColour(style, r.cat, r.wajh);
            for (const [a, b] of m.cp) for (let k = a; k < b; k++) { colourAt[k] = c; ruleAt[k] = r.id; }
            legend.set(`${c} ${r.cat}:${r.wajh}`, { colour: c, label: `${r.cat}:${r.wajh}`, how: "letter" });
          }
        }
      }
      for (const p of run.pieces) {
        if (p.g === 0) warnings.push(`.notdef in ${slot ?? "āyah end"} ${JSON.stringify(run.text)}`);
        const dg: DrawGlyph = { g: p.g, x: x + p.x * s, y: y - p.y * s, scale: s * p.scale, colour: colourAt[p.ch] ?? base, slot };
        if (ruleAt[p.ch] !== undefined) dg.rule = ruleAt[p.ch];
        glyphs.push(dg);
      }
      if (it.t === "word" && marks) {
        const bs = [...(bars.get(it.slot) ?? [])];
        if (it.farsh) bs.push({ colour: style.farsh, label: "farsh" + (it.text == null ? " ?" : ""), dash: true });
        bs.forEach((b, k) => {
          const by = y + style.bar.offset * s + k * style.bar.step;
          decorations.push({
            kind: "bar", x1: x, x2: x + run.advance * s, y: by, colour: b.colour, width: style.bar.width,
            dash: b.dash ? style.bar.dash : null, label: b.label, slot: it.slot, ...(b.rule ? { rule: b.rule } : {}),
          });
          decorations.push({
            kind: "label", x: x + (run.advance * s) / 2, y: by + style.bar.labelDy, text: b.label, size: style.bar.labelSize,
            colour: b.colour, anchor: "middle", font: style.bar.labelFont,
          });
          const key = b.dash ? `${b.colour} farsh (word)` : `${b.colour} ${b.label}`;
          legend.set(key, { colour: b.colour, label: b.dash ? "farsh (word)" : b.label, how: "word bar" });
        });
      }
      if (i < f.gaps.length) x -= f.gaps[i] * s;
    });
    lines.push({ n: line.n, y, x0: x, x1: right - f.start * s, naturalWidth: nat });
  });

  const leg = opt.legend === false ? [] : [...legend.values()].sort((a, b) => (a.label < b.label ? -1 : a.label > b.label ? 1 : 0));
  const bottom = G.top + view.lines.length * G.lineHeight;
  // the legend under the page, three columns (render/slice.py)
  const ly0 = bottom + G.legendGap;
  leg.forEach((e, k) => {
    const lx = G.marginLeft + (k % 3) * (G.width - G.marginLeft - G.marginRight) / 3, ly = ly0 + Math.floor(k / 3) * 18;
    // whole px, as render/slice.py writes them
    decorations.push({ kind: "rect", x: Math.round(lx), y: Math.round(ly - 10), w: 12, h: 12, colour: e.colour });
    decorations.push({ kind: "label", x: Math.round(lx + 16), y: Math.round(ly), text: `${e.label} (${e.how})`, size: 12, colour: "#000000", anchor: "start", font: style.bar.labelFont });
  });
  // render/slice.py reserves one legend row even when the legend is empty
  const height = ly0 + (Math.floor(leg.length / 3) + 1) * 18 + 20;
  return { width: G.width, height, scale: s, glyphs, decorations, lines, legend: leg, warnings };
}

function push<K, V>(m: Map<K, V[]>, k: K, v: V) {
  const a = m.get(k);
  if (a) a.push(v);
  else m.set(k, [v]);
}
