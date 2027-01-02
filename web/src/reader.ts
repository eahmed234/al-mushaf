/** The reader (web/index.html, started by src/web.ts and src/app.ts): pick a rāwī and a page (or a sūrah), see it drawn, and
 *  switch every option the uṣūl or the farsh offer for that rāwī. Pages come from the published readings
 *  (data/v{DATA_SCHEMA}/index.json, the files the apps read too: docs/packs.md; src/readings.ts puts a page together,
 *  src/pack.ts resolves any choice by lookup). The page layout and the script are settings (src/edition.ts). State lives
 *  in the URL hash. The page knows no qirāʾāt rule: keys, wujūh, labels, cites and constraints are the published
 *  catalogue's and the packs'.
 *
 *  This file holds the state's way in and out (the link, storage), moving about, what a page is read as, drawing and
 *  drawing ahead. Each other part of the reader is a module of src/reader/, which imports nothing from this file: what it
 *  asks of the reader it is handed by its `init`, and what it sets up at the start it does in its `mount`. */
import { usesPrint } from "./pausesigns.ts";
import { wordWithSajdah } from "./sajdahs.ts";
import { signsOf, choiceOn, withMadd, withStops, dress, layoutOptions, counted, type Dressing } from "./dress.ts";
import { linkLayout, placeIn, linkSlot, wordSlots, leadsAway, startLink, withLayout, textWidth } from "./edition.ts";
import { printSignsNotice, layoutNotice, scriptNotice, pausesNotice } from "./notices.ts";
import { quarterColumnFor, RUKU_BESIDE, sliceGeometry, widestLine, fitNatural, type PageView, type Item, type Geometry, type LayoutOptions, type DrawList } from "./layout.ts";
import { LINE_PITCH, fitDigitalKhatt, fitMadina } from "./justify.ts";
import { PAGE_PX, MARGIN_PX, pagePitch, layoutSpaced, readerGeometry } from "./setting.ts";
import { prefetchAround } from "./prefetch.ts";
import { PHONE } from "./screen.ts";
import { toSVG } from "./paint.ts";
import { SLICE_STYLE } from "./style.ts";
import { saidLabeller } from "./labels_said.ts";
import { pageChoice, resolve, Refused, changedSlots, type Pack, type Choice } from "./pack.ts";
import { compareReadings } from "./compare.ts";
import type { Readings } from "./readings.ts";
import { firstThatLoads, LoadError } from "./load.ts";
import { versionLine } from "./version.ts";
import { carriedWord, surahOfPage, latinDigits } from "./nav.ts";
import { ownDigits } from "./digits.ts";
import { ayahAt, ayatOf, runsOf } from "./ayat.ts";
import { lentChoices, knownChoices, shownBoxes } from "./sets.ts";
import { marksAyah, placeLink } from "./share.ts";
import { quarterOn, quarterAr } from "./hizb.ts";
import { partHead, type JuzQuarters } from "./juzquarters.ts";
import { largeText, firstSlot, eased, endsOpen, type Place } from "./free.ts";
import { startLang, said, t, iso, isArabic, arDigits, num } from "./i18n.ts";
import { esc, announcement, textLayerHtml, textLayer, unlikeHafs, layerBoxes, type Box } from "./a11y.ts";
import { requestedRawi, unknownRawiNotice } from "./link.ts";
import { chosenValue, type AtStop, type StopRow, type StopOn } from "./stops.ts";
import { stopSet } from "./stopset.ts";
import { BESIDE, rawiOf } from "./ruwat.ts";
import { besideEntry, stillParked, keptAs } from "./beside.ts";
import { linkWujuh, decodeHash, encodeHash, pageKeys, type Catalogue } from "./options.ts";
import { settle, admit, type Settled } from "./settle.ts";
import type { Turn } from "./turn.ts";
import { makeTurner } from "./turner.ts";
import { Recent, drawingKey } from "./prepared.ts";
import { backStack } from "./backstack.ts";
import { monoStyle } from "./mono.ts";
import { readColour, themeOf, THEME_COLOR, dressBars, PAGE_MARKS, still, type PageColour } from "./theme.ts";
import { nightStyle } from "./night.ts";
import { wakeKeeper, browserWake } from "./wake.ts";
import * as mg from "./margin.ts";
import { firstOpening, ringed, TOUR_RAWI, TOUR_WORD, startTour } from "./tour.ts";
import { flashOf, holdSlots } from "./reader/flash.ts";
import { opened as openingIn } from "./opening.ts";
import { wireToolbars } from "./roving.ts";
import { DEV, $, rawiSel, marks, hlBox, rukuBox, pageIn, fitSel, next, main, prev, painter, copyBtn, linkNote, noteLive, RUKU_MARGIN, pageInfo, card, errorBox, stats, phone, live } from "./reader/dom.ts";
import type { Boxes, Goal, Reading, Site, Spread, Section } from "./reader/types.ts";
import { state } from "./reader/state.ts";
import { layout, settings, loadPrint, index, ruwat, NAMES, keepSettings, catalogues, beside, RAWI, here, isBeside, pageOfSlot, allPages, loadCat, readingsOf, loadPack, layouts, opened, READER, site, defaultOf, readings, ip, openBook, visit } from "./reader/book.ts";
import { needShawahid, initShawahid } from "./reader/shawahid.ts";
import { shut, column, inMargin, short, setMargin, fitMargin, mountSheet, initSheet } from "./reader/sheet.ts";
import { renderKey, mountLegend, initLegend } from "./reader/legend.ts";
import { renderNotices, mountNotes, wajhName, initNotes } from "./reader/notes.ts";
import { renderPanel, mountPanel, cap, closeWhy, initPanel } from "./reader/panel.ts";
import { endStop, closeCard, copyText, openCard, cardHolds, fromCard, cardFrom, joinedView, changing, initCard } from "./reader/card.ts";
import { cancelCompare, showRawi, fillPicker, nameRawiButton, mountRawis, initRawis } from "./reader/rawis.ts";
import { followGoto, gPage, gRange, mountGoto, fillGoto, setBookmarks, focusAt, initGoto, openSearch } from "./reader/goto.ts";
import { tourMove, leaveTour, renderTour, enterTour, showStep, mountTour, initTour } from "./reader/tour.ts";
import { screenAt, placeFor, readRows, signStops, followArea, signed, initFreetext } from "./reader/freetext.ts";
import { zoomStep, setZoom, area, sizePages, canvasJobs, viewCentre, fitPages, mountZoom, initZoom } from "./reader/zoom.ts";
import { heed, zoomed, mountPinch, initPinch } from "./reader/pinch.ts";
import { anchorHere, rows, scroller, strip, bench, drawScroll, flowBy, dressRow, mountScroll, lineAt, initScroll } from "./reader/scroll.ts";
import { wordStops, wordsHeld, keepWords, mountKeys, wordEl, showWord, wordAt, dropGesture, initKeys } from "./reader/keys.ts";
import { sayEdition, setText, showEdition, dim, scriptButtons, pauseButtons, TOUR_AGAIN, mountSettings, switchLang, changeLayout, initSettings } from "./reader/settings.ts";
import { mountSets, initSets } from "./reader/sets.ts";
import { mountOffline, onDevice, initOffline } from "./reader/offline.ts";
import { initWords } from "./reader/words.ts";

