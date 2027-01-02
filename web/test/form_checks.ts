/**
 * Every form of every word the app can draw, placed once, its marks, dots and signs against each other and against its letters
 * (test/corpus_units.ts, unit `forms`; test/forms.test.ts holds what is found to forms_open.json). The words are those of the
 * packs and the stop data of one rāwī's bundle (the Madinah 15-line layout: a word is the same in every layout): each word of
 * each page's default reading, each item of its option tables, and each a stop draws in its place. A word is placed as the page
 * places it (layout/lines.ts `lineRuns`), alone, so what it finds is the word's own, wherever it stands.
 *
 * A touch is two pieces of the word whose outlines meet, at least one of them set on a letter without a width of its own (a
 * mark, a dot, a sign). Its class is the pieces' relation and their characters in the word's text, not their glyphs: a class
 * reads the same after the font changes.
 */
import { lineRuns, type Piece, type ViewLine } from "../src/layout.ts";
import { letterIndex } from "../src/layout/chars.ts";
import { outlineDist, outlinePolys, type Pt } from "../src/outline.ts";
import { resolve, type Bundle, type PackItem } from "../src/pack.ts";
import type { Shaper } from "../src/shape.ts";
import { merged, type StopBundle, type StopRow } from "../src/stops.ts";

/** A word item and where it is drawn: its page and slot. */
export interface Form { item: PackItem; at: string }

/** Every word item the pages of a bundle can draw: the default reading's, the option tables', and those of each stop (each form
 *  `f`, each way to start `n`, each value of `o`) and of two stops near each other (`m`), put over the page's own item. */
export function* formsOf(bundle: Bundle, stops: StopBundle): Generator<Form> {
  for (const [p, pack] of Object.entries(bundle.pages)) {
    const base = new Map<string, PackItem>(), at = (slot: string) => `p${p} ${slot}`;
    for (const l of resolve(pack, {}).lines as unknown as { items?: PackItem[] }[]) {
      for (const item of l.items ?? []) if (item.t === "word") { base.set(item.slot!, item); yield { item, at: at(item.slot!) }; }
    }
    for (const [slot, [, table]] of Object.entries(pack.var)) for (const item of Object.values(table)) if (item.t === "word") yield { item, at: at(slot) };
    const page = stops.pages[p];
    if (!page) continue;
    const rows: StopRow[] = [...Object.values(page.stops), ...(page.b ? [page.b[1]] : [])];
    const sets = [...rows.flatMap((row) => [...row.f, ...(row.n ?? []), ...(row.o?.[1] ?? [])].map((x) => x[2])), ...(page.m ?? []).map((x) => x[2])];
    for (const items of sets) for (const [slot, ix] of Object.entries(items ?? {})) {
      const own = base.get(slot);
      if (own) yield { item: merged(own, stops.items[ix]), at: at(slot) };
    }
  }
}

const outlines = new WeakMap<Shaper, Map<number, Pt[][]>>();
const code = (cps: readonly string[], p: Piece) => `U+${cps[p.ch].codePointAt(0)!.toString(16).toUpperCase().padStart(4, "0")}`;

const daggers = new WeakMap<Shaper, Set<number>>();
/** A letter's small alif that stands on its shaddah, not beside it: its foot over the shaddah's middle. By glyph: the clusters of a
 *  letter's marks may be merged. Not the IndoPak font, which stacks them. */
function perched(shaper: Shaper, pieces: readonly Piece[], boxes: readonly number[][]): boolean {
  if (shaper.config.standIn) return false;
  let small = daggers.get(shaper);
  if (!small) {
    const of = (t: string) => shaper.shapeWord(t).glyphs.filter((g) => g.ax === 0).map((g) => g.g), plain = new Set(of("\u0628\u0651\u064e\u0628"));
    daggers.set(shaper, (small = new Set(of("\u0628\u0651\u064e\u0670\u0628").filter((g) => !plain.has(g)))));
  }
  const shaddah = shaper.glyphOf(0x0651);
  return pieces.some((a, i) => a.over && small.has(a.g) && pieces.some((q, j) => q.over && q.g === shaddah && q.letter === a.letter && boxes[i][1] > (boxes[j][1] + boxes[j][3]) / 2));
}

