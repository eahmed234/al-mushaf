/**
 * The madd signs against other ink, over every page of a rāwī as the reader draws it (src/madd_reader.ts: the madd data of
 * build/madd_data, `maddView`, `layoutSpaced` with the ṭūl sign and the squares, the madd bars off, at the reader's text width and the
 * print's pitch, whose tight lines are moved apart), at the page's default reading, on either page layout, in either script and
 * with either set of pause signs. A sign is measured against every other glyph of its page, the line above included, by
 * outline (src/madd_check.ts `clearance`): "within" is under 40 font units, "touching" is 0. Four sets (`Signs`): every
 * ṭūl sign ("tul"), every ordinary maddah ("tawassut": the font's own glyph in the font's own place, nearer to its letter than a
 * ṭūl sign is), the sign on a līn letter in either length ("lin": it stands over the letter's sukūn), and the squares under the
 * lām and the rāʾ ("squares"; "missing": a letter that should have one and has none, or a square too many).
 *
 *   node scripts/madd_collisions.ts [--rawi warsh|all] [--signs tul|tawassut|lin|squares] [--layout madinah15|indopak13|indopak16|indopak15] [--script madinah|indopak]
 *                                   [--pauses madinah|indopak] [--stops joined|ends|firm|signs] [--sample N] [--jobs J] [--worst K] [--lengths]
 *     --lengths    both signs, every maddah and ṭūl sign, at the default reading and at every length the rāwī can choose for
 *                  each graded madd kind (`lengthChoices`), a line for each rāwī and choice (--rawi all: every rāwī with madd data)
 *     --sample N   every Nth page only (N = 1: all)           --jobs J   worker threads (default: at most 7)
 *   → one line: pages, signs, within 40, touching, closest, and the K closest signs (page, slot, units, the word come nearest)
 *     with --worst.
 *   About 0.12 s a page and thread: the 604 pages take about a minute and a quarter on one thread, 15 s on seven.
 *   Exit status 1 where a sign touches or is missing.
 *
 * The tests' corpus runner measures all pages (test/corpus_units.ts, unit `madd`); test/madd_collisions.test.ts reads the
 * totals, and measures a few pages with the faults it must catch put in.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { availableParallelism } from "node:os";
import { parseArgs } from "node:util";
import { isMainThread, parentPort, Worker, workerData } from "node:worker_threads";
import { type DrawList, type FitLine } from "../src/layout.ts";
import { LINE_PITCH, textWidthOf } from "../src/justify.ts";
import { layoutSpaced, readerGeometry } from "../src/setting.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { clearance } from "../src/madd_check.ts";
import { indopakView, type Beside } from "../src/indopak.ts";
import { bundleOf } from "../src/pack.ts";
import { PAUSE_SETS, SCRIPTS, type PauseSet, type Script } from "../src/edition.ts";
import { signsShown } from "../src/pausesigns.ts";
import { table as print } from "../src/pause_print16.ts";
import { table } from "../src/pause_table.ts";
import type { Shaper } from "../src/shape.ts";
import { loadIndopak, loadShaper } from "./node.ts";
import { readerPage } from "../test/madd_built.ts";
import { loadStops, packRoot } from "../test/packs.ts";
import { slimCatalogue } from "../src/publish.ts";
import { settle } from "../src/settle.ts";
import { GRADED } from "../src/madd.ts";
import { maddSide } from "../test/madd_built.ts";
import { STOP_SETS, stopsOf, type StopSet } from "../src/stopset.ts";
import { composed } from "../src/stops.ts";

export interface Collisions {
  pages: number;
  signs: number;
  within: number;
  touching: number;
  /** Squares too few or too many, word by word, against the letters the view gives one ("squares" only, else 0). */
  missing: number;
  /** The closest sign to other ink, font units. */
  min: number;
  /** The closest signs (page, slot, units; the word and glyph it comes nearest), nearest first. */
  worst: { rawi: string; page: number; slot: string | null; dist: number; other: string | null; otherG: number }[];
}
/** A change put in the page's draw list before it is measured: how a test makes the fault it must catch. */
export type Fault = (dl: DrawList, page: number) => DrawList;