/** The page shown, kept beside the field that says it: what the field goes back to when it is emptied and left. The number
 *  is in the field's name too: a screen reader may say a number field's name and not its value. */
let pageShown = 0;
function showPage(page: number) { pageShown = page; pageIn.value = String(page); pageIn.setAttribute("aria-label", t("page {0}", num(page))); }

document.body.classList.toggle("dev", DEV);
/** The page's style: the node scripts' default (style.ts), the margin line numbers only under ?dev. */
const DAY_STYLE = DEV ? SLICE_STYLE : { ...SLICE_STYLE, lineNumbers: null };
const NIGHT_STYLE = nightStyle(DAY_STYLE), MONO_STYLE = monoStyle(DAY_STYLE);
/** The style the pages are drawn with now (applyTheme). */
let PAGE_STYLE = DAY_STYLE;
// the interface's language (Settings, "Language"): set, and the markup put in it, before anything is drawn (src/i18n.ts)
startLang(document);
// the page and āyah fields show their numbers in the interface's digits (src/digits.ts)
if (isArabic()) for (const el of [pageIn, gPage, $<HTMLInputElement>("goto-ayah")]) ownDigits(el, arDigits, latinDigits);
wireToolbars(document);

const t0 = performance.now();
openingIn("code");
await openBook();
/** The signs the pages shown have in place of the text's own (src/pausesigns.ts `signsShown`); null: the text's. */
const pageSigns = () => signsOf({ layout: layout.id, pauses: state.pauses, print: state.print, free: settings.free });
/** Reads the print's table where the pages to be shown take it and it is not in yet; null: nothing to wait for. Where it does
 *  not load, the pages have the text's signs, and say so. */
function needPrint(): Promise<void> | null {
  if (state.print || !usesPrint(layout.id, !!state.pauses, settings.free)) return null;
  return loadPrint().then((got) => { state.print = got; }, (e) => { console.error(e); sayEdition(printSignsNotice()); });
}
$("version").textContent = said(versionLine(index));   // which data this is, for a bug report (the settings' last line)
const coldStart = performance.now() - t0;
// the select stays (scripts read its option text; hidden: the picker is the control); a rāwī with no pages is not offered
for (const r of ruwat) rawiSel.add(new Option(NAMES[r] ?? r, r));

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
/** The next saveState pushes a history entry: a deliberate jump (Go to, a sūrah, a juzʾ, a rāwī, an example page). */
let pushNext = false;
const seekWord = (page: number, slot: string) => ({ page, words: (v: PageView) => ayahAt(v, slot)?.slots ?? [] });
const JUST_STOPPED = ".forms [aria-checked=true]";
let lastToggleMs: number | null = null;
/** The word the place is carried by between layouts (src/nav.ts). */
const carried = carriedWord();
/** The rāwīs whose pages were shown, the last first. */
let had: string[] = Array.isArray(state.resumed?.had) ? state.resumed.had : [];
/** A rāwī shown because the one asked for could not be loaded: the one asked for stays the stored one. */
let stoodIn: { asked: string; shown: string } | null = null;
/** The view's boxes as the reader set them: kept, and read where a link names none. */
const boxes: Boxes = { ...state.resumed?.boxes };
for (const [box, name] of [[marks, "marks"], [hlBox, "highlight"], [rukuBox, "ruku"]] as const) box.addEventListener("change", () => { boxes[name] = box.checked; });
{
  // (a step kept before the page was set larger, 2026-12-22, has no `v`: it would be 40% too large now)
  const z = state.resumed?.zoom as Partial<{ mode: string; f: number; v: number }> | undefined;
  let large: number | null;
  if (z?.mode === "page" || z?.mode === "width") state.zoom = { mode: z.mode };
  // (large text, before 2026-12-26: asked once, for what is saved from now on has no such size)
  else if ((large = largeText(z, innerWidth)) !== null) {
    visit.set({ free: true, flow: "scroll" });
    settings.text.size = large;
    keepSettings();
  }
  else if (z?.mode === "scale" && z.v === 2 && Number.isFinite(z.f) && z.f! > 1 && z.f! < 20) state.zoom = { mode: "scale", f: z.f! };
}
/** The page colour: per device, kept like the size. */
let colour = readColour(state.resumed);
const deviceDark = matchMedia("(prefers-color-scheme: dark)"), noColour = matchMedia("(monochrome)");
/** The screen's colours (index.html's variables under `data-theme`), the browser's bars and the pages' style. */
function applyTheme() {
  state.theme = themeOf(colour, deviceDark.matches, noColour.matches);
  if (state.theme !== "day") document.documentElement.dataset.theme = state.theme;
  else delete document.documentElement.dataset.theme;
  document.querySelector<HTMLMetaElement>("meta[name=theme-color]")!.content = THEME_COLOR[state.theme];
  dressBars(state.theme);
  PAGE_STYLE = { day: DAY_STYLE, night: NIGHT_STYLE, mono: MONO_STYLE }[state.theme];
  for (const b of document.querySelectorAll<HTMLElement>("[data-colour]")) b.setAttribute("aria-checked", String(b.dataset.colour === colour));
}
applyTheme();
/** The first visit: nothing stored and nothing in the URL (the first opening is shown). */
const firstRun = firstOpening(state.resumed, location.hash, location.search);

/** Pages under one another, scrolled; else one at a time, turned. */
const scrolling = () => settings.flow === "scroll";

/** Back shuts the margin where it is over the page's place (src/backstack.ts). */
const back = backStack({
  history,
  url: () => location.pathname + location.search + state.stateHash,
  // (after the pop is done with: the step before pushes an entry of its own)
  // (a card over an open pane gives the pane back, as Escape does; that too pushes an entry of its own)
  close: () => { if (state.tour) setTimeout(() => tourMove("back")); else if (state.margin.card) setTimeout(closeCard); else shut(); },
});
/** After the margin opens or shuts, or a step of the first opening. */
const syncBack = () => back.set(state.tour ? state.tour.at !== "reader" : mg.holdsBack(state.margin, column()));
back.start();

const wujuhOf = (rawi: string) => (key: string) => catalogues.get(rawi)?.keys.filter((k) => k.key === key).map(linkWujuh)[0];

