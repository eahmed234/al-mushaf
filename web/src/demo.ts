/** The options preview: pick a rāwī and a page (or a sūrah), see it drawn, and switch every option the uṣūl or the
 *  farsh offer for that rāwī. Pages come from the reading packs (pack/v{PACK_SCHEMA}/index.json, the files the apps
 *  read too: docs/packs.md; src/pack.ts resolves any choice by lookup); a page with no pack, where a rāwī has one
 *  exported, is a default view only. The page layout and the script are settings (src/edition.ts). State lives in the URL
 *  hash. The page knows no qirāʾāt rule: keys, wujūh, labels, cites and constraints are the published catalogue's and the
 *  packs'. */
import { INDOPAK, MADINA, Shaper } from "./shape.ts";
import { indopakView, ownHamzah, respell, respellPhrase } from "./indopak.ts";
import { signsBefore, withPauseSigns, type PauseTable } from "./pausesigns.ts";
import { carryHash, EDITION_STORE, findPage, layoutNotice, linkLayout, linkSlot, offeredLayouts, openLayout, placeIn, PAUSES_NOTICE, readSettings, SCRIPT_NOTICE, STOPS_NOTICE, textWidth, withLayout, wordSlots, type Layout, type PauseSet, type SavedPlace, type Script } from "./edition.ts";
import { drawnText, verseOf, fitNatural, type RukuMark, hitTest, pieces, tulShape, sliceGeometry, widestLine, type DrawList, type Item, type PageView } from "./layout.ts";
import { fitDigitalKhatt, fitMadina } from "./justify.ts";
import { layoutSpaced, PAGE_PX, pagePitch, readerGeometry } from "./setting.ts";
import { prefetchAround } from "./prefetch.ts";
import { PHONE } from "./screen.ts";
import { toCanvas, toSVG } from "./paint.ts";
import { SLICE_STYLE } from "./style.ts";
import { catalogueLabeller, FEATURE_CAT, FEATURE_LABELS } from "./labels.ts";
import { changedSlots, defaultView, farshFeature, farshText, indices, pageChoice, resolve, Refused, type Bundle, type Choice, type Pack, type Refusal } from "./pack.ts";
import { packSource, webSource } from "./source.ts";
import { during, fetchBytes, fetchJson, LoadError, startupMessage } from "./load.ts";
import { versionLine } from "./version.ts";
import { ayahPage, foldArabic, foldLatin, matchSurahs, type AyahIndex } from "./nav.ts";
import { announcement, esc, textLayer, textLayerHtml } from "./a11y.ts";
import { requestedRawi, unknownRawiNotice } from "./link.ts";
import { MaddData, useMaddBase } from "./madd_data.ts";
import { KEY_SIGNS, KEY_SQUARES, lengthNames, maddBarSlots, maddNotice, maddShown, readMadd, squareSlots, type MaddShown } from "./madd_reader.ts";
import { chosenValue, composed, StopData, stopBlockers, stopForms, stopItems, stopStarts, stopValues, stopWays, useStopBase, type AtStop, type StopBundle, type StopOn, type StopRow } from "./stops.ts";
import { stopSet, stopsOf, stopWords, type StopChoice } from "./stopset.ts";
import type { RawiEntry } from "./ruwat.ts";
import { eachAlone, stopGroups, type GroupWay, type Name, type StopGroup, type StopSection } from "./stopgroups.ts";
import { SHAWAHID_SCHEMA, baytsOf, farshShahid, formRules, shahidLine, shahidOf, together, type Shahid, type Shawahid } from "./shawahid.ts";
import { ayahOf, citeLine, decodeHash, encodeHash, linkWujuh, offered, pageKeys, placeOf, rowWujuh, wholeChoice, type Catalogue, type CatKey, type PageKey } from "./options.ts";
import { admit, offer, open, press, settle, type Settled } from "./settle.ts";
import { pageAt, speed, type Turn } from "./turn.ts";
import { makeTurner } from "./turner.ts";
import { drawingKey, Recent } from "./prepared.ts";
import { backStack } from "./backstack.ts";
import { monoStyle } from "./mono.ts";
import { PAGE_MARKS, readColour, THEME_COLOR, themeOf, type PageColour, type Theme } from "./theme.ts";
import { nightStyle } from "./night.ts";
import { cardRules, placeLine, wordPlace } from "./card.ts";
import { browserWake, wakeKeeper } from "./wake.ts";
import { dragToClose } from "./sheetdrag.ts";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const rawiSel = $<HTMLSelectElement>("rawi"), pageIn = $<HTMLInputElement>("page");
const prev = $<HTMLButtonElement>("prev"), next = $<HTMLButtonElement>("next"), pageInfo = $("pageinfo");
const marks = $<HTMLInputElement>("marks"), painter = $<HTMLSelectElement>("painter");
const rukuBox = $<HTMLInputElement>("ruku"), maddBox = $<HTMLInputElement>("madd");
const fitSel = $<HTMLSelectElement>("fit"), hlBox = $<HTMLInputElement>("highlight"), copyBtn = $<HTMLButtonElement>("copy");
const stats = $("stats"), main = $("pages"), notices = $("notices"), panel = $("panel"), panelBody = $("panel-body");
const card = $("card"), scrim = $("scrim"), errorBox = $("error");
const optBtn = $<HTMLButtonElement>("options-open"), keyBtn = $<HTMLButtonElement>("key-open"), viewBtn = $<HTMLButtonElement>("view-open");
const gotoBtn = $<HTMLButtonElement>("goto-open"), posBtn = $<HTMLButtonElement>("pos"), keyEl = $("key"), viewEl = $("view-menu");
const rawiBtn = $<HTMLButtonElement>("rawi-open"), rawiSheet = $("rawi-sheet"), gotoEl = $("goto");
const zoomBtn = $<HTMLButtonElement>("zoom-mode"), zoomMenu = $("zoom-menu");
const firstRunBox = $("firstrun"), linkNote = $("linknote"), editionNote = $("editionnote"), live = $("live");
const topNotes = [firstRunBox, linkNote, editionNote];
const cmpBtn = $<HTMLButtonElement>("cmp-open"), cmpDone = $<HTMLButtonElement>("cmp-done"), cmpA = $<HTMLButtonElement>("cmp-a"), cmpB = $<HTMLButtonElement>("cmp-b");
/** `?dev`: the margin line numbers, the timing line, the Painter choice, the slot range in the heading, an error's stack. */
const DEV = new URLSearchParams(location.search).has("dev");
document.body.classList.toggle("dev", DEV);
/** The page's style: the node scripts' default (style.ts), the margin line numbers only under ?dev. */
const DAY_STYLE = DEV ? SLICE_STYLE : { ...SLICE_STYLE, lineNumbers: null };
const NIGHT_STYLE = nightStyle(DAY_STYLE), MONO_STYLE = monoStyle(DAY_STYLE);
/** The style the pages are drawn with now (applyTheme). */
let PAGE_STYLE = DAY_STYLE;
/** A phone: the page alone, the bars summoned by a tap (src/screen.ts). */
const phone = () => matchMedia(PHONE).matches;
const arDigits = (n: number | string) => String(n).replace(/\d/g, (d) => "٠١٢٣٤٥٦٧٨٩"[+d]);
const CLOSE_ICON = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>`;

/** The outer margin for the rukūʿ marks, px on the 1040 px page (about the scan's proportion: its margin column is
 *  some 4% of the page's width, with the stack's own white beside it). */
const RUKU_MARGIN = 56;

interface Site {
  views: { file: string; ruwat: Record<string, number[]> };
  /** `en`: KFGQPC's Latin name (assets.mjs; absent when its data was not on disk). */
  surahs: { n: number; name: string | null; en?: string | null; page: number }[];
  /** The juzʾ each page begins in, page 1 first (assets.mjs, from KFGQPC's Ḥafṣ data; absent without it). */
  juz?: number[];
  /** The twenty ruwāt in the canonical order (assets.mjs, src/ruwat.ts: mushaf_core/ruwat.py, data/readers.yaml). */
  ruwat: RawiEntry[];
  /** Per rāwī: the āyah index of his numbering (src/nav.ts), the count's id and name; `ruling: false` for Ḥafṣ's count
   *  kept with no ruling yet (data/layout/numbering.yaml). */
  ayat: Record<string, { file: string; count: string; name: string; ruling?: false }>;
  /** The page each juzʾ starts on (its first āyah's page; with KFGQPC's data). */
  juzStart?: number[];
  /** The verses that give the rulings (src/shawahid.ts): the file's path. */
  shawahid?: string;
}

const t0 = performance.now();
/** A stored value, or null where the browser keeps none. */
function kept(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}
/** The reader's settings as stored (src/edition.ts): the page layout, the script and the pause signs. */
const settings = readSettings(kept(EDITION_STORE));
const keepSettings = () => { try { localStorage.setItem(EDITION_STORE, JSON.stringify(settings)); } catch { /* private mode: the link holds the layout */ } };

const loadMadina = () =>
  // the font's URL carries the hash of its bytes (vite.config.ts), so the browser may keep it for good (_headers)
  fetchBytes(`/${MADINA.file}${typeof __FONT_V__ === "string" ? `?v=${__FONT_V__}` : ""}`, { what: "the font", headersMs: 30_000, stallMs: 30_000 })
    .then((b) => during("the text shaper would not start", () => Shaper.load(b, MADINA)));
/** The IndoPak script's shaper: its font is fetched only when the script is chosen; a failure is forgotten. */
let indopak: Promise<Shaper> | null = null;
function loadIndopak(): Promise<Shaper> {
  if (!indopak) {
    indopak = fetchBytes(`/${INDOPAK.file}${typeof __FONT_IP_V__ === "string" ? `?v=${__FONT_IP_V__}` : ""}`, { what: "the IndoPak font", headersMs: 30_000, stallMs: 30_000 })
      .then((b) => Shaper.load(b, INDOPAK));
    indopak.catch(() => { indopak = null; });
  }
  return indopak;
}
/** The Indo-Pak pause signs' table: fetched only when they are chosen; a failure is forgotten. */
let pauseTable: Promise<PauseTable> | null = null;
function loadPauses(): Promise<PauseTable> {
  if (!pauseTable) {
    pauseTable = import("./pause_table.ts").then((m) => m.table);
    pauseTable.catch(() => { pauseTable = null; });
  }
  return pauseTable;
}
const siteJson = (base: string) => fetchJson<Site>(`${base}/site.json`, { what: "the site's list of sūrahs and ruwāt (site.json)" });
/** A layout's files: its site.json and its packs, under its base. */
async function loadLayout(l: Layout) {
  const [site, source] = await Promise.all([siteJson(l.base), webSource(l.base)]);
  if (source.index.layout !== l.id) throw new Error(`${l.base}: the packs are of ${source.index.layout}, not ${l.id}`);
  return { site, source };
}
// each load names itself: a failure here reaches the start-up error box (src/startup.ts) with the cause, not a blank page
const [madina, opened, ip, ipPauses] = await Promise.all([
  loadMadina(),
  // the root's site.json lists the layouts; the one asked (by the link, else the setting), else the default
  siteJson("").then(async (root) => {
    const layouts = offeredLayouts(root);
    const got = await openLayout(linkLayout(location.hash, location.search) ?? settings.layout, layouts, async (l) =>
      // the default: the site's own packs (the web demo) or the app's store (app.ts); src/source.ts
      l.base ? loadLayout(l) : { site: root, source: await packSource() });
    return { ...got, layouts, root };
  }),
  // (with the script saved as IndoPak the first page waits for its font; without the font it is drawn in Madinah)
  settings.script === "indopak" ? loadIndopak().catch((e) => { console.error(e); return null; }) : null,
  settings.pauses === "indopak" ? loadPauses().catch((e) => { console.error(e); return null; }) : null,
]);
/** The layout read, and those the site offers (src/edition.ts): one for the life of the document. */
const { layout, layouts } = opened;
const { site, source } = opened.files;
/** The verses of the rulings are the root's alone. */
const shawahidFile = opened.root.shawahid;
useStopBase(layout.base);
useMaddBase(layout.base);
/** The script drawn, and its shaper: everything on the page and every word drawn beside it. */
let script: Script = ip ? "indopak" : "madinah";
let shaper = ip ?? madina;
/** The Indo-Pak pause signs while they are the ones drawn; null: the pages' own (the Madinah print's). */
let pauses: PauseTable | null = ipPauses;
const packIndex = source.index;
$("version").textContent = versionLine(packIndex);   // which data this is, for a bug report (the View sheet's last line)
/** Per rāwī: [bundle, first page, last page, file]. */
const bundles: Record<string, [bundle: string, first: number, last: number, file: string][]> = {};
for (const [key, e] of Object.entries(packIndex.bundles)) {
  const [rawi, bundle] = key.split("/");
  (bundles[rawi] ??= []).push([bundle, e.pages[0], e.pages[1], e.file]);
}
const coldStart = performance.now() - t0;
/** The rāwī's names (site.json `ruwat`): `label` in running text and the page heading, `full` in the bar. */
const RAWI = new Map(site.ruwat.map((r) => [r.id, r]));
const NAMES: Record<string, string> = Object.fromEntries(site.ruwat.map((r) => [r.id, r.label]));

// --- data, loaded lazily and cached -------------------------------------------------------------------

const ruwat = Object.keys(bundles).sort((a, b) => (a === "hafs" ? -1 : b === "hafs" ? 1 : a.localeCompare(b)));
// the select stays (scripts read its option text; hidden: the picker is the control); a rāwī with no pack is not offered
for (const r of ruwat) rawiSel.add(new Option(NAMES[r] ?? r, r));
const pagesOf = new Map<string, number[]>();
for (const r of ruwat) {
  const ps = new Set<number>();
  for (const [, a, b] of bundles[r]) for (let p = a; p <= b; p++) ps.add(p);
  for (const p of site.views.ruwat[r] ?? []) ps.add(p);
  pagesOf.set(r, [...ps].filter((p) => p >= layout.first && p <= layout.last).sort((a, b) => a - b));
}
const bundleAt = (rawi: string, page: number) => bundles[rawi]?.find(([, a, b]) => page >= a && page <= b);
const hasPack = (rawi: string, page: number) => bundleAt(rawi, page) !== undefined;
const lastPackPage = (rawi: string) => Math.max(...bundles[rawi].map((b) => b[2]));

const cache = new Map<string, Promise<unknown>>();
/** A file of the layout read, by its name in site.json. */
const atBase = (file: string) => `${layout.base}/${file}`;
/** A file by name: a page view from the site (`url`), else a pack file (relative to the index) from the pack source. */
function get<T>(file: string, url = false): Promise<T> {
  if (!cache.has(file)) {
    const p = url ? fetchJson(atBase(file), { what: `the page view ${file}` }) : source.json(file);
    p.catch(() => cache.delete(file));
    cache.set(file, p);
  }
  return cache.get(file) as Promise<T>;
}
async function loadPack(rawi: string, page: number): Promise<Pack | null> {
  const at = bundleAt(rawi, page);
  if (!at) return null;
  const b = await get<Bundle>(at[3]);
  return b.pages[String(page)] ?? null;
}
const loadView = (rawi: string, page: number) =>
  get<PageView>(site.views.file.replace("{rawi}", rawi).replace("{page3}", String(page).padStart(3, "0")), true);
const catalogues = new Map<string, Catalogue>();
async function loadCat(rawi: string): Promise<Catalogue> {
  const c = await get<Catalogue>(packIndex.options[rawi].file);
  catalogues.set(rawi, c);
  return c;
}
const defaults = new WeakMap<Pack, PageView>();
const defaultOf = (p: Pack) => { if (!defaults.has(p)) defaults.set(p, defaultView(p)); return defaults.get(p)!; };
/** The āyah indexes, one per numbering (site.json `ayat`), loaded when first needed. */
const ayahIx = new Map<string, Promise<AyahIndex>>();
function ayahIndexOf(rawi: string): Promise<AyahIndex> | null {
  const a = site.ayat?.[rawi];
  if (!a) return null;
  if (!ayahIx.has(a.file)) {
    const p = fetchJson<{ surahs: AyahIndex }>(atBase(a.file), { what: `the āyah index ${a.file}` }).then((j: { surahs: AyahIndex }) => j.surahs);
    p.catch(() => ayahIx.delete(a.file));
    ayahIx.set(a.file, p);
  }
  return ayahIx.get(a.file)!;
}
/** The page of the layout read that holds a word (a change of layout keeps the reader at the same words). */
async function pageOfSlot(rawi: string, slot: string): Promise<number> {
  const ps = pagesOf.get(rawi)!;
  const [surah, ayah] = slot.split(":").map(Number);
  let guess = ps[0];
  try {
    // a slot is numbered as Ḥafṣ counts; the words of the pages settle what the index does not
    const ix = await (ayahIndexOf("hafs") ?? ayahIndexOf(rawi));
    guess = (ix && ayahPage(ix, surah, ayah)) || guess;
    return await findPage(slot, guess, ps[0], ps[ps.length - 1], async (page) => wordSlots((await loadPack(rawi, page))?.view ?? await loadView(rawi, page)));
  } catch (e) {
    console.error(e);
    return guess;   // (the draw says what would not load)
  }
}

// --- state -------------------------------------------------------------------------------------------

const STORE = "al-mushaf:options:v1";
interface Stored { choices: Record<string, Record<string, string>>; atStop: Record<string, AtStop> }
let stored: Stored = { choices: {}, atStop: {} };
try { stored = { choices: {}, atStop: {}, ...JSON.parse(localStorage.getItem(STORE) ?? "{}") }; } catch { /* storage off or bad: start empty */ }
/** Per rāwī: what the reader set, and nothing else (the link and localStorage hold this; src/settle.ts adds what
 *  follows from it). */
const choices = stored.choices;
/** Per rāwī: what the reader chose on a stopped word's card and holds for his other stops (al-Kisāʾī's madhhab of the hāʾ
 *  al-taʾnīth); kept here only, since no page has the key. src/stops.ts `AtStop`. */
const atStop = stored.atStop;
/** Per rāwī: what a stored or linked choice held that cannot be read with the rest of it, until dismissed. */
const leftOut = new Map<string, [key: string, wajh: string][]>();
/** The line open under one options row: why a dimmed wajh is not to be had. */
let why: { rawi: string; key: string; w: number } | null = null;
/** The rāwī compared beside this one (hash `cmp=`, `side=1` for Ḥafṣ), and on a phone which of the two is shown. */
let cmpRawi: string | null = null;
let showCmp = false;
/** The next saveState pushes a history entry: a deliberate jump (Go to, a sūrah, a juzʾ, a rāwī, an example page). */
let pushNext = false;
/** The hash this page last wrote or applied: a popstate / hashchange to anything else is a navigation to apply. */
let stateHash = "";
let selected: string | null = null;
/** The stop the reader asked for (the word card's "Stop here"): one at a time, on one reading; a page turn, another
 *  rāwī, an option or Read on ends it. `row` null: the word is read the same at a stop. src/stops.ts. */
interface Stop extends StopOn { rawi: string; page: number; bundle: StopBundle }
let stop: Stop | null = null;
/** The stops of the setting (View, "Stops") that Read on has joined over: on one reading, until the page is turned or read
 *  otherwise. */
let readOver: { rawi: string; page: number; slots: ReadonlySet<string> } | null = null;
/** What the last "Stop here" on a word found when it drew nothing: shown in that word's card. */
type StopNote = { rawi: string; page: number; slot: string; kind: "loading" | "failed" | "unbuilt" | "stale" | "blocked" | "refused"; keys?: string[] };
let stopNote: StopNote | null = null;
const stopData = new StopData();
/** The madd data (src/madd_data.ts): fetched with the page when the madd signs are on; `maddRuwat` the ruwāt its index
 *  lists (null until the index is in, or while it cannot be had). */
const maddData = new MaddData();
let maddRuwat: Set<string> | null = null;
/** The control the card focuses when it is drawn again (after Stop here, a form, Read on). */
let cardFocus: string | null = null;
const JUST_STOPPED = ".forms [aria-checked=true]";
let toggleAt: number | null = null;
let lastToggleMs: number | null = null;
/** The last rāwī and page read, to resume there when the URL names none (the hash wins). */
const READER = "al-mushaf:reader:v1";
let resumed: (SavedPlace & { rawi: string; zoom?: Zoom; colour?: PageColour; folded?: boolean }) | null = null;
try { resumed = JSON.parse(localStorage.getItem(READER) ?? "null"); } catch { /* storage off or bad */ }
/** The page size (per device, kept with the reader's place, never in the hash). `null`: nothing chosen, the screen's
 *  default (fitPages: the whole page; on a screen wider than a phone where that page would be narrower than 560 px, a
 *  comfortable 680 px). `scale`: `f` times the fitted page's width. */
type Zoom = { mode: "page" } | { mode: "width" } | { mode: "scale"; f: number };
let zoom: Zoom | null = null;
{
  // (a step kept before the page was set larger, 2026-12-22, has no `v`: it would be 40% too large now)
  const z = resumed?.zoom as Partial<{ mode: string; f: number; v: number }> | undefined;
  if (z?.mode === "page" || z?.mode === "width") zoom = { mode: z.mode };
  else if (z?.mode === "scale" && z.v === 2 && Number.isFinite(z.f) && z.f! > 1 && z.f! < 20) zoom = { mode: "scale", f: z.f! };
}
/** The page colour, and whether a wide screen's options panel is folded away: both per device, kept like the size. */
let colour = readColour(resumed?.colour);
let folded = resumed?.folded === true;
const deviceDark = matchMedia("(prefers-color-scheme: dark)");
let theme: Theme = "day";
/** The screen's colours (index.html's variables under `data-theme`), the browser's bars and the pages' style. */
function applyTheme() {
  theme = themeOf(colour, deviceDark.matches);
  if (theme !== "day") document.documentElement.dataset.theme = theme;
  else delete document.documentElement.dataset.theme;
  document.querySelector<HTMLMetaElement>("meta[name=theme-color]")!.content = THEME_COLOR[theme];
  PAGE_STYLE = { day: DAY_STYLE, night: NIGHT_STYLE, mono: MONO_STYLE }[theme];
  for (const b of document.querySelectorAll<HTMLElement>("[data-colour]")) b.setAttribute("aria-pressed", String(b.dataset.colour === colour));
}
applyTheme();
/** The first visit: nothing stored and nothing in the URL (a one-line note names the rāwī shown). */
const firstRun = !resumed && !/(?:^#|&)(?:r|p)=/.test(location.hash) && !new URLSearchParams(location.search).has("rawi");

/** Back closes an open sheet or card on a phone (src/backstack.ts). */
const back = backStack({
  history,
  url: () => location.pathname + location.search + stateHash,
  close: () => { openSheet(null); closeCard(); },
});
/** After a sheet or the card opens or closes. */
const syncBack = () => back.set(phone() && (!card.hidden || (openSheetName !== null && openSheetName !== "zoom")));
back.start();

const wujuhOf = (rawi: string) => (key: string) => catalogues.get(rawi)?.keys.filter((k) => k.key === key).map(linkWujuh)[0];

async function applyHash(hash: string) {
  const q = new URLSearchParams(location.search);   // the earlier ?rawi=&page= links
  // nothing in the URL: where the reader left off (stored by saveState)
  const resume = !/(?:^#|&)(?:r|p)=/.test(hash) && !q.has("rawi") && resumed && pagesOf.has(resumed.rawi) ? resumed : null;
  // a link to a layout that is not here: its page number is another print's, so the reader's own place is taken
  const asks = linkLayout(hash, location.search), foreign = asks !== null && asks !== layout.id;
  const asked = requestedRawi(hash, location.search);
  const r0 = asked ?? resume?.rawi ?? "warsh";
  const rawi = pagesOf.has(r0) ? r0 : "warsh";
  // F24: a link naming a rāwī that is not here opens Warsh and says so
  showLinkNote(unknownRawiNotice(asked, (id) => pagesOf.has(id), RAWI.get(rawi)?.full ?? rawi));
  await loadCat(rawi);
  const s = decodeHash(hash, wujuhOf(rawi));
  rawiSel.value = rawi;
  // the page: the word a change of layout names, else the link's, else where the reader left off (by its word, where
  // that was on another layout)
  const place = (resume || foreign) && resumed ? placeIn(resumed, layout.id) : {};
  const word = linkSlot(hash) ?? (foreign ? place.slot : undefined);
  const given = foreign ? undefined : s.page ?? q.get("page") ?? undefined;
  const at = word ?? (given === undefined && place.page === undefined ? place.slot : undefined);
  pageIn.value = String(at ? await pageOfSlot(rawi, at) : given ?? place.page ?? pagesOf.get(rawi)![0]);
  if (/(?:^#|&)c=/.test(hash)) { choices[rawi] = s.choice; leftOut.delete(rawi); }
  why = null;
  hlBox.checked = s.highlight ?? false;
  marks.checked = s.marks ?? true;
  fitSel.value = s.fit ?? "justified";
  cmpRawi = s.cmp && s.cmp !== rawi && pagesOf.has(s.cmp) ? s.cmp : null;
  if (!cmpRawi) showCmp = false;
  rukuBox.checked = s.ruku ?? false;
  maddBox.checked = s.madd ?? true;   // (a link without the field: on)
  stateHash = hash;
}
await applyHash(location.hash);

/** The layout is changing and the next load is on its way: nothing more is written. */
let leaving = false;
function saveState(page: number) {
  if (leaving) return;
  const rawi = rawiSel.value;
  const h = withLayout(encodeHash({ rawi, page, choice: choices[rawi] ?? {}, highlight: hlBox.checked, marks: marks.checked, fit: fitSel.value as "justified" | "digitalkhatt" | "natural", cmp: cmpRawi ?? undefined, ruku: rukuBox.checked, madd: maddBox.checked }, wujuhOf(rawi)), layout.id);
  // F12: a deliberate jump is a history entry (Back returns); a page turn or a toggle replaces the current one
  const push = pushNext, next = new URL(h, location.href).hash, moved = next !== stateHash;
  pushNext = false;
  stateHash = next;
  if (moved) back.write(push);
  storePlace(page);
}
/** The choices and the place, kept: the page with the layout it is a page of, and (once it is read) the word it begins
 *  with, by which another layout finds it. */
function storePlace(page: number) {
  if (leaving) return;
  const rawi = rawiSel.value, own = current[0];
  const slot = own && own.rawi === rawi && own.page === page ? wordSlots(own.view)[0] : undefined;
  try {
    localStorage.setItem(STORE, JSON.stringify({ choices, atStop }));
    localStorage.setItem(READER, JSON.stringify({ rawi, page, layout: layout.id, ...(slot ? { slot } : {}), ...(zoom ? { zoom: { ...zoom, v: 2 } } : {}), ...(colour !== "paper" ? { colour } : {}), ...(folded ? { folded } : {}) }));
  } catch { /* private mode: the URL still holds it */ }
}

// --- pages and sūrahs -----------------------------------------------------------------------------------

function pages(): number[] {
  const own = pagesOf.get(rawiSel.value) ?? [];
  if (!cmpRawi) return own;
  const other = new Set(pagesOf.get(cmpRawi));
  return own.filter((p) => other.has(p));
}
function nearest(p: number): number {
  const ps = pages();
  return ps.reduce((a, b) => (Math.abs(b - p) < Math.abs(a - p) ? b : a), ps[0]);
}
const surahAt = (page: number) => [...site.surahs].reverse().find((s) => s.page <= page)?.n ?? 1;
/** A page turn from the page itself (a swipe or an edge tap) hides the phone's bars; the bar's own buttons keep them. */
function go(page: number, fromPage = false) {
  if (+pageIn.value !== page) { endStop(); why = null; }
  pageIn.value = String(page);
  if (fromPage) pushNext = false;
  selected = null;
  if (fromPage) setBars(false);
  draw();
}
function step(d: number, fromPage = false) {
  const ps = pages(), k = ps.indexOf(+pageIn.value);
  const to = ps[Math.min(ps.length - 1, Math.max(0, (k < 0 ? ps.indexOf(nearest(+pageIn.value)) : k) + d))];
  if (to !== +pageIn.value) go(to, fromPage);
}
/** A deliberate jump (Go to, a sūrah, a juzʾ, an example page): a history entry, so Back returns. */
function jump(page: number) {
  turner.cancel();
  pushNext = true;
  go(page);
}
prev.addEventListener("click", () => turnBy(-1));
next.addEventListener("click", () => turnBy(1));
addEventListener("keydown", (e) => {
  const t = e.target as Element | null;
  if (e.key === "Escape") {
    if (!card.hidden) closeCard();
    else if (openSheetName) openSheet(null);
    else if (!(t instanceof HTMLInputElement || t instanceof HTMLSelectElement)) setBars(false);
    return;
  }
  // the rāwī picker and Go to trap the focus and take their own keys: nothing in them turns the page
  if (isModal(openSheetName)) { if (e.key === "Tab") trapTab(e, openSheetName === "rawi" ? rawiSheet : gotoEl); return; }
  if (t?.closest?.(".sheet, #panel, #card, #zoom-menu")) return;
  // a field that takes arrows itself; a select is blurred after a change (below), so the arrows turn pages again
  if (t instanceof HTMLSelectElement || t instanceof HTMLTextAreaElement || (t instanceof HTMLInputElement && t.type !== "checkbox")) return;
  // the page size: + (or =) larger, − smaller, 0 the whole page; with Ctrl or ⌘ it stays the browser's own zoom
  if (!e.ctrlKey && !e.metaKey && !e.altKey) {
    if (e.key === "+" || e.key === "=") { e.preventDefault(); zoomStep(1); return; }
    if (e.key === "-" || e.key === "_") { e.preventDefault(); zoomStep(-1); return; }
    if (e.key === "0") { e.preventDefault(); setZoom({ mode: "page" }); return; }
  }
  // a phone with the bars hidden: the keyboard brings them up, so that its focus has somewhere to go
  if (phone() && !bars() && (t === document.body || t === main) && (e.key === "Tab" || e.key === "Enter" || e.key === " ")) { e.preventDefault(); setBars(true); (cmpRawi ? cmpA : rawiBtn).focus(); return; }
  // a muṣḥaf turns right to left: ← is the next page
  if (e.key === "ArrowLeft") turnBy(1);
  if (e.key === "ArrowRight") turnBy(-1);
});
/** Read another rāwī (the picker, or the hidden select): a history entry. Comparing with him swaps the two. */
async function setRawi(id: string) {
  const was = rawiSel.value;
  if (id === was) return;
  turner.cancel();
  rawiSel.value = id;
  if (cmpRawi === id) cmpRawi = was;
  await loadCat(id);
  endStop();
  why = null; selected = null; hideFirstRun(); showLinkNote(null);
  pushNext = true;
  showRawi();
  draw();
}
rawiSel.addEventListener("change", () => { const id = rawiSel.value; rawiSel.value = current[0]?.rawi ?? id; void setRawi(id); });
pageIn.addEventListener("change", () => jump(+pageIn.value));
for (const el of [marks, painter, fitSel, hlBox, rukuBox, maddBox]) el.addEventListener("change", () => draw());
// F13: a select or the page field keeps the focus after a change and would swallow the arrow keys
for (const el of [rawiSel, fitSel, painter, pageIn]) el.addEventListener("change", () => el.blur());
// Back and Forward (the entries the jumps pushed), and a hash set from outside (the scripts, a link)
async function onNavigate() {
  if (leaving || location.hash === stateHash) return;
  // a link or a history entry of the other layout: the document is loaded again on it
  const asks = linkLayout(location.hash, location.search);
  if (asks && asks !== layout.id && layouts.some((l) => l.id === asks)) { location.reload(); return; }
  turner.cancel();
  endStop();
  await applyHash(location.hash);
  showRawi();
  draw();
}
addEventListener("hashchange", onNavigate);
addEventListener("popstate", (e) => { if (back.pop(e.state) === "navigate") void onNavigate(); });
copyBtn.addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(location.href); copyBtn.textContent = "Copied"; }
  catch { prompt("Copy this link:", location.href); }
  setTimeout(() => (copyBtn.textContent = "Copy link"), 1500);
});

// --- the bars (phone), the sheets and drop-downs ------------------------------------------------------------

const bars = () => document.body.classList.contains("bars");
/** The phone's two bars over the page; on a wider screen the bar is always there and this changes nothing visible. */
function setBars(on: boolean) {
  document.body.classList.toggle("bars", on);
  syncNote();
}

type SheetName = "options" | "key" | "view" | "rawi" | "goto" | "zoom" | null;
let openSheetName: SheetName = null;
/** The rāwī picker and Go to: they hold the focus (a dialog) until closed, and give it back to what opened them. */
const isModal = (w: SheetName): w is "rawi" | "goto" => w === "rawi" || w === "goto";
let opener: HTMLElement | null = null;
/** One sheet at a time: the options (the panel, a sheet below 960 px), the key, the view settings, the rāwī picker and
 *  Go to (drop-downs on a wide screen). Closed by its button, its ✕, the scrim, Escape or a click outside. */
function openSheet(which: SheetName, focus?: HTMLElement | null, from?: HTMLElement) {
  const was = openSheetName;
  // the button that opened it (a click does not focus a button in every browser, so it is named, not read off the focus)
  if (isModal(which) && !isModal(was)) opener = from ?? (document.activeElement instanceof HTMLElement && document.activeElement !== document.body ? document.activeElement : null);
  openSheetName = which;
  panel.classList.toggle("open", which === "options");
  keyEl.hidden = which !== "key";
  viewEl.hidden = which !== "view";
  rawiSheet.hidden = which !== "rawi";
  gotoEl.hidden = which !== "goto";
  zoomMenu.hidden = which !== "zoom";
  zoomBtn.setAttribute("aria-expanded", String(which === "zoom"));
  if (which === "zoom") (zoomMenu.querySelector<HTMLElement>("[aria-checked=true]") ?? zoomMenu.querySelector<HTMLElement>("button"))?.focus();
  else if (was === "zoom" && zoomMenu.contains(document.activeElement)) zoomBtn.focus();
  optBtn.setAttribute("aria-expanded", String(which === "options"));
  keyBtn.setAttribute("aria-expanded", String(which === "key"));
  viewBtn.setAttribute("aria-expanded", String(which === "view"));
  rawiBtn.setAttribute("aria-expanded", String(which === "rawi" && pickMode === "read"));
  cmpBtn.setAttribute("aria-expanded", String(which === "rawi" && pickMode === "compare"));
  for (const b of [gotoBtn, posBtn]) b.setAttribute("aria-expanded", String(which === "goto"));
  scrim.classList.toggle("on", which !== null && (phone() || (which === "options" && narrow())));
  if (which && narrow()) card.hidden = true;   // the sheet and the card share the screen
  syncBack();
  if (which === "key" || which === "view") (which === "key" ? keyEl : viewEl).querySelector<HTMLElement>("[data-close]")?.focus();
  if (isModal(which)) (focus ?? (which === "rawi" ? rawiSheet : gotoEl).querySelector<HTMLElement>("[data-close]"))?.focus();
  // closing a dialog gives the focus back to its button (if it is still on screen)
  if (isModal(was) && !isModal(which) && opener?.isConnected && opener.offsetParent !== null) opener.focus();
  if (!isModal(which)) opener = isModal(was) ? null : opener;
}
/** Tab and Shift+Tab stay inside an open dialog. */
function trapTab(e: KeyboardEvent, box: HTMLElement) {
  const els = [...box.querySelectorAll<HTMLElement>("button, input, select, [tabindex]")]
    .filter((x) => x.tabIndex >= 0 && !(x as HTMLButtonElement).disabled && x.offsetParent !== null);
  if (!els.length) return;
  const first = els[0], last = els[els.length - 1], at = document.activeElement;
  if (e.shiftKey && (at === first || !box.contains(at))) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && (at === last || !box.contains(at))) { e.preventDefault(); first.focus(); }
}
/** The options sheet (narrow screens), as before. */
const setSheet = (open: boolean) => openSheet(open ? "options" : openSheetName === "options" ? null : openSheetName);
optBtn.addEventListener("click", () => {
  if (!narrow()) { foldPanel(false); panelBody.querySelector<HTMLElement>("[data-fold]")?.focus(); return; }
  openSheet(openSheetName === "options" ? null : "options");
});
/** A wide screen's panel folded away (its own button) or brought back (the bar's Options): the page takes its room. */
function foldPanel(on: boolean) {
  folded = on;
  document.body.classList.toggle("nopanel", folded);
  optBtn.setAttribute("aria-expanded", String(!folded && !narrow()));
  fitBar();
  saveState(+pageIn.value);
}
document.body.classList.toggle("nopanel", folded);
// a phone's sheets are dragged away by their grabber or header (src/sheetdrag.ts)
for (const el of [keyEl, viewEl, rawiSheet, gotoEl])
  dragToClose(el, { active: phone, handle: (e) => !!(e.target as Element).closest(".grab, .sh-h"), dir: () => 1, close: () => openSheet(null) });
dragToClose(panel, { active: () => narrow(), handle: (e) => !!(e.target as Element).closest(".grab, .ptop"), dir: () => 1, close: () => openSheet(null) });
dragToClose(card, { active: () => narrow(), handle: (e) => !!(e.target as Element).closest(".grab, .ch"), dir: () => (card.classList.contains("top") ? -1 : 1), close: () => closeCard() });
// --- the page colour (View), and the screen kept awake while reading by touch -----------------------------------
for (const b of document.querySelectorAll<HTMLButtonElement>("[data-colour]")) b.addEventListener("click", () => {
  colour = readColour(b.dataset.colour);
  applyTheme();
  draw();
});
deviceDark.addEventListener("change", () => { if (colour === "auto") { applyTheme(); draw(); } });
const wake = wakeKeeper(browserWake());
addEventListener("pointerdown", (e) => { if (e.pointerType === "touch") wake.touch(); }, true);
document.addEventListener("visibilitychange", () => wake.visibility());
keyBtn.addEventListener("click", () => openSheet(openSheetName === "key" ? null : "key"));
viewBtn.addEventListener("click", () => openSheet(openSheetName === "view" ? null : "view"));
for (const el of [keyEl, viewEl, rawiSheet, gotoEl]) el.querySelector("[data-close]")!.addEventListener("click", () => { openSheet(null); });
// a click outside a drop-down closes it (wide screens; the scrim does it on a phone)
document.addEventListener("pointerdown", (e) => {
  if (openSheetName === null || openSheetName === "options") return;
  const t = e.target as Element;
  if (t.closest(".sheet, #key-open, #view-open, #rawi-open, #cmp-open, #goto-open, #pos, #zoom")) return;
  openSheet(null);
});
const narrow = () => matchMedia("(max-width: 960px)").matches;
scrim.addEventListener("click", () => openSheet(null));
const fitHeader = () => document.documentElement.style.setProperty("--hh", `${$("bar").offsetHeight}px`);
const bar = $("bar");
/** The bar's layout, by measuring (the rāwī's names differ in length, and Compare adds a name): on a wide screen one
 *  row with the brand, then without it, then the rāwī's "ʿan qāriʾ" dropped, then his Arabic name; past that two rows
 *  (index.html `#bar.rows`), the same steps again. On a phone the bar is one row: the rāwī's button gives way the same
 *  way, his own name last (it is cut with an ellipsis only if even that does not fit). */
