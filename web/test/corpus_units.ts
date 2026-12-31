/**
 * The corpus units: each is a list of items (a page view, a slice of HarfBuzz's words, a rāwī), and what to check on
 * one item.
 * test/corpus.ts runs them over worker threads and keeps a pass cache; the tests read the totals
 * (test/layout.test.ts, labels.test.ts, parity.test.ts, indopak.test.ts, lines.test.ts, pause_signs.test.ts, pause_lines.test.ts, madd_collisions.test.ts, madd_lengths.test.ts, global.test.ts, reading.test.ts,
 * sajdahs.test.ts, over_signs.test.ts, forms.test.ts).
 *
 * `prepare(id)` reads what the check reads and returns its `key` (the sha256 of those bytes) and `run`: the cached
 * contribution of an item whose key is unchanged is used instead of running. Whatever else decides a verdict (the modules
 * this one imports, the font, ...) is in the unit's code key (corpus.ts), not here.
 */
import { rawiOf } from "../src/ruwat.ts";
import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { type FitLine, type PageView } from "../src/layout.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH, textWidthOf } from "../src/justify.ts";
import { indopakView } from "../src/indopak.ts";
import { readerGeometry } from "../src/setting.ts";
import { catalogueLabeller } from "../src/labels.ts";
import type { SlimCatalogue } from "../src/publish.ts";
import { TEXT } from "../scripts/indopak_text.ts";
import { fontBytes, loadIndopak, loadShaper, loadShapes, need, publishedCatalogue, publishedIndex, REPO, SHAPES, VIEW_HOW, VIEWS } from "../scripts/node.ts";
import { checkDump, checkLabels, checkQuarters, checkShaped, checkView, memoFit, pageFits, type ViewCtx } from "./view_checks.ts";
import { marginWords, PARTS, wordsBefore } from "../src/juzquarters.ts";
import { checkScript, scriptCtx, type ScriptCtx } from "./indopak_checks.ts";
import { checkPauses, withTable } from "./pause_checks.ts";
import { messageOf, SectionsFailed } from "./sections.ts";
import { allRuwat, lengthChoices, measureKinds, mergeKinds, PAGES, pagesOf, unitsOf, type ByKind, type Signs, type What } from "../scripts/madd_collisions.ts";
import { builtFiles, builtMadd } from "./madd_built.ts";
import { checkSajdahPage, LAYOUTS as SAJDAH_LAYOUTS, SAJDAH_DATA, SIGNS_DATA, sajdahPages, sajdahRuwat, viewFile, type LayoutId } from "./sajdah_checks.ts";
import { checkTanwinPage, TANWINS } from "./tanwin_checks.ts";
import { checkForms } from "./form_checks.ts";
import { PACK_HOW, packRoot } from "./packs.ts";
import type { Shaper } from "../src/shape.ts";
import { allPacks, brokenCatalogue, cat, checkPairs, checkRandom, checkVectorsFull, checkVectorsRows, constraintPairs, mismatchesIn, modelCatalogue, MODEL, OPT, partialMismatches, randomChoices, readVectors, ruwatWithConstraints, skipUnset, unboundOf, vectorData, type Vec } from "./pack_checks.ts";
import type { Catalogue } from "../src/options.ts";
import { bundleOf, type Pack } from "../src/pack.ts";

export const sha256 = (...parts: (string | Uint8Array)[]): string => {
  const h = createHash("sha256");
  for (const p of parts) { h.update(p); h.update("\u0000"); }
  return h.digest("hex");
};

/** One check on an item, cached on its own: `key` is the sha256 of the bytes it reads; `run` throws when the item
 *  fails, else returns its contribution (JSON, or a promise of it) to the unit's totals. An item's parts that share work (one view's
 *  layouts) share it through what `prepare` closes over. */
export interface Part {
  name: string;
  key: string;
  run(): unknown;
}
export interface Prepared {
  parts: Part[];
}
/** The one part of an item with a single check: its contribution is the item's own (not under a name). */
const one = (key: string, run: () => unknown): Prepared => ({ parts: [{ name: "", key, run }] });
export interface Unit {
  id: string;
  /** the test files that read this unit's totals: no other may (corpus.ts `corpus`), for they run with it (parts.ts) */
  tests: string[];
  /** the other files whose bytes decide a verdict: read by the checks, not imported (the code key has what is) */
  files: string[];
  /** the CPU time of a whole run of it on a CI machine, in seconds, about (`npm test` prints what each took): what the parts are balanced by */
  cost: number;
  items(): string[];
  /** items per job, and the order of jobs (higher first) */
  chunk: number;
  weight: number;
  /** a worker's setup, once (the font) */
  init?(): Promise<void>;
  prepare(id: string): Prepared;
}