/** Which signs are measured: the ṭūl sign wherever it stands, the sign of either length on a līn letter, or the squares. */
export type Signs = "tul" | "tawassut" | "lin" | "squares";
/** Every rāwī the packs have: the twenty. */
export const allRuwat = (): string[] => readdirSync(packRoot(), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name).sort();
/** The page layouts: their first and last page and their rows. */
export const PAGES = { madinah15: { first: 1, last: 604, rows: 15 }, indopak13: { first: 2, last: 848, rows: 13 }, indopak16: { first: 2, last: 549, rows: 16 }, indopak15: { first: 2, last: 611, rows: 15 } } as const;
/** Every `step`th page of a layout, from its first or the `from`th after it. */
export const pagesOf = (layout: keyof typeof PAGES, step = 1, from = 0): number[] =>
  Array.from({ length: PAGES[layout].last - PAGES[layout].first + 1 }, (_, i) => PAGES[layout].first + i).filter((_, i) => i % step === from % step);
/** What is measured: the signs, the reader's choice (option → reading; none: the default reading), and the reader's settings. */
export interface What { signs?: Signs; choice?: Record<string, string>; script?: Script; pauses?: PauseSet; layout?: keyof typeof PAGES; stops?: StopSet;
  /** The fit of a page's lines, shared between the times it is drawn (test/view_checks.ts `pageFits`): the lines are fitted
   *  as they are without it, once. */
  fitFor?: (page: number) => FitLine }

const shapers = new Map<Script, Promise<Shaper>>();
/** The script's font, loaded once a thread, its placed words kept (src/shape.ts `placed`). */
function shaperOf(script: Script): Promise<Shaper> {
  let s = shapers.get(script);
  if (!s) shapers.set(script, (s = (script === "indopak" ? loadIndopak() : loadShaper()).then((x) => { x.placed = new Map(); return x; })));
  return s;
}

/** One length for every graded madd kind of a rāwī that offers it: the reader's choice, completed as the app completes it
 *  (src/settle.ts), and the pages it changes. */
export interface Lengths { name: string; choice: Record<string, string>; pages: number[] }
/** The choices that between them read every graded madd place of a rāwī at every length it can be given (the options of one
 *  key: `badal` and each word's own). One choice for each length, named by it ("2 alifs"), or by the wajh's name where the
 *  length is not a number of alifs; none for what the default already reads. */
export function lengthChoices(rawi: string, layout: keyof typeof PAGES = "madinah15"): Lengths[] {
  let l = choicesMade.get(`${layout} ${rawi}`);
  if (!l) choicesMade.set(`${layout} ${rawi}`, (l = choicesOf(rawi, layout)));
  return l;
}
const choicesMade = new Map<string, Lengths[]>();
function choicesOf(rawi: string, layout: keyof typeof PAGES): Lengths[] {
  const full = JSON.parse(readFileSync(join(packRoot(layout), "../options", `${rawi}.json`), "utf8"));
  const keys: { key: string; category?: string; wujuh: { wajh: string }[]; pages: number[] }[] = full.keys;
  const cat = slimCatalogue(full), { alifs } = maddSide(rawi, PAGES[layout].first, layout);
  const length = (w: string) => (Object.hasOwn(alifs, w) ? `${alifs[w]} alifs` : w);
  const graded = keys.filter((k) => k.category !== undefined && GRADED.has(k.category) && k.wujuh.length > 1);
  const names = [...new Set(graded.flatMap((k) => k.wujuh.map((w) => length(w.wajh))))].sort();
  return names.flatMap((name) => {
    const asked = Object.fromEntries(graded.flatMap((k) => {
      const w = k.wujuh.find((x) => length(x.wajh) === name);
      return w && w !== k.wujuh[0] ? [[k.key, w.wajh]] : [];
    }));
    if (!Object.keys(asked).length) return [];
    const got = settle(cat, asked);
    if (!got) throw new Error(`${rawi}: ${name} for every graded madd kind cannot be read together (${JSON.stringify(asked)})`);
    const moved = keys.filter((k) => Object.hasOwn(got.choice, k.key) && got.choice[k.key] !== k.wujuh[0]?.wajh);
    return [{ name, choice: got.choice, pages: [...new Set(moved.flatMap((k) => k.pages))].sort((a, b) => a - b) }];
  });
}