function fitBar() {
  // the rows the bar's controls take (by their centres; the dev timing line has a row of its own and is not counted)
  const rows = () => {
    const ys: number[] = [];
    for (const c of bar.querySelectorAll<HTMLElement>(":scope > *, #pagebar .pager > *, #pagebar .actions > *")) {
      if (c.id === "stats" || c.classList.contains("brk") || !c.offsetWidth) continue;
      const cs = getComputedStyle(c);
      if (cs.position === "absolute" || cs.display === "contents") continue;
      const b = c.getBoundingClientRect(), y = b.top + b.height / 2;
      if (!ys.some((v) => Math.abs(v - y) < 8)) ys.push(y);
    }
    return ys.length;
  };
  const steps: [two: boolean, brand: boolean, fit: string][] = phone()
    ? [[false, false, ""], [false, false, "short"], [false, false, "shorter"]]
    : [[false, true, ""], [false, false, ""], [false, false, "short"], [false, false, "shorter"], [true, false, ""], [true, false, "short"], [true, false, "shorter"]];
  for (const [two, brand, fit] of steps) {
    bar.classList.toggle("rows", two);
    bar.classList.toggle("nobrand", !brand);
    if (fit) rawiBtn.dataset.fit = fit; else delete rawiBtn.dataset.fit;
    const rn = rawiBtn.querySelector<HTMLElement>(".rn")!;
    const over = phone() ? rn.scrollWidth > rn.clientWidth + 1 : rows() > (two ? 2 : 1);
    if (!over) break;
  }
  fitHeader();
}
// the window's width (a resize, an emulated viewport applied after load) and the UI font arriving both move the bar
new ResizeObserver(() => { fitBar(); syncNote(); }).observe(document.body);
void document.fonts?.ready.then(() => fitBar());