state.parked = state.resumed && BESIDE.some((b) => b.id === state.resumed!.rawi) ? state.resumed.rawi : null;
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
  if (settings.ways || DEV || state.linked) $("experimental").hidden = false;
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
  const resume = !/(?:^#|&)(?:r|p)=/.test(hash) && !q.has("rawi") && state.resumed && here(state.resumed.rawi) ? state.resumed : null;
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
  state.linked = !settings.ways && asked !== null && BESIDE.some((b) => b.id === asked) ? hash : null;
  showWays();
  const notes = unknown === null ? [] : [said(unknown)];
  // the page: the word a change of layout names, else the link's, else where the reader left off (by its word, where
  // that was on another layout). It is asked for along with the options, and neither waits for the other
  const place = (resume || foreign) && state.resumed ? placeIn(state.resumed, layout.id) : {};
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
      state.stateHash = "";   // (the address is written again, for the page that stays)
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
  state.parked = stillParked(state.parked, shown, isBeside);
  showPage(page);
  state.sought = word && marksAyah(hash) ? seekWord(+pageIn.value, word) : null;
  // (where the text is not the print's pages, the page read last is opened at the line it was left on)
  const left = opening && state.resumed && !word && here(state.resumed.rawi) === shown && state.resumed.layout === layout.id && state.resumed.page === +pageIn.value ? state.resumed : null;
  state.goTo = { page: +pageIn.value, slot: word ?? at ?? left?.slot, share: left?.down };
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
  state.why = null;
  const view = shownBoxes(s, boxes);
  hlBox.checked = view.highlight;
  marks.checked = view.marks;
  rukuBox.checked = view.ruku;
  fitSel.value = s.fit ?? "justified";
  const other = /(?:^#|&)cmp=([^&]*)/.exec(hash)?.[1];
  if (other && !here(other)) notes.push(t("The link names “{0}” to compare with, which is not a rāwī here.", esc(iso(other))));
  const cmp = s.cmp ? here(s.cmp) : null;
  state.cmpRawi = cmp !== shown ? cmp : null;
  if (!state.cmpRawi) state.showCmp = false;
  const asks2 = /(?:^#|&)at=([^&]*)/.exec(hash)?.[1];
  if (asks2 !== undefined) {
    const slot = linkSlot(hash);
    const found = !!slot && await loadPack(shown, +pageIn.value).then((p) => wordSlots(p.view).includes(slot), () => null);
    if (found === false) notes.push(t("The link names a place that is not in the muṣḥaf: {0}.", esc(iso(asks2))));
  }
  if (lent.lentFor(shown)) notes.push(lentNote());
  showLinkNote(notes.length ? notes.join(" ") : null);
  state.stateHash = hash;
}
const away = (hash: string) => leadsAway(hash, location.search, layout, layouts);
if (!await startLink(() => location.hash, opened.hash, away, applyHash)) { location.reload(); await new Promise(() => {}); }
opening = false;
function saveState(page: number) {
  if (state.leaving || state.tour) return;
  const rawi = rawiSel.value;
  const h = withLayout(encodeHash({ rawi, page, choice: choices[rawi] ?? {}, highlight: hlBox.checked, marks: marks.checked, fit: fitSel.value as "justified" | "digitalkhatt" | "natural", cmp: state.cmpRawi ?? undefined, ruku: rukuBox.checked }, wujuhOf(rawi)), layout.id);
  // F12: a deliberate jump is a history entry (Back returns); a page turn or a toggle replaces the current one
  const push = pushNext, next = new URL(h, location.href).hash, moved = next !== state.stateHash;
  pushNext = false;
  state.stateHash = next;
  if (!lent.lentFor(rawi)) wrote.add(next);
  if (moved) back.write(push);
  storePlace(page);
}
/** The choices and the place, kept: the page with the layout it is a page of, and (once it is read) the word it begins
 *  with, by which another layout finds it. */
function storePlace(page: number) {
  if (state.leaving || state.tour) return;
  const rawi = rawiSel.value, own = state.current[0], line = scrolling() ? anchorHere() : null;
  const first = !own || own.rawi !== rawi || own.page !== page ? undefined : line?.slot ?? wordSlots(own.view)[0];
  const slot = carried.at(first);
  if (first !== undefined) had = [rawi, ...had.filter((x) => x !== rawi)].slice(0, 3);   // (a page of his is shown)
  try {
    localStorage.setItem(STORE, JSON.stringify({ choices: lent.stored(), atStop }));
    localStorage.setItem(READER, JSON.stringify({ rawi: stoodIn?.shown === rawi ? stoodIn.asked : keptAs(rawi, state.parked, isBeside), page, layout: layout.id, ...(slot ? { slot } : {}), ...(slot === first && line ? { down: Math.round(line.down / main.clientHeight * 1e5) / 1e5 } : {}), ...(had.length ? { had } : {}), ...(Object.keys(boxes).length ? { boxes } : {}), ...(state.zoom ? { zoom: { ...state.zoom, v: 2 } } : {}), colour }));
  } catch { /* private mode: the URL still holds it */ }
}

// --- pages and sūrahs -----------------------------------------------------------------------------------

function nearest(p: number): number {
  return allPages.reduce((a, b) => (Math.abs(b - p) < Math.abs(a - p) ? b : a), allPages[0]);
}
const surahAt = (page: number) => surahOfPage(site.surahs, site.pageSurah, page);
/** A page turn from the page itself (a swipe) hides the phone's bars; the bar's own buttons keep them. */
function go(page: number, fromPage = false, seek: typeof state.sought = null, goal: Goal = { page }) {
  if (+pageIn.value !== page || goal.line !== undefined) { endStop(); state.why = null; }
  state.sought = seek;
  state.goTo = goal;
  state.brought = null;
  showPage(page);
  if (fromPage) pushNext = false;
  state.selected = null;
  draw();
}
/** To the page (the screen of free text) on side `d`. */
function step(d: Turn, fromPage = false) {
  const to = neighbour(d);
  if (to) go(to.page, fromPage, null, settings.free ? to : undefined);
}
/** A deliberate jump (Go to, a sūrah, a juzʾ, an example page): a history entry, so Back returns. `slot`: the word gone to, where the
 *  page is more than the screen shows. */
function jump(page: number, seek: typeof state.sought = null, slot?: string, frame?: boolean) {
  turner.cancel();
  pushNext = true;
  go(page, false, seek, { page, slot, frame });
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
  if (state.tour) { if (e.key === "Escape") { e.preventDefault(); tourMove("back"); } return; }
  if (e.key === "Escape") {
    if (inMargin() === "reader" && state.pickMode === "compare") { cancelCompare(); return; }
    const to = mg.escape(state.margin, column());
    if (!to) return;
    if (state.margin.card) closeCard(); else shut();
    return;
  }
  // "/" from anywhere but a field: Go to, with the cursor in its search
  if (e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey && !at?.closest?.("input, textarea, select, [contenteditable]")) {
    e.preventDefault();
    openSearch();
    return;
  }
  // a field, the tabs, a radio group or a list takes its own arrows, and nothing turns under a pane of the whole height
  // (a select is blurred after a change, below, so the arrows turn pages again)
  if (!mg.arrowsTurn(at instanceof Element ? at : null, mg.whole(state.margin, column(), short()))) return;
  // the page size: + (or =) larger, − smaller, 0 the whole page; with Ctrl or ⌘ it stays the browser's own zoom
  if (!e.ctrlKey && !e.metaKey && !e.altKey) {
    if (e.key === "+" || e.key === "=") { e.preventDefault(); zoomStep(1); return; }
    if (e.key === "-" || e.key === "_") { e.preventDefault(); zoomStep(-1); return; }
    if (e.key === "0") { e.preventDefault(); if (settings.free) setText({ size: null }); else setZoom({ mode: "page" }); return; }
  }
  // a muṣḥaf turns right to left: ← is the next page
  if (e.key === "ArrowLeft") turnBy(1);
  if (e.key === "ArrowRight") turnBy(-1);
  // Page Down and Page Up turn the page too; a pane keeps them to scroll itself, a scrolled or free text to move a screen
  if ((e.key === "PageDown" || e.key === "PageUp") && !(e.ctrlKey || e.metaKey || e.altKey || scrolling() || settings.free) && !at?.closest?.("#drawer")) {
    e.preventDefault();
    turnBy(e.key === "PageDown" ? 1 : -1);
    return;
  }
  if (at?.closest?.("button, a, #drawer")) return;   // (Space is theirs; up and down are a pane's own scrolling)
  const on = { ArrowDown: 0.12, ArrowUp: -0.12, PageDown: 0.88, PageUp: -0.88, " ": e.shiftKey ? -0.88 : 0.88 }[e.key];
  if (on === undefined || e.ctrlKey || e.metaKey || e.altKey || !(scrolling() || settings.free)) return;
  e.preventDefault();
  if (scrolling()) main.scrollBy({ top: on * main.clientHeight, behavior: Math.abs(on) < 0.5 || e.repeat || still() ? "auto" : "smooth" });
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
  if (state.cmpRawi === id) state.cmpRawi = was;
  state.parked = stillParked(state.parked, id, isBeside);
  endStop();
  state.why = null; state.selected = null; state.sought = null; state.undo = null; state.naming = null;
  showLinkNote(lent.lentFor(id) ? lentNote() : null);
  showRawi();
  return true;
}
rawiSel.addEventListener("change", () => { const id = rawiSel.value; rawiSel.value = state.current[0]?.rawi ?? id; void setRawi(id); });
// (a field emptied and left goes back to the page shown: `mg.typedPage`)
pageIn.addEventListener("change", () => { const page = mg.typedPage(pageIn.value); if (page === null) pageIn.value = String(pageShown); else jump(page); });
for (const el of [marks, painter, fitSel, hlBox, rukuBox]) el.addEventListener("change", () => draw());
// F13: a select or the page field keeps the focus after a change and would swallow the arrow keys
for (const el of [rawiSel, fitSel, painter, pageIn]) el.addEventListener("change", () => el.blur());
// Back and Forward (the entries the jumps pushed), and a hash set from outside (the scripts, a link)
async function onNavigate() {
  if (state.leaving || location.hash === state.stateHash) return;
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
    fillPicker(state.pickMode);
    if (held) $("rawi-body").querySelector<HTMLElement>(`.rw[tabindex="0"]`)?.focus();
  }
  draw();
}
addEventListener("hashchange", onNavigate);
addEventListener("popstate", (e) => { if (back.pop(e.state) === "navigate") void onNavigate(); });
copyBtn.addEventListener("click", async () => {
  // (the app's own address opens nowhere else: the site's)
  const link = placeLink(location.origin, location.pathname, location.hash);
  // (the button's new words are not said by themselves)
  live.textContent = copyBtn.textContent = await copyText(link) ? t("Copied") : t("It could not be copied.");
  setTimeout(() => (copyBtn.textContent = t("Copy link")), 1500);
});
mountSheet();
for (const q of [mg.COLUMN, mg.SHORT, PHONE]) matchMedia(q).addEventListener("change", () => { setMargin(state.margin); renderTour(); });
mountTour();

// --- the page colour (Settings), and the screen kept awake while reading by touch -----------------------------------
for (const b of document.querySelectorAll<HTMLButtonElement>("[data-colour]")) b.addEventListener("click", () => {
  colour = b.dataset.colour as PageColour;
  applyTheme();
  draw();
});
for (const device of [deviceDark, noColour]) device.addEventListener("change", () => { if (colour === "auto") { applyTheme(); draw(); } });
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
  state.why = null;
  showLinkNote(null);
  void draw();
});
mountRawis();
mountGoto();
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
  const pc = choiceOn(pack, cat, st0.choice);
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
  r.madd = withMadd(r.view, side, r.stops);
  return r;
}

