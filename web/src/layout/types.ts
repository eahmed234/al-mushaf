/** The page view (schema 5) and the draw list: their shapes, the word item as drawn, the page's geometry. */

// --- the page view, schema 5 -------------------------------------------------------------------

export const SCHEMA = 5;

export interface Mark {
  rule: number;
  cp: [number, number][];
}
export type Item =
  | {
    t: "word"; slot: string; text: string | null; hafs?: string | null; added?: boolean; farsh?: boolean; marks?: Mark[];
    /** The word's pause sign: `mark` (U+06D6-U+06DB) stands at code-point index `at` of the drawn text (`text`, else
     *  `hafs`). */
    pause?: Pause;
    /** Ids of this word's rules that differ from Ḥafṣ but placed no letter. */
    bars?: number[];
    /** A farsh word (schema 5): [start, end) code-point ranges of `text` that differ from `hafs` and no differing rule
     *  colours; drawn in the farsh colour. */
    diff?: [number, number][];
    /** [start, end) code-point ranges of the standalone tas-hīl dot letter. */
    dot?: [number, number][];
    /** Not in the view: [start, end) code-point ranges of imālah signs read as taqlīl, drawn as an empty dot
     *  (`SIGN_FORMS`); set by `withSignForms` from the rule each sign's mark names. */
    taqlil?: [number, number][];
    /** [start, end) code-point ranges of letters whose maddah is drawn in its second form (src/madd.ts;
     *  `maddSign`). */
    maddB?: [number, number][];
    /** [start, end) code-point ranges of a lām read with taghlīẓ and of a rāʾ read with tarqīq (src/madd.ts): a full and an
     *  empty square under the letter (`squares`). */
    thick?: [number, number][];
    thin?: [number, number][];
    /** The sajdah sign U+06E9 stands at this code-point index of the bare drawn text (since schema 3). */
    sajdah?: number;
    /** Not in the view: that sign is of a sajdah of thanks, drawn empty (src/sajdahs.ts; `thanksSign`). */
    thanks?: true;
    /** Under the sajdah line (since schema 3). */
    overline?: boolean;
  }
  | { t: "empty"; slot: string; hafs: string | null }
  | { t: "hizb"; slot: string; text: string }
  | {
    t: "ayah"; n: number; slot: string; text: string;
    /** Not in the view: the signs over the āyah's circle: the Indo-Pak set's, or the 16-line print's mīm (src/pausesigns.ts). */
    pause?: Pause;
  };
export interface Pause {
  mark: string;
  at: number;
  /** Not in the view: the signs are the Indo-Pak muṣḥafs' (src/pausesigns.ts), one or more, the lowest first: drawn in their
   *  own shapes in either script, always apart from the word (`INDOPAK_PAUSE`). Absent: the app's own sign, one. */
  set?: "indopak";
}
export type WordItem = Extract<Item, { t: "word" }>;
/** Where a word's pause sign is drawn: "gap", in the gap after the word (the default; `PAUSE_SIGN`); "word", put back
 *  into its text and shaped with it (DigitalKhatt's fit: its text has the sign in the word). */
export type PauseMode = "gap" | "word";

/**
 * A word item as it is drawn: the sajdah sign, and with `pause` "word" the pause sign, put back into its text (`text`,
 * else `hafs`) at `sajdah` and `pause.at` (both index the bare text; at the same index the pause sign comes first),
 * and `marks` and `dot` moved to index that text (an index at or after a sign's place moves by one; so a range ending
 * there, over the letter the sign sits on, covers the sign). With `pause` "gap" the item keeps its `pause` (drawn
 * apart, `placePause`). An item with nothing to put back is returned as it is.
 */
