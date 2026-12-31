/**
 * Layer 2: layout. Page view (schema 5, engine/src/page.rs) + geometry + style → a draw list of plain data in page
 * coordinates (px, y down). No DOM, no HarfBuzz types: it calls the shaper and returns numbers, so it can run
 * wherever the shaper does.
 *
 * - Lines are right to left: the first item starts at the right margin. `fitLine` sets each line: by default
 *   justify.ts `fitMadina` (DigitalKhatt's justification with the tightened spaces and ṣilah pad of DEFAULT_JUSTIFY; `fitDigitalKhatt` is the port exactly: text lines, including `width` lines, filled to their
 *   width; basmalah lines natural); `fitNatural` sets the font's space between runs, right-aligned. A line with
 *   `width` (pages 1-2, short last lines) gets that fraction of the line and is centred. A fit may scale its line
 *   horizontally (`xScale`): glyphs then carry `sx`.
 * - Āyah ends are drawn from the item's `text` (U+06DD and the number), shaped as one run.
 * - A word's pause sign (`pause`) is drawn in the gap after the word, not on its last letter: its own glyph at the
 *   font's size, its foot `PAUSE_SIGN.foot` units up (about the alif's top: where the font and the print raise it),
 *   centred in the gap, `clear` units from any ink at its height on either side; the gap gets a floor that makes that
 *   room (`Run.gapMin`, kept by every fit). At a line's end it follows the word the same way, at the same height,
 *   `clear` from its ink and from a sakt's sīn, the line kept shorter by that much (`tailRoom`; `LINE_END_PAUSE`). On a
 *   word the rāwī's āyah ends on there is none (`withoutEndSigns`). `PauseMode` "word" (DigitalKhatt's fit) keeps the
 *   old way: the sign put back into the text (`drawnItem`) and shaped with the word, where the font sets it.
 * - The Indo-Pak muṣḥafs' pause signs (`Pause.set`, put in by src/pausesigns.ts; `INDOPAK_PAUSE`) are set as their print sets
 *   them: low in the gap after the word, several in a column, the line kept shorter for one after its last word; and over
 *   an āyah's circle, several in a row, beside the small ع where a rukūʿ ends there and is drawn. The app's own sign stands
 *   over a circle only on the 16-line pages (the print's mīm: `withPrintSigns`), where those do.
 * - The sajdah sign (`sajdah`) is put back into its text and shaped with it as one run (`drawnItem`): a mark on the
 *   letter before it, so the word is the same glyphs as when the sign was in `text`.
 * - A "hizb" item (the ḥizb sign ۞) is its own run, before its word, with an ordinary space after it (KFGQPC's
 *   prints set it apart with a space; DigitalKhatt's text writes it glued to the word).
 * - The sajdah line: one rule over each run of consecutive `overline` words of a line, from the first word's right edge
 *   to the last one's left, `style.overline.y` font units above the baseline (DigitalKhatt's page_view.ts: 1200 up,
 *   60 thick). Drawn whatever `marks` is: it is the print's, not a reading's.
 * - `surah_header` lines: a drawn frame (the font has no header glyphs and DigitalKhatt's data no frame: its viewer
 *   draws the header with CSS): a double rule, a light ground, a cartouche, a star at each side, the sūrah's name
 *   (the view's `name`, KFGQPC's `sora_name_ar`) shaped in the page's font and centred (`style.header`);
 *   `basmalah` lines are their words, centred. A header with the basmalah in it (`text`) has that in the cartouche, and the
 *   name in one of its own at the right, as the 16-line print does.
 * - `empty` items draw nothing and take no space.
 * - Marks: a glyph whose cluster lies in a mark's `cp` range takes the rule's colour, for rules with
 *   `differs: true` only. The word's `bars` (rules that differ but placed no letter) are bars under it. No text is
 *   written under a word (the prints key their colours on their own pages, after 604): the colour carries the rule, the legend and the word card name it (the bar's
 *   `name`, from the published catalogue via `LayoutOptions.label`, src/labels.ts, is a tooltip only; no key or wajh
 *   id is ever drawn). A bar stops `style.bar.inset` px short of each end of its word, so neighbouring words' bars
 *   stand apart; a further bar on the same word is `step` px lower; a word whose ink reaches below the bars' level
 *   has them under that ink. The legend is measured cells that wrap in rows (`legendCells`; `legend: false` leaves
 *   it undrawn, still listed in `DrawList.legend`, for a page that writes it as HTML). A `farsh` word's
 *   `diff` letters (schema 5: where its text differs from Ḥafṣ's and no differing rule colours them) take the farsh
 *   colour, as the printed muṣḥafs colour the letters that differ; a `farsh` word with no `diff` (a khulf whose text
 *   here equals Ḥafṣ's, or no written text) gets a dashed bar instead. A word with `text: null` is drawn from `hafs` in
 *   the style's grey.
 * - Rukūʿ marks (`LayoutOptions.ruku`, off by default; the view's `ruku`, since schema 4, an edition mark set the same for
 *   every rāwī): after the word a mark names, a small ع over the āyah-end run that follows it (over the word's end
 *   where the rāwī's count has no end there), and in the page's outer margin (`Geometry.outer`, px; `marginSide`; with
 *   quarter words in it, `quarterCol`, the stacks keep next to the text, and one with a word beside it is smaller, `QUARTER`)
 *   a stack level with that line: the rukūʿ's number in its
 *   sūrah, a larger ع with its āyāt count in the ع's head, its number in the juzʾ (nothing where null). Marks on one
 *   line stand side by side; each stack stays inside its own line box, so marks on neighbouring lines never meet.
 *   The ع and the digits are the page font's (U+0639, U+0660-0669; it has no small high ʿayn U+08D6): scaled. Their
 *   glyphs come after all the text's (`DrawGlyph.mark: "ruku"`), and the margin lies outside the text block (the
 *   draw list's `x0` is minus what is on the left): with the marks on or off, the text's glyphs, lines, words and
 *   decorations are the same.
 * - A coloured letter takes its entry stroke too: the stroke into a letter is the previous glyph's left connector
 *   (DigitalKhatt's glyphs carry their exit stroke, kashida included), so where a letter's colour differs from the
 *   letter it joins before it, that glyph's connector (`exitEnd`, measured on its outline) is drawn again in the
 *   letter's colour (`DrawGlyph.join`, clipped), as the printed muṣḥafs colour a letter with its join: not into an
 *   alif, and a final yāʾ with its whole head (`yaHeadEnd`); the dots of the letter before keep its colour.
 * - The standalone tas-hīl dot letter (the word's `dot` ranges: tatweel + U+06EC) is
 *   shaped between ZWNJs, the tatweel not drawn, the dot scaled and centred between its neighbours' ink.
 */
import { fontGlyph, HAMZAH_JOIN, outlineBounds, parsePath, PAUSE_GROUP, pauseGroupGlyph, SIGN_GLYPH, SIGN_SHAPE, type FeatureRange, type Shaper } from "./shape.ts";
import { ruleColour, type Style } from "./style.ts";
import { fitMadina, type JustInfoOut } from "./justify.ts";
import type { RuleLabeller } from "./labels.ts";
import { lightLamAt, MADDAH } from "./madd.ts";
import { maddShape, type Shape } from "./madd_shapes.ts";
import { MARGIN_WORDS } from "./margin_words.ts";
import { clearOf, drawnPolys, outlineDist, outlinePoints, outlinePolys, pathCommands, type Pt } from "./outline.ts";

export { outlinePolys, type Pt };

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
type WordItem = Extract<Item, { t: "word" }>;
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
/** A word's pieces with its sajdah sign drawn empty: a sajdah of thanks (`thanks` on the item). */
export const thanksSign = (shaper: Shaper, ps: readonly Piece[]): Piece[] => {
  const g = shaper.glyphOf(SAJDAH_SIGN.codePointAt(0)!);
  return ps.map((p) => (p.g === g ? { ...p, g: SIGN_GLYPH.sajdahThanks } : p));
};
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
    name?: string }
  /** `role`: a bar's label, a legend entry's text, or a line number. */
  | { kind: "label"; x: number; y: number; text: string; size: number; colour: string; anchor: "start" | "middle" | "end"; font: string; role?: "bar" | "legend" | "line" }
  /** `under`: painted before the glyphs (a header's ground), else after them. */
  | { kind: "rect"; x: number; y: number; w: number; h: number; colour: string; under?: boolean }
  /** A closed polygon (a header's cartouche and stars), page px. `under`: as a rect's. */
  | { kind: "poly"; points: [number, number][]; fill: string | null; stroke: string | null; width: number; under?: boolean; slot?: string }
  /** A plain rule (the sajdah line), x1 < x2. */
  | { kind: "rule"; x1: number; x2: number; y: number; width: number; colour: string }
  | { kind: "frame"; x: number; y: number; w: number; h: number; colour: string; width: number };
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
/** How far into the page's own white beside its lines the margin of the quarters' words reaches, px: half of it. */
const borrowed = (G: Geometry, right: boolean) => (right ? G.marginRight : G.marginLeft) / 2;

/** A page 1040 px wide, 20 px margins, lines 2300 font units apart, baseline at 0.75. */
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
  /** A glyph set on its letter with no width of its own: a letter's dots (which share its `ch`), a vowel, a sign. */
  over?: true;
}

/** The dot's placing: gap to its neighbours, scale, height of its middle, and the least opening of its slot. */
export const DOT = { gap: 80, dotScale: 0.85, dotMid: 230, vowelGap: 50, minOpen: 0 } as const;
/** The standing dot (drawn as the diamond, `SIGN_FORMS`) kept `clear` units from the ink of every other letter, its
 *  marks too, by opening its slot further (`signFaults` asks 20). */
export const STAND_DOT = { clear: 25 } as const;
/** The vowels drawn below a standing dot (its letter's kasrah or kasratān, ٱلۡبِغَآـِ۬ and the rawm of هَٰٓؤُلَآءِ); the rest
 *  go above it. */
const LOW_VOWELS = new Set([0x0650, 0x064d]);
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
const MARK = /^\p{Mn}$/u;
const ZWNJ = "\u200c";
const TATWEEL = 0x0640, DOT_SIGN = 0x06ec;
/** The small high sīn (U+06DC), Abū Jaʿfar's sakt on the openings' letters: the font anchors it over a final alif or a
 *  sukūn (عِوَجَاۜ، بَلۡۜ) but not over a maddah or a bare letter (الٓمٓ، طه), where HarfBuzz leaves it at the pen on the
 *  baseline. `pieces` then sets each sīn over its own letter, as the Abū Jaʿfar print draws it (pp. 2, 235 at 500 dpi):
 *  centred on the letter's ink, `gap` units above the letter and its own marks (a maddah; not the pause sign), at
 *  `scale` of the font's size; every sīn of the word so, even one the font anchors (طه's hāʾ), so they match. Where a
 *  sīn would come within `clear` units of another glyph (a neighbour's sīn, maddah or body), the letters get room
 *  rather than the sign moving off its letter: a tatweel in the join between them (joined letters), else `step` units
 *  of space, repeated up to `tries` times. A pause sign stands left of them, its foot level with the highest sīn's and
 *  `pauseClear` units from any glyph at that height, past the word's end if need be. */