// --- the shaper and font a worker (or the test process) holds ----------------------------------------------------------

let viewCtx: ViewCtx | undefined;
async function initCtx(): Promise<void> {
  if (viewCtx) return;
  const shaper = await loadShaper();
  shaper.placed = new Map();
  viewCtx = { shaper, geom: readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH), fontSha: createHash("sha256").update(fontBytes()).digest("hex") };
}
const ctx = (): ViewCtx => viewCtx ?? (() => { throw new Error("corpus: the unit's init() has not run"); })();

/** The page views' folder (a test may point WEB_CORPUS_VIEWS at a folder of its own). */
export const viewsDir = () => process.env.WEB_CORPUS_VIEWS ?? VIEWS;
const stems = (dir: string, how: string): string[] =>
  readdirSync(need(dir, how)).flatMap((f) => (/^(.+)_p(\d{3})\.json$/.test(f) ? [f.slice(0, -5)] : [])).sort();

/** The fits of the pages a worker draws again (madd's choices, the sajdah counts), by font, layout and page. */
const fitsOf = pageFits();

// --- views: layout.test.ts, parity.test.ts (page views), labels.test.ts ---------------------------------------------------------
// The twenty ruwāt's views of a page are one job: the lines they share are fitted once (view_checks.ts `memoFit`), and a
// view is parsed once for its layouts. Part `views` reads the view alone;
// part `shaped` the view and HarfBuzz's file; part `labels` the view and its rāwī's published catalogue: a catalogue
// whose labels change re-runs only that part.

/** Every answer labels.ts `catalogueLabeller` can give from a catalogue: per category or key and wajh, and per place
 *  only where the place's answer is another (a place entry that labels as its category does changes nothing drawn). */
export function labelsOf(cat: SlimCatalogue): string {
  const label = catalogueLabeller(cat);
  const wujuh = new Map<string, Set<string>>();   // what can be asked of: a key's name before its `@slot`, a category
  for (const k of cat.keys)
    for (const c of [k.key.split("@")[0], k.category ?? ""])
      for (const w of Object.keys(k.labels ?? {})) wujuh.set(c, (wujuh.get(c) ?? new Set()).add(w));
  const out: unknown[] = [];
  for (const [c, ws] of [...wujuh].sort(([a], [b]) => (a < b ? -1 : 1))) for (const wajh of [...ws].sort()) out.push([c, wajh, label({ cat: c, wajh, slot: "" })]);
  for (const k of [...cat.keys].sort((a, b) => (a.key < b.key ? -1 : 1))) {
    const [c, slot] = k.key.split("@");
    if (slot === undefined) continue;
    for (const wajh of Object.keys(k.labels ?? {}).sort()) {
      const at = label({ cat: c, wajh, slot }), any = label({ cat: c, wajh, slot: "" });
      if (JSON.stringify(at) !== JSON.stringify(any)) out.push([k.key, wajh, at]);
    }
  }
  return JSON.stringify(out);
}
const catalogues = new Map<string, { cat: SlimCatalogue; hash: string }>();
function publishedOf(rawi: string): { cat: SlimCatalogue; hash: string } | null {
  let c = catalogues.get(rawi);
  if (!c) {
    const cat = publishedCatalogue(rawi);
    if (!cat) return null;
    c = { cat, hash: sha256(labelsOf(cat)) };
    catalogues.set(rawi, c);
  }
  return c;
}
let shapedTexts: { texts: Set<string>; hash: string } | undefined;
function shaped(): { texts: Set<string>; hash: string } {
  return (shapedTexts ??= { texts: new Set(loadShapes().words.map((w) => w.text)), hash: sha256(readFileSync(SHAPES)) });
}
const pageOf = (id: string) => id.slice(-3);