/** The pages measured in this thread, for one set of signs. */
export async function measure(rawi: string, pages: number[], fault?: Fault, what: What = {}): Promise<Collisions> {
  const signs = what.signs ?? "tul";
  return (await measureKinds(rawi, pages, [signs], fault, what))[signs]!;
}
/** What was found for each set of signs asked for. */
export type ByKind = Partial<Record<Signs, Collisions>>;
/** The same for several sets, each page drawn once. */
export async function measureKinds(rawi: string, pages: number[], kinds: readonly Signs[], fault?: Fault, { choice = {}, script = "madinah", pauses = "madinah", layout = "madinah15", stops = "joined", fitFor }: What = {}): Promise<ByKind> {
  const shaper = await shaperOf(script);
  const maddah = shaper.glyphOf(0x0653);
  const all: ByKind = Object.fromEntries(kinds.map((k): [Signs, Collisions] => [k, { pages: pages.length, signs: 0, within: 0, touching: 0, missing: 0, min: Infinity, worst: [] }]));
  const geometry = readerGeometry(shaper.upem, textWidthOf(layout), LINE_PITCH, PAGES[layout].rows);
  // the signs of the pages as the reader has them (the 16-line pages' own set is that print's)
  const shown = signsShown(layout, pauses === "indopak" ? table : null, print, false);
  for (const page of pages) {
    // the stops as the reader keeps them (src/demo.ts `putStops`): a stop on the word before the page is `begun`, no word of it
    let kept: Pick<Beside, "stops" | "begun"> = {};
    const r = readerPage(rawi, page, choice, layout, (pack, v, own) => {
      const b = stops === "joined" ? null : loadStops(rawi, page, layout);
      if (stops === "joined") return { view: v, on: [] };
      if (!b) throw new Error(`${rawi} page ${page}: no stop data (./mushaf build)`);
      const signed = shown?.put(v) ?? v, rows = b.pages[String(page)];
      const done = composed(pack, own, b, rows, stopsOf(pack, signed, rows, stops, shown?.before(signed)));
      const on = done.on.filter((x) => x.slot !== rows.b?.[0]);
      const text = new Map(v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).flatMap((i) => (i.t === "word" ? [[i.slot, i.text ?? undefined] as const] : [])));
      kept = { stops: new Map(on.map((x) => [x.slot, text.get(x.slot)])), begun: on.length < done.on.length };
      return done;
    });
    const lin = new Set(r.madd.placed.filter((p) => p.cat === "lin_hamz" && (p.form === "A" || p.form === "B")).map((p) => p.slot));
    if (!lin.size && kinds.every((k) => k === "lin")) continue;   // (nothing on the page to measure)
    const own = shown?.put(r.madd.view) ?? r.madd.view;
    const { before, after } = r.pack;
    const view = script === "indopak" ? indopakView(own, { before, after, beforeSigns: shown?.before(own), ...kept, lengths: true }) : own;
    let dl = layoutSpaced(shaper, view, { style: SLICE_STYLE, geometry, legend: false, ...r.madd.layout, ...(fitFor ? { fitLine: fitFor(page) } : {}) });
    if (fault) dl = fault(dl, page);
    for (const [signs, out] of Object.entries(all) as [Signs, Collisions][]) {
      if (signs === "squares") {
        const drawn = new Map<string, number>();
        for (const g of dl.glyphs) if (g.mark === "sound") drawn.set(g.slot!, (drawn.get(g.slot!) ?? 0) + 1);
        for (const l of r.madd.view.lines) if (l.type === "text") for (const i of l.items) if (i.t === "word") {
          out.missing += Math.abs((i.thick?.length ?? 0) + (i.thin?.length ?? 0) - (drawn.get(i.slot) ?? 0));
        }
      }
      const c = clearance(shaper, dl, signs === "squares" ? (g) => g.mark === "sound" : signs === "lin" ? (g) => g.g === maddah && g.slot !== null && lin.has(g.slot!) : signs === "tawassut" ? (g) => g.g === maddah && !g.maddB : (g) => g.maddB === true);
      out.signs += c.n; out.within += c.within; out.touching += c.touching; out.min = Math.min(out.min, c.min);
      for (const h of c.hits) out.worst.push({ rawi, page, slot: h.slot, dist: h.dist, other: h.other, otherG: h.otherG });
    }
  }
  for (const out of Object.values(all)) out.worst.sort((a, b) => a.dist - b.dist).splice(20);
  return all;
}