export function drawnItem(it: WordItem, pause: PauseMode = "word"): WordItem {
  const ins: [at: number, order: number, mark: string][] = [];
  const inWord = it.pause && !it.pause.set && pause === "word";
  if (it.pause && inWord) ins.push([it.pause.at, 0, it.pause.mark]);
  if (it.sajdah !== undefined) ins.push([it.sajdah, 1, SAJDAH_SIGN]);
  if (!ins.length) return it;
  ins.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const put = (t: string | null | undefined) => {
    if (t == null) return t;
    const cps = Array.from(t);
    ins.forEach(([q, , c], n) => cps.splice(q + n, 0, c));
    return cps.join("");
  };
  const f = (x: number) => x + ins.filter(([q]) => x >= q).length;
  const mv = (rs: readonly (readonly [number, number])[]) => rs.map(([a, b]) => [f(a), f(b)] as [number, number]);
  const { pause: _p, sajdah: _s, ...rest } = it;
  const out: WordItem = { ...rest };
  if (it.pause && !inWord) out.pause = it.pause;
  if (it.text != null) {
    out.text = put(it.text) as string;
    if (it.marks) out.marks = it.marks.map((m) => ({ ...m, cp: mv(m.cp) }));
    if (it.dot) out.dot = mv(it.dot);
    if (it.taqlil) out.taqlil = mv(it.taqlil);
    if (it.maddB) out.maddB = mv(it.maddB);
    if (it.thick) out.thick = mv(it.thick);
    if (it.thin) out.thin = mv(it.thin);
    if (it.diff) out.diff = mv(it.diff);
  } else {
    out.hafs = put(it.hafs);
  }
  return out;
}
export const SAJDAH_SIGN = "\u06e9";
/**
 * The rāwī's verse number (in the view's `ayah_count`) of the word at `slot` on this page: the `n` of the first "ayah"
 * item of the word's sūrah at or after it; when its verse ends over the page (no such item), the last item's `n` before
 * it plus one, or one where the sūrah begins on the page (13 lines hold less than the first āyah of some); null when the page
 * has neither. The slot itself is a spine id: its first two numbers
 * are Ḥafṣ's verse (docs/render.md).
 */
export function verseOf(v: Pick<PageView, "lines">, slot: string): number | null {
  const surah = slot.split(":")[0];
  let seen = false, before: number | null = null;
  for (const ln of v.lines) {
    if (ln.type !== "text") continue;
    for (const it of ln.items) {
      if (it.slot === slot) seen = true;
      if (it.slot === `${surah}:1:1`) before ??= 0;
      if (it.t !== "ayah" || it.slot.split(":")[0] !== surah) continue;
      if (seen) return it.n;
      before = it.n;
    }
  }
  return seen && before != null ? before + 1 : null;
}

/** The text a renderer shapes for a word item (engine/src/page.rs `drawn`). */
export const drawnText = (it: WordItem): string | null | undefined => {
  const d = drawnItem(it);
  return d.text ?? d.hafs;
};

export type ViewLine =
  /** `side`: a `width` line at the line's start, not in its middle (the free layout, src/free.ts). */
  | { n: number; type: "text"; width?: number; side?: "start"; items: Item[] }
  /** `text`: the basmalah, where the print has it in the header and not on a line of its own (the 16-line print). */
  | { n: number; type: "surah_header"; surah: number; name?: string; text?: string }
  | { n: number; type: "basmalah"; surah: number; text: string; width?: number };
export interface FontBlock {
  file: string;
  sha256: string;
  /** "U+0657" → "U+08F0": applied before shaping. */
  map: Record<string, string>;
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
  /** The print whose ḥizb and sajdah places the page carries (since schema 3). */
  signs?: { file: string; own: boolean };
  /** The rukūʿ marks of the 13-line Indo-Pak print (since schema 4): an edition mark set, the same for every rāwī, keyed by
   *  the spine word each rukūʿ ends after. */
  ruku?: RukuSet;
  font: FontBlock;
  lines: ViewLine[];
  rules: ViewRule[];
  notes: { kind: string; [k: string]: unknown }[];
}