/** The quarters of the juzʾ (the Indo-Pak divisions): their words by the word before each, the same for every rāwī. */
const QUARTERS = join(REPO, "data/layout/juz_quarters_indopak13.json");
let quarters: { words: ReadonlyMap<string, string>; hash: string } | undefined;
function quarterWords(): { words: ReadonlyMap<string, string>; hash: string } {
  if (!quarters) {
    const dir = viewsDir(), data = JSON.parse(readFileSync(QUARTERS, "utf8")) as { words: Record<string, string>; marks: { at: string }[] };
    const before = wordsBefore(stems(dir, VIEW_HOW).filter((s) => s.startsWith("hafs_p")).map((s) => [+pageOf(s), JSON.parse(readFileSync(join(dir, `${s}.json`), "utf8")) as PageView]));
    const words = marginWords({ words: PARTS.map((p) => data.words[p]), before: data.marks.map((m) => before.get(m.at) ?? m.at) });
    quarters = { words, hash: sha256(JSON.stringify([...words])) };
  }
  return quarters;
}
let fits: { page: string; fit: FitLine } | undefined;
const views: Unit = {
  id: "views",
  tests: ["layout.test.ts", "parity.test.ts", "labels.test.ts", "setting.test.ts"],
  files: [QUARTERS],
  cost: 334,
  items: () => stems(viewsDir(), VIEW_HOW).sort((a, b) => +pageOf(a) - +pageOf(b)),
  chunk: 20,
  weight: 5,
  init: initCtx,
  prepare(id) {
    const bytes = readFileSync(join(viewsDir(), `${id}.json`));
    const hash = sha256(bytes);
    let view: PageView | undefined;
    const parsed = () => (view ??= JSON.parse(bytes.toString("utf8")) as PageView);
    if (fits?.page !== pageOf(id)) fits = { page: pageOf(id), fit: memoFit() };
    const fitLine = fits.fit;
    const parts: Part[] = [{ name: "views", key: hash, run: () => checkView(ctx(), parsed(), fitLine) },
      { name: "shaped", key: sha256(hash, shaped().hash), run: () => checkShaped(shaped().texts, parsed()) },
      { name: "quarters", key: sha256(hash, quarterWords().hash), run: () => checkQuarters(ctx(), parsed(), quarterWords().words, fitLine) }];
    const published = publishedOf(id.replace(/_p\d{3}$/, ""));
    if (published) parts.push({ name: "labels", key: sha256(hash, published.hash), run: () => checkLabels(ctx(), parsed(), published.cat, fitLine) });
    return { parts };
  },
};

// --- the other script and the other layouts: indopak.test.ts, lines.test.ts, pause_signs.test.ts, pause_lines.test.ts ---------
// The assertions of `views` on each other pair of a page layout and a script. The IndoPak words of all the twenty are checked
// in the first layout, with the script's own checks (indopak_checks.ts). The others have the same words, so what is new in them
// is their lines, and most of those are the same in every rāwī: every page of Ḥafṣ and, of the other nineteen, each page in a fifth
// of them, a different fifth from page to page. The Indo-Pak pause signs (pause_checks.ts) are one table for the twenty:
// checked on the same share of the pages, in the pair with the least room for them and in the print's own.

/** Whether a line of the page ends on a word with both a sakt read with it and a pause sign. */
export const saktMeetsPause = (v: PageView): boolean => {
  const sakt = new Set(v.rules.flatMap((r) => (r.wajh === "sakt" ? [r.slot] : [])));
  return v.lines.some((l) => {
    if (l.type !== "text") return false;
    const last = l.items.findLast((i) => i.t === "word");
    return last?.t === "word" && last.pause !== undefined && sakt.has(last.slot);
  });
};