// the notes at the top of the page (the first visit's, F24's): on a phone they are over the page. Where one would cover
// the page (the running head or the text), the reading area gets `--note-pad` (the note's height) at the top, so the page
// is laid out below the note; where the page already stands clear of it, nothing changes and nothing moves on dismissal.
/** The reading area's top padding for the notes showing (a phone only); a note hidden by the bars keeps what it had. */
function syncNote() {
  const shown = topNotes.filter((n) => !n.hidden), vis = shown.find((n) => n.offsetHeight);
  if (!shown.length || !phone()) { main.style.setProperty("--note-pad", "0px"); return; }
  if (!vis) return;
  main.style.setProperty("--note-pad", "0px");
  const sec = main.querySelector<HTMLElement>(".page:not(.placeholder)");
  const covers = !!sec && vis.getBoundingClientRect().bottom + 6 > sec.getBoundingClientRect().top;
  main.style.setProperty("--note-pad", covers ? `${vis.offsetHeight + 8}px` : "0px");
}
function hideFirstRun() { firstRunBox.hidden = true; syncNote(); }
/** F24: the sentence (HTML, escaped) naming the reading shown in place of the one a link asked for; null clears it. */
function showLinkNote(html: string | null) {
  $("linknote-text").innerHTML = html ?? "";
  linkNote.hidden = html === null;
  syncNote();
}
$("linknote-x").addEventListener("click", () => showLinkNote(null));
// the first visit: a note naming the rāwī shown and where to change it; on a phone also how to bring up the controls and
// which way the next page is (dropped if it would not stay on two lines)
if (firstRun) {
  const full = esc(RAWI.get(rawiSel.value)?.full ?? rawiSel.value);
  const text = $("firstrun-text");
  const change = `<button class="link" id="firstrun-change">Change the rāwī here.</button>`;
  const lines = () => Math.round(text.getBoundingClientRect().height / parseFloat(getComputedStyle(text).lineHeight));
  const set = (hint: boolean) => { text.innerHTML = `Reading ${full}. ${change}${hint ? " Tap for the controls; next page is to the left." : ""}`; };
  firstRunBox.hidden = false;
  set(phone());
  if (phone() && lines() > 2) set(false);
  $("firstrun-change").addEventListener("click", () => { hideFirstRun(); setBars(true); rawiBtn.focus(); openPicker("read", rawiBtn); });
  $("firstrun-x").addEventListener("click", hideFirstRun);
  syncNote();
}

// --- the rāwī picker (F5): the twenty under their qāriʾ, two a row, the seven then the three ---------------------

let pickMode: "read" | "compare" = "read";
/** The bar's rāwī ("Warsh ʿan Nāfiʿ" and his Arabic name) and, comparing, the switch and the Compare button. */
function showRawi() {
  const r = RAWI.get(rawiSel.value);
  // his own name, then "ʿan qāriʾ" (fitBar drops that first where the bar is short of room)
  const own = r?.label ?? rawiSel.value, full = r?.full ?? own;
  rawiBtn.querySelector(".rn1")!.textContent = own;
  rawiBtn.querySelector(".rn2")!.textContent = full.startsWith(own) ? full.slice(own.length) : "";
  $("rawi-ar").textContent = r?.ar ?? "";
  rawiBtn.setAttribute("aria-label", `Rāwī: ${r?.full ?? rawiSel.value}. Change`);
  document.body.classList.toggle("comparing", cmpRawi !== null);
  const c = cmpRawi ? RAWI.get(cmpRawi) : null;
  $("cmp-name").textContent = c?.label ?? "";
  cmpBtn.setAttribute("aria-label", c ? `Compared with ${c.full}. Change` : "Compare with another rāwī");
  // the phone's switch: the short names where they tell the two apart (the two al-Dūrīs need their qāriʾ), the full
  // name to a screen reader
  const short = !!r && !!c && r.en !== c.en;
  cmpA.textContent = (short ? r?.en : r?.label) ?? rawiSel.value;
  cmpB.textContent = (short ? c?.en : c?.label) ?? "";
  cmpA.setAttribute("aria-label", r?.full ?? rawiSel.value);
  cmpB.setAttribute("aria-label", c?.full ?? "");
  cmpA.setAttribute("aria-pressed", String(!showCmp));
  cmpB.setAttribute("aria-pressed", String(showCmp));
  const k = $("key-cmp");
  k.hidden = !c;
  if (c) k.textContent = `Comparing ${r?.label} with ${c.label}: on each page the marks show where that reading differs from Ḥafṣ, not where the two differ from each other.`;
  fitBar();
}
/** The other rāwī of the same qāriʾ. */
const sibling = (id: string) => site.ruwat.find((x) => x.qari === RAWI.get(id)?.qari && x.id !== id)?.id ?? null;

function openPicker(mode: "read" | "compare", from: HTMLElement) {
  pickMode = mode;
  const own = rawiSel.value;
  // compare: the current comparison, else the other rāwī of the same qāriʾ, is where the focus starts
  const mark = mode === "read" ? own : cmpRawi ?? sibling(own);
  $("rawi-h").textContent = mode === "read" ? "Rāwī" : "Compare with";
  $("rawi-sub").textContent = mode === "read" ? "The qāriʾ on the left, his two ruwāt beside him" : "A second reading of this page, beside yours";
  const btn = (r: RawiEntry) => {
    const off = mode === "compare" && r.id === own, has = pagesOf.has(r.id);
    const cur = mode === "read" ? r.id === own : r.id === cmpRawi;
    return `<button class="rw" data-rawi="${r.id}" tabindex="${r.id === mark ? 0 : -1}" aria-label="${esc(r.full)}${off ? ", the reading shown" : ""}"` +
      `${cur ? ` aria-current="true"` : ""}${off || !has ? ` aria-disabled="true"` : ""}>` +
      `<span class="en">${esc(r.en)}</span><span class="ar" lang="ar" dir="rtl">${esc(r.ar)}</span></button>`;
  };
  const group = (g: RawiEntry["group"], title: string) => {
    const rs = site.ruwat.filter((r) => r.group === g);
    const rows: string[] = [];
    for (let i = 0; i < rs.length; i += 2)
      rows.push(`<div class="qrow" role="group" aria-label="${esc(rs[i].qariEn)}"><span class="qn" aria-hidden="true">${esc(rs[i].qariEn)}</span><div class="pair">${btn(rs[i])}${rs[i + 1] ? btn(rs[i + 1]) : ""}</div></div>`);
    return `<h3>${title}</h3>` + rows.join("");
  };
  const hafs = RAWI.get("hafs");
  // Ḥafṣ first, as a shortcut, when comparing anyone else
  const shortcut = mode === "compare" && own !== "hafs" && cmpRawi !== "hafs" && hafs
    ? `<div class="shortcut"><button data-rawi="hafs">Compare with ${esc(hafs.full)} <span class="ar" lang="ar" dir="rtl">${esc(hafs.ar)}</span></button></div>` : "";
  $("rawi-body").innerHTML = shortcut + group("seven", "The seven · al-Shāṭibiyyah") + group("three", "The three · al-Durrah");
  openSheet("rawi", $("rawi-body").querySelector<HTMLElement>(`.rw[tabindex="0"]`), from);
}
rawiBtn.addEventListener("click", () => (openSheetName === "rawi" && pickMode === "read" ? openSheet(null) : openPicker("read", rawiBtn)));
cmpBtn.addEventListener("click", () => (openSheetName === "rawi" && pickMode === "compare" ? openSheet(null) : openPicker("compare", cmpBtn)));
$("rawi-body").addEventListener("click", (e) => {
  const b = (e.target as Element).closest<HTMLButtonElement>("button[data-rawi]");
  if (!b || b.getAttribute("aria-disabled") === "true") return;
  const id = b.dataset.rawi!;
  if (pickMode === "read") { openSheet(null); void setRawi(id); return; }
  openSheet(null);
  cmpRawi = id;
  showCmp = false;
  showRawi();
  draw();
});
// arrow keys move in the grid (two a row), Enter or Space chooses (the button's own click)
$("rawi-body").addEventListener("keydown", (e) => {
  const all = [...$("rawi-body").querySelectorAll<HTMLButtonElement>(".rw")];
  const i = all.indexOf(document.activeElement as HTMLButtonElement);
  if (i < 0) return;
  const d = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -2, ArrowDown: 2, Home: -i, End: all.length - 1 - i }[e.key];
  if (d === undefined) return;
  e.preventDefault();
  // left / right stay within the row's pair
  if ((e.key === "ArrowLeft" && i % 2 === 0) || (e.key === "ArrowRight" && i % 2 === 1)) return;
  const j = Math.min(all.length - 1, Math.max(0, i + d));
  all[i].tabIndex = -1;
  all[j].tabIndex = 0;
  all[j].focus();
});
cmpDone.addEventListener("click", () => { cmpRawi = null; showCmp = false; showRawi(); draw(); });
for (const [b, v] of [[cmpA, false], [cmpB, true]] as const) b.addEventListener("click", () => { if (showCmp === v) return; turner.cancel(); showCmp = v; showRawi(); paint(); noteDrawn(); renderKey(); announce(shown()); prepareAround(); });
showRawi();

// --- Go to (F6, F7): a sūrah (and an āyah in the rāwī's own numbering), a juzʾ, a page --------------------------

const gq = $<HTMLInputElement>("goto-q"), gAyah = $<HTMLInputElement>("goto-ayah"), gMsg = $("goto-msg"), gList = $("goto-list");
const gPage = $<HTMLInputElement>("goto-page"), gRange = $<HTMLInputElement>("goto-range");
const tabs = ["surah", "juz", "page"] as const;
type Tab = (typeof tabs)[number];
let gotoTab: Tab = "surah";
gotoEl.classList.add("tall");
function setTab(t: Tab, focus = false) {
  gotoTab = t;
  for (const x of tabs) {
    const b = $(`tab-${x}`);
    b.setAttribute("aria-selected", String(x === t));
    b.tabIndex = x === t ? 0 : -1;
    $(`gp-${x}`).hidden = x !== t;
  }
  // the sūrah list takes the height it is given; the juzʾ grid and the page field only what they need
  gotoEl.classList.toggle("tall", t === "surah");
  if (focus) $(`tab-${t}`).focus();
}
for (const x of tabs) $(`tab-${x}`).addEventListener("click", () => setTab(x));
// the tabs: ← → move between them (and never turn the page)
$("goto").querySelector(".tabs")!.addEventListener("keydown", (e) => {
  const k = (e as KeyboardEvent).key, i = tabs.indexOf(gotoTab);
  const j = k === "ArrowRight" ? (i + 1) % 3 : k === "ArrowLeft" ? (i + 2) % 3 : k === "Home" ? 0 : k === "End" ? 2 : -1;
  if (j < 0) return;
  e.preventDefault();
  setTab(tabs[j], true);
});

function countNote(rawi: string) {
  const a = site.ayat?.[rawi], name = NAMES[rawi] ?? rawi;
  $("goto-count").textContent = !a ? "" : a.ruling === false
    ? `Āyah numbers follow ${a.name}, Ḥafṣ's count: ${name}'s own count has no ruling yet.`
    : `Āyah numbers follow ${name}'s count, ${a.name}.`;
}
function renderSurahList() {
  const here = surahAt(+pageIn.value);
  const ss = matchSurahs(site.surahs, gq.value);
  gList.innerHTML = ss.length ? ss.map((s) =>
    `<li><button data-surah="${s.n}"${s.n === here ? ` aria-current="true"` : ""} aria-label="${esc(`${s.n} ${s.en ?? ""}, page ${s.page}${s.n === here ? ", you are here" : ""}`)}">` +
    `<span class="no">${s.n}</span><span class="sa" lang="ar" dir="rtl">${esc(s.name ?? "")}</span>` +
    `<span class="se">${esc(s.en ?? "")}${s.n === here ? ` <span class="here">you are here</span>` : ""}</span><span class="sp">p. ${s.page}</span></button></li>`).join("")
    : `<li class="empty">No sūrah matches “${esc(gq.value.trim())}”.</li>`;
}
function renderJuz() {
  const here = juzOf(+pageIn.value);
  const starts = site.juzStart ?? Array.from({ length: 30 }, (_, i) => (site.juz?.indexOf(i + 1) ?? -1) + 1);
  $("goto-juz").innerHTML = starts.map((p, i) =>
    `<button data-page="${p}"${i + 1 === here ? ` aria-current="true"` : ""} aria-label="Juzʾ ${i + 1}, page ${p}${i + 1 === here ? ", you are here" : ""}">${i + 1}</button>`).join("");
}
function openGoto(from: HTMLElement) {
  const last = pages()[pages().length - 1];
  gMsg.textContent = $("goto-page-msg").textContent = "";
  gAyah.removeAttribute("aria-invalid");
  gPage.removeAttribute("aria-invalid");
  countNote(rawiSel.value);
  renderSurahList();
  renderJuz();
  gPage.max = gRange.max = String(last);
  $("goto-range-max").textContent = String(last);
  $("goto-page-label").textContent = `Page, ${layout.first} to ${last}`;
  gPage.value = gRange.value = pageIn.value;
  void ayahIndexOf(rawiSel.value);   // fetched now, used if an āyah is given
  openSheet("goto", $(`tab-${gotoTab}`), from);
  if (gotoTab === "surah" && !gq.value) gList.querySelector<HTMLElement>("[aria-current=true]")?.scrollIntoView({ block: "center" });
}
for (const b of [gotoBtn, posBtn]) b.addEventListener("click", () => (openSheetName === "goto" ? openSheet(null) : openGoto(b)));

/** A sūrah chosen: its first page, or with an āyah the page that āyah starts on in the rāwī's own numbering. */
async function gotoSurah(n: number) {
  const s = site.surahs.find((x) => x.n === n);
  if (!s) return;
  const raw = gAyah.value.trim();
  if (!raw) { openSheet(null); jump(s.page); return; }
  const a = Number(raw), name = s.en ?? `Sūrah ${n}`, who = NAMES[rawiSel.value] ?? rawiSel.value;
  let ix: AyahIndex | null = null;
  try { ix = await ayahIndexOf(rawiSel.value); } catch { /* below */ }
  if (!ix) { gMsg.textContent = "The āyah numbers could not be loaded. Check the connection and try again."; return; }
  const total = ix[n - 1]?.length ?? 0;
  const page = Number.isInteger(a) ? ayahPage(ix, n, a) : null;
  if (page === null) {
    // never a silent jump: say what the range is
    gAyah.setAttribute("aria-invalid", "true");
    gMsg.textContent = `${name} has ${total} āyāt in ${who}'s count: choose 1 to ${total}.`;
    gAyah.focus();
    return;
  }
  openSheet(null);
  jump(page);
}
gq.addEventListener("input", () => { gMsg.textContent = ""; renderSurahList(); gList.scrollTop = 0; });
gAyah.addEventListener("input", () => { gMsg.textContent = ""; gAyah.removeAttribute("aria-invalid"); });
// Enter in either field: the first sūrah listed
for (const el of [gq, gAyah]) el.addEventListener("keydown", (e) => {
  if (e.key !== "Enter") return;
  e.preventDefault();
  const first = gList.querySelector<HTMLButtonElement>("button[data-surah]");
  if (first) void gotoSurah(+first.dataset.surah!);
  else gMsg.textContent = gq.value.trim() ? "No sūrah matches: try its number or another spelling." : "Type a sūrah's name or number.";
});
gList.addEventListener("click", (e) => {
  const b = (e.target as Element).closest<HTMLButtonElement>("button[data-surah]");
  if (b) void gotoSurah(+b.dataset.surah!);
});
$("goto-juz").addEventListener("click", (e) => {
  const b = (e.target as Element).closest<HTMLButtonElement>("button[data-page]");
  if (b) { openSheet(null); jump(+b.dataset.page!); }
});
// the juzʾ grid: arrows move among the thirty (five a row)
$("goto-juz").addEventListener("keydown", (e) => {
  const all = [...$("goto-juz").querySelectorAll<HTMLButtonElement>("button")];
  const i = all.indexOf(document.activeElement as HTMLButtonElement);
  const d = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -5, ArrowDown: 5 }[e.key];
  if (i < 0 || d === undefined) return;
  e.preventDefault();
  all[Math.min(all.length - 1, Math.max(0, i + d))].focus();
});
gRange.addEventListener("input", () => { gPage.value = gRange.value; gPage.removeAttribute("aria-invalid"); $("goto-page-msg").textContent = ""; });
gPage.addEventListener("input", () => { if (+gPage.value >= layout.first && +gPage.value <= +gRange.max) gRange.value = gPage.value; gPage.removeAttribute("aria-invalid"); $("goto-page-msg").textContent = ""; });
function gotoPage() {
  const p = Number(gPage.value), last = +gPage.max;
  if (!Number.isInteger(p) || p < layout.first || p > last) {
    gPage.setAttribute("aria-invalid", "true");
    $("goto-page-msg").textContent = `There is no page ${gPage.value.trim() || "there"}: choose ${layout.first} to ${last}.`;
    gPage.focus();
    return;
  }
  openSheet(null);
  jump(p);
}
$("goto-go").addEventListener("click", gotoPage);
gPage.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); gotoPage(); } });

// --- Qurʾān words drawn by the page's shaper (the panel, the card) -------------------------------------

const wordSvgCache = new Map<string, string>();
/** A word as a small inline SVG, shaped like the page (font map, dot letters as words carry them). `madd`: src/indopak.ts `Around`. */
function wordSVG(text: string | null | undefined, cls = "qw", madd = false): string {
  if (!text) return "";
  const key = `${script}\u0000${cls}\u0000${madd}\u0000${text}`;
  if (wordSvgCache.has(key)) return wordSvgCache.get(key)!;
  // drawn in the script of the page, the word standing alone; a screen reader still gets the engine's own text
  const written = script !== "indopak" ? text : text.includes(" ") ? respellPhrase(text) : respell(text, { before: null, after: null, begins: true, stops: true, madd }).text;
  const { pieces: ps, advance } = pieces(shaper, written);
  let x0 = 0, x1 = advance, y0 = -200, y1 = 900;
  const out: string[] = [];
  for (const p of ps) {
    const d = shaper.glyphPath(p.g);
    if (!d) continue;
    const [bx0, by0, bx1, by1] = shaper.inkBounds(p.g);
    x0 = Math.min(x0, p.x + bx0 * p.scale); x1 = Math.max(x1, p.x + bx1 * p.scale);
    y0 = Math.min(y0, p.y + by0 * p.scale); y1 = Math.max(y1, p.y + by1 * p.scale);
    out.push(`<path transform="matrix(${p.scale} 0 0 ${-p.scale} ${p.x.toFixed(1)} ${(-p.y).toFixed(1)})" d="${d}"/>`);
  }
  const pad = 40, w = x1 - x0 + 2 * pad, h = y1 - y0 + 2 * pad;
  const svg = `<svg class="${cls}" viewBox="${(x0 - pad).toFixed(0)} ${(-y1 - pad).toFixed(0)} ${w.toFixed(0)} ${h.toFixed(0)}" ` +
    `style="aspect-ratio:${(w / h).toFixed(3)}" role="img" aria-label="${esc(text)}" fill="currentColor">${out.join("")}</svg>`;
  wordSvgCache.set(key, svg);
  return svg;
}

// --- labels, straight from the catalogue -------------------------------------------------------------

// Only labels are shown: a key's `label` (and `sublabel`), a wajh's `labels` (ar, en), a farsh wajh's word. A key or wajh
// id is never visible text; a wajh the catalogue does not label (none today) shows its id.
function wajhLabel(k: CatKey | undefined, w: string): string {
  if (k?.kind === "farsh") return wordSVG(farshText(w)) + featureLabel(w, "en");
  const l = k?.labels?.[w];
  if (!l) return `<span class="en">${esc(w)}</span>`;
  return (l.ar ? `<span class="ar" dir="rtl" lang="ar">${esc(l.ar)}</span>` : "") + (l.en ? `<span class="en">${esc(l.en)}</span>` : "");
}
/** A farsh wajh's feature named for the reader ("text +taqlil@3" → "taqlīl", labels.ts FEATURE_LABELS); "" for a bare
 *  text. Never the key itself: two wujūh with the same letters (12:19:8's imālah and taqlīl) differ by this. */
function featureLabel(w: string, cls: string): string {
  const f = farshFeature(w);
  if (!f) return "";
  const name = Object.hasOwn(FEATURE_LABELS, f) ? FEATURE_LABELS[f] : "";
  return name ? ` <span${cls ? ` class="${cls}"` : ""}>${esc(name)}</span>` : "";
}
/** A wajh in running text: its English label (else Arabic), or the farsh word (and its feature). */
function wajhText(k: CatKey | undefined, w: string): string {
  if (k?.kind === "farsh") return wordSVG(farshText(w)) + featureLabel(w, "");
  const l = k?.labels?.[w];
  return l ? (l.en ? esc(l.en) : `<span dir="rtl" lang="ar">${esc(l.ar)}</span>`) : esc(w);
}
/** A key's name in running text: its label, or for a farsh key its word. */
function keyText(k: CatKey | undefined): string {
  if (!k) return "An option";
  if (k.kind === "farsh") return `${wordSVG(k.word)} ${k.slot ? `<span class="where">${esc(placeOf(k))}</span>` : ""}`;
  return `<span title="${esc(k.sublabel ?? "")}">${esc(k.label ? k.label.charAt(0).toLocaleUpperCase() + k.label.slice(1) : "An option")}</span>`;
}
/** A key's cites (every wajh's), or one wajh's: one line, the pages of a book together. */
const citesOf = (k: CatKey, w?: string): string => citeLine(k.wujuh.filter((x) => w === undefined || x.wajh === w).flatMap((x) => x.cites));

// --- the shawāhid (src/shawahid.ts): the verse of a ruling, where the poems give one; else its pages ---------------------

/** The verses, fetched once the first page is up, or when a card first wants them; null where they could not be had (the pages
 *  stand in, and the next card or page asks again). */