export interface RukuMark {
  /** The rukūʿ's number in its sūrah. */
  in_surah: number;
  /** Its āyāt (the print's count). */
  ayat: number;
  /** Its number in the juzʾ; null where the print has none (al-Fātiḥah). */
  in_juz: number | null;
}
export interface RukuSet {
  set: string;
  file: string;
  marks: Record<string, RukuMark>;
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
  /** Horizontal scale on top of `scale` (a line shrunk by its fit), when not 1. */
  sx?: number;
  /** A glyph of an edition mark set (the rukūʿ marks), not of the text; or a pause sign drawn in the gap after its
   *  word (`PAUSE_SIGN`); or a square under a lām or a rāʾ (`SOUND_SIGN`); or a sign over a letter that the text does
   *  not write (`OVER_SIGN`). */
  mark?: "ruku" | "quarter" | "pause" | "sound" | "over";
  /** The stroke into the next letter (the glyph's left connector, `exitEnd`) takes that letter's colour: the part of
   *  the glyph left of page x `x` is drawn again in `colour` (clipped). */
  join?: { colour: string; x: number };
  /** An outline of its own (font units, y up, the glyph's frame) drawn in place of the glyph's (the maddah's second
   *  form, src/madd_shapes.ts). */
  path?: string;
  /** A maddah in its second form (src/madd.ts): the shape, or the doubled copy. */
  maddB?: boolean;
}
export type Decoration =
  /** `label`: the rule's `cat:wajh` ids (or "farsh"), data for tools and tests; never painted (the drawn text is a
   *  separate "label" decoration, from the catalogue's labels). */
  | { kind: "bar"; x1: number; x2: number; y: number; colour: string; width: number; dash: readonly [number, number] | null; label: string; slot: string; rule?: number;
    /** The catalogue's name for it (the legend's words), for a tooltip; never painted as text on the page. */
    name?: string;
    /** The line under a letter whose colour is another rule's (shared.ts). */
    second?: boolean }
  /** `role`: a bar's label, a legend entry's text, or a line number. */
  | { kind: "label"; x: number; y: number; text: string; size: number; colour: string; anchor: "start" | "middle" | "end"; font: string; role?: "bar" | "legend" | "line" }
  /** `under`: painted before the glyphs (a header's ground), else after them. */
  | { kind: "rect"; x: number; y: number; w: number; h: number; colour: string; under?: boolean }
  /** A closed polygon (a header's cartouche and stars), page px. `under`: as a rect's. */
  | { kind: "poly"; points: [number, number][]; fill: string | null; stroke: string | null; width: number; under?: boolean; slot?: string }
  /** A plain rule (the sajdah line), x1 < x2. */
  | { kind: "rule"; x1: number; x2: number; y: number; width: number; colour: string }
  | { kind: "frame"; x: number; y: number; w: number; h: number; colour: string; width: number };
/** What justification did to a line (for reports and the draw list). */
export interface JustInfoOut {
  mode: "stretch" | "shrink";
  /** Plain and āyah space widths, font units (before xScale). */
  simpleSpacing: number;
  ayaSpacing: number;
  /** The space caps in step 1, font units added. */
  capSimple: number;
  capAya: number;
  /** Step 3 gave spaces more than their cap. */
  overCap: boolean;
  /** Step 2 ended at this pass (index into PASSES) by overflow; its length when every pass ran. */
  stoppedAt: number;
  /** DEVIATION (stretch), present only with skipOverflow: steps skipped because they would overflow, and steps kept
   *  by kind (a kashida step is one cv02/cv03 level on a letter pair, an alternate step one cv01 level). */
  skipped?: number;
  steps?: { kashida: number; alternate: number };
  xScale: number;
  /** Per feature tag: the highest value applied on the line. */
  features: Record<string, number>;
  /** The line had no space to give the rest to (DigitalKhatt divides by zero there). */
  noSpace: boolean;
  /** DEVIATION (shrink): font units taken from the average space before scaling (spaceFloor). */
  tightened: number;
}
export interface DrawLine {
  n: number;
  type: ViewLine["type"];
  /** Baseline, page px. */
  y: number;
  /** Ink run extent on the page, px (x0 left end, x1 right end). */
  x0: number;
  x1: number;
  /** Width at natural spacing, font units (words + āyah ends + one space between each). */
  naturalWidth: number;
  /** The line's box (its target), font units; 0 for a sūrah header. */
  target: number;
  /** The part of it kept free at the line's end for a pause sign after the last word (`tailRoom`). */
  tail?: number;
  /** Width as set, font units (runs + gaps, times xScale). */
  width: number;
  xScale: number;
  /** The gaps as set, font units before xScale. */
  gaps: number[];
  /** What justification did, when it ran. */
  just?: JustInfoOut;
  /** Its glyphs: [start, end) in the draw list's `glyphs`. */
  glyphs: [number, number];
}
export interface LegendEntry {
  colour: string;
  label: string;
  how: "letter" | "word bar";
}
/** A word's box on the page, px: its run from x0 to x1 across the line's box from y0 to y1 (for hit-testing and
 *  highlighting; nothing is drawn from it). Basmalah words and āyah ends have none. */
export interface WordBox {
  slot: string;
  line: number;
  x0: number;
  x1: number;
  y0: number;
  y1: number;
}
/** A rukūʿ mark as drawn: its word, its line, where the small ع went (`over`: "ayah" or the word's "end") and the
 *  margin stack's box, px. */