let scripts: ScriptCtx | undefined;
function pairUnit(id: string, layout: keyof typeof PAGES, indopak: boolean, cost: number, pauses = false): Unit {
  const dir = () => (layout === "madinah15" ? viewsDir() : join(REPO, `build/${layout}/page/${layout}`));
  let c: ViewCtx, last: { page: string; fit: FitLine } | undefined;
  return {
    id,
    tests: [pauses ? (id === "pauses" ? "pause_signs.test.ts" : "pause_lines.test.ts") : id === "indopak" ? "indopak.test.ts" : "lines.test.ts"],
    cost,
    files: indopak ? [TEXT] : [],
    items() {
      const all = stems(dir(), VIEW_HOW).sort((a, b) => +pageOf(a) - +pageOf(b));
      if (layout === "madinah15" && !pauses) return all;
      const ruwat = [...new Set(all.map((x) => x.slice(0, -5)))].filter((r) => !beside(r));
      // (a fifth of each rāwī's pages, and of each reading beside the twenty's; and, without a pause table, every page of Khalaf's
      // where a line ends on a word with a sakt and a pause sign, the sign clear of the sīn: view_checks.ts `line_end`)
      return all.filter((x) => x.startsWith("hafs_") || (Math.max(0, ruwat.indexOf(x.slice(0, -5))) + +pageOf(x)) % 5 === 0
        || (!pauses && x.startsWith("khalaf_an_hamzah_") && saktMeetsPause(JSON.parse(readFileSync(join(dir(), `${x}.json`), "utf8")))));
    },
    chunk: 20,
    weight: 4,
    async init() {
      if (c) return;
      const shaper = indopak ? (scripts ??= await scriptCtx()).shaper : (await initCtx(), ctx().shaper);
      shaper.placed ??= new Map();
      c = { shaper, geom: { ...readerGeometry(shaper.upem, textWidthOf(layout), LINE_PITCH), rows: PAGES[layout].rows }, fontSha: shaper.config.sha256! };
    },
    prepare(item) {
      const bytes = readFileSync(join(dir(), `${item}.json`));
      if (last?.page !== pageOf(item)) last = { page: pageOf(item), fit: memoFit() };
      const { fit } = last;
      let view: PageView | undefined, spelt: PageView | undefined;
      const engine = () => (view ??= JSON.parse(bytes.toString("utf8")) as PageView), signed = () => (pauses ? withTable(engine()) : engine());
      const drawn = () => (spelt ??= indopak ? indopakView(signed()) : signed());
      const parts: Part[] = [{ name: "views", key: sha256(bytes), run: () => checkView(c, drawn(), fit) }];
      if (pauses) parts.push({ name: "pauses", key: sha256(bytes), run: () => checkPauses(c, engine(), drawn(), fit) });
      if (indopak && layout === "madinah15") parts.push({ name: "script", key: sha256(bytes), run: () => checkScript(scripts!, engine(), drawn()) });
      return { parts };
    },
  };
}

// --- shapes: parity.test.ts "every word shapes as HarfBuzz shaped it" -----------------------------------------------------

/** The words of HarfBuzz's file an item holds. */
const SLICE = 2000;
const shapes: Unit = {
  id: "shapes",
  tests: ["parity.test.ts"],
  files: [],
  cost: 4,
  items: () => Array.from({ length: Math.ceil(loadShapes().words.length / SLICE) }, (_, i) => String(i * SLICE)),
  chunk: 1,
  weight: 3,
  init: initCtx,
  prepare(id) {
    const { font, font_map, words } = loadShapes();
    const slice = { font, font_map, words: words.slice(+id, +id + SLICE) };
    return one(sha256(JSON.stringify(slice)), () => checkDump(ctx(), slice));
  },
};

// --- global: global.test.ts, a rāwī's pairs and random choices in small items ----------------------------------------------