let shawahid: Shawahid | null = null;
let shawahidLoad: Promise<void> | null = null, shawahidFailed = false;
function needShawahid() {
  if (shawahid || shawahidLoad || !shawahidFile) return;
  shawahidLoad = fetchJson<Shawahid>("/" + shawahidFile, { what: "the verses of the rulings" }).then((d) => {
    if (d.schema !== SHAWAHID_SCHEMA) throw new Error(`schema ${d.schema}`);
    shawahid = d;
  }).catch(() => { shawahidFailed = true; }).then(() => {
    if (selected && !card.hidden) openCard(selected);
    if (current[0]) renderPanel(current[0]);
    shawahidLoad = null;   // (last: the card drawn above must not ask again at once)
  });
}
/** A ruling's pages, where they stand in for its verse: not while the verses are on their way. */
const inPlace = (cites: string) => (shawahid || shawahidFailed || !shawahidFile ? cites : "");
const citesHtml = (cites: string) => (inPlace(cites) ? `<div class="cites">${esc(cites)}</div>` : "");
/** The verses as the poem is written, two halves each, right to left; numbered where there are several. `shown`: those the card has
 *  already, left out. */
function baytsHtml(s: Shahid, shown?: Set<string>): string {
  const all = baytsOf(shawahid!, s), vs = all.filter((v) => !shown?.has(`${s.poem} ${v.n}`));
  vs.forEach((v) => shown?.add(`${s.poem} ${v.n}`));
  return vs.length ? `<div class="bayts" dir="rtl" lang="ar">${vs.map((v) => `<p>${all.length > 1 ? `<span class="n">${arDigits(v.n)}</span>` : ""}<span>${esc(v.a)}</span> <span>${esc(v.b)}</span></p>`).join("")}</div>` : "";
}
const shahidHtml = (s: Shahid | null, cites: string, shown?: Set<string>) =>
  s ? `<div class="shahid">${baytsHtml(s, shown)}<div class="cites">${esc(shahidLine(s))}</div></div>` : citesHtml(cites);
/** The verse of an option, all its ways together. */
const keyShahid = (k: CatKey, rawi: string): Shahid | null => {
  if (!shawahid) return null;
  if (k.kind === "farsh") return k.slot ? farshShahid(shawahid, k.slot, rawi) : null;
  const [rule, slot] = k.key.split("@");
  return shahidOf(shawahid, rule, rawi, undefined, slot);
};
/** The options whose verses are unfolded, kept across redraws. */
const openVerses = new Set<string>();
/** An option's row names its verse; the verse itself unfolds. */
function rowShahid(k: CatKey, rawi: string): string {
  const s = keyShahid(k, rawi);
  if (!s) return citesHtml(citesOf(k));
  return `<details class="shahid" data-v="${esc(k.key)}"${openVerses.has(k.key) ? " open" : ""}><summary class="cites">${esc(shahidLine(s))}</summary>${baytsHtml(s)}</details>`;
}
const keyOf = (rawi: string, key: string) => catalogues.get(rawi)?.keys.find((k) => k.key === key);

// --- the reading of the open page ----------------------------------------------------------------------

interface Reading {
  rawi: string;
  page: number;
  pack: Pack | null;
  view: PageView;
  /** The page's default view (pack pages only). */
  base: PageView | null;
  /** What was set and what follows from it (src/settle.ts): the page is read with `settled.choice`. */
  settled: Settled;
  /** A page that still refuses the settled choice (it should not): it is drawn in its default reading. */
  refusal: Refusal | null;
  showing: "choice" | "default";
  dropped: { key: string; wajh: string; has: string[] }[];
  pageChoice: Record<string, string>;
  keys: PageKey[];
  dl?: DrawList;
  /** The shaper `dl` was laid out with: its glyphs are that font's. */
  shaper?: Shaper;
  /** What is drawn: `view` with the madd signs put in (src/madd_reader.ts), or `view` itself where there are none. */
  madd: MaddShown;
  /** The words drawn with a mark (a coloured letter or a bar): a tap on one opens its card (a phone). */
  marked?: Set<string>;
  /** The stops drawn on this reading: the setting's, and the one the reader asked for (`asked`, its word). */
  stops?: Stopped;
}
interface Stopped {
  bundle: StopBundle | null;
  asked: string | null;
  /** The stops by their word. */
  on: ReadonlyMap<string, StopOn>;
  /** The words they redrew. */
  slots: ReadonlySet<string>;
  /** Each stopped word's text as it is read joined. */
  joined: ReadonlyMap<string, string | undefined>;
  /** A stop is drawn on the word before the page. */
  begun: boolean;
  /** Of the setting's stops, those an option of the reader's changes, by word: they are not drawn. */
  left: ReadonlyMap<string, string[]>;
  /** The setting's stops could not be had: the page is read joined. */
  none?: "failed" | "stale" | "unbuilt";
}
let current: Reading[] = [];

/** The rāwī's settled choice. A stored or linked choice whose wujūh cannot stand together is cut down first, and
 *  what was left out is said (renderNotices). */
function settled(rawi: string, cat: Catalogue): Settled {
  const got = settle(cat, choices[rawi] ?? {});
  if (got) return got;
  const a = admit(cat, choices[rawi] ?? {});
  choices[rawi] = a.kept;
  leftOut.set(rawi, a.left);
  return settle(cat, a.kept) ?? { choice: {}, followed: {} };
}

const wordOf = (v: PageView, slot: string) => v.lines.flatMap((l) => (l.type === "text" ? l.items : []))
  .find((x): x is Extract<Item, { t: "word" }> => x.t === "word" && x.slot === slot);

async function read(rawi: string, page: number): Promise<Reading> {
  const pack = await loadPack(rawi, page);
  const cat = catalogues.get(rawi) ?? await loadCat(rawi);
  const st0 = settled(rawi, cat);
  if (!pack) { const view = await loadView(rawi, page); return { rawi, page, pack: null, view, madd: maddShown(view, null, maddBox.checked), base: null, settled: st0, refusal: null, showing: "default", dropped: [], pageChoice: {}, keys: [] }; }
  // the settled choice, tied keys following their parent, is what the page reads; `dropped` speaks of the user's keys
  const pc = pageChoice(pack, wholeChoice(cat, st0.choice));
  const r: Reading = { rawi, page, pack, view: null as never, madd: null as never, base: defaultOf(pack), settled: st0, refusal: null, showing: "choice", dropped: pageChoice(pack, choices[rawi] ?? {}).dropped, pageChoice: pc.choice, keys: pageKeys(pack, cat) };
  try {
    r.view = resolve(pack, pc.choice);
    await putStops(r, pack, pc.choice);
  } catch (e) {
    if (!(e instanceof Refused)) throw e;
    console.error(e);
    r.refusal = e.refusal;
    r.view = r.base!;
    r.showing = "default";
  }
  // the madd signs are fetched with the page, so that it is drawn once, with them or without (src/madd_reader.ts)
  r.madd = await readMadd(maddData, pack, r.view, maddBox.checked);
  return r;
}

/** The stops put in a reading: the setting's (View, "Stops"), and the one the reader asked for on it. Where the stop data
 *  cannot be had the page stays joined, and `none` says why. */
async function putStops(r: Reading, pack: Pack, choice: Choice) {
  const { rawi, page } = r, asked = stop && stop.rawi === rawi && stop.page === page ? stop : null;
  const set = stopSet(settings), signs = pauses;
  if (!asked && set === "joined") return;
  let got: Awaited<ReturnType<StopData["page"]>> | { kind: "failed" };
  try { got = await stopData.page(pack); } catch (e) { console.error(e); got = { kind: "failed" }; }
  if (got.kind !== "ok") {
    r.stops = { bundle: null, asked: null, on: new Map(), slots: new Set(), joined: new Map(), begun: false, left: new Map(), none: got.kind };
    return;
  }
  const { bundle, page: rows } = got;
  const over = readOver && readOver.rawi === rawi && readOver.page === page ? readOver.slots : null;
  const signed = signs ? withPauseSigns(r.view, signs) : r.view;
  const wanted = stopsOf(pack, signed, rows, set, signs ? signsBefore(signed, signs) : undefined, (slot, row) => stopOf(rawi, slot, row))
    .filter((x) => !over?.has(x.slot) && x.slot !== asked?.slot);
  if (asked) wanted.push(asked);
  const text = r.view;
  const done = composed(pack, choice, bundle, rows, wanted, asked?.slot);
  r.view = done.view;
  const on = done.on.filter((x) => x.slot !== rows.b?.[0]);
  r.stops = {
    bundle, asked: asked?.slot ?? null, left: done.left, begun: on.length < done.on.length,
    on: new Map(on.map((x) => [x.slot, x])),
    slots: new Set([...done.slots, ...on.map((x) => x.slot)]),
    joined: new Map(on.map((x) => [x.slot, wordOf(text, x.slot)?.text ?? undefined])),
  };
}
/** A stop as it is first drawn on a word: by the form the reader chose for a sūrah's last word (Options, `waqf`), where this
 *  word has it, else the default; by his own choice at the stops, where the word has that option. */
function stopOf(rawi: string, slot: string, row: StopRow | null): StopOn {
  const want = choices[rawi]?.waqf;
  const pick = row && want !== undefined ? row.f.findIndex((f) => f[0] === want && f[2] !== null) : -1;
  return { slot, row, form: pick >= 0 ? pick : row?.d ?? 0, start: 0, value: chosenValue(row, atStop[rawi]) };
}

// --- drawing ----------------------------------------------------------------------------------------------

let drawSeq = 0;
/** What is on screen (rāwī, page, beside): a draw that changes it is a page turn (the rise; the scroll to the top). */
let shownKey = "";
/** The last page's drawn size, px, for the placeholder of the next. */
let lastBox: { w: number; h: number } | null = null;

/** The sūrahs on a page: the one its first word is in, and each that starts on it. */
function surahsOn(v: PageView): number[] {
  const out = [+v.ref.split(":")[0]];
  for (const l of v.lines) if (l.type === "surah_header" && !out.includes(l.surah)) out.push(l.surah);
  return out.filter((n) => n > 0);
}
const surahName = (n: number) => site.surahs.find((s) => s.n === n);
const juzOf = (page: number) => site.juz?.[page - 1] ?? null;

/** The pager's position, at once on a turn (before the page is read). */
function showPosition(page: number, last: number) {
  $("pos-page").textContent = String(page);
  $("pos-of").textContent = `of ${last}`;
  const j = juzOf(page);
  $("pos-sub").textContent = j ? `Juzʾ ${j} · tap to go elsewhere` : "Tap to go elsewhere";
  pageInfo.textContent = `of ${last}${j ? ` · Juzʾ ${j}` : ""}`;
}

/** How the next page drawn comes in: `rise` after a jump; "" after a slide, which has brought it in already; from the
 *  side it is on for a click's turn on a wide screen. Read by the draw that the turn starts. */
let enter = "turn";

async function draw() {
  const seq = ++drawSeq;
  const come = enter;
  enter = "turn";
  const rawi = rawiSel.value;
  const page = nearest(+pageIn.value || layout.first);
  pageIn.value = String(page);
  const ps = pages();
  pageIn.max = String(ps[ps.length - 1]);
  prev.disabled = page === ps[0];
  next.disabled = page === ps[ps.length - 1];
  showPosition(page, ps[ps.length - 1]);
  saveState(page);
  const cmp = cmpRawi;
  const key = `${rawi}|${page}|${cmp ?? ""}`;
  const turning = key !== shownKey;
  // the page turned away from is kept, so that turning back is at once
  if (turning) keepDrawn();
  // a page drawn ahead is shown in this same task: no placeholder, no frame of the old page (one the reader stopped on is never ahead)
  const as = stop || readOver ? "" : keyFor(page);
  const ahead = as ? spreads.get(as) : undefined;
  // a page that takes a moment to read: a light placeholder in its place (not for a toggle on the same page)
  const wait = turning && !ahead ? setTimeout(() => { if (seq === drawSeq) placeholder(page); }, 120) : 0;
  try {
    // the rāwī's own reading first, the one compared with it second (on the right of a wide screen)
    const ruw = cmp ? [rawi, cmp] : [rawi];
    let spread = ahead ?? (as && pending.has(as) ? await pending.get(as)! : null);
    if (!spread) {
      const rs = await Promise.all(ruw.map((r) => read(r, page)));
      await Promise.all(ruw.map((r) => catalogues.get(r) ?? loadCat(r)));   // (for the marks' names)
      spread = { rs, secs: null, pitch: 0 };
    }
    if (!ahead && maddBox.checked) await knowMaddRuwat();   // (cached by the reads: which ruwāt have signs, for the notices)
    if (seq !== drawSeq) return;
    if (leftOut.size) saveState(page);   // (the link and the store hold the choice as it was admitted)
    clearTimeout(wait);
    const tl = performance.now();
    const rs = spread.rs;
    laidPitch = spread.pitch || layOut(rs);
    const tp = performance.now();
    // what is on screen is not also "ahead": a later relayout would change it under its key
    spreads.delete(as);
    current = rs;
    storePlace(page);   // (now with the word the page begins with)
    paint(turning, come, spread.secs ?? undefined);
    shownKey = key;
    noteDrawn();
    // F22: a page turn or a change of rāwī is said once (not the first page, an option or a word)
    if (turning && announced) announce(rs);
    announced = true;
    for (const r of ruw) prefetchAround(packIndex, r, page, undefined, layout.base);
    const own = rs[0];
    renderNotices(own, rs);
    renderPanel(own);
    renderKey();
    syncMaddRow();
    // (a sheet opened over the card keeps the screen: the card does not come back over it)
    if (!selected) closeCard();
    else if (!(narrow() && openSheetName)) openCard(selected);
    prepareAround();
    const te = performance.now();
    if (toggleAt !== null) { lastToggleMs = te - toggleAt; toggleAt = null; }
    stats.textContent = `cold start ${coldStart.toFixed(0)} ms · layout ${(tp - tl).toFixed(1)} ms · paint ${(te - tp).toFixed(1)} ms` +
      (lastToggleMs !== null ? ` · last switch → page ${lastToggleMs.toFixed(0)} ms` : "");
    (window as any).__last = { layout: tp - tl, paint: te - tp, coldStart, toggle: lastToggleMs, changed: [...changed(own)], refusal: own.refusal, warnings: rs.flatMap((r) => r.dl!.warnings), ahead: !!ahead };
    errorBox.replaceChildren();
  } catch (e) {
    clearTimeout(wait);
    if (seq !== drawSeq) return;
    // F23: a plain sentence and a way out; the stack goes to the console (and on the page under ?dev)
    console.error(e);
    const stack = e instanceof Error ? e.stack ?? e.message : String(e);
    main.replaceChildren();
    shownKey = "";
    errorBox.innerHTML = `<p>Page ${page} could not be opened${e instanceof LoadError ? `: ${esc(startupMessage(e))}` : ""}. If you are offline, reconnect and try again.</p>` +
      `<button data-retry>Try again</button>` + (DEV ? `<pre>${esc(stack)}</pre>` : "");
    errorBox.querySelector("[data-retry]")!.addEventListener("click", () => { errorBox.replaceChildren(); draw(); });
  }
}

// --- pages drawn ahead, and the turn ----------------------------------------------------------------------------------

/** A page read and laid out before it is turned to; `secs` its elements, built when first wanted and used once. */
interface Spread { rs: Reading[]; secs: Section[] | null; pitch: number }
/** The last few: the next page, the previous, and the one just left. */
const spreads = new Recent<Spread>(3);
const pending = new Map<string, Promise<Spread | null>>();

/** All that changes how `page` would be drawn now (src/prepared.ts). */
function keyFor(page: number): string {
  const rawi = rawiSel.value, cmp = cmpRawi, n = cmp && !phone() ? 2 : 1;
  const { W, H } = area(n);
  return drawingKey({
    rawi, page, cmp, showCmp: !!cmp && phone() && showCmp, choice: [choices[rawi] ?? {}, cmp ? choices[cmp] ?? {} : undefined],
    stops: stopSet(settings), atStop: [atStop[rawi], cmp ? atStop[cmp] : undefined],
    marks: marks.checked, madd: maddBox.checked, ruku: rukuBox.checked, highlight: hlBox.checked, fit: fitSel.value,
    painter: painter.value, theme, pitch: pitchHere(n),
    size: [Math.round(W), Math.round(H), zoom?.mode ?? "", zoom?.mode === "scale" ? zoom.f : 0, phone()],
  });
}
/** A reading to read again on the next turn: something of it did not load. */
const lacking = (r: Reading) => r.madd.state === "failed" || r.stops?.none === "failed";
/** The key of the pages on screen, as they were drawn; "" where they are not one to keep (a stop asked for or read over, a failed load). */
let drawnAs = "";
function noteDrawn() {
  const own = current[0];
  const whole = own && own.rawi === rawiSel.value && (current[1]?.rawi ?? null) === cmpRawi && pitchHere(shown().length) === laidPitch;
  drawnAs = whole && !stop && !readOver && !current.some((r) => r.stops?.asked || lacking(r)) ? keyFor(own.page) : "";
}
function keepDrawn() {
  if (drawnAs) spreads.set(drawnAs, { rs: current, secs: null, pitch: laidPitch });
  drawnAs = "";
}

/** Read, lay out and build `page` as it would be drawn now. Says nothing, changes nothing the reader can see. */
function prepare(page: number): Promise<Spread | null> {
  const as = keyFor(page);
  const hit = spreads.get(as);
  if (hit) return Promise.resolve(hit);
  let p = pending.get(as);
  if (p) return p;
  const ruw = cmpRawi ? [rawiSel.value, cmpRawi] : [rawiSel.value];
  p = (async () => {
    const rs = await Promise.all(ruw.map((r) => read(r, page)));
    await Promise.all(ruw.map((r) => catalogues.get(r) ?? loadCat(r)));
    if (keyFor(page) !== as) return null;   // the choice or the screen changed while it was read
    const spread: Spread = { rs, secs: null, pitch: layOut(rs) };
    spread.secs = shownOf(rs).map((r) => buildSection(r, null));
    // a page whose madd data or stops failed is read again on the turn
    if (!rs.some(lacking)) spreads.set(as, spread);
    return spread;
  })().catch(() => null).finally(() => pending.delete(as));
  pending.set(as, p);
  return p;
}

const idle = (f: () => void) => {
  if (typeof requestIdleCallback === "function") requestIdleCallback(() => f(), { timeout: 1500 }); else setTimeout(f, 200);
};
let aheadSeq = 0;
/** When idle, the next page (and the verses of the rulings, once), then the previous one. */
function prepareAround() {
  const seq = ++aheadSeq;
  idle(() => {
    if (seq !== aheadSeq) return;
    const go1 = (d: Turn) => { const p = neighbourPage(d); return p === undefined ? Promise.resolve(null) : prepare(p); };
    void go1(1).then(() => { needShawahid(); idle(() => { if (seq === aheadSeq) void go1(-1); }); });
  });
}

/** The page on side `d` of the one asked for, if there is one. */
function neighbourPage(d: Turn): number | undefined {
  const ps = pages(), k = ps.indexOf(+pageIn.value);
  return d && k >= 0 ? ps[k + d] : undefined;
}

/** The box beside `main` the neighbour is drawn in while a page slides. */
const leaf = $("leaf");
let leafPage = 0;
function fillLeaf(d: Turn) {
  const page = neighbourPage(d)!;
  leafPage = page;
  leaf.style.top = `${main.offsetTop}px`;
  leaf.style.left = `${main.offsetLeft}px`;
  leaf.style.width = `${main.offsetWidth}px`;
  leaf.style.height = `${main.offsetHeight}px`;
  leaf.style.padding = getComputedStyle(main).padding;
  leaf.dataset.from = d > 0 ? "left" : "right";
  const put = (spread: Spread) => {
    const secs = (spread.secs ??= shownOf(spread.rs).map((r) => buildSection(r, null)));
    leaf.classList.toggle("two", secs.length > 1);
    leaf.replaceChildren(...secs.map((x) => x.el));
    sizePages(secs.map((x) => x.el));
    leaf.scrollTop = 0;
    leaf.scrollLeft = secs.length === 1 ? leaf.scrollWidth : 0;
  };
  const got = spreads.get(keyFor(page));
  if (got) { put(got); return; }
  leaf.classList.remove("two");
  leaf.innerHTML = placeholderHtml(page);
  void prepare(page).then((s) => { if (s && leafPage === page && !leaf.hidden) put(s); });
}

const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const turner = makeTurner({
  main, leaf,
  width: () => main.offsetWidth,
  can: (d) => neighbourPage(d) !== undefined,
  fill: fillLeaf,
  clear: () => { leafPage = 0; leaf.replaceChildren(); },
  commit: (d, fromPage) => {
    const to = neighbourPage(d);
    if (to === undefined) return;
    enter = "";
    go(to, fromPage);
    // not ready: its placeholder stays where the slide left it
    if (shownKey.split("|")[1] !== String(to)) placeholder(to);
  },
  reduced,
});

