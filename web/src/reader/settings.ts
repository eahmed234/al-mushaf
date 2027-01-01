/** Settings: the layout, the script, the pause signs, divisions, sajdahs, stops, free text, the experimental readings and
 *  the interface's language. */
import { usesPrint, type PauseTable } from "../pausesigns.ts";
import type { SajdahCount } from "../sajdahs.ts";
import { wordSlots, onLayout, carryHash, type Script, type PauseSet, type Flow, type DivisionSet } from "../edition.ts";
import { layoutNotice, scriptNotice, pausesNotice, printSignsNotice } from "../notices.ts";
import { LINE_PITCH } from "../justify.ts";
import { LoadError } from "../load.ts";
import type { lentChoices } from "../sets.ts";
import { SIZE, WIDTH, pageEm, DEFAULT_FREE, SPACING, clampSize, type FreeText } from "../free.ts";
import { t, isArabic, keepLang, type Lang } from "../i18n.ts";
import { requestedRawi } from "../link.ts";
import { stopSet, type StopChoice } from "../stopset.ts";
import { rawiOf } from "../ruwat.ts";
import { decodeHash } from "../options.ts";
import type { makeTurner } from "../turner.ts";
import type { Recent } from "../prepared.ts";
import { $, phone, noteLive, editionNote, pageIn, main, rawiSel } from "./dom.ts";
import type { Spread, Reading, Goal } from "./types.ts";
import { state } from "./state.ts";
import { settings, visit, layouts, layout, site, keepSettings, loadLayout, pageThere, madina, loadIndopak, loadPauses, loadPrint, beside, isBeside } from "./book.ts";
import { inMargin, shut } from "./sheet.ts";
import { renderPanel } from "./panel.ts";
import { endStop, closeCard } from "./card.ts";
import { showRawi } from "./rawis.ts";
import { followGoto } from "./goto.ts";
import { frameNow } from "./freetext.ts";
import { area } from "./zoom.ts";
import { anchorHere } from "./scroll.ts";

/** What this asks of the rest of the reader. */
export interface SettingsDeps {
  adopt: () => void;
  canRead: (rawi: string, page?: number) => Promise<boolean>;
  carried: { opened(slot: string | null): void; at(first: string | undefined): string | undefined; };
  draw: () => Promise<void>;
  lent: ReturnType<typeof lentChoices>;
  needPrint: () => Promise<void> | null;
  noteGone: (e: Event) => void;
  pending: Map<string, Promise<Spread | null>>;
  read: (rawi: string, page: number) => Promise<Reading>;
  sayCouldNot: (text: string | null) => void;
  scrolling: () => boolean;
  setRawi: (id: string) => Promise<void>;
  showPosition: (page: number) => void;
  showWays: () => void;
  spreads: Recent<Spread>;
  storePlace: (page: number) => void;
  takeRawi: (id: string) => Promise<boolean>;
  turner: ReturnType<typeof makeTurner>;
  wujuhOf: (rawi: string) => (key: string) => string[] | undefined;
}
let adopt: SettingsDeps["adopt"];
let canRead: SettingsDeps["canRead"];
let carried: SettingsDeps["carried"];
let draw: SettingsDeps["draw"];
let lent: SettingsDeps["lent"];
let needPrint: SettingsDeps["needPrint"];
let noteGone: SettingsDeps["noteGone"];
let pending: SettingsDeps["pending"];
let read: SettingsDeps["read"];
let sayCouldNot: SettingsDeps["sayCouldNot"];
let scrolling: SettingsDeps["scrolling"];
let setRawi: SettingsDeps["setRawi"];
let showPosition: SettingsDeps["showPosition"];
let showWays: SettingsDeps["showWays"];
let spreads: SettingsDeps["spreads"];
let storePlace: SettingsDeps["storePlace"];
let takeRawi: SettingsDeps["takeRawi"];
let turner: SettingsDeps["turner"];
let wujuhOf: SettingsDeps["wujuhOf"];
/** The script last asked for: a font still on its way for another one is not put in. */
let wanted: Script;
/** The pause signs last asked for, as `wanted` for the script. */
let wantedPauses: PauseSet;