const PAIRS = 6, RANDOMS = 4;
interface PackSet { packs: Pack[]; hash: string; catHash: string; pairs: Record<string, string>[]; unbound: string[] }
const packSets = new Map<string, PackSet>();
function packSet(rawi: string): PackSet {
  let s = packSets.get(rawi);
  if (!s) {
    const packs = allPacks(rawi);
    // the key is what refuses a choice (pack_checks.ts refusalOf): a page whose words alone changed refuses the same ones
    const h = createHash("sha256");
    for (const p of packs) h.update(JSON.stringify(p));
    const c = cat(rawi);
    s = { packs, hash: h.digest("hex"), catHash: sha256(readFileSync(join(OPT, `${rawi}.json`))), pairs: constraintPairs(c), unbound: unboundOf(rawi, c) };
    packSets.set(rawi, s);
  }
  return s;
}
let choicesAll: ReturnType<typeof randomChoices> | undefined;
const global: Unit = {
  id: "global",
  tests: ["global.test.ts"],
  files: [],
  cost: 12,
  items() {
    const out: string[] = [];
    for (const rawi of ruwatWithConstraints()) {
      const c = cat(rawi);
      out.push(`${rawi}|unbound`);
      for (let i = 0; i * PAIRS < constraintPairs(c).length; i++) out.push(`${rawi}|pairs|${i}`);
      for (let i = 0; i * RANDOMS < 40; i++) out.push(`${rawi}|random|${i}`);
    }
    return out;
  },
  chunk: 16,   // (a rāwī's packs are read once for the items of a job)
  weight: 9,
  prepare(id) {
    const [rawi, kind, n] = id.split("|");
    const s = packSet(rawi);
    if (kind === "unbound") return one(sha256(s.catHash, JSON.stringify(s.unbound)), () => ({ ...EMPTY_GLOBAL, unbound: s.unbound.length, report: s.unbound }));
    if (kind === "pairs") {
      const pairs = s.pairs.slice(+n * PAIRS, (+n + 1) * PAIRS);
      return one(sha256(s.catHash, s.hash, JSON.stringify(pairs)), () => checkPairs(rawi, s.packs, pairs));
    }
    choicesAll ??= randomChoices(ruwatWithConstraints());
    const choices = choicesAll[rawi].slice(+n * RANDOMS, (+n + 1) * RANDOMS);
    return one(sha256(s.catHash, s.hash, JSON.stringify(choices)), () => checkRandom(rawi, s.packs, choices));
  },
};
const EMPTY_GLOBAL = { pairs: 0, refused: 0, unbound: 0, report: [] as string[], random: 0, randomRefused: 0 };

// --- reading: reading.test.ts, the vectors of the model build in ranges of selections ---------------------------------------

const SELECTIONS = 3000;
const CATCH_ON = "warsh";   // the rāwī the broken-input scans of "the vectors catch" run on
const CATCH = ["binds", "drop", "cut"];
let vectors: Record<string, Vec> | undefined;
const vecHashes = new Map<string, string>();
const catalogueOf = new Map<string, Catalogue>();
const broken = new Map<string, Catalogue>();
const reading: Unit = {
  id: "reading",
  tests: ["reading.test.ts"],
  files: [],
  cost: 59,
  items() {
    const d = vectorData();
    if (!d) return [];
    const out: string[] = [];
    for (const r of Object.keys(d.vec).sort()) {
      out.push(`${r}|rows`);
      for (let from = 0; from < d.vec[r].count; from += SELECTIONS) out.push(`${r}|full|${from}`);
      if (r === CATCH_ON) {
        for (const v of CATCH) for (let from = 0; from < d.vec[r].count; from += SELECTIONS) out.push(`${r}|${v}|${from}`);
        out.push(`${r}|skip|0`);
      }
    }
    return out;
  },
  chunk: 1,
  weight: 10,
  prepare(id) {
    const [r, kind, from] = id.split("|");
    vectors ??= readVectors()!;
    const v = vectors[r];
    if (!vecHashes.has(r)) vecHashes.set(r, sha256(readFileSync(join(MODEL(), `options/${r}.json`)), JSON.stringify(v)));
    if (!catalogueOf.has(r)) catalogueOf.set(r, modelCatalogue(r));
    const c = catalogueOf.get(r)!;
    const key = sha256(vecHashes.get(r)!, kind, from ?? "");
    const lo = +from, hi = lo + SELECTIONS;
    if (kind === "rows") return one(key, () => checkVectorsRows(r, c, v));
    if (kind === "full") return one(key, () => checkVectorsFull(r, c, v, lo, hi));
    if (kind === "skip") return one(key, () => partialMismatches(c, v, skipUnset));
    return one(key, () => {
      if (!broken.has(kind)) broken.set(kind, brokenCatalogue(kind, c));
      return mismatchesIn(broken.get(kind)!, v, lo, hi);
    });
  },
};

// --- madd: madd_collisions.test.ts, the madd signs against other ink ---------------------------------------------------------