/** The stops put in a reading: the setting's (Settings, "Stops"), and the one the reader asked for on it. Where the stop data
 *  cannot be had the page stays joined, and `none` says so. */
async function putStops(r: Reading, pack: Pack, choice: Choice) {
  const { rawi, page } = r, asked = state.stop && state.stop.rawi === rawi && state.stop.page === page ? state.stop : null;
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
  const over = state.readOver && state.readOver.rawi === rawi && state.readOver.page === page ? state.readOver.slots : null;
  const { view, ...drawn } = withStops(pack, choice, r.view, signs, { set, bundle, page: rows, asked, over, as: (slot, row) => stopOf(rawi, slot, row) });
  r.view = view;
  r.stops = { bundle, asked: asked?.slot ?? null, ...drawn };
}
/** A stop as it is first drawn on a word: by the form the reader chose for a sūrah's last word (Options, `waqf`), where this
 *  word has it, else the default; by his own choice at the stops, where the word has that option. */
function stopOf(rawi: string, slot: string, row: StopRow | null): StopOn {
  const want = choices[rawi]?.waqf;
  const pick = row && want !== undefined ? row.f.findIndex((f) => f[0] === want && f[2] !== null) : -1;
  return { slot, row, form: pick >= 0 ? pick : row?.d ?? 0, start: 0, value: chosenValue(row, atStop[rawi]) };
}

