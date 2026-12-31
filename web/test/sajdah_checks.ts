/**
 * Whose sajdahs are marked (src/sajdahs.ts), checked on every page with a sajdah of any count, for every rāwī, on every
 * layout (test/corpus_units.ts, unit `sajdahs`): what a page is checked for, and what the pages of one rāwī and layout must
 * add up to (`sajdahFaults`, read by test/sajdahs.test.ts). The files of the data are read where they are asked for, not at
 * import: the module is loaded by every corpus worker (corpus.test.ts holds the code key to what is read).
 */
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { layoutPage, type FitLine, type Item, type PageView } from "../src/layout.ts";
import { madinaGeometry, textWidthOf } from "../src/justify.ts";
import { indopakView } from "../src/indopak.ts";
import { changedSlots } from "../src/pack.ts";
import { withSajdahs, type Madhhab } from "../src/sajdahs.ts";
import { SIGN_GLYPH, type Shaper } from "../src/shape.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { need, REPO, VIEW_HOW } from "../scripts/node.ts";

export const SAJDAH_DATA = resolve(REPO, "data/layout/sajdahs.json"), SIGNS_DATA = resolve(REPO, "data/layout/signs.json");
export interface SajdahData { counts: Record<Madhhab, { at: Record<string, string>; thanks?: Record<string, string>; cites: string[] }>; lines: Record<string, string[]>; no_line: string[]; books: Record<string, unknown>; differ: { at: string; cites: string[] }[] }
interface Signs { prints: Record<string, { sajdah: string[]; overline: string[] }>; ruwat: Record<string, { print: string }> }
let read: { data: SajdahData; signs: Signs } | undefined;
const files = () => (read ??= { data: JSON.parse(readFileSync(SAJDAH_DATA, "utf8")), signs: JSON.parse(readFileSync(SIGNS_DATA, "utf8")) });
export const sajdahData = (): SajdahData => files().data;
export const printOf = (rawi: string) => files().signs.prints[files().signs.ruwat[rawi].print];
export const sajdahRuwat = (): string[] => Object.keys(files().signs.ruwat);
export const counts = (): Madhhab[] => Object.keys(sajdahData().counts) as Madhhab[];
export const LAYOUTS = [["madinah15", "build/page/madinah15", 1, 604], ["indopak13", "build/indopak13/page/indopak13", 2, 848], ["indopak16", "build/indopak16/page/indopak16", 2, 549], ["indopak15", "build/indopak15/page/indopak15", 2, 611]] as const;
export type LayoutId = (typeof LAYOUTS)[number][0];
/** The rāwīs whose pages are also drawn, under each count, in either script. */
export const DRAWN = ["hafs", "warsh", "qalun", "duri_kisai", "ibn_wardan"];

export const viewFile = (dir: string, rawi: string, page: number) => resolve(REPO, dir, `${rawi}_p${String(page).padStart(3, "0")}.json`);
type Word = Extract<Item, { t: "word" }>;
export const wordsOf = (v: PageView): Word[] => v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).filter((i): i is Word => i.t === "word");
export const thanked = (v: PageView) => wordsOf(v).filter((w) => w.thanks).map((w) => w.slot);
/** A count's signs, those of a sajdah of thanks with them, by the āyah that calls for each. */
export const allOf = (c: Madhhab): Record<string, string> => ({ ...sajdahData().counts[c].at, ...sajdahData().counts[c].thanks });
export const signed = (v: PageView) => wordsOf(v).filter((w) => w.sajdah !== undefined).map((w) => w.slot);
export const lined = (v: PageView) => wordsOf(v).filter((w) => w.overline).map((w) => w.slot);
export const inOrder = (s: string[]) => [...s].sort((a, b) => { const x = a.split(":").map(Number), y = b.split(":").map(Number); return x[0] - y[0] || x[1] - y[1] || x[2] - y[2]; });

/** The pages of a layout with a sajdah of any count (every rāwī's page has the same words: Ḥafṣ's are read). A layout that is
 *  not built is an error. */
export function sajdahPages(dir: string, first: number, last: number): number[] {
  need(resolve(REPO, dir), VIEW_HOW);
  const all = new Set([...counts().flatMap((c) => Object.values(allOf(c))), ...Object.values(sajdahData().lines).flat()]), quoted = [...all].map((s) => `"${s}"`);
  const out: number[] = [];
  for (let p = first; p <= last; p++) {
    const f = viewFile(dir, "hafs", p);
    if (!existsSync(f)) continue;
    const text = readFileSync(f, "utf8");
    // (a page whose text names none of the words is not parsed)
    if (quoted.some((q) => text.includes(q)) && wordsOf(JSON.parse(text)).some((w) => all.has(w.slot))) out.push(p);
  }
  return out;
}

