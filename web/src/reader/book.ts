/** What is read once at the start and stays for the life of the document (the layout, its sūrahs and ruwāt), and the
 *  files of a reading, loaded as they are asked for and kept. */
import { opened as openingIn } from "../opening.ts";
import { MADINA, Shaper, INDOPAK } from "../shape.ts";
import type { PauseTable, PrintSigns } from "../pausesigns.ts";
import { readSettings, visitOf, EDITION_STORE, findPage, wordSlots, offeredLayouts, openLayout, linkLayout, linkSlot, type Layout, type Script, type PauseSet } from "../edition.ts";
import type { PageView } from "../layout.ts";
import { defaultView, type Pack } from "../pack.ts";
import { openSource, waysSource } from "../source.ts";
import { Readings, type DataIndex, type ReadFile } from "../readings.ts";
import { fetchBytes, during, fetchJson } from "../load.ts";
import { ayahPage, type AyahIndex, type HafsAyat } from "../nav.ts";
import { isArabic, saidFull, saidQari } from "../i18n.ts";
import { requestedRawi } from "../link.ts";
import { readingFor, rawiOf, type RawiEntry } from "../ruwat.ts";
import { makeBeside } from "../beside.ts";
import type { Catalogue } from "../options.ts";
import type { Site } from "./types.ts";
import { state } from "./state.ts";

export let madina: Shaper;
export let opened: { layouts: Layout[]; hash: string; layout: Layout; files: { site: Site; index: DataIndex; json: ReadFile; readings: Readings; }; missing: string | null; };
export let ip: Shaper | null;
let ipPauses: PauseTable | null;
/** The layout read, and those the site offers (src/edition.ts): one for the life of the document. */
export let layout: Layout;
export let layouts: Layout[];
export let site: Site;
export let index: DataIndex;
export let json: ReadFile;
export let readings: Readings;
/** The rāwī's names (site.json `ruwat`): `label` in running text and the page heading, `full` in the bar. In the Arabic
 *  interface they are the data's Arabic names: `en` the name alone, `label` with his qāriʾ where the English has it. */
export let ruwatSaid: RawiEntry[];
export let RAWI: Map<string, RawiEntry>;
export let NAMES: Record<string, string>;
export let ruwat: string[];
/** The readings beside the twenty (src/beside.ts): nothing of them is asked for while Settings has them off. */
export let beside: ReturnType<typeof makeBeside>;
/** The layout's pages, every rāwī's alike. */
export let allPages: number[];
/** A stored value, or null where the browser keeps none. */
export function kept(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}
/** The settings this visit is drawn by (src/edition.ts): the reader's stored ones, but for what a link to another layout brings. */
export const settings = readSettings(kept(EDITION_STORE));
/** Which of them are this visit's alone, once the layout is open: a setting the reader changes goes through its `set`. */
export let visit: ReturnType<typeof visitOf>;
export const keepSettings = () => { try { localStorage.setItem(EDITION_STORE, JSON.stringify(visit.stored())); } catch { /* private mode: the link holds the layout */ } };
/** The last rāwī and page read, to resume there when the URL names none (the hash wins). */
export const READER = "al-mushaf:reader:v1";

const loadMadina = () =>
  // the font's URL carries the hash of its bytes (vite.config.ts), so the browser may keep it for good (_headers)
  fetchBytes(`/${MADINA.file}${typeof __FONT_V__ === "string" ? `?v=${__FONT_V__}` : ""}`, { what: "the font", headersMs: 30_000, stallMs: 30_000 })
    .then((b) => during("the text shaper would not start", () => Shaper.load(b, MADINA)));