/** One page on or back, for a key, a button or an edge tap. */
function turnBy(d: 1 | -1, fromPage = false) {
  turner.finish();
  if (neighbourPage(d) === undefined) return;
  // a page wider than the area is panned, not slid
  if (main.dataset.over === "x") { step(d, fromPage); return; }
  // a wide screen with a mouse: the page is there at once, and settles from its side
  if (!phone() && matchMedia("(hover: hover) and (pointer: fine)").matches) {
    enter = d > 0 ? "in-left" : "in-right";
    step(d, fromPage);
    return;
  }
  turner.slide(d, fromPage);
}

/** The line pitch the pages on screen are laid out at (font units), and the one the reading area asks for (src/setting.ts). */
let laidPitch = 0;
function pitchHere(pages: number): number {
  const { W, H } = area(pages), outer = rukuBox.checked ? RUKU_MARGIN : 0;
  // the running head and the folio over and under a page as wide as the area, and on a pair the rāwī's name over it
  const line = Math.min(22, Math.max(13, W * 0.026)) * 1.7, name = pages > 1 ? 20 : 0;
  return pagePitch(W * PAGE_PX / (PAGE_PX + outer), H - 2 * line - name, textWidth(layout.id, fitSel.value === "digitalkhatt"), layout.rows);
}
/** The readings' draw lists, at the pitch of the reading area, which it returns. */
function layOut(rs: Reading[]): number {
  const natural = fitSel.value === "natural", dk = fitSel.value === "digitalkhatt";
  const pitch = pitchHere(rs.length > 1 && !phone() ? 2 : 1);
  // the page as drawn: `r.madd.view` (the madd signs in, where there are any), in the script chosen. The IndoPak spelling is
  // for drawing only: `r.view` stays what the options resolved to, and the text layer is the engine's own text
  // (so are the Indo-Pak pause signs, put in first: that spelling goes by the signs shown)
  const views = rs.map((r) => {
    const v = pauses ? withPauseSigns(r.madd.view, pauses) : r.madd.view;
    if (script !== "indopak") return v;
    const { before, after } = (r.pack ?? {}) as { before?: string; after?: string };
    return indopakView(v, { before, after, ...(pauses ? { beforeSigns: signsBefore(v, pauses) } : {}), stops: r.stops?.joined, begun: r.stops?.begun, lengths: r.madd.state === "on" });
  });
  const geometry = natural ? sliceGeometry(1000 / widestLine(shaper, views), shaper.upem) : readerGeometry(shaper.upem, textWidth(layout.id, dk), pitch, layout.rows);
  // the rukūʿ marks are an edition mark set, not a reading: a view option; their margin is there only when they are
  geometry.outer = rukuBox.checked ? RUKU_MARGIN : 0;
  for (const [i, r] of rs.entries()) {
    r.shaper = shaper;
    r.dl = layoutSpaced(shaper, views[i], { style: PAGE_STYLE, geometry, marks: marks.checked, label: catalogueLabeller(catalogues.get(r.rawi)!), ruku: rukuBox.checked, legend: false, fitLine: natural ? fitNatural : dk ? fitDigitalKhatt : fitMadina, ...r.madd.layout });
    r.marked = markedSlots(r.dl);
    // the madd bars are gone with the signs on: a word that had one is still marked (a tap opens its card), and so is one
    // with a square
    if (r.madd.state === "on" && marks.checked) for (const s of [...maddBarSlots(r.madd.view), ...squareSlots(r.dl)]) r.marked.add(s);
  }
  return pitch;
}
/** The reading area changed (a window, a phone turned, a note over the page): where it asks for another pitch, the pages are
 *  laid out again, once it has stopped changing. */
let pitchTimer = 0;
function followArea() {
  clearTimeout(pitchTimer);
  pitchTimer = setTimeout(() => {
    if (!current.length || pitchHere(shown().length) === laidPitch) return;
    laidPitch = layOut(current);
    paint();
    noteDrawn();
    prepareAround();
  }, 120) as unknown as number;
}

/** The words a mark is drawn on: a letter in another colour than the ink (or the grey of a word with no text), a sign over one
 *  that its text does not write, a bar (in black and white, the line under such a letter is one). */
function markedSlots(dl: DrawList): Set<string> {
  const out = new Set<string>();
  for (const g of dl.glyphs) if (g.slot && (g.mark === "over" ? g.rule !== undefined : !g.mark && g.colour !== PAGE_STYLE.ink && g.colour !== PAGE_STYLE.missing)) out.add(g.slot);
  for (const d of dl.decorations) if (d.kind === "bar" && d.slot) out.add(d.slot);
  return out;
}

function placeholderHtml(page: number): string {
  const box = lastBox ?? { w: 360, h: 580 };
  return `<section class="page placeholder" aria-busy="true" style="--pw:${box.w}px"><div class="rhead"></div>` +
    `<div class="surface" style="width:${box.w}px;height:${box.h}px"><span>Opening page ${page}…</span></div><div class="folio" lang="ar" aria-hidden="true">${arDigits(page)}</div></section>`;
}
function placeholder(page: number) {
  main.classList.remove("two");
  main.innerHTML = placeholderHtml(page);
}

function changed(r: Reading): Set<string> {
  if (!r.base || r.showing !== "choice") return new Set();
  const out = changedSlots(r.base, r.view);
  for (const s of r.stops?.slots ?? []) out.delete(s);   // (a stop is not a choice)
  return out;
}

/** The surfaces drawn, for the taps: the element and its reading. */
let drawn: { el: HTMLElement; r: Reading }[] = [];

/** Of the readings of a page, those shown: both when comparing on a wide screen; on a phone the one the switch shows. */
const shownOf = (rs: Reading[]) => (rs.length > 1 && phone() ? [rs[showCmp ? 1 : 0]] : rs);
const shown = () => shownOf(current);
let shownTwo = false;
/** The first page has been drawn: from then on a turn is announced. */
let announced = false;
/** The live region's sentence for the readings on screen (rāwī, page, sūrah). */
function announce(rs: Reading[]) {
  const sus = rs[0] ? surahsOn(rs[0].view).map(surahName).filter((s) => s !== undefined).map((s) => s.en ?? s.name ?? `Sūrah ${s.n}`) : [];
  live.textContent = announcement(rs.map((r) => RAWI.get(r.rawi)?.full ?? NAMES[r.rawi] ?? r.rawi), rs[0]?.page ?? 0, sus);
}
/** One page's element: its heading, running head, drawing and folio. The text layer is put in when it is shown. */
interface Section { el: HTMLElement; surface: HTMLElement; r: Reading }
function buildSection(r: Reading, chosen: string | null): Section {
  const dl = r.dl!;
  const box = document.createElement("section");
  box.className = "page";
  box.dataset.w = String(dl.width);
  box.dataset.h = String(dl.height);
  // the heading: the rāwī, the page and its sūrahs (read by mobile/scripts/android.mjs: "<rāwī> · page N · …")
  const sus = surahsOn(r.view).map(surahName).filter((s) => s !== undefined);
  const names = sus.map((s) => s.en ?? s.name ?? `Sūrah ${s.n}`).join(", ");
  box.innerHTML = `<h2>${esc(NAMES[r.rawi] ?? r.rawi)} · page ${r.page} · ${esc(names)}` +
    (DEV ? ` <span class="ref">${esc(r.view.ref.replace("-", "–"))}</span>` : "") + `</h2>`;
  // the running head, as the print has it: the sūrah on the right, the juzʾ on the left; the folio below the page
  const first = sus[0], j = juzOf(r.page);
  const head = document.createElement("div");
  head.className = "rhead";
  head.lang = "ar"; head.dir = "rtl";
  head.setAttribute("aria-hidden", "true");
  head.innerHTML = `<span>${first?.name ? `سورة ${esc(first.name.replace(/[ً-ٰٟۖ-ۭ]/g, ""))}` : ""}</span><span>${j ? `الجزء ${arDigits(j)}` : ""}</span>`;
  box.append(head);
  // highlight (changed words) and the selected word: rectangles behind the glyphs, from the word boxes
  const hl = hlBox.checked ? changed(r) : new Set<string>();
  // the word the reader stopped on keeps a dashed frame while its card is closed, so that he sees why it is drawn so (the
  // setting's stops have none: they are on every line)
  const stopAt = r.stops?.asked;
  const look = PAGE_MARKS[theme];
  const rects = dl.words.filter((w) => hl.has(w.slot) || w.slot === chosen || w.slot === stopAt).map((w) => {
    const sel = w.slot === chosen;
    return { x: w.x0 - 3, y: w.y0 + 4, w: w.x1 - w.x0 + 6, h: w.y1 - w.y0 - 8, fill: hl.has(w.slot) ? look.changed : sel ? look.chosen : "none", stroke: sel || w.slot === stopAt ? look.line : "none", dash: !sel && w.slot === stopAt };
  });
  const surface = document.createElement("div");
  surface.className = "surface";
  surface.setAttribute("aria-hidden", "true");
  if (lastBox) surface.style.width = `${lastBox.w}px`;
  if (painter.value === "svg") {
    const extra = rects.map((q) => `<rect x="${q.x.toFixed(1)}" y="${q.y.toFixed(1)}" width="${q.w.toFixed(1)}" height="${q.h.toFixed(1)}" rx="6" fill="${q.fill}" stroke="${q.stroke}" stroke-width="2"${q.dash ? ` stroke-dasharray="8 6"` : ""}/>`).join("");
    surface.innerHTML = toSVG(dl, r.shaper!, { extra, background: null });
  } else {
    // drawn by fitPages, at the size it is shown (a canvas scaled up would blur)
    surface.append(document.createElement("canvas"));
    canvasJobs.set(surface, { dl, shaper: r.shaper!, rects, w: 0 });
  }
  box.append(surface);
  const folio = document.createElement("div");
  folio.className = "folio";
  folio.lang = "ar";
  folio.setAttribute("aria-hidden", "true");
  folio.textContent = arDigits(r.page);
  box.append(folio);
  return { el: box, surface, r };
}

/** The pages on screen. `come`: how a page turned to comes in; `ahead`: its elements, built before the turn. */
function paint(turning = false, come = "", ahead?: Section[]) {
  // the same page drawn again (a toggle, a word chosen): it keeps its place in a page larger than the screen
  const keep = turning ? null : viewCentre();
  main.replaceChildren();
  const rs = shown();
  shownTwo = rs.length > 1;
  main.classList.toggle("two", shownTwo);
  const built = ahead && !selected ? ahead : rs.map((r) => buildSection(r, selected));
  drawn = [];
  for (const { el: box, surface, r } of built) {
    box.className = turning && come ? `page ${come}` : "page";
    // F22: the drawing is a picture to assistive technology; the page's words are a hidden text layer (a11y.ts), from the
    // same view, so a changed option changes it too. Each reading shown has its own
    const text = document.createElement("div");
    text.className = "sr-only text-layer";
    text.lang = "ar"; text.dir = "rtl";
    text.innerHTML = textLayerHtml(textLayer(r.madd.view, (n) => surahName(n)?.name ?? undefined));
    box.querySelector(".rhead")!.after(text);
    main.append(box);
    drawn.push({ el: surface, r });
  }
  fitPages(keep);
  syncNote();
  if (turning) {
    // F28: a turn starts at the page's top; a page wider than the area shows its right edge, where the lines begin
    // (two pages: the left one, the rāwī read)
    main.scrollTop = 0;
    main.scrollLeft = rs.length === 1 ? main.scrollWidth : 0;
    scrollTo(0, 0);
  }
}

/** A canvas page (the ?dev Painter): its draw list and highlight boxes, and the CSS width it was last drawn for. */
type Rect = { x: number; y: number; w: number; h: number; fill: string; stroke: string; dash?: boolean };
const canvasJobs = new WeakMap<HTMLElement, { dl: DrawList; shaper: Shaper; rects: Rect[]; w: number }>();
function paintCanvas(surface: HTMLElement, cssW: number) {
  const job = canvasJobs.get(surface), c = surface.querySelector("canvas");
  if (!job || !c || job.w === cssW) return;
  job.w = cssW;
  const { dl, rects } = job;
  const k = (cssW * (devicePixelRatio || 1)) / dl.width;
  c.width = Math.ceil(dl.width * k);
  c.height = Math.ceil(dl.height * k);
  const ctx = c.getContext("2d")!;
  ctx.scale(k, k);
  ctx.translate(-dl.x0, 0);
  for (const q of rects) {
    ctx.beginPath(); ctx.roundRect(q.x, q.y, q.w, q.h, 6);
    if (q.fill !== "none") { ctx.fillStyle = q.fill; ctx.fill(); }
    if (q.stroke !== "none") { ctx.strokeStyle = q.stroke; ctx.lineWidth = 2; ctx.setLineDash(q.dash ? [8, 6] : []); ctx.stroke(); ctx.setLineDash([]); }
  }
  toCanvas(ctx, dl, job.shaper, null);
}

/** The page sizes, CSS px of a page's width: Fit width stops at FIT_WIDTH_MAX (a longer line is hard to follow), the
 *  steps at ZOOM_MAX; a screen whose fitted page would be narrower than COMFORT_MIN, but for an upright phone,
 *  opens at COMFORT (or the area's width) instead. */
const FIT_WIDTH_MAX = 900, ZOOM_MAX = 1400, COMFORT_MIN = 560, COMFORT = 680;
/** The steps of − and +, as times the fitted page's width: about 12% apart, rounded to 5%. */
const ZOOM_STEPS = Array.from({ length: 24 }, (_, k) => Math.round(1.12 ** k * 20) / 20);
/** What fitPages last found: the fitted page's width, the width shown, the widest the steps go, and the default. */
let sizes = { w0: 0, w: 0, max: 0, def: 0 };

/** What one of `n` pages side by side can take of the reading area, CSS px. */
function area(n: number): { W: number; H: number } {
  const cs = getComputedStyle(main);
  return {
    W: (main.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - (parseFloat(cs.columnGap) || 0) * (n - 1)) / n,
    H: main.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom),
  };
}

/** F2, and the page size: each page is first fitted whole into the reading area (two pages share its width; the
 *  running head, the folio and a caption are taken from the height first), then sized by the zoom: the fitted size,
 *  Fit width, a step, or the screen's default. A page larger than the area scrolls inside it. */
function sizePages(secs: HTMLElement[]) {
  const { W, H } = area(secs.length);
  let got = sizes;
  for (const sec of secs) {
    const sf = sec.querySelector<HTMLElement>(".surface")!;
    const pw = +sec.dataset.w!, ph = +sec.dataset.h!;
    const frame = sf.offsetWidth - sf.clientWidth;   // the surface's border
    // the running head and folio scale with the page: measured at the fitted size (two passes; the second settles it)
    let w0 = 0;
    for (let i = 0; i < 2; i++) {
      const extra = sec.offsetHeight - sf.offsetHeight + frame;
      w0 = Math.max(120, Math.floor(pw * Math.min((W - frame) / pw, (H - extra) / ph) + frame));
      sec.style.setProperty("--pw", `${w0}px`);
    }
    // (an upright phone keeps the whole page; a gain of a few px is not worth a scroll)
    const easy = w0 < COMFORT_MIN && (!phone() || W > H) ? Math.floor(Math.min(W, COMFORT)) : w0;
    const def = easy > w0 * 1.06 ? easy : w0;
    const max = Math.max(w0, ZOOM_MAX);
    const w = !zoom ? def : zoom.mode === "page" ? w0 : zoom.mode === "width" ? Math.max(w0, Math.floor(Math.min(W, FIT_WIDTH_MAX)))
      : Math.min(max, Math.max(w0, Math.round(w0 * zoom.f)));
    sec.style.setProperty("--pw", `${w}px`);
    sf.style.width = `${w}px`;
    paintCanvas(sf, w - frame);
    lastBox = { w, h: Math.floor((w - frame) * ph / pw + frame) };
    got = { w0, w, max, def };
  }
  return got;
}
/** The pages on screen at their size. `keep`: the point of the page at the centre of the view, kept there. */
function fitPages(keep: { x: number | null; y: number | null } | null = null) {
  const secs = [...main.querySelectorAll<HTMLElement>(".page:not(.placeholder)")];
  if (!secs.length) return;
  sizes = sizePages(secs);
  // the browser pans a page larger than the area; a sideways swipe turns the page only while nothing scrolls sideways
  main.dataset.over = main.scrollWidth > main.clientWidth + 1 ? "x" : main.scrollHeight > main.clientHeight + 1 ? "y" : "";
  if (keep) {
    main.scrollLeft = keep.x !== null ? keep.x * main.scrollWidth - main.clientWidth / 2 : secs.length === 1 ? main.scrollWidth : 0;
    main.scrollTop = keep.y !== null ? keep.y * main.scrollHeight - main.clientHeight / 2 : 0;
  }
  showZoom();
}
/** The point of the pages at the centre of the reading area, as fractions of the scrolled size; per axis, null where
 *  nothing scrolled that way (the whole page was in view: a larger page then starts at its top and right edge). */
const viewCentre = () => ({
  x: main.scrollWidth > main.clientWidth + 1 ? (main.scrollLeft + main.clientWidth / 2) / main.scrollWidth : null,
  y: main.scrollHeight > main.clientHeight + 1 ? (main.scrollTop + main.clientHeight / 2) / main.scrollHeight : null,
});

/** The size as the controls say it: Fit page, Fit width, or a percentage of the fitted page. */
function zoomLabel(): string {
  const { w0, w } = sizes;
  if (zoom?.mode === "width") return "Fit width";
  if (!w0 || w <= w0) return "Fit page";
  return `${Math.round((w / w0) * 100)}%`;
}
function showZoom() {
  const { w0, w, max, def } = sizes;
  const label = zoomLabel();
  for (const el of document.querySelectorAll(".zl")) el.textContent = label;
  zoomBtn.setAttribute("aria-label", `Page size: ${label}. Change`);
  for (const b of document.querySelectorAll<HTMLButtonElement>(".zstep")) b.disabled = +b.dataset.step! < 0 ? w <= w0 : w >= max;
  const mode = !zoom ? "default" : zoom.mode === "scale" ? "" : zoom.mode;
  for (const b of zoomMenu.querySelectorAll<HTMLElement>("[data-zoom]")) b.setAttribute("aria-checked", String(b.dataset.zoom === mode));
  for (const b of document.querySelectorAll<HTMLElement>(".zfit [data-zoom]")) b.setAttribute("aria-pressed", String(b.dataset.zoom === (zoom?.mode ?? (def > w0 ? "" : "page"))));
  $("zoom-default-sub").textContent = def > w0 ? `On this screen: ${Math.round((def / w0) * 100)}%, scrolls` : "On this screen: Fit page";
  $("zoom-sub").textContent = zoom?.mode === "width" ? "As wide as the screen allows" : w > w0 ? "Larger than the screen: scroll to read" : "The whole page in view";
}
/** A new page size: the point at the centre of the view stays there; kept on this device (not in the link). */
function setZoom(z: Zoom | null) {
  turner.cancel();
  zoom = z;
  fitPages(viewCentre());
  saveState(+pageIn.value);
  noteDrawn();
  prepareAround();
}
/** − and +: the next step down or up from the size shown; down to the fitted page, up to ZOOM_MAX. */
function zoomStep(d: 1 | -1) {
  const { w0, w, max } = sizes;
  if (!w0) return;
  const f = w / w0;
  if (d > 0) {
    if (w >= max) return;
    const n = ZOOM_STEPS.find((x) => x > f * 1.02) ?? max / w0;
    setZoom({ mode: "scale", f: Math.min(n, max / w0) });
  } else {
    const n = [...ZOOM_STEPS].reverse().find((x) => x < f / 1.02) ?? 1;
    setZoom(n <= 1 ? { mode: "page" } : { mode: "scale", f: n });
  }
}
for (const b of document.querySelectorAll<HTMLButtonElement>(".zstep")) b.addEventListener("click", () => zoomStep(+b.dataset.step! as 1 | -1));
for (const b of document.querySelectorAll<HTMLButtonElement>("[data-zoom]")) b.addEventListener("click", () => {
  const z = b.dataset.zoom;
  setZoom(z === "page" ? { mode: "page" } : z === "width" ? { mode: "width" } : null);
  if (b.closest("#zoom-menu")) openSheet(null);
});
zoomBtn.addEventListener("click", () => openSheet(openSheetName === "zoom" ? null : "zoom"));
// the menu: ↑ ↓ (Home, End) move among its three, Tab leaves it closed
zoomMenu.addEventListener("keydown", (e) => {
  const all = [...zoomMenu.querySelectorAll<HTMLElement>("button")], i = all.indexOf(document.activeElement as HTMLElement);
  if (e.key === "Tab") { openSheet(null); return; }
  const j = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: all.length - 1 }[e.key];
  if (j === undefined) return;
  e.preventDefault();
  all[(j + all.length) % all.length].focus();
});

// crossing the phone's width while comparing changes how many pages are shown
new ResizeObserver(() => { turner.finish(); turner.cancel(); if (current.length > 1 && shownTwo !== (shown().length > 1)) paint(); else fitPages(viewCentre()); followArea(); fitHeader(); syncBack(); }).observe(main);

// --- taps, swipes and long presses on the page ---------------------------------------------------------------