// --- drawing ----------------------------------------------------------------------------------------------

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
const quarterColumn = (size = (PAGE_PX - 2 * MARGIN_PX) * state.shaper.upem / textWidth(layout.id, fitSel.value === "digitalkhatt"), white = MARGIN_PX) =>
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
  prev.disabled = settings.free && !scrolling() ? !!state.spot && !state.spot.prev : page === ps[0];
  next.disabled = settings.free && !scrolling() ? !!state.spot && !state.spot.next : page === last;
  const j = juzOf(page);
  showSurah(page, surahAt(page));
  pageInfo.textContent = `${t("of {0}", last)}${j ? ` · ${t("Juzʾ {0}", j)}` : ""}`;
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
/** The words are to be drawn another way (turned or scrolled, the print's lines or free ones): nothing of the way before is kept. */
function setMode() {
  const mode = `${settings.flow}${settings.free ? " free" : ""}`;
  if (mode === state.shownMode) return;
  state.shownMode = mode;
  state.shownKey = state.drawnAs = "";
  state.spot = null;
  state.anchor = null;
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
  const seq = ++state.drawSeq, to = state.goTo, free = settings.free;
  const come = to?.quiet ? "" : enter;
  enter = "turn";
  const rawi = rawiSel.value;
  const page = nearest(+pageIn.value || layout.first);
  showPage(page);
  showPosition(page);
  saveState(page);
  const frame = to?.frame ? to.slot : undefined;
  if (scrolling()) { if (frame) holdSlots([frame]); await drawScroll(seq, page, to); return; }
  const cmp = state.cmpRawi, who = `${rawi}|${cmp ?? ""}`;
  // free text: the line its screen begins on, where that is known without looking for a word
  const line = !free ? 0 : to && to.slot === undefined && !state.sought ? to.line ?? 0 : undefined;
  let key = `${who}|${page}.${line ?? ""}`;
  const turning = free ? !state.shownKey.startsWith(`${who}|`) || (!!to && !to.quiet) : key !== state.shownKey;
  // the page turned away from is kept, so that turning back is at once
  if (turning) { state.flash = null; keepDrawn(); }
  // a sūrah gone to: its first word framed for a moment, as a changed word is (src/reader/flash.ts)
  if (frame) holdSlots([frame]);
  // a page drawn ahead is shown in this same task: no placeholder, no frame of the old page (one the reader stopped on is never ahead)
  const as = state.stop || state.readOver || line === undefined ? "" : keyFor(page, line);
  const ahead = as ? spreads.get(as) : undefined;
  // a page that takes a moment to read: a light placeholder in its place (not for a toggle on the same page)
  const wait = turning && !ahead ? setTimeout(() => { if (seq === state.drawSeq) placeholder(page); }, 120) : 0;
  try {
    // the rāwī's own reading first, the one compared with it second (on the right of a wide screen)
    let spread = ahead ?? (as && pending.has(as) ? await pending.get(as)! : null);
    if (!spread && free) spread = await screenAt(await placeFor(to, page));
    if (!spread) {
      const ruw = cmp ? [rawi, cmp] : [rawi], rs = await Promise.all(ruw.map((r) => read(r, page)));
      await Promise.all(ruw.map((r) => catalogues.get(r) ?? loadCat(r)));   // (for the marks' names)
      spread = { rs, secs: null, pitch: 0 };
    }
    if (seq !== state.drawSeq) return;
    state.goTo = null;
    clearTimeout(wait);
    openingIn("page");
    const tl = performance.now();
    const rs = spread.rs;
    state.laidPitch = spread.pitch || layOut(rs);
    state.laidArea = areaKey();
    const tp = performance.now();
    // what is on screen is not also "ahead": a later relayout would change it under its key
    spreads.delete(as);
    state.current = rs;
    if (spread.at) {
      const first = firstSlot(rs[0].view.lines);
      state.spot = { at: spread.at, slot: to ? to.slot ?? first : state.spot?.slot ?? first, prev: spread.prev ?? null, next: spread.next ?? null };
      key = `${who}|${state.spot.at.page}.${state.spot.at.line}`;
      pageIn.value = String(rs[0].page);
      showPosition(rs[0].page);
    }
    const now = rs[0].page;
    if (leftOut.size || now !== page) saveState(now);   // (the link and the store hold the choice as it was admitted)
    storePlace(now);   // (now with the word the page begins with)
    paint(turning, come, spread.secs ?? undefined);
    state.shownKey = key;
    noteDrawn();
    showBeside(turning);
    // (the page is not kept waiting for its stops: the words they change are signed when they are in)
    void Promise.all(rs.map(readRows)).then((got) => {
      if (seq !== state.drawSeq || !got.some(Boolean)) return;
      for (const r of rs) signStops(r);
      paint();
      renderKey();
      if (state.selected && !card.hidden) openCard(state.selected);
    });
    prepareAround();
    timed(tl, tp, !!ahead);
    errorBox.replaceChildren();
  } catch (e) {
    clearTimeout(wait);
    if (seq === state.drawSeq) drawFailed(e, page);
  }
}
/** What stands beside the pages, for the readings now on screen: the notices, the options, the key, the card; a turn said once. */
function showBeside(turning: boolean) {
  const rs = state.current, own = rs[0];
  // F22: a page turn or a change of rāwī is said once (not the first page, an option or a word)
  if (turning && announced) announce(rs);
  announced = true;
  prefetchAround(readings, own.page);
  renderNotices(own, rs);
  renderPanel(own);
  renderKey();
  if (!state.selected) closeCard();
  else openCard(state.selected);
  if (inMargin() === "goto") followGoto(turning);
  if (scrolling()) wordStops();
}
/** The dev line: how long the layout (`tl` to `tp`) and the painting took. */
function timed(tl: number, tp: number, ahead: boolean) {
  const te = performance.now(), own = state.current[0];
  if (state.toggleAt !== null) { lastToggleMs = te - state.toggleAt; state.toggleAt = null; }
  stats.textContent = `cold start ${coldStart.toFixed(0)} ms · layout ${(tp - tl).toFixed(1)} ms · paint ${(te - tp).toFixed(1)} ms` +
    (lastToggleMs !== null ? ` · last switch → page ${lastToggleMs.toFixed(0)} ms` : "");
  // (for ?dev and the app's device tests: nothing of it on a visit to the site)
  if (DEV || "Capacitor" in globalThis) (window as any).__last = { layout: tp - tl, paint: te - tp, coldStart, toggle: lastToggleMs, changed: [...changed(own)], refusal: own.refusal, warnings: state.current.flatMap((r) => r.dl!.warnings), ahead };
}
/** F23: a plain sentence and a way out; the stack goes to the console (and on the page under ?dev). A file of the readings that
 *  is gone was named by an index older than the site: the site was updated since, and only a new start reads the new index. */
function drawFailed(e: unknown, page: number) {
  console.error(e);
  const stack = e instanceof Error ? e.stack ?? e.message : String(e);
  if (scrolling()) { scroller.clear(); for (const x of main.querySelectorAll(".ghost, .placeholder")) x.remove(); } else main.replaceChildren();
  zoomed(1);
  state.shownKey = "";
  const updated = e instanceof LoadError && e.kind === "missing";
  // (which file, and why, is in the console: a reader can do nothing with either)
  const why = updated ? t("The site was updated after you opened it. Reload it to read page {0}.", page)
    : t("Page {0} could not be opened. If you are offline, reconnect and try again.", page);
  errorBox.innerHTML = `<p>${why}</p>` +
    `<button data-retry>${updated ? t("Reload") : t("Try again")}</button>` + (DEV ? `<pre>${esc(stack)}</pre>` : "");
  errorBox.querySelector("[data-retry]")!.addEventListener("click", () => { if (updated) { saveState(page); location.reload(); return; } errorBox.replaceChildren(); draw(); });
}
/** The last few: the next page, the previous, and the one just left. */
const spreads = new Recent<Spread>(3);
const pending = new Map<string, Promise<Spread | null>>();