// (`min` of no signs is Infinity, null once it has been through JSON: a unit's totals, test/corpus.ts)
const merge = (xs: Collisions[]): Collisions => ({
  pages: xs.reduce((a, x) => a + x.pages, 0), signs: xs.reduce((a, x) => a + x.signs, 0), within: xs.reduce((a, x) => a + x.within, 0),
  touching: xs.reduce((a, x) => a + x.touching, 0), missing: xs.reduce((a, x) => a + x.missing, 0), min: Math.min(...xs.map((x) => x.min ?? Infinity)),
  worst: xs.flatMap((x) => x.worst).sort((a, b) => a.dist - b.dist).slice(0, 20),
});

export const mergeKinds = (xs: ByKind[], kinds: readonly Signs[]): ByKind => Object.fromEntries(kinds.map((k) => [k, merge(xs.map((x) => x[k]!))]));

/** `measureAllKinds` for one set of signs. */
export async function measureAll(ruwat: string | readonly string[], pages: Pages, jobs?: number, what: What = {}): Promise<Collisions> {
  const signs = what.signs ?? "tul";
  return (await measureAllKinds(ruwat, pages, [signs], jobs, what))[signs]!;
}
type Pages = number[] | ((rawi: string) => number[]);
/** The pages of the ruwāt measured over `jobs` worker threads (0: in this thread). `pages`: the same for each, or by rāwī. */
export async function measureAllKinds(ruwat: string | readonly string[], pages: Pages, kinds: readonly Signs[], jobs = Math.min(7, availableParallelism()), what: What = {}): Promise<ByKind> {
  const units = unitsOf(ruwat, pages);
  if (jobs <= 0 || units.length < 2) return measureUnits(units, kinds, what);
  const n = Math.min(jobs, units.length);
  const parts = Array.from({ length: n }, (_, k) => units.filter((_, i) => i % n === k));
  const done = await Promise.all(parts.map((units) => new Promise<ByKind>((resolve, reject) => {
    const w = new Worker(new URL(import.meta.url), { workerData: { units, kinds, what } });
    w.on("message", resolve);
    w.on("error", reject);
    w.on("exit", (code) => { if (code !== 0) reject(new Error(`madd collisions worker exited with ${code}`)); });
  })));
  return mergeKinds(done, kinds);
}

/** The pages of one bundle, read by one worker alone. */
export interface Unit { rawi: string; pages: number[] }
export function unitsOf(ruwat: string | readonly string[], pages: Pages): Unit[] {
  const units: Unit[] = [];
  for (const rawi of typeof ruwat === "string" ? [ruwat] : ruwat)
    for (const page of typeof pages === "function" ? pages(rawi) : pages) {
      const last = units.at(-1);
      if (last?.rawi === rawi && bundleOf(last.pages[0]) === bundleOf(page)) last.pages.push(page);
      else units.push({ rawi, pages: [page] });
    }
  return units;
}
async function measureUnits(units: readonly Unit[], kinds: readonly Signs[], what: What): Promise<ByKind> {
  const out: ByKind[] = [];
  for (const u of units) out.push(await measureKinds(u.rawi, u.pages, kinds, undefined, what));
  return mergeKinds(out, kinds);
}

