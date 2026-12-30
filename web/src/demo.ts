/** The options preview: pick a rāwī and a page (or a sūrah), see it drawn, and switch every option the uṣūl or the
 *  farsh offer for that rāwī. Pages come from the published readings (data/v{DATA_SCHEMA}/index.json, the files the apps
 *  read too: docs/packs.md; src/readings.ts puts a page together, src/pack.ts resolves any choice by lookup). The page layout and the script are settings (src/edition.ts). State lives in the URL
 *  hash. The page knows no qirāʾāt rule: keys, wujūh, labels, cites and constraints are the published catalogue's and the
 *  packs'. */
import { INDOPAK, MADINA, Shaper, SIGN_GLYPH } from "./shape.ts";
import { indopakView, ownHamzah, respell, respellPhrase, unreadOwn } from "./indopak.ts";
import { signsShown, usesPrint, type PauseTable, type PrintSigns } from "./pausesigns.ts";
import { withSajdahs, wordWithSajdah, type SajdahCount } from "./sajdahs.ts";
import { carryHash, compareSlots, EDITION_STORE, findPage, leadsAway, linkLayout, linkSlot, offeredLayouts, onLayout, openLayout, placeIn, readSettings, startLink, textWidth, withLayout, wordSlots, type DivisionSet, type Layout, type PauseSet, type SavedPlace, type Flow, type Script } from "./edition.ts";
import { layoutNotice, pausesNotice, printSignsNotice, scriptNotice } from "./notices.ts";
import { drawnItem, drawnText, thanksSign, verseOf, fitNatural, layoutPage, type RukuMark, hitTest, pieces, quarterColumnFor, RUKU_BESIDE, RUKU_COL, tulShape, sliceGeometry, widestLine, type DrawList, type Geometry, type Item, type LayoutOptions, type PageView } from "./layout.ts";
import { fitDigitalKhatt, fitMadina, LINE_PITCH } from "./justify.ts";
import { LINE_CLEAR, layoutSpaced, lineNeeds, MARGIN_PX, PAGE_PX, pagePitch, readerGeometry } from "./setting.ts";
import { prefetchAround } from "./prefetch.ts";
import { defaultWidth, PHONE } from "./screen.ts";
import { toCanvas, toSVG } from "./paint.ts";
import { SLICE_STYLE } from "./style.ts";
import { FEATURE_CAT, FEATURE_LABELS, maddLength } from "./labels.ts";
import { farshKeySaid, farshSaid, featureName, saidLabeller } from "./labels_said.ts";
import { publicLabel } from "./publish.ts";
import { changedSlots, defaultView, farshFeature, farshText, indices, pageChoice, resolve, Refused, type Choice, type Pack, type Refusal } from "./pack.ts";
import { openSource, waysSource } from "./source.ts";
import { dataPath, Readings } from "./readings.ts";
import { offlineFiles } from "./offline.ts";
import { makeDevice } from "./device.ts";
import { creditsHtml } from "./credits.ts";
import { sendText } from "./send.ts";
import { during, fetchBytes, fetchJson, firstThatLoads, LoadError } from "./load.ts";
import { versionLine } from "./version.ts";
import { ayahPage, carriedWord, foldArabic, foldLatin, hafsOf, matchSurahs, noSuchAyah, ownOf, placeAsked, splitQuery, surahPlaces, type AyahIndex, type HafsAyat } from "./nav.ts";
import { ayahAt, ayatOf, runsOf, wordsOfAyah, type PageAyah } from "./ayat.ts";
import { BOOKMARK_STORE, listed, readBookmarks, sameMark, toggled, type Bookmark } from "./bookmarks.ts";
import { knownChoices, lentChoices, NAME_MAX, readSets, sameChosen, SET_STORE, shownBoxes, suggestedName, withoutSet, withSet, type Chosen } from "./sets.ts";
import { ayahLink, placeLink, marksAyah, reportBody, reportUrl, shareText, type Report } from "./share.ts";
import { quarter, quarterAr, quarterOn, type Quarters } from "./hizb.ts";
import { juzStartPages, marginWords, partHead, partList, partOn, withoutHizb, type JuzQuarters } from "./juzquarters.ts";
import { search, searchable, snippet, type SearchText } from "./search.ts";
import { stopMarks, waysOf, wordsToMark } from "./stopmarks.ts";
import { asWritten, clampSize, columnOf, DEFAULT_FREE, eased, endsOpen, firstSlot, freeGeometry, joinViews, largeText, lineOf, numbered, ownAyat, pageEm, pageLines, rowsOf, sameLines, screenBefore, screenFrom, SIZE, SPACING, usualSize, WIDTH, type FreeText, type Lines, type Part, type Place } from "./free.ts";
import { makeScroller, READ_AT, type Made } from "./scroller.ts";
import { arDigits, differSaid, isArabic, iso, keepLang, named, num, said, saidCites, saidFull, saidQari, startLang, t, term, type Lang } from "./i18n.ts";
import { announcement, esc, SURAH_WORD, textLayer, textLayerHtml, wordMove } from "./a11y.ts";
import { requestedRawi, unknownRawiNotice } from "./link.ts";
import { LIGHT_LAM_SLOT, lightLamAt } from "./madd.ts";
import { KEY_SIGNS, KEY_SQUARES, lengthNames, maddBarSlots, maddShown, squareSlots, type MaddShown } from "./madd_reader.ts";
import { chosenValue, composed, stopBlockers, stopForms, stopItems, stopStarts, stopValues, stopWays, waysAt, type AtStop, type StopBundle, type StopOn, type StopRow } from "./stops.ts";
import { stopSet, stopsOf, stopWords, type StopChoice } from "./stopset.ts";
import { BESIDE, type RawiEntry, rawiOf, readingFor } from "./ruwat.ts";
import { apartLine, besideEntry, keptAs, makeBeside, ownEntry, readSoHtml, stillParked, tariqHtml, verseReader } from "./beside.ts";
import { standing } from "./ways.ts";
import { eachAlone, stopGroups, type GroupWay, type Name, type StopGroup, type StopSection } from "./stopgroups.ts";
import { SHAWAHID_SCHEMA, baytsOf, farshShahid, formRules, shahidLine, shahidOf, together, type Shahid, type Shawahid } from "./shawahid.ts";
import { ayahOf, citeLine, decodeHash, encodeHash, linkWujuh, offered, pageKeys, placeOf, readingChoice, rowWujuh, wholeChoice, type Catalogue, type CatKey, type PageKey } from "./options.ts";
import { admit, offer, open, press, settle, type Settled } from "./settle.ts";
import { pageAt, speed, type Turn } from "./turn.ts";
import { makeTurner } from "./turner.ts";
import { drawingKey, Recent } from "./prepared.ts";
import { backStack } from "./backstack.ts";
import { monoSample, monoStyle } from "./mono.ts";
import { dressBars, PAGE_MARKS, readColour, THEME_COLOR, themeOf, type PageColour, type Theme } from "./theme.ts";
import { nightStyle } from "./night.ts";
import { cardRules, placeLine, wordPlace } from "./card.ts";
import { browserWake, wakeKeeper } from "./wake.ts";
import { dragToClose } from "./sheetdrag.ts";
import * as mg from "./margin.ts";
import { choose, firstOpening, move, says, startTour, TOUR_FIRST, TOUR_KEYS, TOUR_RAWI, TOUR_RULE, TOUR_WORD, type Move, type Says, type Tour, type TourKey } from "./tour.ts";
import { answerStep, choiceStep, doneStep, readerStep, saysText, twoStep, wordStep } from "./tour_view.ts";
import { glyph, IMAMS, seal } from "./letters.ts";
import { wireToolbars } from "./roving.ts";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const rawiSel = $<HTMLSelectElement>("rawi"), pageIn = $<HTMLInputElement>("page");
const prev = $<HTMLButtonElement>("prev"), next = $<HTMLButtonElement>("next"), pageInfo = $("pageinfo");
const marks = $<HTMLInputElement>("marks"), painter = $<HTMLSelectElement>("painter");
const rukuBox = $<HTMLInputElement>("ruku");
const fitSel = $<HTMLSelectElement>("fit"), hlBox = $<HTMLInputElement>("highlight"), copyBtn = $<HTMLButtonElement>("copy");
const stats = $("stats"), main = $("pages"), notices = $("notices"), panel = $("panel"), panelBody = $("panel-body");
const card = $("card"), errorBox = $("error");
const optBtn = $<HTMLButtonElement>("options-open"), gotoBtn = $<HTMLButtonElement>("goto-open"), rawiBtn = $<HTMLButtonElement>("rawi-open");
const tourEl = $("tour"), keyEl = $("key"), gotoEl = $("goto"), marginEl = $("margin"), drawer = $("drawer"), reader = main.parentElement!;
const linkNote = $("linknote"), editionNote = $("editionnote"), live = $("live");
/** A note come up over the foot line (and the Settings tab's own copy of it) is said here, once: the notes themselves are
 *  shown and hidden, which a screen reader does not reliably hear. */