/** All that changes how `page` would be drawn now (src/prepared.ts); `line`: the one a screen of free text begins on. */
function keyFor(page: number, line = 0): string {
  const rawi = rawiSel.value, cmp = state.cmpRawi, n = cmp && !phone() ? 2 : 1;
  const { W, H } = area(n);
  return drawingKey({
    rawi, page, line, flow: settings.flow, free: settings.free ? settings.text : null, cmp, showCmp: !!cmp && phone() && state.showCmp, choice: [choices[rawi] ?? {}, cmp ? choices[cmp] ?? {} : undefined],
    stops: `${stopSet(settings)}${settings.stopMarks ? "+" : ""}`, atStop: [atStop[rawi], cmp ? atStop[cmp] : undefined],
    marks: marks.checked, ruku: rukuBox.checked, divisions: settings.divisions, highlight: hlBox.checked, fit: fitSel.value,
    painter: painter.value, theme: state.theme, pitch: pitchHere(n),
    size: [Math.round(W), settings.free && scrolling() ? 0 : Math.round(H), state.zoom?.mode ?? "", state.zoom && "f" in state.zoom ? state.zoom.f : 0, phone()],
  });
}
/** What of the reading area the text is set by, and what it was when it was: where no page has a screen to fill, its height is nothing to it. */
function areaKey(): string {
  const { W, H } = area(state.cmpRawi && !phone() ? 2 : 1);
  return `${Math.round(W)} ${settings.free && scrolling() ? "" : Math.round(H)} ${phone()}`;
}
/** A reading to read again on the next turn: something of it did not load. */
const lacking = (r: Reading): boolean => r.parts?.some(lacking) ?? (r.stops?.none ?? false);
function noteDrawn() {
  const own = state.current[0];
  const whole = own && own.rawi === rawiSel.value && (state.current[1]?.rawi ?? null) === state.cmpRawi && (settings.free ? areaKey() === state.laidArea : pitchHere(shown().length) === state.laidPitch);
  state.drawnAs = whole && !state.stop && !state.readOver && !state.current.some((r) => r.stops?.asked || lacking(r)) ? keyFor(state.spot?.at.page ?? own.page, state.spot?.at.line) : "";
}
function keepDrawn() {
  if (state.drawnAs) spreads.set(state.drawnAs, { rs: state.current, secs: null, pitch: state.laidPitch, ...(state.spot ? { at: state.spot.at, prev: state.spot.prev, next: state.spot.next } : {}) });
  state.drawnAs = "";
}