// --- the layout, the script and the pause signs (Settings; src/edition.ts) ------------------------------------------------

const layoutButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-layout]")];
const flowButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-flow]")];
export const scriptButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-script]")];
export const pauseButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-pauses]")];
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
function showText() {
  $("free-box").hidden = !settings.free;
  if (!settings.free) return;
  const { size, column } = frameNow(), tx = settings.text, W = area(state.cmpRawi && !phone() ? 2 : 1).W;
  const width = tx.width ?? Math.round(Math.max(WIDTH.min, column / W * 100) / WIDTH.step) * WIDTH.step;
  const say = (el: HTMLInputElement, value: number, said: string) => { el.value = String(value); el.setAttribute("aria-valuetext", said); $(`${el.id}-said`).textContent = said; };
  say(freeSize, Math.round(Math.log(size / SIZE.min) / Math.log(SIZE.max / SIZE.min) * SIZE_STEPS), t("{0}%", Math.round(size / pageEm(column) * 100)));
  say(freeSpacing, tx.spacing, t("{0}%", Math.round(tx.spacing / LINE_PITCH * 100)));
  say(freeWidth, width, tx.width === null ? t("As wide as is easy to read") : t("{0}%", width));
  freePages.checked = tx.pages;
  freeAyat.checked = tx.ayat;
  $<HTMLButtonElement>("free-reset").disabled = JSON.stringify(tx) === JSON.stringify(DEFAULT_FREE);
}
/** A choice that could not be had this visit: dimmed, and pressing it tries again. */
export const dim = (b: HTMLButtonElement | undefined, on: boolean) => { if (on) b?.setAttribute("aria-disabled", "true"); else b?.removeAttribute("aria-disabled"); };
export function showEdition() {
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
  for (const b of scriptButtons) b.setAttribute("aria-pressed", String(b.dataset.script === state.script));
  for (const b of pauseButtons) b.setAttribute("aria-pressed", String(b.dataset.pauses === (state.pauses ? "indopak" : "madinah")));
  for (const b of divisionButtons) b.setAttribute("aria-pressed", String(b.dataset.divisions === settings.divisions));
  $("divisions-row").hidden = !site.juzQuarters;
  for (const b of sajdahButtons) b.setAttribute("aria-pressed", String(b.dataset.sajdahs === settings.sajdahs));
  $("sajdahs-sub").textContent = SAJDAHS_SAID[settings.sajdahs]();
  for (const b of stopButtons) b.setAttribute("aria-pressed", String(b.dataset.stops === settings.stops));
  $("stops-sub").textContent = STOPS_SAID[settings.stops]();
  $("stops-light-row").hidden = settings.stops !== "signs";
  $("stops-light-text").innerHTML = LIGHT_SAID[state.pauses ? "indopak" : "madinah"]();
  lightBox.checked = settings.light;
  stopMarksBox.checked = settings.stopMarks;
}
/** The one line about a choice that could not be had: under the three rows while the Settings tab is open, else at the top
 *  of the page; null clears it. */
export function sayEdition(text: string | null) {
  const msg = $("edition-msg");
  if ((text ?? "") !== msg.textContent) noteLive.textContent = text ?? "";
  msg.textContent = text ?? "";
  msg.hidden = text === null;
  $("editionnote-text").textContent = text ?? "";
  editionNote.hidden = text === null || inMargin() === "settings";
}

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
  if (state.shownMode.startsWith("scroll")) { const a = anchorHere(); return a ? { page: a.page, slot: a.slot, share: a.down / main.clientHeight, quiet: true } : { page, quiet: true }; }
  return { page, slot: state.shownMode.endsWith("free") ? state.spot?.slot ?? undefined : undefined, quiet: true };
}
/** The same words turned or scrolled, in the print's lines or in free ones. */
function setReading(to: { flow?: Flow; free?: boolean }) {
  const here = hereNow();
  if ((to.flow ?? settings.flow) === settings.flow && (to.free ?? settings.free) === settings.free) return;
  turner.cancel();
  visit.set(to);
  keepSettings();
  state.goTo = here;
  pageIn.value = String(here.page);
  showEdition();
  const wait = needPrint();
  if (wait) void wait.then(drawAnew); else void draw();
}
/** Free text set another way; the words in view stay there. */
export function setText(to: Partial<FreeText>) {
  turner.cancel();
  Object.assign(settings.text, to);
  keepSettings();
  showEdition();
  if (settings.free) void draw();
}
/** Another layout: the document is loaded again on it, at the word the page shown begins with, in its print's script and with its
 *  pause signs (src/edition.ts `onLayout`). The free one is of the pages that are here, and changes neither. */