if (!isMainThread && workerData?.units) {   // (a thread of `measureAllKinds`; the corpus runner's threads import this too)
  const { units, kinds, what } = workerData as { units: Unit[]; kinds: Signs[]; what: What };
  parentPort!.postMessage(await measureUnits(units, kinds, what));
} else if (isMainThread && import.meta.main) {
  const { values: a } = parseArgs({ options: { lengths: { type: "boolean", default: false }, rawi: { type: "string", default: "warsh" }, signs: { type: "string", default: "tul" }, script: { type: "string", default: "madinah" }, pauses: { type: "string", default: "madinah" }, layout: { type: "string", default: "madinah15" }, stops: { type: "string", default: "joined" }, sample: { type: "string", default: "1" }, jobs: { type: "string" }, worst: { type: "string", default: "0" } } });
  if (a.signs !== "tul" && a.signs !== "tawassut" && a.signs !== "lin" && a.signs !== "squares") throw new Error(`--signs ${a.signs}: tul, tawassut, lin or squares`);
  if (!SCRIPTS.includes(a.script as Script)) throw new Error(`--script ${a.script}: ${SCRIPTS.join(" or ")}`);
  if (!PAUSE_SETS.includes(a.pauses as PauseSet)) throw new Error(`--pauses ${a.pauses}: ${PAUSE_SETS.join(" or ")}`);
  if (!Object.hasOwn(PAGES, a.layout!)) throw new Error(`--layout ${a.layout}: ${Object.keys(PAGES).join(" or ")}`);
  if (!STOP_SETS.includes(a.stops as StopSet)) throw new Error(`--stops ${a.stops}: ${STOP_SETS.join(", ")}`);
  const step = Math.max(1, Math.floor(+a.sample!)), layout = a.layout as keyof typeof PAGES;
  const pages = pagesOf(layout, step);
  const t0 = Date.now(), jobs = a.jobs === undefined ? undefined : +a.jobs;
  const what = { script: a.script as Script, pauses: a.pauses as PauseSet, layout, stops: a.stops as StopSet };
  const ruwat = a.rawi === "all" ? allRuwat() : [a.rawi!];
  const named = { lin: "līn signs", tul: "ṭūl signs", tawassut: "ordinary maddahs", squares: "squares" };
  const report = (who: string, signs: Signs, c: Collisions) => {
    console.log(`${who}: ${c.pages} pages, ${c.signs} ${named[signs]}, ${c.within} within 40 units, ${c.touching} touching,${signs === "squares" ? ` ${c.missing} missing,` : ""} closest ${c.min.toFixed(0)} (${((Date.now() - t0) / 1000).toFixed(1)} s)`);
    for (const w of c.worst.slice(0, +a.worst!)) console.log(`  ${w.rawi} page ${w.page} ${w.slot}: ${w.dist.toFixed(1)} from ${w.other ?? "no word"}`);
  };
  let faults = 0;
  if (a.lengths) for (const rawi of ruwat) {
    for (const l of [{ name: "default", choice: {}, pages }, ...lengthChoices(rawi, layout)]) {
      const got = await measureAllKinds(rawi, l.pages.filter((p) => pages.includes(p)), ["tul", "tawassut"], jobs, { ...what, choice: l.choice });
      for (const k of ["tul", "tawassut"] as const) { report(`${rawi} [${l.name}]`, k, got[k]!); faults += got[k]!.touching; }
    }
  } else {
    const signs = a.signs as Signs, c = await measureAll(ruwat, pages, jobs, { ...what, signs });
    report(a.rawi!, signs, c);
    faults = c.touching + c.missing;
  }
  process.exit(faults ? 1 : 0);
}