/** Read, lay out and build a page (a screen of free text) as it would be drawn now. Says nothing, changes nothing the reader can see. */
function prepare({ page, line }: Place): Promise<Spread | null> {
  const as = keyFor(page, line);
  const hit = spreads.get(as);
  if (hit) return Promise.resolve(hit);
  let p = pending.get(as);
  if (p) return p;
  const ruw = state.cmpRawi ? [rawiSel.value, state.cmpRawi] : [rawiSel.value];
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
  if (settings.free && !scrolling()) return state.spot && (d > 0 ? state.spot.next : state.spot.prev);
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

const turner = makeTurner({
  main, leaf,
  width: () => main.offsetWidth,
  can: (d) => neighbour(d) !== null,
  fill: fillLeaf,
  clear: () => { leafOf = ""; leaf.replaceChildren(); },
  commit: (d, fromPage) => {
    const to = neighbour(d), was = state.shownKey;
    if (!to) return;
    enter = "";
    step(d, fromPage);
    // not ready: its placeholder stays where the slide left it
    if (state.shownKey === was) placeholder(to.page);
  },
  reduced: () => still(),
});

/** One page on or back, for a key or a button. */
function turnBy(d: 1 | -1) {
  if (scrolling()) { flowBy(d); return; }
  turner.finish();
  if (!neighbour(d)) return;
  // a page wider than the area is panned, not slid
  if (main.dataset.over === "x") { step(d); return; }
  // a wide screen with a mouse: the page is there at once, and settles from its side
  if (!phone() && matchMedia("(hover: hover) and (pointer: fine)").matches) {
    enter = d > 0 ? "in-left" : "in-right";
    step(d);
    return;
  }
  turner.slide(d, false);
}
/** The running head and the folio over and under a page `w` px wide, each px, and on a pair the rāwī's name over it. */
const headRoom = (w: number, pages: number) => 2 * Math.min(22, Math.max(13, w * 0.026)) * 1.7 + (pages > 1 ? 20 : 0);
function pitchHere(pages: number): number {
  if (scrolling()) return LINE_PITCH;   // (the print's own: no page has a screen to fill)
  const { W, H } = area(pages), outer = outerMargin();
  return pagePitch(W * PAGE_PX / (PAGE_PX + outer), H - headRoom(W, pages), textWidth(layout.id, fitSel.value === "digitalkhatt"), layout.rows);
}
/** The settings the pages are drawn by now (src/dress.ts). */
const dressing = (): Dressing => ({ layout: layout.id, script: state.script, pauses: state.pauses, print: state.print, free: settings.free, sajdahs: settings.sajdahs, quarters: quartersShown() });
/** The page as drawn (src/dress.ts `dress`): `r.madd.view` (the madd signs in, where there are any), with the settings. The
 *  IndoPak spelling is for drawing only: `r.view` stays what the options resolved to, and the text layer is the engine's own
 *  text. */
function dressed(r: Reading): PageView {
  return dress({ pack: r.pack, madd: r.madd, stops: r.stops }, dressing());
}
/** A reading's draw list, of `view` as `geometry` sets it. */
function drawIn(r: Reading, view: PageView, geometry: Geometry, more: Partial<LayoutOptions>) {
  r.shaper = state.shaper;
  const set = (v: PageView) => layoutSpaced(state.shaper, v, { style: PAGE_STYLE, geometry, marks: marks.checked, label: saidLabeller(catalogues.get(r.rawi)!), ruku: rukuBox.checked, legend: false, ...layoutOptions(r.madd, dressing()), ...more });
  r.dl = set(view);
  const own = settings.free ? eased(view, r.dl) : null;
  if (own) r.dl = set(own);
  signStops(r);
}
/** Two readings of the same words: what each has otherwise, and the other beside it. */
function compared(rs: Reading[]) {
  if (rs.length < 2) return;
  const differs = new Set(compareReadings(rs[0].view, rs[1].view).keys());
  rs.forEach((r, i) => { r.differs = differs; r.beside = rs[1 - i]; });
}
/** The readings' draw lists, at the pitch of the reading area, which it returns. */
function layOut(rs: Reading[]): number {
  const natural = fitSel.value === "natural", dk = fitSel.value === "digitalkhatt";
  const pitch = pitchHere(rs.length > 1 && !phone() ? 2 : 1), views = rs.map(dressed);
  const geometry = natural ? sliceGeometry(1000 / widestLine(state.shaper, views), state.shaper.upem) : readerGeometry(state.shaper.upem, textWidth(layout.id, dk), pitch, layout.rows);
  // the rukūʿ marks are an edition mark set, not a reading: a view option; their margin is there only when they are, and
  // the quarters' words only with the Indo-Pak divisions
  geometry.quarterCol = quarterColumn(geometry.fontSize, geometry.marginRight);
  geometry.outer = outerMargin(geometry.quarterCol);
  compared(rs);
  for (const [i, r] of rs.entries()) drawIn(r, views[i], geometry, { fitLine: natural ? fitNatural : dk ? fitDigitalKhatt : fitMadina });
  return pitch;
}

function placeholderHtml(page: number): string {
  const box = state.lastBox ?? { w: 360, h: 580 };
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
  if (!state.sought) return NONE;
  const { page, words } = state.sought, parts = partsOf(r), own = parts.find((x) => x.page === page);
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
const shownOf = (rs: Reading[]) => (rs.length > 1 && (phone() || state.tour) ? [rs[state.showCmp ? 1 : 0]] : rs);
const shown = () => shownOf(state.current);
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
function buildSection(r: Reading, chosen: string | null, ayah: ReadonlySet<string> = NONE): Section {
  const dl = r.dl!;
  const box = document.createElement("section");
  box.className = "page";
  box.dataset.w = String(dl.width);
  box.dataset.h = String(dl.height);
  // the heading: the rāwī, the page and its sūrahs (read by mobile/scripts/android.mjs: "<rāwī> · page N · …")
  const sus = surahsOn(r.view).map(surahName).filter((s) => s !== undefined);
  const names = sus.map(surahSaid).join(t(", "));
  const juz = juzOf(r.page);
  box.innerHTML = `<h2>${t("{0} · page {1} · {2}", esc(NAMES[r.rawi] ?? r.rawi), r.page, esc(names))}` +
    (juz ? `<span class="sr-only">${t(", ")}${t("Juzʾ {0}", num(juz))}</span>` : "") +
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
    (state.bookmarks.some((b) => b.rawi === r.rawi && onPage(b.slot)) ? `<svg class="ribbon" viewBox="0 0 12 18"><path d="M1 0h10v17l-5-4.6L1 17Z"/></svg>` : "") +
    `<span>${juzSide(r, r.page, j)}</span>`;
  if (!running) box.append(head);
  // highlight (changed words) and the selected word: rectangles behind the glyphs, from the word boxes
  const hl = hlBox.checked ? changed(r) : new Set<string>();
  // the word the reader stopped on keeps a dashed frame while its card is closed, so that he sees why it is drawn so (the
  // setting's stops have none: they are on every line)
  const stopAt = r.stops?.asked;
  const look = PAGE_MARKS[state.theme];
  // comparing: a box behind each word the two read differently (a frame is for the word in hand, and the one stopped on)
  const differs = r.differs ?? NONE;
  // the first opening's word: ringed to be tapped (step 2) and where step 3's choice shows, then chosen as a tapped
  // word is
  const toTap = ringed(state.tour, r.rawi, r.keys);
  if (state.tour?.at === "answer" && r.rawi === TOUR_RAWI) chosen = TOUR_WORD;
  const rects = dl.words.filter((w) => hl.has(w.slot) || differs.has(w.slot) || w.slot === chosen || w.slot === stopAt || w.slot === toTap).map((w) => {
    const sel = w.slot === chosen;
    return { x: w.x0 - 3, y: w.y0 + 4, w: w.x1 - w.x0 + 6, h: w.y1 - w.y0 - 8, fill: hl.has(w.slot) || differs.has(w.slot) ? look.changed : sel ? look.chosen : "none", stroke: sel || w.slot === stopAt || w.slot === toTap ? look.line : "none", dash: !sel && (w.slot === stopAt || w.slot === toTap) };
  });
  // the āyah asked for: a box on each line it is on, under the others
  for (const q of runsOf(dl.words, ayah)) rects.unshift({ x: q.x0 - 5, y: q.y0 + 4, w: q.x1 - q.x0 + 10, h: q.y1 - q.y0 - 8, fill: look.chosen, stroke: look.line, dash: false });
  const surface = document.createElement("div");
  surface.className = "surface";
  if (state.lastBox) surface.style.width = `${state.lastBox.w}px`;
  if (painter.value === "svg") {
    const extra = rects.map((q) => `<rect x="${q.x.toFixed(1)}" y="${q.y.toFixed(1)}" width="${q.w.toFixed(1)}" height="${q.h.toFixed(1)}" rx="6" fill="${q.fill}" stroke="${q.stroke}" stroke-width="2"${q.dash ? ` stroke-dasharray="8 6"` : ""}/>`).join("");
    // (each glyph written out: a page of <use>s takes the browser ten times as long to style, for the same picture)
    // the words a choice has just changed: over the boxes, under the letters, fading on its own (src/flash.ts)
    const flash = flashOf(r), marked = dl.words.filter((w) => flash.slots.has(w.slot)).map((w) =>
      `<rect class="flash" x="${(w.x0 - 3).toFixed(1)}" y="${(w.y0 + 4).toFixed(1)}" width="${(w.x1 - w.x0 + 6).toFixed(1)}" height="${(w.y1 - w.y0 - 8).toFixed(1)}" rx="6" fill="${look.changed}" style="animation-delay:-${Math.round(flash.since)}ms"/>`).join("");
    surface.innerHTML = toSVG(dl, r.shaper!, { extra: extra + marked, background: null, defs: false });
    // (the drawing is a picture to assistive technology: the words laid over it are what it reads, `putText`)
    surface.firstElementChild!.setAttribute("aria-hidden", "true");
  } else {
    // drawn by fitPages, at the size it is shown (a canvas scaled up would blur)
    surface.append(document.createElement("canvas"));
    surface.firstElementChild!.setAttribute("aria-hidden", "true");
    canvasJobs.set(surface, { dl, shaper: r.shaper!, rects, w: 0 });
  }
  // free text: the number of each printed page, in the margin beside the line it begins on
  if (r.begins && settings.text.pages) for (const b of r.begins) {
    const m = document.createElement("span"), on = dl.lines[b.line], next = dl.lines[b.line + 1] ?? dl.lines[b.line - 1];
    m.className = "pmark";
    m.lang = "ar";
    m.setAttribute("aria-hidden", "true");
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
/** F22: the drawing is a picture to assistive technology; the page's words are a text layer (a11y.ts) from the same view,
 *  so a changed option changes it too, laid unseen over the drawing, each word where it is drawn. Each reading shown has
 *  its own. */
/** A page's text layer (`layText`). Its words, placed one by one, would hold the page back (some 40 ms on a slow phone), so
 *  it goes on once the page is painted; at once where `now` (src/reader/keys.ts `wordsHeld`). */
function putText(x: Section, now: boolean) {
  if (now) layText(x);
  else requestAnimationFrame(() => setTimeout(() => { if (x.el.isConnected) keepWords(() => layText(x)); }));
}
function layText({ el, r }: Section) {
  const layer = document.createElement("div");
  layer.className = "text-layer";
  layer.setAttribute("role", "group");
  // (a touch screen reader is not told of keys it has not)
  layer.setAttribute("aria-label", matchMedia("(pointer: coarse)").matches ? t("The page’s words") : t("The page’s words. Arrow keys move between them; Enter opens a word’s card."));
  layer.dataset.rawi = r.rawi;
  layer.dataset.page = String(r.page);
  const words = document.createElement("div");
  words.lang = "ar"; words.dir = "rtl";
  // what is said after a word, each thing once: that a choice can change it, and how it is read otherwise than by Ḥafṣ
  const ids = new Map<string, string>(), noted = new Map<string, string>();
  const note = (text: string) => {
    let id = ids.get(text);
    if (!id) {
      const said = document.createElement("span");
      said.id = id = `word-note-${++notesSaid}`;
      said.hidden = true;
      said.textContent = text;
      layer.append(said);
      ids.set(text, id);
    }
    return id;
  };
  const hint = note(t("has choices")), choices = new Set(r.keys.flatMap((k) => k.slots));
  for (const [slot, names] of unlikeHafs(r.view, saidLabeller(catalogues.get(r.rawi)!))) {
    const differs = names.length ? t("differs: {0}", names.join(t(", "))) : t("differs from Ḥafṣ");
    // (one description, so that a comma stands between the two)
    noted.set(slot, note(choices.delete(slot) ? `${differs}${t(", ")}${t("has choices")}` : differs));
  }
  words.innerHTML = textLayerHtml(textLayer(counted(r.madd.view, settings), (n) => surahName(n)?.name ?? undefined), { choices, hint, noted });
  const boxes = layerBoxes(r.madd.view, r.dl!);
  const place = (to: HTMLElement, b: Box | undefined) => {
    if (b) Object.assign(to.style, { left: `${b.left.toFixed(2)}%`, top: `${b.top.toFixed(2)}%`, width: `${b.width.toFixed(2)}%`, height: `${b.height.toFixed(2)}%` });
  };
  for (const w of words.querySelectorAll<HTMLElement>("[data-word]")) place(w, boxes.word(w.dataset.word!));
  for (const e of words.querySelectorAll<HTMLElement>("[data-end]")) {
    const last = [...e.parentElement!.querySelectorAll<HTMLElement>("[data-word]")].pop();
    if (last) place(e, boxes.end(last.dataset.word!));
  }
  words.querySelectorAll("h3").forEach((h, i) => place(h, boxes.headings[i]));
  [...words.querySelectorAll("p")].filter((p) => !p.firstElementChild).forEach((p, i) => { p.className = "basm"; place(p, boxes.basmalahs[i]); });
  // (the drawing's own shape, so that the places are its own even where the surface is higher, as in free text)
  layer.style.aspectRatio = `${Math.ceil(r.dl!.width)} / ${Math.ceil(r.dl!.height)}`;
  layer.append(words);
  el.querySelector(".surface")!.append(layer);
}
/** Each description of a text layer has its own id. */
let notesSaid = 0;

/** The pages on screen. `come`: how a page turned to comes in; `ahead`: its elements, built before the turn. */
function paint(turning = false, come = "", ahead?: Section[]) {
  keepWords(() => paintNow(turning, come, ahead));
}
function paintNow(turning: boolean, come: string, ahead?: Section[]) {
  if (scrolling()) { for (const row of rows.values()) if (row.el.isConnected) dressRow(row); return; }
  if (scroller.pages().length) scroller.clear();   // (it was scrolled until now)
  // the same page drawn again (a toggle, a word chosen): it keeps its place in a page larger than the screen
  const keep = turning ? null : viewCentre();
  const held = wordsHeld();
  main.replaceChildren();
  const rs = shown();
  state.shownTwo = rs.length > 1;
  main.classList.toggle("two", state.shownTwo);
  const ayah = state.current[0] ? soughtIn(state.current[0]) : NONE;
  const built = ahead && !state.selected && !ayah.size && !state.tour && !state.flash ? ahead : rs.map((r) => buildSection(r, state.selected, ayah));
  drawn = [];
  for (const x of built) {
    x.el.className = turning && come ? `page ${come}` : "page";
    putText(x, held);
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
mountScroll();
mountPinch();
mountZoom();
mountKeys();
mountLegend();
mountNotes();
mountSets();
mountOffline();
mountPanel();
mountSettings();
// what each section asks of this file, handed over before anything of it is reached
initWords({ cap });
initShawahid({ openCard, renderPanel, renderTour });
initSheet({ cancelCompare, cardHolds, closeWhy, fillGoto, fillPicker, followArea, fromCard, onDevice, paint, scrolling, surfaces, syncBack, turner });
initSets({ atStop, choices, renderPanel, wajhName });
initOffline({ renderPanel, setBookmarks });
initLegend({ cardFrom, joinedView, jump, shown, signed, wordEl, wordOf });
initNotes({ changing, leftOut, partsOf, wordStops });
initPanel({ atStop, cardFrom, cardHolds, choices, draw, endStop, focusAt, jump, leftOut, lent, partsOf, setRawi, showLinkNote, wordOf });
initCard({ atStop, choices, draw, holds, JUST_STOPPED, onScreen, pageSigns, paint, readingOf, setBookmarks, settled, showWord, stopOf, surahName, surfaces, wordOf, wordStops });
initRawis({ announce, canRead, draw, enterTour, noteDrawn, paint, prepareAround, scrolling, setRawi, shown, showStep, step, turner });
initGoto({ jump, juzOf, openPlace, paint, quartersShown, spreads, surahAt, surahName, surahSaid });
initTour({ atStop, canRead, choices, draw, leftOut, showLinkNote, switchLang, syncBack, wordAt, wordOf });
initFreetext({ area, areaKey, compared, draw, drawIn, dressed, headRoom, keyFor, layOut, noteDrawn, outerMargin, paint, pitchHere, prepareAround, quarterColumn, read, scrolling, shown });
initZoom({ changeLayout, draw, noteDrawn, paint, prepareAround, saveState, scrolling, setText, shown, syncBack, turner });
initPinch({ dropGesture, lineAt, scrolling, setText, strip, turner, wordAt });
initScroll({ areaKey, buildSection, drawFailed, go, juzOf, juzSide, keyFor, layOut, leftOut, partsOf, placeholderHtml, prepareAround, putText, read, reduced: () => still(), saveState, scrolling, showBeside, shown, shownOf, showPosition, soughtIn, storePlace, surahAt, surahName, timed, wordStops });
initKeys({ neighbour, paint, scrolling, surfaces, turnBy, turner });
initSettings({ adopt, canRead, carried, draw, lent, needPrint, noteGone, pending, read, sayCouldNot, scrolling, setRawi, showPosition, showWays, spreads, storePlace, takeRawi, turner, wujuhOf });

// the page numbers are the layout's
pageIn.min = gPage.min = gRange.min = String(layout.first);
gPage.max = gRange.max = String(layout.last);
$("goto-range-min").textContent = num(layout.first);
showEdition();
if (opened.missing) sayEdition(layoutNotice(opened.missing, layout));
else if (settings.script === "indopak" && !ip) { dim(scriptButtons.find((b) => b.dataset.script === "indopak"), true); sayEdition(scriptNotice()); }
else if (settings.pauses === "indopak" && !state.pauses) { dim(pauseButtons.find((b) => b.dataset.pauses === "indopak"), true); sayEdition(pausesNotice()); }
if (startNote) sayEdition([$("editionnote-text").textContent, startNote].filter(Boolean).join(" "));

showRawi();
setMargin(state.margin);
showWays();
// (on, and the start did not wait for the tree: the names and the switch come when it is in)
if (settings.ways && !beside.tree) void besideReady().then((ok) => { if (ok && state.current[0]) { showRawi(); renderPanel(state.current[0]); } });
let again: { replay: boolean; rawi: string } | null = null;
try { again = JSON.parse(sessionStorage.getItem(TOUR_AGAIN) ?? "null"); sessionStorage.removeItem(TOUR_AGAIN); } catch { /* none */ }
if (firstRun || again) {
  enterTour(again?.replay ?? false);
  if (again && RAWI.has(again.rawi)) state.tour = startTour(again.rawi);
}
await needPrint();
if (state.tour) await showStep(true); else await draw();
