/** The options preview: pick a rāwī and a page (or a sūrah), see it drawn, and switch every option the uṣūl or the
 *  farsh offer for that rāwī. Pages come from the reading packs (pack/v{PACK_SCHEMA}/index.json, the files the apps
 *  read too: docs/packs.md; src/pack.ts resolves any choice by lookup); a page with no pack, where a rāwī has one
 *  exported, is a default view only. State lives in the URL hash. The page knows no
 *  qirāʾāt rule: keys, wujūh, labels, cites and constraints are the published catalogue's and the packs'. */
import { MADINA, Shaper } from "./shape.ts";
import { drawnText, verseOf, fitNatural, type RukuMark, hitTest, layoutPage, pieces, shapesOf, sliceGeometry, widestLine, type DrawList, type Item, type PageView } from "./layout.ts";
import { fitDigitalKhatt, fitMadina, fitWidth, madinaGeometry } from "./justify.ts";
import { toCanvas, toSVG } from "./paint.ts";
import { SLICE_STYLE } from "./style.ts";
import { catalogueLabeller, FEATURE_CAT, FEATURE_LABELS } from "./labels.ts";
import { changedSlots, defaultView, farshFeature, farshText, pageChoice, resolve, Refused, type Bundle, type Choice, type Pack, type Refusal } from "./pack.ts";
import { packSource } from "./source.ts";
import { during, fetchBytes, fetchJson, LoadError, startupMessage } from "./load.ts";
import { versionLine } from "./version.ts";
import { ayahPage, matchSurahs, type AyahIndex } from "./nav.ts";
import { announcement, esc, textLayer, textLayerHtml } from "./a11y.ts";
import { requestedRawi, unknownRawiNotice } from "./link.ts";
import { MaddData } from "./madd_data.ts";
import { KEY_SIGNS, lengthNames, maddBarSlots, maddNotice, maddShown, readMadd, READER_MADD_FORM, type MaddShown } from "./madd_reader.ts";
import { StopData, stopBlockers, stopForms, stoppedView, stopSlots, type StopBundle, type StopRow } from "./stops.ts";
import type { RawiEntry } from "./ruwat.ts";
import { conflicts, placeOf, decodeHash, encodeHash, exceptionNote, fixes, globalConflicts, globalFixes, offered, pageKeys, rowWujuh, wholeChoice, type Catalogue, type CatKey, type Conflict, type Fix, type GlobalConflict, type PageKey } from "./options.ts";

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
const firstRunBox = $("firstrun"), linkNote = $("linknote"), live = $("live");
const topNotes = [firstRunBox, linkNote];
const cmpBtn = $<HTMLButtonElement>("cmp-open"), cmpDone = $<HTMLButtonElement>("cmp-done"), cmpA = $<HTMLButtonElement>("cmp-a"), cmpB = $<HTMLButtonElement>("cmp-b");
/** `?dev`: the margin line numbers, the timing line, the Painter choice, the slot range in the heading, an error's stack. */
const DEV = new URLSearchParams(location.search).has("dev");
document.body.classList.toggle("dev", DEV);
/** The page's style: the node scripts' default (style.ts), the margin line numbers only under ?dev. */
const PAGE_STYLE = DEV ? SLICE_STYLE : { ...SLICE_STYLE, lineNumbers: null };
/** A phone: the page alone, the bars summoned by a tap (index.html's 720 px break). */
const phone = () => matchMedia("(max-width: 719.98px)").matches;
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
}

const t0 = performance.now();
// each load names itself: a failure here reaches the start-up error box (src/startup.ts) with the cause, not a blank page
const [shaper, site, source] = await Promise.all([
  // the font's URL carries the hash of its bytes (vite.config.ts), so the browser may keep it for good (_headers)
  fetchBytes(`/${MADINA.file}${typeof __FONT_V__ === "string" ? `?v=${__FONT_V__}` : ""}`, { what: "the font", headersMs: 30_000, stallMs: 30_000 })
    .then((b) => during("the text shaper would not start", () => Shaper.load(b, MADINA))),
  fetchJson<Site>("/site.json", { what: "the site's list of sūrahs and ruwāt (site.json)" }),
  packSource(),   // the site's own packs (the web demo) or the app's store (app.ts); src/source.ts
]);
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
  pagesOf.set(r, [...ps].sort((a, b) => a - b));
}
const bundleAt = (rawi: string, page: number) => bundles[rawi]?.find(([, a, b]) => page >= a && page <= b);
const hasPack = (rawi: string, page: number) => bundleAt(rawi, page) !== undefined;
const lastPackPage = (rawi: string) => Math.max(...bundles[rawi].map((b) => b[2]));