/** The līn words read with ṭūl: allowed only with the badal's ṭūl (dabba 201-202), its own option at 10:51:7 too. */
const LIN_TUL = { badal: "tul", "badal@10:51:7": "tul", lin_hamz: "tul" };
const INDOPAK13 = { layout: "indopak13", script: "indopak", pauses: "indopak" } as const, INDOPAK16 = { ...INDOPAK13, layout: "indopak16" } as const, INDOPAK15 = { ...INDOPAK13, layout: "indopak15" } as const;
/** A reading beside the twenty (its id has a hyphen: src/ruwat.ts). Where the twenty's pages are sampled or shared out, it
 *  takes no place among them, so that theirs stay what they were. */
const beside = (rawi: string) => rawiOf(rawi) !== rawi;
/** The nineteen of the twenty beside Warsh: a sweep over them gives each its own nineteenth of the pages, so every page is
 *  drawn once. */
export const others = (): string[] => allRuwat().filter((r) => r !== "warsh" && !beside(r));
/** What is measured over all the pages of a layout: whose, which signs, with which choice and settings. */
/** `lengths`: in place of the default reading, every length choice of each rāwī (`lengthChoices`), the pages each changes;
 *  "all": every rāwī with madd data. */
interface Sweep { ruwat: "warsh" | "khallad" | "others" | "all"; kinds: Signs[]; what: What; lengths?: true }
export const SWEEPS = {
  warsh: { ruwat: "warsh", kinds: ["tul", "tawassut", "lin", "squares"], what: {} },
  warsh_lin_tul: { ruwat: "warsh", kinds: ["lin"], what: { choice: LIN_TUL } },
  warsh_indopak: { ruwat: "warsh", kinds: ["tul", "squares"], what: { script: "indopak" } },
  khallad: { ruwat: "khallad", kinds: ["tul"], what: {} },
  others: { ruwat: "others", kinds: ["tul", "tawassut"], what: {} },
  others13_indopak: { ruwat: "others", kinds: ["tul", "tawassut"], what: INDOPAK13 },
  others16_indopak: { ruwat: "others", kinds: ["tul", "tawassut"], what: INDOPAK16 },
  others15_indopak: { ruwat: "others", kinds: ["tul", "tawassut"], what: INDOPAK15 },
} satisfies Record<string, Sweep>;
// --- madd_lengths: madd_lengths.test.ts --------------------------------------------------------------------------------
/** Every length a rāwī can choose for each graded madd kind (the sweeps above read the defaults, and Warsh's badal is qaṣr
 *  by default); and on a print's pages in the IndoPak script, where a sign can meet the line above. A unit of their own, so
 *  that CI's parts stay even. */
export const LENGTH_SWEEPS = {
  lengths: { ruwat: "all", kinds: ["tul", "tawassut"], what: {}, lengths: true },
  lengths15_indopak: { ruwat: "warsh", kinds: ["tul", "tawassut"], what: INDOPAK15, lengths: true },
  khallad16_indopak: { ruwat: "khallad", kinds: ["tul"], what: INDOPAK16 },
} satisfies Record<string, Sweep>;
const sweep = (name: string) => ({ ...SWEEPS, ...LENGTH_SWEEPS })[name as keyof typeof SWEEPS | keyof typeof LENGTH_SWEEPS] as Sweep;
const maddUnit = (id: string, tests: string[], cost: number, sweeps: Record<string, Sweep>): Unit => ({
  id,
  tests,
  cost,
  files: [],
  items() {
    if (!builtMadd()) return [];
    // (by the pages drawn, so that a job's items are the same pages under other choices and share their fits: `fitsOf`)
    const at = (item: string) => { const [name, , pages] = item.split("|"), { what } = sweep(name); return `${what.script ?? "madinah"} ${what.layout ?? "madinah15"} ${pages.split(",")[0].padStart(3, "0")}`; };
    return Object.entries(sweeps).flatMap(([name, { ruwat, what, lengths }]) => {
      const layout = what.layout ?? "madinah15", rest = others();
      if (!builtMadd("hafs", layout)) return [];
      if (lengths) return (ruwat === "all" ? allRuwat() : [ruwat]).flatMap((rawi) => lengthChoices(rawi, layout).flatMap((l) =>
        unitsOf(rawi, l.pages).map((u) => `${name}|${rawi}|${u.pages.join(",")}|${l.name}`)));
      const units = ruwat === "others" ? unitsOf(rest, (r) => pagesOf(layout, rest.length, rest.indexOf(r))) : unitsOf(ruwat, pagesOf(layout));
      return units.map((u) => `${name}|${u.rawi}|${u.pages.join(",")}`);
    }).map((item) => [at(item), item] as const).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)).map(([, item]) => item);
  },
  chunk: 8,
  weight: 6,
  prepare(id) {
    const [name, rawi, list, length] = id.split("|"), pages = list.split(",").map(Number);
    const { kinds, what: own } = sweep(name);
    const what = length ? { ...own, choice: lengthChoices(rawi, own.layout).find((l) => l.name === length)!.choice } : own;
    const fitFor = (page: number) => fitsOf(`${what.script ?? "madinah"} ${what.layout ?? "madinah15"} ${page}`);
    return one(sha256(id, JSON.stringify(what), ...builtFiles(rawi, bundleOf(pages[0]), what.layout).map((f) => readFileSync(f))), () => measureKinds(rawi, pages, kinds, undefined, { ...what, fitFor }));
  },
});
const madd = maddUnit("madd", ["madd_collisions.test.ts"], 280, SWEEPS), madd_lengths = maddUnit("madd_lengths", ["madd_lengths.test.ts"], 180, LENGTH_SWEEPS);
/** What a sweep of the unit `madd` or `madd_lengths` found over all its pages. */
export const sweepOf = (contrib: Record<string, ByKind>, name: keyof typeof SWEEPS | keyof typeof LENGTH_SWEEPS): ByKind =>
  mergeKinds(Object.entries(contrib).flatMap(([id, c]) => (id.startsWith(`${name}|`) ? [c] : [])), sweep(name).kinds);

