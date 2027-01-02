/** The first opening (src/tour.ts has its states, src/tour_view.ts what it shows), moved over the reader's own page. */
import type { PageView, Item } from "../layout.ts";
import type { Lang } from "../i18n.ts";
import { esc } from "../a11y.ts";
import { rowWujuh } from "../options.ts";
import { TOUR_RAWI, startTour, TOUR_FIRST, TOUR_WORD, TOUR_RULE, TOUR_KEYS, PICKED, proposed, move, choose, says, type Says, type TourKey, type Move } from "../tour.ts";
import { readerStep, wordStep, answerStep, choiceStep, saysText, twoStep, doneStep } from "../tour_view.ts";
import { seal } from "../letters.ts";
import { rawiSel, pageIn, marks, hlBox, tourEl, reader, $, live, rawiBtn, across, main } from "./dom.ts";
import type { Reading } from "./types.ts";
import { state } from "./state.ts";
import { settings, allPages, pageOfSlot, RAWI, catalogues } from "./book.ts";
import { needShawahid, keyOf } from "./shawahid.ts";
import { shut, column, fitMargin, setMargin, tabOf, lineEnds } from "./sheet.ts";
import * as mg from "../margin.ts";
import { wayShown, optRow, setExplicit, showChanged } from "./panel.ts";
import { endStop, closeCard, cardWords, cardItems } from "./card.ts";
import { showRawi, readerTable, tableKeys } from "./rawis.ts";

/** What this asks of the rest of the reader. */
export interface TourDeps {
  atStop: Record<string, Readonly<Record<string, string>>>;
  canRead: (rawi: string, page?: number) => Promise<boolean>;
  choices: Record<string, Record<string, string>>;
  draw: () => Promise<void>;
  leftOut: Map<string, [key: string, wajh: string][]>;
  showLinkNote: (html: string | null) => void;
  switchLang: (to: Lang) => Promise<void>;
  syncBack: () => void;
  wordAt: (x: number, y: number) => { slot: string; r: Reading; } | null;
  wordOf: (v: PageView, slot: string) => Extract<Item, { t: "word" }> | undefined;
}
let atStop: TourDeps["atStop"];
let canRead: TourDeps["canRead"];
let choices: TourDeps["choices"];
let draw: TourDeps["draw"];
let leftOut: TourDeps["leftOut"];
let showLinkNote: TourDeps["showLinkNote"];
let switchLang: TourDeps["switchLang"];
let syncBack: TourDeps["syncBack"];
let wordAt: TourDeps["wordAt"];
let wordOf: TourDeps["wordOf"];
// --- the first opening (src/tour.ts its states, src/tour_view.ts what it shows) -----------------------------------------

/** What step 3 says of the last press. */
let tourSays: Says = { kind: "start" };
/** What the front page kept of the letter pressed on it; nothing where the storage cannot be had. */
const picked = (): string | null => { try { return localStorage.getItem(PICKED); } catch { return null; } };
/** The first opening begins (`replay`: asked for again from the Settings tab): steps 2 to 4 are over the page with the default
 *  choices, turned by pages with its marks, whatever the reader has set; that is kept, to be put back. */