/** The word under a point, and the reading it is in. */
function wordAt(x: number, y: number): { slot: string; r: Reading } | null {
  for (const { el, r } of drawn) {
    const b = el.getBoundingClientRect();
    if (x < b.left || x > b.right || y < b.top || y > b.bottom) continue;
    const dl = r.dl!;
    const slot = hitTest(dl, dl.x0 + (x - b.left) * dl.width / b.width, (y - b.top) * dl.height / b.height);
    return slot ? { slot, r } : null;
  }
  return null;
}
/** Under `?dev`: where a word is on the screen (its box in client pixels), for scripts that tap a word by its slot. */
if (DEV) (globalThis as { wordRect?: unknown }).wordRect = (slot: string) => {
  for (const { el, r } of drawn) {
    const w = r.dl?.words.find((x) => x.slot === slot);
    if (!w) continue;
    const b = el.getBoundingClientRect(), dl = r.dl!;
    const sx = b.width / dl.width, sy = b.height / dl.height;
    return { left: b.left + (w.x0 - dl.x0) * sx, right: b.left + (w.x1 - dl.x0) * sx, top: b.top + w.y0 * sy, bottom: b.top + w.y1 * sy };
  }
  return null;
};
function showWord(hit: { slot: string; r: Reading } | null, x: number, y: number) {
  selected = hit?.slot ?? null;
  cardAt = { x, y, rawi: hit?.r.rawi ?? rawiSel.value };
  paint();
  if (selected) openCard(selected); else closeCard();
}

const LONG_PRESS = 500, SLOP = 10;
/** `axis`: which way a touch went first; sideways, the page is dragged from `from` on. */
let gesture: { id: number; x: number; y: number; dx: number; dy: number; long: boolean; timer: number; touch: boolean; axis: "" | "x" | "y"; from: number; at: number; samples: [number, number][] } | null = null;
main.addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  // a second finger (a pinch): neither a turn nor a tap
  if (gesture && e.pointerId !== gesture.id && !e.isPrimary) { dropGesture(); return; }
  dropGesture();   // a gesture whose pointerup went elsewhere
  turner.finish();
  try { main.setPointerCapture(e.pointerId); } catch { /* a synthetic event: no capture */ }
  const g = { id: e.pointerId, x: e.clientX, y: e.clientY, dx: 0, dy: 0, long: false, timer: 0, touch: e.pointerType !== "mouse", axis: "" as const, from: 0, at: 0, samples: [[e.timeStamp, e.clientX]] as [number, number][] };
  // a long press on any word opens its card
  const hit = wordAt(e.clientX, e.clientY);
  if (hit) g.timer = window.setTimeout(() => { g.long = true; showWord(hit, g.x, g.y); }, LONG_PRESS);
  gesture = g;
});
/** Where the dragged page is: with the finger, held back past the first and the last page. */
const dragged = (dx: number) => pageAt(dx, main.offsetWidth, (d) => neighbourPage(d) !== undefined);
main.addEventListener("pointermove", (e) => {
  const g = gesture;
  if (!g || e.pointerId !== g.id) return;
  g.dx = e.clientX - g.x; g.dy = e.clientY - g.y;
  g.samples.push([e.timeStamp, e.clientX]);
  if (g.samples.length > 12) g.samples.shift();
  const gone = Math.abs(g.dx) > SLOP || Math.abs(g.dy) > SLOP;
  if (gone) clearTimeout(g.timer);
  if (g.long || !g.touch) return;   // a mouse turns no page by dragging
  if (!g.axis && gone) {
    g.axis = Math.abs(g.dx) > Math.abs(g.dy) && main.dataset.over !== "x" ? "x" : "y";
    g.from = Math.sign(g.dx) * SLOP;   // (no jump as it takes hold, and a quick finger's first move is not lost)
  }
  if (g.axis !== "x") return;
  g.at = dragged(g.dx - g.from);
  turner.drag(g.at);
});
/** The gesture is over with no release of its own: a dragged page goes back. */
function dropGesture() {
  if (!gesture) return;
  clearTimeout(gesture.timer);
  if (gesture.axis === "x") turner.back();
  gesture = null;
}
main.addEventListener("pointercancel", dropGesture);
/** The click a browser sends after a tap goes to what is under the finger by then: a button of the bars the tap brought up.
 *  It is the page's tap, not that button's; the next touch is its own again. */
let tapped = false;
addEventListener("pointerdown", () => { tapped = false; }, true);
addEventListener("click", (e) => {
  if (tapped && !main.contains(e.target as Node)) { e.stopPropagation(); e.preventDefault(); }
  tapped = false;
}, true);
main.addEventListener("pointerup", (e) => {
  const g = gesture;
  if (!g || e.pointerId !== g.id) return;
  tapped = g.touch && e.isTrusted;
  clearTimeout(g.timer);
  gesture = null;
  if (g.long) return;
  if (g.axis === "x") {
    g.dx = e.clientX - g.x;
    turner.end(dragged(g.dx - g.from), speed(g.samples, e.timeStamp));
    return;
  }
  if (Math.abs(g.dx) > SLOP || Math.abs(g.dy) > SLOP) return;
  const hit = wordAt(e.clientX, e.clientY);
  // a wide screen: a click on a word opens its card, anywhere else closes it (as before)
  if (!phone()) { showWord(hit, e.clientX, e.clientY); return; }
  // a phone: a marked word opens its card; the edges turn the page (left: next, right: previous); else the bars
  if (hit && hit.r.marked?.has(hit.slot)) { showWord(hit, e.clientX, e.clientY); return; }
  const b = main.getBoundingClientRect(), fx = (e.clientX - b.left) / b.width;
  if (fx < 0.15) { turnBy(1, true); return; }
  if (fx > 0.85) { turnBy(-1, true); return; }
  if (!card.hidden) { closeCard(); return; }
  setBars(!bars());
});
main.addEventListener("contextmenu", (e) => { if (phone()) e.preventDefault(); });

// --- the key: the page's marks, wrapped by the browser (layout's own legend is off here) ------------------------------

function renderKey() {
  const seen = new Map<string, DrawList["legend"][number]>();
  for (const r of shown()) for (const e of r.dl!.legend) seen.set(`${e.colour} ${e.label} ${e.how}`, e);
  const ul = $("legend"), empty = $("legend-empty");
  ul.innerHTML = [...seen.values()].map((e) => {
    const bar = e.how === "word bar", dash = bar && e.label.startsWith("farsh");
    const sw = bar || theme === "mono" ? `<span class="sw bar${dash ? " dash" : ""}" style="border-color:${e.colour}"></span>` : `<span class="sw" style="background:${e.colour}"></span>`;
    return `<li><span class="sws" aria-hidden="true">${sw}</span><span class="lab">${esc(e.label)}<span class="how">${esc(e.how)}</span></span></li>`;
  }).join("");
  $("key-letter").innerHTML = theme === "mono" ? `<span class="sw bar letter"></span>line under a letter` : `<span class="sw"></span>coloured letter`;
  // the madd signs, when the page has them (src/madd_reader.ts): drawn from the same outlines as the page's
  const on = shown().find((r) => r.madd.state === "on");
  const box = $("key-madd");
  box.hidden = !on;
  const list = box.querySelector("ul")!;
  list.innerHTML = "";
  if (on) {
    const names = lengthNames(catalogues.get(on.rawi)?.keys ?? [], on.madd.alifs!);
    const G = shaper.glyphOf(0x0653)!, [bx0, by0, bx1, by1] = shaper.inkBounds(G);
    const tul = tulShape(shaper, G);
    const [sx0, sy0, sx1, sy1] = tul.box;
    const W = Math.max(bx1 - bx0, sx1 - sx0) * 1.3, H = Math.max(by1 - by0, sy1 - sy0) * 1.3;
    // y up in the font: flipped, each outline centred on its own box
    const svg = (d: string, [x0, y0, x1, y1]: readonly number[]) => `<svg class="sg madd" viewBox="${-W / 2} ${-H / 2} ${W} ${H}" aria-hidden="true">` +
      (d ? `<path transform="scale(1 -1) translate(${-(x0 + x1) / 2} ${-(y0 + y1) / 2})" d="${d}"/>` : `<path class="none" d="M${-W * 0.3} 0H${W * 0.3}"/>`) + `</svg>`;
    const sign = [svg("", [0, 0, 0, 0]), svg(shaper.glyphPath(G) ?? "", [bx0, by0, bx1, by1]), svg(tul.d, tul.box)];
    list.innerHTML = KEY_SIGNS.map((k, i) => `<li><span>${sign[i]}${esc([names.get(k.alifs), k.how].filter(Boolean).join(": "))}</span></li>`).join("");
    // the squares, those on the page
    const drawn = new Set(shown().flatMap((r) => r.dl!.glyphs.filter((g) => g.mark === "sound").map((g) => g.g)));
    list.innerHTML += KEY_SQUARES.filter((k) => drawn.has(k.glyph)).map((k) => `<li><span>${svg(shaper.glyphPath(k.glyph) ?? "", shaper.inkBounds(k.glyph))}${esc(k.how)}</span></li>`).join("");
  }
  empty.hidden = seen.size > 0;
  empty.textContent = marks.checked ? "Nothing on this page is marked." : "Marks are off (View, Marks).";
}

// --- the madd signs: the setting's row, and the data's index --------------------------------------------------------

/** The ruwāt the madd data lists, once its index is in; never rejects (a rāwī stays unknown while the index cannot be had). */
async function knowMaddRuwat(): Promise<void> {
  if (maddRuwat) return;
  try {
    const i = await maddData.index();
    maddRuwat = new Set(Object.keys(i.bundles).map((k) => k.split("/")[0]));
  } catch { /* the page is drawn without signs, and says so where the rāwī is known to have them */ }
}
const MADD_SUB = "The length of each madd; for Warsh also a square under a heavy lām or a light rāʾ";
/** The setting is off the table (disabled, with the reason) when no reading on screen has madd data. */
function syncMaddRow() {
  const here = [rawiSel.value, ...(cmpRawi ? [cmpRawi] : [])];
  const none = maddRuwat !== null && !here.some((r) => maddRuwat!.has(r));
  maddBox.disabled = none;
  $("madd-row").classList.toggle("off", none);
  $("madd-sub").textContent = none ? `No such signs for ${here.length > 1 ? "these readings" : "this reading"} yet` : MADD_SUB;
  if (maddRuwat === null) void knowMaddRuwat().then(() => { if (maddRuwat) syncMaddRow(); });
}

// --- notices ----------------------------------------------------------------------------------------------