// --- sajdahs: sajdahs.test.ts, every page with a sajdah of any count, for every rāwī on every layout ---------------------------

let indopakShaper: Shaper | undefined;
/** The font of each script, its placed words kept (src/shape.ts `placed`). */
async function initBoth(): Promise<void> {
  await initCtx();
  if (!indopakShaper) {
    indopakShaper = await loadIndopak();
    indopakShaper.placed = new Map();
  }
}
const sajdahs: Unit = {
  id: "sajdahs",
  tests: ["sajdahs.test.ts"],
  files: [SAJDAH_DATA, SIGNS_DATA],
  cost: 45,
  items: () => SAJDAH_LAYOUTS.flatMap(([id, dir, first, last]) => {
    const pages = sajdahPages(id === "madinah15" ? viewsDir() : dir, first, last);
    return sajdahRuwat().flatMap((rawi) => pages.map((p) => `${id}|${rawi}|${p}`));
  }),
  chunk: 14,
  weight: 5,
  init: initBoth,
  prepare(item) {
    const [id, rawi, page] = item.split("|") as [LayoutId, string, string];
    const dir = id === "madinah15" ? viewsDir() : SAJDAH_LAYOUTS.find((l) => l[0] === id)![1];
    const bytes = readFileSync(viewFile(dir, rawi, +page));
    const fit = (indopak: boolean) => fitsOf(`${indopak ? "indopak" : "madinah"} sajdah ${id} ${page}`);
    return one(sha256(bytes), () => checkSajdahPage({ madinah: ctx().shaper, indopak: indopakShaper!, fit }, JSON.parse(bytes.toString("utf8")), id, rawi));
  },
};

// --- tanwin: over_signs.test.ts, the small ḍammah at each of its places, in both scripts ------------------------------------

const tanwin: Unit = {
  id: "tanwin",
  tests: ["over_signs.test.ts"],
  files: [],
  cost: 15,
  items() {
    const ruwat = [...new Set(stems(viewsDir(), VIEW_HOW).map((x) => x.slice(0, -5)))];
    return ["madinah", "indopak"].flatMap((script) => ruwat.flatMap((rawi) => TANWINS.map((p) => `${script}|${rawi}|${p}`)));
  },
  chunk: 12,
  weight: 5,
  init: initBoth,
  prepare(item) {
    const [script, rawi, page] = item.split("|");
    const bytes = readFileSync(viewFile(viewsDir(), rawi, +page)), indopak = script === "indopak";
    return one(sha256(bytes), () => checkTanwinPage(indopak ? indopakShaper! : ctx().shaper, ctx().shaper, JSON.parse(bytes.toString("utf8")), indopak, undefined, fitsOf(`${script} tanwin ${page}`)));
  },
};