export function enterTour(replay: boolean) {
  endStop();
  if (state.margin.card) closeCard();
  shut();
  state.tourKept = { replay, rawi: rawiSel.value, page: +pageIn.value, choices: choices[TOUR_RAWI], atStop: atStop[TOUR_RAWI], cmp: state.cmpRawi, free: settings.free, flow: settings.flow, zoom: state.zoom, marks: marks.checked, highlight: hlBox.checked };
  state.tour = startTour(replay ? rawiSel.value : proposed(picked(), (id) => RAWI.has(id)));
  tourSays = { kind: "start" };
  choices[TOUR_RAWI] = {};
  atStop[TOUR_RAWI] = {};
  leftOut.delete(TOUR_RAWI);
  Object.assign(settings, { free: false, flow: "pages" });
  state.zoom = null; marks.checked = true; hlBox.checked = false; state.sought = null; state.why = null; showLinkNote(null);
}
/** The step's page drawn and the step beside it; `focus`: on its heading (a new step). */
export async function showStep(focus: boolean) {
  const now = state.tour;
  if (!now) return;
  const own = now.at === "reader" || now.at === "done";
  const rawi = own ? now.rawi : TOUR_RAWI;
  state.cmpRawi = now.at === "two" ? TOUR_FIRST : null;
  state.showCmp = now.other;
  rawiSel.value = rawi;
  const page = own ? allPages[0] : await pageOfSlot(rawi, TOUR_WORD);
  if (state.tour !== now) return;
  pageIn.value = String(page);
  showRawi();
  renderTour();
  state.goTo = { page, quiet: true };
  await draw();
  if (state.tour !== now) return;
  renderTour();
  // (under the page `fitMargin` has done this; beside it, a page larger than the area is scrolled to the step's word)
  if (column() && state.held) {
    const { ends, line } = lineEnds(), by = mg.bring(ends, main.offsetHeight, line);
    if (by) main.scrollBy({ top: by, behavior: "instant" });
  }
  if (focus) tourEl.querySelector<HTMLElement>("h2")?.focus({ preventScroll: true });
  syncBack();
}
/** The step in the margin, from the page on screen. */
export function renderTour() {
  if (!state.tour) return;
  const at = state.tour.at, r = state.current[0]?.rawi === TOUR_RAWI ? state.current[0] : null;
  const who = (id: string) => RAWI.get(id)?.label ?? id;
  document.body.dataset.tour = at;
  // (the page answers in step 2 only)
  reader.inert = at !== "word";
  $("skip").hidden = reader.inert;
  $("rest").inert = true;   // (the foot line lies under the step)
  let html: string, hand: string | undefined;
  if (at === "reader") html = readerStep(readerTable("read", state.tour.rawi, state.tour.rawi), esc(who(state.tour.rawi)), esc(who(TOUR_FIRST)));
  else if (at === "word") { html = wordStep(esc(who(TOUR_RAWI)), state.theme === "mono"); hand = TOUR_WORD; }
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
    html = choiceStep(saysText(tourSays, name, who(TOUR_RAWI), ask), rows, state.tour);
    hand = r?.keys.find((x) => x.cat.key === TOUR_KEYS[0])?.slots[0];
  } else if (at === "two") {
    html = twoStep([who(TOUR_RAWI), who(TOUR_FIRST)], [seal(TOUR_RAWI, !state.tour.other), seal(TOUR_FIRST, state.tour.other)], r?.differs?.size ?? null, state.tour.other);
  } else html = doneStep(column());
  const same = tourEl.dataset.at === at, scrolled = same ? tourEl.querySelector(".tbody")?.scrollTop ?? 0 : 0;
  tourEl.dataset.at = at;
  tourEl.innerHTML = html;
  const body = tourEl.querySelector(".tbody");
  if (body) body.scrollTop = scrolled;
  // the word the step is about stays in the part of the page shown
  state.held = hand && state.current[0] ? { page: state.current[0].page, slot: hand } : null;
  fitMargin();
}
export function tourMove(by: Move) {
  if (!state.tour) return;
  const to = move(state.tour, by);
  if (to === state.tour) return;
  state.tour = to;
  void showStep(true);
}
/** A way pressed in step 3: the page set by it, and the step says what followed. */
async function pressTour(b: HTMLElement) {
  const r = state.current[0], key = b.dataset.key as TourKey, i = +b.dataset.w!, cat = catalogues.get(TOUR_RAWI)!;
  if (!state.tour || !r || b.getAttribute("aria-checked") === "true") return;
  const k = keyOf(TOUR_RAWI, key)!, pk = r.keys.find((x) => x.cat.key === key) ?? null;
  const before = choices[TOUR_RAWI] ?? {};
  const after = choose(cat, before, key, rowWujuh(k, pk?.here ?? null)[i], pk ? pk.here[0] : k.wujuh[0].wajh);
  tourSays = says(cat, before, after, key);
  state.tour = { ...state.tour, pressed: true };
  await setExplicit(TOUR_RAWI, after);
  if (!state.tour) return;
  renderTour();
  showChanged(r.view);
  live.textContent = [...tourEl.querySelectorAll("h2, .says")].map((x) => x.textContent).join(" ");
  tourEl.querySelector<HTMLElement>(`[data-key="${key}"][data-w="${i}"]`)?.focus({ preventScroll: true });
}
/** The first opening is over, or left: what it set for its steps is put back. */
export function leaveTour() {
  const was = state.tourKept;
  if (!state.tour || !was) return;
  state.tour = state.tourKept = null;
  for (const [all, mine] of [[choices, was.choices], [atStop, was.atStop]] as const)
    if (mine) (all as Record<string, typeof mine>)[TOUR_RAWI] = mine; else delete all[TOUR_RAWI];
  Object.assign(settings, { free: was.free, flow: was.flow });
  state.zoom = was.zoom; marks.checked = was.marks; hlBox.checked = was.highlight; state.cmpRawi = was.cmp; state.showCmp = false; state.held = null;
  delete document.body.dataset.tour;
  delete tourEl.dataset.at;
  tourEl.innerHTML = "";
  showRawi();
  setMargin(state.margin);
}
/** Its end: the reader chosen in step 1, on al-Fātiḥah; asked for again, on the page he was on. */
async function finishTour() {
  const chosen = state.tour?.rawi, was = state.tourKept;
  if (!chosen || !was) return;
  leaveTour();
  try { localStorage.removeItem(PICKED); } catch { /* private mode */ }
  rawiSel.value = was.rawi;
  const then = state.stateHash, page = was.replay ? was.page : allPages[0], ok = await canRead(chosen, page);
  if (state.stateHash !== then) return;   // (a link was followed meanwhile)
  if (ok) {
    rawiSel.value = chosen;
    if (state.cmpRawi === chosen) state.cmpRawi = null;
  }
  pageIn.value = String(page);
  state.goTo = { page: +pageIn.value };
  showRawi();
  await draw();
  (column() ? tabOf(state.margin.tab) : rawiBtn).focus({ preventScroll: true });
}