/** The IndoPak script's shaper: its font is fetched only when the script is chosen; a failure is forgotten. */
let indopak: Promise<Shaper> | null = null;
export function loadIndopak(): Promise<Shaper> {
  if (!indopak) {
    indopak = fetchBytes(`/${INDOPAK.file}${typeof __FONT_IP_V__ === "string" ? `?v=${__FONT_IP_V__}` : ""}`, { what: "the IndoPak font", headersMs: 30_000, stallMs: 30_000 })
      .then((b) => Shaper.load(b, INDOPAK));
    indopak.catch(() => { indopak = null; });
  }
  return indopak;
}
/** The Indo-Pak pause signs' table: fetched only when they are chosen; a failure is forgotten. */
let pauseTable: Promise<PauseTable> | null = null;
export function loadPauses(): Promise<PauseTable> {
  if (!pauseTable) {
    pauseTable = import("../pause_table.ts").then((m) => m.table);
    pauseTable.catch(() => { pauseTable = null; });
  }
  return pauseTable;
}
/** The 16-line print's pause signs: fetched only when one of its pages is shown with the app's own signs; a failure is forgotten. */
let printTable: Promise<PrintSigns> | null = null;
export function loadPrint(): Promise<PrintSigns> {
  if (!printTable) {
    printTable = import("../pause_print16.ts").then((m) => m.table);
    printTable.catch(() => { printTable = null; });
  }
  return printTable;
}
const siteJson = (base: string) => fetchJson<Site>(`${base}/site.json`, { what: "the site's list of sūrahs and ruwāt (site.json)" });
/** The readings, one index for every layout: asked for once (again after a failure). */
let source: ReturnType<typeof openSource> | null = null;
function theSource() {
  if (!source) { source = openSource(); source.catch(() => { source = null; }); }
  return source;
}
/** A layout's files: its site.json (`got` where it is in hand), and its pages out of the readings. */
export async function loadLayout(l: Layout, got?: Site) {
  const [site, { index, json }] = await Promise.all([got ?? siteJson(l.base), theSource()]);
  return { site, index, json, readings: new Readings(index, l.id, json) };
}
/** The files a change of layout needs before anything is kept: the rāwī's options there, and the page there of the word
 *  the reader is at (`word`; `page` where he is at no word). */
export async function pageThere(to: Layout, there: Awaited<ReturnType<typeof loadLayout>>, rawi: string, word: string | null, page?: number) {
  const a = there.site.ayat?.hafs ?? there.site.ayat?.[rawi];
  const ix = a && word ? (await fetchJson<{ surahs: AyahIndex }>(`${to.base}/${a.file}`, { what: `the āyah index ${a.file}` })).surahs : null;
  const [s, n] = (word ?? "").split(":").map(Number);
  await Promise.all([there.readings.catalogue(rawi), there.readings.page(rawi, (ix && ayahPage(ix, s, n)) || page || there.site.surahs[0].page)]);
}
/** Their tree while they are on and it is open; null: the twenty alone. */
export const ways = () => (settings.ways ? beside.tree : null);
export const isBeside = (id: string) => !!ways()?.besides.some((b) => b.id === id);
/** The readings a rāwī's or a beside reading's pages are in. */
export const readingsOf = (id: string): Readings => (beside.tree?.besides.some((b) => b.id === id) ? beside.tree.readings : readings);
/** The reading opened for an id a link, a bookmark or the store has (src/ruwat.ts); null: no such rāwī. */
export const here = (id: string) => readingFor(id, (r) => ruwat.includes(r) || isBeside(r));
/** The rāwī's āyah numbering (site.json `ayat`): a reading beside the twenty is numbered as his. */
export const numberingOf = (id: string) => site.ayat?.[rawiOf(id)];

/** A file of the layout read, by its name in site.json. */
const atBase = (file: string) => `${layout.base}/${file}`;
export async function loadPack(rawi: string, page: number): Promise<Pack> {
  const pack = await readingsOf(rawi).pack(rawi, page);
  if (!pack) throw new Error(`the readings have no page ${page} of ${rawi}`);
  return pack;
}
export const catalogues = new Map<string, Catalogue>();
export async function loadCat(rawi: string): Promise<Catalogue> {
  const c = await readingsOf(rawi).catalogue<Catalogue>(rawi);
  catalogues.set(rawi, c);
  return c;
}
const defaults = new WeakMap<Pack, PageView>();
export const defaultOf = (p: Pack) => { if (!defaults.has(p)) defaults.set(p, defaultView(p)); return defaults.get(p)!; };
/** The āyah indexes, one per numbering (site.json `ayat`), loaded when first needed. */
const ayahIx = new Map<string, Promise<AyahIndex>>();
/** Of the indexes that have arrived: Ḥafṣ's numbers for the sūrahs that numbering divides otherwise (src/nav.ts). */
export const hafsNow = new Map<string, HafsAyat>();
export function ayahIndexOf(rawi: string): Promise<AyahIndex> | null {
  const a = numberingOf(rawi);
  if (!a) return null;
  if (!ayahIx.has(a.file)) {
    const p = fetchJson<{ surahs: AyahIndex; hafs?: HafsAyat }>(atBase(a.file), { what: `the āyah index ${a.file}` })
      .then((j) => { hafsNow.set(a.file, j.hafs ?? {}); return j.surahs; });
    p.catch(() => ayahIx.delete(a.file));
    ayahIx.set(a.file, p);
  }
  return ayahIx.get(a.file)!;
}
/** The page of the layout read that holds a word (a change of layout keeps the reader at the same words). */
export async function pageOfSlot(rawi: string, slot: string): Promise<number> {
  const [surah, ayah] = slot.split(":").map(Number);
  let guess = allPages[0];
  try {
    // a slot is numbered as Ḥafṣ counts; the words of the pages settle what the index does not
    const ix = await (ayahIndexOf("hafs") ?? ayahIndexOf(rawi));
    guess = (ix && ayahPage(ix, surah, ayah)) || guess;
    return await findPage(slot, guess, allPages[0], allPages[allPages.length - 1], async (page) => wordSlots((await loadPack(rawi, page)).view));
  } catch (e) {
    console.error(e);
    return guess;   // (the draw says what would not load)
  }
}