const noteLive = $("note-live");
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
// the interface's language (Settings, "Language"): set, and the markup put in it, before anything is drawn (src/i18n.ts)
startLang(document);
wireToolbars(document);
const icon = (d: string) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`;
const CLOSE_ICON = icon("M6 6l12 12M18 6L6 18");
const STOP_ICON = icon("M6 9l6 6 6-6"), MARK_ICON = icon("M7 4h10v16l-5-4-5 4z"), SHARE_ICON = icon("M12 15V4M8 8l4-4 4 4M5 13v6h14v-6"),
  FLAG_ICON = icon("M6 21V4h11l-2 4 2 4H6");

/** The outer margin for the rukūʿ marks, px on the 1040 px page (about the scan's proportion: its margin column is
 *  some 4% of the page's width, with the stack's own white beside it). */
const RUKU_MARGIN = RUKU_COL;

interface Site {
  /** `en`: KFGQPC's Latin name (assets.mjs; absent when its data was not on disk). */
  surahs: { n: number; name: string | null; en?: string | null; page: number }[];
  /** The juzʾ each page begins in, page 1 first (assets.mjs, from KFGQPC's Ḥafṣ data; absent without it). */
  juz?: number[];
  /** The twenty ruwāt in the canonical order (assets.mjs, src/ruwat.ts: mushaf_core/ruwat.py, data/readers.yaml). */
  ruwat: RawiEntry[];
  /** Per rāwī: the āyah index of his numbering (src/nav.ts), the count's id and name; `ruling: false` for Ḥafṣ's count
   *  kept with no ruling yet (data/layout/numbering.yaml). */
  ayat: Record<string, { file: string; count: string; name: string; ruling?: false }>;
  /** The page each juzʾ starts on, and where each quarter of the ḥizb does (src/hizb.ts; with KFGQPC's data). */
  juzStart?: number[];
  hizb?: Quarters;
  /** The quarters of the juzʾ as the Indo-Pak print has them (src/juzquarters.ts). */
  juzQuarters?: JuzQuarters;
}

const t0 = performance.now();
/** A stored value, or null where the browser keeps none. */
function kept(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}
/** The reader's settings as stored (src/edition.ts): the page layout, the script and the pause signs. */
const settings = readSettings(kept(EDITION_STORE));
const keepSettings = () => { try { localStorage.setItem(EDITION_STORE, JSON.stringify(settings)); } catch { /* private mode: the link holds the layout */ } };
/** The last rāwī and page read, to resume there when the URL names none (the hash wins). */
const READER = "al-mushaf:reader:v1";
type Boxes = { marks?: boolean; highlight?: boolean; ruku?: boolean };
/** `had`: the rāwīs shown last, to fall back on. `boxes`: the view's boxes as the reader set them. */
let resumed: (SavedPlace & { rawi: string; zoom?: Zoom; colour?: PageColour; down?: number; had?: string[]; boxes?: Boxes }) | null = null;
try { resumed = JSON.parse(kept(READER) ?? "null"); } catch { /* bad */ }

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
/** The 16-line print's pause signs: fetched only when one of its pages is shown with the app's own signs; a failure is forgotten. */
let printTable: Promise<PrintSigns> | null = null;
function loadPrint(): Promise<PrintSigns> {
  if (!printTable) {
    printTable = import("./pause_print16.ts").then((m) => m.table);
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
async function loadLayout(l: Layout, got?: Site) {
  const [site, { index, json }] = await Promise.all([got ?? siteJson(l.base), theSource()]);
  return { site, index, json, readings: new Readings(index, l.id, json) };
}
/** The files a change of layout needs before anything is kept: the rāwī's options there, and the page there of the word
 *  the reader is at (`word`; `page` where he is at no word). */
async function pageThere(to: Layout, there: Awaited<ReturnType<typeof loadLayout>>, rawi: string, word: string | null, page?: number) {
  const a = there.site.ayat?.hafs ?? there.site.ayat?.[rawi];
  const ix = a && word ? (await fetchJson<{ surahs: AyahIndex }>(`${to.base}/${a.file}`, { what: `the āyah index ${a.file}` })).surahs : null;
  const [s, n] = (word ?? "").split(":").map(Number);
  await Promise.all([there.readings.catalogue(rawi), there.readings.page(rawi, (ix && ayahPage(ix, s, n)) || page || there.site.surahs[0].page)]);
}
// each load names itself: a failure here reaches the start-up error box (src/startup.ts) with the cause, not a blank page
const [madina, opened, ip, ipPauses] = await Promise.all([
  loadMadina(),
  // the root's site.json lists the layouts; the one asked (by the link, else the setting), else the default
  Promise.all([siteJson(""), theSource()]).then(async ([root]) => {
    const layouts = offeredLayouts(root), hash = location.hash;
    const got = await openLayout(linkLayout(hash, location.search) ?? settings.layout, layouts, async (l) => {
      const files = await loadLayout(l, l.base === "" ? root : undefined);
      if (l !== layouts[0]) {
        const asked = requestedRawi(hash, location.search) ?? resumed?.rawi ?? "warsh";
        await pageThere(l, files, files.index.layouts[l.id]?.options[asked] ? asked : "warsh", linkSlot(hash) ?? resumed?.slot ?? null, resumed?.layout === l.id ? resumed.page : undefined);
      }
      return files;
    });
    return { ...got, layouts, hash };
  }),
  // (with the script saved as IndoPak the first page waits for its font; without the font it is drawn in Madinah)
  settings.script === "indopak" ? loadIndopak().catch((e) => { console.error(e); return null; }) : null,
  settings.pauses === "indopak" ? loadPauses().catch((e) => { console.error(e); return null; }) : null,
]);
/** The layout read, and those the site offers (src/edition.ts): one for the life of the document. */
const { layout, layouts } = opened;
const { site, index, json, readings } = opened.files;
/** The script drawn, and its shaper: everything on the page and every word drawn beside it. */
let script: Script = ip ? "indopak" : "madinah";
let shaper = ip ?? madina;
/** The Indo-Pak pause signs while they are the ones drawn; null: the app's own (the Madinah set). */
let pauses: PauseTable | null = ipPauses;
/** The 16-line print's signs, once a page has asked for them (`needPrint`). */
let print: PrintSigns | null = null;
/** The signs the pages shown have in place of the text's own (src/pausesigns.ts `signsShown`); null: the text's. */
const pageSigns = () => signsShown(layout.id, pauses, print, settings.free);
/** Reads the print's table where the pages to be shown take it and it is not in yet; null: nothing to wait for. Where it does
 *  not load, the pages have the text's signs, and say so. */
function needPrint(): Promise<void> | null {
  if (print || !usesPrint(layout.id, !!pauses, settings.free)) return null;
  return loadPrint().then((got) => { print = got; }, (e) => { console.error(e); sayEdition(printSignsNotice()); });
}
$("version").textContent = said(versionLine(index));   // which data this is, for a bug report (the settings' last line)
const coldStart = performance.now() - t0;
/** The rāwī's names (site.json `ruwat`): `label` in running text and the page heading, `full` in the bar. In the Arabic
 *  interface they are the data's Arabic names: `en` the name alone, `label` with his qāriʾ where the English has it. */
const ruwatSaid = site.ruwat.map((r): RawiEntry => (!isArabic() ? r
  : { ...r, en: r.ar.split(" عن ")[0], label: r.label === r.full ? saidFull(r) : r.ar, full: saidFull(r), qariEn: saidQari(r.qari, r.qariEn) }));
const RAWI = new Map(ruwatSaid.map((r) => [r.id, r]));
const NAMES: Record<string, string> = Object.fromEntries(ruwatSaid.map((r) => [r.id, r.label]));

// --- data, loaded lazily and cached -------------------------------------------------------------------

const ruwat = readings.ruwat.sort((a, b) => (a === "hafs" ? -1 : b === "hafs" ? 1 : a.localeCompare(b)));
/** The readings beside the twenty (src/beside.ts): nothing of them is asked for while Settings has them off. */
const beside = makeBeside(waysSource, layout.id);
/** Their tree while they are on and it is open; null: the twenty alone. */
const ways = () => (settings.ways ? beside.tree : null);
const isBeside = (id: string) => !!ways()?.besides.some((b) => b.id === id);
/** The readings a rāwī's or a beside reading's pages are in. */
const readingsOf = (id: string): Readings => (beside.tree?.besides.some((b) => b.id === id) ? beside.tree.readings : readings);
/** The reading opened for an id a link, a bookmark or the store has (src/ruwat.ts); null: no such rāwī. */
const here = (id: string) => readingFor(id, (r) => ruwat.includes(r) || isBeside(r));
/** The rāwī's āyah numbering (site.json `ayat`): a reading beside the twenty is numbered as his. */
const numberingOf = (id: string) => site.ayat?.[rawiOf(id)];
// the select stays (scripts read its option text; hidden: the picker is the control); a rāwī with no pages is not offered
for (const r of ruwat) rawiSel.add(new Option(NAMES[r] ?? r, r));
/** The layout's pages, every rāwī's alike. */
const allPages: number[] = [];
for (let p = Math.max(readings.span[0], layout.first); p <= Math.min(readings.span[1], layout.last); p++) allPages.push(p);

/** A file of the layout read, by its name in site.json. */
const atBase = (file: string) => `${layout.base}/${file}`;
async function loadPack(rawi: string, page: number): Promise<Pack> {
  const pack = await readingsOf(rawi).pack(rawi, page);
  if (!pack) throw new Error(`the readings have no page ${page} of ${rawi}`);
  return pack;
}
const catalogues = new Map<string, Catalogue>();
async function loadCat(rawi: string): Promise<Catalogue> {
  const c = await readingsOf(rawi).catalogue<Catalogue>(rawi);
  catalogues.set(rawi, c);
  return c;
}
const defaults = new WeakMap<Pack, PageView>();
const defaultOf = (p: Pack) => { if (!defaults.has(p)) defaults.set(p, defaultView(p)); return defaults.get(p)!; };
/** The āyah indexes, one per numbering (site.json `ayat`), loaded when first needed. */
const ayahIx = new Map<string, Promise<AyahIndex>>();
/** Of the indexes that have arrived: Ḥafṣ's numbers for the sūrahs that numbering divides otherwise (src/nav.ts). */
const hafsNow = new Map<string, HafsAyat>();
function ayahIndexOf(rawi: string): Promise<AyahIndex> | null {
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
async function pageOfSlot(rawi: string, slot: string): Promise<number> {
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

// --- state -------------------------------------------------------------------------------------------

const STORE = "al-mushaf:options:v1";
interface Stored { choices: Record<string, Record<string, string>>; atStop: Record<string, AtStop> }
let stored: Stored = { choices: {}, atStop: {} };
try { stored = { choices: {}, atStop: {}, ...JSON.parse(localStorage.getItem(STORE) ?? "{}") }; } catch { /* storage off or bad: start empty */ }
/** Per rāwī: what the reader set, and nothing else (the link and localStorage hold this; src/settle.ts adds what
 *  follows from it). */
const choices = stored.choices;
/** A link's choices are read beside the reader's own, which stay stored until he changes one (src/sets.ts). */
const lent = lentChoices(choices);
/** The addresses this page wrote while the choices shown were the reader's own: going back to one is no one else's link. */
const wrote = new Set<string>();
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
/** The first opening (src/tour.ts), while it is shown: nothing is stored, and what it changes to show its steps is put back
 *  from `tourKept` at its end. */
let tour: Tour | null = null;
let tourKept: { replay: boolean; rawi: string; page: number; choices?: Record<string, string>; atStop?: AtStop; cmp: string | null; free: boolean; flow: Flow; zoom: Zoom | null; marks: boolean; highlight: boolean } | null = null;
/** The hash this page last wrote or applied: a popstate / hashchange to anything else is a navigation to apply. */
let stateHash = "";
let selected: string | null = null;
/** The āyah the reader asked for (Go to, a search, a bookmark, a link), marked on its page until he touches the page or turns it:
 *  its words, as the page he reads has them. */
let sought: { page: number; words: (v: PageView) => string[] } | null = null;
const seekWord = (page: number, slot: string) => ({ page, words: (v: PageView) => ayahAt(v, slot)?.slots ?? [] });
/** The stop the reader asked for (the word card's "Stop here"): one at a time, on one reading; a page turn, another
 *  rāwī, an option or Read on ends it. `row` null: the word is read the same at a stop. src/stops.ts. */
interface Stop extends StopOn { rawi: string; page: number; bundle: StopBundle }
let stop: Stop | null = null;
/** The stops of the setting (Settings, "Stops") that Read on has joined over: on one reading, until the page is turned or read
 *  otherwise. */
let readOver: { rawi: string; page: number; slots: ReadonlySet<string> } | null = null;
/** What the last "Stop here" on a word found when it drew nothing: shown in that word's card. */
type StopNote = { rawi: string; page: number; slot: string; kind: "loading" | "failed" | "blocked" | "refused"; keys?: string[]; of?: { bundle: StopBundle; row: StopRow } };
let stopNote: StopNote | null = null;
/** The control the card focuses when it is drawn again (after Stop here, a form, Read on). */
let cardFocus: string | null = null;
const JUST_STOPPED = ".forms [aria-checked=true]";
let toggleAt: number | null = null;
let lastToggleMs: number | null = null;
/** The word the place is carried by between layouts (src/nav.ts). */
const carried = carriedWord();
/** The rāwīs whose pages were shown, the last first. */
let had: string[] = Array.isArray(resumed?.had) ? resumed.had : [];
/** A rāwī shown because the one asked for could not be loaded: the one asked for stays the stored one. */
let stoodIn: { asked: string; shown: string } | null = null;
/** The view's boxes as the reader set them: kept, and read where a link names none. */
const boxes: Boxes = { ...resumed?.boxes };
for (const [box, name] of [[marks, "marks"], [hlBox, "highlight"], [rukuBox, "ruku"]] as const) box.addEventListener("change", () => { boxes[name] = box.checked; });
/** The page size (per device, kept with the reader's place, never in the hash). `null`: nothing chosen, the screen's
 *  default (fitPages: the whole page; on a screen wider than a phone where that page would be narrower than 560 px, a
 *  comfortable 680 px). `scale`: `f` times the fitted page's width. The free layout has a size of its own (`settings.text`). */
type Zoom = { mode: "page" } | { mode: "width" } | { mode: "scale"; f: number };
let zoom: Zoom | null = null;
{
  // (a step kept before the page was set larger, 2026-12-22, has no `v`: it would be 40% too large now)
  const z = resumed?.zoom as Partial<{ mode: string; f: number; v: number }> | undefined;
  let large: number | null;
  if (z?.mode === "page" || z?.mode === "width") zoom = { mode: z.mode };
  // (large text, before 2026-12-26: asked once, for what is saved from now on has no such size)
  else if ((large = largeText(z, innerWidth)) !== null) {
    settings.free = true;
    settings.flow = "scroll";
    settings.text.size = large;
    keepSettings();
  }
  else if (z?.mode === "scale" && z.v === 2 && Number.isFinite(z.f) && z.f! > 1 && z.f! < 20) zoom = { mode: "scale", f: z.f! };
}
/** The page colour: per device, kept like the size. */
let colour = readColour(resumed);
const deviceDark = matchMedia("(prefers-color-scheme: dark)");
let theme: Theme = "day";
/** The screen's colours (index.html's variables under `data-theme`), the browser's bars and the pages' style. */
function applyTheme() {
  theme = themeOf(colour, deviceDark.matches);
  if (theme !== "day") document.documentElement.dataset.theme = theme;
  else delete document.documentElement.dataset.theme;
  document.querySelector<HTMLMetaElement>("meta[name=theme-color]")!.content = THEME_COLOR[theme];
  dressBars(theme);
  PAGE_STYLE = { day: DAY_STYLE, night: NIGHT_STYLE, mono: MONO_STYLE }[theme];
  for (const b of document.querySelectorAll<HTMLElement>("[data-colour]")) b.setAttribute("aria-pressed", String(b.dataset.colour === colour));
}
applyTheme();
/** The first visit: nothing stored and nothing in the URL (the first opening is shown). */
const firstRun = firstOpening(resumed, location.hash, location.search);

/** Pages under one another, scrolled; else one at a time, turned. */
const scrolling = () => settings.flow === "scroll";
/** Where the next draw goes: a page, or a word on it, or (free text turned) a line of it. `share`: how far down the view, where it scrolls, as a
 *  share of its height. `quiet`: no page turn, only another setting of the same words. */
interface Goal { page: number; slot?: string; line?: number; share?: number; quiet?: boolean }
/** Null: the draw stays at the words in view. Taken by the draw that gets there. */
let goTo: Goal | null = null;

/** Back shuts the margin where it is over the page's place (src/backstack.ts). */
const back = backStack({
  history,
  url: () => location.pathname + location.search + stateHash,
  // (after the pop is done with: the step before pushes an entry of its own)
  close: () => { if (tour) setTimeout(() => tourMove("back")); else shut(); },
});
/** After the margin opens or shuts, or a step of the first opening. */
const syncBack = () => back.set(tour ? tour.at !== "reader" : mg.holdsBack(margin, column()));
back.start();

const wujuhOf = (rawi: string) => (key: string) => catalogues.get(rawi)?.keys.filter((k) => k.key === key).map(linkWujuh)[0];

/** The place left at in a reading beside the twenty while that is not open (they are off, or it did not load): kept as it was while
 *  his own is read in its place, so that it is there again when it opens (src/beside.ts `keptAs`). */
let parked: string | null = resumed && BESIDE.some((b) => b.id === resumed!.rawi) ? resumed.rawi : null;
/** The link to a reading beside the twenty that was opened while they were off. */
let linked: string | null = null;
/** Their names, and a place in the list of readings, once the tree is open. */
function adopt() {
  for (const b of beside.tree?.besides ?? []) {
    const of = RAWI.get(b.of);
    if (!of) continue;
    RAWI.set(b.id, besideEntry(of, b));
    NAMES[b.id] = RAWI.get(b.id)!.label;
    if (![...rawiSel.options].some((o) => o.value === b.id)) rawiSel.add(new Option(NAMES[b.id], b.id));
  }
}
/** The setting's row (Settings, "Experimental"): checked while on or on the way, and what it is doing. It is there only for who has
 *  them on, followed a link to one, or opened the app with ?dev (docs/decisions.md, Scope); once there it stays until a reload. */
function showWays() {
  const box = $<HTMLInputElement>("ways"), line = $("ways-state");
  if (settings.ways || DEV || linked) $("experimental").hidden = false;
  box.checked = settings.ways;
  box.disabled = beside.loading;
  line.hidden = !beside.loading && !beside.failed;
  line.textContent = beside.loading ? t("Loading…") : beside.failed ? t("It did not load. Check the connection and try again.") : "";
}
/** Where they are on, their tree; true once it is open. */
async function besideReady(): Promise<boolean> {
  if (!settings.ways) return false;
  const got = beside.load();
  showWays();
  const tree = await got;
  adopt();
  showWays();
  return !!tree;
}
/** Said while a link's choices are read, with the way back to the reader's own. */
const lentNote = () => `${t("This page is read by the link’s choices.")} <button class="link" data-own>${t("Back to mine")}</button>`;
/** The reader is being opened: until the first link is applied. */
let opening = true;
/** What the first link had to say among the app's notes, which are not there yet while it is applied. */
let startNote: string | null = null;
async function applyHash(hash: string) {
  const q = new URLSearchParams(location.search);   // the earlier ?rawi=&page= links
  // nothing in the URL: where the reader left off (stored by saveState)
  const resume = !/(?:^#|&)(?:r|p)=/.test(hash) && !q.has("rawi") && resumed && here(resumed.rawi) ? resumed : null;
  // a link to a layout that is not here: its page number is another print's, so the reader's own place is taken
  const asks = linkLayout(hash, location.search), foreign = asks !== null && asks !== layout.id;
  const asked = requestedRawi(hash, location.search);
  const r0 = asked ?? resume?.rawi ?? "warsh";
  // (the tree of the readings beside the twenty is waited for only where the link or the place needs it)
  if (settings.ways && (rawiOf(r0) !== r0 || /(?:^#|&)cmp=[^&]*-/.test(hash))) await besideReady();
  const rawi = here(r0) ?? "warsh";
  // F24: a link naming a rāwī that is not here opens Warsh and says so; one naming ways that are not open, their rāwī's own reading
  // (and where the place left at is in one that did not load, the same)
  const unknown = unknownRawiNotice(asked ?? (beside.failed ? resume?.rawi ?? null : null), (id) => ruwat.includes(id) || isBeside(id), esc(RAWI.get(rawi)?.full ?? rawi),
    !settings.ways ? "off" : beside.failed ? "failed" : null);
  // (turned on while this note stands, the link's reading is opened: `turnOn`)
  linked = !settings.ways && asked !== null && BESIDE.some((b) => b.id === asked) ? hash : null;
  showWays();
  const notes = unknown === null ? [] : [said(unknown)];
  // the page: the word a change of layout names, else the link's, else where the reader left off (by its word, where
  // that was on another layout). It is asked for along with the options, and neither waits for the other
  const place = (resume || foreign) && resumed ? placeIn(resumed, layout.id) : {};
  const word = linkSlot(hash) ?? (foreign ? place.slot : undefined);
  const given = foreign ? undefined : decodeHash(hash, () => undefined).page ?? q.get("page") ?? undefined;
  const at = word ?? (given === undefined && place.page === undefined ? place.slot : undefined);
  /** A rāwī's options and the page he would be opened at, both in: that page's number. */
  const both = async (id: string) => {
    const opens = at ? pageOfSlot(id, at) : Promise.resolve(+(given ?? place.page ?? allPages[0]));
    const [, page] = await Promise.all([loadCat(id), opens.then(async (p) => { await readingsOf(id).page(id, p); return p; })]);
    return page;
  };
  // Where the rāwī cannot be loaded (no connection): at the start another that can is read, later the reader stays as he is
  let shown = rawi, page: number;
  const got = opening || rawi !== rawiSel.value ? await firstThatLoads(opening ? [rawi, ...had.flatMap((id) => here(id) ?? []), "warsh"] : [rawi], both) : null;
  if (got) {
    shown = got.id;
    page = got.got;
    if (shown !== rawi) {
      const note = t("{0} could not be opened, so {1} is shown. If you are offline, reconnect and try again.", NAMES[rawi] ?? rawi, NAMES[shown] ?? shown);
      if (opening) startNote = note; else sayEdition(note);
    }
  } else {
    if (!opening && rawi !== rawiSel.value) {
      sayCouldNot(t("{0} could not be opened. If you are offline, reconnect and try again.", NAMES[rawi] ?? rawi));
      stateHash = "";   // (the address is written again, for the page that stays)
      return;
    }
    // (only the page is missing: the draw says so)
    await loadCat(rawi);
    page = await (at ? pageOfSlot(rawi, at) : Promise.resolve(+(given ?? place.page ?? allPages[0])));
  }
  if (shown !== rawi) stoodIn = { asked: rawi, shown };
  else if (stoodIn?.shown !== shown) stoodIn = null;
  const s = decodeHash(hash, wujuhOf(shown));
  rawiSel.value = shown;
  parked = stillParked(parked, shown, isBeside);
  pageIn.value = String(page);
  sought = word && marksAyah(hash) ? seekWord(+pageIn.value, word) : null;
  // (where the text is not the print's pages, the page read last is opened at the line it was left on)
  const left = opening && resumed && !word && here(resumed.rawi) === shown && resumed.layout === layout.id && resumed.page === +pageIn.value ? resumed : null;
  goTo = { page: +pageIn.value, slot: word ?? at ?? left?.slot, share: left?.down };
  carried.opened(at ?? (resume?.layout === layout.id ? resume.slot ?? null : null));
  lent.back();
  if (/(?:^#|&)c=/.test(hash) && r0 === shown) {
    const cat = catalogues.get(shown)!;
    const known = knownChoices(s.choice, (key) => cat.keys.find((k) => k.key === key)?.wujuh.map((w) => w.wajh));
    if (wrote.has(hash)) choices[shown] = known.choice;
    else lent.lend(shown, known.choice);
    leftOut.delete(shown);
    if (known.unknown) notes.push(t("The link names a choice that {0} does not have. It was left out.", esc(NAMES[shown] ?? shown)));
  }
  why = null;
  const view = shownBoxes(s, boxes);
  hlBox.checked = view.highlight;
  marks.checked = view.marks;
  rukuBox.checked = view.ruku;
  fitSel.value = s.fit ?? "justified";
  const other = /(?:^#|&)cmp=([^&]*)/.exec(hash)?.[1];
  if (other && !here(other)) notes.push(t("The link names “{0}” to compare with, which is not a rāwī here.", esc(iso(other))));
  const cmp = s.cmp ? here(s.cmp) : null;
  cmpRawi = cmp !== shown ? cmp : null;
  if (!cmpRawi) showCmp = false;
  const asks2 = /(?:^#|&)at=([^&]*)/.exec(hash)?.[1];
  if (asks2 !== undefined) {
    const slot = linkSlot(hash);
    const found = !!slot && await loadPack(shown, +pageIn.value).then((p) => wordSlots(p.view).includes(slot), () => null);
    if (found === false) notes.push(t("The link names a place that is not in the muṣḥaf: {0}.", esc(iso(asks2))));
  }
  if (lent.lentFor(shown)) notes.push(lentNote());
  showLinkNote(notes.length ? notes.join(" ") : null);
  stateHash = hash;
}
const away = (hash: string) => leadsAway(hash, location.search, layout, layouts);
if (!await startLink(() => location.hash, opened.hash, away, applyHash)) { location.reload(); await new Promise(() => {}); }
opening = false;

/** The layout is changing and the next load is on its way: nothing more is written. */
let leaving = false;
function saveState(page: number) {
  if (leaving || tour) return;
  const rawi = rawiSel.value;
  const h = withLayout(encodeHash({ rawi, page, choice: choices[rawi] ?? {}, highlight: hlBox.checked, marks: marks.checked, fit: fitSel.value as "justified" | "digitalkhatt" | "natural", cmp: cmpRawi ?? undefined, ruku: rukuBox.checked }, wujuhOf(rawi)), layout.id);
  // F12: a deliberate jump is a history entry (Back returns); a page turn or a toggle replaces the current one
  const push = pushNext, next = new URL(h, location.href).hash, moved = next !== stateHash;
  pushNext = false;
  stateHash = next;
  if (!lent.lentFor(rawi)) wrote.add(next);
  if (moved) back.write(push);
  storePlace(page);
}
/** The choices and the place, kept: the page with the layout it is a page of, and (once it is read) the word it begins
 *  with, by which another layout finds it. */
function storePlace(page: number) {
  if (leaving || tour) return;
  const rawi = rawiSel.value, own = current[0], line = scrolling() ? anchorHere() : null;
  const first = !own || own.rawi !== rawi || own.page !== page ? undefined : line?.slot ?? wordSlots(own.view)[0];
  const slot = carried.at(first);
  if (first !== undefined) had = [rawi, ...had.filter((x) => x !== rawi)].slice(0, 3);   // (a page of his is shown)
  try {
    localStorage.setItem(STORE, JSON.stringify({ choices: lent.stored(), atStop }));
    localStorage.setItem(READER, JSON.stringify({ rawi: stoodIn?.shown === rawi ? stoodIn.asked : keptAs(rawi, parked, isBeside), page, layout: layout.id, ...(slot ? { slot } : {}), ...(slot === first && line ? { down: Math.round(line.down / main.clientHeight * 1e5) / 1e5 } : {}), ...(had.length ? { had } : {}), ...(Object.keys(boxes).length ? { boxes } : {}), ...(zoom ? { zoom: { ...zoom, v: 2 } } : {}), colour }));
  } catch { /* private mode: the URL still holds it */ }
}

// --- pages and sūrahs -----------------------------------------------------------------------------------

function nearest(p: number): number {
  return allPages.reduce((a, b) => (Math.abs(b - p) < Math.abs(a - p) ? b : a), allPages[0]);
}
const surahAt = (page: number) => [...site.surahs].reverse().find((s) => s.page <= page)?.n ?? 1;
/** A page turn from the page itself (a swipe or an edge tap) hides the phone's bars; the bar's own buttons keep them. */
function go(page: number, fromPage = false, seek: typeof sought = null, goal: Goal = { page }) {
  if (+pageIn.value !== page || goal.line !== undefined) { endStop(); why = null; }
  sought = seek;
  goTo = goal;
  pageIn.value = String(page);
  if (fromPage) pushNext = false;
  selected = null;
  draw();
}
/** To the page (the screen of free text) on side `d`. */
function step(d: Turn, fromPage = false) {
  const to = neighbour(d);
  if (to) go(to.page, fromPage, null, settings.free ? to : undefined);
}
/** A deliberate jump (Go to, a sūrah, a juzʾ, an example page): a history entry, so Back returns. `slot`: the word gone to, where the
 *  page is more than the screen shows. */
function jump(page: number, seek: typeof sought = null, slot?: string) {
  turner.cancel();
  pushNext = true;
  go(page, false, seek, { page, slot });
}
/** Open a word's page in a rāwī's muṣḥaf, with the āyah it is in marked (a bookmark, what a search found). */
async function openPlace(rawi: string, slot: string, mark: boolean) {
  const page = await pageOfSlot(rawi, slot);
  if (rawi !== rawiSel.value && !await takeRawi(rawi)) return;
  jump(page, mark ? seekWord(page, slot) : null, slot);
}
prev.addEventListener("click", () => turnBy(-1));
next.addEventListener("click", () => turnBy(1));
addEventListener("keydown", (e) => {
  const at = e.target as Element | null;
  // the first opening: Escape is the step before, and no key turns or sizes the page
  if (tour) { if (e.key === "Escape") { e.preventDefault(); tourMove("back"); } return; }
  if (e.key === "Escape") {
    if (inMargin() === "reader" && pickMode === "compare") { cancelCompare(); return; }
    const to = mg.escape(margin, column());
    if (!to) return;
    if (margin.card) closeCard(); else shut();
    return;
  }
  // a field, the tabs, a radio group or a list takes its own arrows, and nothing turns under a pane of the whole height
  // (a select is blurred after a change, below, so the arrows turn pages again)
  if (!mg.arrowsTurn(at instanceof Element ? at : null, mg.whole(margin, column(), short()))) return;
  // the page size: + (or =) larger, − smaller, 0 the whole page; with Ctrl or ⌘ it stays the browser's own zoom
  if (!e.ctrlKey && !e.metaKey && !e.altKey) {
    if (e.key === "+" || e.key === "=") { e.preventDefault(); zoomStep(1); return; }
    if (e.key === "-" || e.key === "_") { e.preventDefault(); zoomStep(-1); return; }
    if (e.key === "0") { e.preventDefault(); if (settings.free) setText({ size: null }); else setZoom({ mode: "page" }); return; }
  }
  // a muṣḥaf turns right to left: ← is the next page
  if (e.key === "ArrowLeft") turnBy(1);
  if (e.key === "ArrowRight") turnBy(-1);
  if (at?.closest?.("button, a, #drawer")) return;   // (Space is theirs; up and down are a pane's own scrolling)
  const on = { ArrowDown: 0.12, ArrowUp: -0.12, PageDown: 0.88, PageUp: -0.88, " ": e.shiftKey ? -0.88 : 0.88 }[e.key];
  if (on === undefined || e.ctrlKey || e.metaKey || e.altKey || !(scrolling() || settings.free)) return;
  e.preventDefault();
  if (scrolling()) main.scrollBy({ top: on * main.clientHeight, behavior: Math.abs(on) < 0.5 || e.repeat || reduced() ? "auto" : "smooth" });
  else if (Math.abs(on) > 0.5) turnBy(on > 0 ? 1 : -1);
});
/** Read another rāwī (the picker, or the hidden select): a history entry. Comparing with him swaps the two. */
async function setRawi(id: string) {
  if (id === rawiSel.value || !await takeRawi(id)) return;
  pushNext = true;
  draw();
}
/** What was last said of files that could not be had, so that a later success takes it away. */
let couldNot: string | null = null;
function sayCouldNot(text: string | null) {
  if (text !== null) sayEdition(text);
  else if (couldNot !== null && $("editionnote-text").textContent === couldNot) sayEdition(null);
  couldNot = text;
}
/** Whether a rāwī's options and a page of his are to be had: asked before anything is changed to him, and where they are
 *  not, said, with the reader left as he was. */
async function canRead(rawi: string, page = +pageIn.value): Promise<boolean> {
  const at = nearest(page), wait = setTimeout(() => sayCouldNot(t("Opening page {0}…", at)), 400);
  try { await Promise.all([loadCat(rawi), loadPack(rawi, at)]); }
  catch (e) {
    console.error(e);
    sayCouldNot(e instanceof LoadError && e.kind === "missing" ? t("The site was updated after you opened it. Reload it to read page {0}.", at)
      : t("{0} could not be opened. If you are offline, reconnect and try again.", NAMES[rawi] ?? rawi));
    return false;
  } finally { clearTimeout(wait); }
  sayCouldNot(null);
  return true;
}
/** The rāwī asked for last: one still loading when another is asked for is not taken. */
let taking = 0;
async function takeRawi(id: string): Promise<boolean> {
  const mine = ++taking;
  if (!await canRead(id) || mine !== taking) return false;
  const was = rawiSel.value;
  stoodIn = null;
  turner.cancel();
  rawiSel.value = id;
  if (cmpRawi === id) cmpRawi = was;
  parked = stillParked(parked, id, isBeside);
  endStop();
  why = null; selected = null; sought = null; undo = null; naming = null;
  showLinkNote(lent.lentFor(id) ? lentNote() : null);
  showRawi();
  return true;
}
rawiSel.addEventListener("change", () => { const id = rawiSel.value; rawiSel.value = current[0]?.rawi ?? id; void setRawi(id); });
pageIn.addEventListener("change", () => jump(+pageIn.value));
for (const el of [marks, painter, fitSel, hlBox, rukuBox]) el.addEventListener("change", () => draw());
// F13: a select or the page field keeps the focus after a change and would swallow the arrow keys
for (const el of [rawiSel, fitSel, painter, pageIn]) el.addEventListener("change", () => el.blur());
// Back and Forward (the entries the jumps pushed), and a hash set from outside (the scripts, a link)
async function onNavigate() {
  if (leaving || location.hash === stateHash) return;
  // a link or a history entry of the other layout: the document is loaded again on it
  if (away(location.hash)) { location.reload(); return; }
  turner.cancel();
  endStop();
  leaveTour();   // (a link typed or followed during the first opening)
  await applyHash(location.hash);
  showRawi();
  // (the Reader pane marks the one now read)
  if (inMargin() === "reader") {
    const held = $("rawi-body").contains(document.activeElement);
    fillPicker(pickMode);
    if (held) $("rawi-body").querySelector<HTMLElement>(`.rw[tabindex="0"]`)?.focus();
  }
  draw();
}
addEventListener("hashchange", onNavigate);
addEventListener("popstate", (e) => { if (back.pop(e.state) === "navigate") void onNavigate(); });
copyBtn.addEventListener("click", async () => {
  // (the app's own address opens nowhere else: the site's)
  const link = placeLink(location.origin, location.pathname, location.hash);
  copyBtn.textContent = await copyText(link) ? t("Copied") : t("It could not be copied.");
  setTimeout(() => (copyBtn.textContent = t("Copy link")), 1500);
});

// --- the margin (src/margin.ts): every control, under the page or beside it -------------------------------------------

const column = () => matchMedia(mg.COLUMN).matches;
/** A screen too low to share between the page and an open tab. */
const short = () => matchMedia(mg.SHORT).matches;
/** The longest a way's name may be to stand beside the others in a segmented choice. */
const SEGMENT_CHARS = 18;
/** A word a choice changed out of the view, kept in it (with the page it is on); and the part of the page last shown. */
let held: { page: number; slot: string } | null = null;
let shownPart = { top: 0, height: 0 };
let margin: mg.Margin = mg.AT_REST;
/** What is in the margin now: a tab's pane, the word's card, or nothing but the foot line. */
const inMargin = () => mg.showing(margin, column());
const PANES: Record<mg.Tab, HTMLElement> = { reader: $("pane-reader"), choices: panel, goto: gotoEl, settings: $("pane-settings") };
const tabOf = (tab: mg.Tab) => $<HTMLButtonElement>(`mtab-${tab}`);
/** What was last shown, so that a pane is filled as it comes up. */
let shownInMargin: mg.Tab | "card" | null = null;
/** What opened the margin over the page, to give the focus back to. */
let opener: HTMLElement | null = null;

/** The margin put as asked: its pane shown and filled, the page cut to what it leaves, Back's entry made or dropped. */
function setMargin(to: mg.Margin) {
  const was = shownInMargin, wasWhole = reader.inert;
  margin = to;
  const now = inMargin();
  shownInMargin = now;
  if (now === null) delete marginEl.dataset.show; else marginEl.dataset.show = now;
  document.body.toggleAttribute("data-margin", mg.holdsBack(margin, column()));
  for (const tab of mg.TABS) {
    PANES[tab].hidden = now !== tab;
    tabOf(tab).setAttribute("aria-selected", String(margin.tab === tab));
    tabOf(tab).tabIndex = margin.tab === tab ? 0 : -1;
  }
  $("mtabs").hidden = now === "card";
  card.hidden = now !== "card";
  placeNotices(now);
  // (mobile/scripts read the class)
  panel.classList.toggle("open", now === "choices");
  // the page is out of sight under a pane of the whole height, the page bar and the foot line under any sheet: nor are
  // they to the Tab key or a screen reader
  reader.inert = mg.whole(margin, column(), short());
  $("mhead").inert = $("rest").inert = !column() && now !== null;
  $("skip").hidden = reader.inert;
  rawiBtn.setAttribute("aria-expanded", String(now === "reader"));
  optBtn.setAttribute("aria-expanded", String(now === "choices"));
  for (const b of [gotoBtn, $("cmp-menu")]) b.setAttribute("aria-expanded", String(now === "goto"));
  if (now !== was) {
    if (now !== "choices") held = null;
    if (was === "choices") closeWhy();
    if (now === "reader") fillPicker("read");
    if (now === "goto") fillGoto();
    if (now === "settings") onDevice.opened();
    // the card left for a pane: its word is let go
    if (was === "card" && selected) { selected = null; paint(); }
    if (wasWhole) followArea();   // (the screen may have been turned meanwhile)
  }
  syncBack();
  fitMargin();
}
/** The page's own notes put where they are read (src/margin.ts `notesIn`). With another pane or the card up on a phone they wait
 *  (index.html). */
function placeNotices(now: mg.Tab | "card" | null) {
  const pane = mg.notesIn(now, phone()), at = pane ? PANES[pane] : reader;
  if (notices.parentElement !== at) at.prepend(notices);
}
/** The margin shut (a column only puts its card away); the focus goes back to what opened it. */
function shut() {
  const inCard = cardHolds(), had = drawer.contains(document.activeElement);
  setMargin(mg.close(margin));
  if (inCard) fromCard(inCard);
  else if (had && inMargin() === null && opener?.isConnected && opener.offsetParent !== null) opener.focus({ preventScroll: true });
}

/** The lines' bottoms on the pages as drawn, px from the reading area's top, which the word in hand is on (the selected
 *  one, else the one a choice brought into view), and which the words `of` are on. */
function lineEnds(of?: ReadonlySet<string>): { ends: number[]; line: number | null; lines: { line: number; slot: string }[] } {
  const hand = selected ?? (held && held.page === current[0]?.page ? held.slot : null);
  const on = surfaces(), own = hand ? on.find((x) => x.r.dl!.words.some((w) => w.slot === hand)) : undefined;
  const lines: { line: number; slot: string }[] = [];
  const at = own ?? on[0], ends: number[] = [];
  let line: number | null = null;
  const top = main.getBoundingClientRect().top;
  for (const x of scrolling() ? on : at ? [at] : []) {
    const dl = x.r.dl!, w0 = dl.words[0];
    if (!w0) continue;
    // a line's box under its baseline (src/layout.ts `WordBox`), the same for every line
    const under = w0.y1 - dl.lines.find((l) => l.n === w0.line)!.y;
    const from = x.el.getBoundingClientRect().top + x.el.clientTop - top, k = x.el.clientWidth / dl.width;
    const word = x === own ? dl.words.find((w) => w.slot === hand) : undefined;
    if (word) line = ends.length + dl.lines.findIndex((l) => l.n === word.line);
    for (const w of of ? dl.words : []) if (of!.has(w.slot)) lines.push({ line: ends.length + dl.lines.findIndex((l) => l.n === w.line), slot: w.slot });
    ends.push(...dl.lines.map((l) => from + (l.y + under) * k));
  }
  return { ends, line, lines };
}
/** Under the page: the drawer's height, and the part of the page it leaves (src/margin.ts `cut`). The page keeps its size. */
function fitMargin() {
  drawer.style.height = drawer.style.maxHeight = tourEl.style.height = tourEl.style.maxHeight = "";
  turner.lift(0);
  shownPart = { top: 0, height: main.offsetHeight };
  // what lies over the page: the drawer, or in the first opening its step (the first and last take the whole height)
  const over = tour ? tourEl : drawer;
  if (column() || (tour ? tour.at === "reader" || tour.at === "done" : inMargin() === null || mg.whole(margin, column(), short()))) return;
  const total = main.offsetHeight, rest = $("rest").offsetHeight, need = Math.max(rest, over.offsetHeight);
  let { ends, line } = lineEnds();
  // the word's line is brought into the area first, at once: the cut shows nothing that is outside it
  const by = mg.bring(ends, total, line);
  if (by) { main.scrollBy({ top: by, behavior: "instant" }); ({ ends, line } = lineEnds()); }
  const view = shownPart = mg.cut(ends, total, mg.room(total, rest, need, ends, line), line);
  if (view.height >= total) return;
  over.style.maxHeight = "none";
  over.style.height = `${total + rest - view.height}px`;
  turner.lift(view.top);
}
drawer.addEventListener("toggle", () => fitMargin(), true);   // (a verse unfolded)

for (const tab of mg.TABS) tabOf(tab).addEventListener("click", () => {
  if (tab === "reader" && inMargin() === "reader" && pickMode === "compare") { cancelCompare(); return; }
  const to = mg.pressTab(margin, tab, column());
  // (pressed again it shuts the margin: the focus goes back to what opened it, not away with the tab)
  if (mg.showing(to, column()) === null) shut(); else setMargin(to);
});
// the tabs: ← → move between them (and never turn the page)
$("mtabs").addEventListener("keydown", (e) => {
  const to = mg.tabAfter(margin.tab, across(e.key));
  if (!to) return;
  e.preventDefault();
  setMargin(mg.openTab(margin, to, column()));
  tabOf(to).focus();
});
/** A button of the foot line: its pane, with the focus in it. */
function openFrom(from: HTMLElement, tab: mg.Tab) {
  opener = from;
  setMargin(mg.openTab(margin, tab, column()));
}
optBtn.addEventListener("click", () => { openFrom(optBtn, "choices"); tabOf("choices").focus({ preventScroll: true }); });
// the margin dragged down by its tabs or the card's head, as a sheet is (src/sheetdrag.ts)
dragToClose(drawer, { active: () => !column(), handle: (e) => !!(e.target as Element).closest("#mtabs, #card .ch"), dir: () => 1, close: () => shut() });
for (const q of [mg.COLUMN, mg.SHORT, PHONE]) matchMedia(q).addEventListener("change", () => { setMargin(margin); renderTour(); });
// --- the first opening (src/tour.ts its states, src/tour_view.ts what it shows) -----------------------------------------

/** What step 3 says of the last press. */
let tourSays: Says = { kind: "start" };
/** The first opening begins (`replay`: asked for again from the Settings tab): steps 2 to 4 are over the page with the default
 *  choices, turned by pages with its marks, whatever the reader has set; that is kept, to be put back. */
function enterTour(replay: boolean) {
  endStop();
  if (margin.card) closeCard();
  shut();
  tourKept = { replay, rawi: rawiSel.value, page: +pageIn.value, choices: choices[TOUR_RAWI], atStop: atStop[TOUR_RAWI], cmp: cmpRawi, free: settings.free, flow: settings.flow, zoom, marks: marks.checked, highlight: hlBox.checked };
  tour = startTour(replay ? rawiSel.value : TOUR_FIRST);
  tourSays = { kind: "start" };
  choices[TOUR_RAWI] = {};
  atStop[TOUR_RAWI] = {};
  leftOut.delete(TOUR_RAWI);
  Object.assign(settings, { free: false, flow: "pages" });
  zoom = null; marks.checked = true; hlBox.checked = false; sought = null; why = null; showLinkNote(null);
}
/** The step's page drawn and the step beside it; `focus`: on its heading (a new step). */
async function showStep(focus: boolean) {
  const now = tour;
  if (!now) return;
  const own = now.at === "reader" || now.at === "done";
  const rawi = own ? now.rawi : TOUR_RAWI;
  cmpRawi = now.at === "two" ? TOUR_FIRST : null;
  showCmp = now.other;
  rawiSel.value = rawi;
  const page = own ? allPages[0] : await pageOfSlot(rawi, TOUR_WORD);
  if (tour !== now) return;
  pageIn.value = String(page);
  showRawi();
  renderTour();
  goTo = { page, quiet: true };
  await draw();
  if (tour !== now) return;
  renderTour();
  if (focus) tourEl.querySelector<HTMLElement>("h2")?.focus({ preventScroll: true });
  syncBack();
}
/** The step in the margin, from the page on screen. */
function renderTour() {
  if (!tour) return;
  const at = tour.at, r = current[0]?.rawi === TOUR_RAWI ? current[0] : null;
  const who = (id: string) => RAWI.get(id)?.label ?? id;
  document.body.dataset.tour = at;
  // (the page answers in step 2 only)
  reader.inert = at !== "word";
  $("skip").hidden = reader.inert;
  $("rest").inert = true;   // (the foot line lies under the step)
  let html: string, hand: string | undefined;
  if (at === "reader") html = readerStep(readerTable("read", tour.rawi, tour.rawi), esc(who(tour.rawi)), esc(who(TOUR_FIRST)));
  else if (at === "word") { html = wordStep(esc(who(TOUR_RAWI)), theme === "mono"); hand = TOUR_WORD; }
  else if (at === "answer") {
    needShawahid();
    const it = r && wordOf(r.view, TOUR_WORD);
    html = answerStep(it ? cardWords(r, TOUR_WORD, it) : "", it ? cardItems(r, TOUR_WORD, it, new Set(), false, TOUR_RULE) : []);
    hand = TOUR_WORD;
  } else if (at === "choice") {
    const name = (key: TourKey, w: string) => wayShown(keyOf(TOUR_RAWI, key)!, w).name;
    const rows = r ? TOUR_KEYS.map((key) => {
      const pk = r.keys.find((x) => x.cat.key === key) ?? null;
      // (a second row of the panel's own: its id stays the panel's)
      // (the step's heading is a second-level one: the rows' are the next)
      return optRow(pk?.cat ?? keyOf(TOUR_RAWI, key)!, pk, r).replace(` id="opt-`, ` data-row="`).replace(/<(\/?)h4>/g, "<$1h3>");
    }).join("") : "";
    const ask = r ? name(TOUR_KEYS[0], keyOf(TOUR_RAWI, TOUR_KEYS[0])!.wujuh[1].wajh) : "";
    html = choiceStep(saysText(tourSays, name, who(TOUR_RAWI), ask), rows, tour);
    hand = r?.keys.find((x) => x.cat.key === TOUR_KEYS[0])?.slots[0];
  } else if (at === "two") {
    html = twoStep([who(TOUR_RAWI), who(TOUR_FIRST)], [seal(TOUR_RAWI, !tour.other), seal(TOUR_FIRST, tour.other)], r?.differs?.size ?? null, tour.other);
  } else html = doneStep(column());
  const same = tourEl.dataset.at === at, scrolled = same ? tourEl.querySelector(".tbody")?.scrollTop ?? 0 : 0;
  tourEl.dataset.at = at;
  tourEl.innerHTML = html;
  const body = tourEl.querySelector(".tbody");
  if (body) body.scrollTop = scrolled;
  // the word the step is about stays in the part of the page shown
  held = hand && current[0] ? { page: current[0].page, slot: hand } : null;
  fitMargin();
}
function tourMove(by: Move) {
  if (!tour) return;
  const to = move(tour, by);
  if (to === tour) return;
  tour = to;
  void showStep(true);
}
/** A way pressed in step 3: the page set by it, and the step says what followed. */
async function pressTour(b: HTMLElement) {
  const r = current[0], key = b.dataset.key as TourKey, i = +b.dataset.w!, cat = catalogues.get(TOUR_RAWI)!;
  if (!tour || !r || b.getAttribute("aria-checked") === "true") return;
  const k = keyOf(TOUR_RAWI, key)!, pk = r.keys.find((x) => x.cat.key === key) ?? null;
  const before = choices[TOUR_RAWI] ?? {};
  const after = choose(cat, before, key, rowWujuh(k, pk?.here ?? null)[i], pk ? pk.here[0] : k.wujuh[0].wajh);
  tourSays = says(cat, before, after, key);
  tour = { ...tour, pressed: true };
  await setExplicit(TOUR_RAWI, after);
  if (!tour) return;
  renderTour();
  live.textContent = [...tourEl.querySelectorAll("h2, .says")].map((x) => x.textContent).join(" ");
  tourEl.querySelector<HTMLElement>(`[data-key="${key}"][data-w="${i}"]`)?.focus({ preventScroll: true });
}
/** The first opening is over, or left: what it set for its steps is put back. */
function leaveTour() {
  const was = tourKept;
  if (!tour || !was) return;
  tour = tourKept = null;
  for (const [all, mine] of [[choices, was.choices], [atStop, was.atStop]] as const)
    if (mine) (all as Record<string, typeof mine>)[TOUR_RAWI] = mine; else delete all[TOUR_RAWI];
  Object.assign(settings, { free: was.free, flow: was.flow });
  zoom = was.zoom; marks.checked = was.marks; hlBox.checked = was.highlight; cmpRawi = was.cmp; showCmp = false; held = null;
  delete document.body.dataset.tour;
  delete tourEl.dataset.at;
  tourEl.innerHTML = "";
  showRawi();
  setMargin(margin);
}
/** Its end: the reader chosen in step 1, on al-Fātiḥah; asked for again, on the page he was on. */
async function finishTour() {
  const chosen = tour?.rawi, was = tourKept;
  if (!chosen || !was) return;
  leaveTour();
  rawiSel.value = was.rawi;
  const then = stateHash, page = was.replay ? was.page : allPages[0], ok = await canRead(chosen, page);
  if (stateHash !== then) return;   // (a link was followed meanwhile)
  if (ok) {
    rawiSel.value = chosen;
    if (cmpRawi === chosen) cmpRawi = null;
  }
  pageIn.value = String(page);
  goTo = { page: +pageIn.value };
  showRawi();
  await draw();
  (column() ? tabOf(margin.tab) : rawiBtn).focus({ preventScroll: true });
}
tourEl.addEventListener("click", (e) => {
  const b = (e.target as Element).closest<HTMLElement>("button");
  if (!b || !tour || b.getAttribute("aria-disabled") === "true" && b.dataset.key === undefined) return;
  const again = (of: string) => void showStep(false).then(() => tourEl.querySelector<HTMLElement>(of)?.focus({ preventScroll: true }));
  if (b.dataset.lang !== undefined) { void switchLang(b.dataset.lang as Lang); return; }
  if (b.dataset.rawi !== undefined) { tour = { ...tour, rawi: b.dataset.rawi }; again(`[data-rawi="${tour.rawi}"]`); return; }
  if (b.dataset.key !== undefined) { void pressTour(b); return; }
  const to = b.dataset.tour;
  if (to === "mine" || to === "other") { tour = { ...tour, other: to === "other" }; again(`[data-tour="${to}"]`); }
  else if (to === "finish") void finishTour();
  else if (to === "next" || to === "skip" || to === "word") tourMove(to);
});
tourEl.addEventListener("keydown", (e) => {
  const at = e.target as HTMLElement;
  if (at.closest(".rw")) { tableKeys(tourEl, e); return; }
  // a radio group: the arrows move and choose
  const group = at.closest("[role=radiogroup]");
  const key = across(e.key), d = key === "ArrowDown" || key === "ArrowRight" ? 1 : key === "ArrowUp" || key === "ArrowLeft" ? -1 : 0;
  if (!group || !d) return;
  e.preventDefault();
  const all = [...group.querySelectorAll<HTMLButtonElement>("button")], to = all[(all.indexOf(at as HTMLButtonElement) + d + all.length) % all.length];
  to.focus();
  to.click();
});
// step 2: the ringed word answers a tap
main.addEventListener("click", (e) => { if (tour?.at === "word" && wordAt(e.clientX, e.clientY)?.slot === TOUR_WORD) tourMove("word"); });

// --- the page colour (Settings), and the screen kept awake while reading by touch -----------------------------------
for (const b of document.querySelectorAll<HTMLButtonElement>("[data-colour]")) b.addEventListener("click", () => {
  colour = b.dataset.colour as PageColour;
  applyTheme();
  draw();
});
deviceDark.addEventListener("change", () => { if (colour === "auto") { applyTheme(); draw(); } });
const wake = wakeKeeper(browserWake());
addEventListener("pointerdown", (e) => { if (e.pointerType === "touch") wake.touch(); }, true);
document.addEventListener("visibilitychange", () => wake.visibility());

// the app's own notes (F24's, the pages shown): over the foot line, or at the column's foot (index.html #footnotes)
/** F24: the sentence (HTML, escaped) naming the reading shown in place of the one a link asked for; null clears it. */
function showLinkNote(html: string | null) {
  const was = linkNote.hidden ? "" : $("linknote-text").textContent;
  $("linknote-text").innerHTML = html ?? "";
  linkNote.hidden = html === null;
  const now = html === null ? "" : $("linknote-text").textContent!;
  if (now !== was) noteLive.textContent = now;
}
/** A note dismissed by the keys: the focus to the page's words. */
function noteGone(e: Event) { if ((e.currentTarget as HTMLElement).matches(":focus-visible")) (wordStops() ?? main).focus({ preventScroll: true }); }
$("linknote-x").addEventListener("click", (e) => { noteGone(e); showLinkNote(null); });
linkNote.addEventListener("click", (e) => {
  if (!(e.target as Element).closest("[data-own]")) return;
  lent.back();
  leftOut.delete(rawiSel.value);
  why = null;
  showLinkNote(null);
  void draw();
});

/** An arrow key as a control laid out in the interface's direction takes it: right to left, ← is onward. The page's own
 *  arrows (a turn) are the muṣḥaf's in both. */
const across = (key: string) => (!isArabic() ? key : key === "ArrowLeft" ? "ArrowRight" : key === "ArrowRight" ? "ArrowLeft" : key);

// --- the rāwī picker (F5): the twenty under their qāriʾ, two a row, the seven then the three ---------------------

let pickMode: "read" | "compare" = "read";
/** Who is read, in the foot line, the column's head and the Reader tab; comparing, the switch between the two. */
function showRawi() {
  const id = rawiSel.value;
  let r = RAWI.get(id), c = cmpRawi ? RAWI.get(cmpRawi) : null;
  // two readings of one rāwī side by side: his own is named by what it is read by, too, and the switch between them by
  // that alone (their seals are the rāwī's)
  const twin = r && c && rawiOf(r.id) === rawiOf(c.id) ? beside.tree?.besides.find((x) => x.id === r!.id || x.id === c!.id) : undefined;
  if (twin && r && c) { if (r.id === twin.of) r = ownEntry(r, twin); else c = ownEntry(c, twin); }
  const own = r?.label ?? id, full = r?.full ?? own;
  $("foot-seal").innerHTML = $("mtab-seal").innerHTML = seal(id, true);
  $("foot-name").textContent = own;
  $("mtab-name").textContent = RAWI.get(rawiOf(id))?.label ?? own;   // (the tabs are narrow, and the switch in the choices says the rest)
  nameRawiButton();
  $("who-seals").innerHTML = seal(id, true) + (c ? seal(c.id, false) : "");
  $("who-name").textContent = c ? t("{0} and {1}", own, c.label) : full;
  $("who-ar").textContent = r?.ar ?? "";
  $("who-ar").hidden = isArabic() || !!c;   // (the name is Arabic already)
  $("who-one").hidden = !c;
  document.body.classList.toggle("comparing", cmpRawi !== null);
  $("cmp-open-label").textContent = c ? t("Change the compared reader") : t("Compare with another reader");
  // the switch: the short names where they tell the two apart (the two al-Dūrīs need their qāriʾ), the full name to a
  // screen reader
  const short = !!r && !!c && r.en !== c.en;
  for (const [b, x, on] of [[cmpA, r, !showCmp], [cmpB, c, showCmp]] as const) {
    b.innerHTML = x ? `${seal(x.id, on)}<span class="nm">${esc(twin ? named(x.id === twin.of ? twin.base : twin.name) : short ? x.en : x.label)}</span>` : "";
    const seen = b.querySelector(".nm")?.textContent ?? "", full = x?.full ?? "";
    b.setAttribute("aria-label", full.includes(seen) ? full : `${seen}${t(", ")}${full}`);
    b.setAttribute("aria-pressed", String(on));
  }
  const k = $("key-cmp");
  k.hidden = !c;
  if (c) k.textContent = t("Comparing {0} with {1}: the words the two read differently are shaded. The other marks show where each differs from Ḥafṣ.", r?.label ?? "", c.label);
}
/** The foot line's rāwī button is named by what it shows, then by what it does. */
function nameRawiButton() {
  rawiBtn.setAttribute("aria-label", t("Rāwī: {0}. Change", ["foot-name", "foot-place"].map((id) => $(id).textContent).filter(Boolean).join(" ")));
}
/** The other rāwī of the same qāriʾ. */
const sibling = (id: string) => site.ruwat.find((x) => x.qari === RAWI.get(id)?.qari && x.id !== rawiOf(id))?.id ?? null;

/** The Reader pane's names, to read by one or to compare with one. */
function fillPicker(mode: "read" | "compare") {
  pickMode = mode;
  $("pane-reader").dataset.mode = mode;
  cmpBtn.hidden = mode === "compare";
  $("cmp-cancel").hidden = mode !== "compare";
  const own = rawiSel.value, of = rawiOf(own);
  // compare: the current comparison, else the other rāwī of the same qāriʾ, is where the focus starts
  const mark = mode === "read" ? own : cmpRawi ?? sibling(own);
  $("rawi-h").textContent = mode === "read" ? t("Rāwī") : t("Compare with");
  $("rawi-sub").textContent = mode === "read" ? "" : t("A second reading of this page, beside yours");
  const hafs = RAWI.get("hafs");
  // first, as shortcuts: the rāwī's other reading where his has one, and Ḥafṣ when comparing anyone else
  const others = (ways()?.besides ?? []).filter((b) => b.of === of).map((b) => ({ id: own === of ? b.id : of, b }));
  const twins = others.map(({ id, b }) => ({ id, full: (id === of ? ownEntry(RAWI.get(of)!, b) : RAWI.get(id)!).full }));
  const first = [...twins, ...(of !== "hafs" && hafs ? [{ id: "hafs", full: hafs.full }] : [])].filter((x) => x.id !== own && x.id !== cmpRawi);
  const shortcut = mode === "compare"
    ? first.map((x) => `<div class="shortcut"><button data-rawi="${x.id}">${t("Compare with {0}", esc(x.full))}</button></div>`).join("") : "";
  $("rawi-body").innerHTML = shortcut + readerTable(mode, own, rawiOf(mark!));
}
/** The twenty under their qāriʾ, for the Reader tab and the first opening: `own` the one read, `mark` the one the focus
 *  starts on. */
function readerTable(mode: "read" | "compare", own: string, mark: string): string {
  // a cell: the seal (filled where he is the one read) and the name, the seal on the right as the table runs
  const btn = (r: RawiEntry) => {
    const off = mode === "compare" && r.id === own, has = ruwat.includes(r.id);
    // (one button a rāwī: it is the pressed one for each of his readings)
    const cur = mode === "read" ? r.id === rawiOf(own) : r.id === cmpRawi;
    // (a name that cannot be chosen says so under it)
    const note = off || !has ? t("reading") : "";
    return `<button class="rw" data-rawi="${r.id}" tabindex="${r.id === mark ? 0 : -1}" aria-label="${esc(r.full)}${off ? t(", the reading shown") : ""}"` +
      `${cur ? ` aria-current="true"` : ""}${off || !has ? ` aria-disabled="true"` : ""}>` +
      `${seal(r.id, r.id === rawiOf(own))}<span class="nm" dir="auto">${esc(r.en)}${note ? `<small>${note}</small>` : ""}</span></button>`;
  };
  const group = (g: RawiEntry["group"], title: string, poem: string) => {
    const rs = ruwatSaid.filter((r) => r.group === g);
    const rows: string[] = [];
    for (let i = 0; i < rs.length; i += 2) {
      const imam = IMAMS.find((x) => x.qari === rs[i].qari);
      rows.push(`<div class="qrow" role="group" aria-label="${esc(rs[i].qariEn)}" dir="rtl"><span class="imam" aria-hidden="true">${imam ? glyph(imam.letter, 1200) : ""}<span dir="auto">${esc(rs[i].qariEn)}</span></span>` +
        `${btn(rs[i])}${rs[i + 1] ? btn(rs[i + 1]) : ""}</div>`);
    }
    return `<h3><span>${title}</span><span>${poem}</span></h3>` + rows.join("");
  };
  return group("seven", t("The seven"), t("al-Shāṭibiyyah")) + group("three", t("The three"), t("al-Durrah"));
}
/** The Reader pane opened on the names, the focus on the one that stands. */
function openPicker(mode: "read" | "compare", from: HTMLElement) {
  if (from !== cmpBtn) openFrom(from, "reader");
  fillPicker(mode);
  $("rawi-body").querySelector<HTMLElement>(`.rw[tabindex="0"]`)?.focus();
}
/** "Compare with" put off: the Reader pane is for choosing who is read again. */
function cancelCompare() {
  fillPicker("read");
  cmpBtn.focus();
}
$("cmp-cancel").addEventListener("click", cancelCompare);
rawiBtn.addEventListener("click", () => openPicker("read", rawiBtn));
cmpBtn.addEventListener("click", () => openPicker("compare", cmpBtn));
$("rawi-body").addEventListener("click", (e) => {
  const b = (e.target as Element).closest<HTMLButtonElement>("button[data-rawi]");
  if (!b || b.getAttribute("aria-disabled") === "true") return;
  const id = b.dataset.rawi!;
  if (pickMode === "read") { shut(); void setRawi(id === rawiOf(rawiSel.value) ? rawiSel.value : id).then(() => { if (inMargin() === "reader") fillPicker("read"); }); return; }
  shut();
  fillPicker("read");
  void canRead(id).then((ok) => {
    if (!ok) return;
    cmpRawi = id;
    showCmp = false;
    showRawi();
    draw();
    // (in the column the margin stays: on to what the two read differently)
    if (column()) { setMargin(mg.openTab(margin, "choices", true)); $("mtab-choices").focus(); }
  });
});
/** Arrow keys move in the table of names (two a row, right to left whatever the interface); Enter or Space chooses (the
 *  button's own click). */
function tableKeys(box: HTMLElement, e: KeyboardEvent) {
  const all = [...box.querySelectorAll<HTMLButtonElement>(".rw")];
  const i = all.indexOf(document.activeElement as HTMLButtonElement);
  if (i < 0) return;
  const key = e.key, d = { ArrowRight: -1, ArrowLeft: 1, ArrowUp: -2, ArrowDown: 2, Home: -i, End: all.length - 1 - i }[key];
  if (d === undefined) return;
  e.preventDefault();
  // left / right stay within the row's pair
  if ((key === "ArrowRight" && i % 2 === 0) || (key === "ArrowLeft" && i % 2 === 1)) return;
  const j = Math.min(all.length - 1, Math.max(0, i + d));
  all[i].tabIndex = -1;
  all[j].tabIndex = 0;
  all[j].focus();
}
$("rawi-body").addEventListener("keydown", (e) => tableKeys($("rawi-body"), e));
for (const b of [cmpDone, $("who-one")]) b.addEventListener("click", () => { cmpRawi = null; showCmp = false; showRawi(); draw(); });
$("mclose").addEventListener("click", shut);
$("tour-again").addEventListener("click", () => { enterTour(true); void showStep(true); });
for (const b of document.querySelectorAll<HTMLButtonElement>("[data-turn]")) b.addEventListener("click", () => step(+b.dataset.turn! as Turn));
for (const [b, v] of [[cmpA, false], [cmpB, true]] as const) b.addEventListener("click", () => { if (showCmp === v) return; turner.cancel(); showCmp = v; showRawi(); if (scrolling()) { void draw(); return; } paint(); noteDrawn(); renderKey(); announce(shown()); prepareAround(); });

// --- Go to (F6, F7): a sūrah (and an āyah in the rāwī's own numbering), a juzʾ, a page --------------------------

const gq = $<HTMLInputElement>("goto-q"), gAyah = $<HTMLInputElement>("goto-ayah"), gMsg = $("goto-msg"), gList = $("goto-list");
const gPage = $<HTMLInputElement>("goto-page"), gRange = $<HTMLInputElement>("goto-range");
const tabs = ["surah", "juz", "page", "marks"] as const;
type Tab = (typeof tabs)[number];
let gotoTab: Tab = "surah";
function setTab(tab: Tab, focus = false) {
  gotoTab = tab;
  for (const x of tabs) {
    const b = $(`tab-${x}`);
    b.setAttribute("aria-selected", String(x === tab));
    b.tabIndex = x === tab ? 0 : -1;
    $(`gp-${x}`).hidden = x !== tab;
  }
  if (focus) $(`tab-${tab}`).focus();
}
for (const x of tabs) $(`tab-${x}`).addEventListener("click", () => setTab(x));
// the tabs: ← → move between them (and never turn the page)
$("goto").querySelector(".tabs")!.addEventListener("keydown", (e) => {
  const k = across((e as KeyboardEvent).key), i = tabs.indexOf(gotoTab);
  const n = tabs.length, j = k === "ArrowRight" ? (i + 1) % n : k === "ArrowLeft" ? (i + n - 1) % n : k === "Home" ? 0 : k === "End" ? n - 1 : -1;
  if (j < 0) return;
  e.preventDefault();
  setTab(tabs[j], true);
});

function countNote(rawi: string) {
  const a = numberingOf(rawi), name = NAMES[rawi] ?? rawi;
  $("goto-count").textContent = !a ? "" : a.ruling === false
    ? t("Āyah numbers follow {0}, Ḥafṣ’s count: {1}’s own count has no ruling yet.", term(a.name), name)
    : t("Āyah numbers follow {0}’s count, {1}.", name, term(a.name));
}
/** The page an āyah starts on in the rāwī's own numbering, once his index is in. */
const pageOfAyah = (n: number, a: number): number | null => {
  const ix = ayahNow.get(numberingOf(rawiSel.value)?.file ?? "");
  return ix ? ayahPage(ix, n, a) : null;
};
/** The page a word is on, near enough for a list: its āyah's, by Ḥafṣ's index (a slot is numbered as he counts). */
const pageNear = (slot: string): number | null => {
  const ix = ayahNow.get(site.ayat?.hafs?.file ?? ""), [s, a] = slot.split(":").map(Number);
  return ix ? ayahPage(ix, s, a) : null;
};
/** The indexes the lists take their pages from. */
async function needIndexes() {
  for (const rawi of new Set([rawiSel.value, "hafs"])) {
    const file = numberingOf(rawi)?.file;
    if (file && !ayahNow.has(file)) await ayahIndexOf(rawi)?.then((got) => ayahNow.set(file, got), () => {});
  }
}
/** Ḥafṣ's numbers beside the rāwī's own, once his index is in; empty where he counts as Ḥafṣ does. */
const hafsHere = (): HafsAyat => hafsNow.get(numberingOf(rawiSel.value)?.file ?? "") ?? {};
/** "Ḥafṣ 255", or "Ḥafṣ 1–2" for an āyah that is more than one of his. */
const hafsSaid = ([a, b]: readonly [number, number]) => t("Ḥafṣ {0}", a === b ? num(a) : `${num(a)}–${num(b)}`);
/** An āyah found by Ḥafṣ's number, in a list: its number in the rāwī's own count, and Ḥafṣ's beside it where that is another. */
function ayahSaid(surah: number, hafs: number): string {
  if (numberingOf(rawiSel.value)?.count === site.ayat?.hafs?.count) return num(hafs);
  const own = hafsNow.has(numberingOf(rawiSel.value)?.file ?? "") ? ownOf(hafsHere(), surah, hafs) : null;
  return own === null ? hafsSaid([hafs, hafs]) : own === hafs ? num(hafs) : `${num(own)} · ${hafsSaid([hafs, hafs])}`;
}
/** A number asked for that Ḥafṣ gives to another āyah than the rāwī does: his is offered under the rāwī's own. */
const HAFS_ROWS = 3;
function hafsRow(s: Site["surahs"][number], ayah: number): string {
  const own = ownOf(hafsHere(), s.n, ayah), slot = `${s.n}:${ayah}:1`, page = pageNear(slot);
  if (own === null || own === ayah || page === null) return "";
  const name = isArabic() ? s.name ?? "" : s.en ?? "", said = `${num(own)} · ${hafsSaid([ayah, ayah])}`;
  return `<li><button data-hit="${slot}"><span class="no"></span><span class="sa" lang="ar" dir="rtl">${esc(s.name ?? "")}</span>` +
    `<span class="se">${esc(isArabic() ? said : `${name} ${said}`)}</span><span class="sp">${t("p. {0}", page)}</span></button></li>`;
}
/** What is said of an āyah the rāwī's count does not have. */
const countSaid = (s: Site["surahs"][number], total: number) => {
  const who = NAMES[rawiSel.value] ?? rawiSel.value;
  return t("{0} has {1} āyāt in {2}’s count: choose 1 to {3}.", surahSaid(s), total, who, total);
};
function renderSurahList() {
  const here = surahAt(+pageIn.value), { ayah } = splitQuery(gq.value);
  const ss = matchSurahs(site.surahs, gq.value), hits = hitsHtml(gq.value);
  const near = (s: Site["surahs"][number]) => (ayah !== null && ss.length <= HAFS_ROWS ? hafsRow(s, ayah) : ""), ix = ayahNow.get(numberingOf(rawiSel.value)?.file ?? "");
  gList.innerHTML = ss.map((s) => {
    // his count has no āyah of that number: where Ḥafṣ's has, his is offered alone; else the sūrah's count is said
    const other = near(s), total = ayah !== null ? noSuchAyah(ix, s.n, ayah) : null;
    if (total !== null) return other || `<li class="empty" data-none="${s.n}">${esc(countSaid(s, total))}</li>`;
    const page = (ayah !== null && pageOfAyah(s.n, ayah)) || s.page, his = ayah !== null ? hafsOf(hafsHere(), s.n, ayah) : null;
    const asked = ayah !== null ? `${num(ayah)}${his ? ` · ${hafsSaid(his)}` : ""}` : "", name = `${(isArabic() ? s.name : s.en) ?? ""}${asked && ` ${asked}`}`;
    // (in Arabic the name is already there: beside it only the āyah asked for)
    const beside = isArabic() ? asked : name;
    return `<li><button data-surah="${s.n}"${s.n === here ? ` aria-current="true"` : ""}>` +
      `<span class="no">${num(s.n)}</span><span class="sa" lang="ar" dir="rtl">${esc(s.name ?? "")}</span>` +
      `<span class="se">${esc(beside)}${s.n === here && ayah === null ? ` <span class="here">${t("you are here")}</span>` : ""}</span><span class="sp">${t("p. {0}", page)}</span></button></li>${other}`;
  }).join("") + hits || `<li class="empty">${t("No sūrah matches “{0}”.", esc(gq.value.trim()))}</li>`;
}

/** The text to search (src/search.ts), fetched when words are first typed. */
let searchIn: SearchText | null = null, searchLoad: Promise<void> | null = null, searchFailed = false;
/** The āyāt that hold what is typed in Arabic, under the sūrahs of that name. */
function hitsHtml(q: string): string {
  const file = index.more.search?.file;
  if (!file || !searchable(q)) return "";
  const head = (s: string) => `<li class="lh">${s}</li>`;
  if (!searchIn) {
    if (searchFailed) { searchFailed = false; return head(t("The text to search could not be loaded. Check the connection and type again.")); }
    searchLoad ??= json<SearchText>(file).then((x) => { searchIn = x; }, () => { searchFailed = true; })
      .then(() => { searchLoad = null; renderSurahList(); });
    return head(t("Looking in the text…"));
  }
  const { hits, total, near } = search(searchIn, q);
  if (!total) return head(t("No āyah has these words."));
  return head(`${near ? t("Āyāt with words near these: {0}", total) : t("Āyāt with these words: {0}", total)}${total > hits.length ? ` · ${t("the first {0} are listed", hits.length)}` : ""}`) +
    hits.map((h) => {
      const [a, b, c] = snippet(h), s = surahName(h.surah), slot = `${h.surah}:${h.ayah}:1`, page = pageNear(slot);
      return `<li><button class="hit" data-hit="${slot}"><span class="ht" lang="ar" dir="rtl">${esc(a)}<b>${esc(b)}</b>${esc(c)}</span>` +
        `<span class="hr"><span>${esc(isArabic() ? s?.name ?? "" : s?.en ?? "")} ${ayahSaid(h.surah, h.ayah)}</span>${page ? `<span class="sp">${t("p. {0}", page)}</span>` : ""}</span></button></li>`;
    }).join("");
}

/** The juzʾ whose quarters are listed under the thirty. */
let quartersOf = 1;
function renderJuz() {
  const here = juzOf(+pageIn.value), shownQuarters = quartersShown();
  const starts = shownQuarters ? juzStartPages(shownQuarters) : site.juzStart ?? Array.from({ length: 30 }, (_, i) => (site.juz?.indexOf(i + 1) ?? -1) + 1);
  $("goto-juz").innerHTML = starts.map((p, i) =>
    `<button data-page="${p}"${i + 1 === here ? ` aria-current="true"` : ""} aria-label="${t("Juzʾ {0}, page {1}", i + 1, p)}${i + 1 === here ? `, ${t("you are here")}` : ""}">${num(i + 1)}</button>`).join("");
  // under them: the Indo-Pak divisions' four parts of one juzʾ, for every rāwī; else the quarters of its two aḥzāb, for a rāwī
  // whose print divides them so
  const box = $("goto-hizb"), q = !shownQuarters && site.hizb?.ruwat.includes(rawiOf(rawiSel.value)) ? site.hizb : null, at = quarterOn(site.hizb, rawiSel.value, +pageIn.value);
  box.hidden = !q && !shownQuarters;
  const head = () => `<div class="qh"><button data-qj="-1" aria-label="${t("The juzʾ before")}"${quartersOf === 1 ? " disabled" : ""}>‹</button><b>${t("Quarters of juzʾ {0}", quartersOf)}</b>` +
    `<button data-qj="1" aria-label="${t("The juzʾ after")}"${quartersOf === 30 ? " disabled" : ""}>›</button></div><div class="quarters">`;
  if (shownQuarters) {
    box.innerHTML = head() + partList(shownQuarters, quartersOf, +pageIn.value).map((x) =>
      `<button data-slot="${x.slot}"${x.current ? ` aria-current="true"` : ""} aria-label="${esc(`${x.word}, ${t("Juzʾ {0}, page {1}", quartersOf, x.page)}`)}">` +
        `<span class="ar" lang="ar" dir="rtl">${esc(x.word)}</span><small>${t("p. {0}", x.page)}</small></button>`).join("") + `</div>`;
    return;
  }
  if (!q) return;
  const names = ["", t("quarter"), t("half"), t("three quarters")];
  box.innerHTML = head() +
    Array.from({ length: 8 }, (_, k) => {
      const x = quarter((quartersOf - 1) * 8 + k);
      return `<button data-slot="${q.slots[x.i]}"${at?.i === x.i ? ` aria-current="true"` : ""} aria-label="${esc(`${t("Ḥizb {0}", x.hizb)}${x.part ? `, ${names[x.part]}` : ""}, ${t("page {0}", q.pages[x.i])}`)}">` +
        `<span>${x.part ? names[x.part] : t("Ḥizb {0}", x.hizb)}</span><small>${t("p. {0}", q.pages[x.i])}</small></button>`;
    }).join("") + `</div>`;
}

// --- the bookmarks (src/bookmarks.ts): the page's own, an āyah's from its word card, and their list in Go to --------------

let bookmarks = readBookmarks(kept(BOOKMARK_STORE));
let marksOf: "all" | "one" = "all";
let marksUndo: Bookmark[] | null = null;
/** The bookmarks changed: kept, and the pages (their heads have the ribbon) and the list drawn again. */
function setBookmarks(to: Bookmark[]) {
  bookmarks = to;
  try { localStorage.setItem(BOOKMARK_STORE, JSON.stringify(bookmarks)); } catch { /* private mode: for this visit */ }
  for (const k of spreads.keys()) spreads.get(k)!.secs = null;
  paint();
  renderMarks();
}
/** The bookmark of the page read: by its first word. */
function pageMark(): Bookmark | null {
  const own = current[0], first = own && ayatOf(own.view)[0];
  return first?.slots.length ? { rawi: own.rawi, slot: first.slots[0], of: "page", surah: first.surah, ayah: first.ayah, at: Date.now() } : null;
}
const markPlace = (b: Bookmark) => {
  const s = surahName(b.surah), name = `${(isArabic() ? s?.name : s?.en) ?? ""}${b.ayah !== null ? ` ${num(b.ayah)}` : ""}`;
  return b.of === "page" ? t("Page from {0}", name) : name;
};
let marksShown: Bookmark[] = [];
function renderMarks() {
  const own = rawiSel.value, p = pageMark(), on = !!p && bookmarks.some((b) => sameMark(b, p));
  const button = $<HTMLButtonElement>("mark-page");
  button.disabled = !p;
  button.setAttribute("aria-pressed", String(on));
  button.textContent = on ? t("Page {0} is bookmarked: remove", +pageIn.value) : t("Bookmark page {0}", +pageIn.value);
  const many = new Set(bookmarks.map((b) => b.rawi)).size > 1 || bookmarks.some((b) => b.rawi !== own);
  $("marks-whose").hidden = !many;
  if (!many) marksOf = "all";
  $("marks-one").textContent = NAMES[own] ?? own;
  for (const b of document.querySelectorAll<HTMLElement>("[data-whose]")) b.setAttribute("aria-pressed", String(b.dataset.whose === marksOf));
  $("marks-msg").innerHTML = marksUndo ? `${t("Bookmark removed.")} <button class="link" data-marks-undo>${t("Undo")}</button>` : "";
  marksShown = listed(bookmarks, "newest", marksOf === "one" ? own : null);
  $("marks-list").innerHTML = marksShown.map((b, i) => {
    const page = pageNear(b.slot);
    return `<li class="bm"><button data-bm="${i}"><span class="sa" lang="ar" dir="rtl">${esc(surahName(b.surah)?.name ?? "")}</span>` +
      `<span class="se"><b>${esc(markPlace(b))}</b><small>${esc(NAMES[here(b.rawi) ?? b.rawi] ?? b.rawi)}</small></span>${page ? `<span class="sp">${t("p. {0}", page)}</span>` : ""}</button>` +
      `<button class="x" data-bm-x="${i}" aria-label="${esc(t("Remove the bookmark {0}", markPlace(b)))}">${CLOSE_ICON}</button></li>`;
  }).join("") || `<li class="empty">${t("No bookmarks yet. Bookmark a page here, or an āyah from the card of any of its words (press a word and hold).")}</li>`;
}
$("mark-page").addEventListener("click", () => { const p = pageMark(); marksUndo = null; if (p) setBookmarks(toggled(bookmarks, p)); });
$("marks-whose").addEventListener("click", (e) => { const b = (e.target as Element).closest<HTMLElement>("[data-whose]"); if (b) { marksOf = b.dataset.whose as typeof marksOf; renderMarks(); } });
/** A list's `i`th control after one was taken from it or put back: that one, else the last, else `other`. */
function focusAt(box: HTMLElement, selector: string, i: number, other: string) {
  const all = box.querySelectorAll<HTMLElement>(selector);
  (all[i] ?? all[all.length - 1] ?? box.querySelector<HTMLElement>(other))?.focus({ preventScroll: true });
}
/** Where in the list the bookmark last removed stood. */
let removedAt = 0;
$("marks-msg").addEventListener("click", (e) => {
  if (!(e.target as Element).closest("[data-marks-undo]") || !marksUndo) return;
  const was = marksUndo;
  marksUndo = null;
  setBookmarks(was);
  focusAt($("gp-marks"), "#marks-list [data-bm]", removedAt, "#mark-page");
});
$("marks-list").addEventListener("click", (e) => {
  const b = (e.target as Element).closest<HTMLButtonElement>("button"), i = +(b?.dataset.bm ?? b?.dataset.bmX ?? -1), m = marksShown[i];
  if (!b || !m) return;
  if (b.dataset.bmX !== undefined) {
    marksUndo = bookmarks;
    setBookmarks(bookmarks.filter((x) => !sameMark(x, m)));
    removedAt = i;
    focusAt($("gp-marks"), "#marks-list [data-bm-x]", i, "#mark-page");
    return;
  }
  leaveGoto();
  const of = here(m.rawi);
  if (of) void openPlace(of, m.slot, m.of === "ayah");
});

/** What of the Go to pane follows the page read and the rāwī, as it comes up and as they change under it (`turned`: the
 *  page or the rāwī did). A field in hand, a search and what it found, and where a list is scrolled to stay as they are. */
function followGoto(turned: boolean) {
  const scrolled = [gotoEl, ...gotoEl.querySelectorAll<HTMLElement>("*")].filter((e) => e.scrollTop).map((e) => [e, e.scrollTop] as const);
  const last = allPages[allPages.length - 1];
  countNote(rawiSel.value);
  if (!gq.value) renderSurahList();
  const parts = quartersShown();
  if (turned) quartersOf = (parts ? partOn(parts, +pageIn.value)?.juz : quarterOn(site.hizb, rawiSel.value, +pageIn.value)?.juz) ?? juzOf(+pageIn.value) ?? 1;
  renderJuz();
  renderMarks();
  mg.followFields([gPage, gRange], document.activeElement, pageIn.value, last);
  $("goto-range-max").textContent = num(last);
  $("goto-page-label").textContent = t("Page, {0} to {1}", layout.first, last);
  for (const [e, y] of scrolled) e.scrollTop = y;
}
/** The Go to pane as it comes up: the lists for the rāwī and the page read. */
function fillGoto() {
  gMsg.textContent = $("goto-page-msg").textContent = "";
  gAyah.removeAttribute("aria-invalid");
  gPage.removeAttribute("aria-invalid");
  marksUndo = null;
  followGoto(true);
  void needIndexes().then(() => { if (inMargin() === "goto") { renderSurahList(); renderMarks(); } });   // fetched now, used if an āyah is given
  if (gotoTab === "surah" && !gq.value) gList.querySelector<HTMLElement>("[aria-current=true]")?.scrollIntoView({ block: "nearest" });
}
for (const b of [gotoBtn, $("cmp-menu")]) b.addEventListener("click", () => { openFrom(b, "goto"); $(`tab-${gotoTab}`).focus({ preventScroll: true }); });

/** Go to is done with: the margin shut; in a column, which stays, the focus back to the page, for its keys. */
function leaveGoto() {
  shut();
  if (column()) main.focus({ preventScroll: true });
}

/** A sūrah chosen: its first page, or with an āyah the page that āyah starts on in the rāwī's own numbering. */
async function gotoSurah(n: number) {
  const s = site.surahs.find((x) => x.n === n);
  if (!s) return;
  const raw = gAyah.value.trim() || String(splitQuery(gq.value).ayah ?? "");
  if (!raw) { leaveGoto(); jump(s.page, null, `${n}:1:1`); return; }
  const a = Number(raw);
  let ix: AyahIndex | null = null;
  try { ix = await ayahIndexOf(rawiSel.value); } catch { /* below */ }
  if (!ix) { gMsg.textContent = t("The āyah numbers could not be loaded. Check the connection and try again."); return; }
  const total = ix[n - 1]?.length ?? 0;
  const page = Number.isInteger(a) ? ayahPage(ix, n, a) : null;
  if (page === null) {
    // never a silent jump: say what the range is
    gAyah.setAttribute("aria-invalid", "true");
    gMsg.textContent = countSaid(s, total);
    gAyah.focus();
    return;
  }
  leaveGoto();
  jump(page, { page, words: (v) => wordsOfAyah(v, n, a) });
}
gq.addEventListener("input", () => { gMsg.textContent = ""; renderSurahList(); gList.scrollTop = 0; });
gAyah.addEventListener("input", () => { gMsg.textContent = ""; gAyah.removeAttribute("aria-invalid"); });
// Enter in either field: the first sūrah listed
for (const el of [gq, gAyah]) el.addEventListener("keydown", (e) => {
  if (e.key !== "Enter") return;
  e.preventDefault();
  const first = gList.querySelector<HTMLButtonElement>("button");
  const none = gList.querySelector<HTMLElement>("[data-none]");
  if (first) first.click();
  else if (none) void gotoSurah(+none.dataset.none!);
  else gMsg.textContent = gq.value.trim() ? t("No sūrah matches: try its number or another spelling.") : t("Type a sūrah’s name or number.");
});
gList.addEventListener("click", (e) => {
  const b = (e.target as Element).closest<HTMLButtonElement>("button");
  if (b?.dataset.surah) void gotoSurah(+b.dataset.surah);
  else if (b?.dataset.hit) { leaveGoto(); void openPlace(rawiSel.value, b.dataset.hit, true); }
});
$("goto-juz").addEventListener("click", (e) => {
  const b = (e.target as Element).closest<HTMLButtonElement>("button[data-page]");
  if (!b) return;
  leaveGoto();
  // (the juzʾ's first word, where it is known: it can begin some way down the page)
  const parts = quartersShown(), q = parts ?? site.hizb;
  const page = +b.dataset.page!, i = [...$("goto-juz").children].indexOf(b) * (parts ? 4 : 8);
  jump(page, null, q?.pages[i] === page ? q.slots[i] : undefined);
});
$("goto-hizb").addEventListener("click", (e) => {
  const b = (e.target as Element).closest<HTMLButtonElement>("button");
  if (b?.dataset.qj) {
    quartersOf += +b.dataset.qj;
    renderJuz();
    ($("goto-hizb").querySelector<HTMLButtonElement>(`[data-qj="${b.dataset.qj}"]:not(:disabled)`) ?? $("goto-hizb").querySelector<HTMLButtonElement>("[data-qj]:not(:disabled)"))?.focus();
  } else if (b?.dataset.slot) { leaveGoto(); void openPlace(rawiSel.value, b.dataset.slot, true); }
});
// the juzʾ grid: arrows move among the thirty (five a row)
$("goto-juz").addEventListener("keydown", (e) => {
  const all = [...$("goto-juz").querySelectorAll<HTMLButtonElement>("button")];
  const i = all.indexOf(document.activeElement as HTMLButtonElement);
  const d = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -5, ArrowDown: 5 }[across(e.key)];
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
    $("goto-page-msg").textContent = gPage.value.trim() ? t("There is no page {0}: choose {1} to {2}.", num(gPage.value.trim()), layout.first, last) : t("There is no page there: choose {0} to {1}.", layout.first, last);
    gPage.focus();
    return;
  }
  leaveGoto();
  jump(p);
}
$("goto-go").addEventListener("click", gotoPage);
gPage.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); gotoPage(); } });

// --- Qurʾān words drawn by the page's shaper (the panel, the card) -------------------------------------

const wordSvgCache = new Map<string, string>();
/** A word of a page as a small inline SVG: as the page has it, with its signs. */
const itemSVG = (it: Extract<Item, { t: "word" }>, madd = false): string => wordSVG(drawnText(it), "qw", madd, it.thanks, script === "indopak" ? unreadOwn(drawnItem(it)) : []);
/** A word as a small inline SVG, shaped like the page (font map, dot letters as words carry them). `madd`, `zeros`: src/indopak.ts `Around`. */
function wordSVG(text: string | null | undefined, cls = "qw", madd = false, thanks = false, zeros: readonly number[] = []): string {
  if (!text) return "";
  const key = `${script}\u0000${cls}\u0000${madd}\u0000${thanks}\u0000${zeros}\u0000${text}`;
  if (wordSvgCache.has(key)) return wordSvgCache.get(key)!;
  // drawn in the script of the page, the word standing alone; a screen reader still gets the engine's own text
  const written = script !== "indopak" ? text : text.includes(" ") ? respellPhrase(text) : respell(text, { before: null, after: null, begins: true, stops: true, madd, zeros }).text;
  const { pieces: full, advance } = pieces(shaper, written), ps = thanks ? thanksSign(shaper, full) : full;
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
    `style="aspect-ratio:${(w / h).toFixed(3)}" role="img" lang="ar" aria-label="${esc(text)}" fill="currentColor">${out.join("")}</svg>`;
  wordSvgCache.set(key, svg);
  return svg;
}

// --- labels, straight from the catalogue -------------------------------------------------------------

// Only labels are shown: a key's `label` (and `sublabel`), a wajh's `labels` (ar, en), a farsh wajh's word. A key or wajh
// id is never visible text; a wajh the catalogue does not label (none today) shows its id.
/** A farsh wajh's feature named for the reader ("text +taqlil@3" → "taqlīl", labels.ts FEATURE_LABELS); "" for a bare
 *  text. Never the key itself: two wujūh with the same letters (12:19:8's imālah and taqlīl) differ by this. */
function featureLabel(w: string, cls: string): string {
  const f = farshFeature(w);
  if (!f) return "";
  const name = featureName(f) ?? "";
  return name ? ` <span${cls ? ` class="${cls}"` : ""}>${esc(name)}</span>` : "";
}
/** A wajh in running text: its English label (else Arabic), or the farsh word (and its feature). */
function wajhText(k: CatKey | undefined, w: string): string {
  if (k?.kind === "farsh") return wordSVG(farshText(w)) + featureLabel(w, "");
  const l = k?.labels?.[w];
  return l ? dataName(l) : esc(w);
}
/** A name the data has in both languages, as HTML: the interface's, the other where it has only one. */
const dataName = (l: { ar?: string | null; en?: string | null }): string =>
  ((isArabic() && l.ar) || !l.en ? `<span dir="rtl" lang="ar">${esc(l.ar ?? "")}</span>` : esc(l.en));
/** A key's name in running text: its label, or for a farsh key its word. */
function keyText(k: CatKey | undefined): string {
  if (!k) return t("An option");
  if (k.kind === "farsh") return `${wordSVG(k.word)} ${k.slot ? `<span class="where">${esc(said(placeOf(k)))}</span>` : ""}`;
  return `<span title="${esc(term(k.sublabel ?? ""))}">${k.label ? esc(cap(term(k.label))) : t("An option")}</span>`;
}
/** A key's cites (every wajh's), or one wajh's: one line, the pages of a book together. */
const citesOf = (k: CatKey, w?: string): string => citeLine(k.wujuh.filter((x) => w === undefined || x.wajh === w).flatMap((x) => x.cites));

// --- the shawāhid (src/shawahid.ts): the verse of a ruling, where the poems give one; else its pages ---------------------

/** The verses, fetched once the first page is up, or when a card first wants them; null where they could not be had (the pages
 *  stand in, and the next card or page asks again). */
let shawahid: Shawahid | null = null;
let shawahidLoad: Promise<void> | null = null, shawahidFailed = false;
function needShawahid() {
  if (shawahid || shawahidLoad) return;
  shawahidLoad = json<Shawahid>(index.more.shawahid.file).then((d) => {
    if (d.schema !== SHAWAHID_SCHEMA) throw new Error(`schema ${d.schema}`);
    shawahid = d;
  }).catch(() => { shawahidFailed = true; }).then(() => {
    if (selected && !card.hidden) openCard(selected);
    if (current[0]) renderPanel(current[0]);
    renderTour();
    shawahidLoad = null;   // (last: the card drawn above must not ask again at once)
  });
}
/** A ruling's pages, where they stand in for its verse: not while the verses are on their way. */
const inPlace = (cites: string) => (shawahid || shawahidFailed ? cites : "");
const citesHtml = (cites: string) => (inPlace(cites) ? `<div class="cites">${esc(saidCites(cites))}</div>` : "");
/** The verses as the poem is written, two halves each, right to left; numbered where there are several. `shown`: those the card has
 *  already, left out. */
function baytsHtml(s: Shahid, shown?: Set<string>): string {
  const all = baytsOf(shawahid!, s), vs = all.filter((v) => !shown?.has(`${s.poem} ${v.n}`));
  vs.forEach((v) => shown?.add(`${s.poem} ${v.n}`));
  return vs.length ? `<div class="bayts" dir="rtl" lang="ar">${vs.map((v) => `<p>${all.length > 1 ? `<span class="n">${arDigits(v.n)}</span>` : ""}<span>${esc(v.a)}</span> <span>${esc(v.b)}</span></p>`).join("")}</div>` : "";
}
const shahidHtml = (s: Shahid | null, cites: string, shown?: Set<string>, after = "") => {
  const line = s ? `<div class="cites">${esc(said(shahidLine(s)))}</div>` : citesHtml(cites);
  // (`after`: a button that stands on the cite's own line)
  const row = after ? `<div class="citerow">${line || "<span></span>"}${after}</div>` : line;
  return s ? `<div class="shahid">${baytsHtml(s, shown)}${row}</div>` : row;
};
/** The verse of an option, all its ways together. */
const keyShahid = (k: CatKey, rawi: string): Shahid | null => {
  if (k.kind === "farsh") return k.slot ? farshVerse(k.slot, rawi) : null;
  const [rule, slot] = k.key.split("@");
  return ruleVerse(rule, rawi, undefined, slot);
};
/** The verse of a ruling, and of a farsh word, for the reading shown: none where it is one of the options of its ways
 *  (src/beside.ts `verseReader`). */
const ruleVerse = (rule: string, rawi: string, wajh?: string, slot?: string | null): Shahid | null => {
  const of = verseReader(rawi, catalogues.get(rawi)?.relations?.ways, rule, slot);
  return shawahid && of ? shahidOf(shawahid, rule, of, wajh, slot) : null;
};
const farshVerse = (slot: string, rawi: string): Shahid | null => {
  const of = verseReader(rawi, catalogues.get(rawi)?.relations?.ways, "farsh", slot);
  return shawahid && of ? farshShahid(shawahid, slot, of) : null;
};
/** The options whose verses are unfolded, kept across redraws. */
const openVerses = new Set<string>();
/** An option's row names its verse; the verse itself unfolds. */
function rowShahid(k: CatKey, rawi: string): string {
  const s = keyShahid(k, rawi);
  if (!s) return citesHtml(citesOf(k));
  return `<details class="shahid" data-v="${esc(k.key)}"${openVerses.has(k.key) ? " open" : ""}><summary class="cites">${esc(said(shahidLine(s)))}</summary>${baytsHtml(s)}</details>`;
}
const keyOf = (rawi: string, key: string) => catalogues.get(rawi)?.keys.find((k) => k.key === key);

// --- the reading of the open page ----------------------------------------------------------------------

interface Reading {
  rawi: string;
  page: number;
  pack: Pack;
  view: PageView;
  /** The page's default view. */
  base: PageView;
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
  /** What is drawn: `view` with the madd signs put in (src/madd_reader.ts). */
  madd: MaddShown;
  /** The words drawn with a mark (a coloured letter or a bar): a tap on one opens its card (a phone). */
  marked?: Set<string>;
  /** The page's stops, read to sign the words a stop changes (src/stopmarks.ts). */
  rows?: Readonly<Record<string, StopRow>>;
  /** Of those, the words to sign (`wordsToMark`). */
  toSign?: ReadonlySet<string>;
  /** The words the rāwī compared reads otherwise. */
  differs?: ReadonlySet<string>;
  /** Of free text (src/free.ts), whose lines can be of more than one page: the readings of those pages. This one is then what is drawn:
   *  `view` its words, `page` the page they begin on. A word's own reading is `readingOf`'s. */
  parts?: Reading[];
  /** The reading compared with it, of the same words. */
  beside?: Reading;
  /** Where a printed page begins in it: the line, from 0. */
  begins?: { line: number; page: number }[];
  /** The printed page it ends on. */
  to?: number;
  /** CSS px to a px of its draw list. */
  px?: number;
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
  none?: true;
}
let current: Reading[] = [];
/** The readings of pages that a drawn one is made of: itself, but for free text. */
const partsOf = (r: Reading): Reading[] => r.parts ?? [r];
const holds = (v: PageView, slot: string) => v.lines.some((l) => l.type === "text" && l.items.some((it) => it.t === "word" && it.slot === slot));
/** The page's reading that has a word, of those a drawn one is made of. */
const readingOf = (r: Reading, slot: string): Reading => (r.parts ? r.parts.find((x) => holds(x.view, slot)) ?? r.parts[0] : r);
/** Whether a rāwī's page is on the screen, or some of it. */
const onScreen = (rawi: string, page: number) => surfaces().some(({ r }) => partsOf(r).some((x) => x.rawi === rawi && x.page === page));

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

const wordOf = (v: PageView, slot: string) => {
  const it = v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((x): x is Extract<Item, { t: "word" }> => x.t === "word" && x.slot === slot);
  return it && wordWithSajdah(it, v.rawi, settings.sajdahs);   // (drawn in the card as on the page)
};

async function read(rawi: string, page: number): Promise<Reading> {
  const got = await readingsOf(rawi).page(rawi, page);
  if (!got) throw new Error(`the readings have no page ${page} of ${rawi}`);
  const { pack, side } = got, cat = catalogues.get(rawi) ?? await loadCat(rawi), st0 = settled(rawi, cat);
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
    r.view = r.base;
    r.showing = "default";
  }
  r.madd = maddShown(r.view, side, new Set(r.stops?.on.keys()));
  return r;
}

/** The stops put in a reading: the setting's (Settings, "Stops"), and the one the reader asked for on it. Where the stop data
 *  cannot be had the page stays joined, and `none` says so. */
async function putStops(r: Reading, pack: Pack, choice: Choice) {
  const { rawi, page } = r, asked = stop && stop.rawi === rawi && stop.page === page ? stop : null;
  const set = stopSet(settings), signs = pageSigns();
  if (!asked && set === "joined") return;
  let got: Awaited<ReturnType<Readings["stops"]>>;
  try { got = await readingsOf(pack.rawi).stops(pack); }
  catch (e) {
    console.error(e);
    r.stops = { bundle: null, asked: null, on: new Map(), slots: new Set(), joined: new Map(), begun: false, left: new Map(), none: true };
    return;
  }
  const { bundle, page: rows } = got;
  const over = readOver && readOver.rawi === rawi && readOver.page === page ? readOver.slots : null;
  const signed = signs ? signs.put(r.view) : r.view;
  const wanted = stopsOf(pack, signed, rows, set, signs?.before(signed), (slot, row) => stopOf(rawi, slot, row))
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
/** The Indo-Pak divisions where they are the ones shown (src/edition.ts `divisions`), else null: the Madinah print's. */
const quartersShown = (): JuzQuarters | null => (settings.divisions === "indopak" ? site.juzQuarters ?? null : null);
/** The margin of a page beside its text as it is set, px: the quarters' words' column (the Indo-Pak divisions, for a text of
 *  `size` px with `white` px beside its lines; a printed page's where they are not given), and the rukūʿ marks'. */
const quarterColumn = (size = (PAGE_PX - 2 * MARGIN_PX) * shaper.upem / textWidth(layout.id, fitSel.value === "digitalkhatt"), white = MARGIN_PX) =>
  (quartersShown() ? quarterColumnFor(size, white) : 0);
// (with the quarters' words the two share the margin, a word set beside a stack)
const outerMargin = (quarters = quarterColumn()) => quarters + (rukuBox.checked ? (quarters ? RUKU_BESIDE : RUKU_MARGIN) : 0);
/** The juzʾ a page begins in, by the divisions shown. */
const juzOf = (page: number) => (quartersShown()?.juz ?? site.juz)?.[page - 1] ?? null;
/** A sūrah's name in the interface's language. */
const surahSaid = (s: Site["surahs"][number]) => (isArabic() ? s.name ?? s.en : s.en ?? s.name) ?? t("Sūrah {0}", s.n);

/** The pager's position, at once on a turn (before the page is read). */
function showPosition(page: number) {
  const ps = allPages, last = ps[ps.length - 1];
  pageIn.max = String(last);
  prev.disabled = settings.free && !scrolling() ? !!spot && !spot.prev : page === ps[0];
  next.disabled = settings.free && !scrolling() ? !!spot && !spot.next : page === last;
  const j = juzOf(page);
  showSurah(page, surahAt(page));
  // (Western digits in Arabic too, as the box beside it has them: a string is not converted)
  pageInfo.textContent = `${t("of {0}", String(last))}${j ? ` · ${t("Juzʾ {0}", String(j))}` : ""}`;
}

/** The sūrah named beside the page: in the foot line with the page, and over the column's pager. */
function showSurah(page: number, n: number) {
  const s = surahName(n), said = s ? surahSaid(s) : "";
  $("foot-place").textContent = t("{0} · page {1}", said, page);
  document.title = [said, t("p. {0}", page), NAMES[rawiSel.value] ?? rawiSel.value, t("Wujūh")].filter(Boolean).join(" · ");
  $("page-h").textContent = document.title;
  nameRawiButton();
  $("goto-at").textContent = t("page {0}", page);
  $("page-sura").textContent = said;
}

/** How the next page drawn comes in: `rise` after a jump; "" after a slide, which has brought it in already; from the
 *  side it is on for a click's turn on a wide screen. Read by the draw that the turn starts. */
let enter = "turn";

/** How the text is set on the screen now: "" before the first page, then the flow and whether it is free. */
let shownMode = "";
/** The words are to be drawn another way (turned or scrolled, the print's lines or free ones): nothing of the way before is kept. */
function setMode() {
  const mode = `${settings.flow}${settings.free ? " free" : ""}`;
  if (mode === shownMode) return;
  shownMode = mode;
  shownKey = drawnAs = "";
  spot = null;
  anchor = null;
  scroller.forget();
  const flow = scrolling();
  document.body.classList.toggle("flow", flow);
  document.body.classList.toggle("free", settings.free);
  main.classList.toggle("flow", flow);
  main.dataset.over = "";
  // (what is on screen stays, on top, until the first rows are made)
  if (flow && !strip.isConnected) {
    const old = document.createElement("div");
    old.className = "ghost";
    old.append(...main.childNodes);
    main.append(strip, bench, old);
  }
  heed();
}

async function draw() {
  setMode();
  const seq = ++drawSeq, to = goTo, free = settings.free;
  const come = to?.quiet ? "" : enter;
  enter = "turn";
  const rawi = rawiSel.value;
  const page = nearest(+pageIn.value || layout.first);
  pageIn.value = String(page);
  showPosition(page);
  saveState(page);
  if (scrolling()) { await drawScroll(seq, page, to); return; }
  const cmp = cmpRawi, who = `${rawi}|${cmp ?? ""}`;
  // free text: the line its screen begins on, where that is known without looking for a word
  const line = !free ? 0 : to && to.slot === undefined && !sought ? to.line ?? 0 : undefined;
  let key = `${who}|${page}.${line ?? ""}`;
  const turning = free ? !shownKey.startsWith(`${who}|`) || (!!to && !to.quiet) : key !== shownKey;
  // the page turned away from is kept, so that turning back is at once
  if (turning) keepDrawn();
  // a page drawn ahead is shown in this same task: no placeholder, no frame of the old page (one the reader stopped on is never ahead)
  const as = stop || readOver || line === undefined ? "" : keyFor(page, line);
  const ahead = as ? spreads.get(as) : undefined;
  // a page that takes a moment to read: a light placeholder in its place (not for a toggle on the same page)
  const wait = turning && !ahead ? setTimeout(() => { if (seq === drawSeq) placeholder(page); }, 120) : 0;
  try {
    // the rāwī's own reading first, the one compared with it second (on the right of a wide screen)
    let spread = ahead ?? (as && pending.has(as) ? await pending.get(as)! : null);
    if (!spread && free) spread = await screenAt(await placeFor(to, page));
    if (!spread) {
      const ruw = cmp ? [rawi, cmp] : [rawi], rs = await Promise.all(ruw.map((r) => read(r, page)));
      await Promise.all(ruw.map((r) => catalogues.get(r) ?? loadCat(r)));   // (for the marks' names)
      spread = { rs, secs: null, pitch: 0 };
    }
    if (seq !== drawSeq) return;
    goTo = null;
    clearTimeout(wait);
    const tl = performance.now();
    const rs = spread.rs;
    laidPitch = spread.pitch || layOut(rs);
    laidArea = areaKey();
    const tp = performance.now();
    // what is on screen is not also "ahead": a later relayout would change it under its key
    spreads.delete(as);
    current = rs;
    if (spread.at) {
      const first = firstSlot(rs[0].view.lines);
      spot = { at: spread.at, slot: to ? to.slot ?? first : spot?.slot ?? first, prev: spread.prev ?? null, next: spread.next ?? null };
      key = `${who}|${spot.at.page}.${spot.at.line}`;
      pageIn.value = String(rs[0].page);
      showPosition(rs[0].page);
    }
    const now = rs[0].page;
    if (leftOut.size || now !== page) saveState(now);   // (the link and the store hold the choice as it was admitted)
    storePlace(now);   // (now with the word the page begins with)
    paint(turning, come, spread.secs ?? undefined);
    shownKey = key;
    noteDrawn();
    showBeside(turning);
    // (the page is not kept waiting for its stops: the words they change are signed when they are in)
    void Promise.all(rs.map(readRows)).then((got) => {
      if (seq !== drawSeq || !got.some(Boolean)) return;
      for (const r of rs) signStops(r);
      paint();
      renderKey();
      if (selected && !card.hidden) openCard(selected);
    });
    prepareAround();
    timed(tl, tp, !!ahead);
    errorBox.replaceChildren();
  } catch (e) {
    clearTimeout(wait);
    if (seq === drawSeq) drawFailed(e, page);
  }
}
/** What stands beside the pages, for the readings now on screen: the notices, the options, the key, the card; a turn said once. */
function showBeside(turning: boolean) {
  const rs = current, own = rs[0];
  // F22: a page turn or a change of rāwī is said once (not the first page, an option or a word)
  if (turning && announced) announce(rs);
  announced = true;
  prefetchAround(readings, own.page);
  renderNotices(own, rs);
  renderPanel(own);
  renderKey();
  if (!selected) closeCard();
  else openCard(selected);
  if (inMargin() === "goto") followGoto(turning);
  if (scrolling()) wordStops();
}
/** The dev line: how long the layout (`tl` to `tp`) and the painting took. */
function timed(tl: number, tp: number, ahead: boolean) {
  const te = performance.now(), own = current[0];
  if (toggleAt !== null) { lastToggleMs = te - toggleAt; toggleAt = null; }
  stats.textContent = `cold start ${coldStart.toFixed(0)} ms · layout ${(tp - tl).toFixed(1)} ms · paint ${(te - tp).toFixed(1)} ms` +
    (lastToggleMs !== null ? ` · last switch → page ${lastToggleMs.toFixed(0)} ms` : "");
  // (for ?dev and the app's device tests: nothing of it on a visit to the site)
  if (DEV || "Capacitor" in globalThis) (window as any).__last = { layout: tp - tl, paint: te - tp, coldStart, toggle: lastToggleMs, changed: [...changed(own)], refusal: own.refusal, warnings: current.flatMap((r) => r.dl!.warnings), ahead };
}
/** F23: a plain sentence and a way out; the stack goes to the console (and on the page under ?dev). A file of the readings that
 *  is gone was named by an index older than the site: the site was updated since, and only a new start reads the new index. */
function drawFailed(e: unknown, page: number) {
  console.error(e);
  const stack = e instanceof Error ? e.stack ?? e.message : String(e);
  if (scrolling()) { scroller.clear(); for (const x of main.querySelectorAll(".ghost, .placeholder")) x.remove(); } else main.replaceChildren();
  zoomed(1);
  shownKey = "";
  const updated = e instanceof LoadError && e.kind === "missing";
  // (which file, and why, is in the console: a reader can do nothing with either)
  const why = updated ? t("The site was updated after you opened it. Reload it to read page {0}.", page)
    : t("Page {0} could not be opened. If you are offline, reconnect and try again.", page);
  errorBox.innerHTML = `<p>${why}</p>` +
    `<button data-retry>${updated ? t("Reload") : t("Try again")}</button>` + (DEV ? `<pre>${esc(stack)}</pre>` : "");
  errorBox.querySelector("[data-retry]")!.addEventListener("click", () => { if (updated) { saveState(page); location.reload(); return; } errorBox.replaceChildren(); draw(); });
}

// --- pages drawn ahead, and the turn ----------------------------------------------------------------------------------

/** A page read and laid out before it is turned to; `secs` its elements, built when first wanted and used once. */
interface Spread {
  rs: Reading[]; secs: Section[] | null; pitch: number;
  /** Of free text: where the screen begins, and the screens beside it. */
  at?: Place; prev?: Place | null; next?: Place | null;
}
/** The last few: the next page, the previous, and the one just left. */
const spreads = new Recent<Spread>(3);
const pending = new Map<string, Promise<Spread | null>>();

/** All that changes how `page` would be drawn now (src/prepared.ts); `line`: the one a screen of free text begins on. */
function keyFor(page: number, line = 0): string {
  const rawi = rawiSel.value, cmp = cmpRawi, n = cmp && !phone() ? 2 : 1;
  const { W, H } = area(n);
  return drawingKey({
    rawi, page, line, flow: settings.flow, free: settings.free ? settings.text : null, cmp, showCmp: !!cmp && phone() && showCmp, choice: [choices[rawi] ?? {}, cmp ? choices[cmp] ?? {} : undefined],
    stops: `${stopSet(settings)}${settings.stopMarks ? "+" : ""}`, atStop: [atStop[rawi], cmp ? atStop[cmp] : undefined],
    marks: marks.checked, ruku: rukuBox.checked, divisions: settings.divisions, highlight: hlBox.checked, fit: fitSel.value,
    painter: painter.value, theme, pitch: pitchHere(n),
    size: [Math.round(W), settings.free && scrolling() ? 0 : Math.round(H), zoom?.mode ?? "", zoom && "f" in zoom ? zoom.f : 0, phone()],
  });
}
/** What of the reading area the text is set by, and what it was when it was: where no page has a screen to fill, its height is nothing to it. */
function areaKey(): string {
  const { W, H } = area(cmpRawi && !phone() ? 2 : 1);
  return `${Math.round(W)} ${settings.free && scrolling() ? "" : Math.round(H)} ${phone()}`;
}
let laidArea = "";
/** A reading to read again on the next turn: something of it did not load. */
const lacking = (r: Reading): boolean => r.parts?.some(lacking) ?? (r.stops?.none ?? false);
/** The key of the pages on screen, as they were drawn; "" where they are not one to keep (a stop asked for or read over, a failed load). */
let drawnAs = "";
function noteDrawn() {
  const own = current[0];
  const whole = own && own.rawi === rawiSel.value && (current[1]?.rawi ?? null) === cmpRawi && (settings.free ? areaKey() === laidArea : pitchHere(shown().length) === laidPitch);
  drawnAs = whole && !stop && !readOver && !current.some((r) => r.stops?.asked || lacking(r)) ? keyFor(spot?.at.page ?? own.page, spot?.at.line) : "";
}
function keepDrawn() {
  if (drawnAs) spreads.set(drawnAs, { rs: current, secs: null, pitch: laidPitch, ...(spot ? { at: spot.at, prev: spot.prev, next: spot.next } : {}) });
  drawnAs = "";
}

/** Read, lay out and build a page (a screen of free text) as it would be drawn now. Says nothing, changes nothing the reader can see. */
function prepare({ page, line }: Place): Promise<Spread | null> {
  const as = keyFor(page, line);
  const hit = spreads.get(as);
  if (hit) return Promise.resolve(hit);
  let p = pending.get(as);
  if (p) return p;
  const ruw = cmpRawi ? [rawiSel.value, cmpRawi] : [rawiSel.value];
  p = (async () => {
    if (settings.free) {
      const spread = await screenAt({ page, line });
      await Promise.all(spread.rs.map(readRows));
      if (keyFor(page, line) !== as) return null;
      spread.rs.forEach(signStops);
      spread.secs = shownOf(spread.rs).map((r) => buildSection(r, null));
      if (!spread.rs.some(lacking)) spreads.set(as, spread);
      return spread;
    }
    const rs = await Promise.all(ruw.map((r) => read(r, page)));
    await Promise.all(ruw.map((r) => catalogues.get(r) ?? loadCat(r)));
    await Promise.all(rs.map(readRows));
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
    if (scrolling()) { needShawahid(); return; }   // (its pages are made as they come near: src/scroller.ts)
    const go1 = (d: Turn) => { const p = neighbour(d); return p ? prepare(p) : Promise.resolve(null); };
    void go1(1).then(() => { needShawahid(); idle(() => { if (seq === aheadSeq) void go1(-1); }); });
  });
}

/** The page on side `d` of the one asked for, or the screen of free text on that side of the one shown, if there is one. */
function neighbour(d: Turn): Place | null {
  if (!d) return null;
  if (settings.free && !scrolling()) return spot && (d > 0 ? spot.next : spot.prev);
  const ps = allPages, k = ps.indexOf(+pageIn.value), page = k < 0 ? undefined : ps[k + d];
  return page === undefined ? null : { page, line: 0 };
}

/** The box beside `main` the neighbour is drawn in while a page slides. */
const leaf = $("leaf");
let leafOf = "";
function fillLeaf(d: Turn) {
  const at = neighbour(d)!, as = keyFor(at.page, at.line);
  leafOf = as;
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
  const got = spreads.get(as);
  if (got) { put(got); return; }
  leaf.classList.remove("two");
  leaf.innerHTML = placeholderHtml(at.page);
  void prepare(at).then((s) => { if (s && leafOf === as && !leaf.hidden) put(s); });
}

const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const turner = makeTurner({
  main, leaf,
  width: () => main.offsetWidth,
  can: (d) => neighbour(d) !== null,
  fill: fillLeaf,
  clear: () => { leafOf = ""; leaf.replaceChildren(); },
  commit: (d, fromPage) => {
    const to = neighbour(d), was = shownKey;
    if (!to) return;
    enter = "";
    step(d, fromPage);
    // not ready: its placeholder stays where the slide left it
    if (shownKey === was) placeholder(to.page);
  },
  reduced,
});

/** One page on or back, for a key, a button or an edge tap. */
function turnBy(d: 1 | -1, fromPage = false) {
  if (scrolling()) { flowBy(d); return; }
  turner.finish();
  if (!neighbour(d)) return;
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
/** The running head and the folio over and under a page `w` px wide, each px, and on a pair the rāwī's name over it. */
const headRoom = (w: number, pages: number) => 2 * Math.min(22, Math.max(13, w * 0.026)) * 1.7 + (pages > 1 ? 20 : 0);
function pitchHere(pages: number): number {
  if (scrolling()) return LINE_PITCH;   // (the print's own: no page has a screen to fill)
  const { W, H } = area(pages), outer = outerMargin();
  return pagePitch(W * PAGE_PX / (PAGE_PX + outer), H - headRoom(W, pages), textWidth(layout.id, fitSel.value === "digitalkhatt"), layout.rows);
}
/** The page as drawn: `r.madd.view` (the madd signs in, where there are any), in the script chosen. The IndoPak spelling is for
 *  drawing only: `r.view` stays what the options resolved to, and the text layer is the engine's own text (so are the
 *  sajdahs of the count chosen, and the pause signs shown (`pageSigns`), put in first: that spelling goes by them). */
function dressed(r: Reading): PageView {
  const counted = withSajdahs(r.madd.view, settings.sajdahs), own = quartersShown() ? withoutHizb(counted) : counted;
  const signs = pageSigns(), v = signs ? signs.put(own) : own;
  if (script !== "indopak") return v;
  const { before, after } = r.pack;
  return indopakView(v, { before, after, beforeSigns: signs?.before(v), stops: r.stops?.joined, begun: r.stops?.begun, lengths: true });
}
/** A reading's draw list, of `view` as `geometry` sets it, and the words of it that open their card on a tap. */
function drawIn(r: Reading, view: PageView, geometry: Geometry, more: Partial<LayoutOptions>) {
  r.shaper = shaper;
  const q = quartersShown();
  const set = (v: PageView) => layoutSpaced(shaper, v, { style: PAGE_STYLE, geometry, marks: marks.checked, label: saidLabeller(catalogues.get(r.rawi)!), ruku: rukuBox.checked, legend: false, ...(q ? { quarterWords: marginWords(q) } : {}), ...r.madd.layout, ...more });
  r.dl = set(view);
  const own = settings.free ? eased(view, r.dl) : null;
  if (own) r.dl = set(own);
  r.marked = markedSlots(r.dl);
  // the madd bars are gone, the signs being drawn: a word that had one is still marked (a tap opens its card), and so is one
  // with a square
  if (marks.checked) for (const s of [...maddBarSlots(r.madd.view), ...squareSlots(r.dl)]) r.marked.add(s);
  for (const s of r.differs ?? []) r.marked.add(s);
  signStops(r);
}
/** Two readings of the same words: what each has otherwise, and the other beside it. */
function compared(rs: Reading[]) {
  if (rs.length < 2) return;
  const differs = changedSlots(rs[0].view, rs[1].view);
  rs.forEach((r, i) => { r.differs = differs; r.beside = rs[1 - i]; });
}
/** The readings' draw lists, at the pitch of the reading area, which it returns. */
function layOut(rs: Reading[]): number {
  const natural = fitSel.value === "natural", dk = fitSel.value === "digitalkhatt";
  const pitch = pitchHere(rs.length > 1 && !phone() ? 2 : 1), views = rs.map(dressed);
  const geometry = natural ? sliceGeometry(1000 / widestLine(shaper, views), shaper.upem) : readerGeometry(shaper.upem, textWidth(layout.id, dk), pitch, layout.rows);
  // the rukūʿ marks are an edition mark set, not a reading: a view option; their margin is there only when they are, and
  // the quarters' words only with the Indo-Pak divisions
  geometry.quarterCol = quarterColumn(geometry.fontSize, geometry.marginRight);
  geometry.outer = outerMargin(geometry.quarterCol);
  compared(rs);
  for (const [i, r] of rs.entries()) drawIn(r, views[i], geometry, { fitLine: natural ? fitNatural : dk ? fitDigitalKhatt : fitMadina });
  return pitch;
}

// --- free text: letters of any size in lines of the reader's own (src/free.ts) ----------------------------------------------

/** What free text is set in, now: the column and the letters, CSS px; the lines of a screen where the pages are turned. */
interface Frame { column: number; size: number; rows: number; high: number; target: number; geometry: ReturnType<typeof freeGeometry> }
function frameNow(): Frame {
  const n = cmpRawi && !phone() ? 2 : 1, { W, H } = area(n), tx = settings.text, scroll = scrolling();
  const edge = scroll || phone() ? 0 : 2;   // (a page's border: 1 px on each side)
  const box = columnOf(W, tx), column = box - edge, size = tx.size ?? usualSize(box);
  const high = Math.floor(H - headRoom(box, DEV ? 2 : n) - edge), rows = scroll ? 0 : rowsOf(high, size, tx.spacing);
  const side = tx.pages ? Math.max(22, column * 0.03) : Math.max(8, column * 0.02);
  const g = freeGeometry(shaper.upem, column, size, tx.spacing, side, scroll ? undefined : { height: high, rows });
  const quarterCol = quarterColumn(g.fontSize, g.marginRight), outer = outerMargin(quarterCol);
  const geometry = { ...g, width: g.width - outer, outer, quarterCol, outerOn: "left" as const };
  return { column: box, size, rows, high, target: (geometry.width - geometry.marginLeft - geometry.marginRight) * shaper.upem / geometry.fontSize, geometry };
}

/** A printed page's words in free lines, for each rāwī shown: `rs` the readings its words are of (the page's, and where each āyah has a line of its own
 *  those its last āyah goes on to), `views` the same as drawn, `begins` the line on which a page starts. */
interface Chunk { page: number; rs: Reading[][]; views: PageView[][]; lines: Lines[]; begins: { line: number; page: number }[] }
const chunks = new Recent<Promise<Chunk | null>>(24);
/** What of a stop asked for or read over changes how the pages near `page` are drawn. */
const stopState = (page: number): string => {
  const near = (p: number) => Math.abs(p - page) <= (settings.free ? 3 : 0);
  return JSON.stringify([stop && near(stop.page) ? [stop.rawi, stop.slot, stop.form, stop.start, stop.value] : 0, readOver && near(readOver.page) ? [readOver.rawi, ...readOver.slots] : 0]);
};
/** Where the page `d` after `page` is, or undefined. */
const pageBeside = (page: number, d: number): number | undefined => { const ps = allPages, k = ps.indexOf(page); return k < 0 ? undefined : ps[k + d]; };
/** A page as every rāwī's options leave it alone: for where its āyāt and its sūrahs begin and end. */
async function plainView(rawi: string, page: number | undefined): Promise<PageView | null> {
  if (page === undefined) return null;
  return defaultOf(await loadPack(rawi, page));
}
function chunkOf(page: number): Promise<Chunk | null> {
  if (!allPages.includes(page)) return Promise.resolve(null);
  const key = `${keyFor(page)}${stopState(page)}`, had = chunks.get(key);
  if (had) return had;
  const made = makeChunk(page);
  chunks.set(key, made);
  made.catch(() => chunks.delete(key));   // (a page that did not load is tried again)
  return made;
}
async function makeChunk(page: number): Promise<Chunk> {
  const own = rawiSel.value, other = cmpRawi, { target } = frameNow(), { ayat } = settings.text;
  const rs = [await read(own, page)];
  await Promise.all([own, other].map((r) => r && (catalogues.get(r) ?? loadCat(r))));
  let goesOn = false, opens = false;
  if (ayat) {
    const before = await plainView(own, pageBeside(page, -1));
    opens = !!before && endsOpen(before);
    const more = (v: PageView, k: number) => (k ? !v.lines.some((l) => l.type === "text" && l.items.some((it) => it.t === "ayah")) : endsOpen(v));
    for (let next = pageBeside(page, 1); next !== undefined && more(rs[rs.length - 1].view, rs.length - 1); next = pageBeside(next, 1)) rs.push(await read(own, next));
  } else goesOn = endsOpen(rs[0].view) || (await plainView(own, pageBeside(page, 1)))?.lines[0].type === "text";
  const views = rs.map((r) => numbered(dressed(r)));
  const lines = pageLines(shaper, views, { target, goesOn, ayat }, ayat ? ownAyat(views, opens) : undefined);
  const out: Chunk = { page, rs: [rs], views: [views], lines: [lines], begins: [] };
  views.forEach((v, k) => {
    const [l] = v.lines, first = l.type === "text" ? l.items[0] : null;
    const line = first ? lines.lines.findIndex((x) => x.type === "text" && x.items.includes(first)) : k ? -1 : lines.page.indexOf(v.page);
    if (line >= 0) out.begins.push({ line, page: v.page });
  });
  if (other) {
    const beside = await Promise.all(rs.map((r) => read(other, r.page))), drawn = beside.map((r) => numbered(dressed(r)));
    rs.forEach((r, k) => compared([r, beside[k]]));
    out.rs.push(beside);
    out.views.push(drawn);
    out.lines.push(sameLines(lines, drawn));
  }
  return out;
}
/** Lines of chunks as one drawing, for each rāwī shown. */
function compose(cs: readonly Chunk[], parts: readonly Part[], geometry: Frame["geometry"]): Reading[] {
  const of = parts.map((p) => cs.find((c) => c.page === p.page)!);
  const out = of[0].rs.map((_, i): Reading => {
    const lines = parts.flatMap((p, k) => of[k].lines[i].lines.slice(p.from, p.to)), first = of[0].lines[i].page[parts[0].from];
    const z = of.length - 1, ends = of[z].lines[i].page[parts[z].to - 1];
    const rs = new Map<number, Reading>(), views = new Map<number, PageView>();
    for (const c of of) c.rs[i].forEach((r, k) => { rs.set(r.page, r); views.set(r.page, c.views[i][k]); });
    const all = [...rs.values()], lead = rs.get(first) ?? all[0];
    const written = (from: (r: Reading) => PageView) => { const vs = all.map((r) => numbered(from(r))); return joinViews(vs, asWritten(lines, vs)); };
    let at = 0;
    const begins = parts.flatMap((p, k) => {
      const got = of[k].begins.filter((b) => b.line >= p.from && b.line < p.to).map((b) => ({ line: at + b.line - p.from, page: b.page }));
      at += p.to - p.from;
      return got;
    });
    const r: Reading = {
      ...lead, page: first, to: ends, px: geometry.px, view: written((x) => x.view), madd: { ...lead.madd, view: written((x) => x.madd.view) }, parts: all, begins,
      keys: [...new Map(all.flatMap((x) => x.keys).reverse().map((k) => [k.cat.key, k])).values()].reverse(), pageChoice: Object.assign({}, ...all.map((x) => x.pageChoice)),
      stops: all.find((x) => x.stops?.asked)?.stops ?? lead.stops,
      dropped: [...new Map(all.flatMap((x) => x.dropped).map((d) => [d.key, d])).values()],
      ...(lead.differs ? { differs: new Set(all.flatMap((x) => [...x.differs ?? []]).filter((s) => lines.some((l) => l.type === "text" && l.items.some((it) => it.slot === s)))) } : {}),
    };
    drawIn(r, joinViews([...views.values()], lines), geometry, { fitLine: fitSel.value === "digitalkhatt" ? fitDigitalKhatt : fitMadina });
    return r;
  });
  if (out.length > 1) out.forEach((r, i) => { r.beside = out[1 - i]; });
  return out;
}
/** Where a word is in free text, looked for on `page` and, as its āyah may have begun before it, on the page before. */
async function placeOfSlot(slot: string, page: number): Promise<Place | null> {
  for (const p of [page, pageBeside(page, -1), pageBeside(page, 1)]) {
    const c = p === undefined ? null : await chunkOf(p), line = c && lineOf(c.lines[0], slot);
    if (c && line !== null) return { page: c.page, line };
  }
  return null;
}
const linesOf = async (page: number) => (await chunkOf(page))?.lines[0] ?? null;

/** The screen of free text shown: where it begins, the word it is held by (it stays in view while the text is set another way), and the
 *  screens beside it. */
let spot: { at: Place; slot: string | null; prev: Place | null; next: Place | null } | null = null;
/** The screen that begins at `at`, laid out. */
async function screenAt(at: Place): Promise<Spread> {
  const f = frameNow(), got = await screenFrom(at, f.rows, linesOf), prev = await screenBefore(at, f.rows, linesOf);
  const cs = await Promise.all(got.parts.map((p) => chunkOf(p.page)));
  return { rs: compose(cs as Chunk[], got.parts, f.geometry), secs: null, pitch: LINE_PITCH, at: { page: got.parts[0].page, line: got.parts[0].from }, prev, next: got.next };
}
/** Where a screen asked for begins; with nothing asked for, where the one shown does, by its word. */
async function placeFor(to: Goal | null, page: number): Promise<Place> {
  if (to && to.line !== undefined) return { page: to.page, line: to.line };
  let slot = to ? to.slot : spot?.slot;
  if (to && sought) slot = await firstSought() ?? slot;
  return (slot ? await placeOfSlot(slot, to ? page : spot!.at.page) : null) ?? (to ? null : spot?.at) ?? { page, line: 0 };
}
/** The first word of the āyah asked for. */
async function firstSought(): Promise<string | undefined> {
  const v = sought && await plainView(rawiSel.value, sought.page);
  return v ? sought!.words(v)[0] : undefined;
}

/** The page's stops read, to sign the words they change; a failure is quiet (the words are only not signed) and is tried again on
 *  the next page. */
async function readRows(r: Reading): Promise<boolean> {
  if (r.parts) return (await Promise.all(r.parts.map(readRows))).some(Boolean);
  if (!settings.stopMarks || r.rows !== undefined) return false;
  try {
    const { bundle, page } = await readingsOf(r.pack.rawi).stops(r.pack);
    r.rows = page.stops;
    r.toSign = wordsToMark(page, bundle.items, r.pack.view);
    return true;
  } catch { return false; }
}
/** The words of a reading that are signed: those a stop changes and is not drawn on. */
const signed = (r: Reading): string[] => {
  if (r.parts) { const here = new Set(r.dl!.words.map((w) => w.slot)); return r.parts.flatMap(signed).filter((s) => here.has(s)); }
  return settings.stopMarks && r.toSign ? [...r.toSign].filter((s) => !r.stops?.on.has(s)) : [];
};
/** The signs put under them (src/stopmarks.ts): a tap on such a word opens its card. */
function signStops(r: Reading) {
  const dl = r.dl!, on = new Set(signed(r));
  dl.decorations = dl.decorations.filter((x) => !(x.kind === "poly" && x.slot));
  if (!on.size) return;
  dl.decorations.push(...stopMarks(dl, r.shaper!, on, PAGE_MARKS[theme].sign));
  for (const s of on) r.marked!.add(s);
}
/** The reading area changed (a window, a phone turned, a note over the page): where it asks for another pitch, the pages are
 *  laid out again, once it has stopped changing. */
let pitchTimer = 0;
function followArea() {
  clearTimeout(pitchTimer);
  pitchTimer = setTimeout(() => {
    // (the page is out of sight under a pane of the whole height: it is looked at again when that shuts)
    if (!current.length || mg.whole(margin, column(), short())) return;
    // (free text, and pages scrolled, are set anew where the area is another: at the words that are in view)
    if (scrolling() || settings.free) { if (areaKey() !== laidArea) void draw(); return; }
    if (pitchHere(shown().length) === laidPitch) return;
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
    `<div class="surface" style="width:${box.w}px;height:${box.h}px"><span>${t("Opening page {0}…", page)}</span></div><div class="folio" lang="ar" aria-hidden="true">${arDigits(page)}</div></section>`;
}
function placeholder(page: number) {
  main.classList.remove("two");
  main.innerHTML = placeholderHtml(page);
}

function changed(r: Reading): Set<string> {
  if (r.parts) return new Set(r.parts.flatMap((x) => [...changed(x)]));
  if (r.showing !== "choice") return new Set();
  const out = changedSlots(r.base, r.view);
  for (const s of r.stops?.slots ?? []) out.delete(s);   // (a stop is not a choice)
  return out;
}

/** The surfaces drawn, for the taps: the element and its reading. */
let drawn: { el: HTMLElement; r: Reading }[] = [];
const surfaces = (): { el: HTMLElement; r: Reading }[] =>
  (scrolling() ? [...rows.values()].filter((x) => x.el.parentElement === strip).flatMap((x) => x.secs.map((s) => ({ el: s.surface, r: s.r }))) : drawn);
/** The words of the āyah asked for that a reading has. It may go on to the page after the one it was asked for on. */
function soughtIn(r: Reading): ReadonlySet<string> {
  if (!sought) return NONE;
  const { page, words } = sought, parts = partsOf(r), own = parts.find((x) => x.page === page);
  const has = own ? words(own.view) : [], next = parts.find((x) => x.page === page + 1);
  if (next && (settings.free || scrolling())) {
    const [a] = ayatOf(next.view), before = own?.view ?? [...rows.values()].find((x) => x.page === page)?.rs.flatMap(partsOf).find((x) => x.page === page)?.view;
    const all = before && wordSlots(before), z = all?.[all.length - 1];
    if (a && !a.begins && before && z && endsOpen(before) && words(before).includes(z)) has.push(...a.slots);
  }
  return has.length ? new Set(has) : NONE;
}

/** Of the readings of a page, those shown: both when comparing on a wide screen; on a phone, and in the first opening, the
 *  one the switch shows. */
const shownOf = (rs: Reading[]) => (rs.length > 1 && (phone() || tour) ? [rs[showCmp ? 1 : 0]] : rs);
const shown = () => shownOf(current);
let shownTwo = false;
/** The first page has been drawn: from then on a turn is announced. */
let announced = false;
/** The live region's sentence for the readings on screen (rāwī, page, sūrah). */
function announce(rs: Reading[]) {
  const sus = rs[0] ? surahsOn(rs[0].view).map(surahName).filter((s) => s !== undefined).map(surahSaid) : [];
  live.textContent = announcement(rs.map((r) => RAWI.get(r.rawi)?.full ?? NAMES[r.rawi] ?? r.rawi), rs[0]?.page ?? 0, sus);
}
const NONE: ReadonlySet<string> = new Set();
/** After the juzʾ in the running head: the quarter that begins on the page, in the words of the print's margin, else the ḥizb the
 *  page is in (src/hizb.ts). `juz`: the head's, the one the page begins in; a juzʾ that begins further down is named too. */
function hizbAr(r: Reading, juz: number | null): string {
  const q = quarterOn(site.hizb, r.rawi, r.page);
  if (!q) return "";
  return ` · ${q.begins && q.part === 0 && q.juz !== juz ? `الجزء ${arDigits(q.juz)} ` : ""}${quarterAr(q.begins ? q : { ...q, part: 0 }, arDigits)}`;
}
/** The juzʾ's side of the running head: the juzʾ and, by the divisions shown, the part of it or the ḥizb. `j`: `juzOf` the page. */
function juzSide(r: Reading | undefined, page: number, j: number | null): string {
  const q = quartersShown();
  if (q) return partHead(q, r?.page ?? page, j, arDigits);
  return `${j ? `الجزء ${arDigits(j)}` : ""}${r ? hizbAr(r, j) : ""}`;
}
/** One page's element: its heading, running head, drawing and folio. The text layer is put in when it is shown. */
interface Section { el: HTMLElement; surface: HTMLElement; r: Reading }
function buildSection(r: Reading, chosen: string | null, ayah: ReadonlySet<string> = NONE): Section {
  const dl = r.dl!;
  const box = document.createElement("section");
  box.className = "page";
  box.dataset.w = String(dl.width);
  box.dataset.h = String(dl.height);
  // the heading: the rāwī, the page and its sūrahs (read by mobile/scripts/android.mjs: "<rāwī> · page N · …")
  const sus = surahsOn(r.view).map(surahName).filter((s) => s !== undefined);
  const names = sus.map(surahSaid).join(t(", "));
  box.innerHTML = `<h2>${t("{0} · page {1} · {2}", esc(NAMES[r.rawi] ?? r.rawi), r.page, esc(names))}` +
    (DEV ? ` <span class="ref">${esc(r.view.ref.replace("-", "–"))}</span>` : "") + `</h2>`;
  const words = new Set(dl.words.map((w) => w.slot)), onPage = (slot: string) => words.has(slot);
  const running = scrolling() && settings.free;   // (free text run on has no page to put a head over: it has one of its own, `flowHead`)
  // the running head, as the print has it: the sūrah on the right, the juzʾ on the left; the folio below the page
  const first = sus[0], j = juzOf(r.page);
  const head = document.createElement("div");
  head.className = "rhead";
  head.lang = "ar"; head.dir = "rtl";
  head.setAttribute("aria-hidden", "true");
  head.innerHTML = `<span>${first?.name ? `سورة ${esc(first.name.replace(/[ً-ٰٟۖ-ۭ]/g, ""))}` : ""}</span>` +
    (bookmarks.some((b) => b.rawi === r.rawi && onPage(b.slot)) ? `<svg class="ribbon" viewBox="0 0 12 18"><path d="M1 0h10v17l-5-4.6L1 17Z"/></svg>` : "") +
    `<span>${juzSide(r, r.page, j)}</span>`;
  if (!running) box.append(head);
  // highlight (changed words) and the selected word: rectangles behind the glyphs, from the word boxes
  const hl = hlBox.checked ? changed(r) : new Set<string>();
  // the word the reader stopped on keeps a dashed frame while its card is closed, so that he sees why it is drawn so (the
  // setting's stops have none: they are on every line)
  const stopAt = r.stops?.asked;
  const look = PAGE_MARKS[theme];
  // comparing: a box behind each word the two read differently (a frame is for the word in hand, and the one stopped on)
  const differs = r.differs ?? NONE;
  // the first opening's word: ringed to be tapped, then chosen as a tapped word is
  const toTap = tour?.at === "word" && r.rawi === TOUR_RAWI ? TOUR_WORD : null;
  if (tour?.at === "answer" && r.rawi === TOUR_RAWI) chosen = TOUR_WORD;
  const rects = dl.words.filter((w) => hl.has(w.slot) || differs.has(w.slot) || w.slot === chosen || w.slot === stopAt || w.slot === toTap).map((w) => {
    const sel = w.slot === chosen;
    return { x: w.x0 - 3, y: w.y0 + 4, w: w.x1 - w.x0 + 6, h: w.y1 - w.y0 - 8, fill: hl.has(w.slot) || differs.has(w.slot) ? look.changed : sel ? look.chosen : "none", stroke: sel || w.slot === stopAt || w.slot === toTap ? look.line : "none", dash: !sel && (w.slot === stopAt || w.slot === toTap) };
  });
  // the āyah asked for: a box on each line it is on, under the others
  for (const q of runsOf(dl.words, ayah)) rects.unshift({ x: q.x0 - 5, y: q.y0 + 4, w: q.x1 - q.x0 + 10, h: q.y1 - q.y0 - 8, fill: look.chosen, stroke: look.line, dash: false });
  const surface = document.createElement("div");
  surface.className = "surface";
  surface.setAttribute("aria-hidden", "true");
  if (lastBox) surface.style.width = `${lastBox.w}px`;
  if (painter.value === "svg") {
    const extra = rects.map((q) => `<rect x="${q.x.toFixed(1)}" y="${q.y.toFixed(1)}" width="${q.w.toFixed(1)}" height="${q.h.toFixed(1)}" rx="6" fill="${q.fill}" stroke="${q.stroke}" stroke-width="2"${q.dash ? ` stroke-dasharray="8 6"` : ""}/>`).join("");
    // (each glyph written out: a page of <use>s takes the browser ten times as long to style, for the same picture)
    surface.innerHTML = toSVG(dl, r.shaper!, { extra, background: null, defs: false });
  } else {
    // drawn by fitPages, at the size it is shown (a canvas scaled up would blur)
    surface.append(document.createElement("canvas"));
    canvasJobs.set(surface, { dl, shaper: r.shaper!, rects, w: 0 });
  }
  // free text: the number of each printed page, in the margin beside the line it begins on
  if (r.begins && settings.text.pages) for (const b of r.begins) {
    const m = document.createElement("span"), on = dl.lines[b.line], next = dl.lines[b.line + 1] ?? dl.lines[b.line - 1];
    m.className = "pmark";
    m.lang = "ar";
    m.textContent = arDigits(b.page);
    m.style.top = `${((on.y - (next ? Math.abs(next.y - on.y) : dl.height) * 0.22) * r.px!).toFixed(1)}px`;
    surface.append(m);
  }
  box.append(surface);
  const folio = document.createElement("div");
  folio.className = "folio";
  folio.lang = "ar";
  folio.setAttribute("aria-hidden", "true");
  folio.textContent = r.to && r.to !== r.page ? `${arDigits(r.page)} – ${arDigits(r.to)}` : arDigits(r.page);
  if (!running) box.append(folio);
  return { el: box, surface, r };
}
/** F22: the drawing is a picture to assistive technology; the page's words are a hidden text layer (a11y.ts), from the
 *  same view, so a changed option changes it too. Each reading shown has its own. */
function putText({ el, r }: Section) {
  const layer = document.createElement("div");
  layer.className = "sr-only text-layer";
  layer.setAttribute("role", "group");
  layer.setAttribute("aria-label", t("The page’s words. Arrow keys move between them; Enter opens a word’s card."));
  layer.dataset.rawi = r.rawi;
  layer.dataset.page = String(r.page);
  const hint = `word-choices-${++hints}`, said = document.createElement("span"), words = document.createElement("div");
  said.id = hint;
  said.hidden = true;
  said.textContent = t("has choices");
  words.lang = "ar"; words.dir = "rtl";
  words.innerHTML = textLayerHtml(textLayer(withSajdahs(r.madd.view, settings.sajdahs), (n) => surahName(n)?.name ?? undefined),
    { choices: new Set(r.keys.flatMap((k) => k.slots)), hint });
  layer.append(said, words);
  el.querySelector(".surface")!.before(layer);
}
/** Each text layer's description of a word with choices has its own id. */
let hints = 0;

/** The pages on screen. `come`: how a page turned to comes in; `ahead`: its elements, built before the turn. */
function paint(turning = false, come = "", ahead?: Section[]) {
  keepWords(() => paintNow(turning, come, ahead));
}
function paintNow(turning: boolean, come: string, ahead?: Section[]) {
  if (scrolling()) { for (const row of rows.values()) if (row.el.isConnected) dressRow(row); return; }
  if (scroller.pages().length) scroller.clear();   // (it was scrolled until now)
  // the same page drawn again (a toggle, a word chosen): it keeps its place in a page larger than the screen
  const keep = turning ? null : viewCentre();
  main.replaceChildren();
  const rs = shown();
  shownTwo = rs.length > 1;
  main.classList.toggle("two", shownTwo);
  const ayah = current[0] ? soughtIn(current[0]) : NONE;
  const built = ahead && !selected && !ayah.size && !tour ? ahead : rs.map((r) => buildSection(r, selected, ayah));
  drawn = [];
  for (const x of built) {
    x.el.className = turning && come ? `page ${come}` : "page";
    putText(x);
    main.append(x.el);
    drawn.push({ el: x.surface, r: x.r });
  }
  zoomed(1);
  fitPages(keep);
  const first = rs[0] && surahsOn(rs[0].view)[0];
  if (first) showSurah(rs[0].page, first);
  fitMargin();
  if (turning) {
    // F28: a turn starts at the page's top; a page wider than the area shows its right edge, where the lines begin
    // (two pages: the left one, the rāwī read)
    main.scrollTop = 0;
    main.scrollLeft = rs.length === 1 ? main.scrollWidth : 0;
    scrollTo(0, 0);
  }
}

// --- continuous scrolling: the pages, or the free text, one under another (src/scroller.ts) --------------------------------------

/** A page in the scrolled strip: its readings, and its element, with a section for each one shown. `over`: the room left over its first line, px;
 *  `inner`, `up`: how wide its drawings are and how far down it they begin, px (kept, for the browser may not have laid it out).
 *  `look`: what was chosen on it when it was built. */
interface Row { page: number; key: string; rs: Reading[]; over: number; secs: Section[]; el: HTMLElement; h: number; inner: number; up: number; look: string }
const rows = new Map<number, Row>();
/** The row an element is: the one put in the strip is the one kept, whatever was made of its page meanwhile. */
const rowAs = new WeakMap<HTMLElement, Row>();
/** Where a page is measured. */
const bench = document.createElement("div");
const strip = document.createElement("div");
bench.className = "bench";
strip.className = "strip";
const flowHead = $("flowhead");
/** The fingers on the page now. */
let fingers = 0;
/** The page the draw asks for: one that will not load is an error to say; one near it is left out, and tried again as the reader comes near. */
let mustLoad = 0;
const scroller = makeScroller<HTMLElement>({
  // (the strip begins under the area's own padding: the room of a note)
  view: {
    get scrollTop() { return main.scrollTop - strip.offsetTop; },
    set scrollTop(y) { main.scrollTop = y <= 0 ? 0 : y + strip.offsetTop; },
    get clientHeight() { return main.clientHeight; },
  },
  pages: () => allPages,
  guess: () => main.clientHeight,
  make: makeRow,
  put(el, top) {
    const row = rowAs.get(el)!;
    rows.set(row.page, row);
    el.style.top = `${top}px`;
    // (in the order of the pages, for whoever hears them read)
    if (el.parentElement !== strip) strip.insertBefore(el, [...strip.children].find((x) => +(x as HTMLElement).dataset.page! > +el.dataset.page!) ?? null);
  },
  drop(page, el) { el.remove(); if (rows.get(page)?.el === el) rows.delete(page); },
  height(px) {
    // the last page can be brought to the top, like every other
    const ps = allPages, last = rows.get(ps[ps.length - 1]);
    strip.style.height = `${px + (last ? Math.max(0, main.clientHeight - last.h) : 0)}px`;
  },
  moved: movedTo,
  rested: restHere,
  held: () => fingers > 0,
});

/** The words of the readings a stop changes, asked for before they are drawn, but not waited for long. */
const stopsSoon = (rs: Reading[]) => Promise.race([Promise.all(rs.map(readRows)), new Promise((ok) => setTimeout(ok, 150))]);
/** A page read and laid out, for the strip; null where the strip is gone meanwhile. */
async function makeRow(page: number): Promise<Made<HTMLElement> | null> {
  if (!scrolling()) return null;
  const asked = () => `${keyFor(page)}${stopState(page)}`, key = asked(), had = rows.get(page);
  if (had?.key === key) { dressRow(had); return had; }
  try {
    const { rs, over } = settings.free ? await freeRow(page) : { rs: await printRow(page), over: 0 };
    // (laid out in one go and put together in another: a slow phone has time to scroll between the two)
    if (page !== mustLoad) await new Promise((ok) => setTimeout(ok));
    if (!scrolling() || asked() !== key) return null;
    const made = rows.get(page);
    if (made?.key === key) { dressRow(made); return made; }   // (asked for twice at once)
    const el = document.createElement("div"), row: Row = { page, key, rs, over, secs: [], el, h: 0, inner: 0, up: 0, look: "" };
    el.className = "frow";
    el.dataset.page = String(page);
    if (over) el.style.paddingTop = `${over}px`;
    dressRow(row);
    rows.set(page, row);
    rowAs.set(el, row);
    if (rs.some((r) => partsOf(r).some((x) => x.rows === undefined))) void Promise.all(rs.map(readRows)).then((got) => {
      if (rows.get(page) !== row || !got.some(Boolean)) return;
      rs.forEach(signStops);
      row.look = "";
      dressRow(row);
      if (current === rs) { renderKey(); if (selected && !card.hidden) openCard(selected); }
    });
    return row;
  } catch (e) {
    if (page === mustLoad) throw e;
    console.error(e);
    return null;
  }
}
async function printRow(page: number): Promise<Reading[]> {
  const ruw = cmpRawi ? [rawiSel.value, cmpRawi] : [rawiSel.value], rs = await Promise.all(ruw.map((r) => read(r, page)));
  await Promise.all(ruw.map((r) => catalogues.get(r) ?? loadCat(r)));
  await stopsSoon(rs);
  layOut(rs);
  return rs;
}
/** Free text by the page. `over`: the room its first line needs over it, CSS px: what `layoutSpaced` sees to between the lines of a page. */
async function freeRow(page: number): Promise<{ rs: Reading[]; over: number }> {
  const c = (await chunkOf(page))!, n = c.lines[0].lines.length, f = frameNow();
  if (!n) return { rs: [], over: 0 };   // (each āyah on a new line, and none begins on this page)
  await stopsSoon(c.rs.flat());
  const k = pageBeside(page, -1), before = k === undefined ? null : await chunkOf(k), z = before?.lines[0].lines.length ?? 0;
  let need = 0;
  if (before && z) for (const r of compose([before, c], [{ page: before.page, from: z - 1, to: z }, { page, from: 0, to: 1 }], f.geometry)) need = Math.max(need, ...lineNeeds(shaper, r.dl!));
  return { rs: compose([c], [{ page, from: 0, to: n }], f.geometry), over: need ? Math.max(0, need + LINE_CLEAR - settings.text.spacing) * f.size / 1000 : 0 };
}
/** A row's sections, built again where what is chosen on it is other than when they were. */
function dressRow(row: Row) {
  const rs = shownOf(row.rs), ayah = rs.map(soughtIn);
  const look = JSON.stringify(rs.map((r, i) => {
    const has = (slot: string | null) => !!slot && r.dl!.words.some((w) => w.slot === slot);
    return [has(selected) ? selected : "", [...ayah[i]], bookmarks.some((b) => b.rawi === r.rawi && has(b.slot)), theme];
  }));
  if (row.look === look) return;
  row.look = look;
  row.secs = rs.map((r, i) => buildSection(r, selected, ayah[i]));
  row.secs.forEach(putText);
  row.el.replaceChildren(...row.secs.map((x) => x.el));
  row.el.classList.toggle("two", row.secs.length > 1);
  sizeRow(row);
}
/** The size of the pages scrolled, found on the first of them: `as` what it was found for, `w` a page's width, `h` a row's height. */
let rowSize: { as: string; w: number; inner: number; up: number; h: number } | null = null;
/** A row at its size. It is never measured with its drawing in it but for the first: the browser is spared laying out a page out of sight
 *  (`content-visibility` in index.html), for which the row's height is written on it. */
function sizeRow(row: Row) {
  const els = row.secs.map((x) => x.el), dl = row.secs[0]?.r.dl;
  if (!dl) return;
  const put = (w: number, inner: number, up: number, h: number) => {
    for (const { el, surface } of row.secs) { el.style.setProperty("--pw", `${w}px`); surface.style.width = `${w}px`; paintCanvas(surface, inner); }
    Object.assign(row, { inner, up, h });
    row.el.style.height = `${h}px`;
  };
  if (settings.free) { const w = frameNow().column; put(w, w, row.over, Math.ceil(dl.height * row.secs[0].r.px! + row.over)); return; }
  const as = `${areaKey()} ${JSON.stringify(zoom)} ${els.length} ${dl.width} ${dl.height}`;
  if (rowSize?.as !== as) {
    const el = document.createElement("div");
    el.className = row.el.className;
    bench.replaceChildren(el);
    el.append(...els);
    sizes = sizePages(els);
    const { surface } = row.secs[0], b = el.getBoundingClientRect();
    rowSize = { as, w: sizes.w, inner: surface.clientWidth, up: surface.getBoundingClientRect().top + surface.clientTop - b.top, h: Math.ceil(b.height) };
    row.el.append(...els);
    bench.replaceChildren();
  }
  put(rowSize.w, rowSize.inner, rowSize.up, rowSize.h);
}

/** A line in view: the word it begins with, the page that is on, and its top, px under the view's. */
interface Anchor { page: number; slot: string; down: number }
/** The line the last draw was held by: the next is held by it too, while nothing has been scrolled, so that no line drifts. */
let anchor: Anchor | null = null;
/** Where a word's line is in its row, px from the row's top; `head`: a sūrah's first word by the header over it, a page's first line by the page's top. */
function lineIn(row: Row, slot: string, head: boolean): number | null {
  for (const { r } of row.secs) {
    const dl = r.dl!, w = dl.words.find((x) => x.slot === slot);
    if (!w) continue;
    const k = row.inner / dl.width, at = head ? lineOf(r.view, slot) : null;
    if (at === 0) return 0;
    const own = dl.lines.find((l) => l.n === w.line)!, up = at === null ? 0 : own.y - dl.lines[at].y;
    return row.up + (w.y0 - up) * k;
  }
  return null;
}
/** The line at `y` px under the view's top. */
function lineAt(y: number): Anchor | null {
  const got = scroller.at(y), row = got ? rows.get(got.page) : undefined, sec = row?.secs[0];
  if (!got || !row || !sec) return null;
  const dl = sec.r.dl!, k = row.inner / dl.width, top = got.y - row.up;
  let on = dl.words[0];
  for (const w of dl.words) { if (w.y0 * k > top) break; if (w.line !== on?.line) on = w; }
  // (a header or a basmalah at that height is of the words under it)
  const n = on ? dl.lines.findIndex((l) => l.n === on.line) : -1, pitch = on ? on.y1 - on.y0 : 0;
  if (on && on.y1 * k < top && dl.lines[n + 1] && dl.lines[n + 1].type !== "text") on = dl.words.find((w) => w.y0 > on.y0 + pitch) ?? on;
  return on ? { page: got.page, slot: on.slot, down: y - top + on.y0 * k } : null;
}
function anchorHere(): Anchor | null {
  if (anchor) {
    const row = rows.get(anchor.page), top = scroller.topOf(anchor.page), y = row && top !== null ? lineIn(row, anchor.slot, false) : null;
    if (y !== null && Math.abs(top! + y - anchor.down) < 2) return anchor;
  }
  return (anchor = lineAt(main.clientHeight * READ_AT));
}

/** The strip drawn as everything is set now: at the words asked for, else with those in view where they are. */
async function drawScroll(seq: number, page: number, to: Goal | null) {
  const who = `${rawiSel.value}|${cmpRawi ?? ""}`, H = main.clientHeight, turning = !shownKey.startsWith(`${who}|`) || (!!to && !to.quiet);
  const hold = to ? null : anchorHere();
  const wait = strip.childElementCount ? 0 : setTimeout(() => { if (seq === drawSeq && !strip.childElementCount) strip.innerHTML = placeholderHtml(page); }, 120);
  let at = to?.page ?? hold?.page ?? page, slot = to ? to.slot : hold?.slot, down = to ? (to.share ?? 0) * H : hold?.down ?? 0;
  try {
    await Promise.all([rawiSel.value, cmpRawi].map((r) => r && (catalogues.get(r) ?? loadCat(r))));
    const firstOf = to && sought ? await firstSought() : undefined;
    if (firstOf) { slot = firstOf; down = H * READ_AT; }
    mustLoad = at;
    // (the word may be on the page before: the line at the top of the view was; in free text its āyah may have begun there)
    if (slot) at = settings.free ? (await placeOfSlot(slot, at))?.page ?? at : await pageHolding(slot, at);
    if (seq !== drawSeq) return;
    mustLoad = at;
    if (areaKey() !== laidArea) scroller.forget();
    const tl = performance.now(), exact = hold !== null || to?.share !== undefined;
    await scroller.show(at, () => { const row = rows.get(at); return (slot && row && lineIn(row, slot, !exact)) || 0; }, down);
    if (seq !== drawSeq) return;
    goTo = null;
    clearTimeout(wait);
    for (const x of [...main.children, ...strip.children]) if (x.matches(".ghost, .placeholder")) x.remove();
    zoomed(1);
    laidArea = areaKey();
    anchor = slot && exact ? { page: at, slot, down } : null;
    if (main.scrollWidth > main.clientWidth + 1) main.scrollLeft = main.scrollWidth;
    movedTo(scroller.reading() || at);
    shownKey = `${who}|`;
    drawnAs = "";
    if (leftOut.size) saveState(+pageIn.value);
    storePlace(+pageIn.value);
    if (settings.free) sizes = sizePages([]);
    showZoom();
    restedOn = current;
    showBeside(turning);
    timed(tl, performance.now(), false);
    prepareAround();
    errorBox.replaceChildren();
  } catch (e) {
    clearTimeout(wait);
    if (seq === drawSeq) drawFailed(e, at);
  }
}
/** The page that has a word, of `page` and those beside it; else `page`. */
async function pageHolding(slot: string, page: number): Promise<number> {
  for (const p of [page, pageBeside(page, -1), pageBeside(page, 1)]) if (p !== undefined) { const v = await plainView(rawiSel.value, p); if (v && wordSlots(v).includes(slot)) return p; }
  return page;
}
/** The page being read is another. */
function movedTo(page: number) {
  const row = rows.get(page);
  if (row?.rs.length) current = row.rs;
  pageIn.value = String(page);
  showPosition(page);
  sayWhere();
}
/** The sūrah of the line being read, or that its header names. */
function surahHere(): number | null {
  const got = scroller.at(main.clientHeight * READ_AT), row = got ? rows.get(got.page) : undefined, sec = row?.secs[0];
  if (!got || !row || !sec) return null;
  const { lines } = sec.r.dl!, k = row.inner / sec.r.dl!.width;
  let i = 0;
  while (i + 1 < lines.length && lines[i + 1].y * k <= got.y - row.up) i++;
  for (const l of sec.r.view.lines.slice(i)) if (l.type !== "text") return l.surah; else if (l.items.length) return +l.items[0].slot.split(":")[0];
  return null;
}
/** Free text run on has one running head, over the text: the sūrah and the printed page at the line being read, the juzʾ. */
function sayWhere() {
  if (flowHead.hidden = !(settings.free && scrolling())) return;
  const page = +pageIn.value, s = surahName(surahHere() ?? surahAt(page)), j = juzOf(page);
  const spans = [s?.name ? `سورة ${s.name.replace(/[ً-ٰٟۖ-ۭ]/g, "")}` : "", arDigits(page), juzSide(current[0], page, j)];
  [...flowHead.querySelectorAll("[lang=ar] > span")].forEach((el, i) => { if (el.textContent !== spans[i]) el.textContent = spans[i]; });
  const two = shown().length > 1, names = $("flownames");
  names.hidden = !two;
  if (two) names.innerHTML = shown().map((r) => `<span>${esc(NAMES[r.rawi] ?? r.rawi)}</span>`).join("");
  flowHead.style.setProperty("--pw", `${frameNow().column}px`);
}
/** What was last on the page's sheets. */
let restedOn: Reading[] = [];
/** The scrolling has stopped: the place is kept, and what stands beside the page is said of the one now read. */
function restHere() {
  const page = +pageIn.value;
  bound = null;
  if (!scrolling() || !current.length) return;
  saveState(page);
  for (const [p, row] of rows) if (row.el.parentElement !== strip) { row.el.remove(); rows.delete(p); }
  bench.replaceChildren();
  wordStops();   // (the Tab stop goes with the page read)
  if (restedOn === current) return;
  restedOn = current;
  prefetchAround(readings, page);
  renderNotices(current[0], current);
  renderPanel(current[0]);
  renderKey();
}
let saying = 0, scrolledFrom = 0;
main.addEventListener("scroll", () => {
  if (!scrolling()) return;
  scroller.scrolled();
  if (!saying) saying = requestAnimationFrame(() => { saying = 0; sayWhere(); });
}, { passive: true });
/** The page the keys or the buttons are bringing up, till it is there: pressed again meanwhile, they go on from it. */
let bound: number | null = null;
for (const e of ["wheel", "touchstart", "pointerdown"]) main.addEventListener(e, () => { bound = null; }, { passive: true });
/** The next printed page, or the top of this one and then the one before: to where the finger would have scrolled. */
function flowBy(d: 1 | -1) {
  const page = bound ?? +pageIn.value, top = scroller.topOf(page), to = d < 0 && bound === null && top !== null && top < -8 ? page : pageBeside(page, d);
  if (to === undefined) return;
  const y = scroller.topOf(to);
  if (y === null || reduced() || Math.abs(y) > main.clientHeight * 2) { bound = null; go(to); return; }
  bound = to;
  main.scrollBy({ top: y, behavior: "smooth" });
}

// --- the size of free text by two fingers, or the wheel with Ctrl (what a trackpad's pinch is to a page) --------------------------

/** The text as it is while its size is being chosen: scaled where it stands; its lines are broken anew once it is let go. */
let pinch: { from: number; f: number; x: number; y: number; at: Goal | null } | null = null;
const tip = $("sizetip");
function zoomed(f: number, x = 0, y = 0) {
  const b = main.getBoundingClientRect(), box = scrolling() ? strip : main.querySelector<HTMLElement>(".page");
  tip.hidden = f === 1;
  for (const el of [strip, ...main.querySelectorAll<HTMLElement>(":scope > .page")]) el.style.transform = "";
  if (f === 1 || !box) return;
  const o = box.getBoundingClientRect();
  box.style.transformOrigin = `${x - o.left}px ${y - o.top}px`;
  box.style.transform = `scale(${f})`;
  tip.style.top = `${b.top + 12}px`;
}
function pinchFrom(x: number, y: number) {
  turner.cancel();
  dropGesture();
  // held by the word between the fingers
  let at: Goal | null = null;
  if (scrolling()) {
    const top = main.getBoundingClientRect().top, l = lineAt(y - top);
    at = l && { page: l.page, slot: wordAt(x, y)?.slot ?? l.slot, share: l.down / main.clientHeight, quiet: true };
  }
  pinch = { from: frameNow().size, f: 1, x, y, at };
}
function pinchTo(f: number) {
  if (!pinch) return;
  const size = clampSize(pinch.from * f);
  pinch.f = size / pinch.from;
  zoomed(pinch.f === 1 ? 1.0001 : pinch.f, pinch.x, pinch.y);
  tip.textContent = t("Text {0}%", Math.round(size / pageEm(frameNow().column) * 100));
}
function pinchEnd() {
  const p = pinch;
  pinch = null;
  if (!p) return;
  if (p.f === 1) { zoomed(1); return; }
  goTo = p.at;
  setText({ size: clampSize(p.from * p.f) });
}
const apart = (e: TouchEvent) => Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
let spread0 = 1;
const onTouch = (e: TouchEvent) => {
  if (e.touches.length === 2 && !pinch) {
    e.preventDefault();
    spread0 = apart(e) || 1;
    pinchFrom((e.touches[0].clientX + e.touches[1].clientX) / 2, (e.touches[0].clientY + e.touches[1].clientY) / 2);
  }
};
const onTouchMove = (e: TouchEvent) => { if (pinch && e.touches.length > 1) { e.preventDefault(); pinchTo(apart(e) / spread0); } };
let wheelEnd = 0, wheelBy = 1;
const onWheel = (e: WheelEvent) => {
  if (!e.ctrlKey) return;
  e.preventDefault();
  if (!pinch) { pinchFrom(e.clientX, e.clientY); wheelBy = 1; }
  wheelBy *= Math.exp(-Math.max(-14, Math.min(14, e.deltaMode ? e.deltaY * 16 : e.deltaY)) * 0.008);
  pinchTo(wheelBy);
  clearTimeout(wheelEnd);
  wheelEnd = window.setTimeout(pinchEnd, 180);
};
// (Safari's trackpad says it so; on its phones the touches have said it already)
const onGesture = (e: Event) => {
  e.preventDefault();
  if (fingers) return;
  const g = e as Event & { scale: number; clientX: number; clientY: number };
  if (e.type === "gesturestart") pinchFrom(g.clientX, g.clientY); else if (e.type === "gesturechange") pinchTo(g.scale); else pinchEnd();
};
/** The listeners that can hold back the browser's own scrolling and zoom: there only while free text is read. */
function heed() {
  const on = settings.free ? "addEventListener" : "removeEventListener", hard = { passive: false } as AddEventListenerOptions;
  main[on]("touchstart", onTouch as EventListener, hard);
  main[on]("touchmove", onTouchMove as EventListener, hard);
  main[on]("wheel", onWheel as EventListener, hard);
  for (const k of ["gesturestart", "gesturechange", "gestureend"]) main[on](k, onGesture, hard);
}
for (const k of ["touchstart", "touchend", "touchcancel"] as const) addEventListener(k, (e) => {
  fingers = e.touches.length;
  if (k === "touchstart") scrolledFrom = main.scrollTop;
  else if (pinch && fingers < 2) pinchEnd();
}, { passive: true, capture: true });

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
 *  steps at ZOOM_MAX; the width a page opens at is src/screen.ts `defaultWidth`. */
const FIT_WIDTH_MAX = 900, ZOOM_MAX = 1400;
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
 *  Fit width, a step, or the screen's default. A page larger than the area scrolls inside it. Free text is as it was laid out. */
function sizePages(secs: HTMLElement[]) {
  if (settings.free) {
    const { column: w, high, rows: n } = frameNow();
    for (const sec of secs) {
      const sf = sec.querySelector<HTMLElement>(".surface")!, frame = sf.offsetWidth - sf.clientWidth;
      sec.style.setProperty("--pw", `${w}px`);
      sf.style.width = `${w}px`;
      if (n) sf.style.height = `${high + frame}px`;   // (the last screen may have fewer lines)
      paintCanvas(sf, w - frame);
    }
    if (n) lastBox = { w, h: high };
    return { w0: w, w, max: w, def: w };
  }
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
    const def = defaultWidth(w0, W, H, { scrolls: scrolling(), column: column(), phone: phone() });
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
  if (scrolling()) return;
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
  if (settings.free) { const { column, size } = frameNow(); return t("Text {0}%", Math.round(size / pageEm(column) * 100)); }
  if (zoom?.mode === "width") return t("Fit width");
  if (!w0 || w <= w0) return t("Fit page");
  return t("{0}%", Math.round((w / w0) * 100));
}
function showZoom() {
  const { w0, w, max, def } = sizes;
  const label = zoomLabel();
  for (const el of document.querySelectorAll(".zl")) el.textContent = label;
  const size = settings.free ? frameNow().size : 0;
  for (const b of document.querySelectorAll<HTMLButtonElement>(".zstep")) b.disabled = size ? size === (+b.dataset.step! < 0 ? SIZE.min : SIZE.max) : +b.dataset.step! < 0 ? w <= w0 : w >= max;
  const mode = zoom ? (zoom.mode === "scale" ? "" : zoom.mode) : def > w0 ? "default" : "page";
  for (const b of document.querySelectorAll<HTMLElement>(".zfit [data-zoom]")) b.setAttribute("aria-pressed", String(b.dataset.zoom === mode));
  // (where the default is the whole page, Fit page says it)
  document.querySelector<HTMLElement>(".zfit [data-zoom=default]")!.hidden = def <= w0;
  $("zoom-default-sub").textContent = def > w0 ? t("{0}%", Math.round((def / w0) * 100)) : "";
  $("zoom-sub").textContent = scrolling() && zoom?.mode !== "width" ? t("The width of the pages") : zoom?.mode === "width" ? t("As wide as the screen allows") : w > w0 ? t("Larger than the screen: scroll to read") : t("The whole page in view");
}
/** A new page size: the point at the centre of the view stays there; kept on this device (not in the link). In free text a page's size
 *  means the page itself again. */
function setZoom(z: Zoom | null) {
  turner.cancel();
  zoom = z;
  if (settings.free) { void changeLayout(layout.id); return; }
  if (scrolling()) { void draw(); return; }
  fitPages(viewCentre());
  saveState(+pageIn.value);
  noteDrawn();
  prepareAround();
}
/** − and +: the next step down or up from the size shown; down to the fitted page, up to ZOOM_MAX. */
function zoomStep(d: 1 | -1) {
  if (settings.free) { const { size } = frameNow(); setText({ size: clampSize(d > 0 ? size * SIZE.step : size / SIZE.step) }); return; }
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
});
// crossing the phone's width while comparing changes how many pages are shown
new ResizeObserver(() => { turner.finish(); turner.cancel(); if (scrolling() || settings.free) { /* followArea */ } else if (current.length > 1 && shownTwo !== (shown().length > 1)) paint(); else fitPages(viewCentre()); followArea(); syncBack(); fitMargin(); }).observe(main);

// --- taps, swipes and long presses on the page ---------------------------------------------------------------

/** The word under a point, and the reading it is in. */
function wordAt(x: number, y: number): { slot: string; r: Reading } | null {
  for (const { el, r } of surfaces()) {
    const b = el.getBoundingClientRect();
    if (x < b.left || x > b.right || y < b.top || y > b.bottom) continue;
    const dl = r.dl!, k = dl.width / b.width;   // (one scale both ways: a screen of free text can be higher than its lines)
    const slot = hitTest(dl, dl.x0 + (x - b.left) * k, (y - b.top) * k);
    return slot ? { slot, r } : null;
  }
  return null;
}
/** Under `?dev`: where a word is on the screen (its box in client pixels), for scripts that tap a word by its slot. */
if (DEV) (globalThis as { wordRect?: unknown }).wordRect = (slot: string) => {
  for (const { el, r } of surfaces()) {
    const w = r.dl?.words.find((x) => x.slot === slot);
    if (!w) continue;
    const b = el.getBoundingClientRect(), dl = r.dl!;
    const sx = b.width / dl.width, sy = sx;
    return { left: b.left + (w.x0 - dl.x0) * sx, right: b.left + (w.x1 - dl.x0) * sx, top: b.top + w.y0 * sy, bottom: b.top + w.y1 * sy };
  }
  return null;
};
function showWord(hit: { slot: string; r: Reading } | null) {
  cardBack = null;
  sought = null;
  selected = hit?.slot ?? null;
  cardRawi = hit?.r.rawi ?? rawiSel.value;
  paint();
  if (selected) openCard(selected); else closeCard();
}

// --- the page's words, by the keys and by a screen reader (the hidden text, a11y.ts) ----------------------------------

/** The word the keys were last on. */
let cursor: { rawi: string; slot: string } | null = null;
/** Past a page's edge by an arrow: the page is turned, and its first or last word taken. `was`: the text left. */
let pastEdge: { rawi: string; was: string; last: boolean } | null = null;
const layerOf = (w: Element) => w.closest<HTMLElement>(".text-layer")!;
const layersNow = () => [...main.querySelectorAll<HTMLElement>(".text-layer")].filter((x) => !x.closest(".ghost"));
const wordsOf = (layer: Element) => [...layer.querySelectorAll<HTMLElement>("[data-word]")];
const wordEl = (rawi: string, slot: string) =>
  layersNow().filter((x) => x.dataset.rawi === rawi).flatMap(wordsOf).find((w) => w.dataset.word === slot) ?? null;
const readingAt = (w: Element) => surfaces().find((x) => x.el.closest(".page") === w.closest(".page"))?.r ?? null;
const inView = (el: Element) => {
  const b = el.closest(".page")!.getBoundingClientRect(), m = main.getBoundingClientRect();
  return b.bottom > m.top && b.top < m.bottom;
};
/** The words are one Tab stop (two with two readings side by side): the word last in hand where it is on the page read,
 *  else the page's first. The rest are reached by the arrows. Returns the one of the reading last in hand. */
function wordStops(): HTMLElement | null {
  const layers = layersNow();
  let here = layers.filter((x) => x.dataset.page === pageIn.value && inView(x));
  if (!here.length) here = layers.filter(inView).slice(0, 1);
  if (!here.length) here = layers.slice(0, 1);
  const stops = new Map<string, HTMLElement>();
  for (const layer of here) {
    const rawi = layer.dataset.rawi!, words = wordsOf(layer), at = words.find((w) => cursor?.rawi === rawi && cursor.slot === w.dataset.word) ?? words[0];
    if (at && !stops.has(rawi)) stops.set(rawi, at);
  }
  const all = new Set(stops.values());
  for (const layer of layers) for (const w of wordsOf(layer)) w.tabIndex = all.has(w) ? 0 : -1;
  return stops.get(cursor?.rawi ?? "") ?? stops.values().next().value ?? null;
}
/** The drawings are to be built again: the keys stay on their word, or go on to the page turned to. */
function keepWords(redraw: () => void) {
  const at = document.activeElement?.closest?.<HTMLElement>(".text-layer [data-word]") ?? null;
  if (at) cursor = { rawi: layerOf(at).dataset.rawi!, slot: at.dataset.word! };
  redraw();
  const stop = wordStops();
  const away = document.activeElement;
  if (pastEdge && away && away !== document.body && !away.closest(".text-layer")) pastEdge = null;   // (he has gone elsewhere)
  if (pastEdge) {
    const layer = layersNow().find((x) => x.dataset.rawi === pastEdge!.rawi), words = layer ? wordsOf(layer) : [];
    if (words.length && layer!.textContent !== pastEdge.was) {
      const to = words[pastEdge.last ? words.length - 1 : 0];
      pastEdge = null;
      to.focus({ preventScroll: true });
    }
  } else if (at && !at.isConnected) (wordEl(cursor!.rawi, cursor!.slot) ?? stop)?.focus({ preventScroll: true });
}
/** A frame round the word the keys are on, on the drawing: the words themselves are not seen. */
function frameWord(w: HTMLElement | null) {
  for (const x of main.querySelectorAll(".wfocus")) x.remove();
  if (!w || !w.matches(":focus-visible")) return;
  const box = readingAt(w)?.dl?.words.find((x) => x.slot === w.dataset.word), svg = w.closest(".page")!.querySelector(".surface > svg");
  if (!box || !svg) return;
  const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
  for (const [k, v] of Object.entries({ class: "wfocus", x: box.x0 - 3, y: box.y0 + 4, width: box.x1 - box.x0 + 6, height: box.y1 - box.y0 - 8, rx: 6 })) rect.setAttribute(k, String(v));
  svg.append(rect);
  rect.scrollIntoView({ block: "nearest", inline: "nearest" });
}
/** A word of the text pressed (Enter, Space, a screen reader's own press): its card. */
function openWord(w: HTMLElement) {
  const r = readingAt(w), slot = w.dataset.word!;
  if (!r) return;
  // (the first opening: its one word, ringed, answers)
  if (tour) { if (tour.at === "word" && r.rawi === TOUR_RAWI && slot === TOUR_WORD) tourMove("word"); return; }
  cursor = { rawi: r.rawi, slot };
  cardFrom(() => wordEl(r.rawi, slot), { slot, r });
}
/** An arrow past the page's last word or before its first: the page turned, as the arrows do elsewhere. */
function pastPage(w: HTMLElement, d: 1 | -1) {
  if (tour) return;
  const layer = layerOf(w), rawi = layer.dataset.rawi!;
  if (scrolling()) {
    // the next page's words are there already; else it is scrolled to
    const layers = layersNow().filter((x) => x.dataset.rawi === rawi).sort((a, b) => Number(a.dataset.page) - Number(b.dataset.page));
    const next = layers[layers.indexOf(layer) + d];
    if (next) wordsOf(next).at(d > 0 ? 0 : -1)?.focus({ preventScroll: true });
    else flowBy(d);
    return;
  }
  if (!neighbour(d)) return;
  pastEdge = { rawi, was: layer.textContent!, last: d < 0 };
  turnBy(d);
}
main.addEventListener("keydown", (e) => {
  const w = (e.target as Element).closest?.<HTMLElement>(".text-layer [data-word]");
  if (!w || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); openWord(w); return; }
  const words = wordsOf(layerOf(w)), boxes = new Map(readingAt(w)?.dl?.words.map((x) => [x.slot, x]));
  const to = wordMove(words.map((el) => { const b = boxes.get(el.dataset.word!); return { line: b?.line ?? 0, mid: b ? (b.x0 + b.x1) / 2 : 0 }; }), words.indexOf(w), e.key);
  if (to === null) return;
  e.preventDefault();
  e.stopPropagation();   // (the word's own arrows: no page is turned by them inside it)
  if (typeof to === "number") words[to].focus({ preventScroll: true });
  else pastPage(w, to === "on" ? 1 : -1);
});
main.addEventListener("click", (e) => { const w = (e.target as Element).closest<HTMLElement>(".text-layer [data-word]"); if (w) openWord(w); });
main.addEventListener("focusin", (e) => {
  const w = (e.target as Element).closest<HTMLElement>(".text-layer [data-word]");
  if (!w) return;
  cursor = { rawi: layerOf(w).dataset.rawi!, slot: w.dataset.word! };
  for (const x of wordsOf(layerOf(w))) x.tabIndex = x === w ? 0 : -1;
  frameWord(w);
});
main.addEventListener("focusout", () => frameWord(null));
$("skip").addEventListener("click", (e) => { e.preventDefault(); (wordStops() ?? main).focus(); });   // (no #pages in the address: that is the reader's place)

const LONG_PRESS = 500, SLOP = 10;
/** `axis`: which way a touch went first; sideways, the page is dragged from `from` on. */
let gesture: { id: number; x: number; y: number; dx: number; dy: number; long: boolean; timer: number; touch: boolean; axis: "" | "x" | "y"; from: number; at: number; samples: [number, number][] } | null = null;
main.addEventListener("pointerdown", (e) => {
  // (a screen reader's press on a word of the text is a click alone, not a tap where its coordinates fall)
  if (e.button !== 0 || tour || (e.target as Element).closest(".text-layer")) return;
  // a second finger (a pinch): neither a turn nor a tap
  if (gesture && e.pointerId !== gesture.id && !e.isPrimary) { dropGesture(); return; }
  dropGesture();   // a gesture whose pointerup went elsewhere
  turner.finish();
  try { main.setPointerCapture(e.pointerId); } catch { /* a synthetic event: no capture */ }
  const g = { id: e.pointerId, x: e.clientX, y: e.clientY, dx: 0, dy: 0, long: false, timer: 0, touch: e.pointerType !== "mouse", axis: "" as const, from: 0, at: 0, samples: [[e.timeStamp, e.clientX]] as [number, number][] };
  // a long press on any word opens its card
  const hit = wordAt(e.clientX, e.clientY);
  if (hit) g.timer = window.setTimeout(() => { g.long = true; showWord(hit); }, LONG_PRESS);
  gesture = g;
});
/** Where the dragged page is: with the finger, held back past the first and the last page. */
const dragged = (dx: number) => pageAt(dx, main.offsetWidth, (d) => neighbour(d) !== null);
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
    g.axis = Math.abs(g.dx) > Math.abs(g.dy) && main.dataset.over !== "x" && !scrolling() ? "x" : "y";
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
  // a touch on the page: the āyah asked for has been found
  if (sought) { sought = null; paint(); }
  // any word opens its card, but a phone's edges turn the page on an unmarked one (src/margin.ts `tap`)
  const b = main.getBoundingClientRect();
  const act = mg.tap({ word: !!hit, marked: !!hit?.r.marked?.has(hit.slot), at: (e.clientX - b.left) / b.width, phone: phone(), turned: !scrolling(), open: margin.card || mg.holdsBack(margin, column()) });
  if (act === "card") showWord(hit);
  else if (act === "next") turnBy(1, true);
  else if (act === "previous") turnBy(-1, true);
  else if (act === "close") shut();
});
main.addEventListener("contextmenu", (e) => { if (phone()) e.preventDefault(); });

// --- the key: the page's marks, wrapped by the browser (layout's own legend is off here) ------------------------------

function renderKey() {
  const seen = new Map<string, DrawList["legend"][number]>();
  for (const r of shown()) for (const e of r.dl!.legend) seen.set(`${e.colour} ${e.label} ${e.how}`, e);
  const ul = $("legend"), empty = $("legend-empty");
  ul.innerHTML = [...seen.values()].map((e) => {
    const bar = e.how === "word bar", dash = bar && (e.label.startsWith("farsh") || e.label.startsWith(t("farsh · {0}", "")));
    const line = theme === "mono" ? monoSample(e) : bar ? `bar${dash ? " dash" : ""}` : "";
    // (the layout's own words; a rule's are the catalogue's, in the interface's language already: labels.ts)
    const lab = e.label === "farsh" ? t("farsh") : e.label === "farsh (word)" ? t("farsh (word)") : e.label;
    const sw = line ? `<span class="sw ${line}" style="border-color:${e.colour}"></span>` : `<span class="sw" style="background:${e.colour}"></span>`;
    return `<li><span class="sws" aria-hidden="true">${sw}</span><span class="lab">${esc(lab)}<span class="how">${bar ? t("word bar") : t("letter")}</span></span></li>`;
  }).join("");
  $("key-letter").innerHTML = theme === "mono" ? `<span class="sw bar letter"></span>${t("line under a letter")}` : `<span class="sw"></span>${t("coloured letter")}`;
  // the madd signs (src/madd_reader.ts): drawn from the same outlines as the page's
  const on = shown()[0];
  const box = $("key-madd");
  box.hidden = !on;
  const list = box.querySelector("ul")!;
  list.innerHTML = "";
  if (on) {
    const keys = catalogues.get(on.rawi)?.keys ?? [], names = lengthNames(keys, on.madd.alifs);
    // (madd_reader.ts names a length by its English label: the same label's Arabic)
    if (isArabic()) for (const [n, en] of names) {
      const ar = keys.flatMap((k) => Object.values(k.labels ?? {})).find((l) => l.ar && l.en && publicLabel(l.en) === en)?.ar;
      if (ar) names.set(n, ar);
    }
    const G = shaper.glyphOf(0x0653)!, [bx0, by0, bx1, by1] = shaper.inkBounds(G);
    const tul = tulShape(shaper, G);
    const [sx0, sy0, sx1, sy1] = tul.box;
    const W = Math.max(bx1 - bx0, sx1 - sx0) * 1.3, H = Math.max(by1 - by0, sy1 - sy0) * 1.3;
    // y up in the font: flipped, each outline centred on its own box
    const svg = (d: string, [x0, y0, x1, y1]: readonly number[]) => `<svg class="sg madd" viewBox="${-W / 2} ${-H / 2} ${W} ${H}" aria-hidden="true">` +
      (d ? `<path transform="scale(1 -1) translate(${-(x0 + x1) / 2} ${-(y0 + y1) / 2})" d="${d}"/>` : `<path class="none" d="M${-W * 0.3} 0H${W * 0.3}"/>`) + `</svg>`;
    const sign = [svg("", [0, 0, 0, 0]), svg(shaper.glyphPath(G) ?? "", [bx0, by0, bx1, by1]), svg(tul.d, tul.box)];
    list.innerHTML = KEY_SIGNS.map((k, i) => `<li><span>${sign[i]}${esc([names.get(k.alifs), said(k.how)].filter(Boolean).join(": "))}</span></li>`).join("");
    // the squares, those on the page
    const squares = shown().flatMap((r) => r.dl!.glyphs.filter((g) => g.mark === "sound"));
    const drawn = new Set(squares.map((g) => g.g)), lam = squares.some((g) => g.slot === LIGHT_LAM_SLOT);
    const how = (k: (typeof KEY_SQUARES)[number]) => (lam && k.glyph === SIGN_GLYPH.square ? "empty square: tarqīq, a light rāʾ or lām" : k.how);
    list.innerHTML += KEY_SQUARES.filter((k) => drawn.has(k.glyph)).map((k) => `<li><span>${svg(shaper.glyphPath(k.glyph) ?? "", shaper.inkBounds(k.glyph))}${esc(said(how(k)))}</span></li>`).join("");
  }
  // the empty sajdah sign, where the page has it
  const thanks = SIGN_GLYPH.sajdahThanks, li = $("key-thanks");
  li.hidden = !shown().some((r) => r.dl!.glyphs.some((g) => g.g === thanks));
  if (!li.hidden) {
    const [x0, y0, x1, y1] = shaper.inkBounds(thanks), h = (y1 - y0) * 1.1;
    li.innerHTML = `<span><svg class="sg" viewBox="${(x0 + x1 - h) / 2} ${-(y0 + y1 + h) / 2} ${h} ${h}" aria-hidden="true"><path transform="scale(1 -1)" d="${shaper.glyphPath(thanks)}"/></svg>${t("empty sajdah sign: a sajdah of thanks, not of recitation")}</span>`;
  }
  // comparing: the words the two read differently, and the way to the next page that has one
  const [mine, other] = current, differs = mine?.differs, wordButton = (r: Reading, s: string, more = "") => { const it = wordOf(r.view, s); return it ? `<li><button data-word="${s}" data-in="${r.rawi}">${itemSVG(it)}${more}</button></li>` : ""; };
  // (said shorter on the narrowest screens: index.html)
  const either = (long: string, short: string) => `<span class="long">${long}</span><span class="short">${short}</span>`;
  const n = `<b>${num(differs?.size ?? 0)}</b>`;
  $("cmp-count").innerHTML = !differs || !other ? "" : differs.size ? either(differSaid(differs.size, n), differSaid(differs.size, n, true)) : either(t("The two read this page the same."), t("No difference"));
  $("key-diff").hidden = !differs || !other;
  if (differs && other) {
    $("key-diff-h").textContent = differs.size ? t("Words they read differently on this page: {0}", differs.size) : t("The two read this page the same.");
    $("key-diff-list").innerHTML = [...differs].sort(compareSlots).map((s) => { const b = wordOf(other.view, s); return wordButton(mine, s, b ? `<span aria-hidden="true">/</span>${itemSVG(b)}` : ""); }).join("");
  }
  // the words a stop changes
  const stops = shown().flatMap((r) => signed(r).sort(compareSlots).map((s) => ({ r, s })));
  $("key-stops").hidden = !stops.length;
  $("key-stops-h").textContent = t("Words with more than one way to stop, a form of their own there, or an imālah read only at a stop: {0}", stops.length);
  $("key-stops-list").innerHTML = stops.map(({ r, s }) => wordButton(r, s)).join("");
  empty.hidden = seen.size > 0 || stops.length > 0;
  empty.textContent = marks.checked ? t("Nothing on this page is marked.") : t("Marks are off (Settings, Marks).");
}

keyEl.addEventListener("click", (e) => {
  const b = (e.target as Element).closest<HTMLElement>("[data-word]"), r = b && current.find((x) => x.rawi === b.dataset.in);
  if (!b || !r) return;
  shut();
  // (the list is in the tab that was shut under the page: back to the word on the page)
  const slot = b.dataset.word!, id = r.rawi;
  cardFrom(() => (b.getClientRects().length ? b : wordEl(id, slot)), { slot, r });
});
/** Turn to the next page the two compared read differently. */
let seeking = 0;
async function nextDiffering() {
  const seq = ++seeking, own = rawiSel.value, other = cmpRawi, ps = allPages, say = (s: string) => { for (const id of ["key-next-msg", "cmp-next-msg", "diff-next-msg"]) { const el = document.getElementById(id); if (el) el.textContent = s; } };
  if (!other) return;
  say(t("Looking…"));
  try {
    for (const p of ps.slice(ps.indexOf(+pageIn.value) + 1)) {
      const [a, b] = await Promise.all([joinedView(own, p), joinedView(other, p)]);
      if (seq !== seeking || cmpRawi !== other || rawiSel.value !== own) return;
      const first = [...changedSlots(a, b)].sort(compareSlots)[0];
      if (!first) continue;
      say("");
      shut();
      jump(p, null, first);
      return;
    }
    say(t("They read every page after this one the same."));
  } catch (e) { console.error(e); say(t("The next pages could not be loaded. Check the connection and try again.")); }
}
for (const id of ["key-next", "cmp-next"]) $(id).addEventListener("click", () => void nextDiffering());

// --- notices ----------------------------------------------------------------------------------------------

/** An option in a sentence: its label, and a place key's āyah. */
function keyName(k: CatKey | undefined, report = false): string {
  // (the report's words are English, as the project reads it)
  const some = report ? "an option" : t("an option");
  if (!k) return some;
  if (k.kind === "farsh" && k.slot) return farshKeySaid(k, report);
  const name = k.label ? (report ? k.label : term(k.label)) : some;
  if (k.scope !== "place" || !k.slot) return name;
  return report ? `${name} at ${placeOf(k)}` : t("{0} at {1}", name, said(placeOf(k)));
}
/** A wajh in a sentence, its length or gloss left off: "tawassuṭ, 2 alifs (4 ḥarakāt)" → "tawassuṭ". */
function wajhName(k: CatKey | undefined, w: string, report = false): string {
  if (k?.kind === "farsh") return farshSaid(w, report);
  const l = k?.labels?.[w];
  return (!report && isArabic() ? l?.ar : "") || l?.en?.split(/,| \(/u)[0] || l?.ar || w;
}
/** Names in a sentence, one after another; `joined`: each by "and". */
const inList = (xs: readonly string[]) => xs.join(t(", "));
const joined = (xs: readonly string[]) => xs.reduce((a, b) => t("{0} and {1}", a, b));
const setName = (rawi: string, key: string, wajh: string) => `${wajhName(keyOf(rawi, key), wajh)} (${keyName(keyOf(rawi, key))})`;

/** The reader has put away the note that a page is shown joined: not said again until a page has its stops. */
let joinedKnown = false;
function renderNotices(r: Reading, all: Reading[] = [r]) {
  const out: string[] = [], rs = all.flatMap(partsOf);
  if (r.showing === "default") {
    out.push(`<div class="notice info">${t("This page could not take your choices, so it is shown in the default reading.")}</div>`);
  } else {
    for (const d of r.dropped) {
      const k = keyOf(r.rawi, d.key);
      out.push(`<div class="notice info">${t("{0}: this page has only {1}, not your {2}; it is read at the page’s default here.", keyText(k), inList(d.has.map((w) => wajhText(k, w))), wajhText(k, d.wajh))}</div>`);
    }
  }
  for (const x of rs) {
    const left = leftOut.get(x.rawi);
    if (!left?.length) continue;
    out.push(`<div class="notice info leftout always"><span>${t("Left out, as it is not read with your other choices: {0}.", esc(inList(left.map(([k, w]) => setName(x.rawi, k, w)))))}</span>` +
      `<button class="x" data-leftout-x aria-label="${t("Dismiss this note")}">${CLOSE_ICON}</button></div>`);
  }
  // the setting's stops that could not be had, or that an option of the reader's changes
  for (const x of rs) {
    // (shown without the bars too: the page has not what the reader asked of it, and nothing on it says so)
    if (x.stops?.none && settings.stops !== "joined" && !joinedKnown) {
      out.push(`<div class="notice info always"><span>${t("The stops could not be loaded, so the page is shown joined. If you are offline, reconnect and turn to it again.")}</span>` +
        `<button class="x" data-joined-x aria-label="${t("Dismiss this note")}">${CLOSE_ICON}</button></div>`);
      break;
    }
    const left = [...x.stops?.left.values() ?? []].filter((k) => k.length);
    if (left.length) {
      const by = inList(changing(x, left.flat()));
      out.push(`<div class="notice info">${left.length === 1 ? t("One stop is left joined on this page: stops are drawn for the default options only, and you changed {0}.", by) : t("{0} stops are left joined on this page: stops are drawn for the default options only, and you changed {1}.", left.length, by)}</div>`);
    }
  }
  // (the area is a live one: what stands there already is not written again, to be said again)
  const html = [...new Set(out)].join("");
  if (html !== noticesShown) notices.innerHTML = noticesShown = html;
  noticesOf = [r, all];
  if (rs.every((x) => x.stops && !x.stops.none)) joinedKnown = false;
}
let noticesShown = "", noticesOf: [Reading, Reading[]] | null = null;
notices.addEventListener("click", (e) => {
  const b = (e.target as Element).closest<HTMLElement>("[data-joined-x], [data-leftout-x]");
  if (!b || !noticesOf) return;
  if (b.dataset.joinedX !== undefined) joinedKnown = true; else leftOut.clear();
  const had = b === document.activeElement;
  renderNotices(...noticesOf);
  fitMargin();
  if (had) (notices.querySelector<HTMLElement>("button") ?? wordStops() ?? main).focus({ preventScroll: true });
});

// --- the options panel ----------------------------------------------------------------------------------------

/** The reader set or cleared something: `next` is the whole explicit choice; done once the page is drawn by it. */
function setExplicit(rawi: string, next: Record<string, string>, back: typeof undo = null) {
  toggleAt = performance.now();
  undo = back;
  endStop();
  why = null;
  leftOut.delete(rawi);
  if (!tour && lent.keep(rawi)) showLinkNote(null);
  choices[rawi] = next;
  return draw();
}
/** After a choice: where none of the words it changed is in the part of the page shown, the cut moves to the first of
 *  them (src/margin.ts `seek`). */
function showChanged(before: PageView) {
  const r = current[0];
  if (column() || inMargin() !== "choices" || !r) return;
  const changed = changedSlots(before, r.view), { ends, lines } = lineEnds(changed);
  const to = mg.seek(lines.map((l) => l.line), ends, shownPart);
  if (to === null) return;
  held = { page: r.page, slot: lines.find((l) => l.line === to)!.slot };
  fitMargin();
}
/** What the last press put away all at once (every choice, by Reset all or by a saved set; a set removed), until another choice is
 *  made: one press brings it back. */
let undo: { rawi: string; said: string; back: () => void } | null = null;
/** The whole choice replaced, with a way back. */
function replaceAll(rawi: string, to: Chosen, said: string) {
  const was: Chosen = { choices: choices[rawi] ?? {}, atStop: atStop[rawi] ?? {} };
  const put = (c: Chosen, back: typeof undo) => { atStop[rawi] = { ...c.atStop }; setExplicit(rawi, { ...c.choices }, back); };
  put(to, { rawi, said, back: () => put(was, null) });
}
const cleared = (rawi: string, keys: readonly string[]): Record<string, string> =>
  Object.fromEntries(Object.entries(choices[rawi] ?? {}).filter(([k]) => !keys.includes(k)));

/** What a row is drawn from: the page's key (if the page has it), the wajh read, and the keys it follows. */
function rowState(k: CatKey, pk: PageKey | null, r: Reading): { sel: string; follows: string[] } {
  const own = choices[r.rawi] ?? {};
  let sel = r.settled.choice[k.key] ?? k.wujuh[0].wajh;
  const on = pk ? partsOf(r).find((x) => x.keys.includes(pk)) ?? r : r;   // (of free text, the page that has the key)
  if (pk) sel = on.showing === "choice" ? pk.here[indices(on.pack, on.pageChoice)[pk.index]] ?? pk.here[0] : pk.here[0];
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
  if (pk && !pk.here.includes(w)) return { text: t("Not on this page."), cites: "", blockers: null };
  const own = choices[rawi] ?? {};
  const o = offer(catalogues.get(rawi)!, own, k.key, w);
  if (o.open) return null;
  // of a reading's ways: no one way has this with what is set. The books are named, their pages are under "Read so in"
  const text = o.apart ? apartLine(joined(o.apart.with.map((e) => setName(rawi, e, own[e] ?? ""))), o.apart.ways, joined)
    : o.blockers?.length ? t("Not read with {0}.", joined(o.blockers.map((e) => setName(rawi, e, own[e])))) : t("Not read by this rāwī.");
  return { text, cites: o.apart ? "" : citeLine(o.cites), blockers: o.blockers };
}

const cap = (s: string) => s.charAt(0).toLocaleUpperCase() + s.slice(1);

/** A way as it is shown in a choice: a madd length by its alifs and short name, any other by its label in the
 *  interface's language, a farsh way by its word; `said`, the same in words for a screen reader. */
function wayShown(k: CatKey, w: string): { html: string; said: string; name: string; chars: number } {
  if (k.kind === "farsh") return { html: wordSVG(farshText(w)) + featureLabel(w, "en"), said: farshSaid(w), name: farshSaid(w), chars: 0 };
  const l = k.labels?.[w], en = l?.en ?? "", all = (isArabic() ? l?.ar || en : en || l?.ar) || w;
  const madd = maddLength(en);
  const text = madd ? (isArabic() ? (l?.ar || madd.name).split(/ \/| \(/)[0] : madd.name) : all;
  return { html: (madd ? alifs(madd.alifs) : "") + `<span class="t">${esc(text)}</span>`, said: all, name: madd ? text : all, chars: text.length };
}
/** A length drawn as the alifs it is counted in. */
const alifs = (n: number) => `<svg class="alifs" viewBox="0 0 ${n * 7 - 3} 16" style="width:${n * 7 - 3}px" aria-hidden="true">` +
  Array.from({ length: n }, (_, i) => `<path d="M${i * 7} 1.5L${i * 7 + 4} 0L${i * 7 + 3.4} 16H${i * 7 + 0.6}Z"/>`).join("") + `</svg>`;

function optRow(k: CatKey, pk: PageKey | null, r: Reading): string {
  const rawi = r.rawi, cat = catalogues.get(rawi)!;
  const own = choices[rawi] ?? {};
  const chosen = own[k.key];
  const here = pk?.here ?? null;
  const { sel, follows } = rowState(k, pk, r);
  const name = k.kind === "farsh" ? "" : `<span class="kl">${esc(cap(term(k.label ?? "")))}</span>`;
  const word = k.scope === "place" && k.slot ? `<span class="word">${wordSVG(k.word)}<span class="where">${esc(said(placeOf(k)))}</span></span>` : "";
  const sub = k.sublabel ? `<span class="sublabel">${esc(term(k.sublabel))}</span>` : "";
  const head = `<div class="opt-h"><h4>${name}${word}${sub}</h4>` +
    (chosen !== undefined ? `<button class="reset" data-reset="${esc(k.key)}">${t("Reset")}</button>` : "") + `</div>`;
  const wuj = rowWujuh(k, here);
  const shown = wuj.map((w) => wayShown(k, w));
  // two or three short ways stand side by side; longer ones, or more, are rows with a dot
  const seg = wuj.length >= 2 && wuj.length <= 3 && shown.every((x) => x.chars <= SEGMENT_CHARS);
  const ways = wuj.map((w, i) => {
    const absent = here !== null && !here.includes(w);
    const off = absent || (w !== sel && !open(cat, own, k.key, w));
    const isDef = here ? w === here[0] : i === 0;
    // (said only where it is news: what is pressed is not the default, or the page's default is its own)
    const def = !isDef ? "" : here && here[0] !== k.wujuh[0].wajh ? t("default on this page") : sel !== w ? t("default") : "";
    return `<button role="radio" aria-checked="${w === sel}" data-key="${esc(k.key)}" data-w="${i}"${off ? ` aria-disabled="true"` : ""}` +
      // (the group is one Tab stop, on the way that is read)
      ` tabindex="${w === sel || (!wuj.includes(sel) && i === 0) ? 0 : -1}" aria-label="${esc(def ? `${shown[i].said}${t(", ")}${def}` : shown[i].said)}">` +
      `${seg ? "" : `<span class="dot" aria-hidden="true"></span>`}${shown[i].html}${def ? `<span class="def">${def}</span>` : ""}</button>`;
  }).join("");
  let line = "";
  if (why && why.rawi === rawi && why.key === k.key && why.w < wuj.length) {
    const y = whyOf(k, pk, rawi, wuj[why.w]);
    if (y) line = `<div class="why">${esc(y.text)}${y.cites ? ` <span class="cites">${esc(saidCites(y.cites))}</span>` : ""}` +
      `${y.blockers?.length ? ` <button class="link" data-switch="${esc(k.key)}" data-to="${why.w}">${t("Switch")}</button>` : ""}</div>`;
  }
  const notes: string[] = [];
  const at = wuj.indexOf(sel);
  if (follows.length && at >= 0) notes.push(t("{0} follows your {1}.", `<b>${esc(cap(shown[at].name))}</b>`, esc(joined(follows.map((e) => keyName(keyOf(rawi, e)))))));
  if (k.kind === "waqf" || pk?.stopOnly) notes.push(t("Applies to a sūrah’s last word, where the reading stops."));
  if (pk && pk.slots.length === 0) notes.push(t("Changes nothing on this page by itself."));
  if (!k.switchable) notes.push(t("Only some pages offer a choice here."));
  if (here && chosen !== undefined && !here.includes(chosen)) notes.push(`<span class="warn">${t("Your choice, {0}, is not on this page, so the default is read here.", wajhText(k, chosen))}</span>`);
  const ex = !pk ? (k.visible_on.length ? `<button class="ex" data-go="${k.visible_on[0]}">${t("Show an example (page {0})", k.visible_on[0])}</button>`
    : `<div class="note">${t("No page shows a visible change.")}</div>`) : "";
  return `<div class="opt" id="opt-${esc(k.key)}">${head}` +
    `<div class="${seg ? "seg" : "dots"}" role="radiogroup" aria-label="${esc(k.label ? cap(term(k.label)) : k.slot ? t("farsh {0}", said(placeOf(k))) : t("option"))}">${ways}</div>` +
    notes.map((n) => `<div class="note">${n}</div>`).join("") + line +
    rowShahid(k, rawi) + ex + `</div>`;
}

// --- the saved sets of choices (src/sets.ts) ------------------------------------------------------------------------

let sets = readSets(kept(SET_STORE));
const keepSets = (to: typeof sets) => { sets = to; try { localStorage.setItem(SET_STORE, JSON.stringify(sets)); } catch { /* private mode: for this visit */ } };
/** The name being typed for a new set; null while none is. */
let naming: string | null = null;
const chosenNow = (rawi: string): Chosen => ({ choices: choices[rawi] ?? {}, atStop: atStop[rawi] ?? {} });
const isDefault = (c: Chosen) => sameChosen(c, { choices: {}, atStop: {} });

function setsHtml(rawi: string): string {
  const mine = sets[rawi] ?? [], now = chosenNow(rawi), none = isDefault(now);
  const used = mine.find((s) => sameChosen(s, now));
  if (!mine.length && none) return "";
  const rows = mine.map((s, i) => `<li><button class="set" data-set="${i}" aria-pressed="${s === used}"><span class="nm">${esc(s.name)}</span>` +
    `<small>${t("Options set: {0}", Object.keys(s.choices).length + Object.keys(s.atStop).length)}${s === used ? ` · ${t("in use")}` : ""}</small></button>` +
    `<button class="x" data-set-x="${i}" aria-label="${esc(t("Remove the set {0}", s.name))}">${CLOSE_ICON}</button></li>`).join("");
  const keep = none || used ? "" : naming === null ? `<button class="keepset" data-set-new>${t("Save these choices as a set")}</button>`
    : `<div class="nameset"><label>${t("Name of the set")}<input id="set-name" maxlength="${NAME_MAX}" autocomplete="off" value="${esc(naming)}"></label>` +
      `<button class="primary" data-set-save>${t("Save")}</button><button data-set-cancel>${t("Cancel")}</button></div>`;
  return `<div class="psec sets"><h3>${t("Saved sets")}</h3>${rows ? `<ul>${rows}</ul>` : ""}${keep}</div>`;
}
function nameSet(rawi: string) {
  const own = Object.entries(choices[rawi] ?? {}).map(([k, w]) => ({ k: keyOf(rawi, k), w })).sort((a, b) => +(a.k?.scope === "place") - +(b.k?.scope === "place"));
  naming = suggestedName(own.map(({ k, w }) => wajhName(k, w))) || t("At the stops");
  renderPanel(current[0]);
  const f = document.getElementById("set-name") as HTMLInputElement;
  f.focus();
  f.select();
}
function saveSet(rawi: string) {
  const name = naming?.trim();
  if (!name) { document.getElementById("set-name")?.focus(); return; }
  const set = { name, choices: { ...choices[rawi] }, atStop: { ...atStop[rawi] } }, old = sets[rawi]?.find((x) => x.name === name);
  keepSets(withSet(sets, rawi, set));
  // one of that name is replaced: with the way back
  if (old && !sameChosen(old, set)) undo = { rawi, said: t("Replaced the set {0}.", name), back: () => { keepSets(withSet(sets, rawi, old)); renderPanel(current[0]); } };
  naming = null;
  live.textContent = t("Saved: {0}", name);
  renderPanel(current[0]);
}

// --- on this device: everything offline, and a copy of the bookmarks and the sets (src/device.ts); the credits --------------

const onDevice = makeDevice({
  ruwat,
  now: () => ({ bookmarks, sets }),
  put: (k) => { keepSets(k.sets); setBookmarks([...k.bookmarks]); if (current[0]) renderPanel(current[0]); },
  files: async () => {
    const folders = await Promise.all(layouts.map(async ({ base }) => {
      const x = base === layout.base ? site : await fetchJson<Site>(`${base}/site.json`, { what: "a page layout" });
      return { base, ayat: Object.values(x.ayat ?? {}).map((a) => a.file) };
    }));
    return offlineFiles(index, `/${dataPath()}`, folders, [`/${INDOPAK.file}${typeof __FONT_IP_V__ === "string" ? `?v=${__FONT_IP_V__}` : ""}`]);
  },
});
const credits = $<HTMLDetailsElement>("credits");
credits.addEventListener("toggle", () => { if (credits.open && !$("credits-list").firstChild) $("credits-list").innerHTML = creditsHtml("Capacitor" in globalThis); });
$("credits-list").addEventListener("click", async (e) => {
  const b = (e.target as Element).closest<HTMLElement>("[data-licence]"), li = b?.closest("li");
  if (!b || !li) return;
  const shown = li.querySelector("pre");
  b.setAttribute("aria-expanded", String(!shown));
  if (shown) { shown.remove(); return; }
  const pre = document.createElement("pre");
  pre.lang = "en";
  pre.dir = "ltr";
  pre.tabIndex = 0;
  li.append(pre);
  try {
    const got = await fetch(b.dataset.licence!);
    if (!got.ok || (got.headers.get("content-type") ?? "").includes("html")) throw new Error(`HTTP ${got.status}`);
    pre.textContent = await got.text();
  } catch (x) { console.error(x); pre.textContent = t("The licence could not be loaded. Check the connection and try again."); }
});

// --- the other options: three folded groups and a filter ---------------------------------------------------------

/** What the reader has open and typed, kept across redraws. */
let allOpen = false;
/** "Read so in …" opened. */
let readSoOpen = false;
const openGroups = new Set<string>();
let optFilter = "";
/** A filter with no more matches than this opens its groups by itself. */
const FILTER_OPENS = 40;

/** A sūrah, or sūrah:āyah, as typed into the filter. */
const PLACE_TYPED = /^\d+(:\d*)?$/u;
/** The sūrahs named last: every option is held to the one query. */
let namedFor: [q: string, places: string[]] = ["", []];
/** The places a filter asks for: the numbers typed, else those of the sūrahs it names. */
function placesTyped(q: string): string[] {
  if (PLACE_TYPED.test(q)) return [q];
  if (namedFor[0] !== q) namedFor = [q, surahPlaces(site.surahs, q)];
  return namedFor[1];
}
/** Does an option match the filter: a sūrah, by number or name, or sūrah:āyah (either numbering), an Arabic word (vowel
 *  marks ignored), else its name. */
function matches(k: CatKey, q: string): boolean {
  if (PLACE_TYPED.test(q)) return !!k.slot && placeAsked(q, ayahOf(k.slot), k.verse);
  if (!!k.slot && placesTyped(q).some((p) => placeAsked(p, ayahOf(k.slot!), k.verse))) return true;
  if (/[\u0600-\u06ff]/u.test(q)) {
    const words = [k.word ?? "", k.label ?? "", k.sublabel ?? "", ...(isArabic() ? [term(k.label ?? ""), term(k.sublabel ?? "")] : []), ...(k.kind === "farsh" ? k.wujuh.map((w) => farshText(w.wajh)) : [])];
    return words.some((w) => foldArabic(w).includes(foldArabic(q)));
  }
  return foldLatin(`${k.label ?? ""} ${k.sublabel ?? ""}`).includes(foldLatin(q));
}

/** The catalogue's options the page does not have. */
function others(r: Reading): CatKey[] {
  const onPage = new Set(r.keys.map((k) => k.cat.key));
  return catalogues.get(r.rawi)!.keys.filter((k) => offered(k) && !onPage.has(k.key));
}
/** What the groups under "All choices" hold: the options the page does not have, and for a place typed or named every one there,
 *  the page's own among them (one of the whole muṣḥaf is at the words of the page it can change). */
function listedKeys(r: Reading, q: string): CatKey[] {
  const places = placesTyped(q);
  if (!places.length) return others(r).filter((k) => !q || matches(k, q));
  const here = new Set(r.keys.filter((k) => k.slots.some((slot) => places.some((p) => placeAsked(p, ayahOf(slot), verseOf(r.view, slot))))).map((k) => k.cat.key));
  return catalogues.get(r.rawi)!.keys.filter((k) => offered(k) && (here.has(k.key) || matches(k, q)));
}
/** A row of those groups. One of the page's own has its row above already, which keeps the id. */
const listedRow = (r: Reading, k: CatKey): string => {
  const pk = r.keys.find((x) => x.cat.key === k.key) ?? null;
  return pk ? optRow(k, pk, r).replace(` id="opt-`, ` data-row="`) : optRow(k, null, r);
};
const GROUPS: [id: string, title: () => string, has: (k: CatKey) => boolean][] = [
  ["rawi", () => t("Through the whole muṣḥaf"), (k) => k.scope !== "place"],
  ["places", () => t("At one place only (uṣūl)"), (k) => k.scope === "place" && k.kind === "usul"],
  ["farsh", () => t("At one word only (farsh)"), (k) => k.kind === "farsh"],
];
function groupsHtml(r: Reading): string {
  const q = optFilter.trim();
  const found = listedKeys(r, q);
  if (!found.length) return `<div class="empty">${t("No option matches “{0}”.", esc(q))}</div>`;
  return GROUPS.map(([id, title, has]) => {
    const ks = found.filter(has);
    if (!ks.length) return "";
    const isOpen = openGroups.has(id) || (q !== "" && found.length <= FILTER_OPENS);
    return `<details class="grp" data-g="${id}"${isOpen ? " open" : ""}><summary>${title()} (${num(ks.length)})</summary>` +
      `<div class="rows">${isOpen ? ks.map((k) => listedRow(r, k)).join("") : ""}</div></details>`;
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
  if (a.dataset.set !== undefined) return `[data-set="${a.dataset.set}"]`;
  if (a.dataset.tariq !== undefined) return `[data-tariq="${q(a.dataset.tariq)}"]`;
  if (a.dataset.undo !== undefined) return "[data-undo]";
  if (a.tagName === "SUMMARY" && a.parentElement!.classList.contains("readso")) return "details.readso > summary";
  const g = a.closest<HTMLElement>("details.grp")?.dataset.g;
  if (a.tagName === "SUMMARY") return g ? `details[data-g="${g}"] > summary` : "details.all > summary";
  return a.dataset.resetAll !== undefined ? "[data-reset-all]" : null;
}

/** For a rāwī with other ways, at the head of the choices: the switch, and while such a reading is shown its warning and
 *  the ways that give it (src/beside.ts). */
function tariqOf(r: Reading): string {
  const tree = ways();
  if (!tree) return "";
  const cat = catalogues.get(r.rawi)!, w = cat.relations?.ways;
  let readSo = "";
  if (w && !r.refusal) {
    const whole = readingChoice(cat, r.settled.choice);
    readSo = readSoHtml(standing(w, (k) => whole[k]), w.ways.length, readSoOpen, joined);
  }
  return tariqHtml(r.rawi, tree.besides) + readSo;
}
function renderPanel(r: Reading) {
  const rawi = r.rawi, name = NAMES[rawi] ?? rawi;
  const nSet = Object.keys(choices[rawi] ?? {}).length + Object.keys(atStop[rawi] ?? {}).length;
  const head = `<div class="ph"><span class="count">${nSet ? t("{0} changed from {1}’s default", nSet, esc(name)) : t("{0}’s default reading", esc(name))}</span>` +
    `<button data-reset-all ${nSet ? "" : "disabled"}>${t("Reset all")}</button></div>` +
    (undo?.rawi === rawi ? `<div class="undone" role="status"><span>${esc(undo.said)}</span><button data-undo>${t("Undo")}</button></div>` : "");
  const rest = others(r).length;
  const all = `<details class="all"${allOpen ? " open" : ""}><summary><span>${t("All of {0}’s choices", esc(name))}</span><span class="n">${t("{0} more", rest)}</span></summary>` +
    `<div class="filter"><input type="search" id="opt-filter" autocomplete="off" spellcheck="false" aria-label="${t("Filter the other options")}" ` +
    `placeholder="${t("Name, sūrah:āyah, or a word")}" value="${esc(optFilter)}"></div><div id="opt-groups">${rest ? groupsHtml(r) : ""}</div></details>`;
  const rk = r.keys.filter((k) => k.cat.scope !== "place"), pl = r.keys.filter((k) => k.cat.scope === "place");
  const body = `<div class="psec"><h3 class="sr-only">${t("On this page")} (${num(r.keys.length)})</h3>` +
    (r.keys.length ? "" : `<div class="empty">${t("No option of {0} on this page.", esc(name))}</div>`) +
    (rk.length ? `<div class="sub sr-only">${t("Through the whole muṣḥaf")}</div>` : "") + rk.map((k) => optRow(k.cat, k, r)).join("") +
    (pl.length ? `<div class="sub">${t("At one place only")}</div>` : "") + pl.map((k) => optRow(k.cat, k, r)).join("") + `</div>`;
  const focus = panelFocus(), had = panelBody.contains(document.activeElement) ? (document.activeElement as HTMLElement) : null;
  const setting = !!had && (had.id === "set-name" || had.dataset.setSave !== undefined || had.dataset.setCancel !== undefined);
  const field = document.activeElement, caret = field instanceof HTMLInputElement && panelBody.contains(field) ? field.selectionStart : null;
  const scroll = panel.scrollTop;
  panelBody.innerHTML = diffsHtml() + tariqOf(r) + head + body + setsHtml(rawi) + (rest ? all : "");
  panel.scrollTop = scroll;
  if (focus) {
    const el = panelBody.querySelector<HTMLElement>(focus);
    el?.focus({ preventScroll: true });
    if (el instanceof HTMLInputElement && caret !== null) el.setSelectionRange(caret, caret);
  }
  // the control pressed is gone, or shut: its nearest (never the document's body)
  if (had && !panelBody.contains(document.activeElement)) {
    for (const sel of [...(setting ? ["[data-set-new]", `.set[aria-pressed="true"]`] : []), "[data-undo]", "[data-reset-all]:not([disabled])", `.opt [aria-checked="true"]`, "[data-set-new]"]) {
      const el = panelBody.querySelector<HTMLElement>(sel);
      if (el) { el.focus({ preventScroll: true }); break; }
    }
  }
  // how many choices this page has: the foot line's button and the tab; comparing, the tab is the differences'
  const n = r.keys.length, differs = cmpRawi ? current[0]?.differs?.size ?? 0 : null;
  $("mtab-label").textContent = differs === null ? t("Choices") : t("Differences");
  $("mtab-n").textContent = differs !== null ? num(differs) : n ? num(n) : "";
  optBtn.textContent = !n ? t("Choices") : n === 1 ? t("1 choice") : t("{0} choices", n);
  optBtn.setAttribute("aria-label", `${t("{0} on this page", optBtn.textContent!)}${nSet ? `${t(", ")}${t("{0} set", nSet)}` : ""}`);
  fitMargin();
}
/** Comparing: the words of this page the two read differently, each as the two write it (the other's first, muted), over
 *  the choices; a press opens the word's card on both pages. */
function diffsHtml(): string {
  const r = current[0];
  if (!cmpRawi || !r?.differs || !r.beside) return "";
  const other = r.beside.view;
  const pairs = [...r.differs].sort(compareSlots).flatMap((slot) => {
    const a = wordOf(r.view, slot), b = wordOf(other, slot);
    if (!a || !b) return [];
    const said = t("{0} and {1}", a.text ?? "", b.text ?? "");
    return [`<button data-diff="${esc(slot)}" aria-label="${esc(said)}"><span class="o">${itemSVG(b)}</span>` +
      `<span class="m">${itemSVG(a)}</span></button>`];
  }).join("");
  const n = r.differs.size;
  return `<div class="diffs"><p>${differSaid(n, `<b>${num(n)}</b>`)}</p>` +
    (pairs ? `<div class="pairs" dir="rtl">${pairs}</div><p class="note">${t("Press a word to see it on both pages with what rules it.")}</p>` : "") +
    `<div class="nextbar"><button data-next-diff><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg>${t("Next page where they differ")}</button>` +
    `<p class="note" id="diff-next-msg" role="status"></p></div></div>` +
    `<h3 class="ph-h">${t("{0}’s choices", esc(NAMES[r.rawi] ?? r.rawi))}</h3>`;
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
  const at = e.target as HTMLElement;
  const rawi = rawiSel.value;
  const sum = at.closest("summary");
  if (sum) {   // (before the fold opens or shuts: its rows are drawn when it opens)
    closeWhy();
    const d = sum.parentElement as HTMLDetailsElement, g = d.dataset.g, v = d.dataset.v;
    if (v !== undefined) { if (d.open) openVerses.delete(v); else openVerses.add(v); return; }
    if (d.classList.contains("readso")) { readSoOpen = !d.open; return; }
    if (!g) { allOpen = !d.open; return; }
    if (d.open) { openGroups.delete(g); return; }
    openGroups.add(g);
    const rows = d.querySelector(".rows")!, r = current[0], q = optFilter.trim();
    const has = GROUPS.find(([id]) => id === g)![2];
    if (!rows.firstChild) rows.innerHTML = listedKeys(r, q).filter(has).map((k) => listedRow(r, k)).join("");
    return;
  }
  const b = at.closest("button");
  if (!b) { if (!at.closest(".why")) closeWhy(); return; }
  if (b.dataset.diff !== undefined) {
    const slot = b.dataset.diff;
    cardFrom(() => panelBody.querySelector<HTMLElement>(`[data-diff="${CSS.escape(slot)}"]`), { slot, r: current[0] });
  }
  else if (b.dataset.nextDiff !== undefined) void nextDiffering();
  else if (b.dataset.tariq !== undefined) void setRawi(b.dataset.tariq);   // (the page stays)
  else if (b.dataset.key !== undefined) {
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
    else {
      const before = current[0].view;
      void setExplicit(rawi, press(catalogues.get(rawi)!, choices[rawi] ?? {}, k.key, w, pk ? pk.here[0] : k.wujuh[0].wajh)).then(() => showChanged(before));
    }
  } else if (b.dataset.switch !== undefined) {
    const { k, pk, w } = rowOf(b.dataset.switch, +b.dataset.to!);
    const y = whyOf(k, pk, rawi, w);
    if (y?.blockers) setExplicit(rawi, press(catalogues.get(rawi)!, cleared(rawi, y.blockers), k.key, w, pk ? pk.here[0] : k.wujuh[0].wajh));
  } else if (b.dataset.reset !== undefined) {
    setExplicit(rawi, cleared(rawi, [b.dataset.reset]));
  } else if (b.dataset.resetAll !== undefined) {
    replaceAll(rawi, { choices: {}, atStop: {} }, t("Every option is back to its default."));
  } else if (b.dataset.undo !== undefined) {
    const back = undo?.back;
    undo = null;
    back?.();
  } else if (b.dataset.setNew !== undefined) nameSet(rawi);
  else if (b.dataset.setSave !== undefined) saveSet(rawi);
  else if (b.dataset.setCancel !== undefined) {
    naming = null;
    renderPanel(current[0]);
  } else if (b.dataset.set !== undefined) {
    const s = sets[rawi]?.[+b.dataset.set];
    if (s && !sameChosen(s, chosenNow(rawi))) { naming = null; replaceAll(rawi, s, t("Reading by the set {0}.", s.name)); }
  } else if (b.dataset.setX !== undefined) {
    const was = sets, s = sets[rawi]?.[+b.dataset.setX];
    if (!s) return;
    keepSets(withoutSet(sets, rawi, s.name));
    const i = +b.dataset.setX;
    undo = { rawi, said: t("Removed the set {0}.", s.name), back: () => { keepSets(was); renderPanel(current[0]); focusAt(panelBody, "[data-set]", i, "[data-set-new]"); } };
    renderPanel(current[0]);
    focusAt(panelBody, "[data-set-x]", i, "[data-set-new]");
  } else if (b.dataset.go !== undefined) {
    const key = b.closest(".opt")!.id.slice(4);
    jump(+b.dataset.go);
    setTimeout(() => flash(key), 50);
  }
});
panelBody.addEventListener("input", (e) => {
  const f = e.target as HTMLInputElement;
  if (f.id === "set-name") { naming = f.value; return; }
  if (f.id !== "opt-filter") return;
  optFilter = f.value;
  why = null;
  $("opt-groups").innerHTML = groupsHtml(current[0]);
});
panelBody.addEventListener("keydown", (e) => {
  const at = e.target as HTMLElement;
  if (e.key === "Enter" && at.id === "set-name") { e.preventDefault(); saveSet(rawiSel.value); return; }
  if (e.key === "Escape" && at.id === "set-name") {
    e.preventDefault();
    e.stopPropagation();   // (the naming is shut, not the margin)
    naming = null;
    renderPanel(current[0]);
    panelBody.querySelector<HTMLElement>("[data-set-new]")?.focus();
    return;
  }
  const group = at.closest("[role=radiogroup]");
  const key = across(e.key), d = key === "ArrowDown" || key === "ArrowRight" ? 1 : key === "ArrowUp" || key === "ArrowLeft" ? -1 : 0;
  if (!group || !d) return;
  e.preventDefault();
  e.stopPropagation();   // (never a turn of the page)
  const all = [...group.querySelectorAll<HTMLButtonElement>("button")], to = all[(all.indexOf(at as HTMLButtonElement) + d + all.length) % all.length];
  to.focus();
  if (to.getAttribute("aria-disabled") !== "true") to.click();
});
// a press anywhere outside the panel shuts the line (the path, not the target: the panel redraws itself on a press)
document.addEventListener("click", (e) => { if (!e.composedPath().includes(panel)) closeWhy(); });

function flash(key: string) {
  const el = document.getElementById(`opt-${key}`);
  if (!el) return;
  const word = margin.card ? selected : null, asked = cardHolds();
  setMargin(mg.openTab(margin, "choices", column()));
  if (asked) { cardBack = null; el.querySelector<HTMLElement>(`[aria-checked="true"], button`)?.focus({ preventScroll: true }); }
  if (word) { held = { page: current[0].page, slot: word }; fitMargin(); }
  // scroll the pane only (scrollIntoView would move the page too)
  panel.scrollTo({ top: panel.scrollTop + el.getBoundingClientRect().top - panel.getBoundingClientRect().top - panel.clientHeight / 3, behavior: "smooth" });
  el.classList.add("flash");
  setTimeout(() => el.classList.remove("flash"), 1600);
}

// --- the word card ----------------------------------------------------------------------------------------------

/** The āyah indexes that have arrived (Go to's own), for the card. */
const ayahNow = new Map<string, AyahIndex>();
/** Where the word is, in the rāwī's own numbering, as one line (src/card.ts). The word's number in an āyah that no end
 *  on the page begins needs the āyah index; the card is drawn again when it comes. */
function placeNote(r: Reading, slot: string): string {
  const num = numberingOf(r.rawi);
  let p = wordPlace(r.view, slot);
  if (p.word === null && p.ayah !== null && num) {
    const ix = ayahNow.get(num.file);
    if (ix) p = wordPlace(r.view, slot, ayahPage(ix, p.surah, p.ayah) === r.page);
    else void ayahIndexOf(r.rawi)?.then((got) => { ayahNow.set(num.file, got); if (selected === slot && !card.hidden) openCard(slot); }, () => {});
  }
  return `<div class="where">${esc(said(placeLine(p, num?.name)))}</div>`;
}

/** The rukūʿ that ends after this word, when the rukūʿ marks are shown: the print's three numbers. */
function rukuNote(v: PageView, slot: string): string {
  const m: RukuMark | undefined = rukuBox.checked ? v.ruku?.marks[slot] : undefined;
  if (!m) return "";
  const bold = (n: number) => `<b>${num(n)}</b>`;
  return `<div class="note ruku-note">${t("Rukūʿ ends here (13-line Indo-Pak):")} ${t("{0} in the sūrah", bold(m.in_surah))} · ${t("{0} āyāt", bold(m.ayat))}` +
    ` · ${m.in_juz == null ? t("no number in the juzʾ in the print") : t("{0} in the juzʾ", bold(m.in_juz))}</div>`;
}

/** Whose word the card is of: comparing, the page it was tapped on. */
let cardRawi: string | null = null;
/** What asked for the card, found again (it may have been drawn anew meanwhile); null: a tap or a press on the drawing. */
let cardBack: (() => HTMLElement | null) | null = null;
/** A card asked for by a control, or by a word of the text: the focus goes into it, and back when it shuts. */
function cardFrom(back: () => HTMLElement | null, hit: { slot: string; r: Reading }) {
  showWord(hit);
  if (!margin.card) return;
  cardBack = back;
  card.focus({ preventScroll: true });
}
/** Whether the focus is in the card, and shows as the keys' (asked while it is there). */
const cardHolds = () => (card.contains(document.activeElement) ? { keys: document.activeElement!.matches(":focus-visible") } : null);
/** The card is gone and had the focus: to what asked for it, else, for the keys, to the page's words. */
function fromCard({ keys }: { keys: boolean }) {
  const to = cardBack?.() ?? null, asked = cardBack !== null;
  cardBack = null;
  if (to && to.getClientRects().length && !to.closest("[inert]")) to.focus({ preventScroll: true });
  else if (asked || keys) (wordStops() ?? main).focus({ preventScroll: true });
}
/** The card's control `a` as a selector that finds it again when the card is drawn anew. */
function cardControl(a: HTMLElement): string | null {
  for (const k of ["act", "opt", "stop", "readon", "form", "start", "value"]) {
    const v = a.dataset[k];
    if (v !== undefined) return v ? `[data-${k}="${CSS.escape(v)}"]` : `[data-${k}]`;
  }
  if (a.matches(".ch .x")) return ".ch .x";
  const v = a.tagName === "SUMMARY" ? a.parentElement!.dataset.v : undefined;
  return v === undefined ? null : `details[data-v="${CSS.escape(v)}"] > summary`;
}
function closeCard() {
  const had = cardHolds();
  if (margin.card) setMargin(mg.closeCard(margin));
  if (selected) { selected = null; paint(); }
  if (had) fromCard(had);
}
function openCard(slot: string) {
  const whose = cardRawi ?? rawiSel.value, near = [...surfaces().map((x) => x.r), ...current].filter((x) => x.rawi === whose);
  const r = readingOf(near.find((x) => holds(x.view, slot)) ?? near[0] ?? current[0], slot);
  const it = wordOf(r.view, slot);
  if (!it) { const had = cardHolds(); if (margin.card) setMargin(mg.closeCard(margin)); if (had) fromCard(had); return; }
  needShawahid();
  const shown = new Set<string>();   // the verses this card has: one that gives two of its rulings is written once
  // (a word redrawn by the stop is not changed by a choice: the stop says so itself)
  const ch = changedSlots(r.base, r.view).has(slot) && r.showing === "choice" && !r.stops?.slots.has(slot);
  const items = cardItems(r, slot, it, shown, true);
  const was = cardFocus && !card.hidden && card.dataset.slot === slot ? card.querySelector(cardFocus)?.getBoundingClientRect().top : undefined;
  // (drawn again for the same word, its body stays where it was scrolled to)
  const scrolled = card.dataset.slot === slot && !card.hidden ? card.querySelector(".cbody")?.scrollTop ?? 0 : 0;
  // (drawn again, the focus in the card stays on its control; for another word it is the card's own)
  const had = card.contains(document.activeElement) ? (document.activeElement as HTMLElement) : null;
  const keptAt = had && had !== card && card.dataset.slot === slot ? cardControl(had) : null;
  card.dataset.slot = slot;
  const stopHead = stopControl(r, slot);
  card.innerHTML = `<div class="ch"><div class="cw" id="card-words">${cardWords(r, slot, it)}` +
    (DEV ? `<span class="slot">${esc(slot)}</span>` : "") + `</div><button class="x ib" aria-label="${t("Close the word card")}">${CLOSE_ICON}</button></div>` +
    `<div class="cbody">` + placeNote(r, slot) + stopHead.notes + rukuNote(r.view, slot) +
    (it.text == null ? `<div class="note">${t("No written text for this rāwī here; Ḥafṣ’s is drawn in grey.")}</div>` : "") +
    (ch ? `<div class="note"><span class="tag">${t("changed by your choices")}</span></div>` : "") +
    otherReading(r, slot) +
    (items.length ? `<ul>${items.join("")}</ul>` : r.stops?.on.has(slot) ? "" : `<div class="note">${r.stops?.slots.has(slot) ? t("No rule on this word.") : t("No rule on this word in the joined reading.")}</div>`) +
    stopSection(r, slot, shown) + `<div class="act-note" role="status"></div></div>` + cardFoot(stopHead.button, cardActs(r, slot));
  const body = card.querySelector<HTMLElement>(".cbody")!;
  setMargin(mg.openCard(margin));
  body.scrollTop = scrolled;
  card.querySelector("button")!.addEventListener("click", closeCard);
  card.querySelectorAll<HTMLElement>("[data-act]").forEach((b) => b.addEventListener("click", () => void actOn(r, slot, b.dataset.act as Act)));
  card.querySelectorAll<HTMLElement>("[data-opt]").forEach((a) => a.addEventListener("click", () => flash(a.dataset.opt!)));
  card.querySelector<HTMLElement>("[data-stop]")?.addEventListener("click", () => void stopHere(r, slot));
  card.querySelector<HTMLElement>("[data-readon]")?.addEventListener("click", () => readOn(r, slot));
  for (const [kind, by] of [["form", setStopForm], ["start", setStopStart], ["value", setStopValue]] as const) {
    const set = (i: number) => { const on = askedFor(r, slot); if (on) by(on, i); };
    card.querySelectorAll<HTMLElement>(`[data-${kind}]`).forEach((b) => b.addEventListener("click", () => set(+b.dataset[kind]!)));
    const forms = [...card.querySelectorAll<HTMLElement>(`[data-${kind}]:not([disabled])`)];
    forms.forEach((b, i) => b.addEventListener("keydown", (e) => {
      // a radio group: the arrows move and choose (the card's own keys: they never turn the page)
      const key = across(e.key), d = key === "ArrowDown" || key === "ArrowRight" ? 1 : key === "ArrowUp" || key === "ArrowLeft" ? -1 : 0;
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
    else if (cardFocus === "[data-stop]") body.scrollTop = 0;
    // a way just chosen stays under the finger, though the verse of the one before it has closed, and its own verse is in sight
    if (to && was !== undefined) body.scrollTop += to.getBoundingClientRect().top - was;
    (to?.closest(".way") ?? to)?.scrollIntoView({ block: "nearest" });
    cardFocus = null;
  }
  if (had && !card.contains(document.activeElement)) ((keptAt && card.querySelector<HTMLElement>(keptAt)) || card).focus({ preventScroll: true });
}

/** What rules a word, as the card lists it: what differs from Ḥafṣ first. The verses written are added to `shown`, so that
 *  one that gives two of the rulings is written once; `changes`: with the buttons to the choices. */
function cardItems(r: Reading, slot: string, it: Extract<Item, { t: "word" }>, shown: Set<string>, changes: boolean, only?: string): string[] {
  const rules = cardRules(r.view, it).filter((x) => only === undefined || x.cat === only);
  const onPage = new Set(changes ? r.keys.map((k) => k.cat.key) : []);
  const labelled = saidLabeller(catalogues.get(r.rawi)!);
  const change = (k: CatKey | undefined) => (k && onPage.has(k.key) ? `<button class="change" data-opt="${esc(k.key)}">${t("Change")}</button>` : "");
  // (the word's own option at the stop: where it has a choice, the stop's part of the card names the value; where it has
  // none, the rule's line has its pages)
  const own1 = r.stops?.on.get(slot)?.row?.o;
  const ofOwn = (x: { cat: string }) => own1 !== undefined && own1[0].split("@")[0] === x.cat;
  const items = rules.filter((x) => !(ofOwn(x) && own1![1].length > 1)).map((x) => {
    const k = keyOf(r.rawi, `${x.cat}@${x.slot}`) ?? keyOf(r.rawi, x.cat);
    const cites = k ? citesOf(k, x.wajh) : ofOwn(x) ? citeLine(own1![1][0][1]) : "";
    const verse = x.cat === FEATURE_CAT ? farshVerse(x.slot, r.rawi) : ruleVerse(x.cat, r.rawi, x.wajh, x.slot);
    // a farsh feature (ishmām, ikhtilās) has no catalogue key: its name from labels.ts FEATURE_LABELS
    const feat = x.cat === FEATURE_CAT && Object.hasOwn(FEATURE_LABELS, x.wajh) ? featureName(x.wajh)! : null;
    // a rule of a stop that he reads one way has no key: its name from the stop data (src/stops.ts `rule_names`)
    const own = !k && r.stops?.slots.has(slot) ? r.stops.bundle?.rule_names?.[x.cat]?.[x.wajh] : undefined;
    let head = k ? keyText(k) : feat ? t("farsh") : "";
    let name = feat ? esc(feat) : own ? dataName(own)
      : k && (k.kind === "farsh" || k.labels?.[x.wajh]) ? wajhText(k, x.wajh) : "";
    if (!name) {
      // a place past the catalogue's own: the labels of its category (labels.ts); never an id
      const l = labelled(x);
      if (!l) return "";
      head = "";
      name = esc(l.legend);
    }
    const beside = !x.with ? "" : x.with === "next" ? t(", with the next word") : t(", with the word before");
    return `<li>${head ? `<h3>${head}</h3>` : ""}<p>${name}${beside}${x.differs ? `<span class="tag">${t("differs from Ḥafṣ")}</span>` : ""}</p>` +
      `${shahidHtml(verse, cites, shown, change(k))}</li>`;
  }).filter(Boolean);
  // al-lāt stopped on with a hāʾ: what the square under its lām says (src/madd.ts `lightLamAt`)
  if (lightLamAt(slot, it.text ?? "") !== null) items.push(`<li><b>${t("The empty square under the lām: tarqīq, a light lām")}</b></li>`);
  const fk = keyOf(r.rawi, `farsh:${slot}`);
  if (fk) {
    items.push(`<li>${t("Farsh, {0} wujūh:", fk.wujuh.length)}${fk.wujuh.map((w) => ` ${wordSVG(farshText(w.wajh))}`).join("")}` +
      `${shahidHtml(keyShahid(fk, r.rawi), citesOf(fk), shown, change(fk))}</li>`);
  } else if (it.farsh) {
    items.push(`<li>${t("A farsh word of {0} here (no choice).", esc(NAMES[r.rawi]))}${shahidHtml(farshVerse(slot, r.rawi), "", shown)}</li>`);
  } else {
    // a word the readers differ on and he reads as Ḥafṣ does: its verse, unless a rule above has given it
    const s = farshVerse(slot, r.rawi);
    if (s && !s.verses.every((n) => shown.has(`${s.poem} ${n}`))) items.push(`<li>${t("The readers differ on this word.")}${shahidHtml(s, "", shown)}</li>`);
  }
  return items;
}
/** A word at the head of its card: as this rāwī has it, and where Ḥafṣ differs, his. */
function cardWords(r: Reading, slot: string, it: Extract<Item, { t: "word" }>): string {
  const word = (svg: string, whose: string, cls: string) => `<span class="${cls}">${svg}<small>${esc(whose)}</small></span>`;
  return word(itemSVG(it, ownHamzah(r.stops?.joined.get(slot))), NAMES[r.rawi] ?? r.rawi, "mine") +
    (it.hafs && it.hafs !== it.text ? word(wordSVG(it.hafs), t("Ḥafṣ"), "hafs") : "");
}

/** Comparing: what the other rāwī has where the two differ, over the word's rulings. */
function otherReading(r: Reading, slot: string): string {
  const other = r.differs?.has(slot) ? r.beside : undefined, it = other && wordOf(other.view, slot);
  if (!other || !it) return "";
  const mine = wordOf(r.view, slot), labelled = saidLabeller(catalogues.get(other.rawi)!);
  // his rulings on it that this one has not, by name
  const own = new Set(mine ? cardRules(r.view, mine).map((x) => `${x.cat}:${x.wajh}`) : []);
  const names = [...new Set(cardRules(other.view, it).filter((x) => !own.has(`${x.cat}:${x.wajh}`)).map((x) => labelled(x)?.legend).filter((x) => x !== undefined))];
  return `<div class="other"><span>${esc(NAMES[other.rawi] ?? other.rawi)}</span>${itemSVG(it)}` +
    `${mine && drawnText(mine) === drawnText(it) ? `<small>${t("written the same")}</small>` : ""}${names.length ? `<small>${esc(names.join(t("; ")))}</small>` : ""}</div>`;
}

// --- the āyah of the word: bookmarked, shared; a mistake reported -------------------------------------------------------

type Act = "mark" | "share" | "report" | "send" | "copy";
/** The bookmark on the āyah of a word, if there is one. */
const ayahMark = (r: Reading, a: PageAyah | null) => a && bookmarks.find((b) => b.of === "ayah" && b.rawi === r.rawi && b.surah === a.surah && b.ayah === a.ayah);
function cardActs(r: Reading, slot: string): string {
  const a = ayahAt(r.view, slot);
  if (!a) return "";
  const on = !!ayahMark(r, a);
  const act = (name: Act, icon: string, short: string, full: string, more = "") =>
    `<button data-act="${name}" aria-label="${esc(full)}"${more}>${icon}<span aria-hidden="true">${short}</span></button>`;
  return act("mark", MARK_ICON, on ? t("Bookmarked") : t("Bookmark"), on ? t("Āyah bookmarked") : t("Bookmark āyah"), ` aria-pressed="${on}"`) +
    act("share", SHARE_ICON, t("Share"), t("Share āyah")) + act("report", FLAG_ICON, t("Report"), t("Report a mistake"));
}
const cardFoot = (...acts: string[]) => (acts.join("") ? `<div class="cfoot">${acts.join("")}</div>` : "");
/** A rāwī's page read by the reader's options, joined. */
async function joinedView(rawi: string, page: number): Promise<PageView> {
  const pack = await loadPack(rawi, page), cat = catalogues.get(rawi) ?? await loadCat(rawi);
  try { return resolve(pack, pageChoice(pack, wholeChoice(cat, settled(rawi, cat).choice)).choice); }
  catch (e) { if (!(e instanceof Refused)) throw e; return defaultOf(pack); }
}
/** The whole āyah of a word, with what of it is on the pages beside. */
async function wholeAyah(r: Reading, slot: string): Promise<PageAyah | null> {
  const parts = ayatOf(await joinedView(r.rawi, r.page)), i = parts.findIndex((a) => a.slots.includes(slot));
  if (i < 0) return null;
  let a = parts[i], first = r.page, last = r.page, open = i === 0 && !a.begins;
  while (open && allPages.includes(first - 1)) {
    const on = ayatOf(await joinedView(r.rawi, --first)), z = on[on.length - 1];
    if (!z || z.end !== null || z.surah !== a.surah) break;
    a = { ...a, slots: [...z.slots, ...a.slots], words: [...z.words, ...a.words] };
    open = on.length === 1 && !z.begins;
  }
  while (a.end === null && allPages.includes(last + 1)) {
    const z = ayatOf(await joinedView(r.rawi, ++last))[0];
    if (!z || z.surah !== a.surah) break;
    a = { ...a, slots: [...a.slots, ...z.slots], words: [...a.words, ...z.words], end: z.end, ayah: z.ayah };
  }
  return a;
}
async function copyText(text: string): Promise<boolean> {
  try { await navigator.clipboard.writeText(text); return true; }
  catch {
    // (a browser that gives no clipboard to the page: the old way, by a selection)
    const f = document.createElement("textarea");
    f.value = text;
    f.className = "sr-only";
    document.body.append(f);
    f.select();
    const ok = document.execCommand("copy");
    f.remove();
    return ok;
  }
}
/** A reading's full name as a report writes it, in English. */
function inEnglish(id: string): string {
  const of = site.ruwat.find((x) => x.id === rawiOf(id))?.full ?? id, b = beside.tree?.besides.find((x) => x.id === id);
  return b ? `${of} · ${b.name.en}` : of;
}
function reportOf(r: Reading, slot: string): Report {
  const it = wordOf(r.view, slot), on = r.stops?.on.get(slot), label = on?.row?.f[on.form]?.[0];
  return {
    rawi: inEnglish(r.rawi), page: `page ${r.page}, ${layout.rows} lines${layout.id === "indopak15" ? " (Indo-Pak)" : ""}`, place: `${placeLine(wordPlace(r.view, slot), numberingOf(r.rawi)?.name)} [${slot}]`,
    word: (it && drawnText(it)) ?? "",
    choices: Object.entries(choices[r.rawi] ?? {}).map(([k, w]) => `${keyName(keyOf(r.rawi, k), true)}: ${wajhName(keyOf(r.rawi, k), w, true)}`),
    stop: on ? (label ? r.stops?.bundle?.labels[label]?.en ?? label : "its plain stop") : null,
    shown: `${script} script, ${pauses ? "indopak" : print && usesPrint(layout.id, false, settings.free) ? "madinah (16-line print’s)" : "madinah"} signs, sajdahs: ${settings.sajdahs}`, version: versionLine(readingsOf(r.rawi).index),
  };
}
async function actOn(r: Reading, slot: string, act: Act) {
  const say = (html: string) => { const n = card.querySelector(".act-note"); if (n) { n.innerHTML = html; n.scrollIntoView({ block: "nearest" }); } };
  if (act === "report") {
    say(`<p>${t("Share this word’s details with someone who can pass them on to us, or send them by a form on GitHub, which is public and needs an account. Nothing is sent until you send it.")}</p>` +
      `<div class="acts"><button data-act="send">${t("Share the details")}</button><a class="btn" target="_blank" rel="noopener" href="${esc(reportUrl(reportOf(r, slot)))}">${t("Open the form")}</a><button data-act="copy">${t("Copy the details")}</button></div>`);
    for (const x of ["send", "copy"] as const) card.querySelector<HTMLElement>(`.act-note [data-act=${x}]`)!.addEventListener("click", () => void actOn(r, slot, x));
    return;
  }
  if (act === "send") {
    const text = reportBody(reportOf(r, slot));
    if (await sendText(text) === "none") say(await copyText(text) ? t("Copied: paste it in a message.") : t("It could not be copied."));
    return;
  }
  if (act === "copy") { say(await copyText(reportBody(reportOf(r, slot))) ? t("Copied.") : t("It could not be copied.")); return; }
  let a: PageAyah | null = null;
  try { a = await wholeAyah(r, slot); } catch (e) { console.error(e); }
  if (!a) { say(t("The whole āyah could not be loaded. Check the connection and try again.")); return; }
  if (act === "mark") {
    const was = ayahMark(r, a);
    setBookmarks(was ? bookmarks.filter((b) => b !== was) : toggled(bookmarks, { rawi: r.rawi, slot: a.slots[0], of: "ayah", surah: a.surah, ayah: a.ayah, at: Date.now() }));
    if (selected === slot) openCard(slot);
    say(was ? t("Bookmark removed.") : t("Bookmarked. Your bookmarks are in Go to."));
    return;
  }
  const name = surahName(a.surah)?.name;
  const text = shareText({ words: a.words, sign: a.end, place: `${SURAH_WORD} ${name ?? ""} ${a.ayah !== null ? arDigits(a.ayah) : ""}`.trim(), rawi: RAWI.get(r.rawi)?.full ?? r.rawi, link: ayahLink(location.origin, r.rawi, a.slots[0]) });
  if (await sendText(text) !== "none") return;
  say(await copyText(text) ? t("Copied, with a link to the āyah: paste it where you like.") : t("It could not be copied."));
}

// --- a stop on the word (the card's "Stop here"; src/stops.ts, engine/src/stops.rs) -------------------------------------

/** "Stop here", while there is no stop on the word (it stands at the card's foot, in sight whatever the length of the
 *  rulings); and what a press came to, if not a stop, said under the place line. */
function stopControl(r: Reading, slot: string): { button: string; notes: string } {
  const none = { button: "", notes: "" };
  if (r.stops?.on.has(slot)) return none;
  const n = stopNote && stopNote.rawi === r.rawi && stopNote.page === r.page && stopNote.slot === slot ? stopNote : null;
  const busy = n?.kind === "loading", ways = waysOf(r.rows?.[slot]);
  return {
    button: `<button class="stopbtn" data-stop${busy ? " disabled aria-busy=\"true\"" : ""}>${STOP_ICON}<span>${busy ? t("Loading the stop…") : t("Stop here")}</span>` +
      `${!busy && ways > 1 ? `<small>${t("{0} ways", ways)}</small>` : ""}</button>`,
    notes: (r.stops?.asked ? `<div class="note">${t("You are stopped on another word; this moves the stop here.")}</div>` : "") +
      (n && !busy ? `<div class="note warn" role="status">${stopNoteText(n, r)}</div>${endNotDrawn(n, r)}` : ""),
  };
}

/** Of a stop an option of the reader's keeps from being drawn: how the word's end is read with it all the same, where the data has
 *  that by the option's values (the length of Warsh's badal before the last letter: engine/src/ends.rs). */
function endNotDrawn(n: StopNote, r: Reading): string {
  const { bundle, row } = n.of ?? {};
  return bundle && row?.l && n.keys?.includes(row.l[0]) ? waysSection(r, bundle, n.slot, row, row.d ?? 0, new Set()) : "";
}

/** The card's part about a stop on its word: the stop drawn, with its forms and the way back. */
function stopSection(r: Reading, slot: string, shown: Set<string>): string {
  const on = r.stops?.on.get(slot), b = r.stops?.bundle;
  if (!on || !b) return "";
  const back = `<button class="readon" data-readon>${t("Read on")}</button><div class="note">` +
    (settingStops(r).has(slot) ? t("Read on joins it to the next word until you turn the page. All the stops: Settings, Stops.") : t("Read on joins it to the next word.")) + `</div>`;
  const head = `<div class="stoph" role="status">${t("Stopped here")}</div>`;
  if (!on.row) return `<div class="stopbox on">${head}<div class="note">${t("Written the same at a stop, and the next word starts the same way.")}</div>${back}</div>`;
  const row = on.row;
  const its = stopItems(row, on.form, on.start, on.value) ?? {};
  const text = (s: string) => Object.hasOwn(b.items[its[s]] ?? {}, "text");
  const lines: string[] = [];
  const verse = (rule: string, wajh = "", at = slot) => ruleVerse(rule, r.rawi, wajh, at);
  // the word: its stop form where its letters change; else how its end is read (engine/src/stops.rs `End`, with pages)
  const end = row.e ? b.ends?.[row.e] : undefined;
  if (text(slot)) lines.push(t("Drawn in its stop form."));
  else if (end) lines.push(esc(term(end.en)) + shahidHtml(verse(`ends:${row.e}`), citeLine(end.cites), shown));
  else lines.push(t("Written the same at a stop."));
  if (its[slot] !== undefined && !text(slot)) {
    const own = b.items[its[slot]] as { rules?: unknown[] | null } | undefined;
    if (own && Object.hasOwn(own, "rules") && !own.rules?.length) lines.push(t("No rule is left on it at the stop."));
    else if (!((row.o?.[1].length ?? 0) > 1 && own?.rules?.length === 1)) lines.push(t("Its rules at the stop are listed above."));
  }
  const next = Object.keys(its).filter((s) => s !== slot);
  if (next.length) lines.push(next.some(text) ? t("The next word is drawn as a fresh start.") : t("The next word is read as a fresh start; its letters do not change."));
  // where the reader starts again, if not at the next word (engine/src/stops.rs, `r`)
  const again = row.r?.[on.form];
  if (again) lines.push(`${again[1] ? t("Start again from {0}, inside this word, not from the next word.", `<span class="ar" dir="rtl" lang="ar">${esc(again[1])}</span>`)
    : again[0] === slot ? t("Start again from this word, not from the next word.") : t("Start again from the word before, not from the next word.")} <span class="cites">${esc(saidCites(citeLine(again[2])))}</span>`);
  // the ways, a line for each ruling (src/stopgroups.ts); under the one chosen its verse, or its pages where no verse gives it
  type Way = ReturnType<typeof stopForms>[number] & { verse: Shahid | null };
  const rules = formRules(row.f.map(([label]) => label));
  const forms: Way[] = stopForms(b, row).map((f) => ({ ...f, verse: f.label ? together(rules[f.i].map((x) => verse(x))) : null }));
  const both = (n: Name) => (n.ar ? `<span class="ar" dir="rtl" lang="ar">${esc(n.ar)}</span>${isArabic() ? "" : " "}` : "") +
    (isArabic() && n.ar ? "" : `<span class="en">${esc(n.en)}</span>`);
  const choose = (kind: "form" | "start" | "value", label: string, ways: readonly Way[], now: number, sections: StopSection[]) => {
    const chosen = ways.find((f) => f.i === now);
    const button = ({ form: f, how }: GroupWay, text: string, alone: boolean) =>
      `<button role="radio" aria-checked="${f.i === now}" data-${kind}="${f.i}" tabindex="${f.i === now ? 0 : -1}"${f.refused ? " disabled" : ""}` +
      `${alone ? "" : ` aria-label="${esc((f.labels && named(f.labels)) || how)}${f.isDefault ? `${t(", ")}${t("default")}` : ""}"`}>${text}` +
      `${f.isDefault ? `<span class="def">${t("default")}</span>` : ""}${f.refused ? `<span class="def">${t("not with the default options")}</span>` : ""}</button>`;
    const group = (g: StopGroup) => {
      const alone = g.ways.length === 1, on = g.ways.some((w) => w.form.i === now);
      return `<div class="way${alone ? " alone" : ""}${on ? " on" : ""}">` +
        (alone ? button(g.ways[0], both(g.name) + (g.ways[0].how ? ` <span class="en">(${esc(g.ways[0].how)})</span>` : ""), true)
          : `<div class="ruling">${both(g.name)}</div><div class="hows">${g.ways.map((w) => button(w, `<span>${esc(w.how)}</span>`, false)).join("")}</div>`) +
        `${on && chosen ? shahidHtml(chosen.verse, citeLine(chosen.cites), shown) : ""}</div>`;
    };
    return `<div class="forms" role="radiogroup" aria-label="${esc(label)}">` +
      sections.map((x) => (x.head ? `<div class="with">${t("{0}, with:", both(x.head))}</div><div class="under">${x.groups.map(group).join("")}</div>` : x.groups.map(group).join(""))).join("") + `</div>`;
  };
  const one = (f: Way) => `${(isArabic() && f.labels?.ar) || f.labels?.en ? dataName(f.labels!) : esc(f.label!)}${shahidHtml(f.verse, citeLine(f.cites), shown)}`;
  let chooser = "";
  if (forms.length > 1) {
    chooser = `<div class="note">${t("{0} ways to stop on it for {1}; only the one chosen is drawn:", forms.length, esc(NAMES[r.rawi] ?? r.rawi))}</div>` +
      choose("form", t("Stop forms"), forms, on.form, stopGroups(forms));
  } else if (forms[0].label) {
    chooser = `<div class="note">${one(forms[0])}</div>`;
  }
  // the word's own option at a stop: a choice between its values, kept for his other stops where it is not of this place
  const values: Way[] = stopValues(b, row).map((v) => ({ ...v, verse: verse(`stopopt:${row.o![0].split("@")[0]}`, v.label ?? "") }));
  if (values.length > 1) {
    chooser += `<div class="note">${row.o![0].includes("@") ? t("{0} ways to read it at a stop:", values.length) : t("{0} ways to read it at a stop; your choice is kept for the other stops:", values.length)}</div>` +
      choose("value", t("Ways to read it at a stop"), values, on.value, eachAlone(values));
  }
  // the ways to start on the next word: one that an option of the reader's changes is not drawn, as the stop itself is not
  const starts: Way[] = stopStarts(b, row).map((f) => ({ ...f, verse: verse(`start:${f.label}`, "", Object.keys(row.n![f.i][2]).find((x) => x !== slot)), refused: stopBlockers(r.pack, r.pageChoice, b, row, f.i).length > 0 }));
  if (starts.length > 1) {
    chooser += `<div class="note">${t("{0} ways to start on the next word:", starts.length)}</div>` + choose("start", t("Ways to start on the next word"), starts, on.start, eachAlone(starts));
  } else if (starts.length) chooser += `<div class="note">${t("The next word starts {0}", one(starts[0]))}</div>`;
  return `<div class="stopbox on">${head}${lines.map((l) => `<div class="note">${l}</div>`).join("")}${chooser}${waysSection(r, b, slot, row, on.form, shown)}${back}</div>`;
}

/** The ways the stop's last letter is read (sukūn, ishmām, rawm, with the lengths before it): said, never drawn. */
function waysSection(r: Reading, b: StopBundle, slot: string, row: StopRow, form: number, shown: Set<string>): string {
  const choice = r.showing === "choice" ? r.pageChoice : {};
  const w = stopWays(b, row, form, choice);
  if (!w) return "";
  // (a way or a length the data does not name is left out, never shown by its id)
  const name = (l: { ar?: string; en?: string } | null) => esc((isArabic() ? named(l) : l?.en) ?? "");
  const item = (x: (typeof w.ways)[number]) => {
    const lengths = x.lengths.map((l) => name(l.labels)).filter(Boolean).join(t("; "));
    return `<li>${!isArabic() && x.labels?.ar ? `<span class="ar" dir="rtl" lang="ar">${esc(x.labels.ar)}</span> ` : ""}${name(x.labels)}` +
      `${lengths ? `: ${lengths}` : ""}${x.second ? ` ${t("(some allow it)")}` : ""}</li>`;
  };
  return `<div class="note ways">${t("How its end is read (not drawn on the page):")}<ul>${w.ways.map(item).join("")}</ul>` +
    `${w.why ? `${esc(term(w.why))} ` : ""}${shahidHtml(ruleVerse(`ways:${b.ways![waysAt(row, form, choice)!][2] ?? "plain"}`, r.rawi, "", slot), citeLine(w.cites), shown)}</div>`;
}

/** The names of the reader's options that change a stop. A key that only follows another is changed by that one. */
function changing(r: Reading, keys: readonly string[]): string[] {
  const set = new Set(keys.flatMap((k) => (Object.hasOwn(choices[r.rawi] ?? {}, k) ? [k] : r.settled.followed[k] ?? [k])));
  return [...set].map((k) => keyText(catalogues.get(r.rawi)?.keys.find((x) => x.key === k)));
}
function stopNoteText(n: StopNote, r: Reading): string {
  switch (n.kind) {
    case "failed": return t("The stop forms could not be loaded. Check the connection and press Stop here again. The page is unchanged.");
    case "refused": return t("This page is shown in the default reading, so no stop is drawn.");
    case "blocked": {
      const names = changing(r, n.keys ?? []);
      return names.length > 1 ? t("The stop is drawn for the default options only, and these options of yours change it: {0}. Reset them to see the stop.", inList(names))
        : t("The stop is drawn for the default options only, and this option of yours changes it: {0}. Reset it to see the stop.", inList(names));
    }
    default: return "";
  }
}

/** "Stop here": the stop data of the rāwī's page fetched (once), the stop drawn; or the card says why not, the page as it was. */
async function stopHere(r: Reading, slot: string) {
  const at = { rawi: r.rawi, page: r.page, slot };
  stopNote = { ...at, kind: "loading" };
  cardFocus = "[data-stop]";
  openCard(slot);
  const still = () => selected === slot && onScreen(at.rawi, at.page);
  let note: StopNote | null = null;
  try {
    if (r.showing !== "choice") note = { ...at, kind: "refused" };
    else {
      const { bundle, page } = await readingsOf(r.pack.rawi).stops(r.pack), row = page.stops[slot] ?? null;
      const block = row ? stopBlockers(r.pack, r.pageChoice, bundle, row, 0, slot) : [];
      if (block.length) note = { ...at, kind: "blocked", keys: block, of: { bundle, row: row! } };
      else if (still()) {
        stop = { ...at, ...stopOf(r.rawi, slot, row), bundle };
        if (readOver) readOver = { ...readOver, slots: new Set([...readOver.slots].filter((s) => s !== slot)) };
        stopNote = null;
        cardFocus = JUST_STOPPED;
        live.textContent = t("Stopped on this word. Read on returns to the joined reading.");
        draw();
        return;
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
  new Set(stopWords(pageSigns()?.put(r.view) ?? r.view, stopSet(settings)));

function readOn(r: Reading, slot: string) {
  const { rawi, page } = r;
  const over = readOver && readOver.rawi === rawi && readOver.page === page ? readOver.slots : [];
  if (stop?.slot === slot) stop = null;
  stopNote = null;
  if (settingStops(r).has(slot)) readOver = { rawi, page, slots: new Set([...over, slot]) };
  cardFocus = "[data-stop]";
  live.textContent = t("Reading on.");
  draw();
}

/** A page turn, another rāwī, an option: the stop ends (the next draw shows the page as the setting has it). */
function endStop() {
  stop = null;
  readOver = null;
  stopNote = null;
}

// --- the layout, the script and the pause signs (Settings; src/edition.ts) ------------------------------------------------

const layoutButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-layout]")];
const flowButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-flow]")];
const scriptButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-script]")];
const pauseButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-pauses]")];
const divisionButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-divisions]")];
const sajdahButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-sajdahs]")];
const stopButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-stops]")];
const STOPS_SAID: Record<StopChoice, () => string> = {
  joined: () => t("Every word as it is read into the next"),
  ends: () => t("The last word of each āyah as it is read when you stop on it, and the next as a fresh start"),
  signs: () => t("At each āyah’s end and each pause sign that allows a stop: the word as it is read when you stop on it, and the next as a fresh start"),
};
const SAJDAHS_SAID: Record<SajdahCount, () => string> = {
  print: () => t("Where each rāwī’s own muṣḥaf marks them: 13 for Warsh, 12 for Qālūn, 15 for the others"),
  hanafi: () => t("14 for every rāwī: Ṣād is one of them, the second of al-Ḥajj is not"),
  maliki: () => t("11 for every rāwī: neither the second of al-Ḥajj nor those of the Mufaṣṣal"),
  shafii: () => t("14 for every rāwī: both of al-Ḥajj. Ṣād has an empty sign: a sajdah of thanks, not one of them"),
  hanbali: () => t("14 for every rāwī: both of al-Ḥajj. Ṣād has an empty sign: a sajdah of thanks, not one of them"),
};
/** The switch of the light signs (src/stopset.ts), under All stops: it names those of the set of signs shown. */
const lightBox = $<HTMLInputElement>("stops-light"), stopMarksBox = $<HTMLInputElement>("stop-marks");
const ar = (s: string) => `<span class="ar" dir="rtl" lang="ar">${s}</span>`;
const LIGHT_SAID = {
  madinah: () => `${t("Stop at {0} too", ar("صلى"))}<small>${t("A stop is allowed there, but joining is better")}</small>`,
  indopak: () => `${t("Stop at {0}, {1}, {2} and {3} too", ar("ز"), ar("ق"), ar("صلى"), ar("ص"))}<small>${t("Joining is better at {0} and {1}; at {2} some said to stop; {3} is for when the breath runs out", ar("ز"), ar("صلى"), ar("ق"), ar("ص"))}</small>`,
};
/** The free text's own settings, shown while it is read. A slider of the size goes by even steps of proportion. */
const freeSize = $<HTMLInputElement>("free-size"), freeSpacing = $<HTMLInputElement>("free-spacing"), freeWidth = $<HTMLInputElement>("free-width");
const freePages = $<HTMLInputElement>("free-pages"), freeAyat = $<HTMLInputElement>("free-ayat");
const SIZE_STEPS = Math.round(Math.log(SIZE.max / SIZE.min) / Math.log(SIZE.step) * 2);
freeSize.min = "0"; freeSize.max = String(SIZE_STEPS);
Object.assign(freeSpacing, { min: String(SPACING.min), max: String(SPACING.max), step: String(SPACING.step) });
Object.assign(freeWidth, { min: String(WIDTH.min), max: String(WIDTH.max), step: String(WIDTH.step) });
function showText() {
  $("free-box").hidden = !settings.free;
  if (!settings.free) return;
  const { size, column } = frameNow(), tx = settings.text, W = area(cmpRawi && !phone() ? 2 : 1).W;
  const width = tx.width ?? Math.round(Math.max(WIDTH.min, column / W * 100) / WIDTH.step) * WIDTH.step;
  const say = (el: HTMLInputElement, value: number, said: string) => { el.value = String(value); el.setAttribute("aria-valuetext", said); $(`${el.id}-said`).textContent = said; };
  say(freeSize, Math.round(Math.log(size / SIZE.min) / Math.log(SIZE.max / SIZE.min) * SIZE_STEPS), t("{0}%", Math.round(size / pageEm(column) * 100)));
  say(freeSpacing, tx.spacing, t("{0}%", Math.round(tx.spacing / LINE_PITCH * 100)));
  say(freeWidth, width, tx.width === null ? t("As wide as is easy to read") : t("{0}%", width));
  freePages.checked = tx.pages;
  freeAyat.checked = tx.ayat;
  $<HTMLButtonElement>("free-reset").disabled = JSON.stringify(tx) === JSON.stringify(DEFAULT_FREE);
}
freeSize.addEventListener("input", () => setText({ size: clampSize(SIZE.min * (SIZE.max / SIZE.min) ** (+freeSize.value / SIZE_STEPS)) }));
freeSpacing.addEventListener("input", () => setText({ spacing: +freeSpacing.value }));
freeWidth.addEventListener("input", () => setText({ width: +freeWidth.value }));
freePages.addEventListener("change", () => setText({ pages: freePages.checked }));
freeAyat.addEventListener("change", () => setText({ ayat: freeAyat.checked }));
$("free-reset").addEventListener("click", () => setText({ ...DEFAULT_FREE }));
/** A choice that could not be had this visit: dimmed, and pressing it tries again. */
const dim = (b: HTMLButtonElement | undefined, on: boolean) => { if (on) b?.setAttribute("aria-disabled", "true"); else b?.removeAttribute("aria-disabled"); };
function showEdition() {
  for (const b of layoutButtons) {
    const free = b.dataset.layout === "free";
    b.hidden = !free && !layouts.some((l) => l.id === b.dataset.layout);
    b.setAttribute(b.hasAttribute("role") ? "aria-checked" : "aria-pressed", String(free ? settings.free : !settings.free && b.dataset.layout === layout.id));
  }
  const offered = layoutButtons.filter((b) => !b.hidden).length;
  $("layout-pick").classList.toggle("four", offered === 4);
  $("layout-pick").classList.toggle("five", offered > 4);
  for (const b of flowButtons) b.setAttribute("aria-pressed", String(b.dataset.flow === settings.flow));
  showText();
  for (const b of scriptButtons) b.setAttribute("aria-pressed", String(b.dataset.script === script));
  for (const b of pauseButtons) b.setAttribute("aria-pressed", String(b.dataset.pauses === (pauses ? "indopak" : "madinah")));
  for (const b of divisionButtons) b.setAttribute("aria-pressed", String(b.dataset.divisions === settings.divisions));
  $("divisions-row").hidden = !site.juzQuarters;
  for (const b of sajdahButtons) b.setAttribute("aria-pressed", String(b.dataset.sajdahs === settings.sajdahs));
  $("sajdahs-sub").textContent = SAJDAHS_SAID[settings.sajdahs]();
  for (const b of stopButtons) b.setAttribute("aria-pressed", String(b.dataset.stops === settings.stops));
  $("stops-sub").textContent = STOPS_SAID[settings.stops]();
  $("stops-light-row").hidden = settings.stops !== "signs";
  $("stops-light-text").innerHTML = LIGHT_SAID[pauses ? "indopak" : "madinah"]();
  lightBox.checked = settings.light;
  stopMarksBox.checked = settings.stopMarks;
}
/** The one line about a choice that could not be had: under the three rows while the Settings tab is open, else at the top
 *  of the page; null clears it. */
function sayEdition(text: string | null) {
  const msg = $("edition-msg");
  if ((text ?? "") !== msg.textContent) noteLive.textContent = text ?? "";
  msg.textContent = text ?? "";
  msg.hidden = text === null;
  $("editionnote-text").textContent = text ?? "";
  editionNote.hidden = text === null || inMargin() === "settings";
}
$("editionnote-x").addEventListener("click", (e) => { noteGone(e); sayEdition(null); });

/** A sheet's history entry (a phone) popped, so that the next load starts on the reading's own. */
async function leaveSheet() {
  const on = (history.state as { al?: string } | null)?.al === "sheet";
  const popped = on ? new Promise((ok) => addEventListener("popstate", ok, { once: true })) : null;
  shut();
  await popped;
}
/** Where the reader is, for the same words to be shown another way: the page, and the word he is at where the screen is not a printed page. */
function hereNow(): Goal {
  const page = +pageIn.value;
  if (shownMode.startsWith("scroll")) { const a = anchorHere(); return a ? { page: a.page, slot: a.slot, share: a.down / main.clientHeight, quiet: true } : { page, quiet: true }; }
  return { page, slot: shownMode.endsWith("free") ? spot?.slot ?? undefined : undefined, quiet: true };
}
/** The same words turned or scrolled, in the print's lines or in free ones. */
function setReading(to: { flow?: Flow; free?: boolean }) {
  const here = hereNow();
  if ((to.flow ?? settings.flow) === settings.flow && (to.free ?? settings.free) === settings.free) return;
  turner.cancel();
  Object.assign(settings, to);
  keepSettings();
  goTo = here;
  pageIn.value = String(here.page);
  showEdition();
  const wait = needPrint();
  if (wait) void wait.then(drawAnew); else void draw();
}
/** Free text set another way; the words in view stay there. */
function setText(to: Partial<FreeText>) {
  turner.cancel();
  Object.assign(settings.text, to);
  keepSettings();
  showEdition();
  if (settings.free) void draw();
}
/** Another layout: the document is loaded again on it, at the word the page shown begins with, in its print's script and with its
 *  pause signs (src/edition.ts `onLayout`). The free one is of the pages that are here, and changes neither. */
async function changeLayout(id: string) {
  if (id === "free") { setReading({ free: true }); return; }
  if (id === layout.id) { setReading({ free: false }); return; }
  const to = layouts.find((l) => l.id === id);
  if (!to || leaving) return;
  const button = layoutButtons.find((b) => b.dataset.layout === id);
  dim(button, false);
  sayEdition(null);
  const rawi = rawiSel.value, page = +pageIn.value;
  let word: string | null = null;
  try {
    const there = await loadLayout(to);
    const shownNow = current[0]?.rawi === rawi && current[0].page === page ? current[0] : await read(rawi, page).catch(() => null);
    const line = scrolling() ? anchorHere() : null;
    word = carried.at(line?.slot ?? (shownNow ? wordSlots(shownNow.view)[0] : undefined)) ?? hereNow().slot ?? null;
    await pageThere(to, there, rawi, word, page);
  } catch (e) {
    console.error(e);
    dim(button, true);
    sayCouldNot(e instanceof LoadError && e.kind === "missing" ? layoutNotice(id, layout)
      : t("That page layout could not be opened. If you are offline, reconnect and try again."));
    return;
  }
  turner.cancel();
  storePlace(page);
  leaving = true;
  // (with its print's script and pause signs, which the load that follows draws)
  Object.assign(settings, onLayout(id));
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
      if (wanted === id) { wanted = script; dim(button, true); sayEdition(scriptNotice()); }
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
      if (wantedPauses === id) { wantedPauses = pauses ? "indopak" : "madinah"; dim(button, true); sayEdition(pausesNotice()); }
      return;
    }
  }
  // (the print's signs are in before its pages are drawn with the app's own set)
  else if (!print && usesPrint(layout.id, false, settings.free)) await loadPrint().then((got) => { print = got; }, (e) => { console.error(e); sayEdition(printSignsNotice()); });
  if (wantedPauses !== id) return;
  settings.pauses = id;
  keepSettings();
  if (next === pauses) return;
  turner.cancel();
  pauses = next;
  await drawAnew();
}
/** The other divisions of the juzʾ: the running head, the margin and Go to are of them (the page is drawn anew). */
async function setDivisions(id: DivisionSet) {
  if (id === settings.divisions) return;
  settings.divisions = id;
  keepSettings();
  turner.cancel();
  showPosition(+pageIn.value);
  if (inMargin() === "goto") followGoto(true);
  await drawAnew();
}
/** Whose count of the sajdahs is marked. */
async function setSajdahs(id: SajdahCount) {
  if (id === settings.sajdahs) return;
  settings.sajdahs = id;
  keepSettings();
  turner.cancel();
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
stopMarksBox.addEventListener("change", () => { settings.stopMarks = stopMarksBox.checked; keepSettings(); void drawAnew(); });
lightBox.addEventListener("change", () => void setStops({ light: lightBox.checked }));
for (const b of layoutButtons) b.addEventListener("click", () => { void changeLayout(b.dataset.layout!); });
for (const b of flowButtons) b.addEventListener("click", () => setReading({ flow: b.dataset.flow as Flow }));
for (const b of scriptButtons) b.addEventListener("click", () => void setScript(b.dataset.script as Script));
for (const b of sajdahButtons) b.addEventListener("click", () => void setSajdahs(b.dataset.sajdahs as SajdahCount));
for (const b of pauseButtons) b.addEventListener("click", () => void setPauses(b.dataset.pauses as PauseSet));
for (const b of divisionButtons) b.addEventListener("click", () => void setDivisions(b.dataset.divisions as DivisionSet));

// --- other ways of a rāwī (Settings, "Experimental"; src/beside.ts) ----------------------------------------------------

/** On: their tree is opened first, and only then kept as on; where it does not load, the row says so and the setting stays
 *  as it was. */
async function turnOn() {
  const got = beside.load();
  showWays();
  if (!await got) { showWays(); return; }
  settings.ways = true;
  keepSettings();
  adopt();
  showWays();
  // the link that was opened while they were off: its reading, on the page in view
  const asked = linked && requestedRawi(linked, ""), id = rawiSel.value;
  if (asked && isBeside(asked) && rawiOf(asked) === id) {
    if (!await canRead(asked)) return;
    if (/(?:^#|&)c=/.test(linked!)) lent.lend(asked, decodeHash(linked!, wujuhOf(asked)).choice);
    await setRawi(asked);
    return;
  }
  showRawi();
  if (current[0]) renderPanel(current[0]);
}
/** Off: where a reading beside the twenty is shown, the rāwī's own on the same page; nothing the reader chose is lost. */
async function turnOff() {
  const id = rawiSel.value;
  settings.ways = false;
  keepSettings();
  if (cmpRawi && (rawiOf(cmpRawi) !== cmpRawi || cmpRawi === rawiOf(id))) { cmpRawi = null; showCmp = false; }
  if (rawiOf(id) !== id) {
    parked = id;
    if (margin.card) closeCard();
    if (!await takeRawi(rawiOf(id))) { settings.ways = true; keepSettings(); showWays(); return; }
  }
  for (const o of [...rawiSel.options]) if (rawiOf(o.value) !== o.value) o.remove();
  showWays();
  showRawi();
  await draw();
}
$<HTMLInputElement>("ways").addEventListener("change", () => {
  const box = $<HTMLInputElement>("ways");
  box.blur();
  void (box.checked ? turnOn() : turnOff());
});

// --- the interface's language (Settings, and the introduction's first step; src/i18n.ts) ---------------------------------

/** The introduction as it was when its first step changed the language: it opens again in the other. */
const TOUR_AGAIN = "al-mushaf:tour:v1";
/** The other language: kept, and the document loaded again in it. The place, the choices and the settings are all kept
 *  already, and the hash holds through the reload. */
async function switchLang(to: Lang) {
  if ((to === "ar") === isArabic()) return;
  keepLang(to);
  if (tour) {
    try { sessionStorage.setItem(TOUR_AGAIN, JSON.stringify({ replay: tourKept!.replay, rawi: tour.rawi })); } catch { /* private mode: a first opening is one still */ }
    leaving = true;
    location.reload();
    return;
  }
  storePlace(+pageIn.value);
  leaving = true;
  await leaveSheet();
  history.replaceState(null, "", `${location.pathname}${location.search}${stateHash}`);
  location.reload();
}
for (const b of document.querySelectorAll<HTMLButtonElement>("#settings [data-lang]")) {
  b.setAttribute("aria-pressed", String((b.dataset.lang === "ar") === isArabic()));
  b.addEventListener("click", () => void switchLang(b.dataset.lang as Lang));
}

// the page numbers are the layout's
pageIn.min = gPage.min = gRange.min = String(layout.first);
gPage.max = gRange.max = String(layout.last);
$("goto-range-min").textContent = num(layout.first);
showEdition();
if (opened.missing) sayEdition(layoutNotice(opened.missing, layout));
else if (settings.script === "indopak" && !ip) { dim(scriptButtons.find((b) => b.dataset.script === "indopak"), true); sayEdition(scriptNotice()); }
else if (settings.pauses === "indopak" && !pauses) { dim(pauseButtons.find((b) => b.dataset.pauses === "indopak"), true); sayEdition(pausesNotice()); }
if (startNote) sayEdition([$("editionnote-text").textContent, startNote].filter(Boolean).join(" "));

showRawi();
setMargin(margin);
showWays();
// (on, and the start did not wait for the tree: the names and the switch come when it is in)
if (settings.ways && !beside.tree) void besideReady().then((ok) => { if (ok && current[0]) { showRawi(); renderPanel(current[0]); } });
let again: { replay: boolean; rawi: string } | null = null;
try { again = JSON.parse(sessionStorage.getItem(TOUR_AGAIN) ?? "null"); sessionStorage.removeItem(TOUR_AGAIN); } catch { /* none */ }
if (firstRun || again) {
  enterTour(again?.replay ?? false);
  if (again && RAWI.has(again.rawi)) tour = startTour(again.rawi);
}
await needPrint();
if (tour) await showStep(true); else await draw();