/** Takes what the section asks for. */
export function initTour(deps: TourDeps) {
  ({ atStop, canRead, choices, draw, leftOut, showLinkNote, switchLang, syncBack, wordAt, wordOf } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountTour() {
  tourEl.addEventListener("click", (e) => {
    const b = (e.target as Element).closest<HTMLElement>("button");
    if (!b || !state.tour || b.getAttribute("aria-disabled") === "true" && b.dataset.key === undefined) return;
    const again = (of: string) => void showStep(false).then(() => tourEl.querySelector<HTMLElement>(of)?.focus({ preventScroll: true }));
    if (b.dataset.lang !== undefined) { void switchLang(b.dataset.lang as Lang); return; }
    if (b.dataset.rawi !== undefined) { state.tour = { ...state.tour, rawi: b.dataset.rawi }; again(`[data-rawi="${state.tour.rawi}"]`); return; }
    if (b.dataset.key !== undefined) { void pressTour(b); return; }
    const to = b.dataset.tour;
    if (to === "mine" || to === "other") { state.tour = { ...state.tour, other: to === "other" }; again(`[data-tour="${to}"]`); }
    // (Skip goes straight to the reader's own page)
    else if (to === "finish" || to === "skip") void finishTour();
    else if (to === "next" || to === "word") tourMove(to);
  });
  tourEl.addEventListener("keydown", (e) => {
    const at = e.target as HTMLElement;
    if (at.closest(".rw")) { tableKeys(tourEl, e); return; }
    // a radio group: the arrows move and choose (the languages' row moves only, src/roving.ts)
    const group = at.closest("[role=radiogroup]:not(.pick)");
    const key = across(e.key), d = key === "ArrowDown" || key === "ArrowRight" ? 1 : key === "ArrowUp" || key === "ArrowLeft" ? -1 : 0;
    if (!group || !d) return;
    e.preventDefault();
    const all = [...group.querySelectorAll<HTMLButtonElement>("button")], to = all[(all.indexOf(at as HTMLButtonElement) + d + all.length) % all.length];
    to.focus();
    to.click();
  });
  // step 2: the ringed word answers a tap
  main.addEventListener("click", (e) => { if (state.tour?.at === "word" && wordAt(e.clientX, e.clientY)?.slot === TOUR_WORD) tourMove("word"); });
}