/** A maddah drawn that is only the spelling of a hamzah's alif (أٓ, one maddah in the text): the prints write none there, and the
 *  reader would take it for a length's (`LAM_HAMZAH_ALIF`, src/shape.ts). A length's own is a second maddah of the text. Not the
 *  IndoPak font: its script spells the word otherwise. */
function speltMaddah(shaper: Shaper, cps: readonly string[], pieces: readonly Piece[]): boolean {
  if (shaper.config.standIn || !cps.includes("\u0653")) return false;
  const maddah = shaper.glyphOf(0x0653), letter = letterIndex(cps);
  return pieces.some((p) => p.g === maddah && cps[letter.indexOf(p.letter)] === "\u0623" && cps.filter((c, i) => c === "\u0653" && letter[i] === p.letter).length < 2);
}

/** The classes of the touches among the pieces of a word placed from `text`, each once. */
export function touches(shaper: Shaper, text: string, pieces: readonly Piece[]): string[] {
  let polys = outlines.get(shaper);
  if (!polys) outlines.set(shaper, (polys = new Map()));
  // (font units, y up: a piece's point is [x + u * scale, y + v * scale])
  const of = (p: Piece): Pt[][] => {
    let q = polys.get(p.g);
    if (!q) polys.set(p.g, (q = outlinePolys(shaper.glyphCommands(p.g))));
    return q.map((c) => c.map(([u, v]) => [p.x + u * p.scale, p.y + v * p.scale] as Pt));
  };
  const boxes = pieces.map((p) => { const [a, b, c, d] = shaper.inkBounds(p.g); return [p.x + a * p.scale, p.y + b * p.scale, p.x + c * p.scale, p.y + d * p.scale]; });
  const placed: (Pt[][] | undefined)[] = [], out = new Set<string>(), cps = Array.from(text);
  for (let i = 0; i < pieces.length; i++) {
    const a = pieces[i], p = boxes[i];
    if (p[2] <= p[0]) continue;   // no ink
    for (let j = i + 1; j < pieces.length; j++) {
      const b = pieces[j], q = boxes[j];
      if ((!a.over && !b.over) || q[2] <= q[0] || q[0] > p[2] || p[0] > q[2] || q[1] > p[3] || p[1] > q[3]) continue;
      // (only whether they meet is asked: nothing further than nothing is measured)
      if (outlineDist((placed[i] ??= of(a)), (placed[j] ??= of(b)), 1e-9) !== 0) continue;
      const rel = a.over && b.over ? (a.letter === b.letter ? "marks of one letter" : "marks of two letters") : a.letter === b.letter ? "mark on its own letter" : "mark on another letter";
      out.add(`${rel} ${[code(cps, a), code(cps, b)].sort().join(" ")}`);
    }
  }
  if (perched(shaper, pieces, boxes)) out.add("small alif on its letter's shaddah U+0651 U+0670");
  if (speltMaddah(shaper, cps, pieces)) out.add("maddah of the spelling drawn U+0623 U+0653");
  return [...out];
}

/** A word as the page places it: its text, its pieces and the classes of its touches; null for an item that draws nothing. A
 *  word placed before by this shaper (`Shaper.placed` gives it the same pieces) is not measured again. */
const measured = new WeakMap<readonly Piece[], string[]>();
export function measureWord(shaper: Shaper, item: PackItem): { text: string; classes: string[] } | null {
  const run = lineRuns(shaper, { type: "text", n: 1, items: [item] } as unknown as ViewLine).find((r) => r.kind === "word");
  if (!run) return null;
  let classes = measured.get(run.pieces);
  if (!classes) measured.set(run.pieces, (classes = touches(shaper, run.text, run.pieces)));
  return { text: run.text, classes };
}

/** What one bundle adds to the totals. */
export interface FormsContribution {
  /** the word items placed */
  forms: number;
  /** by class, each text that has it and where it is first drawn (`p3 2:1:1`) */
  touch: Record<string, Record<string, string>>;
}

export function checkForms(shaper: Shaper, bundle: Bundle, stops: StopBundle): FormsContribution {
  const out: FormsContribution = { forms: 0, touch: {} };
  for (const { item, at } of formsOf(bundle, stops)) {
    const word = measureWord(shaper, item);
    if (!word) continue;
    out.forms++;
    for (const c of word.classes) (out.touch[c] ??= {})[word.text] ??= at;
  }
  return out;
}