/** An option in a sentence: its label, and a place key's āyah. */
const keyName = (k: CatKey | undefined): string => !k ? "an option" : `${k.label ?? "an option"}${k.scope === "place" && k.slot ? ` at ${placeOf(k)}` : ""}`;
/** A wajh in a sentence, its length or gloss left off: "tawassuṭ, 2 alifs (4 ḥarakāt)" → "tawassuṭ". */
function wajhName(k: CatKey | undefined, w: string): string {
  if (k?.kind === "farsh") return farshText(w);
  const l = k?.labels?.[w];
  return l?.en?.split(/,| \(/u)[0] || l?.ar || w;
}
const setName = (rawi: string, key: string, wajh: string) => `${wajhName(keyOf(rawi, key), wajh)} (${keyName(keyOf(rawi, key))})`;

function renderNotices(r: Reading, rs: Reading[] = [r]) {
  const out: string[] = [];
  if (!r.pack) {
    out.push(`<div class="notice info">Page ${r.page}: only the default reading of ${esc(NAMES[r.rawi])} is shown here. No reading pack ` +
      `covers it (the packs end at page ${lastPackPage(r.rawi)}), so the options are unavailable on this page.</div>`);
  } else if (r.showing === "default") {
    out.push(`<div class="notice info">This page could not take your choices, so it is shown in the default reading.</div>`);
  } else {
    for (const d of r.dropped) {
      const k = keyOf(r.rawi, d.key);
      out.push(`<div class="notice info">${keyText(k)}: this page has only ${d.has.map((w) => wajhText(k, w)).join(", ")}, not your ` +
        `${wajhText(k, d.wajh)}; it is read at the page's default here.</div>`);
    }
  }
  for (const x of rs) {
    const left = leftOut.get(x.rawi);
    if (!left?.length) continue;
    out.push(`<div class="notice info leftout"><span>Left out, as it is not read with your other choices: ` +
      `${esc(left.map(([k, w]) => setName(x.rawi, k, w)).join(", "))}.</span>` +
      `<button class="x" data-leftout-x aria-label="Dismiss this note">${CLOSE_ICON}</button></div>`);
  }
  // the madd signs that could not be had, for a rāwī the data's index lists (nothing for one it does not, or while it is unknown)
  for (const x of rs) {
    const t = x.madd.state === "stale" || maddRuwat?.has(x.rawi) ? maddNotice(x.madd.state, NAMES[x.rawi] ?? x.rawi) : null;
    if (t) out.push(`<div class="notice info" role="status">${esc(t)}</div>`);
  }
  // the setting's stops that could not be had, or that an option of the reader's changes
  for (const x of rs) {
    if (x.stops?.none && settings.stops !== "joined") {
      out.push(`<div class="notice info" role="status">${x.stops.none === "failed" ? `${STOPS_NOTICE} If you are offline, reconnect and turn to it again.` : `There are no stop forms for ${esc(NAMES[x.rawi] ?? x.rawi)} on this page, so it is shown joined.`}</div>`);
    }
    const left = [...x.stops?.left.values() ?? []].filter((k) => k.length);
    if (left.length) out.push(`<div class="notice info" role="status">${left.length === 1 ? "One stop is" : `${left.length} stops are`} left joined on this page: stops are drawn for the default options only, and you changed ${changing(x, left.flat()).join(", ")}.</div>`);
  }
  notices.innerHTML = out.join("");
  notices.querySelector<HTMLButtonElement>("[data-leftout-x]")?.addEventListener("click", () => { leftOut.clear(); renderNotices(r, rs); });
}

// --- the options panel ----------------------------------------------------------------------------------------

/** The reader set or cleared something: `next` is the whole explicit choice. */
function setExplicit(rawi: string, next: Record<string, string>) {
  toggleAt = performance.now();
  endStop();
  why = null;
  leftOut.delete(rawi);
  choices[rawi] = next;
  draw();
}
const cleared = (rawi: string, keys: readonly string[]): Record<string, string> =>
  Object.fromEntries(Object.entries(choices[rawi] ?? {}).filter(([k]) => !keys.includes(k)));

/** What a row is drawn from: the page's key (if the page has it), the wajh read, and the keys it follows. */
function rowState(k: CatKey, pk: PageKey | null, r: Reading): { sel: string; follows: string[] } {
  const own = choices[r.rawi] ?? {};
  let sel = r.settled.choice[k.key] ?? k.wujuh[0].wajh;
  if (pk) sel = r.showing === "choice" ? pk.here[indices(r.pack!, r.pageChoice)[pk.index]] ?? pk.here[0] : pk.here[0];
  if (Object.hasOwn(own, k.key)) return { sel, follows: [] };
  let follows = r.settled.followed[k.key] ?? [];
  // a stop's form that was not chosen is the one the set options allow (src/pack.ts `stopForm`)
  if (k.kind === "waqf" && pk && sel !== pk.here[0]) {
    const stops = catalogues.get(r.rawi)!.constraints.enforced.filter((c) => c.binds.some((b) => b.at_stop));
    follows = Object.keys(own).filter((e) => e !== k.key && stops.some((c) => c.cats.includes(e)));
  }
  return { sel, follows };
}

/** The line under a row for a dimmed wajh: why, its cite, and the switch that clears what is in the way. */
function whyOf(k: CatKey, pk: PageKey | null, rawi: string, w: string): { text: string; cites: string; blockers: string[] | null } | null {
  if (pk && !pk.here.includes(w)) return { text: "Not on this page.", cites: "", blockers: null };
  const own = choices[rawi] ?? {};
  const o = offer(catalogues.get(rawi)!, own, k.key, w);
  if (o.open) return null;
  const text = o.blockers?.length ? `Not read with ${o.blockers.map((e) => setName(rawi, e, own[e])).join(" and ")}.` : "Not read by this rāwī.";
  return { text, cites: citeLine(o.cites), blockers: o.blockers };
}

const cap = (s: string) => s.charAt(0).toLocaleUpperCase() + s.slice(1);

function optRow(k: CatKey, pk: PageKey | null, r: Reading): string {
  const rawi = r.rawi, cat = catalogues.get(rawi)!;
  const own = choices[rawi] ?? {};
  const chosen = own[k.key];
  const here = pk?.here ?? null;
  const { sel, follows } = rowState(k, pk, r);
  const head = [k.kind === "farsh" ? "" : `<span class="kl">${esc(cap(k.label ?? ""))}</span>`];
  if (k.scope === "place" && k.slot) head.push(`<span class="word">${wordSVG(k.word)}<span class="where">${esc(placeOf(k))}</span></span>`);
  if (chosen !== undefined) head.push(`<button class="reset" data-reset="${esc(k.key)}">Reset</button>`);
  const wuj = rowWujuh(k, here);
  const segs = wuj.map((w, i) => {
    const absent = here !== null && !here.includes(w);
    const off = absent || (w !== sel && !open(cat, own, k.key, w));
    const isDef = here ? w === here[0] : i === 0;
    const caption = w === sel && follows.length ? `follows ${follows.map((e) => keyName(keyOf(rawi, e))).join(" and ")}`
      : isDef ? `default${here && here[0] !== k.wujuh[0].wajh ? " on this page" : ""}` : "";
    return `<button role="radio" aria-checked="${w === sel}" data-key="${esc(k.key)}" data-w="${i}"${off ? ` aria-disabled="true"` : ""}>` +
      `${wajhLabel(k, w)}${caption ? `<span class="def">${esc(caption)}</span>` : ""}</button>`;
  }).join("");
  let line = "";
  if (why && why.rawi === rawi && why.key === k.key && why.w < wuj.length) {
    const y = whyOf(k, pk, rawi, wuj[why.w]);
    if (y) line = `<div class="why">${esc(y.text)}${y.cites ? ` <span class="cites">${esc(y.cites)}</span>` : ""}` +
      `${y.blockers?.length ? ` <button class="link" data-switch="${esc(k.key)}" data-to="${why.w}">Switch</button>` : ""}</div>`;
  }
  const notes: string[] = [];
  if (k.kind === "waqf" || pk?.stopOnly) notes.push(`Applies to a sūrah's last word, where the reading stops.`);
  if (pk && pk.slots.length === 0) notes.push(`Changes nothing on this page by itself.`);
  if (!k.switchable) notes.push(`Only some pages offer a choice here.`);
  if (here && chosen !== undefined && !here.includes(chosen)) notes.push(`<span class="warn">Your choice, ${wajhText(k, chosen)}, is not on this page, so the default is read here.</span>`);
  const ex = !pk ? (k.visible_on.length ? `<button class="ex" data-go="${k.visible_on[0]}">Show an example (page ${k.visible_on[0]})</button>`
    : `<div class="note">No page shows a visible change.</div>`) : "";
  return `<div class="opt" id="opt-${esc(k.key)}"><div class="opt-h">${head.join("")}</div>` +
    (k.sublabel ? `<div class="sublabel">${esc(k.sublabel)}</div>` : "") +
    `<div class="seg" role="radiogroup" aria-label="${esc(k.label ? cap(k.label) : k.slot ? `farsh ${placeOf(k)}` : "option")}">${segs}</div>` + line +
    rowShahid(k, rawi) +
    notes.map((n) => `<div class="note">${n}</div>`).join("") + ex + `</div>`;
}

// --- the other options: three folded groups and a filter ---------------------------------------------------------

/** What the reader has open and typed, kept across redraws. */
let allOpen = false;
const openGroups = new Set<string>();
let optFilter = "";
/** A filter with no more matches than this opens its groups by itself. */
const FILTER_OPENS = 40;

/** Does an option match the filter: a sūrah or sūrah:āyah (either numbering), an Arabic word (vowel marks ignored),
 *  else its name. */
function matches(k: CatKey, q: string): boolean {
  if (/^\d+(:\d*)?$/u.test(q)) {
    if (!k.slot) return false;
    const at = ayahOf(k.slot), s = at.split(":")[0];
    return q.includes(":") ? at.startsWith(q) || (k.verse != null && `${s}:${k.verse}`.startsWith(q)) : s === q;
  }
  if (/[\u0600-\u06ff]/u.test(q)) {
    const words = [k.word ?? "", k.label ?? "", k.sublabel ?? "", ...(k.kind === "farsh" ? k.wujuh.map((w) => farshText(w.wajh)) : [])];
    return words.some((w) => foldArabic(w).includes(foldArabic(q)));
  }
  return foldLatin(`${k.label ?? ""} ${k.sublabel ?? ""}`).includes(foldLatin(q));
}

/** The catalogue's options the page does not have. */
function others(r: Reading): CatKey[] {
  const onPage = new Set(r.keys.map((k) => k.cat.key));
  return catalogues.get(r.rawi)!.keys.filter((k) => offered(k) && !onPage.has(k.key));
}
const GROUPS: [id: string, title: string, has: (k: CatKey) => boolean][] = [
  ["rawi", "Rāwī-wide", (k) => k.scope !== "place"],
  ["places", "Places (uṣūl)", (k) => k.scope === "place" && k.kind === "usul"],
  ["farsh", "Farsh", (k) => k.kind === "farsh"],
];
function groupsHtml(r: Reading): string {
  const q = optFilter.trim();
  const found = others(r).filter((k) => !q || matches(k, q));
  if (!found.length) return `<div class="empty">No option matches “${esc(q)}”.</div>`;
  return GROUPS.map(([id, title, has]) => {
    const ks = found.filter(has);
    if (!ks.length) return "";
    const isOpen = openGroups.has(id) || (q !== "" && found.length <= FILTER_OPENS);
    return `<details class="grp" data-g="${id}"${isOpen ? " open" : ""}><summary>${title} (${ks.length})</summary>` +
      `<div class="rows">${isOpen ? ks.map((k) => optRow(k, null, r)).join("") : ""}</div></details>`;
  }).join("");
}

/** The control of the panel that has the focus, as a selector that finds it again after a redraw. */
function panelFocus(): string | null {
  const a = document.activeElement as HTMLElement | null;
  if (!a || !panelBody.contains(a)) return null;
  if (a.id) return `#${a.id}`;
  const q = (v: string) => CSS.escape(v);
  if (a.dataset.key !== undefined) return `[data-key="${q(a.dataset.key)}"][data-w="${a.dataset.w}"]`;
  if (a.dataset.switch !== undefined) return `[data-key="${q(a.dataset.switch)}"][data-w="${a.dataset.to}"]`;
  if (a.dataset.reset !== undefined) return `[data-key="${q(a.dataset.reset)}"][aria-checked="true"]`;
  const g = a.closest<HTMLElement>("details.grp")?.dataset.g;
  if (a.tagName === "SUMMARY") return g ? `details[data-g="${g}"] > summary` : "details.all > summary";
  return a.dataset.resetAll !== undefined ? "[data-reset-all]" : a.dataset.close !== undefined ? "[data-close]" : a.dataset.fold !== undefined ? "[data-fold]" : null;
}

function renderPanel(r: Reading) {
  const rawi = r.rawi;
  const nSet = Object.keys(choices[rawi] ?? {}).length + Object.keys(atStop[rawi] ?? {}).length;
  const head = `<div class="ph"><b>${esc(NAMES[rawi] ?? rawi)}</b><span class="count">${nSet ? `${nSet} option${nSet > 1 ? "s" : ""} set` : "default reading"}</span>` +
    `<button data-reset-all ${nSet ? "" : "disabled"}>Reset all</button><button class="x close" data-close aria-label="Close the options">${CLOSE_ICON}</button>` +
    `<button class="x fold" data-fold aria-label="Hide the options" title="Hide the options"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 6l6 6-6 6M13 6l6 6-6 6"/></svg></button></div>`;
  let body: string;
  const rest = others(r).length;
  const all = `<details class="all"${allOpen || !r.pack ? " open" : ""}><summary>All options (${rest} more)</summary>` +
    `<div class="filter"><input type="search" id="opt-filter" autocomplete="off" spellcheck="false" aria-label="Filter the other options" ` +
    `placeholder="Name, sūrah:āyah, or a word" value="${esc(optFilter)}"></div><div id="opt-groups">${rest ? groupsHtml(r) : ""}</div></details>`;
  if (!r.pack) {
    body = `<div class="psec"><h3>On this page</h3><div class="empty">Options are unavailable here: no reading pack covers this page (the packs end at page ${lastPackPage(rawi)}).</div></div>`;
  } else {
    const rk = r.keys.filter((k) => k.cat.scope !== "place"), pl = r.keys.filter((k) => k.cat.scope === "place");
    body = `<div class="psec"><h3>On this page (${r.keys.length})</h3>` +
      (r.keys.length ? "" : `<div class="empty">No option of ${esc(NAMES[rawi])} on this page.</div>`) +
      (rk.length && pl.length ? `<div class="sub">Rāwī-wide</div>` : "") + rk.map((k) => optRow(k.cat, k, r)).join("") +
      (pl.length ? `<div class="sub">This page's places</div>` : "") + pl.map((k) => optRow(k.cat, k, r)).join("") + `</div>`;
  }
  const focus = panelFocus();
  const caret = (document.getElementById("opt-filter") as HTMLInputElement | null)?.selectionStart ?? null;
  const scroll = panel.scrollTop;
  panelBody.innerHTML = `<div class="ptop">${head}</div>` + body + (rest ? all : "");
  panel.scrollTop = scroll;
  if (focus) {
    const el = panelBody.querySelector<HTMLElement>(focus);
    el?.focus({ preventScroll: true });
    if (el instanceof HTMLInputElement && caret !== null) el.setSelectionRange(caret, caret);
  }
  // the Options button (the bar): how many options this page has
  optBtn.innerHTML = `Options<span class="n">${r.pack ? `${r.keys.length} here` : "none here"}</span>`;
  optBtn.setAttribute("aria-label", `Options: ${r.pack ? `${r.keys.length} on this page` : "none on this page"}${nSet ? `, ${nSet} set` : ""}`);
  if (narrow()) fitBar();   // the Options button's count changes its width
}
function closeWhy() {
  if (!why) return;
  why = null;
  panelBody.querySelector(".why")?.remove();
}
/** The row's key, its page key and the wajh of its button `i`, for the rāwī read. */
function rowOf(key: string, i: number): { k: CatKey; pk: PageKey | null; w: string } {
  const k = keyOf(rawiSel.value, key)!;
  const pk = current[0]?.keys.find((x) => x.cat.key === key) ?? null;
  return { k, pk, w: rowWujuh(k, pk?.here ?? null)[i] };
}
panelBody.addEventListener("click", (e) => {
  const t = e.target as HTMLElement;
  const rawi = rawiSel.value;
  const sum = t.closest("summary");
  if (sum) {   // (before the fold opens or shuts: its rows are drawn when it opens)
    closeWhy();
    const d = sum.parentElement as HTMLDetailsElement, g = d.dataset.g, v = d.dataset.v;
    if (v !== undefined) { if (d.open) openVerses.delete(v); else openVerses.add(v); return; }
    if (!g) { allOpen = !d.open; return; }
    if (d.open) { openGroups.delete(g); return; }
    openGroups.add(g);
    const rows = d.querySelector(".rows")!, r = current[0], q = optFilter.trim();
    const has = GROUPS.find(([id]) => id === g)![2];
    if (!rows.firstChild) rows.innerHTML = others(r).filter((k) => has(k) && (!q || matches(k, q))).map((k) => optRow(k, null, r)).join("");
    return;
  }
  const b = t.closest("button");
  if (!b) { if (!t.closest(".why")) closeWhy(); return; }
  if (b.dataset.key !== undefined) {
    const { k, pk, w } = rowOf(b.dataset.key, +b.dataset.w!);
    if (b.getAttribute("aria-disabled") === "true") {
      // nothing on the page changes: one line under the row says why
      why = { rawi, key: k.key, w: +b.dataset.w! };
      renderPanel(current[0]);
      const line = panelBody.querySelector<HTMLElement>(".why");
      const y = whyOf(k, pk, rawi, w);
      if (y) live.textContent = y.text;
      line?.scrollIntoView({ block: "nearest" });
    } else if (b.getAttribute("aria-checked") === "true") closeWhy();
    else setExplicit(rawi, press(catalogues.get(rawi)!, choices[rawi] ?? {}, k.key, w, pk ? pk.here[0] : k.wujuh[0].wajh));
  } else if (b.dataset.switch !== undefined) {
    const { k, pk, w } = rowOf(b.dataset.switch, +b.dataset.to!);
    const y = whyOf(k, pk, rawi, w);
    if (y?.blockers) setExplicit(rawi, press(catalogues.get(rawi)!, cleared(rawi, y.blockers), k.key, w, pk ? pk.here[0] : k.wujuh[0].wajh));
  } else if (b.dataset.reset !== undefined) {
    setExplicit(rawi, cleared(rawi, [b.dataset.reset]));
  } else if (b.dataset.resetAll !== undefined) {
    delete atStop[rawi];
    setExplicit(rawi, {});
  } else if (b.dataset.close !== undefined) {
    closeWhy();
    setSheet(false);
  } else if (b.dataset.fold !== undefined) {
    foldPanel(true);
    optBtn.focus();
  } else if (b.dataset.go !== undefined) {
    const key = b.closest(".opt")!.id.slice(4);
    jump(+b.dataset.go);
    setTimeout(() => flash(key), 50);
  }
});
panelBody.addEventListener("input", (e) => {
  const f = e.target as HTMLInputElement;
  if (f.id !== "opt-filter") return;
  optFilter = f.value;
  why = null;
  $("opt-groups").innerHTML = groupsHtml(current[0]);
});
// a press anywhere outside the panel shuts the line (the path, not the target: the panel redraws itself on a press)
document.addEventListener("click", (e) => { if (!e.composedPath().includes(panel)) closeWhy(); });

function flash(key: string) {
  const el = document.getElementById(`opt-${key}`);
  if (!el) return;
  if (!narrow() && folded) foldPanel(false);
  setSheet(true);
  // scroll the panel only (scrollIntoView would move the page too)
  panel.scrollTo({ top: el.offsetTop - panel.clientHeight / 3, behavior: "smooth" });
  el.classList.add("flash");
  setTimeout(() => el.classList.remove("flash"), 1600);
}

// --- the word card ----------------------------------------------------------------------------------------------

/** The āyah indexes that have arrived (Go to's own), for the card. */
const ayahNow = new Map<string, AyahIndex>();
/** Where the word is, in the rāwī's own numbering, as one line (src/card.ts). The word's number in an āyah that no end
 *  on the page begins needs the āyah index; the card is drawn again when it comes. */
function placeNote(r: Reading, slot: string): string {
  const num = site.ayat?.[r.rawi];
  let p = wordPlace(r.view, slot);
  if (p.word === null && p.ayah !== null && num) {
    const ix = ayahNow.get(num.file);
    if (ix) p = wordPlace(r.view, slot, ayahPage(ix, p.surah, p.ayah) === r.page);
    else void ayahIndexOf(r.rawi)?.then((got) => { ayahNow.set(num.file, got); if (selected === slot && !card.hidden) openCard(slot); }, () => {});
  }
  return `<div class="where">${esc(placeLine(p, num?.name))}</div>`;
}

/** The rukūʿ that ends after this word, when the rukūʿ marks are shown: the print's three numbers. */
function rukuNote(v: PageView, slot: string): string {
  const m: RukuMark | undefined = rukuBox.checked ? v.ruku?.marks[slot] : undefined;
  if (!m) return "";
  return `<div class="note ruku-note">Rukūʿ ends here (13-line Indo-Pak): <b>${m.in_surah}</b> in the sūrah · <b>${m.ayat}</b> āyāt` +
    (m.in_juz == null ? " · no number in the juzʾ in the print" : ` · <b>${m.in_juz}</b> in the juzʾ`) + `</div>`;
}

let cardAt: { x: number; y: number; rawi: string } | null = null;
function closeCard() { card.hidden = true; syncBack(); if (selected) { selected = null; paint(); } }
function openCard(slot: string) {
  const r = current.find((x) => x.rawi === (cardAt?.rawi ?? rawiSel.value)) ?? current[0];
  const it = wordOf(r.view, slot);
  if (!it) { card.hidden = true; syncBack(); return; }
  needShawahid();
  const shown = new Set<string>();   // the verses this card has: one that gives two of its rulings is written once
  const rules = cardRules(r.view, it);   // what differs from Ḥafṣ first
  // (a word redrawn by the stop is not changed by a choice: the stop says so itself)
  const ch = r.base && changedSlots(r.base, r.view).has(slot) && r.showing === "choice" && !r.stops?.slots.has(slot);
  const onPage = new Set(r.keys.map((k) => k.cat.key));
  const labelled = catalogueLabeller(catalogues.get(r.rawi)!);
  const change = (k: CatKey | undefined) => (k && onPage.has(k.key) ? `<button class="change" data-opt="${esc(k.key)}">Change</button>` : "");
  // (the word's own option at the stop: where it has a choice, the stop's part of the card names the value; where it has
  // none, the rule's line has its pages)
  const own1 = r.stops?.on.get(slot)?.row?.o;
  const ofOwn = (x: { cat: string }) => own1 !== undefined && own1[0].split("@")[0] === x.cat;
  const items = rules.filter((x) => !(ofOwn(x) && own1![1].length > 1)).map((x) => {
    const k = keyOf(r.rawi, `${x.cat}@${x.slot}`) ?? keyOf(r.rawi, x.cat);
    const cites = k ? citesOf(k, x.wajh) : ofOwn(x) ? own1![1][0][1].join(", ") : "";
    const verse = shawahid && (x.cat === FEATURE_CAT ? farshShahid(shawahid, x.slot, r.rawi) : shahidOf(shawahid, x.cat, r.rawi, x.wajh, x.slot));
    // a farsh feature (ishmām, ikhtilās) has no catalogue key: its name from labels.ts FEATURE_LABELS
    const feat = x.cat === FEATURE_CAT && Object.hasOwn(FEATURE_LABELS, x.wajh) ? FEATURE_LABELS[x.wajh] : null;
    // a rule of a stop that he reads one way has no key: its name from the stop data (src/stops.ts `rule_names`)
    const own = !k && r.stops?.slots.has(slot) ? r.stops.bundle?.rule_names?.[x.cat]?.[x.wajh] : undefined;
    let head = k ? `${keyText(k)}: ` : feat ? "farsh: " : "";
    let name = feat ? esc(feat) : own ? (own.en ? esc(own.en) : `<span dir="rtl" lang="ar">${esc(own.ar ?? "")}</span>`)
      : k && (k.kind === "farsh" || k.labels?.[x.wajh]) ? wajhText(k, x.wajh) : "";
    if (!name) {
      // a place past the catalogue's own: the labels of its category (labels.ts); never an id
      const l = labelled(x);
      if (!l) return "";
      head = "";
      name = esc(l.legend);
    }
    const beside = x.with ? `, with the ${x.with === "next" ? "next word" : "word before"}` : "";
    return `<li>${head}<b>${name}</b>${beside}${x.differs ? `<span class="tag">differs from Ḥafṣ</span>` : ""}` +
      `${shahidHtml(verse, cites, shown)}${change(k)}</li>`;
  }).filter(Boolean);
  const fk = keyOf(r.rawi, `farsh:${slot}`);
  if (fk) {
    items.push(`<li>Farsh, ${fk.wujuh.length} wujūh:${fk.wujuh.map((w) => ` ${wordSVG(farshText(w.wajh))}`).join("")}` +
      `${shahidHtml(keyShahid(fk, r.rawi), citesOf(fk), shown)}${change(fk)}</li>`);
  } else if (it.farsh) {
    items.push(`<li>A farsh word of ${esc(NAMES[r.rawi])} here (no choice).${shahidHtml(shawahid && farshShahid(shawahid, slot, r.rawi), "", shown)}</li>`);
  } else {
    // a word the readers differ on and he reads as Ḥafṣ does: its verse, unless a rule above has given it
    const s = shawahid && farshShahid(shawahid, slot, r.rawi);
    if (s && !s.verses.every((n) => shown.has(`${s.poem} ${n}`))) items.push(`<li>The readers differ on this word.${shahidHtml(s, "", shown)}</li>`);
  }
  const was = cardFocus && !card.hidden && card.dataset.slot === slot ? card.querySelector(cardFocus)?.getBoundingClientRect().top : undefined;
  card.dataset.slot = slot;
  card.innerHTML = `<div class="grab" aria-hidden="true"></div>` +
    `<div class="ch">${wordSVG(drawnText(it), "qw", ownHamzah(r.stops?.joined.get(slot)))}` +
    (it.hafs && it.hafs !== it.text ? `<span class="hafs">Ḥafṣ ${wordSVG(it.hafs)}</span>` : "") +
    (DEV ? `<span class="slot">${esc(slot)}</span>` : "") + `<button class="x" aria-label="Close the word card">${CLOSE_ICON}</button></div>` +
    stopControl(r, slot, placeNote(r, slot)) + rukuNote(r.view, slot) +
    (it.text == null ? `<div class="note">No written text for this rāwī here; Ḥafṣ's is drawn in grey.</div>` : "") +
    (ch ? `<div class="note"><span class="tag">changed by your choices</span></div>` : "") +
    (items.length ? `<ul>${items.join("")}</ul>` : own1 ? "" : `<div class="note">No rule on this word${r.stops?.slots.has(slot) ? "" : " in the joined reading"}.</div>`) +
    stopSection(r, slot, shown);
  card.hidden = false;
  syncBack();
  // narrow screens: the card is a strip at the top or bottom of the screen, on the side away from the word
  card.classList.toggle("top", !!cardAt && cardAt.y > innerHeight / 2);
  if (cardAt && matchMedia("(min-width: 961px)").matches) {
    const w = card.offsetWidth, h = card.offsetHeight;
    // below the word, or above it when there is no room below; when neither, beside it (a tall card, such as one with
    // the stop forms, never covers the word it is about)
    const below = cardAt.y + 24, above = cardAt.y - 40 - h;
    const fitsBelow = below + h + 12 <= innerHeight, fitsAbove = above >= 12;
    if (fitsBelow || fitsAbove) {
      card.style.left = `${Math.min(innerWidth - w - 12, Math.max(12, cardAt.x + 12))}px`;
      card.style.top = `${fitsBelow ? below : above}px`;
    } else {
      const right = cardAt.x + 60, left = cardAt.x - 60 - w;
      card.style.left = `${right + w + 12 <= innerWidth ? right : Math.max(12, left)}px`;
      card.style.top = `${Math.min(innerHeight - h - 12, Math.max(12, cardAt.y - h / 2))}px`;
    }
  }
  card.querySelector("button")!.addEventListener("click", closeCard);
  card.querySelectorAll<HTMLElement>("[data-opt]").forEach((a) => a.addEventListener("click", () => flash(a.dataset.opt!)));
  card.querySelector<HTMLElement>("[data-stop]")?.addEventListener("click", () => void stopHere(r, slot));
  card.querySelector<HTMLElement>("[data-readon]")?.addEventListener("click", () => readOn(r, slot));
  for (const [kind, by] of [["form", setStopForm], ["start", setStopStart], ["value", setStopValue]] as const) {
    const set = (i: number) => { const on = askedFor(r, slot); if (on) by(on, i); };
    card.querySelectorAll<HTMLElement>(`[data-${kind}]`).forEach((b) => b.addEventListener("click", () => set(+b.dataset[kind]!)));
    const forms = [...card.querySelectorAll<HTMLElement>(`[data-${kind}]:not([disabled])`)];
    forms.forEach((b, i) => b.addEventListener("keydown", (e) => {
      // a radio group: the arrows move and choose (the card's own keys: they never turn the page)
      const d = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
      if (!d) return;
      e.preventDefault();
      const to = forms[(i + d + forms.length) % forms.length];
      cardFocus = `[data-${kind}="${to.dataset[kind]}"]`;
      set(+to.dataset[kind]!);
    }));
  }
  if (cardFocus) {
    // (a stop just made: on the way it is drawn in, from the head of its part of the card; with no ways, on Read on)
    const opens = cardFocus === JUST_STOPPED, to = card.querySelector<HTMLElement>(cardFocus) ?? (opens ? card.querySelector<HTMLElement>("[data-readon]") : null);
    to?.focus({ preventScroll: true });
    if (opens) card.querySelector(".stoph")?.scrollIntoView({ block: "start" });
    // (Read on: the card is the word's again, from its top, where Stop here is)
    else if (cardFocus === "[data-stop]") card.scrollTop = 0;
    // a way just chosen stays under the finger, though the verse of the one before it has closed, and its own verse is in sight
    if (to && was !== undefined) card.scrollTop += to.getBoundingClientRect().top - was;
    (to?.closest(".way") ?? to)?.scrollIntoView({ block: "nearest" });
    cardFocus = null;
  }
}

// --- a stop on the word (the card's "Stop here"; src/stops.ts, engine/src/stops.rs) -------------------------------------

/** The line that says where the word is, with "Stop here" beside it while there is no stop on the word: over its rulings, whose verses
 *  can be longer than a phone's card. What a press came to, if not a stop, is said under it. */
function stopControl(r: Reading, slot: string, place: string): string {
  if (!r.pack || r.stops?.on.has(slot)) return place;
  // a rāwī or page the stop data does not have: no control (until the index is in, the control is offered)
  const covered = stopData.covers(r.rawi, r.page);
  if (covered === null) void stopData.index().then(() => { if (selected === slot && !card.hidden) openCard(slot); }, () => {});
  if (covered === false) return place;
  const n = stopNote && stopNote.rawi === r.rawi && stopNote.page === r.page && stopNote.slot === slot ? stopNote : null;
  const busy = n?.kind === "loading";
  return `<div class="placed">${place}<button class="stopbtn" data-stop${busy ? " disabled aria-busy=\"true\"" : ""}>${busy ? "Loading the stop…" : "Stop here"}</button></div>` +
    (r.stops?.asked ? `<div class="note">You are stopped on another word; this moves the stop here.</div>` : "") +
    (n && !busy ? `<div class="note warn" role="status">${stopNoteText(n, r)}</div>` : "");
}

/** The card's part about a stop on its word: the stop drawn, with its forms and the way back. */
function stopSection(r: Reading, slot: string, shown: Set<string>): string {
  if (!r.pack) return `<div class="stopbox"><div class="note">A stop can be drawn only on a page with a reading pack.</div></div>`;
  const on = r.stops?.on.get(slot), b = r.stops?.bundle;
  if (!on || !b) return "";
  const back = `<button class="readon" data-readon>Read on</button><div class="note">` +
    (settingStops(r).has(slot) ? "Read on joins it to the next word until you turn the page. All the stops: View, Stops." : "Read on joins it to the next word.") + `</div>`;
  const head = `<div class="stoph" role="status">Stopped here</div>`;
  if (!on.row) return `<div class="stopbox on">${head}<div class="note">Written the same at a stop, and the next word starts the same way.</div>${back}</div>`;
  const row = on.row;
  const its = stopItems(row, on.form, on.start, on.value) ?? {};
  const text = (s: string) => Object.hasOwn(b.items[its[s]] ?? {}, "text");
  const lines: string[] = [];
  const verse = (rule: string, wajh = "", at = slot) => shawahid && shahidOf(shawahid, rule, r.rawi, wajh, at);
  // the word: its stop form where its letters change; else how its end is read (engine/src/stops.rs `End`, with pages)
  const end = row.e ? b.ends?.[row.e] : undefined;
  if (text(slot)) lines.push("Drawn in its stop form.");
  else if (end) lines.push(esc(end.en) + shahidHtml(verse(`ends:${row.e}`), end.cites.join(", "), shown));
  else lines.push("Written the same at a stop.");
  if (its[slot] !== undefined && !text(slot)) {
    const own = b.items[its[slot]] as { rules?: unknown[] | null } | undefined;
    if (own && Object.hasOwn(own, "rules") && !own.rules?.length) lines.push("No rule is left on it at the stop.");
    else if (!((row.o?.[1].length ?? 0) > 1 && own?.rules?.length === 1)) lines.push("Its rules at the stop are listed above.");
  }
  const next = Object.keys(its).filter((s) => s !== slot);
  if (next.length) lines.push(next.some(text) ? "The next word is drawn as a fresh start." : "The next word is read as a fresh start; its letters do not change.");
  // where the reader starts again, if not at the next word (engine/src/stops.rs, `r`)
  const again = row.r?.[on.form];
  if (again) lines.push(`Start again from ${again[1] ? `<span class="ar" dir="rtl" lang="ar">${esc(again[1])}</span>, inside this word` : again[0] === slot ? "this word" : "the word before"}, not from the next word. <span class="cites">${esc(again[2].join(", "))}</span>`);
  // the ways, a line for each ruling (src/stopgroups.ts); under the one chosen its verse, or its pages where no verse gives it
  type Way = ReturnType<typeof stopForms>[number] & { verse: Shahid | null };
  const rules = formRules(row.f.map(([label]) => label));
  const forms: Way[] = stopForms(b, row).map((f) => ({ ...f, verse: f.label ? together(rules[f.i].map((x) => verse(x))) : null }));
  const named = (n: Name) => (n.ar ? `<span class="ar" dir="rtl" lang="ar">${esc(n.ar)}</span> ` : "") + `<span class="en">${esc(n.en)}</span>`;
  const choose = (kind: "form" | "start" | "value", label: string, ways: readonly Way[], now: number, sections: StopSection[]) => {
    const chosen = ways.find((f) => f.i === now);
    const button = ({ form: f, how }: GroupWay, text: string, alone: boolean) =>
      `<button role="radio" aria-checked="${f.i === now}" data-${kind}="${f.i}" tabindex="${f.i === now ? 0 : -1}"${f.refused ? " disabled" : ""}` +
      `${alone ? "" : ` aria-label="${esc(f.labels?.en ?? how)}${f.isDefault ? ", default" : ""}"`}>${text}` +
      `${f.isDefault ? `<span class="def">default</span>` : ""}${f.refused ? `<span class="def">not with the default options</span>` : ""}</button>`;
    const group = (g: StopGroup) => {
      const alone = g.ways.length === 1, on = g.ways.some((w) => w.form.i === now);
      return `<div class="way${alone ? " alone" : ""}${on ? " on" : ""}">` +
        (alone ? button(g.ways[0], named(g.name) + (g.ways[0].how ? ` <span class="en">(${esc(g.ways[0].how)})</span>` : ""), true)
          : `<div class="ruling">${named(g.name)}</div><div class="hows">${g.ways.map((w) => button(w, `<span>${esc(w.how)}</span>`, false)).join("")}</div>`) +
        `${on && chosen ? shahidHtml(chosen.verse, chosen.cites.join(", "), shown) : ""}</div>`;
    };
    return `<div class="forms" role="radiogroup" aria-label="${esc(label)}">` +
      sections.map((x) => (x.head ? `<div class="with">${named(x.head)}, with:</div><div class="under">${x.groups.map(group).join("")}</div>` : x.groups.map(group).join(""))).join("") + `</div>`;
  };
  const one = (f: Way) => `${f.labels?.en ? esc(f.labels.en) : esc(f.label!)}${shahidHtml(f.verse, f.cites.join(", "), shown)}`;
  let chooser = "";
  if (forms.length > 1) {
    chooser = `<div class="note">${forms.length} ways to stop on it for ${esc(NAMES[r.rawi] ?? r.rawi)}; only the one chosen is drawn:</div>` +
      choose("form", "Stop forms", forms, on.form, stopGroups(forms));
  } else if (forms[0].label) {
    chooser = `<div class="note">${one(forms[0])}</div>`;
  }
  // the word's own option at a stop: a choice between its values, kept for his other stops where it is not of this place
  const values: Way[] = stopValues(b, row).map((v) => ({ ...v, verse: verse(`stopopt:${row.o![0].split("@")[0]}`, v.label ?? "") }));
  if (values.length > 1) {
    chooser += `<div class="note">${values.length} ways to read it at a stop${row.o![0].includes("@") ? "" : "; your choice is kept for the other stops"}:</div>` +
      choose("value", "Ways to read it at a stop", values, on.value, eachAlone(values));
  }
  // the ways to start on the next word: one that an option of the reader's changes is not drawn, as the stop itself is not
  const starts: Way[] = stopStarts(b, row).map((f) => ({ ...f, verse: verse(`start:${f.label}`, "", Object.keys(row.n![f.i][2]).find((x) => x !== slot)), refused: stopBlockers(r.pack!, r.pageChoice, b, row, f.i).length > 0 }));
  if (starts.length > 1) {
    chooser += `<div class="note">${starts.length} ways to start on the next word:</div>` + choose("start", "Ways to start on the next word", starts, on.start, eachAlone(starts));
  } else if (starts.length) chooser += `<div class="note">The next word starts ${one(starts[0])}</div>`;
  return `<div class="stopbox on">${head}${lines.map((l) => `<div class="note">${l}</div>`).join("")}${chooser}${waysSection(r, b, slot, row, on.form, shown)}${back}</div>`;
}

/** The ways the stop's last letter is read (sukūn, ishmām, rawm, with the lengths before it): said, never drawn. */
function waysSection(r: Reading, b: StopBundle, slot: string, row: StopRow, form: number, shown: Set<string>): string {
  const w = stopWays(b, row, form);
  if (!w) return "";
  // (a way or a length the data does not name is left out, never shown by its id)
  const name = (l: { ar?: string; en?: string } | null) => esc(l?.en ?? "");
  const item = (x: (typeof w.ways)[number]) => {
    const lengths = x.lengths.map((l) => name(l.labels)).filter(Boolean).join("; ");
    return `<li>${x.labels?.ar ? `<span class="ar" dir="rtl" lang="ar">${esc(x.labels.ar)}</span> ` : ""}${name(x.labels)}` +
      `${lengths ? `: ${lengths}` : ""}${x.second ? " (some allow it)" : ""}</li>`;
  };
  return `<div class="note ways">How its end is read (not drawn on the page):<ul>${w.ways.map(item).join("")}</ul>` +
    `${w.why ? `${esc(w.why)} ` : ""}${shahidHtml(shawahid && shahidOf(shawahid, `ways:${b.ways![row.w![form]!][2] ?? "plain"}`, r.rawi, "", slot), w.cites.join(", "), shown)}</div>`;
}

/** The names of the reader's options that change a stop. A key that only follows another is changed by that one. */
function changing(r: Reading, keys: readonly string[]): string[] {
  const set = new Set(keys.flatMap((k) => (Object.hasOwn(choices[r.rawi] ?? {}, k) ? [k] : r.settled.followed[k] ?? [k])));
  return [...set].map((k) => keyText(catalogues.get(r.rawi)?.keys.find((x) => x.key === k)));
}
function stopNoteText(n: StopNote, r: Reading): string {
  const who = esc(NAMES[r.rawi] ?? r.rawi);
  switch (n.kind) {
    case "failed": return "The stop forms could not be loaded. Check the connection and press Stop here again. The page is unchanged.";
    case "unbuilt": return `Stop forms for ${who} on this page are not available yet. The page is unchanged.`;
    case "stale": return "The stop forms on the site were made for another version of this page, so they are not drawn. The page is unchanged.";
    case "refused": return "This page is shown in the default reading, so no stop is drawn.";
    case "blocked": {
      const names = changing(r, n.keys ?? []);
      return `The stop is drawn for the default options only, and ${names.length > 1 ? "these options of yours change" : "this option of yours changes"} it: ${names.join(", ")}. Reset ${names.length > 1 ? "them" : "it"} to see the stop.`;
    }
    default: return "";
  }
}

/** "Stop here": the stop data of the rāwī's page fetched (once), the stop drawn; or the card says why not, the page as it was. */
async function stopHere(r: Reading, slot: string) {
  if (!r.pack) return;
  const at = { rawi: r.rawi, page: r.page, slot };
  stopNote = { ...at, kind: "loading" };
  cardFocus = "[data-stop]";
  openCard(slot);
  const still = () => selected === slot && current.some((x) => x.rawi === at.rawi && x.page === at.page);
  let note: StopNote | null = null;
  try {
    if (r.showing !== "choice") note = { ...at, kind: "refused" };
    else {
      const got = await stopData.lookup(r.pack, slot);
      if (got.kind !== "ok") note = { ...at, kind: got.kind };
      else {
        const block = got.row ? stopBlockers(r.pack, r.pageChoice, got.bundle, got.row) : [];
        if (block.length) note = { ...at, kind: "blocked", keys: block };
        else if (still()) {
          stop = { ...at, ...stopOf(r.rawi, slot, got.row), bundle: got.bundle };
          if (readOver) readOver = { ...readOver, slots: new Set([...readOver.slots].filter((s) => s !== slot)) };
          stopNote = null;
          cardFocus = JUST_STOPPED;
          live.textContent = "Stopped on this word. Read on returns to the joined reading.";
          draw();
          return;
        }
      }
    }
  } catch (e) {
    console.error(e);
    note = { ...at, kind: "failed" };
  }
  stopNote = note;
  if (still()) { cardFocus = "[data-stop]"; openCard(slot); }
}

/** The stop drawn on a word as one the reader asked for: a choice on the card of one of the setting's makes it his. */
function askedFor(r: Reading, slot: string): Stop | null {
  const on = r.stops?.on.get(slot), bundle = r.stops?.bundle;
  return on && bundle ? { ...on, rawi: r.rawi, page: r.page, bundle } : null;
}
function setStopForm(on: Stop, i: number) {
  if (!on.row?.f[i]?.[2]) return;
  stop = { ...on, form: i };
  cardFocus ??= `[data-form="${i}"]`;
  draw();
}

function setStopStart(on: Stop, i: number) {
  if (!on.row?.n?.[i]) return;
  stop = { ...on, start: i };
  cardFocus ??= `[data-start="${i}"]`;
  draw();
}

function setStopValue(on: Stop, i: number) {
  const o = on.row?.o, v = o?.[1][i];
  if (!o || !v) return;
  const { [o[0]]: _, ...rest } = atStop[on.rawi] ?? {};
  atStop[on.rawi] = i ? { ...rest, [o[0]]: v[0] } : rest;
  stop = { ...on, value: i };
  cardFocus ??= `[data-value="${i}"]`;
  draw();
}

/** The words of a reading the setting puts a stop on, whatever has been read over. */
const settingStops = (r: Reading): ReadonlySet<string> =>
  new Set(stopWords(pauses ? withPauseSigns(r.view, pauses) : r.view, stopSet(settings)));

function readOn(r: Reading, slot: string) {
  const { rawi, page } = r;
  const over = readOver && readOver.rawi === rawi && readOver.page === page ? readOver.slots : [];
  if (stop?.slot === slot) stop = null;
  stopNote = null;
  if (settingStops(r).has(slot)) readOver = { rawi, page, slots: new Set([...over, slot]) };
  cardFocus = "[data-stop]";
  live.textContent = "Reading on.";
  draw();
}

/** A page turn, another rāwī, an option: the stop ends (the next draw shows the page as the setting has it). */
function endStop() {
  stop = null;
  readOver = null;
  stopNote = null;
}

// --- the layout, the script and the pause signs (View; src/edition.ts) ------------------------------------------------

const layoutButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-layout]")];
const scriptButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-script]")];
const pauseButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-pauses]")];
const stopButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-stops]")];
const STOPS_SAID: Record<StopChoice, string> = {
  joined: "Every word as it is read into the next",
  ends: "The last word of each āyah as it is read when you stop on it, and the next as a fresh start",
  signs: "At each āyah's end and each pause sign that allows a stop: the word as it is read when you stop on it, and the next as a fresh start",
};
/** The switch of the light signs (src/stopset.ts), under All stops: it names those of the set of signs shown. */
const lightBox = $<HTMLInputElement>("stops-light");
const ar = (s: string) => `<span class="ar" dir="rtl" lang="ar">${s}</span>`;
const LIGHT_SAID = {
  madinah: `Stop at ${ar("صلى")} too<small>A stop is allowed there, but joining is better</small>`,
  indopak: `Stop at ${ar("ز")}, ${ar("ق")} and ${ar("صلى")} too<small>Joining is better at ${ar("ز")} and ${ar("صلى")}; at ${ar("ق")} some said to stop</small>`,
};
/** A choice that could not be had this visit: dimmed, and pressing it tries again. */
const dim = (b: HTMLButtonElement | undefined, on: boolean) => { if (on) b?.setAttribute("aria-disabled", "true"); else b?.removeAttribute("aria-disabled"); };
function showEdition() {
  $("layout-row").hidden = layouts.length < 2;
  for (const b of layoutButtons) {
    b.hidden = !layouts.some((l) => l.id === b.dataset.layout);
    b.setAttribute("aria-pressed", String(b.dataset.layout === layout.id));
  }
  for (const b of scriptButtons) b.setAttribute("aria-pressed", String(b.dataset.script === script));
  for (const b of pauseButtons) b.setAttribute("aria-pressed", String(b.dataset.pauses === (pauses ? "indopak" : "madinah")));
  for (const b of stopButtons) b.setAttribute("aria-pressed", String(b.dataset.stops === settings.stops));
  $("stops-sub").textContent = STOPS_SAID[settings.stops];
  $("stops-light-row").hidden = settings.stops !== "signs";
  $("stops-light-text").innerHTML = LIGHT_SAID[pauses ? "indopak" : "madinah"];
  lightBox.checked = settings.light;
}
/** The one line about a choice that could not be had: under the three rows while the View sheet is open, else at the top
 *  of the page; null clears it. */