const cache = new Map<string, Promise<unknown>>();
/** A file by name: a page view from the site (`url`), else a pack file (relative to the index) from the pack source. */
function get<T>(file: string, url = false): Promise<T> {
  if (!cache.has(file)) {
    const p = url ? fetchJson("/" + file, { what: `the page view ${file}` }) : source.json(file);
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

// --- state -------------------------------------------------------------------------------------------

const STORE = "al-mushaf:options:v1";
interface Stored { choices: Record<string, Record<string, string>> }
let stored: Stored = { choices: {} };
try { stored = { choices: {}, ...JSON.parse(localStorage.getItem(STORE) ?? "{}") }; } catch { /* storage off or bad: start empty */ }
const choices = stored.choices;
/** Per rāwī: the last choice that a page took (the fallback while a choice is refused). */
const lastGood: Record<string, Record<string, string>> = {};
let lastKey: string | null = null;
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
interface Stop { rawi: string; page: number; slot: string; form: number; bundle: StopBundle; row: StopRow | null }
let stop: Stop | null = null;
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
let toggleAt: number | null = null;
let lastToggleMs: number | null = null;
/** The last rāwī and page read, to resume there when the URL names none (the hash wins). */
const READER = "al-mushaf:reader:v1";
let resumed: { rawi: string; page: number; zoom?: Zoom } | null = null;
try { resumed = JSON.parse(localStorage.getItem(READER) ?? "null"); } catch { /* storage off or bad */ }
/** The page size (per device, kept with the reader's place, never in the hash). `null`: nothing chosen, the screen's
 *  default (fitPages: the whole page; on a screen wider than a phone where that page would be narrower than 560 px, a
 *  comfortable 680 px). `scale`: `f` times the fitted page's width. */
type Zoom = { mode: "page" } | { mode: "width" } | { mode: "scale"; f: number };
let zoom: Zoom | null = null;
{
  const z = resumed?.zoom as Partial<{ mode: string; f: number }> | undefined;
  if (z?.mode === "page" || z?.mode === "width") zoom = { mode: z.mode };
  else if (z?.mode === "scale" && Number.isFinite(z.f) && z.f! > 1 && z.f! < 20) zoom = { mode: "scale", f: z.f! };
}
/** The first visit: nothing stored and nothing in the URL (a one-line note names the rāwī shown). */
const firstRun = !resumed && !/(?:^#|&)(?:r|p)=/.test(location.hash) && !new URLSearchParams(location.search).has("rawi");

const wujuhOf = (rawi: string) => (key: string) => catalogues.get(rawi)?.keys.find((k) => k.key === key)?.wujuh.map((w) => w.wajh);

async function applyHash(hash: string) {
  const q = new URLSearchParams(location.search);   // the earlier ?rawi=&page= links
  // nothing in the URL: where the reader left off (stored by saveState)
  const resume = !/(?:^#|&)(?:r|p)=/.test(hash) && !q.has("rawi") && resumed && pagesOf.has(resumed.rawi) ? resumed : null;
  const asked = requestedRawi(hash, location.search);
  const r0 = asked ?? resume?.rawi ?? "warsh";
  const rawi = pagesOf.has(r0) ? r0 : "warsh";
  // F24: a link naming a rāwī that is not here opens Warsh and says so
  showLinkNote(unknownRawiNotice(asked, (id) => pagesOf.has(id), RAWI.get(rawi)?.full ?? rawi));
  await loadCat(rawi);
  const s = decodeHash(hash, wujuhOf(rawi));
  rawiSel.value = rawi;
  pageIn.value = String(s.page ?? q.get("page") ?? resume?.page ?? pagesOf.get(rawi)![0]);
  if (/(?:^#|&)c=/.test(hash)) choices[rawi] = s.choice;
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

function saveState(page: number) {
  const rawi = rawiSel.value;
  const h = encodeHash({ rawi, page, choice: choices[rawi] ?? {}, highlight: hlBox.checked, marks: marks.checked, fit: fitSel.value as "justified" | "digitalkhatt" | "natural", cmp: cmpRawi ?? undefined, ruku: rukuBox.checked, madd: maddBox.checked }, wujuhOf(rawi));
  // F12: a deliberate jump is a history entry (Back returns); a page turn or a toggle replaces the current one
  if (h !== location.hash) history[pushNext ? "pushState" : "replaceState"](null, "", location.pathname + location.search + h);
  pushNext = false;
  stateHash = location.hash;
  try {
    localStorage.setItem(STORE, JSON.stringify({ choices }));
    localStorage.setItem(READER, JSON.stringify({ rawi, page, ...(zoom ? { zoom } : {}) }));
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
  if (+pageIn.value !== page) endStop();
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
  pushNext = true;
  go(page);
}
prev.addEventListener("click", () => step(-1));
next.addEventListener("click", () => step(1));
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
  if (e.key === "ArrowLeft") step(1);
  if (e.key === "ArrowRight") step(-1);
});
/** Read another rāwī (the picker, or the hidden select): a history entry. Comparing with him swaps the two. */
async function setRawi(id: string) {
  const was = rawiSel.value;
  if (id === was) return;
  rawiSel.value = id;
  if (cmpRawi === id) cmpRawi = was;
  await loadCat(id);
  endStop();
  lastKey = null; selected = null; hideFirstRun(); showLinkNote(null);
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
  if (location.hash === stateHash) return;
  endStop();
  await applyHash(location.hash);
  showRawi();
  draw();
}
addEventListener("hashchange", onNavigate);
addEventListener("popstate", onNavigate);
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
optBtn.addEventListener("click", () => openSheet(openSheetName === "options" ? null : "options"));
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
for (const [b, v] of [[cmpA, false], [cmpB, true]] as const) b.addEventListener("click", () => { if (showCmp === v) return; showCmp = v; showRawi(); paint(); renderKey(); announce(shown()); });
showRawi();

// --- Go to (F6, F7): a sūrah (and an āyah in the rāwī's own numbering), a juzʾ, a page --------------------------

const gq = $<HTMLInputElement>("goto-q"), gAyah = $<HTMLInputElement>("goto-ayah"), gMsg = $("goto-msg"), gList = $("goto-list");
const gPage = $<HTMLInputElement>("goto-page"), gRange = $<HTMLInputElement>("goto-range");
const tabs = ["surah", "juz", "page"] as const;
type Tab = (typeof tabs)[number];
let gotoTab: Tab = "surah";
gotoEl.classList.add("tall");
/** The āyah indexes, one per numbering (site.json `ayat`), loaded when Go to first needs one. */
const ayahIx = new Map<string, Promise<AyahIndex>>();
function ayahIndexOf(rawi: string): Promise<AyahIndex> | null {
  const a = site.ayat?.[rawi];
  if (!a) return null;
  if (!ayahIx.has(a.file)) {
    const p = fetchJson<{ surahs: AyahIndex }>("/" + a.file, { what: `the āyah index ${a.file}` }).then((j: { surahs: AyahIndex }) => j.surahs);
    p.catch(() => ayahIx.delete(a.file));
    ayahIx.set(a.file, p);
  }
  return ayahIx.get(a.file)!;
}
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
gPage.addEventListener("input", () => { if (+gPage.value >= 1 && +gPage.value <= +gRange.max) gRange.value = gPage.value; gPage.removeAttribute("aria-invalid"); $("goto-page-msg").textContent = ""; });
function gotoPage() {
  const p = Number(gPage.value), last = +gPage.max;
  if (!Number.isInteger(p) || p < 1 || p > last) {
    gPage.setAttribute("aria-invalid", "true");
    $("goto-page-msg").textContent = `There is no page ${gPage.value.trim() || "there"}: choose 1 to ${last}.`;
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
/** A word as a small inline SVG, shaped like the page (font map, dot letters as words carry them). */
function wordSVG(text: string | null | undefined, cls = "qw"): string {
  if (!text) return "";
  const key = `${cls}\u0000${text}`;
  if (wordSvgCache.has(key)) return wordSvgCache.get(key)!;
  const { pieces: ps, advance } = pieces(shaper, text);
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
// id is never visible text; a wajh the catalogue does not label (none today, `render.pack labels`) shows its id.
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
  if (!k) return "an option";
  if (k.kind === "farsh") return `${wordSVG(k.word)} ${k.slot ? `<span class="where">${esc(placeOf(k))}</span>` : ""}`;
  return `<span title="${esc(k.sublabel ?? "")}">${esc(k.label ?? "an option")}</span>`;
}
function citesOf(k: CatKey, w?: string): string {
  const per = k.wujuh.map((x) => [x.wajh, x.cites.join(", ")] as const);
  if (w !== undefined) return per.find((x) => x[0] === w)?.[1] ?? "";
  if (per.every((x) => x[1] === per[0][1])) return per[0][1];
  return per.filter((x) => x[1]).map(([wj, c]) => `${k.kind === "farsh" ? `${k.wujuh.findIndex((x) => x.wajh === wj) + 1}` : wj}: ${c}`).join(" · ");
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
  /** A page refusal, or `global`: the whole choice breaks a constraint on some page (shown on every page). */
  refusal: Refusal | { kind: "global"; conflicts: GlobalConflict[] } | null;
  /** What is shown while a choice is refused. */
  showing: "choice" | "last valid" | "default";
  dropped: { key: string; wajh: string; has: string[] }[];
  pageChoice: Record<string, string>;
  keys: PageKey[];
  dl?: DrawList;
  /** What is drawn: `view` with the madd signs put in (src/madd_reader.ts), or `view` itself where there are none. */
  madd: MaddShown;
  /** The words drawn with a mark (a coloured letter or a bar): a tap on one opens its card (a phone). */
  marked?: Set<string>;
  /** The stop drawn on this reading, and the words it redrew. */
  stopped?: { stop: Stop; slots: string[] };
}
let current: Reading[] = [];

async function read(rawi: string, page: number): Promise<Reading> {
  const pack = await loadPack(rawi, page);
  if (!pack) { const view = await loadView(rawi, page); return { rawi, page, pack: null, view, madd: maddShown(view, null, maddBox.checked), base: null, refusal: null, showing: "default", dropped: [], pageChoice: {}, keys: [] }; }
  const cat = catalogues.get(rawi) ?? await loadCat(rawi);
  const want = choices[rawi] ?? {};
  // the whole choice (tied keys follow their parent) is what every page reads; `dropped` speaks of the user's keys
  const pc = pageChoice(pack, wholeChoice(cat, want));
  const r: Reading = { rawi, page, pack, view: null as never, madd: null as never, base: defaultOf(pack), refusal: null, showing: "choice", dropped: pageChoice(pack, want).dropped, pageChoice: pc.choice, keys: pageKeys(pack, cat) };
  try {
    const gc = globalConflicts(cat, want);
    if (gc.length) throw new GlobalRefusal(gc);
    r.view = resolve(pack, pc.choice);
    lastGood[rawi] = { ...want };
    const st = stop;
    if (st && st.rawi === rawi && st.page === page) {
      if (st.row) r.view = stoppedView(pack, pc.choice, st.bundle, st.row, st.form);
      r.stopped = { stop: st, slots: st.row ? stopSlots(st.row, st.form, st.slot) : [st.slot] };
    }
  } catch (e) {
    if (e instanceof GlobalRefusal) r.refusal = { kind: "global", conflicts: e.conflicts };
    else if (e instanceof Refused) r.refusal = e.refusal;
    else throw e;
    try {
      r.view = resolve(pack, pageChoice(pack, wholeChoice(cat, lastGood[rawi] ?? {})).choice);
      r.showing = "last valid";
    } catch {
      r.view = r.base!;
      r.showing = "default";
    }
  }
  // the madd signs are fetched with the page, so that it is drawn once, with them or without (src/madd_reader.ts)
  r.madd = await readMadd(maddData, pack, r.view, maddBox.checked);
  return r;
}

class GlobalRefusal extends Error {
  readonly conflicts: GlobalConflict[];
  constructor(conflicts: GlobalConflict[]) { super("taḥrīr: refused for the whole muṣḥaf"); this.conflicts = conflicts; }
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

async function draw() {
  const seq = ++drawSeq;
  const rawi = rawiSel.value;
  const page = nearest(+pageIn.value || 1);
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
  // a page that takes a moment to read: a light placeholder in its place (not for a toggle on the same page)
  const wait = turning ? setTimeout(() => { if (seq === drawSeq) placeholder(page); }, 120) : 0;
  try {
    // the rāwī's own reading first, the one compared with it second (on the right of a wide screen)
    const ruw = cmp ? [rawi, cmp] : [rawi];
    const rs = await Promise.all(ruw.map((r) => read(r, page)));
    if (maddBox.checked) await knowMaddRuwat();   // (cached by the reads: which ruwāt have signs, for the notices)
    if (seq !== drawSeq) return;
    clearTimeout(wait);
    const tl = performance.now();
    const natural = fitSel.value === "natural";
    const geometry = natural ? sliceGeometry(1000 / widestLine(shaper, rs.map((r) => r.madd.view)), shaper.upem) : madinaGeometry(1040, shaper.upem, fitWidth(fitSel.value === "digitalkhatt"));
    // the rukūʿ marks are an edition mark set, not a reading: a view option; their margin is there only when they are
    geometry.outer = rukuBox.checked ? RUKU_MARGIN : 0;
    for (const r of rs) {
      const cat = catalogues.get(r.rawi) ?? await loadCat(r.rawi);
      // the page as drawn (`r.madd.view`: the madd signs in, where there are any); `r.view` stays what the options resolved to
      r.dl = layoutPage(shaper, r.madd.view, { style: PAGE_STYLE, geometry, marks: marks.checked, label: catalogueLabeller(cat), ruku: rukuBox.checked, legend: false, fitLine: natural ? fitNatural : fitSel.value === "digitalkhatt" ? fitDigitalKhatt : fitMadina, ...r.madd.layout });
      r.marked = markedSlots(r.dl);
      // the madd bars are gone with the signs on: a word that had one is still marked (a tap opens its card)
      if (r.madd.state === "on" && marks.checked) for (const s of maddBarSlots(r.madd.view)) r.marked.add(s);
    }
    const tp = performance.now();
    current = rs;
    paint(turning);
    shownKey = key;
    // F22: a page turn or a change of rāwī is said once (not the first page, an option or a word)
    if (turning && announced) announce(rs);
    announced = true;
    const own = rs[0];
    renderNotices(own, rs);
    renderPanel(own);
    renderKey();
    syncMaddRow();
    if (selected) openCard(selected); else closeCard();
    const te = performance.now();
    if (toggleAt !== null) { lastToggleMs = te - toggleAt; toggleAt = null; }
    stats.textContent = `cold start ${coldStart.toFixed(0)} ms · layout ${(tp - tl).toFixed(1)} ms · paint ${(te - tp).toFixed(1)} ms` +
      (lastToggleMs !== null ? ` · last switch → page ${lastToggleMs.toFixed(0)} ms` : "");
    (window as any).__last = { layout: tp - tl, paint: te - tp, coldStart, toggle: lastToggleMs, changed: [...changed(own)], refusal: own.refusal, warnings: rs.flatMap((r) => r.dl!.warnings) };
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

/** The words a mark is drawn on: a letter in another colour than the ink (or the grey of a word with no text), a bar. */
function markedSlots(dl: DrawList): Set<string> {
  const out = new Set<string>();
  for (const g of dl.glyphs) if (g.slot && !g.mark && g.colour !== PAGE_STYLE.ink && g.colour !== PAGE_STYLE.missing) out.add(g.slot);
  for (const d of dl.decorations) if (d.kind === "bar" && d.slot) out.add(d.slot);
  return out;
}

function placeholder(page: number) {
  const box = lastBox ?? { w: 360, h: 580 };
  main.classList.remove("two");
  main.innerHTML = `<section class="page placeholder" aria-busy="true" style="--pw:${box.w}px"><div class="rhead"></div>` +
    `<div class="surface" style="width:${box.w}px;height:${box.h}px"><span>Opening page ${page}…</span></div><div class="folio" lang="ar" aria-hidden="true">${arDigits(page)}</div></section>`;
}

function changed(r: Reading): Set<string> {
  if (!r.base || r.showing !== "choice") return new Set();
  const out = changedSlots(r.base, r.view);
  for (const s of r.stopped?.slots ?? []) out.delete(s);   // (a stop is not a choice)
  return out;
}

/** The surfaces drawn, for the taps: the element and its reading. */
let drawn: { el: HTMLElement; r: Reading }[] = [];

/** The readings on screen: both when comparing on a wide screen; on a phone the one the switch shows. */
const shown = () => (current.length > 1 && phone() ? [current[showCmp ? 1 : 0]] : current);
let shownTwo = false;
/** The first page has been drawn: from then on a turn is announced. */
let announced = false;
/** The live region's sentence for the readings on screen (rāwī, page, sūrah). */
function announce(rs: Reading[]) {
  const sus = rs[0] ? surahsOn(rs[0].view).map(surahName).filter((s) => s !== undefined).map((s) => s.en ?? s.name ?? `Sūrah ${s.n}`) : [];
  live.textContent = announcement(rs.map((r) => RAWI.get(r.rawi)?.full ?? NAMES[r.rawi] ?? r.rawi), rs[0]?.page ?? 0, sus);
}
function paint(turning = false) {
  // the same page drawn again (a toggle, a word chosen): it keeps its place in a page larger than the screen
  const keep = turning ? null : viewCentre();
  main.replaceChildren();
  const rs = shown();
  shownTwo = rs.length > 1;
  main.classList.toggle("two", shownTwo);
  drawn = [];
  for (const r of rs) {
    const dl = r.dl!;
    const box = document.createElement("section");
    box.className = "page" + (turning ? " turn" : "");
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
    head.innerHTML = `<span>${first?.name ? `سورة ${esc(first.name.replace(/[ً-ٰٟۖ-ۭ]/g, ""))}` : ""}</span><span>${j ? `الجزء ${arDigits(j)}` : ""}</span>`;
    box.append(head);
    // F22: the drawing is a picture to assistive technology; the page's words are a hidden text layer (a11y.ts), from the
    // same view, so a changed option changes it too. Each reading shown has its own
    const text = document.createElement("div");
    text.className = "sr-only text-layer";
    text.lang = "ar"; text.dir = "rtl";
    text.innerHTML = textLayerHtml(textLayer(r.madd.view, (n) => surahName(n)?.name ?? undefined));
    box.append(text);
    // highlight (changed words) and the selected word: rectangles behind the glyphs, from the word boxes
    const hl = hlBox.checked ? changed(r) : new Set<string>();
    // the word stopped on keeps a dashed frame while its card is closed, so the reader sees why it is drawn so
    const stopAt = r.stopped?.stop.slot;
    const rects = dl.words.filter((w) => hl.has(w.slot) || w.slot === selected || w.slot === stopAt).map((w) => {
      const sel = w.slot === selected;
      return { x: w.x0 - 3, y: w.y0 + 4, w: w.x1 - w.x0 + 6, h: w.y1 - w.y0 - 8, fill: hl.has(w.slot) ? "#fbe7a1" : sel ? "rgba(176,141,60,0.12)" : "none", stroke: sel || w.slot === stopAt ? "#B08D3C" : "none", dash: !sel && w.slot === stopAt };
    });
    const surface = document.createElement("div");
    surface.className = "surface";
    surface.setAttribute("aria-hidden", "true");
    if (lastBox) surface.style.width = `${lastBox.w}px`;
    if (painter.value === "svg") {
      const extra = rects.map((q) => `<rect x="${q.x.toFixed(1)}" y="${q.y.toFixed(1)}" width="${q.w.toFixed(1)}" height="${q.h.toFixed(1)}" rx="6" fill="${q.fill}" stroke="${q.stroke}" stroke-width="2"${q.dash ? ` stroke-dasharray="8 6"` : ""}/>`).join("");
      surface.innerHTML = toSVG(dl, shaper, { extra, background: null });
    } else {
      // drawn by fitPages, at the size it is shown (a canvas scaled up would blur)
      surface.append(document.createElement("canvas"));
      canvasJobs.set(surface, { dl, rects, w: 0 });
    }
    box.append(surface);
    const folio = document.createElement("div");
    folio.className = "folio";
    folio.lang = "ar";
    folio.setAttribute("aria-hidden", "true");
    folio.textContent = arDigits(r.page);
    box.append(folio);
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
const canvasJobs = new WeakMap<HTMLElement, { dl: DrawList; rects: Rect[]; w: number }>();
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
  toCanvas(ctx, dl, shaper, null);
}

/** The page sizes, CSS px of a page's width: Fit width stops at FIT_WIDTH_MAX (a longer line is hard to follow), the
 *  steps at ZOOM_MAX; a screen wider than a phone whose fitted page would be narrower than COMFORT_MIN opens at
 *  COMFORT (or the area's width) instead. */
const FIT_WIDTH_MAX = 900, ZOOM_MAX = 1400, COMFORT_MIN = 560, COMFORT = 680;
/** The steps of − and +, as times the fitted page's width: about 12% apart, rounded to 5%. */
const ZOOM_STEPS = Array.from({ length: 24 }, (_, k) => Math.round(1.12 ** k * 20) / 20);
/** What fitPages last found: the fitted page's width, the width shown, the widest the steps go, and the default. */
let sizes = { w0: 0, w: 0, max: 0, def: 0 };

/** F2, and the page size: each page is first fitted whole into the reading area (two pages share its width; the
 *  running head, the folio and a caption are taken from the height first), then sized by the zoom: the fitted size,
 *  Fit width, a step, or the screen's default. A page larger than the area scrolls inside it. `keep`: the point of the
 *  page at the centre of the view, kept there across the size change. */
function fitPages(keep: { x: number | null; y: number | null } | null = null) {
  const secs = [...main.querySelectorAll<HTMLElement>(".page:not(.placeholder)")];
  if (!secs.length) return;
  const cs = getComputedStyle(main);
  const gap = parseFloat(cs.columnGap) || 0;
  const W = (main.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - gap * (secs.length - 1)) / secs.length;
  const H = main.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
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
    const def = !phone() && w0 < COMFORT_MIN ? Math.max(w0, Math.floor(Math.min(W, COMFORT))) : w0;
    const max = Math.max(w0, ZOOM_MAX);
    const w = !zoom ? def : zoom.mode === "page" ? w0 : zoom.mode === "width" ? Math.max(w0, Math.floor(Math.min(W, FIT_WIDTH_MAX)))
      : Math.min(max, Math.max(w0, Math.round(w0 * zoom.f)));
    sec.style.setProperty("--pw", `${w}px`);
    sf.style.width = `${w}px`;
    paintCanvas(sf, w - frame);
    lastBox = { w, h: Math.floor((w - frame) * ph / pw + frame) };
    sizes = { w0, w, max, def };
  }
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
  zoom = z;
  fitPages(viewCentre());
  saveState(+pageIn.value);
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
new ResizeObserver(() => { if (current.length > 1 && shownTwo !== (shown().length > 1)) paint(); else fitPages(viewCentre()); fitHeader(); }).observe(main);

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

const LONG_PRESS = 500, SWIPE = 50, SLOP = 10;
let gesture: { id: number; x: number; y: number; dx: number; dy: number; long: boolean; timer: number } | null = null;
main.addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  endGesture();   // a gesture whose pointerup went elsewhere
  try { main.setPointerCapture(e.pointerId); } catch { /* a synthetic event: no capture */ }
  const g = { id: e.pointerId, x: e.clientX, y: e.clientY, dx: 0, dy: 0, long: false, timer: 0 };
  // a long press on any word opens its card
  const hit = wordAt(e.clientX, e.clientY);
  if (hit) g.timer = window.setTimeout(() => { g.long = true; showWord(hit, g.x, g.y); }, LONG_PRESS);
  gesture = g;
});
main.addEventListener("pointermove", (e) => {
  const g = gesture;
  if (!g || e.pointerId !== g.id) return;
  g.dx = e.clientX - g.x; g.dy = e.clientY - g.y;
  if (Math.abs(g.dx) > SLOP || Math.abs(g.dy) > SLOP) clearTimeout(g.timer);
  // the page follows a sideways drag a little
  if (!g.long && Math.abs(g.dx) > SLOP && Math.abs(g.dx) > Math.abs(g.dy)) {
    main.classList.add("dragging");
    main.style.setProperty("--drag", `${(g.dx * 0.4).toFixed(1)}px`);
  }
});
function endGesture() {
  if (gesture) clearTimeout(gesture.timer);
  gesture = null;
  main.classList.remove("dragging");
  main.style.removeProperty("--drag");
}
main.addEventListener("pointercancel", endGesture);
main.addEventListener("pointerup", (e) => {
  const g = gesture;
  if (!g || e.pointerId !== g.id) return;
  endGesture();
  if (g.long) return;
  // F1: a muṣḥaf opens right to left: the page dragged to the right brings the next page, to the left the previous
  if (Math.abs(g.dx) > SWIPE && Math.abs(g.dx) > 1.5 * Math.abs(g.dy)) { step(g.dx > 0 ? 1 : -1, true); return; }
  if (Math.abs(g.dx) > SLOP || Math.abs(g.dy) > SLOP) return;
  const hit = wordAt(e.clientX, e.clientY);
  // a wide screen: a click on a word opens its card, anywhere else closes it (as before)
  if (!phone()) { showWord(hit, e.clientX, e.clientY); return; }
  // a phone: a marked word opens its card; the edges turn the page (left: next, right: previous); else the bars
  if (hit && hit.r.marked?.has(hit.slot)) { showWord(hit, e.clientX, e.clientY); return; }
  const b = main.getBoundingClientRect(), fx = (e.clientX - b.left) / b.width;
  if (fx < 0.15) { step(1, true); return; }
  if (fx > 0.85) { step(-1, true); return; }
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
    const sw = bar ? `<span class="sw bar${dash ? " dash" : ""}" style="border-color:${e.colour}"></span>` : `<span class="sw" style="background:${e.colour}"></span>`;
    return `<li><span class="sws" aria-hidden="true">${sw}</span><span class="lab">${esc(e.label)}<span class="how">${esc(e.how)}</span></span></li>`;
  }).join("");
  // the madd signs, when the page has them (src/madd_reader.ts): drawn from the same outlines as the page's
  const on = shown().find((r) => r.madd.state === "on");
  const box = $("key-madd");
  box.hidden = !on;
  const list = box.querySelector("ul")!;
  list.innerHTML = "";
  if (on) {
    const names = lengthNames(catalogues.get(on.rawi)?.keys ?? [], on.madd.alifs!);
    const G = shaper.glyphOf(0x0653)!, [bx0, by0, bx1, by1] = shaper.inkBounds(G);
    const boat = shapesOf(shaper, G)[READER_MADD_FORM];
    const [sx0, sy0, sx1, sy1] = boat.box;
    const W = Math.max(bx1 - bx0, sx1 - sx0) * 1.3, H = Math.max(by1 - by0, sy1 - sy0) * 1.3;
    // y up in the font: flipped, each outline centred on its own box
    const svg = (d: string, [x0, y0, x1, y1]: number[]) => `<svg class="sg madd" viewBox="${-W / 2} ${-H / 2} ${W} ${H}" aria-hidden="true">` +
      (d ? `<path transform="scale(1 -1) translate(${-(x0 + x1) / 2} ${-(y0 + y1) / 2})" d="${d}"/>` : `<path class="none" d="M${-W * 0.3} 0H${W * 0.3}"/>`) + `</svg>`;
    const sign = [svg("", [0, 0, 0, 0]), svg(shaper.glyphPath(G) ?? "", [bx0, by0, bx1, by1]), svg(boat.d, boat.box)];
    list.innerHTML = KEY_SIGNS.map((k, i) => `<li><span>${sign[i]}${esc([names.get(k.alifs), k.how].filter(Boolean).join(": "))}</span></li>`).join("");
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
const MADD_SUB = "The length of each madd by its sign: no maddah, the maddah, or a sign of its own";
/** The setting is off the table (disabled, with the reason) when no reading on screen has madd data. */
function syncMaddRow() {
  const here = [rawiSel.value, ...(cmpRawi ? [cmpRawi] : [])];
  const none = maddRuwat !== null && !here.some((r) => maddRuwat!.has(r));
  maddBox.disabled = none;
  $("madd-row").classList.toggle("off", none);
  $("madd-sub").textContent = none ? `No madd signs for ${here.length > 1 ? "these readings" : "this reading"} yet` : MADD_SUB;
  if (maddRuwat === null) void knowMaddRuwat().then(() => { if (maddRuwat) syncMaddRow(); });
}

// --- notices ----------------------------------------------------------------------------------------------

function renderNotices(r: Reading, rs: Reading[] = [r]) {
  const out: string[] = [];
  if (!r.pack) {
    out.push(`<div class="notice info">Page ${r.page}: only the default reading of ${esc(NAMES[r.rawi])} is shown here. No reading pack ` +
      `covers it (the packs end at page ${lastPackPage(r.rawi)}), so the options are unavailable on this page.</div>`);
  }
  // a refusal is shown in the options panel (beside the choice that caused it); here only its one-line pointer
  if (r.refusal?.kind === "disallowed" || r.refusal?.kind === "global") {
    out.push(`<div class="notice refused small-notice">Some of your choices cannot be read together: the page shows ` +
      `${r.showing === "last valid" ? "your last accepted choice" : "the default reading"}. <button class="link" data-open-panel>See the options</button></div>`);
  } else {
    for (const d of r.dropped) {
      const k = keyOf(r.rawi, d.key);
      out.push(`<div class="notice info">${keyText(k)}: this page has only ${d.has.map((w) => wajhText(k, w)).join(", ")}, not your ` +
        `${wajhText(k, d.wajh)}; it is read at the page's default here.</div>`);
    }
  }
  // the madd signs that could not be had, for a rāwī the data's index lists (nothing for one it does not, or while it is unknown)
  for (const x of rs) {
    const t = x.madd.state === "stale" || maddRuwat?.has(x.rawi) ? maddNotice(x.madd.state, NAMES[x.rawi] ?? x.rawi) : null;
    if (t) out.push(`<div class="notice info" role="status">${esc(t)}</div>`);
  }
  notices.innerHTML = out.join("");
  notices.querySelector<HTMLButtonElement>("[data-open-panel]")?.addEventListener("click", () => {
    setSheet(true);
    panel.scrollTo({ top: 0, behavior: "smooth" });
  });
}

// --- refusals: one line per conflict (by label), its cite, the fixes as buttons ------------------------------

/** The fixes the refusal box offers (its buttons index this). */
let shownFixes: Fix[] = [];

function refusalBox(r: Reading): string {
  shownFixes = [];
  if (r.refusal?.kind !== "disallowed" && r.refusal?.kind !== "global") return "";
  const cat = catalogues.get(r.rawi)!;
  const global = r.refusal.kind === "global";
  const cs: (Conflict & { pages?: number[] })[] = global ? (r.refusal as { conflicts: GlobalConflict[] }).conflicts : conflicts(r.pack!, r.pageChoice, (r.refusal as { ids: string[] }).ids);
  shownFixes = global ? globalFixes(cat, choices[r.rawi] ?? {}, lastKey) : fixes(r.pack!, r.pageChoice, (r.refusal as { ids: string[] }).ids, lastKey);
  // one row per (constraint, wujūh met): a constraint met on several page shapes the same way is one row, pages merged
  const rows = new Map<string, { c: Conflict; pages: Set<number> }>();
  for (const c of cs) {
    const sig = c.constraint.id + "|" + c.parts.map((p) => p.wajh).join("+");
    const row = rows.get(sig) ?? { c, pages: new Set<number>() };
    for (const p of c.pages ?? []) row.pages.add(p);
    rows.set(sig, row);
  }
  const items = [...rows.values()].map(({ c, pages }) => {
    const pc = cat.constraints.enforced.find((x) => x.id === c.constraint.id);
    const what = c.parts.map((p) => {
      const k = keyOf(r.rawi, p.key) ?? keyOf(r.rawi, p.cat);
      return `<span class="pick">${keyText(k)}: <b>${wajhText(k, p.wajh)}</b></span>`;
    }).join(`<span class="with">with</span>`);
    const meta: string[] = [];
    const cite = pc?.cite.length ? pc.cite.join(" · ") : (c.constraint.cite ?? "");
    if (cite) meta.push(`<span class="cite">${esc(cite)}</span>`);
    if (global && pages.size) {
      const ps = [...pages].sort((a, b) => a - b);
      meta.push(ps.includes(r.page) ? `on this page${ps.length > 1 ? ` and ${ps.length - 1} more` : ""}`
        : `on ${ps.length} page${ps.length > 1 ? "s" : ""}, e.g. <button class="link" data-go-page="${ps[0]}">page ${ps[0]}</button>`);
    }
    const note = exceptionNote(cat, pc);
    if (note) meta.push(note);
    return `<li><div class="what-not">${what}</div><div class="meta">${meta.join(" · ")}</div></li>`;
  });
  const plain = (k: CatKey | undefined, w: string) => `${k?.label ?? "option"} to ${k?.labels?.[w]?.en ?? k?.labels?.[w]?.ar ?? w}`;
  const btns = shownFixes.map((f, i) => `<button class="fix" data-fix="${i}" aria-label="Set ${esc(Object.entries(f.set).map(([k, w]) => plain(keyOf(r.rawi, k), w)).join(" and "))}">` +
    Object.entries(f.set).map(([k, w]) => { const ck = keyOf(r.rawi, k); return `${keyText(ck)} → <b>${wajhText(ck, w)}</b>`; }).join(`<span class="and">and</span>`) +
    `</button>`).join("");
  return `<div class="refusal" role="alert"><div class="rh"><b>Cannot be read together</b>` +
    `<span class="shown">showing ${r.showing === "last valid" ? "your last accepted choice" : "the default reading"}</span></div>` +
    `<ul>${items.join("")}</ul>` +
    `<div class="fixes">${btns}<button class="undo" data-undo>Undo my last change</button></div></div>`;
}

// --- the options panel ----------------------------------------------------------------------------------------

function setChoice(rawi: string, set: Record<string, string | null>) {
  toggleAt = performance.now();
  endStop();
  const c = { ...(choices[rawi] ?? {}) };
  for (const [k, w] of Object.entries(set)) { if (w === null) delete c[k]; else c[k] = w; }
  choices[rawi] = c;
  draw();
}

function optRow(rawi: string, k: CatKey, pk: PageKey | null, r: Reading): string {
  const chosen = choices[rawi]?.[k.key];
  const here = pk?.here ?? null;
  const sel = chosen !== undefined && (!here || here.includes(chosen)) ? chosen : (here?.[0] ?? k.wujuh[0].wajh);
  const name = k.kind === "farsh" ? "" : `<span class="kl">${esc(k.label ?? "")}</span>`;
  const head = [name];
  if (k.scope === "place" && k.slot) head.push(`<span class="word">${wordSVG(k.word)}<span class="where">${esc(placeOf(k))}</span></span>`);
  if (chosen !== undefined) head.push(`<button class="reset" data-reset="${esc(k.key)}">Reset</button>`);
  const wuj = rowWujuh(k, here);
  const segs = wuj.map((w, i) => {
    const absent = here !== null && !here.includes(w);
    const isDef = here ? w === here[0] : i === 0;
    return `<button role="radio" aria-checked="${w === sel}" data-key="${esc(k.key)}" data-w="${i}"${absent ? ` class="absent" disabled title="Not offered on this page"` : ""}>` +
      `${wajhLabel(k, w)}${isDef ? `<span class="def">default${here && here[0] !== k.wujuh[0].wajh ? " on this page" : ""}</span>` : ""}</button>`;
  }).join("");
  const notes: string[] = [];
  if (k.kind === "waqf" || pk?.stopOnly) notes.push(`Acts on a sūrah's last word only: a page is read joined to the next, and stopped where the sūrah ends.`);
  if (pk && pk.slots.length === 0) notes.push(`No word on this page changes with it alone (it may matter for a constraint, or with another option).`);
  if (!k.switchable) notes.push(`<span class="warn">Offered on ${k.wujuh_vary?.filter((v) => v.wujuh.length > 1).reduce((a, v) => a + v.pages.length, 0) ?? 0} page(s) only; elsewhere it has one wajh.</span>`);
  if (k.wujuh_vary) notes.push(`<span class="warn">Its wujūh differ by page: ${k.wujuh_vary.map((v) => `${v.wujuh.map((w) => wajhText(k, w)).join(" / ")} on ${v.pages.length} page${v.pages.length > 1 ? "s" : ""}`).join("; ")}.</span>`);
  if (here && chosen !== undefined && !here.includes(chosen)) notes.push(`<span class="warn">Your choice, ${wajhText(k, chosen)}, is not offered on this page: read at the default here.</span>`);
  const cites = citesOf(k);
  const ex = !pk ? (k.visible_on.length ? `<button class="ex" data-go="${k.visible_on[0]}">Show an example (page ${k.visible_on[0]})</button>`
    : `<div class="note">No built page shows it visibly (${k.pages} page${k.pages === 1 ? "" : "s"} have it).</div>`) : "";
  void r;
  return `<div class="opt" id="opt-${esc(k.key)}"><div class="opt-h">${head.join("")}</div>` +
    (k.sublabel ? `<div class="sublabel">${esc(k.sublabel)}</div>` : "") +
    `<div class="seg" role="radiogroup" aria-label="${esc(k.label ?? (k.slot ? `farsh ${placeOf(k)}` : "option"))}">${segs}</div>` +
    (cites ? `<div class="cites">${esc(cites)}</div>` : "") +
    notes.map((n) => `<div class="note">${n}</div>`).join("") + ex + `</div>`;
}

function renderPanel(r: Reading) {
  const rawi = r.rawi, cat = catalogues.get(rawi)!;
  const nSet = Object.keys(choices[rawi] ?? {}).length;
  const head = `<div class="ph"><b>${esc(NAMES[rawi] ?? rawi)}</b><span class="count">${nSet ? `${nSet} option${nSet > 1 ? "s" : ""} set` : "default reading"}</span>` +
    `<button data-reset-all ${nSet ? "" : "disabled"}>Reset all</button><button class="x close" data-close aria-label="Close the options">${CLOSE_ICON}</button></div>`;
  let body: string;
  const onPage = new Set(r.keys.map((k) => k.cat.key));
  const rest = cat.keys.filter((k) => offered(k) && !onPage.has(k.key));
  const group = (title: string, ks: CatKey[]) => ks.length ? `<div class="sub">${title} (${ks.length})</div>` + ks.map((k) => optRow(rawi, k, null, r)).join("") : "";
  const all = `<details class="all"${r.pack ? "" : " open"}><summary>All options (${rest.length} more)</summary>` +
    group("Rāwī-wide", rest.filter((k) => k.scope !== "place")) +
    group("Places (uṣūl)", rest.filter((k) => k.scope === "place" && k.kind === "usul")) +
    group("Farsh", rest.filter((k) => k.kind === "farsh")) + `</details>`;
  if (!r.pack) {
    body = `<div class="psec"><h3>On this page</h3><div class="empty">Options are unavailable here: no reading pack covers this page (the packs end at page ${lastPackPage(rawi)}).</div></div>`;
  } else {
    const rk = r.keys.filter((k) => k.cat.scope !== "place"), pl = r.keys.filter((k) => k.cat.scope === "place");
    body = `<div class="psec"><h3>On this page (${r.keys.length})</h3>` +
      (r.keys.length ? "" : `<div class="empty">No option of ${esc(NAMES[rawi])} on this page.</div>`) +
      (rk.length && pl.length ? `<div class="sub">Rāwī-wide</div>` : "") + rk.map((k) => optRow(rawi, k.cat, k, r)).join("") +
      (pl.length ? `<div class="sub">This page's places</div>` : "") + pl.map((k) => optRow(rawi, k.cat, k, r)).join("") + `</div>`;
  }
  const open = panelBody.querySelector("details.all")?.hasAttribute("open");
  const scroll = panel.scrollTop;
  panelBody.innerHTML = `<div class="ptop">${head}${refusalBox(r)}</div>` + body + (rest.length ? all : "");
  if (open !== undefined) panelBody.querySelector("details.all")?.toggleAttribute("open", open || !r.pack);
  panel.scrollTop = scroll;
  const refused = r.refusal?.kind === "disallowed" || r.refusal?.kind === "global";
  // the Options button (the bar): how many options this page has, and a refusal
  optBtn.innerHTML = `Options<span class="n">${r.pack ? `${r.keys.length} here` : "none here"}</span>` +
    (refused ? `<span class="badge">refused</span>` : "");
  optBtn.setAttribute("aria-label", `Options: ${r.pack ? `${r.keys.length} on this page` : "none on this page"}${nSet ? `, ${nSet} set` : ""}${refused ? ", a choice refused" : ""}`);
  if (narrow()) fitBar();   // the Options button's count changes its width
  panelBody.querySelector<HTMLButtonElement>("[data-reset-all]")?.addEventListener("click", () => { lastKey = null; choices[rawi] = {}; toggleAt = performance.now(); draw(); });
}
panelBody.addEventListener("click", (e) => {
  const b = (e.target as HTMLElement).closest("button");
  if (!b) return;
  const rawi = rawiSel.value;
  if (b.dataset.key !== undefined) {
    const k = keyOf(rawi, b.dataset.key)!;
    const pk = current[0]?.keys.find((x) => x.cat.key === k.key);
    const list = rowWujuh(k, pk?.here ?? null);
    const w = list[+b.dataset.w!];
    lastKey = k.key;
    // the page's (or, off the page, the catalogue's) default: no entry in the choice
    const def = pk ? pk.here[0] : k.wujuh[0].wajh;
    setChoice(rawi, { [k.key]: w === def ? null : w });
  } else if (b.dataset.reset !== undefined) {
    setChoice(rawi, { [b.dataset.reset]: null });
  } else if (b.dataset.fix !== undefined) {
    const f = shownFixes[+b.dataset.fix];
    if (f) setChoice(rawi, f.set);
  } else if (b.dataset.undo !== undefined) {
    toggleAt = performance.now();
    choices[rawi] = { ...(lastGood[rawi] ?? {}) };
    draw();
  } else if (b.dataset.goPage !== undefined) {
    jump(+b.dataset.goPage);
  } else if (b.dataset.close !== undefined) {
    setSheet(false);
  } else if (b.dataset.go !== undefined) {
    const key = b.closest(".opt")!.id.slice(4);
    jump(+b.dataset.go);
    setTimeout(() => flash(key), 50);
  }
});

function flash(key: string) {
  const el = document.getElementById(`opt-${key}`);
  if (!el) return;
  setSheet(true);
  // scroll the panel only (scrollIntoView would move the page too)
  panel.scrollTo({ top: el.offsetTop - panel.clientHeight / 3, behavior: "smooth" });
  el.classList.add("flash");
  setTimeout(() => el.classList.remove("flash"), 1600);
}

// --- the word card ----------------------------------------------------------------------------------------------

/** The word's verse in the rāwī's own numbering, where it is not the slot's (Ḥafṣ's) verse. */
function verseNote(v: PageView, slot: string): string {
  const [s, a] = slot.split(":");
  const n = verseOf(v, slot);
  if (n == null || String(n) === a.replace(/[a-h]$/, "")) return "";
  return `<div class="note">Āyah ${s}:${n} in ${esc(NAMES[v.rawi] ?? v.rawi)}'s numbering (${esc(v.ayah_count)}); Ḥafṣ ${s}:${esc(a)}</div>`;
}

/** The rukūʿ that ends after this word, when the rukūʿ marks are shown: the print's three numbers. */
function rukuNote(v: PageView, slot: string): string {
  const m: RukuMark | undefined = rukuBox.checked ? v.ruku?.marks[slot] : undefined;
  if (!m) return "";
  return `<div class="note ruku-note">Rukūʿ ends here (13-line Indo-Pak): <b>${m.in_surah}</b> in the sūrah · <b>${m.ayat}</b> āyāt` +
    (m.in_juz == null ? " · no number in the juzʾ in the print" : ` · <b>${m.in_juz}</b> in the juzʾ`) + `</div>`;
}

let cardAt: { x: number; y: number; rawi: string } | null = null;
function closeCard() { card.hidden = true; if (selected) { selected = null; paint(); } }
function openCard(slot: string) {
  const r = current.find((x) => x.rawi === (cardAt?.rawi ?? rawiSel.value)) ?? current[0];
  const it = r.view.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((x): x is Extract<Item, { t: "word" }> => x.t === "word" && x.slot === slot);
  if (!it) { card.hidden = true; return; }
  const rules = r.view.rules.filter((x) => x.slot === slot);
  // (a word redrawn by the stop is not changed by a choice: the stop says so itself)
  const ch = r.base && changedSlots(r.base, r.view).has(slot) && r.showing === "choice" && !r.stopped?.slots.includes(slot);
  const onPage = new Set(r.keys.map((k) => k.cat.key));
  const items = rules.map((x) => {
    const k = keyOf(r.rawi, `${x.cat}@${slot}`) ?? keyOf(r.rawi, x.cat);
    const link = k && onPage.has(k.key) ? ` <a data-opt="${esc(k.key)}">option</a>` : "";
    const cites = k ? citesOf(k, x.wajh) : "";
    // a farsh feature (ishmām, ikhtilās) has no catalogue key: its name from labels.ts FEATURE_LABELS
    const feat = x.cat === FEATURE_CAT && Object.hasOwn(FEATURE_LABELS, x.wajh) ? FEATURE_LABELS[x.wajh] : null;
    return `<li>${k ? `${keyText(k)}: ` : feat ? "farsh: " : ""}<b>${feat ? esc(feat) : wajhText(k, x.wajh)}</b>` +
      `${x.differs ? `<span class="tag">differs from Ḥafṣ</span>` : ""}${cites ? `<div class="cites">${esc(cites)}</div>` : ""}${link}</li>`;
  });
  const fk = keyOf(r.rawi, `farsh:${slot}`);
  if (fk) {
    items.push(`<li>Farsh, ${fk.wujuh.length} wujūh:${fk.wujuh.map((w) => ` ${wordSVG(w.wajh)}`).join("")}` +
      `<div class="cites">${esc(citesOf(fk))}</div>${onPage.has(fk.key) ? ` <a data-opt="${esc(fk.key)}">option</a>` : ""}</li>`);
  } else if (it.farsh) {
    items.push(`<li>A farsh word of ${esc(NAMES[r.rawi])} here (no choice).</li>`);
  }
  card.innerHTML = `<div class="ch">${wordSVG(drawnText(it))}<span class="slot">${esc(slot)}</span><button class="x" aria-label="Close the word card">${CLOSE_ICON}</button></div>` +
    verseNote(r.view, slot) + rukuNote(r.view, slot) +
    (it.hafs && it.hafs !== it.text ? `<div class="hafs">Ḥafṣ ${wordSVG(it.hafs)}</div>` : "") +
    (it.text == null ? `<div class="note">No written text for this rāwī here; Ḥafṣ's is drawn in grey.</div>` : "") +
    (ch ? `<div class="note"><span class="tag">changed by your choices</span></div>` : "") +
    stopSection(r, slot) +
    (items.length ? `<ul>${items.join("")}</ul>` : `<div class="note">No rule on this word.</div>`);
  card.hidden = false;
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
  card.querySelector<HTMLElement>("[data-readon]")?.addEventListener("click", () => readOn());
  card.querySelectorAll<HTMLElement>("[data-form]").forEach((b) => b.addEventListener("click", () => setStopForm(+b.dataset.form!)));
  const forms = [...card.querySelectorAll<HTMLElement>("[data-form]:not([disabled])")];
  forms.forEach((b, i) => b.addEventListener("keydown", (e) => {
    // a radio group: the arrows move and choose (the card's own keys: they never turn the page)
    const d = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const to = forms[(i + d + forms.length) % forms.length];
    cardFocus = `[data-form="${to.dataset.form}"]`;
    setStopForm(+to.dataset.form!);
  }));
  if (cardFocus) { card.querySelector<HTMLElement>(cardFocus)?.focus(); cardFocus = null; }
}

// --- a stop on the word (the card's "Stop here"; src/stops.ts, render/stops.py) -------------------------------------

/** The card's part about a stop on its word: the control, or the stop drawn with its forms and the way back. */
function stopSection(r: Reading, slot: string): string {
  if (!r.pack) return `<div class="stopbox"><div class="note">A stop can be drawn only on a page with a reading pack.</div></div>`;
  const on = r.stopped && r.stopped.stop.slot === slot ? r.stopped.stop : null;
  // a rāwī or page the stop data does not have: no control (until the index is in, the control is offered)
  const covered = stopData.covers(r.rawi, r.page);
  if (covered === null) void stopData.index().then(() => { if (selected === slot && !card.hidden) openCard(slot); }, () => {});
  if (!on && covered === false) return "";
  if (!on) {
    const n = stopNote && stopNote.rawi === r.rawi && stopNote.page === r.page && stopNote.slot === slot ? stopNote : null;
    const busy = n?.kind === "loading";
    return `<div class="stopbox"><button class="stopbtn" data-stop${busy ? " disabled aria-busy=\"true\"" : ""}>${busy ? "Loading the stop…" : "Stop here"}</button>` +
      (r.stopped ? `<div class="note">You are stopped on another word; this moves the stop here.</div>` : "") +
      (n && !busy ? `<div class="note warn" role="status">${stopNoteText(n, r)}</div>` : "") + `</div>`;
  }
  const back = `<button class="readon" data-readon>Read on</button><div class="note">Read on returns to the joined reading.</div>`;
  const head = `<div class="stoph" role="status">Stopped here</div>`;
  if (!on.row) return `<div class="stopbox on">${head}<div class="note">Written the same at a stop, and the next word starts the same way.</div>${back}</div>`;
  const row = on.row, b = on.bundle;
  const its = row.f[on.form][2] ?? {};
  const text = (s: string) => Object.hasOwn(b.items[its[s]] ?? {}, "text");
  const lines: string[] = [];
  // the word: its stop form where its letters change; else how its end is read (render/stops.py `ENDS`, with pages)
  const end = row.e ? b.ends?.[row.e] : undefined;
  if (text(slot)) lines.push("Drawn in its stop form.");
  else if (end) lines.push(esc(end.en) + (end.cites.length ? ` <span class="cites">${esc(end.cites.join(", "))}</span>` : ""));
  else lines.push("Written the same at a stop.");
  if (its[slot] !== undefined && !text(slot)) {
    const own = b.items[its[slot]] as { rules?: unknown[] | null } | undefined;
    lines.push(own && Object.hasOwn(own, "rules") && !own.rules?.length ? "No rule is left on it at the stop." : "Its rules at the stop are listed below.");
  }
  const next = Object.keys(its).filter((s) => s !== slot);
  if (next.length) lines.push(next.some(text) ? "The next word is drawn as a fresh start." : "The next word is read as a fresh start; its letters do not change.");
  const forms = stopForms(b, row);
  let chooser = "";
  if (forms.length > 1) {
    const btn = (f: (typeof forms)[number]) => {
      const name = f.labels ? (f.labels.ar ? `<span class="ar" dir="rtl" lang="ar">${esc(f.labels.ar)}</span>` : "") + (f.labels.en ? `<span class="en">${esc(f.labels.en)}</span>` : "") : `<span class="en">${esc(f.label ?? "")}</span>`;
      return `<button role="radio" aria-checked="${f.i === on.form}" data-form="${f.i}" tabindex="${f.i === on.form ? 0 : -1}"${f.refused ? " disabled" : ""}>${name}` +
        `${f.isDefault ? `<span class="def">default</span>` : ""}${f.refused ? `<span class="def">not with the default options</span>` : ""}` +
        `${f.cites.length ? `<span class="cites">${esc(f.cites.join(", "))}</span>` : ""}</button>`;
    };
    chooser = `<div class="note">${forms.length} ways to stop on it for ${esc(NAMES[r.rawi] ?? r.rawi)}; only the one chosen is drawn:</div>` +
      `<div class="forms" role="radiogroup" aria-label="Stop forms">${forms.map(btn).join("")}</div>`;
  } else if (forms[0].label) {
    const f = forms[0];
    chooser = `<div class="note">${f.labels?.en ? esc(f.labels.en) : esc(f.label!)}${f.cites.length ? ` · ${esc(f.cites.join(", "))}` : ""}</div>`;
  }
  return `<div class="stopbox on">${head}${lines.map((l) => `<div class="note">${l}</div>`).join("")}${chooser}${back}</div>`;
}

function stopNoteText(n: StopNote, r: Reading): string {
  const who = esc(NAMES[r.rawi] ?? r.rawi);
  switch (n.kind) {
    case "failed": return "The stop forms could not be loaded. Check the connection and press Stop here again. The page is unchanged.";
    case "unbuilt": return `Stop forms for ${who} on this page are not available yet. The page is unchanged.`;
    case "stale": return "The stop forms on the site were made for another version of this page, so they are not drawn. The page is unchanged.";
    case "refused": return "Your options are refused on this page (see Options), so no stop is drawn.";
    case "blocked": {
      const cat = catalogues.get(r.rawi);
      const names = (n.keys ?? []).map((k) => keyText(cat?.keys.find((x) => x.key === k) ?? ({ key: k, label: k } as unknown as CatKey)));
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
          // the form the reader chose for a sūrah's last word (Options, `waqf`), where this word has it; else the default
          const want = choices[r.rawi]?.waqf;
          const pick = got.row && want !== undefined ? got.row.f.findIndex((f) => f[0] === want && f[2] !== null) : -1;
          stop = { ...at, form: pick >= 0 ? pick : got.row?.d ?? 0, bundle: got.bundle, row: got.row };
          stopNote = null;
          cardFocus = "[data-readon]";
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

function setStopForm(i: number) {
  if (!stop?.row?.f[i]?.[2]) return;
  stop = { ...stop, form: i };
  cardFocus ??= `[data-form="${i}"]`;
  draw();
}

function readOn() {
  if (!stop) return;
  endStop();
  cardFocus = "[data-stop]";
  live.textContent = "Reading on.";
  draw();
}

/** A page turn, another rāwī, an option: the stop ends (the next draw shows the page joined). */
function endStop() {
  stop = null;
  stopNote = null;
}

await draw();