const indopak = pairUnit("indopak", "madinah15", true, 221), lines13 = pairUnit("lines13", "indopak13", false, 62), lines13_indopak = pairUnit("lines13_indopak", "indopak13", true, 56);
const lines16 = pairUnit("lines16", "indopak16", false, 58), lines16_indopak = pairUnit("lines16_indopak", "indopak16", true, 54);
const lines15 = pairUnit("lines15", "indopak15", false, 57), lines15_indopak = pairUnit("lines15_indopak", "indopak15", true, 50);
const pauses = pairUnit("pauses", "madinah15", false, 114, true), pauses13_indopak = pairUnit("pauses13_indopak", "indopak13", true, 103, true), pauses16_indopak = pairUnit("pauses16_indopak", "indopak16", true, 95, true), pauses15_indopak = pairUnit("pauses15_indopak", "indopak15", true, 89, true);
// --- forms: forms.test.ts, every word form a rāwī's packs and stop data draw, placed alone ------------------------------------

/** An item is a rāwī's bundle of eight pages, `rawi|001`, the readings beside the twenty as any other; the rāwīs of a bundle
 *  stand together, so that a job places a word they share once. */
const forms: Unit = {
  id: "forms",
  tests: ["forms.test.ts"],
  files: [],
  cost: 46,
  items() {
    const root = need(packRoot(), PACK_HOW);
    return readdirSync(root, { withFileTypes: true }).filter((d) => d.isDirectory())
      .flatMap((d) => readdirSync(join(root, d.name)).flatMap((f) => (/^p\d{3}-\d{3}\.json$/.test(f) ? [`${d.name}|${f.slice(1, 4)}`] : [])))
      .map((id) => { const [rawi, first] = id.split("|"); return [`${first} ${rawi}`, id]; }).sort(([a], [b]) => (a < b ? -1 : 1)).map(([, id]) => id);
  },
  chunk: 22,
  weight: 5,
  init: initCtx,
  prepare(id) {
    const [rawi, first] = id.split("|"), file = `${bundleOf(+first)}.json`;
    const pack = readFileSync(join(packRoot(), rawi, file)), stops = readFileSync(join(packRoot(), "../../stop/madinah15", rawi, file));
    return one(sha256(pack, stops), () => checkForms(ctx().shaper, JSON.parse(pack.toString("utf8")), JSON.parse(stops.toString("utf8"))));
  },
};

export const UNITS: Record<string, Unit> = { views, indopak, lines13, lines13_indopak, lines16, lines16_indopak, lines15, lines15_indopak, pauses, pauses13_indopak, pauses16_indopak, pauses15_indopak, madd, madd_lengths, sajdahs, tanwin, forms, shapes, global, reading };

// --- one job: what a worker (or the main thread, inline) does ---------------------------------------------------------------

/** `cached`: the keys an item's parts passed under (corpus.ts's cache). */
export interface Job { unit: string; items: { id: string; cached?: Record<string, string> }[] }
export interface PartResult {
  key: string;
  /** the part's key is its cached one: the cached contribution stands */
  hit?: true;
  c?: unknown;
}
export interface ItemResult {
  unit: string;
  id: string;
  /** how long it took, in ms */
  ms: number;
  parts?: Record<string, PartResult>;
  /** the failed sections (`tag: message`), tag first */
  fail?: string[];
}
export async function runJob(job: Job): Promise<ItemResult[]> {
  const unit = UNITS[job.unit];
  await unit.init?.();
  const out: ItemResult[] = [];
  for (const { id, cached } of job.items) {
    const parts: Record<string, PartResult> = {};
    const fail: string[] = [], t0 = performance.now();
    try {
      for (const part of unit.prepare(id).parts) {
        if (cached?.[part.name] === part.key) { parts[part.name] = { key: part.key, hit: true }; continue; }
        try {
          parts[part.name] = { key: part.key, c: await part.run() };
        } catch (e) {
          fail.push(...(e instanceof SectionsFailed ? e.fails : [`crash: ${messageOf(e)}`]));
        }
      }
    } catch (e) {
      fail.push(`crash: ${messageOf(e)}`);
    }
    out.push({ unit: job.unit, id, ms: performance.now() - t0, ...(fail.length ? { fail } : { parts }) });
  }
  return out;
}