/** A quarter's word as drawn: the word it stands beside, its line, and its ink box, px. */
export interface QuarterDrawn { slot: string; line: number; word: string; box: { x0: number; x1: number; y0: number; y1: number } }
export interface RukuDrawn {
  slot: string;
  line: number;
  over: "ayah" | "end";
  box: { x0: number; x1: number; y0: number; y1: number };
}
export interface DrawList {
  /** The page's left edge, px: 0, or -Geometry.outer when the outer margin is on the left. */
  x0: number;
  /** The page's width from x0, px (the geometry's width plus the outer margin). */
  width: number;
  height: number;
  /** The text lines' word boxes, in reading order. */
  words: WordBox[];
  /** px per font unit. */
  scale: number;
  glyphs: DrawGlyph[];
  decorations: Decoration[];
  lines: DrawLine[];
  legend: LegendEntry[];
  /** The rukūʿ marks drawn (empty unless `LayoutOptions.ruku`). */
  ruku: RukuDrawn[];
  /** The quarters' words drawn in the margin (none unless `LayoutOptions.quarterWords`). */
  quarters: QuarterDrawn[];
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
  /** Space below the last line box of a page drawn with no legend, px. Absent: the legend's own row is kept free. */
  bottom?: number;
  /** A page with fewer lines (1 and 2) keeps the height of this many, its own in the middle. */
  rows?: number;
  /** Per line, px its box is moved down from its place on the even pitch (`lineShifts`, src/setting.ts). */
  shift?: readonly number[];
  /** The outer margin, px, outside `width` (for the rukūʿ marks); 0 or absent: none. The text block does not move. */
  outer?: number;
  /** What a quarter's word needs of `outer` (`LayoutOptions.quarterWords`, `quarterColumnFor`); with the rukūʿ marks `outer`
   *  is `RUKU_BESIDE` more. Absent: no quarter words. */
  quarterCol?: number;
  /** The side of the margin; absent: `marginSide`. Both are in the one margin: where a line has both, the rukūʿ stack is
   *  next to the text and the quarter's word runs beside it, set into its shape. */
  outerOn?: "right" | "left";
}

/** The top of line `li`'s box (from 0), page px. */
export const lineTop = (G: Geometry, li: number): number => G.top + li * G.lineHeight + (G.shift?.[li] ?? 0);

/** The side of a page's outer margin: in the Madinah muṣḥaf page 1 is the right-hand page of its spread, so an odd page
 *  is a right-hand page (outer margin right) and an even page a left-hand one. */
export const outerSide = (page: number | null | undefined): "right" | "left" => ((page ?? 1) % 2 ? "right" : "left");
/** The side of the margin under the Indo-Pak divisions, for their quarters' words and the rukūʿ marks alike: the 13-line
 *  Indo-Pak print's, the right of an even page and the left of an odd one (pp. 10, 16, 22, 462 and pp. 29, 35, 427, 511),
 *  whatever the layout. */
export const quarterSide = (page: number | null | undefined): "right" | "left" => ((page ?? 1) % 2 ? "left" : "right");
/** The side of a page's margin: `Geometry.outerOn`, else by the divisions drawn (`quarterCol`: the Indo-Pak ones). */
export const marginSide = (G: Pick<Geometry, "outerOn" | "quarterCol">, page: number | null | undefined): "right" | "left" =>
  G.outerOn ?? (G.quarterCol ? quarterSide : outerSide)(page);

/** A page 1040 px wide, 20 px margins, lines 2300 font units apart, baseline at 0.75. */
export function sliceGeometry(pxPerUnit: number, upem = 1000): Geometry {
  return {
    width: 1040, marginRight: 20, marginLeft: 20, top: 60, lineHeight: 2300 * pxPerUnit, baseline: 0.75,
    fontSize: pxPerUnit * upem, legendGap: 30,
  };
}

/** A glyph of a word as drawn, font units relative to the word's left edge; `ch` is a code-point index into the
 *  word's text, `letter` the index of its letter (base + following marks). */
export interface Piece {
  g: number;
  x: number;
  y: number;
  scale: number;
  ch: number;
  letter: number;
  /** A glyph set on its letter with no width of its own: a letter's dots (which share its `ch`), a vowel, a sign. */
  over?: true;
}

export type P = { g: number; x: number; y: number; letter: number; ax: number; ch: number; free?: boolean; scale?: number;
  kash?: boolean };