function sayEdition(text: string | null) {
  const msg = $("edition-msg");
  msg.textContent = text ?? "";
  msg.hidden = text === null;
  $("editionnote-text").textContent = text ?? "";
  editionNote.hidden = text === null || openSheetName === "view";
  syncNote();
}
$("editionnote-x").addEventListener("click", () => sayEdition(null));

/** A sheet's history entry (a phone) popped, so that the next load starts on the reading's own. */
async function leaveSheet() {
  const on = (history.state as { al?: string } | null)?.al === "sheet";
  const popped = on ? new Promise((ok) => addEventListener("popstate", ok, { once: true })) : null;
  openSheet(null);
  await popped;
}
/** Another layout: the document is loaded again on it, at the word the page shown begins with. */
async function changeLayout(id: string) {
  const to = layouts.find((l) => l.id === id);
  if (!to || to.id === layout.id || leaving) return;
  const button = layoutButtons.find((b) => b.dataset.layout === id);
  dim(button, false);
  sayEdition(null);
  try { if (to.base) await loadLayout(to); else await siteJson(""); }
  catch (e) {
    console.error(e);
    dim(button, true);
    sayEdition(layoutNotice(id, layout));
    return;
  }
  turner.cancel();
  const rawi = rawiSel.value, page = +pageIn.value;
  const shownNow = current[0]?.rawi === rawi && current[0].page === page ? current[0] : await read(rawi, page).catch(() => null);
  const word = shownNow ? wordSlots(shownNow.view)[0] ?? null : null;
  storePlace(page);
  leaving = true;
  settings.layout = id;
  keepSettings();
  await leaveSheet();
  const q = new URLSearchParams(location.search);
  q.delete("page");
  history.replaceState(null, "", `${location.pathname}${q.size ? `?${q}` : ""}${carryHash(stateHash, word, id)}`);
  location.reload();
}

/** The script last asked for: a font still on its way for another one is not put in. */
let wanted: Script = script;
/** Another script, without a reload: the page stays as it is until its font is in; without the font it stays. */
async function setScript(id: Script) {
  wanted = id;
  const button = scriptButtons.find((b) => b.dataset.script === id);
  dim(button, false);
  sayEdition(null);
  let next = madina;
  if (id === "indopak") {
    try { next = await loadIndopak(); }
    catch (e) {
      console.error(e);
      if (wanted === id) { wanted = script; dim(button, true); sayEdition(SCRIPT_NOTICE); }
      return;
    }
  }
  if (wanted !== id) return;
  settings.script = id;
  keepSettings();
  if (id === script) return;
  turner.cancel();
  script = id;
  shaper = next;
  await drawAnew();
}
/** The page again in the script and with the signs now chosen: the pages drawn ahead are of the ones before. */
async function drawAnew() {
  for (const k of spreads.keys()) spreads.delete(k);
  pending.clear();
  drawnAs = "";
  showEdition();
  await draw();
}

/** The pause signs last asked for, as `wanted` for the script. */
let wantedPauses: PauseSet = pauses ? "indopak" : "madinah";
/** The other pause signs, without a reload; where their table does not load, the signs shown stay. */
async function setPauses(id: PauseSet) {
  wantedPauses = id;
  const button = pauseButtons.find((b) => b.dataset.pauses === id);
  dim(button, false);
  sayEdition(null);
  let next: PauseTable | null = null;
  if (id === "indopak") {
    try { next = await loadPauses(); }
    catch (e) {
      console.error(e);
      if (wantedPauses === id) { wantedPauses = pauses ? "indopak" : "madinah"; dim(button, true); sayEdition(PAUSES_NOTICE); }
      return;
    }
  }
  if (wantedPauses !== id) return;
  settings.pauses = id;
  keepSettings();
  if (next === pauses) return;
  turner.cancel();
  pauses = next;
  await drawAnew();
}
/** The stops drawn unasked. Where their data does not load the page says so (renderNotices). */
async function setStops(to: { stops?: StopChoice; light?: boolean }) {
  const was = stopSet(settings);
  Object.assign(settings, to);
  if (stopSet(settings) === was) return;
  keepSettings();
  turner.cancel();
  endStop();
  await drawAnew();
}
for (const b of stopButtons) b.addEventListener("click", () => void setStops({ stops: b.dataset.stops as StopChoice }));
lightBox.addEventListener("change", () => void setStops({ light: lightBox.checked }));
for (const b of layoutButtons) b.addEventListener("click", () => void changeLayout(b.dataset.layout!));
for (const b of scriptButtons) b.addEventListener("click", () => void setScript(b.dataset.script as Script));
for (const b of pauseButtons) b.addEventListener("click", () => void setPauses(b.dataset.pauses as PauseSet));

// the page numbers are the layout's
pageIn.min = gPage.min = gRange.min = String(layout.first);
gPage.max = gRange.max = String(layout.last);
$("goto-range-min").textContent = String(layout.first);
showEdition();
if (opened.missing) sayEdition(layoutNotice(opened.missing, layout));
else if (settings.script === "indopak" && !ip) { dim(scriptButtons.find((b) => b.dataset.script === "indopak"), true); sayEdition(SCRIPT_NOTICE); }
else if (settings.pauses === "indopak" && !pauses) { dim(pauseButtons.find((b) => b.dataset.pauses === "indopak"), true); sayEdition(PAUSES_NOTICE); }

await draw();