export const SAKT = { gap: 45, scale: 0.7, clear: 90, pauseClear: 120, step: 40, tries: 24 } as const;
const SMALL_SIN = 0x06dc, DAMMA = 0x064f;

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
const DAGGER = 0x0670, ALIF = 0x0627, IMALA = 0x065c, CGJ = "\u034f";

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
const WAW = 0x0648, ZERO = 0x0652;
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
function hamzahsUnder(shaper: Shaper, ps: P[], cps: readonly string[], letter: readonly number[]): void {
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
/** An imālah or taqlīl sign (U+065C; KFGQPC's U+06EA) of a letter other than an alif or a kashida, from the right of
 *  the word: lowered until its ink is `clear` units from all other ink of the word (by the outlines), by `drop` at most
 *  (the font sets a hamzah's sign on the rāʾ's tail before it, رٜءٜا, and its sign under a joined rāʾ, تَرٜءَا, touches
 *  the tail); where that is not enough, or another sign is within `apart` (`joined` where the letters between are joined), room is made on the line between its letter
 *  and the other's, 10 units at a time, so each sign stays under its own letter (Ḥamzah print p. 137: two low dots side
 *  by side). `signFaults` checks every such sign, and the standing dot's, against all ink and every other sign. */
export const IMALA_CLEAR = { on: true, clear: 10, drop: 220, apart: 150, joined: 40 };
/** The letters that do not join the next one: room can be made on the line after them without cutting a stroke. */
export const NO_JOIN = /[اأإآٱدذرزوؤء]/u;
const isImala = (c: string) => { const v = c.codePointAt(0); return v === IMALA || v === 0x06ea; };

/** The signs a dot stood for, drawn apart (ruled 2026-12-17 and 2026-12-24, decisions.md; outlines in shape.ts `SIGN_GLYPH`):
 *  - the eased hamzah (tas-hīl), for every rāwī, at a stop and in waṣl: a full diamond wherever the round dot was,
 *    U+06EC over an alif, a wāw or a small alif, on a kashida (the standing dot), under a yāʾ seat (drawn as U+065C,
 *    `easedYa`), and U+065C under a bare alif that carries no U+06EC (a kasr hamzah's tas-hīl, `DOT_BELOW`);
 *  - imālah kubrā: the font's full dot (U+065C; KFGQPC's U+06EA);
 *  - taqlīl (imālah ṣughrā): an empty dot, where the item's `taqlil` covers the sign.
 *  - ishmām and ikhtilās: an empty diamond over the letter. U+06EC on any letter that is no hamzah's seat is theirs (تَأۡمَ۬نَّا
 *    12:11:6, the one word whose text has it); every other place gets its sign from the rule (`overSigns`). Where a
 *  bare alif carries both U+06EC and U+065C (رٜاٜ۬ىٰ 53:11:5 at Ḥamzah's stop) the U+065C is the imālah. The forms are
 *  set on the shaped glyphs before any placement, so every rule measures the outline drawn. `on: false` draws the
 *  font's dots (the broken input of web/test/sign_forms.test.ts). */
export const SIGN_FORMS = { on: true };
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
/** U+06EC over this letter is an eased hamzah's: its seat (an alif, a wāw, a yāʾ, a kashida) or a small alif. */
const onSeat = (base: number, dagger: boolean) => dagger || base === ALIF || base === WAW || base === TATWEEL || base === 0x064a || base === ALIF_MAQSURA;
/** Code-point index → the `SIGN_GLYPH` it is drawn as (`SIGN_FORMS`). */
export function signForms(cps: readonly string[], letter: readonly number[], taqlil: readonly (readonly [number, number])[] = []): Map<number, number> {
  const out = new Map<number, number>();
  if (!SIGN_FORMS.on) return out;
  cps.forEach((c, j) => {
    const cp = c.codePointAt(0)!, b = letter.indexOf(letter[j]), bc = cps[b].codePointAt(0)!;
    if (j === b) return;
    const has = (v: number) => cps.some((m, k) => letter[k] === letter[j] && m.codePointAt(0) === v);
    if (cp === DOT_SIGN) {
      if (bc === 0x064a || bc === ALIF_MAQSURA) out.set(j, SIGN_GLYPH.diamondLow);
      else out.set(j, onSeat(bc, has(DAGGER)) ? SIGN_GLYPH.diamond : SIGN_GLYPH.diamondOpen);
    } else if (cp === IMALA && bc === ALIF && !has(DOT_SIGN)) out.set(j, SIGN_GLYPH.diamondLow);
    else if (isImala(c) && taqlil.some(([s, e]) => j >= s && j < e)) out.set(j, SIGN_GLYPH.ring);
  });
  return out;
}
/** An imālah rule's value read as taqlīl (data/statements: `taqlil`; the verb رأى's `taqlil_both`), and as imālah. */
const TAQLIL = /^taqlil(_|$)/u, IMALA_VALUE = /^(imala|taqlil)(_|$)/u;
/** Each imālah sign of the word (U+065C, U+06EA; not the eased hamzah's U+065C under a bare alif, `signForms`) → its
 *  value: that of the narrowest mark over it whose rule's value is an imālah's (`IMALA_VALUE`; another rule's mark over
 *  the same letter says nothing); with no such mark, the value of the word's own rules (`own`, the view's rules of its
 *  slot) where they give one imālah value: a rule marks only the letters its value reads unlike Ḥafṣ's (engine/src/page.rs),
 *  so Ḥafṣ's imālah of 11:41:6, and a rāwī who reads it as he does, has no mark. Undefined where neither gives a
 *  value (drawn as the full dot; web/test/sign_values.test.ts holds every pack sign to having one). */
export function signValues(it: Item, rules: ReadonlyMap<number, Pick<ViewRule, "wajh">>,
  own: readonly Pick<ViewRule, "wajh">[] = []): Map<number, string | undefined> {
  const out = new Map<number, string | undefined>();
  if (it.t !== "word" || it.text == null) return out;
  const cps = Array.from(it.text), letter = letterIndex(cps);
  const ownValues = [...new Set(own.map((r) => r.wajh).filter((w) => IMALA_VALUE.test(w)))];
  const whole = ownValues.length === 1 ? ownValues[0] : undefined;
  cps.forEach((c, j) => {
    if (!isImala(c)) return;
    const b = letter.indexOf(letter[j]);
    if (cps[b].codePointAt(0) === ALIF && c.codePointAt(0) === IMALA && !cps.some((m, k) => letter[k] === letter[j] && m.codePointAt(0) === DOT_SIGN)) return;
    let best: { n: number; wajh: string } | undefined;
    for (const m of it.marks ?? []) {
      const wajh = rules.get(m.rule)?.wajh;
      if (!wajh || !IMALA_VALUE.test(wajh)) continue;
      for (const [s, e] of m.cp) if (j >= s && j < e && (!best || e - s < best.n)) best = { n: e - s, wajh };
    }
    out.set(j, best?.wajh ?? whole);
  });
  return out;
}
/** The word's imālah signs read as taqlīl (`signValues`). From the value alone, so an option switched in the app, a stop
 *  form and a word with both kinds follow it. */
export function taqlilOf(it: Item, rules: ReadonlyMap<number, Pick<ViewRule, "wajh">>,
  own: readonly Pick<ViewRule, "wajh">[] = []): [number, number][] | undefined {
  if (it.t !== "word" || it.text == null) return undefined;
  const out: [number, number][] = [];
  for (const [j, wajh] of signValues(it, rules, own)) if (wajh && TAQLIL.test(wajh)) out.push([j, j + 1]);
  return out.length ? out : undefined;
}
/** The farsh features drawn as the empty diamond over their letter: what the letters cannot show. */
export const MIXED: ReadonlySet<string> = new Set(["ishmam", "ikhtilas"]);
/** The sakt before a hamzah (Ḥamzah's, and a reading beside the twenty): the rules, read `sakt`, drawn as the small sīn over
 *  the letter they stop on. */
export const SAKT_RULES: ReadonlySet<string> = new Set(["sakt_al", "sakt_mafsul", "sakt_mawsul"]);
const SAKIN = new Set([0x06e1, 0x0652]), FATHATAN = 0x064b;
// (the IndoPak spelling writes the hamzah on an alif as the alif with its vowel)
const HAMZAT = /^(?:[ءأإؤئآ]|.\p{Mn}*[\u0654\u0655]|ا\p{Mn}*[\u064b-\u0650\u0656\u0657\u0670])/u;
/** The code point of the letter a sakt is made on, -1 where its rule finds none. `sakt_al` (the article's lām, the yāʾ of شيء):
 *  the first letter with a sukūn right before a hamzah. `sakt_mawsul` (inside a word): the same letter. `sakt_mafsul`: the word's last, before a letter written and
 *  not read: a silent alif (2:14:8; the IndoPak script gives it no sign), or the alif or ى after a fatḥ tanwīn (2:126:7). */
export function saktLetter(cps: readonly string[], cat: string): number {
  const letter = letterIndex(cps), n = letter.length ? letter[letter.length - 1] + 1 : 0;
  const of = (k: number) => cps.filter((_, j) => letter[j] === k);
  if (cat === "sakt_al" || cat === "sakt_mawsul") {
    for (let k = 0; k + 1 < n; k++) if (of(k).some((c) => SAKIN.has(c.codePointAt(0)!)) && HAMZAT.test(of(k + 1).join(""))) return letter.indexOf(k);
    return -1;
  }
  const last = of(n - 1).map((c) => c.codePointAt(0)!), seat = last[0] === ALIF || last[0] === ALIF_MAQSURA;
  const silent = n > 1 && seat && !last.includes(FATHATAN) && of(n - 2).some((c) => SAKIN.has(c.codePointAt(0)!) || c.codePointAt(0) === FATHATAN);
  return n ? letter.indexOf(silent ? n - 2 : n - 1) : -1;
}
/** A tanwīn before a sākin, its nūn read with ḍammah: drawn as a small ḍammah on the tanwīn's strokes (`TANWIN_DAMM`). */
const TANWIN_RULE = "iltiqa_sakinayn_tanwin";
/** The code point of the word's tanwīn of fatḥ or kasr, -1 where it is written without one: at a stop, and where the IndoPak script
 *  writes the nūn before the next word (14:26:5), which has its own ḍammah there. */
export const tanwinAt = (cps: readonly string[]): number => cps.findLastIndex((c) => c === "\u064b" || c === "\u064d");
/** The font's glyphs among the signs over a letter: the small sīn, the ḍammah. */
export const overFont = (shaper: Pick<Shaper, "glyphOf">) => ({ sin: shaper.glyphOf(SMALL_SIN), damma: shaper.glyphOf(DAMMA) });
/** The signs drawn over a word's letters that its text does not write, from its rules: the glyph, the code point of its letter,
 *  and the rule. `ofWord`: the rules of the word's slot. Ishmām and ikhtilās stand on the letter their mark names (a
 *  word whose text writes the sign itself, 12:11:6, keeps the one it has); the sakt on `saktLetter`'s; the small ḍammah on the
 *  tanwīn itself (`tanwin`). */
export function overSigns(font: ReturnType<typeof overFont>, text: string, marks: readonly { rule: number; cp: [number, number][] }[], ofWord: readonly ViewRule[]): { g: number; at: number; rule: number; tanwin?: true }[] {
  if (!SIGN_FORMS.on) return [];
  const { sin, damma } = font, cps = Array.from(text), out: ReturnType<typeof overSigns> = [];
  for (const r of ofWord) {
    if (r.cat === TANWIN_RULE && r.wajh === "damm" && damma !== undefined) {
      const at = tanwinAt(cps);
      if (at >= 0) out.push({ g: damma, at, rule: r.id, tanwin: true });
    }
    if (SAKT_RULES.has(r.cat) && r.wajh === "sakt" && sin !== undefined) {
      const at = saktLetter(cps, r.cat);
      if (at >= 0) out.push({ g: sin, at, rule: r.id });
    }
    if (r.cat === "farsh_feature" && MIXED.has(r.wajh)) {
      const letter = letterIndex(cps);
      if ([...signForms(cps, letter).values()].includes(SIGN_GLYPH.diamondOpen)) continue;
      for (const [a] of marks.find((m) => m.rule === r.id)?.cp ?? []) out.push({ g: SIGN_GLYPH.diamondOpen, at: a, rule: r.id });
    }
  }
  return out;
}
/** The view with each word's `taqlil` set (`taqlilOf`); the view itself is not changed. */
export function withSignForms<V extends Pick<PageView, "lines" | "rules">>(view: V): V {
  const rules = new Map(view.rules.map((r) => [r.id, r]));
  const bySlot = new Map<string, ViewRule[]>();
  for (const r of view.rules) bySlot.set(r.slot, [...(bySlot.get(r.slot) ?? []), r]);
  return {
    ...view, lines: view.lines.map((l) => l.type !== "text" ? l : {
      ...l, items: l.items.map((it) => {
        const t = it.t === "word" ? taqlilOf(it, rules, bySlot.get(it.slot)) : undefined;
        return t ? { ...it, taqlil: t } : it;
      }),
    }),
  };
}
const HIGH_WAW = 0x08f3, HIGH_YA = 0x06e7, ALIF_MAQSURA = 0x0649;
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
function smallOf<Q extends { ch: number; g: number; letter: number }>(shaper: Pick<Shaper, "glyphOf">, ps: readonly Q[],
  cps: readonly string[], s: { base: number; small: number }): Q | undefined {
  const g = shaper.glyphOf(cps[s.small].codePointAt(0)!);
  const lt = ps.find((q) => q.ch === s.base)?.letter;
  return ps.find((q) => q.ch === s.small && q.g === g) ?? ps.find((q) => q.letter === lt && q.g === g) ??
    ps.find((q) => q.ch === s.small);
}

// Arabic joining types (Unicode ArabicShaping.txt), for the letters the spine and the engine write. Dual-joining
// (tatweel left out: here it is only the tas-hīl dot letter's, which joins nothing) and right-joining letters.
const DUAL_JOINING = /^[\u0626\u0628\u062a-\u062e\u0633-\u063a\u0641-\u0647\u0649\u064a\u066e\u066f\u0678-\u0687\u069a-\u06bf\u06c1\u06c2\u06cc\u06ce\u06d0\u06d1\u06fa-\u06fc\u06ff]$/u;
const RIGHT_JOINING = /^[\u0622-\u0625\u0627\u0629\u062f-\u0632\u0648\u0671-\u0673\u0675-\u0677\u0688-\u0699\u06c0\u06c3-\u06cb\u06cd\u06cf\u06d2\u06d3\u06d5\u06ee\u06ef]$/u;

/**
 * Code point index of a letter → the colour of the letter after it, where that letter is coloured otherwise and joins
 * it: the stroke into a letter is drawn by the glyph before it (DigitalKhatt's glyphs carry their exit stroke at their
 * left end, lengthened there by the kashida features), so a coloured letter's entry takes its colour from that glyph's
 * connector (`exitEnd`). Marks are skipped (they join nothing and break no join). An alif takes no stroke: its glyph
 * has its own foot, and the prints colour the alif alone (Abū Jaʿfar p247 تَاوِيلُ).
 */
const ALIF_LETTER = /^[\u0622\u0623\u0625\u0627\u0671]$/u;
export function joinColours(cps: readonly string[], colourAt: readonly (string | undefined)[]): Map<number, string> {
  const out = new Map<number, string>();
  let prev = -1;
  cps.forEach((c, i) => {
    if (MARK.test(c)) return;
    const col = colourAt[i];
    if (prev >= 0 && col !== undefined && col !== colourAt[prev] && DUAL_JOINING.test(cps[prev]) && !ALIF_LETTER.test(c) &&
      (DUAL_JOINING.test(c) || RIGHT_JOINING.test(c))) out.set(prev, col);
    prev = i;
  });
  return out;
}

// A glyph's left connector: the thin stroke on the baseline at its left end (the font's joining stroke is about 87
// units thick, its top at most ~125 units up where a kashida rises into the next letter). Measured on the outline: from
// the ink's left edge, while every vertical cut of the outline is at most JOIN_THICK thick (a body starts where the cut
// thickens: the medial hāʾ's loop at ~67 units, a kashida's tooth) and tops out at most
// JOIN_TOP, in JOIN_STEP steps; it ends at the last cut that is the stroke alone, so no sliver of the body (the tooth's
// tip leaning over the stroke, تَا) is taken with it. Cached per glyph id per shaper.
const JOIN_THICK = 100, JOIN_TOP = 130, JOIN_STEP = 2, JOIN_MIN = 20;
const exitCache = new WeakMap<object, Map<number, number>>();

/** Where glyph `g`'s left connector ends, font units in the glyph's own coordinates; 0 when it has none (its ink does
 *  not start at its origin, or no thin baseline stroke starts there). */
export function exitEnd(src: Pick<Shaper, "glyphCommands" | "inkBounds">, g: number): number {
  let m = exitCache.get(src);
  if (!m) exitCache.set(src, (m = new Map()));
  let v = m.get(g);
  if (v !== undefined) return v;
  v = 0;
  const [x0, , x1] = src.inkBounds(g);
  if (x1 > x0 && Math.abs(x0) <= 30) {
    const polys = outlinePolys(src.glyphCommands(g));
    let x = x0 + JOIN_STEP / 2;
    for (; x < x1; x += JOIN_STEP) {
      const [h, top] = verticalCut(polys, x);
      if (h <= 0 || h > JOIN_THICK || top > JOIN_TOP) break;
    }
    x -= JOIN_STEP;
    if (x - x0 >= JOIN_MIN) v = Math.min(x, x1);
  }
  m.set(g, v);
  return v;
}

/** A toothed letter before a final yāʾ (نِي): the font draws the yāʾ's head with the tooth's glyph, down its left side
 *  and under it. Where that head ends (the tooth's tip), font units; 0 where the glyph is no such one. The prints colour
 *  the head with the yāʾ (Abū Jaʿfar p236 يَٰبُنَيِّ). */
const TOOTH = /^[\u0626\u0628\u062a\u062b\u0646\u064a\u0649]$/u, FINAL_YA = /^[\u0626\u0649\u064a]$/u, HEAD_BELOW = -60;
export function yaHeadEnd(src: Pick<Shaper, "glyphCommands" | "inkBounds">, g: number): number {
  const [x0, y0, x1] = src.inkBounds(g);
  if (Math.abs(x0) > 30 || y0 > HEAD_BELOW) return 0;
  const tip = outlinePolys(src.glyphCommands(g)).flat().reduce((a, b) => (b[1] > a[1] ? b : a));
  return tip[0] < x1 ? tip[0] : 0;
}

/** The outline's total ink height on the vertical line at x (even-odd) and its highest point there. */
export function verticalCut(polys: readonly Pt[][], x: number): [h: number, top: number] {
  const ys: number[] = [];
  for (const p of polys) {
    for (let i = 0; i < p.length; i++) {
      const [ax, ay] = p[i], [bx, by] = p[(i + 1) % p.length];
      if ((ax <= x && x < bx) || (bx <= x && x < ax)) ys.push(ay + (by - ay) * (x - ax) / (bx - ax));
    }
  }
  ys.sort((a, b) => a - b);
  let h = 0;
  for (let i = 0; i + 1 < ys.length; i += 2) h += ys[i + 1] - ys[i];
  return [h, ys.length ? ys[ys.length - 1] : -Infinity];
}

const stemCache = new WeakMap<object, Map<number, [number, number, number]>>();
/** A stem's head (an alif's): the x span of its ink across the height 85% of its top (under the slanted cut of its
 *  tip), and the top. */
export function stemHead(src: Pick<Shaper, "glyphCommands" | "inkBounds">, g: number): [number, number, number] {
  let m = stemCache.get(src);
  if (!m) stemCache.set(src, (m = new Map()));
  const hit = m.get(g);
  if (hit) return hit;
  const polys = outlinePolys(src.glyphCommands(g)), [x0, , x1, y1] = src.inkBounds(g);
  let a = Infinity, b = -Infinity;
  const yc = 0.85 * y1;
  for (let x = x0; x <= x1; x += 2) {
    const ys: number[] = [];
    for (const p of polys) for (let i = 0; i < p.length; i++) {
      const [ax, ay] = p[i], [bx, by] = p[(i + 1) % p.length];
      if ((ax <= x && x < bx) || (bx <= x && x < ax)) ys.push(ay + (by - ay) * (x - ax) / (bx - ax));
    }
    ys.sort((u, v) => u - v);
    for (let i = 0; i + 1 < ys.length; i += 2) if (ys[i] <= yc && ys[i + 1] >= yc) { a = Math.min(a, x); b = Math.max(b, x); }
  }
  const out: [number, number, number] = a <= b ? [a, b, y1] : [x0, x1, y1];
  m.set(g, out);
  return out;
}
const headCache = new WeakMap<object, Map<number, [number, number]>>();
/** The x span of a wāw glyph's head: where its outline reaches above 55% of its ink's top (its own units). */
export function wawHead(src: Pick<Shaper, "glyphCommands" | "inkBounds">, g: number): [number, number] {
  let m = headCache.get(src);
  if (!m) headCache.set(src, (m = new Map()));
  const hit = m.get(g);
  if (hit) return hit;
  const polys = outlinePolys(src.glyphCommands(g)), [x0, , x1, y1] = src.inkBounds(g);
  let a = Infinity, b = -Infinity;
  for (let x = x0; x <= x1; x += 4) if (verticalCut(polys, x)[1] >= 0.55 * y1) { a = Math.min(a, x); b = Math.max(b, x); }
  const out: [number, number] = a <= b ? [a, b] : [x0, x1];
  m.set(g, out);
  return out;
}

/** Whether glyph piece `q`'s ink reaches into the rectangle [X0, X1] × [Y0, Y1] (word units, y up), by its outline. */
export function inkMeets(src: Pick<Shaper, "glyphCommands" | "inkBounds">, q: { g: number; x: number; y: number; scale?: number },
  X0: number, X1: number, Y0: number, Y1: number): boolean {
  const sc = q.scale ?? 1, [gx0, gy0, gx1, gy1] = src.inkBounds(q.g);
  const x0 = Math.max((X0 - q.x) / sc, gx0), x1 = Math.min((X1 - q.x) / sc, gx1), y0 = (Y0 - q.y) / sc, y1 = (Y1 - q.y) / sc;
  if (x0 > x1 || gy1 <= y0 || gy0 >= y1) return false;
  let m = profileCache.get(src);
  if (!m) profileCache.set(src, (m = new Map()));
  let polys = m.get(q.g);
  if (!polys) m.set(q.g, (polys = outlinePolys(src.glyphCommands(q.g))));
  for (let x = x0; ; x = Math.min(x + 5, x1)) {
    const ys: number[] = [];
    for (const p of polys) for (let i = 0; i < p.length; i++) {
      const [ax, ay] = p[i], [bx, by] = p[(i + 1) % p.length];
      if ((ax <= x && x < bx) || (bx <= x && x < ax)) ys.push(ay + (by - ay) * (x - ax) / (bx - ax));
    }
    ys.sort((u, v) => u - v);
    for (let i = 0; i + 1 < ys.length; i += 2) if (ys[i] < y1 && ys[i + 1] > y0) return true;
    if (x >= x1) return false;
  }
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
function placeOnHamzah(shaper: Shaper, ps: P[], cps: readonly string[], letter: readonly number[], o: P, b: P, lt: number): number {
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

/** Letter index per code point: a base and the marks (category Mn) after it (mushaf_core.text.clusters). */
export function letterIndex(cps: readonly string[]): number[] {
  const out: number[] = [];
  let k = -1;
  for (const c of cps) {
    if (!(MARK.test(c) && k >= 0)) k++;
    out.push(k);
  }
  return out;
}

export type P = { g: number; x: number; y: number; letter: number; ax: number; ch: number; free?: boolean; scale?: number;
  kash?: boolean };
const PAUSE = /^[\u06d6-\u06db]$/u;
const profileCache = new WeakMap<object, Map<number, Pt[][]>>();
/** The highest ink of glyph `g` over [xa, xb], its own units (sampled on the outline). */
function inkTop(src: Pick<Shaper, "glyphCommands" | "inkBounds">, g: number, xa: number, xb: number): number {
  let m = profileCache.get(src);
  if (!m) profileCache.set(src, (m = new Map()));
  let polys = m.get(g);
  if (!polys) m.set(g, (polys = outlinePolys(src.glyphCommands(g))));
  const [x0, , x1] = src.inkBounds(g);
  const a = Math.max(xa, x0), b = Math.min(xb, x1);
  let top = -Infinity;
  for (let x = a; x <= b; x += 10) top = Math.max(top, verticalCut(polys, x)[1]);
  if (a <= b) top = Math.max(top, verticalCut(polys, b)[1]);
  return top;
}

/** The first sīn (in reading order) within `C` units of another glyph (not its own letter's, nor a pause sign: those
 *  are set clear of the signs), and that glyph: a base by its outline's top under the sīn, a mark by its box. */
export function saktHit(shaper: Pick<Shaper, "glyphCommands" | "inkBounds">, ps: readonly P[], sins: readonly P[], k: number,
  C: number, pause: (q: P) => boolean): { q: P; o: P } | undefined {
  for (const q of [...sins].sort((a, b) => a.letter - b.letter)) {
    const [sx0, sy0, sx1, sy1] = shaper.inkBounds(q.g).map((v) => v * (q.scale ?? k));
    const X0 = q.x + sx0 - C, X1 = q.x + sx1 + C, Y0 = q.y + sy0 - C, Y1 = q.y + sy1 + C;
    for (const o of ps) {
      if (o === q || o.kash || pause(o) || o.letter === q.letter) continue;
      const sc = o.scale ?? 1;
      const [ox0, oy0, ox1, oy1] = shaper.inkBounds(o.g).map((v) => v * sc);
      if (o.x + ox1 <= X0 || o.x + ox0 >= X1 || o.y + oy0 >= Y1) continue;
      const top = o.ax > 0 && sc === 1 ? o.y + inkTop(shaper, o.g, X0 - o.x, X1 - o.x) : o.y + oy1;
      if (top > Y0) return { q, o };
    }
  }
  return undefined;
}

/** A word's drawn sakt signs checked (web/test/sakt_sign.test.ts): every small sīn the word's pieces carry at `SAKT.scale`
 *  must stand over its own letter (centred on the letter's tallest glyph, its body: not its dots) and keep `clear` (`min`) units from every mark
 *  of another letter and every pause sign, boxes measured. Returns what fails, else null. */
export function saktFault(shaper: Pick<Shaper, "inkBounds" | "glyphOf">, text: string, ps: readonly Piece[],
  min = SAKT.clear - 0.5): string | null {
  const cps = Array.from(text);
  const sinG = shaper.glyphOf(SMALL_SIN), tw = shaper.glyphOf(TATWEEL);
  const sins = ps.filter((q) => q.g === sinG && q.scale !== 1);
  const box = (q: Piece) => { const [a, b, c, d] = shaper.inkBounds(q.g); return [q.x + a * q.scale, q.y + b * q.scale, q.x + c * q.scale, q.y + d * q.scale]; };
  for (const q of sins) {
    const [x0, y0, x1, y1] = box(q);
    const own = ps.filter((o) => o.letter === q.letter && o.g !== sinG && o.g !== tw && !MARK.test(cps[o.ch]));
    const base = own.reduce<Piece | undefined>((m, o) => (!m || box(o)[3] - box(o)[1] > box(m)[3] - box(m)[1] ? o : m), undefined);
    if (base) {
      const [b0, , b1] = box(base);
      if (Math.abs((x0 + x1) / 2 - (b0 + b1) / 2) > 1) return `${text}: the sīn of letter ${q.letter} is off its letter`;
    }
    for (const o of ps) {
      if (o === q || !MARK.test(cps[o.ch]) || (o.letter === q.letter && !PAUSE.test(cps[o.ch]))) continue;
      const [a0, b0, a1, b1] = box(o);
      const dx = Math.max(a0 - x1, x0 - a1), dy = Math.max(b0 - y1, y0 - b1);
      if (Math.max(dx, dy) < min) return `${text}: the sīn of letter ${q.letter} within ${Math.round(Math.max(dx, dy))} units of ${cps[o.ch]} (letter ${o.letter})`;
    }
  }
  return null;
}

/** A word's small alif with the tas-hīl dot as drawn (SEAT), checked: on an alif, the dot above the alif (its ink's
 *  centre over the alif's ink) and the small alif after it (left of the alif's ink); on another letter, the small alif's
 *  foot on the line and the dot above it, centred; the dot overlapping no other glyph's box. Returns what fails, else
 *  null. */
export function seatFault(shaper: Pick<Shaper, "inkBounds">, text: string, ps: readonly Piece[]): string | null {
  const cps = Array.from(text);
  const box = (q: Piece) => { const [a, b, c, d] = shaper.inkBounds(q.g); return [q.x + a * q.scale, q.y + b * q.scale, q.x + c * q.scale, q.y + d * q.scale]; };
  for (const [lt, s] of seatLetters(cps, letterIndex(cps))) {
    const dot = ps.find((q) => q.ch === s.dot), dagger = ps.find((q) => q.ch === s.dagger);
    const onAlif = cps[s.base].codePointAt(0) === ALIF;
    const seat = onAlif ? ps.find((q) => q.ch === s.base) : dagger;
    if (!dot || !dagger || !seat) return `${text}: letter ${lt} lacks its dot, small alif or seat`;
    const [d0, e0, d1] = box(dot), [s0, t0, s1, t1] = box(seat);
    if (e0 < t1) return `${text}: the dot of letter ${lt} is not above its ${onAlif ? "alif" : "small alif"}`;
    if ((d0 + d1) / 2 < s0 || (d0 + d1) / 2 > s1) return `${text}: the dot of letter ${lt} is off its ${onAlif ? "alif" : "small alif"}`;
    if (onAlif && box(dagger)[2] > s0 + 1) return `${text}: the small alif of letter ${lt} is not after its alif`;
    if (!onAlif && Math.abs(t0) > 1) return `${text}: the small alif of letter ${lt} is not on the line`;
    for (const o of ps) {
      if (o === dot) continue;
      const [a0, b0, a1, b1] = box(o);
      if (a1 > d0 && a0 < box(dot)[2] && b1 > e0 && b0 < box(dot)[3]) return `${text}: the dot of letter ${lt} overlaps glyph ${o.g}`;
    }
  }
  return null;
}

/** A word's tas-hīl dots on a wāw as drawn (on the hamzah's place, HAMZAH_PLACE), checked by `signFaults`: above the
 *  wāw, within `near` of where the font sets ؤ's hamzah, no other ink within 20 units. Returns the first fault, else null. */
export function wawFault(shaper: Pick<Shaper, "inkBounds" | "glyphCommands" | "glyphOf" | "shapeWord">, text: string, ps: readonly Piece[]): string | null {
  const cps = Array.from(text), only = new Set(wawDots(cps, letterIndex(cps)).map((s) => s.dot));
  return signFaults(shaper, text, ps, 20, only)[0]?.fault ?? null;
}

/** A word's small letters over kept seats as drawn (HAMZAH_PLACE), checked the same way. */
export function seatSmallFault(shaper: Pick<Shaper, "inkBounds" | "glyphCommands" | "glyphOf" | "shapeWord">, text: string, ps: readonly Piece[]): string | null {
  const cps = Array.from(text), only = new Set(seatSmalls(cps, letterIndex(cps)).map((s) => s.small));
  return signFaults(shaper, text, ps, 20, only)[0]?.fault ?? null;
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
/** Each sign of `signsAt` as drawn: on its side of its letter's glyph (above: its ink's bottom over the letter's top;
 *  below: its top under the letter's foot, the baseline for a yāʾ's tooth) and no other glyph's ink within `clear` (by
 *  the outlines). Returns the faults, each with its kind. */
export function signFaults(shaper: Pick<Shaper, "inkBounds" | "glyphCommands" | "glyphOf" | "shapeWord">, text: string, ps: readonly Piece[],
  clear = 20, only?: ReadonlySet<number>): { kind: string; fault: string }[] {
  const cps = Array.from(text), letter = letterIndex(cps), out: { kind: string; fault: string }[] = [];
  const box = (q: Piece) => { const [a, b, c, d] = shaper.inkBounds(q.g); return [q.x + a * q.scale, q.y + b * q.scale, q.x + c * q.scale, q.y + d * q.scale]; };
  for (const s of signsAt(cps, letter)) {
    if (only && !only.has(s.sign)) continue;
    const g = s.kind.startsWith("tas-hīl dot / yāʾ") ? shaper.glyphOf(IMALA) : shaper.glyphOf(cps[s.sign].codePointAt(0)!);
    // (its own glyph: a ZWNJ around a standing dot maps to the dot's code point too, and draws nothing)
    const inked = (q: Piece) => { const [a0, b0, a1, b1] = shaper.inkBounds(q.g); return a1 > a0 && b1 > b0; };
    // (a sign drawn as an outline of our own, SIGN_FORMS, is found by the font's glyph it stands in for)
    const fg = (q: Piece) => fontGlyph(shaper, q.g);
    const o = s.kind.startsWith("imālah sign") ? ps.find((q) => q.letter === letter[s.sign] && fg(q) === shaper.glyphOf(IMALA)) :
      ps.find((q) => q.ch === s.sign && fg(q) === g) ?? ps.find((q) => q.ch === s.sign && inked(q)) ??
      ps.find((q) => q.letter === letter[s.sign] && fg(q) === g);
    const b = ps.find((q) => q.ch === s.base && q !== o);
    if (!o && b && s.kind.endsWith("/ kashida")) continue;   // ـٰ: the font draws the small alif alone, on the line, as its base
    if (!o && cps.some((m, k) => letter[k] === letter[s.sign] && m === "\u0653")) continue;   // ٰٓ: one glyph, the font's
    if (o && s.kind.startsWith("imālah sign")) {   // (its letter's glyph may be a kashida's slot: not needed)
      const [x0, y0, x1, y1] = box(o);
      // IMALA_CLEAR: clear of all other ink, apart from every other sign
      const C = IMALA_CLEAR.clear - 1, A = IMALA_CLEAR.apart - 1, ig = shaper.glyphOf(IMALA);
      const hit = ps.find((q) => q !== o && fg(q) !== ig && inkMeets(shaper, q, x0 - C, x1 + C, y0 - C, y1 + C));
      if (hit) out.push({ kind: s.kind, fault: `${text}: within ${C + 1} of ${hit.letter === letter[s.sign] ? "its letter's" : "another letter's"} ink` });
      for (const v of ps) {
        if (v === o || fg(v) !== ig) continue;
        const D = NO_JOIN.test(cps[letter.indexOf(Math.min(v.letter, letter[s.sign]))]) ? A : IMALA_CLEAR.joined - 1;
        if (inkMeets(shaper, v, x0 - D, x1 + D, y0 - D, y1 + D)) { out.push({ kind: s.kind, fault: `${text}: within ${D} of another imālah sign` }); break; }
      }
      continue;
    }
    if (!o || !b) { out.push({ kind: s.kind, fault: `${text}: no sign or no letter` }); continue; }
    const [x0, y0, x1, y1] = box(o);
    // the letter's ink in the sign's columns: none may reach above the sign's foot (above), below its top (below)
    if (s.kind === "tas-hīl dot / kashida")   // the standing dot's vowel: a kasrah wholly below it, any other wholly above
      for (const v of ps) {
        const vc = cps[v.ch]?.codePointAt(0) ?? 0;
        if (v === o || v.letter !== letter[s.sign] || vc < 0x064b || vc > 0x0650) continue;
        const [, vy0, , vy1] = box(v);
        if (LOW_VOWELS.has(vc) ? vy1 >= y0 : vy0 <= y1) out.push({ kind: s.kind, fault: `${text}: its vowel on the wrong side of the dot` });
      }
    // al-lāʾī's (JOINED_DOT): a drawn kashida under the dot from the yāʾ to the lām, the dot's vowel under the stroke
    if (s.kind === "tas-hīl dot / kashida" && joinedDots(cps, letter).has(letter[s.sign])) {
      const lt = letter[s.sign], stroke = ps.filter((q) => q.letter === lt && fg(q) === shaper.glyphOf(TATWEEL) && inked(q)).map(box);
      const yaa = ps.filter((q) => q.letter === lt + 1 && !q.over && inked(q)).map(box), lam = ps.filter((q) => q.letter === lt - 1 && !q.over && inked(q)).map(box);
      const mid = (x0 + x1) / 2, under = stroke.find(([a, , c, d]) => a < mid && c > mid && d < y0);
      if (!under || !yaa.some((q) => q[2] >= under[0] - 1) || !lam.some((q) => q[0] <= under[2] + 1)) out.push({ kind: s.kind, fault: `${text}: no kashida under the dot joining the lām to the yāʾ` });
      else for (const v of ps) if (LOW_VOWELS.has(cps[v.ch]?.codePointAt(0) ?? 0) && v.letter === lt && box(v)[3] >= under[1])
        out.push({ kind: s.kind, fault: `${text}: its vowel not under the kashida` });
    }
    if (s.kind === "tas-hīl dot / kashida")   // its imālah sign: under it, `clear` units below its ink at least
      for (const v of ps) {
        if (v === o || v.letter !== letter[s.sign] || cps[v.ch]?.codePointAt(0) !== 0x065c) continue;
        const [, , , vy1] = box(v);
        if (vy1 > y0 - clear) out.push({ kind: s.kind, fault: `${text}: its imālah sign not clear under the dot` });
      }
    // a sign for a hamzah on its kept seat (HAMZAH_PLACE): within `near` of where the font sets the full hamzah
    if (/^(tas-hīl dot \/ (alif|wāw)|small (wāw|yāʾ) \/ .*)$/u.test(s.kind)) {
      const hz = fullHamzah(shaper, cps, letter, letter[s.base]);
      if (hz) {
        const [, , bx1] = shaper.inkBounds(b.g);
        const hx = hz.g === b.g ? b.x + hz.cx : b.x + bx1 - (shaper.inkBounds(hz.g)[2] - hz.cx), hy = b.y + hz.cy;
        const d = Math.hypot((x0 + x1) / 2 - hx, (y0 + y1) / 2 - hy);
        if (d > HAMZAH_PLACE.near) out.push({ kind: s.kind, fault: `${text}: ${Math.round(d)} units from the hamzah's place` });
      }
    }
    if (s.side === "above" && inkMeets(shaper, b, x0, x1, y0 + 1, 1e6)) out.push({ kind: s.kind, fault: `${text}: not above its letter` });
    if (s.side === "below" && (inkMeets(shaper, b, x0, x1, -1e6, y1 - 1) || (s.kind.includes("yāʾ") && y1 > b.y + 1)))
      out.push({ kind: s.kind, fault: `${text}: not below its letter` });
    // (a small alif or round zero the font sets among its own letter's marks, a yāʾ's shaddah and fatḥah: the font's
    // stacking, not measured)
    const own = s.kind.startsWith("small alif / yāʾ") || s.kind.startsWith("round zero");
    for (const q of ps) {
      if (q === o || q === b || (own && q.letter === letter[s.sign])) continue;
      if (inkMeets(shaper, q, x0 - clear, x1 + clear, y0 - clear, y1 + clear)) { out.push({ kind: s.kind, fault: `${text}: within ${clear} of glyph ${q.g}` }); break; }
    }
  }
  return out;
}

/** Abū Jaʿfar's sakt signs (SAKT): every small sīn of the word over its own letter, and room between letters where a
 *  sīn would come within `clear` of another glyph. `shapeWith(kash)` shapes the word with tatweels after some letters. */
function placeSakt(shaper: Shaper, sinG: number, cps: readonly string[], letter: readonly number[],
  shapeWith: (kash: ReadonlyMap<number, number>) => { ps: P[]; x: number }): { ps: P[]; x: number } {
  const k = SAKT.scale, C = SAKT.clear;
  const [sx0, sy0, sx1, sy1] = shaper.inkBounds(sinG).map((v) => v * k);
  const kash = new Map<number, number>(), room = new Map<number, number>();
  const nLetters = letter.length ? letter[letter.length - 1] + 1 : 0;
  const baseOf = (lt: number) => cps[letter.indexOf(lt)];
  const joins = (lt: number) => lt + 1 < nLetters && DUAL_JOINING.test(baseOf(lt)) &&
    (DUAL_JOINING.test(baseOf(lt + 1)) || RIGHT_JOINING.test(baseOf(lt + 1)));
  const pause = (q: P) => PAUSE.test(cps[q.ch]);
  let ps: P[] = [], x = 0;
  for (let t = 0; ; t++) {
    ({ ps, x } = shapeWith(kash));
    // space after letter j moves letters 0..j (right of it) rightwards
    for (const q of ps) for (const [j, v] of room) if (j >= q.letter) q.x += v;
    for (const v of room.values()) x += v;
    // each sīn over its own letter: centred on the base's ink, above the letter and its own marks
    const sins = ps.filter((q) => q.g === sinG);
    for (const q of sins) {
      const mine = ps.filter((o) => o.letter === q.letter && o.g !== sinG && !o.kash && !pause(o));
      const base = mine.find((o) => o.ax > 0) ?? mine[mine.length - 1];
      if (!base) continue;
      const [bx0, , bx1] = shaper.inkBounds(base.g);
      q.scale = k;
      q.x = base.x + (bx0 + bx1) / 2 - (sx0 + sx1) / 2;
      q.y = Math.max(...mine.map((o) => o.y + shaper.inkBounds(o.g)[3])) + SAKT.gap - sy0;
    }
    // a pause sign stands left of the signs, its foot level with the highest sīn's (as the print sets ج after الٓرۜ،
    // صٓۜ، طسٓۜ), clear of every glyph at that height; the word widens on its left if it passes the word's end
    const pauses = ps.filter(pause);
    if (pauses.length && sins.length) {
      const foot = Math.max(...sins.map((q) => q.y + sy0));
      const box = (r: P) => shaper.inkBounds(r.g).map((v) => v * (r.scale ?? 1));
      for (const o of pauses) {
        const [, oy0, , oy1] = box(o);
        o.y = foot - oy0;
        const Y0 = o.y + oy0 - SAKT.pauseClear, Y1 = o.y + oy1 + SAKT.pauseClear;
        const near = ps.filter((r) => !pause(r) && !r.kash && r.y + box(r)[3] > Y0 && r.y + box(r)[1] < Y1);
        const left = Math.min(...(near.length ? near : ps.filter((r) => !pause(r))).map((r) => r.x + box(r)[0]));
        o.x = left - SAKT.pauseClear - box(o)[2];
      }
      const under = -Math.min(0, ...pauses.map((o) => o.x + box(o)[0]));
      if (under > 0) { for (const r of ps) r.x += under; x += under; }
    }
    const hit = saktHit(shaper, ps, sins, k, C, pause);
    if (!hit || t === SAKT.tries) break;  // (left as it is after `tries`: no word of the Qurʾān needs as many)
    const { q, o } = hit;
    const j = Math.min(q.letter, o.letter);
    if (joins(j)) kash.set(j, (kash.get(j) ?? 0) + 1);
    else room.set(j, (room.get(j) ?? 0) + SAKT.step);
  }
  return { ps, x };
}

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

/** The kasrah and low mīm of an iqlāb on a word's last jīm, ḥāʾ or khāʾ (زَوۡجِۭ 22:5:68, لَمۡحِۭ 54:50:5, إِصۡلَٰحِۭ 4:114:14)
 *  stand under the whole letter, as the font writes the pair under another: the kasrah `gap` font units under the letter's
 *  foot, centred on the bottom of its bowl, the mīm from it as under a bāʾ. The letter's dot stands where it does with no mark
 *  under it (the font lifts it to make room in the bowl). The maintainer's ruling on the look, the same in both scripts (the
 *  IndoPak script writes the vowel as kasratan).
 *  `on: false`: the font's places, in the bowl (the broken input of web/test/bowl_iqlab.test.ts). */
export const BOWL_IQLAB = { on: true, gap: 50 };
const BOWL_LETTER = /^[\u062c-\u062e]$/u;
function underBowl(shaper: Shaper, cps: readonly string[], ps: Piece[]): void {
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
const STACKED = /\u0640\u06ec\u0640(?:\u0653\u0670|\u0670\u0653?)\u0648/u;   // (the two marks in either order)
function stackOnDot(shaper: Pick<Shaper, "inkBounds" | "glyphOf">, cps: readonly string[], ps: Piece[]): number[] {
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

/** A piece's outline where it stands (word units, y up). */
function piecePolys(shaper: Pick<Shaper, "glyphCommands">, p: Piece, x = p.x, y = p.y): Pt[][] {
  let m = profileCache.get(shaper);
  if (!m) profileCache.set(shaper, (m = new Map()));
  let polys = m.get(p.g);
  if (!polys) m.set(p.g, (polys = outlinePolys(shaper.glyphCommands(p.g))));
  return polys.map((c) => c.map(([u, v]): Pt => [x + u * p.scale, y + v * p.scale]));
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
function clearMarks(shaper: Shaper, cps: readonly string[], ps: Piece[], held: readonly number[] = []): void {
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

const it0Of = (run: Run): WordItem | undefined => {
  const it = run.source ?? run.item;
  return it.t === "word" ? it : undefined;
};

/** No justification: natural spacing (the font's space, or a pause sign's floor), right-aligned (centred when the
 *  line is). */
export const fitNatural: FitLine = (runs, { space, target, naturalWidth: nat, centred }) =>
  ({ runs, gaps: runs.slice(0, -1).map((r) => Math.max(space, r.gapMin ?? 0)), start: centred ? (target - nat) / 2 : 0 });


export interface LayoutOptions {
  style: Style;
  geometry: Geometry;
  /** Draw rule colours, bars and the legend (default true). */
  marks?: boolean;
  fitLine?: FitLine;
  /** Draw the legend under the page (default true); false: `DrawList.legend` still lists it (the demo writes it as HTML). */
  legend?: boolean;
  /** The words for a rule (src/labels.ts `catalogueLabeller`): the legend's entries and a bar's `name`; none: the
   *  legend lists no rules and bars have no name. */
  label?: RuleLabeller;
  /** Draw the view's rukūʿ marks (default false): the small ع in the text, and the margin stack when the geometry has
   *  an `outer` margin. */
  ruku?: boolean;
  /** Words written sideways in the margin's `Geometry.quarterCol`, by the slot of the word whose line each stands beside (the word
   *  before a quarter of the juzʾ: src/juzquarters.ts `marginWords`). */
  quarterWords?: ReadonlyMap<string, string>;
  /** Where the pause signs go (default: the fit's `pause`, else "gap"). */
  pause?: PauseMode;
  /** The madd signs (src/madd.ts, src/madd_reader.ts; none unless asked): a word's `maddB` maddahs are drawn as the ṭūl
   *  sign (`tulShape`), and a maddah on a letter with a sukūn is set clear of it. */
  maddSign?: boolean;
  /** Draw the squares under the letters a word's `thick` and `thin` name (default false). */
  squares?: boolean;
  /** Rules of these categories get no bar (the madd signs show the madd kinds' lengths). */
  noBars?: ReadonlySet<string>;
}

/** A maddah on a letter with a sukūn (a līn before a hamzah: شَيۡءٖ), either form: its foot this many font units above the
 *  sukūn's top, as the printed muṣḥaf of Warsh sets it (p. 4, 2:20). The Madinah text never has the two together, so its font
 *  does not place them; the IndoPak font does (اَنِّيْٓ), and its place is kept. */
export const MADD_OVER_SUKUN = 88;
/** Font units a ṭūl sign keeps from the other ink of its word (the next where no place in reach has the first), and the
 *  steps and the furthest it is moved for them. */
const TUL_CLEAR = [20, 14, 8], TUL_STEP = 12, TUL_REACH = 156;
/** An ordinary maddah is moved the same way where it comes nearer than the ṭūl sign's clearance to other ink: the short form
 *  that stands for the length in the IndoPak script, where the font has room for its long one alone (18:98:11, 37:31:6), and
 *  the few places where the font's own room is less. Where no place of the search's 12-unit
 *  steps has that clearance, either sign takes one between the steps if it is within `TUL_NEAR` of where the steps left it
 *  (up, aside or a little down): most need 2 to 12 units. `on: false`: an ordinary maddah stays down to 10 units from ink
 *  and no place between the steps is looked for (the broken input of web/test/madd_lengths.test.ts). */
export const MADD_CLEARED = { on: true };
const maddahNear = () => (MADD_CLEARED.on ? TUL_CLEAR[0] : 10);
const TUL_NEAR = 48, TUL_FINE = 2;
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
function smallUnder(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, run: readonly Piece[], m: Piece, cps: readonly string[]): Piece | undefined {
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
function pointsOf(shaper: Pick<Shaper, "glyphCommands">, sign: DrawGlyph): Pt[] {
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
function tulMove(shaper: Pick<Shaper, "glyphCommands">, sign: DrawGlyph, others: readonly DrawGlyph[], near = TUL_CLEAR[0], upOnly = false): [number, number] {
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
function clearOfLine(shaper: Pick<Shaper, "glyphCommands">, sign: DrawGlyph, line: readonly DrawGlyph[], [from, to]: readonly [number, number],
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
function liftDot(shaper: Pick<Shaper, "glyphCommands">, sign: DrawGlyph, word: readonly DrawGlyph[], near: number, upOnly: boolean): void {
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
const TUL_UNDER_PAUSE = 24;

/** The square under a lām with taghlīẓ (full) or a rāʾ with tarqīq (empty), font units: centred under its letter's ink and as
 *  high as `clear` from all ink of its line lets it stand, its top `top` under the baseline at the highest and its foot
 *  `foot` at the lowest (the bars under a word are at 620). Where the room is not under the letter's middle it goes up to
 *  `aside` to a side: the place that moves it least from the middle and from the line. */
export const SOUND_SIGN = { clear: 40, top: 70, foot: 590, aside: 160, step: 10 } as const;

/** Where a square's centre goes (line units: x from the page's left, y up from the baseline), under a letter whose ink is
 *  centred at `cx`; `ink`: the line's glyphs. null where no place in reach is clear. */
export function placeSquare(src: Pick<Shaper, "glyphCommands" | "inkBounds">, cx: number, ink: readonly { g: number; x: number; y: number; scale: number }[]): { x: number; y: number } | null {
  const S = SOUND_SIGN, h = SIGN_SHAPE.side / 2, C = S.clear;
  const near = ink.filter((q) => {
    const [a, , b] = src.inkBounds(q.g);
    return q.x + b * q.scale > cx - S.aside - h - C && q.x + a * q.scale < cx + S.aside + h + C;
  });
  let best: { x: number; y: number } | null = null, cost = Infinity;
  for (let d = 0; d <= S.aside; d += S.step) for (const x of d ? [cx + d, cx - d] : [cx]) {
    for (let y = -S.top - h; y - h >= -S.foot && d - y < cost; y -= S.step) {
      if (near.some((q) => inkMeets(src, q, x - h - C, x + h + C, y - h - C, y + h + C))) continue;
      best = { x, y }; cost = d - y;
    }
  }
  return best;
}

/** A sign over a letter that the text does not write (`overSigns`: the empty diamond, the small sīn), font units: centred over the
 *  letter's own highest mark, else over its ink, its foot `gap` above all of the letter; from there the least way up or
 *  aside that keeps it `clear` (the first that any place in reach has) from all ink of its line. The letters are never
 *  moved for it (the lines move apart where it needs them to: src/setting.ts). The sīn at the size of Abū Jaʿfar's (`SAKT`). */
export const OVER_SIGN = { gap: 40, clear: [40, 25, 12], pause: 25, reach: 400, step: 20 } as const;
const OVER_MOVES = (() => {
  const out: [number, number][] = [], S = OVER_SIGN;
  for (let up = 0; up <= S.reach; up += S.step) for (let x = -S.reach; x <= S.reach; x += S.step) if (Math.hypot(x, up) <= S.reach) out.push([x, up]);
  return out.sort((a, b) => Math.hypot(...a) - Math.hypot(...b) || b[1] - a[1] || b[0] - a[0]);
})();
/** Sets `sign` (its place not given yet) over the letter whose drawn glyphs are `own`, clear of `ink` (page px), its left edge not left
 *  of `from` (a pause sign after the word at a line's end keeps its distance). False where no place in reach is clear: it is then
 *  left right over its letter. */
export function placeOver(shaper: Pick<Shaper, "glyphCommands" | "inkBounds">, sign: DrawGlyph, own: readonly DrawGlyph[], ink: readonly DrawGlyph[], from = -Infinity): boolean {
  const s = sign.scale / (sign.g < 0x10000 ? SAKT.scale : 1), sx = sign.scale * (sign.sx ?? 1), [a, b, c] = shaper.inkBounds(sign.g);
  const box = (o: DrawGlyph) => { const [x0, , x1, y1] = shaper.inkBounds(o.g), k = o.scale * (o.sx ?? 1); return { cx: o.x + ((x0 + x1) / 2) * k, top: o.y - y1 * o.scale }; };
  const top = own.map(box).reduce((m, q) => (q.top < m.top ? q : m));
  sign.x = top.cx - ((a + c) / 2) * sx;
  sign.y = top.top - OVER_SIGN.gap * s + b * sign.scale;
  const R = (OVER_SIGN.reach + 700) * s;
  const by = ink.filter((o) => { const q = box(o); return Math.abs(q.cx - top.cx) < 2 * R && Math.abs(q.top - top.top) < 2 * R; });
  const near = by.filter((o) => o.mark !== "pause").flatMap((o) => drawnPolys(shaper, o));
  // (a pause sign by its whole box, as `pauseCollisions` reads it: the sign beside it, not in its crook)
  const whole = (o: DrawGlyph) => { const [x0, y0, x1, y1] = shaper.inkBounds(o.g), k = o.scale * (o.sx ?? 1); return [o.x + x0 * k, o.y - y1 * o.scale, o.x + x1 * k, o.y - y0 * o.scale]; };
  const [l, t, r, d] = whole(sign), pauses = by.filter((o) => o.mark === "pause").map(whole), min0 = OVER_SIGN.pause * s;
  const at = drawnPolys(shaper, sign).flatMap((p) => outlinePoints([p], 10 * s));
  const moves = OVER_MOVES.map(([x, up]) => [x * s, -up * s] as Pt)
    .filter(([x, y]) => (x === 0 || l + x >= from) && pauses.every((q) => Math.max(q[0] - r - x, l + x - q[2], q[1] - d - y, t + y - q[3]) >= min0));
  for (const min of OVER_SIGN.clear) {
    const m = clearOf(at, near, min * s, moves);
    if (m) { sign.x += m[0]; sign.y += m[1]; return true; }
  }
  return false;
}

/** Whether `sign`'s middle is beyond `pause`'s ink, on the side away from its word (to its left). */
export function pastPause(shaper: Pick<Shaper, "inkBounds">, sign: DrawGlyph, pause: DrawGlyph): boolean {
  const [a, , c] = shaper.inkBounds(sign.g), [p] = shaper.inkBounds(pause.g);
  return sign.x + ((a + c) / 2) * sign.scale * (sign.sx ?? 1) < pause.x + p * pause.scale * (pause.sx ?? 1);
}

/** The small ḍammah of a tanwīn before a sākin, as the prints set it (al-Kisāʾī's p. 86 and p. 264, their key p. 609): a ḍammah of
 *  `scale` on the upper of the tanwīn's two strokes, `gap` from it, font units. Over a letter the strokes stay. Under one it
 *  stands between the letter and the strokes, which go down with it, the least way (`reach` at most, `aside` to a side, which
 *  counts `sideways` times as far) that is `clear` of all other ink of the line, as `OVER_SIGN`. */
export const TANWIN_DAMM = { scale: 0.85, gap: 24, clear: OVER_SIGN.clear, reach: 640, aside: 160, sideways: 3, step: 20 } as const;
/** Sets `sign` on `tanwin`, the drawn glyph of its strokes, clear of `ink` (page px; `s` px a unit); `low`: the tanwīn is under its
 *  letter. False where no place in reach is clear: the strokes are then left where they were. */
export function placeDamma(shaper: Pick<Shaper, "glyphCommands" | "inkBounds">, sign: DrawGlyph, tanwin: DrawGlyph, low: boolean, ink: readonly DrawGlyph[], s: number): boolean {
  const T = TANWIN_DAMM, [a, b, c] = shaper.inkBounds(sign.g), [ta, , tc, td] = shaper.inkBounds(tanwin.g), tk = tanwin.scale * (tanwin.sx ?? 1);
  sign.x = tanwin.x + ((ta + tc) / 2) * tk - ((a + c) / 2) * sign.scale;
  sign.y = tanwin.y - td * tanwin.scale + b * sign.scale - T.gap * s;
  const points = (g: DrawGlyph) => drawnPolys(shaper, g).flatMap((p) => outlinePoints([p], 10 * s));
  // down onto the slope of the upper stroke
  const strokes = drawnPolys(shaper, tanwin), own = points(sign);
  let on = 0;
  while (on < td && clearOf(own, strokes, T.gap * s, [[0, (on + 4) * s]])) on += 4;
  sign.y += on * s;
  const at = points(sign), both = low ? [...at, ...points(tanwin)] : at;
  const box = (o: DrawGlyph) => { const [x0, y0, x1, y1] = shaper.inkBounds(o.g), k = o.scale * (o.sx ?? 1); return [o.x + x0 * k, o.y - y1 * o.scale, o.x + x1 * k, o.y - y0 * o.scale]; };
  const [l, t, r, d] = box(tanwin), R = (T.reach + 400) * s;
  const near = ink.filter((o) => { if (o === tanwin) return false; const q = box(o); return q[2] > l - R && q[0] < r + R && q[3] > t - R && q[1] < d + R; }).flatMap((o) => drawnPolys(shaper, o));
  const moves: Pt[] = [];
  for (let y = 0; y <= T.reach; y += T.step) for (let x = -T.aside; x <= T.aside; x += T.step) moves.push([x * s, (low ? y : -y) * s]);
  const far = ([x, y]: Pt) => Math.abs(x) * T.sideways + Math.abs(y);
  moves.sort((p, q) => far(p) - far(q) || q[0] - p[0]);
  // (over the letter the ḍammah moves alone, so not into its strokes)
  const free = low ? moves : moves.filter((m) => clearOf(at, strokes, (T.gap - 1) * s, [m]));
  for (const min of T.clear) {
    const m = clearOf(both, near, min * s, free);
    if (!m) continue;
    for (const g of low ? [sign, tanwin] : [sign]) { g.x += m[0]; g.y += m[1]; }
    return true;
  }
  return false;
}

/** The line under a letter (`Style.letterLine`), font units: `short` its least length (an alif's own ink is a third of it), its
 *  middle `gap` under all the word's ink over it and `level` under the baseline at the highest. */
export const LETTER_LINE = { short: 220, gap: 90, level: 240 } as const;
/** The lines under the letters any code point of which is `on`, neighbours as one: from `x0` to `x1` from the run's left, `y` under
 *  the baseline; `cp`: the first such code point. */
export function letterSpans(shaper: Pick<Shaper, "inkBounds">, run: Pick<Run, "text" | "pieces">, on: readonly boolean[]): { x0: number; x1: number; y: number; cp: number }[] {
  const cps = Array.from(run.text), letter = letterIndex(cps), out: { x0: number; x1: number; cp: number; last: number }[] = [];
  for (let j = 0; j < cps.length; j++) {
    if (!on[j] || out.at(-1)?.last === letter[j]) continue;
    const own = run.pieces.filter((p) => p.letter === letter[j]);
    const inkOf = (ps: readonly Piece[]) => ps.map((p) => { const [a, , b] = shaper.inkBounds(p.g); return [p.x + a * p.scale, p.x + b * p.scale]; }).filter(([a, b]) => b > a);
    // the letter's own ink, without its dots and signs; a letter that is a sign alone (the eased hamzah's diamond, 13:5:5; a small
    // alif on a kashida that is no glyph, 9:83:7): the sign's
    const ink = [own.filter((p) => !p.over && !MARK.test(cps[p.ch])), own.filter((p) => !p.over), own].map(inkOf).find((q) => q.length) ?? [];
    if (!ink.length) continue;
    let x0 = Math.min(...ink.map((q) => q[0])), x1 = Math.max(...ink.map((q) => q[1]));
    const short = (LETTER_LINE.short - (x1 - x0)) / 2;
    if (short > 0) { x0 -= short; x1 += short; }
    const prev = out.at(-1);
    if (prev && prev.last === letter[j] - 1) { prev.x0 = Math.min(prev.x0, x0); prev.x1 = Math.max(prev.x1, x1); prev.last = letter[j]; }
    else out.push({ x0, x1, cp: j, last: letter[j] });
  }
  return out.map(({ x0, x1, cp }) => {
    const over = run.pieces.map((p) => { const [a, b, c] = shaper.inkBounds(p.g); return [p.x + a * p.scale, p.x + c * p.scale, p.y + b * p.scale]; }).filter(([a, c]) => c > a && c > x0 && a < x1);
    return { x0, x1, cp, y: Math.max(LETTER_LINE.level, LETTER_LINE.gap - Math.min(...over.map((q) => q[2]))) };
  });
}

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
const overCircle = (shaper: Pick<Shaper, "glyphOf" | "inkBounds">, pause: Pause): number =>
  pause.set ? pauseGroupGlyph(pause.mark, "row") : pauseGlyph(shaper, pause).g;
/** The signs over an āyah's circle: their glyph, its ink's width, and the height of their foot. */
function rowOver(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, run: Run): { g: number; w: number; y0: number; y1: number } | null {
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

export function layoutPage(shaper: Shaper, view0: PageView, opt: LayoutOptions): DrawList {
  const view = withSignForms(withoutEndSigns(view0));   // each imālah sign's form from its rule's value (SIGN_FORMS)
  const { style } = opt;
  // a page with fewer lines than `rows` (1 and 2): the free height, half of it above its lines
  const spare = Math.max(0, (opt.geometry.rows ?? 0) - view.lines.length) * opt.geometry.lineHeight / 2;
  const G: Geometry = spare ? { ...opt.geometry, top: opt.geometry.top + spare } : opt.geometry;
  const marks = opt.marks ?? true;
  const fit = opt.fitLine ?? fitMadina;
  const pauseMode: PauseMode = opt.pause ?? fit.pause ?? "gap";
  const s = G.fontSize / shaper.upem;
  const space = shaper.shapeWord(" ").advance;
  const target = (G.width - G.marginLeft - G.marginRight) / s;
  const rules = new Map(view.rules.map((r) => [r.id, r]));
  const bySlot = new Map<string, ViewRule[]>(), overG = overFont(shaper), sinG = overG.sin;
  for (const r of view.rules) bySlot.set(r.slot, [...(bySlot.get(r.slot) ?? []), r]);
  const legend = new Map<string, LegendEntry>();
  const labelOf = (r: ViewRule) => opt.label?.(r) ?? null;
  const maddahG = opt.maddSign ? shaper.glyphOf(0x0653) : undefined, sukunG = opt.maddSign ? shaper.glyphOf(0x06e1) : undefined;
  const sign = maddahG !== undefined ? tulShape(shaper, maddahG) : null;

  const glyphs: DrawGlyph[] = [];
  const decorations: Decoration[] = [];
  const lines: DrawLine[] = [];
  const words: WordBox[] = [];
  const warnings: string[] = [];
  // the runs as placed, for the rukūʿ marks (only when they are drawn)
  const placed: { li: number; n: number; y: number; it: Item; xl: number; xr: number; pieces: Piece[]; s: number }[] = [];
  const rukuOn = !!opt.ruku && !!view.ruku;
  const quartersOn = !!opt.quarterWords?.size;
  if (view.schema !== SCHEMA) warnings.push(`page view schema ${view.schema}, renderer schema ${SCHEMA}`);
  if (shaper.config.sha256 && view.font && view.font.sha256 !== shaper.config.sha256) {
    warnings.push(`font: the view is for ${view.font.file} ${view.font.sha256.slice(0, 12)}…, the shaper has ${shaper.config.sha256.slice(0, 12)}…`);
  }
  view.lines.forEach((line, li) => {
    const y = lineTop(G, li) + G.baseline * G.lineHeight;
    const right = G.width - G.marginRight;
    if (line.type === "surah_header") {
      const g0 = glyphs.length;
      const h = header(shaper, line, li, y, s, G, style, glyphs, decorations);
      h.glyphs = [g0, glyphs.length];
      lines.push(h);
      return;
    }
    const g0 = glyphs.length;
    const runs0 = lineRuns(shaper, line, pauseMode);
    const nat = naturalWidth(runs0, space);
    const lineTarget = target * (line.width ?? 1);
    const centred = line.width !== undefined || line.type === "basmalah";
    const fitted = (room: number) => fit(runs0, { shaper, space, target: lineTarget - room, naturalWidth: nat, centred, type: line.type, page: view.page, line });
    let tail = tailRoom(shaper, runs0, view.rules), f = fitted(tail);
    // (the app's own sign: the room by the word as fitted, which a fit with the room may set a little anew; a line
    // stretched sideways stretches the sign too)
    const end = f.runs[f.runs.length - 1]?.item, own = end?.t === "word" && !!end.pause && !end.pause.set;
    for (let k = 0; own && k < 3; k++) {
      const xs = f.xScale ?? 1, need = tailRoom(shaper, f.runs, view.rules, xs) * Math.max(1, xs);
      if (need <= tail + 0.5) break;
      f = fitted((tail = need));
    }
    const xs = f.xScale ?? 1;
    // a `width` line's box is centred in the full line
    const inset = line.type === "text" && line.side === "start" ? 0 : (target - lineTarget) / 2;
    let x = right - (inset + f.start) * s;
    const x1 = x;
    if (style.lineNumbers) {
      const ln = style.lineNumbers;
      decorations.push({ kind: "label", x: ln.x, y: Math.round(y), text: String(line.n), size: ln.size, colour: ln.colour, anchor: "start", font: style.bar.labelFont, role: "line" });
    }
    let over: [number, number] | null = null;   // the sajdah line being drawn: [right, left] px
    let followed = null as DrawGlyph | null;   // the app's own pause sign after the line's last word
    const squares: { g: number; base: DrawGlyph; slot: string }[] = [];   // the line's squares, set once its ink is
    const madds: { dg: DrawGlyph; word: [number, number]; upOnly: boolean }[] = [];   // the madd signs, held to the line's ink once it is all drawn
    const signsOver: { sign: DrawGlyph; own: DrawGlyph[]; low?: boolean }[] = [];   // the signs over its letters, the same (`overSigns`); `low`: the small ḍammah of a tanwīn, under its letter or over it
    const endOver = () => {
      if (!over) return;
      decorations.push({ kind: "rule", x1: over[1], x2: over[0], y: y - style.overline.y * s, width: style.overline.width * s, colour: style.ink });
      over = null;
    };
    f.runs.forEach((run, i) => {
      const xr = x;
      x -= run.advance * s * xs;
      const it = run.item;
      if ((rukuOn || quartersOn) && line.type === "text") placed.push({ li, n: line.n, y, it: run.source ?? it, xl: x, xr, pieces: run.pieces, s: s * xs });
      if (it.t === "word" && it.overline) {
        // the line stops at the sajdah sign: not over it (it is the run's own glyph, after the word)
        let left = x;
        const it0 = it0Of(run);
        if (it0?.sajdah !== undefined) {
          const q = it0.sajdah + (pauseMode === "word" && it0.pause && it0.pause.at <= it0.sajdah ? 1 : 0);
          for (const p of run.pieces) if (p.ch === q) left = Math.max(left, x + (p.x + shaper.inkBounds(p.g)[2]) * s * xs);
        }
        over = over ? [over[0], left] : [xr, left];
      }
      else if (it.t === "word") endOver();
      const slot = it.t === "word" ? it.slot : null;
      // colour per code point
      const colourAt: (string | undefined)[] = [], ruleAt: (number | undefined)[] = [];
      let base = style.ink;
      if (it.t === "word") {
        if (it.text == null) base = style.missing;
        if (marks && it.text != null) {
          if (it.farsh && it.diff?.length) {
            for (const [a, b] of it.diff) for (let k = a; k < b; k++) colourAt[k] = style.farsh;
            legend.set(`${style.farsh} farsh letter`, { colour: style.farsh, label: "farsh", how: "letter" });
          }
          for (const m of it.marks ?? []) {
            const r = rules.get(m.rule);
            if (!r?.differs) continue;
            const c = ruleColour(style, r.cat, r.wajh);
            for (const [a, b] of m.cp) for (let k = a; k < b; k++) { colourAt[k] = c; ruleAt[k] = r.id; }
            const l = labelOf(r);
            if (l) legend.set(`${c} ${l.legend} letter`, { colour: c, label: l.legend, how: "letter" });
          }
        }
      }
      // in black and white: the letters in ink, a line under each that would have a colour
      const lined = style.letterLine && it.t === "word" && colourAt.length ? letterSpans(shaper, run, colourAt.map((c) => c !== undefined)) : [];
      if (style.letterLine) colourAt.length = 0;
      const cps = Array.from(run.text), joins = colourAt.length ? joinColours(cps, colourAt) : null;
      const signs = it.t === "word" && it.text != null ? overSigns(overG, run.text, it.marks ?? [], bySlot.get(it.slot) ?? []) : [];
      const letters = signs.length ? letterIndex(cps) : [], own = signs.map((): DrawGlyph[] => []);
      const tops: [number, number, number][] = [];   // the ṭūl signs over the word: left, right, top, in px
      const word: [number, number] = [glyphs.length, glyphs.length + run.pieces.length];
      for (const p of run.pieces) {
        if (p.g === 0) warnings.push(`.notdef in ${slot ?? "āyah end"} ${JSON.stringify(run.text)}`);
        const dg: DrawGlyph = { g: p.g, x: x + p.x * s * xs, y: y - p.y * s, scale: s * p.scale, colour: colourAt[p.ch] ?? base, slot };
        if (ruleAt[p.ch] !== undefined) dg.rule = ruleAt[p.ch];
        if (xs !== 1) dg.sx = xs;
        const jc = p.over ? undefined : joins?.get(p.ch);   // (the letter's dots are no stroke: they keep its colour)
        if (jc !== undefined && jc !== dg.colour) {
          const next = cps.slice(p.ch + 1).find((c) => !MARK.test(c)) ?? "";
          const e = exitEnd(shaper, p.g) || (TOOTH.test(cps[p.ch]) && FINAL_YA.test(next) ? yaHeadEnd(shaper, p.g) : 0);
          if (e > 0) dg.join = { colour: jc, x: dg.x + e * dg.scale * xs };
        }
        const second = opt.maddSign && p.g === maddahG && it.t === "word" && it.maddB?.some(([a, b]) => p.ch >= a && p.ch < b);
        const under = opt.maddSign && p.g === maddahG ? run.pieces.find((q) => q.g === sukunG && q.letter === p.letter) : undefined;
        if (under) {
          // a līn letter: the Madinah font sets the maddah and the sukūn at one height, one over the other
          const mark = (q: Piece): DrawGlyph => ({ g: q.g, x: q.x * s, y: -q.y * s, scale: s * q.scale, colour: "", slot });
          const top = y - (under.y + shaper.inkBounds(under.g)[3] * under.scale) * s;
          if (outlineDist(drawnPolys(shaper, mark(p)), drawnPolys(shaper, mark(under)), 10 * dg.scale) < 10 * dg.scale) dg.y = top - (MADD_OVER_SUKUN - (second ? sign!.box[1] : shaper.inkBounds(p.g)[1])) * dg.scale;
        }
        // (an ordinary maddah is not held to the font's maddah where a ṭūl sign is drawn: that one is placed after it, by it)
        const others = () => run.pieces.filter((q) => q !== p && (second || !(opt.maddSign && q.g === maddahG && it.t === "word" && it.maddB?.some(([a, b]) => q.ch >= a && q.ch < b)))).map((q): DrawGlyph => ({ g: q.g, x: x + q.x * s * xs, y: y - q.y * s, scale: s * q.scale, colour: "", slot, ...(xs !== 1 ? { sx: xs } : {}) }));
        const small = SMALL_CENTRED.on && opt.maddSign && p.g === maddahG ? smallUnder(shaper, run.pieces, p, cps) : undefined;
        /** The sign, its ink from `x0` to `x1` in its glyph's frame, over the middle of the small letter's ink. */
        const centre = ([x0, , x1]: readonly number[]) => {
          if (!small) return;
          const [a, , b] = shaper.inkBounds(small.g);
          dg.x = x + (small.x + ((a + b) / 2) * small.scale) * s * xs - ((x0 + x1) / 2) * dg.scale * xs;
        };
        if (opt.maddSign && p.g === maddahG && !second) {
          centre(shaper.inkBounds(p.g));
          const [mx, up] = tulMove(shaper, dg, others(), maddahNear(), !!small);
          dg.x += mx * dg.scale; dg.y -= up * dg.scale;
        }
        if (second) {
          const [x0, , x1] = shaper.inkBounds(p.g);
          const sh = sign!;
          dg.path = sh.d;
          dg.maddB = true;
          dg.x -= (sh.cx - (x0 + x1) / 2) * dg.scale * xs;  // centred on the maddah
          // (the texts write the two in either order; not before a hamzah on a wāw, whose vowel stands over the place and
          // whose small alif is not under the sign: بَلَٰٓؤٞاْ 44:33:6)
          if ((cps[p.ch - 1] === "\u0670" || cps[p.ch + 1] === "\u0670")
            && cps.slice(p.ch + 1).find((c) => !MARK.test(c)) !== "\u0624") dg.y -= sh.overDagger * dg.scale;
          if (cps.slice(p.ch - 3, p.ch).join("") === "\u0645\u064f\u06e5") dg.y -= sh.overMim * dg.scale;
          centre(sh.box);
          const [mx, up] = tulMove(shaper, dg, others(), undefined, !!small);
          dg.x += mx * dg.scale; dg.y -= up * dg.scale;
          tops.push([dg.x + sh.box[0] * dg.scale * xs, dg.x + sh.box[2] * dg.scale * xs, dg.y - sh.box[3] * dg.scale]);
        }
        glyphs.push(dg);
        if (opt.maddSign && p.g === maddahG) madds.push({ dg, word, upOnly: SMALL_CENTRED.on && !!smallUnder(shaper, run.pieces, p, cps) });
        signs.forEach((q, k) => { if (q.tanwin ? p.ch === q.at : p.letter === letters[q.at]) own[k].push(dg); });
        if (it.t === "word" && !p.over) {
          // (the range's first code point is the letter: a small alif after it is a glyph with room of its own). al-lāt's
          // light lām has its square with or without the madd data's (src/madd.ts `lightLamAt`)
          const at = (rs?: [number, number][]) => opt.squares === true && rs?.some(([a]) => p.ch === a);
          const g = at(it.thick) ? SIGN_GLYPH.squareFull : at(it.thin) || p.ch === lightLamAt(it.slot, it.text ?? "") ? SIGN_GLYPH.square : null;
          if (g !== null) squares.push({ g, base: dg, slot: it.slot });
        }
      }
      signs.forEach((q, k) => {
        const r = rules.get(q.rule)!, c = marks && r.differs && q.g !== sinG ? ruleColour(style, r.cat, r.wajh) : base;   // (the sīn in ink, as the squares)
        const sign: DrawGlyph = { g: q.g, x: 0, y: 0, scale: s * (q.tanwin ? TANWIN_DAMM.scale : q.g === sinG ? SAKT.scale : 1), colour: c, slot, mark: "over", ...(marks && r.differs ? { rule: r.id } : {}) };
        if (own[k].length) signsOver.push({ sign, own: own[k], ...(q.tanwin ? { low: cps[q.at] === "\u064d" } : {}) });
        const l = c !== base ? labelOf(r) : null;
        if (l) legend.set(`${c} ${l.legend} letter`, { colour: c, label: l.legend, how: "letter" });
      });
      if (it.t === "word" && it.pause) {
        // the pause sign, in the gap after the word (PAUSE_SIGN), in the word's ink (black; grey for a word drawn
        // from Ḥafṣ's text)
        const next = f.runs[i + 1] ?? null;
        const ends = !next && !it.pause.set;
        const pp = placePause(shaper, run, next, next ? f.gaps[i] : 0, it.pause, ends ? sinLeft(shaper, run, view.rules, xs) : null);
        const dg: DrawGlyph = { g: pp.g, x: x + pp.x * s * xs, y: y - pp.y * s, scale: s * PAUSE_SIGN.scale, colour: base, slot, mark: "pause" };
        if (xs !== 1) dg.sx = xs;
        // an Indo-Pak column's place is by the font's maddah: where the taller ṭūl sign reaches into it, it goes over that
        // (the app's own sign, beside the word, never meets one)
        const [px0, py0, px1] = shaper.inkBounds(pp.g);
        if (it.pause.set) for (const [l, r, top] of tops) if (l < dg.x + px1 * dg.scale * xs && r > dg.x + px0 * dg.scale * xs)
          dg.y = Math.min(dg.y, top - TUL_UNDER_PAUSE * s + py0 * dg.scale);
        glyphs.push(dg);
        if (ends) followed = dg;
      }
      const row = rowOver(shaper, run);
      if (row) {
        const b = shaper.inkBounds(row.g), mid = (x + xr) / 2 + besideRuku(shaper, view, style, rukuOn, it, row.w).signs * s;
        const dg: DrawGlyph = { g: row.g, x: mid - ((b[0] + b[2]) / 2) * s * xs, y: y - (row.y0 - b[1]) * s, scale: s, colour: style.ink, slot: null, mark: "pause" };
        if (xs !== 1) dg.sx = xs;
        glyphs.push(dg);
      }
      if (it.t === "word" && line.type === "text") {
        words.push({ slot: it.slot, line: line.n, x0: x, x1: x + run.advance * s * xs, y0: lineTop(G, li), y1: lineTop(G, li) + G.lineHeight });
      }
      if (it.t === "word" && marks && line.type === "text") {
        const bs: { colour: string; label: string; text: string | null; legend: string | null; dash: boolean; rule?: number }[] = [];
        for (const id of it.bars ?? []) {
          const r = rules.get(id);
          if (!r) { warnings.push(`${it.slot}: bar for unknown rule ${id}`); continue; }
          if (opt.noBars?.has(r.cat) || signs.some((q) => q.rule === id)) continue;   // (its sign says it)
          const l = labelOf(r);
          bs.push({ colour: ruleColour(style, r.cat, r.wajh), label: `${r.cat}:${r.wajh}`, text: l?.bar ?? null, legend: l?.legend ?? null, dash: false, rule: r.id });
        }
        if (it.farsh && !it.diff?.length) {
          const t = "farsh" + (it.text == null ? " ?" : "");
          bs.push({ colour: style.farsh, label: t, text: t, legend: "farsh", dash: true });
        }
        // no text on the page under a word (the prints key their colours apart, on the pages after 604): the colour
        // carries it, the legend and the word card name it. Each bar is inset from its word's ends so neighbouring
        // words' bars stand apart; a further bar on the same word is `step` px lower.
        const w = run.advance * s * xs, inset = Math.min(style.bar.inset, w * 0.2);
        // under the word's own ink where a letter reaches lower than the bars' level (a deep descender)
        const low = Math.min(...run.pieces.map((p) => { const b = shaper.inkBounds(p.g); return b[0] === b[2] ? 0 : p.y + b[1] * p.scale; }));
        const y0 = y + Math.max(style.bar.offset * s, -low * s + style.bar.width + 2, ...lined.map((q) => q.y * s + style.bar.step));
        for (const q of lined) decorations.push({ kind: "bar", x1: x + q.x0 * s * xs, x2: x + q.x1 * s * xs, y: y + q.y * s, colour: style.ink, width: style.bar.width, dash: null,
          label: "letter", slot: it.slot, ...(ruleAt[q.cp] !== undefined ? { rule: ruleAt[q.cp] } : {}) });
        bs.forEach((b, k) => {
          const by = y0 + k * style.bar.step;
          decorations.push({
            kind: "bar", x1: x + inset, x2: x + w - inset, y: by, colour: b.colour, width: style.bar.width,
            dash: b.dash ? style.bar.dash : null, label: b.label, slot: it.slot, ...(b.rule ? { rule: b.rule } : {}),
            ...(b.legend ? { name: b.legend } : {}),
          });
          if (b.dash) legend.set(`${b.colour} farsh (word)`, { colour: b.colour, label: "farsh (word)", how: "word bar" });
          else if (b.legend) legend.set(`${b.colour} ${b.legend} bar`, { colour: b.colour, label: b.legend, how: "word bar" });
        });
      }
      if (i < f.gaps.length) x -= f.gaps[i] * s * xs;
    });
    endOver();
    if (LINE_CLEARED.on) for (const m of madds) {
      clearOfLine(shaper, m.dg, glyphs.slice(g0), [m.word[0] - g0, m.word[1] - g0],
        (g) => (g.path ? sign!.box : shaper.inkBounds(g.g)), m.dg.maddB ? TUL_CLEAR[0] : maddahNear(), m.upOnly);
      if (MADD_CLEARED.on) liftDot(shaper, m.dg, glyphs.slice(m.word[0], m.word[1]), m.dg.maddB ? TUL_CLEAR[0] : maddahNear(), m.upOnly);
    }
    if (squares.length) {
      const ink = glyphs.slice(g0).map((g) => ({ g: g.g, x: g.x / s, y: (y - g.y) / s, scale: g.scale / s }));
      for (const q of squares) {
        const [bx0, , bx1] = shaper.inkBounds(q.base.g), k = q.base.scale / s;
        const c = placeSquare(shaper, q.base.x / s + ((bx0 + bx1) / 2) * k * xs, ink);
        if (!c) { warnings.push(`${q.slot}: no clear place for the square under its letter`); continue; }
        const [sx0, sy0, sx1, sy1] = shaper.inkBounds(q.g);
        glyphs.push({ g: q.g, x: (c.x - (sx0 + sx1) / 2) * s, y: y - (c.y - (sy0 + sy1) / 2) * s, scale: s, colour: style.ink, slot: q.slot, mark: "sound" });
      }
    }
    for (const q of signsOver) {
      const ink = glyphs.slice(g0);
      // (a sakt's sīn does not come back towards the pause sign after its word at a line's end)
      const sign = q.sign.g === sinG && followed?.slot === q.sign.slot ? followed : null;
      const from = sign ? sign.x + shaper.inkBounds(sign.g)[2] * sign.scale * (sign.sx ?? 1) + PAUSE_SIGN.clear * s * xs : undefined;
      const clear = q.low === undefined ? placeOver(shaper, q.sign, q.own, ink, from) : placeDamma(shaper, q.sign, q.own[0], q.low, ink, s);
      if (!clear) warnings.push(`${q.sign.slot}: no clear place for the sign over its letter`);
      glyphs.push(q.sign);
    }
    const width = (f.runs.reduce((a, r) => a + r.advance, 0) + f.gaps.reduce((a, g) => a + g, 0)) * xs;
    const dline: DrawLine = { n: line.n, type: line.type, y, x0: x, x1, naturalWidth: nat, target: lineTarget, width, xScale: xs, gaps: f.gaps, glyphs: [g0, 0] };
    if (tail) dline.tail = tail;
    if (f.just) dline.just = f.just;
    dline.glyphs[1] = glyphs.length;
    lines.push(dline);
  });

  const stackInk: DrawGlyph[] = [];
  // the lines a quarter's word stands beside, whose rukūʿ stacks are set for it
  const worded = new Set(quartersOn ? [...opt.quarterWords!.keys()].map((slot) => quarterAt(placed, slot)?.li) : []);
  const ruku = rukuOn ? rukuMarks(shaper, view, G, style, s, placed, glyphs, stackInk, worded, warnings) : [];
  const quarters = quartersOn ? quarterMarks(shaper, view, G, style, opt.quarterWords!, placed, stackInk, glyphs, warnings) : [];
  const outer = G.outer ?? 0;
  const x0 = outer > 0 && marginSide(G, view.page) === "left" ? -outer : 0;

  const leg = [...legend.values()].sort((a, b) => (a.label < b.label ? -1 : a.label > b.label ? 1 : 0));
  const bottom = G.top + view.lines.length * G.lineHeight + spare;
  // the legend under the page (drawn unless `legend: false`: the demo writes `dl.legend` as HTML, where the browser
  // wraps it): each entry its own cell, as wide as its text measures (`legendCells`), cells flowing in rows
  const ly0 = bottom + G.legendGap;
  const cells = opt.legend === false ? [] : legendCells(leg, G.marginLeft, G.width - G.marginRight, ly0);
  cells.forEach(({ e, x: lx, y: ly }) => {
    decorations.push({ kind: "rect", x: lx, y: ly - LEGEND.size + 2, w: LEGEND.size, h: LEGEND.size, colour: e.colour });
    decorations.push({ kind: "label", x: lx + LEGEND.swatch, y: ly, text: legendText(e), size: LEGEND.size, colour: "#000000", anchor: "start", font: style.bar.labelFont, role: "legend" });
  });
  // one legend row is reserved even when the legend is empty
  const rows = cells.length ? Math.round((cells[cells.length - 1].y - ly0) / LEGEND.row) + 1 : 1;
  const height = opt.legend === false && G.bottom !== undefined ? bottom + G.bottom : ly0 + rows * LEGEND.row + 20;
  return { x0, width: G.width + outer, height, scale: s, words, glyphs, decorations, lines, legend: leg, ruku, quarters, warnings };
}

/** The legend's type and cells, px: text `size`, the text `swatch` px after the cell's start, `gap` between cells,
 *  `row` between rows. Text is measured as `TEXT_W` × size per character (src/marks_check.ts: an upper bound for the
 *  sans-serif face, so a cell is never narrower than its text). */
export const LEGEND = { size: 12, swatch: 16, gap: 18, row: 18 } as const;
export const TEXT_W = 0.6;
export const legendText = (e: LegendEntry) => `${e.label} (${e.how})`;
/** The legend's cells in reading order, from (x0, y) to the right, wrapping at x1: a cell longer than a whole row
 *  gets a row to itself (and runs past x1 only if its text alone is wider than the page). */
export function legendCells(leg: readonly LegendEntry[], x0: number, x1: number, y: number): { e: LegendEntry; x: number; y: number; w: number }[] {
  const out: { e: LegendEntry; x: number; y: number; w: number }[] = [];
  let x = x0;
  for (const e of leg) {
    const w = LEGEND.swatch + Array.from(legendText(e)).length * LEGEND.size * TEXT_W;
    if (x > x0 && x + w > x1) { x = x0; y += LEGEND.row; }
    out.push({ e, x, y, w });
    x += w + LEGEND.gap;
  }
  return out;
}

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
function quarterAt<T extends { it: Item }>(placed: readonly T[], slot: string): T | undefined {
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
function besideRuku(shaper: Shaper, view: PageView, style: Style, rukuOn: boolean, it: Item, signs: number): { signs: number; ain: number } {
  if (!rukuOn || it.t !== "ayah" || !view.ruku!.marks[it.slot]) return { signs: 0, ain: 0 };
  const [a, , c] = shaper.inkBounds(shaper.shapeWord(AIN).glyphs[0].g), ain = (c - a) * style.ruku.textScale, gap = PAUSE_GROUP.rowGap;
  return { signs: (ain + gap) / 2, ain: -(signs + gap) / 2 };
}

/** The quarters' words of a page: each written sideways in the margin (`marginSide`) beside the line that has its word (or the
 *  āyah end after it), its letters' tops towards the text, as the 13-line Indo-Pak print writes them: down the right margin,
 *  up the left. Where a rukūʿ stack (`stacks`, its glyphs) is beside it, the word is set into the stack's shape, as near the
 *  text as their outlines let it (pp. 10, 35): slid along the stack, at most `QUARTER.slide` past its line, the tops of its
 *  letters between the numbers and the ع. Nothing where the page has not the word. */
function quarterMarks(shaper: Shaper, view: PageView, G: Geometry, style: Style, words: ReadonlyMap<string, string>,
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
function rukuMarks(shaper: Shaper, view: PageView, G: Geometry, style: Style, s: number,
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

/** The slot of the word under page point (x, y), px: the word box that holds it, else the nearest box on the same
 *  line within `slack` px; null over a margin, a header, a basmalah or an āyah end. */
export function hitTest(dl: Pick<DrawList, "words">, x: number, y: number, slack = 4): string | null {
  let best: WordBox | null = null, bd = Infinity;
  for (const w of dl.words) {
    if (y < w.y0 || y >= w.y1) continue;
    if (x >= w.x0 && x <= w.x1) return w.slot;
    const d = x < w.x0 ? w.x0 - x : x - w.x1;
    if (d < bd) { bd = d; best = w; }
  }
  return best && bd <= slack ? best.slot : null;
}

/** A sūrah header, drawn across the line box: a double rule on a tinted ground, the name (shaped in the page's font) in a
 *  cartouche with pointed ends in the middle, an eight-pointed star in each side panel. With the basmalah in it (`text`), that
 *  stands in the middle, and each side panel has a small cartouche: the name in the right one, the star in the left. Plain
 *  geometry of our own, no ornament from any source: the font has none. */
function header(shaper: Shaper, line: Extract<ViewLine, { type: "surah_header" }>, li: number, y: number, s: number,
  G: Geometry, style: Style, glyphs: DrawGlyph[], decorations: Decoration[]): DrawLine {
  const H = style.header;
  const top = lineTop(G, li) + (1 - H.height) / 2 * G.lineHeight, h = H.height * G.lineHeight;
  const x0 = G.marginLeft, w = G.width - G.marginLeft - G.marginRight;
  const g = H.gap, cy = top + h / 2;
  decorations.push({ kind: "rect", x: x0, y: top, w, h, colour: H.ground, under: true });
  decorations.push({ kind: "frame", x: x0, y: top, w, h, colour: H.rule, width: H.outer });
  decorations.push({ kind: "frame", x: x0 + g, y: top + g, w: w - 2 * g, h: h - 2 * g, colour: H.rule, width: H.inner });
  // a cartouche: straight sides, each end drawn in to a point by two curves (concave, then convex: an ogee)
  const shared = line.text !== undefined;
  const cx = x0 + w / 2, b = h / 2 - 2 * g, r = b * (shared ? 0.5 : 0.62);
  const wide = w * (shared ? H.shared.cartouche : H.cartouche) / 2, named = line.name ? pieces(shaper, line.name).advance * H.nameScale * s / 2 : 0;
  // letters so large that the name is too long for it (the free layout, src/free.ts; on a printed page none is): the cartouche is made wider, and
  // where it would meet the stars it takes the band, with no star beside it, and the name is made smaller where it is still too long
  const fits = shared ? wide : Math.max(wide, named + b * 1.5), narrow = !shared && (fits + w / 2 - g) / 2 - r < fits;
  const half = narrow ? w / 2 - 3 * g : fits, tip = narrow ? Math.min(b * 1.5, half * 0.4) : b * 1.5;
  const cartouche = (cx: number, half: number, b: number, tip: number) => {
    const end: [number, number][] = Array.from({ length: 13 }, (_, k) => {
      const t = k / 12;
      return [half - tip + tip * t, b * (1 + Math.cos(Math.PI * t)) / 2 * (1 - 0.18 * Math.sin(2 * Math.PI * t))];
    });
    const side = (sx: 1 | -1, sy: 1 | -1) => end.map(([dx, dy]): [number, number] => [cx + sx * dx, cy + sy * dy]);
    decorations.push({
      kind: "poly", points: [...side(1, -1), ...side(1, 1).reverse().slice(1), ...side(-1, 1), ...side(-1, -1).reverse().slice(1)],
      fill: H.panel, stroke: H.rule, width: H.inner, under: true,
    });
  };
  cartouche(cx, half, b, tip);
  // the middle of what is left beside it
  const beside = (half + w / 2 - g) / 2;
  if (shared) for (const sx of [-1, 1]) cartouche(cx + sx * beside, w * H.shared.side / 2, b * 0.86, b * 0.86);
  // the stars
  for (const sx of shared ? [-1] : narrow ? [] : [-1, 1]) {
    const mx = cx + sx * beside;
    decorations.push({
      kind: "poly", points: Array.from({ length: 16 }, (_, k): [number, number] => {
        const q = k % 2 ? r * 0.7654 : r, t = k * Math.PI / 8;   // (0.7654: two squares, one turned by 45°)
        return [mx + q * Math.cos(t), cy + q * Math.sin(t)];
      }), fill: H.panel, stroke: H.rule, width: H.inner,
    });
  }
  // words in the middle of a cartouche by their ink, not by the line's baseline; their width, font units
  const set = (text: string, cx: number, k: number): number => {
    const { pieces: pcs, advance } = pieces(shaper, text);
    let lo = Infinity, hi = -Infinity;
    for (const p of pcs) { const [a, y0, c, y1] = shaper.inkBounds(p.g); if (a !== c) { lo = Math.min(lo, p.y + y0 * p.scale); hi = Math.max(hi, p.y + y1 * p.scale); } }
    const left = cx - advance * k / 2, by = lo < hi ? cy + (lo + hi) / 2 * k : y;
    for (const p of pcs) glyphs.push({ g: p.g, x: left + p.x * k, y: by - p.y * k, scale: k * p.scale, colour: style.ink, slot: null });
    return advance;
  };
  let nat = 0;
  if (line.name) nat = set(line.name, shared ? cx + beside : cx, (shared ? H.shared.nameScale : H.nameScale * (narrow ? Math.min(1, (half - tip * 0.6) / named) : 1)) * s);
  if (line.text !== undefined) nat = set(line.text, cx, H.shared.textScale * s);
  return { n: line.n, type: line.type, y, x0, x1: x0 + w, naturalWidth: nat, target: 0, width: nat, xScale: 1, gaps: [], glyphs: [0, 0] };
}

// --- the pause-sign collision check -------------------------------------------------------------

/** A pause sign drawn too near another glyph: the sign's slot, the other glyph's slot (null: an āyah end or a mark),
 *  the distance between the two ink boxes (font units; negative: overlapping), and the sign's page box (px). */
export interface PauseHit { slot: string | null; other: string | null; g: number; otherG: number; dist: number; box: [number, number, number, number] }
/** Every pause sign of a draw list (`mark: "pause"`, or in "word" mode a glyph of U+06D6-U+06DB in the text) whose ink
 *  box comes within `min` font units of another glyph's ink box (the larger of the horizontal and vertical
 *  separations, as `saktFault` measures). Boxes, not outlines: a glyph's box can be wider than its ink, never
 *  narrower. */
export function pauseCollisions(shaper: Pick<Shaper, "glyphOf" | "inkBounds">, dl: Pick<DrawList, "glyphs" | "scale">, min = PAUSE_SIGN.clear / 2): PauseHit[] {
  const signs = new Set<number>();
  for (let cp = 0x06d6; cp <= 0x06db; cp++) { const g = shaper.glyphOf(cp); if (g !== undefined) signs.add(g); }
  const box = (d: DrawGlyph): [number, number, number, number] | null => {
    const [a, b, c, e] = shaper.inkBounds(d.g);
    if (a === c) return null;
    const sx = d.scale * (d.sx ?? 1);
    return [d.x + a * sx, d.y - e * d.scale, d.x + c * sx, d.y - b * d.scale];
  };
  const boxes = dl.glyphs.map(box);
  const out: PauseHit[] = [];
  dl.glyphs.forEach((d, i) => {
    if (!(d.mark === "pause" || (d.mark === undefined && signs.has(d.g)))) return;
    const p = boxes[i];
    if (!p) return;
    let worst: PauseHit | null = null;
    dl.glyphs.forEach((o, j) => {
      const q = boxes[j];
      if (j === i || !q) return;
      const dx = Math.max(q[0] - p[2], p[0] - q[2]), dy = Math.max(q[1] - p[3], p[1] - q[3]);
      const dist = Math.max(dx, dy) / dl.scale;
      if (dist < min && (!worst || dist < worst.dist)) worst = { slot: d.slot, other: o.slot, g: d.g, otherG: o.g, dist, box: p };
    });
    if (worst) out.push(worst);
  });
  return out;
}