/** What a page adds to the totals of its rāwī and layout. */
export interface SajdahContribution {
  /** The page's own signs (the print's count). */
  own: string[];
  counts: Record<string, { signed: string[]; thanked: string[]; lined: string[] }>;
  /** The signs drawn, of the rāwīs that are drawn. */
  drawn: number;
}
/** `sajdahs` and `layout` in place of the real ones: how a test makes the fault a check is there to catch. */
export interface SajdahCtx {
  madinah: Shaper;
  indopak: Shaper;
  sajdahs?: typeof withSajdahs;
  layout?: typeof layoutPage;
  /** The fit of the page's lines, shared between its counts (view_checks.ts `pageFits`), by script. */
  fit?: (indopak: boolean) => FitLine;
}

/** A page under each count: its words but for the signs and lines are as they were, and no difference of reading; drawn, for
 *  the rāwīs `DRAWN`, one sign after each word of the count in either script, and no line where none is counted. */
export function checkSajdahPage(ctx: SajdahCtx, v: PageView, id: LayoutId, rawi: string): SajdahContribution {
  const sajdahs = ctx.sajdahs ?? withSajdahs, lay = ctx.layout ?? layoutPage;
  const out: SajdahContribution = { own: signed(v), counts: {}, drawn: 0 };
  assert.equal(sajdahs(v, "print"), v);
  const before = new Map(wordsOf(v).map((w) => [w.slot, w]));
  for (const c of counts()) {
    const got = sajdahs(v, c);
    out.counts[c] = { signed: signed(got), thanked: thanked(got), lined: lined(got) };
    for (const w of wordsOf(got)) {
      const b = before.get(w.slot)!;
      // where the engine has a sign too, the same place in the word
      if (w.sajdah !== undefined && b.sajdah !== undefined) assert.equal(w.sajdah, b.sajdah, `${rawi} ${w.slot}`);
      const { sajdah: _a, overline: _b, thanks: _t, ...x } = w, { sajdah: _c, overline: _d, ...y } = b;
      assert.deepEqual(x, y);
    }
    // a count is no difference of reading: Compare and the highlight do not mark it
    assert.equal(changedSlots(v, got).size, 0, `${rawi} p${v.page}`);
  }
  if (!DRAWN.includes(rawi)) return out;
  for (const c of counts()) {
    const marked = sajdahs(v, c), want = signed(marked), at = `${id} ${rawi} p${v.page} ${c}`;
    for (const shaper of [ctx.madinah, ctx.indopak]) {
      const shown = shaper === ctx.indopak ? indopakView(marked, {}) : marked;
      const fitLine = ctx.fit?.(shaper === ctx.indopak);
      const dl = lay(shaper, shown, { style: SLICE_STYLE, geometry: madinaGeometry(1040, shaper.upem, textWidthOf(id)), marks: false, ...(fitLine ? { fitLine } : {}) });
      const SIGN = shaper.glyphOf(0x06e9);
      const thanks = thanked(marked), places = (g: number | undefined) => dl.glyphs.filter((x) => x.g === g).map((x) => x.slot);
      assert.deepEqual(places(SIGN), want.filter((s) => !thanks.includes(s)), at);
      assert.deepEqual(places(SIGN_GLYPH.sajdahThanks), thanks, `${at}: of thanks`);
      if (!lined(marked).length) assert.equal(dl.decorations.filter((d) => d.kind === "rule").length, 0, `${at}: a line under no count`);
      out.drawn += want.length;
    }
  }
  return out;
}

/** What is wrong with the pages of one rāwī on one layout, taken together, in the order of the pages: the signs are not his
 *  print's, or a count's signs and lines are not its own. [] when nothing is. */
export function sajdahFaults(id: string, rawi: string, pages: readonly SajdahContribution[]): string[] {
  const out: string[] = [], data = sajdahData();
  const same = (got: string[], want: string[], what: string) => { if (JSON.stringify(got) !== JSON.stringify(want)) out.push(`${id} ${rawi}${what}: ${JSON.stringify(got)}, not ${JSON.stringify(want)}`); };
  same(inOrder(pages.flatMap((p) => p.own)), inOrder(printOf(rawi).sajdah), ": his own");
  for (const c of counts()) {
    const of = pages.map((p) => p.counts[c]);
    same(inOrder(of.flatMap((p) => p.signed)), inOrder(Object.values(allOf(c))), ` ${c}`);
    same(of.flatMap((p) => p.thanked), Object.values(data.counts[c].thanks ?? {}), ` ${c}: of thanks`);
    same(inOrder(of.flatMap((p) => p.lined)), data.no_line.includes(rawi) ? [] : inOrder(Object.keys(allOf(c)).flatMap((a) => data.lines[a])), ` ${c}: lines`);
  }
  return out;
}