/** Reads what every page needs: the text shaper, the layout asked for and its readings. Awaited before anything else is done. */
export async function openBook() {
  try { state.resumed = JSON.parse(kept(READER) ?? "null"); } catch { /* bad */ }
  // the font and the pause signs are asked for along with the layout: those the link's layout would bring, where it names one
  const early = { ...settings }, asked = linkLayout(location.hash, location.search);
  visitOf(early, asked, asked ?? early.layout);
  // (with the script IndoPak the first page waits for its font; without the font it is drawn in Madinah)
  const fontOf = (s: Script) => (s === "indopak" ? loadIndopak().catch((e) => { console.error(e); return null; }) : null);
  const pausesOf = (p: PauseSet) => (p === "indopak" ? loadPauses().catch((e) => { console.error(e); return null; }) : null);
  const earlyFont = fontOf(early.script), earlyPauses = pausesOf(early.pauses);
  // each load names itself: a failure here reaches the start-up error box (src/startup.ts) with the cause, not a blank page
  const inNow = <T>(part: string) => (x: T): T => { openingIn(part); return x; };
  [madina, opened] = await Promise.all([
    loadMadina().then(inNow("font")),
    // the root's site.json lists the layouts; the one asked (by the link, else the setting), else the default
    Promise.all([siteJson(""), theSource()]).then(inNow("site")).then(async ([root]) => {
      const layouts = offeredLayouts(root), hash = location.hash;
      const got = await openLayout(linkLayout(hash, location.search) ?? settings.layout, layouts, async (l) => {
        const files = await loadLayout(l, l.base === "" ? root : undefined);
        if (l !== layouts[0]) {
          const asked = requestedRawi(hash, location.search) ?? state.resumed?.rawi ?? "warsh";
          await pageThere(l, files, files.index.layouts[l.id]?.options[asked] ? asked : "warsh", linkSlot(hash) ?? state.resumed?.slot ?? null, state.resumed?.layout === l.id ? state.resumed.page : undefined);
        }
        return files;
      });
      openingIn("layout");
      return { ...got, layouts, hash };
    }),
  ]);
  /** The layout read, and those the site offers (src/edition.ts): one for the life of the document. */
  ({ layout, layouts } = opened);
  ({ site, index, json, readings } = opened.files);
  visit = visitOf(settings, linkLayout(opened.hash, location.search), layout.id);
  // (where the link's layout could not be had, what was asked for early may not be what this visit takes)
  ip = await (settings.script === early.script ? earlyFont : fontOf(settings.script));
  ipPauses = await (settings.pauses === early.pauses ? earlyPauses : pausesOf(settings.pauses));
  state.script = ip ? "indopak" : "madinah";
  state.shaper = ip ?? madina;
  state.pauses = ipPauses;
  ruwatSaid = site.ruwat.map((r): RawiEntry => (!isArabic() ? r
    : { ...r, en: r.ar.split(" عن ")[0], label: r.label === r.full ? saidFull(r) : r.ar, full: saidFull(r), qariEn: saidQari(r.qari, r.qariEn) }));
  RAWI = new Map(ruwatSaid.map((r) => [r.id, r]));
  NAMES = Object.fromEntries(ruwatSaid.map((r) => [r.id, r.label]));

  // --- data, loaded lazily and cached -------------------------------------------------------------------

  ruwat = readings.ruwat.sort((a, b) => (a === "hafs" ? -1 : b === "hafs" ? 1 : a.localeCompare(b)));
  beside = makeBeside(waysSource, layout.id);
  allPages = [];
  for (let p = Math.max(readings.span[0], layout.first); p <= Math.min(readings.span[1], layout.last); p++) allPages.push(p);
}

/** Two readers' names where a word of each is said beside the other: the short ones where they tell the two apart. */
export function pairNames(a: string, b: string): [string, string] {
  const x = RAWI.get(a), y = RAWI.get(b);
  return x && y && x.en !== y.en && rawiOf(a) === a && rawiOf(b) === b ? [x.en, y.en] : [NAMES[a] ?? a, NAMES[b] ?? b];
}