export async function changeLayout(id: string) {
  if (id === "free") { setReading({ free: true }); return; }
  if (id === layout.id) { setReading({ free: false }); return; }
  const to = layouts.find((l) => l.id === id);
  if (!to || state.leaving) return;
  const button = layoutButtons.find((b) => b.dataset.layout === id);
  dim(button, false);
  sayEdition(null);
  const rawi = rawiSel.value, page = +pageIn.value;
  let word: string | null = null;
  try {
    const there = await loadLayout(to);
    const shownNow = state.current[0]?.rawi === rawi && state.current[0].page === page ? state.current[0] : await read(rawi, page).catch(() => null);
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
  state.leaving = true;
  // (with its print's script and pause signs, which the load that follows draws)
  visit.set(onLayout(id));
  keepSettings();
  await leaveSheet();
  const q = new URLSearchParams(location.search);
  q.delete("page");
  history.replaceState(null, "", `${location.pathname}${q.size ? `?${q}` : ""}${carryHash(state.stateHash, word, id)}`);
  location.reload();
}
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
      if (wanted === id) { wanted = state.script; dim(button, true); sayEdition(scriptNotice()); }
      return;
    }
  }
  if (wanted !== id) return;
  if (id !== settings.script) visit.set({ script: id });
  keepSettings();
  if (id === state.script) return;
  turner.cancel();
  state.script = id;
  state.shaper = next;
  await drawAnew();
}
/** The page again in the script and with the signs now chosen: the pages drawn ahead are of the ones before. */
async function drawAnew() {
  for (const k of spreads.keys()) spreads.delete(k);
  pending.clear();
  state.drawnAs = "";
  showEdition();
  await draw();
}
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
      if (wantedPauses === id) { wantedPauses = state.pauses ? "indopak" : "madinah"; dim(button, true); sayEdition(pausesNotice()); }
      return;
    }
  }
  // (the print's signs are in before its pages are drawn with the app's own set)
  else if (!state.print && usesPrint(layout.id, false, settings.free)) await loadPrint().then((got) => { state.print = got; }, (e) => { console.error(e); sayEdition(printSignsNotice()); });
  if (wantedPauses !== id) return;
  if (id !== settings.pauses) visit.set({ pauses: id });
  keepSettings();
  if (next === state.pauses) return;
  turner.cancel();
  state.pauses = next;
  await drawAnew();
}
/** The other divisions of the juzʾ: the running head, the margin and Go to are of them (the page is drawn anew). */
async function setDivisions(id: DivisionSet) {
  if (id === settings.divisions) return;
  visit.set({ divisions: id });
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
  const asked = state.linked && requestedRawi(state.linked, ""), id = rawiSel.value;
  if (asked && isBeside(asked) && rawiOf(asked) === id) {
    if (!await canRead(asked)) return;
    if (/(?:^#|&)c=/.test(state.linked!)) lent.lend(asked, decodeHash(state.linked!, wujuhOf(asked)).choice);
    await setRawi(asked);
    return;
  }
  showRawi();
  if (state.current[0]) renderPanel(state.current[0]);
}
/** Off: where a reading beside the twenty is shown, the rāwī's own on the same page; nothing the reader chose is lost. */
async function turnOff() {
  const id = rawiSel.value;
  settings.ways = false;
  keepSettings();
  if (state.cmpRawi && (rawiOf(state.cmpRawi) !== state.cmpRawi || state.cmpRawi === rawiOf(id))) { state.cmpRawi = null; state.showCmp = false; }
  if (rawiOf(id) !== id) {
    state.parked = id;
    if (state.margin.card) closeCard();
    if (!await takeRawi(rawiOf(id))) { settings.ways = true; keepSettings(); showWays(); return; }
  }
  for (const o of [...rawiSel.options]) if (rawiOf(o.value) !== o.value) o.remove();
  showWays();
  showRawi();
  await draw();
}

// --- the interface's language (Settings, and the introduction's first step; src/i18n.ts) ---------------------------------

/** The introduction as it was when its first step changed the language: it opens again in the other. */
export const TOUR_AGAIN = "al-mushaf:tour:v1";
/** The other language: kept, and the document loaded again in it. The place, the choices and the settings are all kept
 *  already, and the hash holds through the reload. */
export async function switchLang(to: Lang) {
  if ((to === "ar") === isArabic()) return;
  keepLang(to);
  if (state.tour) {
    try { sessionStorage.setItem(TOUR_AGAIN, JSON.stringify({ replay: state.tourKept!.replay, rawi: state.tour.rawi })); } catch { /* private mode: a first opening is one still */ }
    state.leaving = true;
    location.reload();
    return;
  }
  storePlace(+pageIn.value);
  state.leaving = true;
  await leaveSheet();
  history.replaceState(null, "", `${location.pathname}${location.search}${state.stateHash}`);
  location.reload();
}

/** Takes what the section asks for. */
export function initSettings(deps: SettingsDeps) {
  ({ adopt, canRead, carried, draw, lent, needPrint, noteGone, pending, read, sayCouldNot, scrolling, setRawi, showPosition, showWays, spreads, storePlace, takeRawi, turner, wujuhOf } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountSettings() {
  freeSize.min = "0"; freeSize.max = String(SIZE_STEPS);
  Object.assign(freeSpacing, { min: String(SPACING.min), max: String(SPACING.max), step: String(SPACING.step) });
  Object.assign(freeWidth, { min: String(WIDTH.min), max: String(WIDTH.max), step: String(WIDTH.step) });
  freeSize.addEventListener("input", () => setText({ size: clampSize(SIZE.min * (SIZE.max / SIZE.min) ** (+freeSize.value / SIZE_STEPS)) }));
  freeSpacing.addEventListener("input", () => setText({ spacing: +freeSpacing.value }));
  freeWidth.addEventListener("input", () => setText({ width: +freeWidth.value }));
  freePages.addEventListener("change", () => setText({ pages: freePages.checked }));
  freeAyat.addEventListener("change", () => setText({ ayat: freeAyat.checked }));
  $("free-reset").addEventListener("click", () => setText({ ...DEFAULT_FREE }));
  $("editionnote-x").addEventListener("click", (e) => { noteGone(e); sayEdition(null); });

  wanted = state.script;

  wantedPauses = state.pauses ? "indopak" : "madinah";
  for (const b of stopButtons) b.addEventListener("click", () => void setStops({ stops: b.dataset.stops as StopChoice }));
  stopMarksBox.addEventListener("change", () => { settings.stopMarks = stopMarksBox.checked; keepSettings(); void drawAnew(); });
  lightBox.addEventListener("change", () => void setStops({ light: lightBox.checked }));
  for (const b of layoutButtons) b.addEventListener("click", () => { void changeLayout(b.dataset.layout!); });
  for (const b of flowButtons) b.addEventListener("click", () => setReading({ flow: b.dataset.flow as Flow }));
  for (const b of scriptButtons) b.addEventListener("click", () => void setScript(b.dataset.script as Script));
  for (const b of sajdahButtons) b.addEventListener("click", () => void setSajdahs(b.dataset.sajdahs as SajdahCount));
  for (const b of pauseButtons) b.addEventListener("click", () => void setPauses(b.dataset.pauses as PauseSet));
  for (const b of divisionButtons) b.addEventListener("click", () => void setDivisions(b.dataset.divisions as DivisionSet));
  $<HTMLInputElement>("ways").addEventListener("change", () => {
    const box = $<HTMLInputElement>("ways");
    box.blur();
    void (box.checked ? turnOn() : turnOff());
  });
  for (const b of document.querySelectorAll<HTMLButtonElement>("#pane-settings [data-lang]")) {
    b.setAttribute("aria-pressed", String((b.dataset.lang === "ar") === isArabic()));
    b.addEventListener("click", () => void switchLang(b.dataset.lang as Lang));
  }
}
