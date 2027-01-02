/** The margin: the column beside the page, or the sheet over its foot, with its tabs (docs/render.md). */
import type { makeDevice } from "../device.ts";
import type { makeTurner } from "../turner.ts";
import { dragToClose } from "../sheetdrag.ts";
import * as mg from "../margin.ts";
import { $, panel, gotoEl, reader, marginEl, card, rawiBtn, optBtn, gotoBtn, phone, notices, drawer, main, tourEl, across } from "./dom.ts";
import type { Section, Reading } from "./types.ts";
import { state } from "./state.ts";

/** What this asks of the rest of the reader. */
export interface SheetDeps {
  cancelCompare: () => void;
  cardHolds: () => { keys: boolean; } | null;
  closeWhy: () => void;
  fillGoto: () => void;
  fillPicker: (mode: "read" | "compare") => void;
  followArea: () => void;
  fromCard: ({ keys }: { keys: boolean; }) => void;
  onDevice: ReturnType<typeof makeDevice>;
  paint: (turning?: boolean, come?: string, ahead?: Section[] | undefined) => void;
  scrolling: () => boolean;
  surfaces: () => { el: HTMLElement; r: Reading; }[];
  syncBack: () => void;
  turner: ReturnType<typeof makeTurner>;
}
let cancelCompare: SheetDeps["cancelCompare"];
let cardHolds: SheetDeps["cardHolds"];
let closeWhy: SheetDeps["closeWhy"];
let fillGoto: SheetDeps["fillGoto"];
let fillPicker: SheetDeps["fillPicker"];
let followArea: SheetDeps["followArea"];
let fromCard: SheetDeps["fromCard"];
let onDevice: SheetDeps["onDevice"];
let paint: SheetDeps["paint"];
let scrolling: SheetDeps["scrolling"];
let surfaces: SheetDeps["surfaces"];
let syncBack: SheetDeps["syncBack"];
let turner: SheetDeps["turner"];

// --- the margin (src/margin.ts): every control, under the page or beside it -------------------------------------------

export const column = () => matchMedia(mg.COLUMN).matches;
/** A screen too low to share between the page and an open tab. */
export const short = () => matchMedia(mg.SHORT).matches;
/** The longest a way's name may be to stand beside the others in a segmented choice. */
export const SEGMENT_CHARS = 18;
/** What is in the margin now: a tab's pane, the word's card, or nothing but the foot line. */
export const inMargin = () => mg.showing(state.margin, column());
const PANES: Record<mg.Tab, HTMLElement> = { reader: $("pane-reader"), choices: panel, goto: gotoEl, settings: $("pane-settings") };
export const tabOf = (tab: mg.Tab) => $<HTMLButtonElement>(`mtab-${tab}`);
/** What was last shown, so that a pane is filled as it comes up. */
let shownInMargin: mg.Tab | "card" | null = null;
/** What opened the margin over the page, to give the focus back to. */
let opener: HTMLElement | null = null;

/** The margin put as asked: its pane shown and filled, the page cut to what it leaves, Back's entry made or dropped. */
export function setMargin(to: mg.Margin) {
  const was = shownInMargin, wasWhole = reader.inert;
  state.margin = to;
  const now = inMargin();
  shownInMargin = now;
  if (now === null) delete marginEl.dataset.show; else marginEl.dataset.show = now;
  document.body.toggleAttribute("data-margin", mg.holdsBack(state.margin, column()));
  for (const tab of mg.TABS) {
    PANES[tab].hidden = now !== tab;
    tabOf(tab).setAttribute("aria-selected", String(state.margin.tab === tab));
    tabOf(tab).tabIndex = state.margin.tab === tab ? 0 : -1;
  }
  $("mtabs").hidden = now === "card";
  card.hidden = now !== "card";
  if (now !== "card" || column()) behindCard(false);
  ownPageButtons();
  placeNotices(now);
  // (mobile/scripts read the class)
  panel.classList.toggle("open", now === "choices");
  // the page is out of sight under a pane of the whole height, the page bar and the foot line under any sheet: nor are
  // they to the Tab key or a screen reader
  reader.inert = mg.whole(state.margin, column(), short());
  $("mhead").inert = $("rest").inert = !column() && now !== null;
  $("skip").hidden = reader.inert;
  rawiBtn.setAttribute("aria-expanded", String(now === "reader"));
  for (const b of [optBtn, $("cmp-count")]) b.setAttribute("aria-expanded", String(now === "choices"));
  for (const b of [gotoBtn, $("cmp-menu")]) b.setAttribute("aria-expanded", String(now === "goto"));
  if (now !== was) {
    if (now !== "choices") state.held = null;
    if (was === "choices") closeWhy();
    if (now === "reader") fillPicker("read");
    if (now === "goto") fillGoto();
    if (now === "settings") onDevice.opened();
    // the card left for a pane: its word is let go
    if (was === "card" && state.selected) { state.selected = null; paint(); }
    if (wasWhole) followArea();   // (the screen may have been turned meanwhile)
  }
  syncBack();
  fitMargin();
}
/** What lies behind the card under the page, hidden from a screen reader until the card is shut. Not `aria-modal`, which
 *  would silence the announcements too. */
export function behindCard(hidden: boolean) {
  for (const el of [reader, $("mhead"), $("rest"), $("skip")]) {
    if (hidden) el.setAttribute("aria-hidden", "true"); else el.removeAttribute("aria-hidden");
  }
}
/** Under the page the page buttons are drawn for a screen reader alone, and follow the text in the document: to it they are
 *  the header's, before the page, so that they are not met only after every word. Nothing moves on the screen. */
function ownPageButtons() {
  const head = $("page-h").parentElement!;
  if (column()) head.removeAttribute("aria-owns"); else head.setAttribute("aria-owns", "mhead");
}
/** The page's own notes put where they are read (src/margin.ts `notesIn`). With another pane or the card up on a phone they wait
 *  (index.html). */
function placeNotices(now: mg.Tab | "card" | null) {
  const pane = mg.notesIn(now, phone()), at = pane ? PANES[pane] : reader;
  if (notices.parentElement !== at) at.prepend(notices);
}
/** The margin shut (a column only puts its card away); the focus goes back to what opened it. */
export function shut() {
  const inCard = cardHolds(), had = drawer.contains(document.activeElement);
  setMargin(mg.close(state.margin));
  if (inCard) fromCard(inCard);
  else if (had && inMargin() === null && opener?.isConnected && opener.offsetParent !== null) opener.focus({ preventScroll: true });
}

/** The lines' bottoms on the pages as drawn, px from the reading area's top, which the word in hand is on (the selected
 *  one, else the one a choice brought into view), and which the words `of` are on. */
export function lineEnds(of?: ReadonlySet<string>): { ends: number[]; line: number | null; lines: { line: number; slot: string }[] } {
  const hand = state.selected ?? (state.held && state.held.page === state.current[0]?.page ? state.held.slot : null);
  const on = surfaces(), own = hand ? on.find((x) => x.r.dl!.words.some((w) => w.slot === hand)) : undefined;
  const lines: { line: number; slot: string }[] = [];
  const at = own ?? on[0], ends: number[] = [];
  let line: number | null = null;
  const top = main.getBoundingClientRect().top;
  for (const x of scrolling() ? on : at ? [at] : []) {
    const dl = x.r.dl!, w0 = dl.words[0];
    if (!w0) continue;
    // a line's box under its baseline (src/layout/types.ts `WordBox`), the same for every line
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
export function fitMargin() {
  drawer.style.height = drawer.style.maxHeight = tourEl.style.height = tourEl.style.maxHeight = "";
  turner.lift(0);
  state.shownPart = { top: 0, height: main.offsetHeight };
  // what lies over the page: the drawer, or in the first opening its step (the first and last take the whole height)
  const over = state.tour ? tourEl : drawer;
  if (column() || (state.tour ? state.tour.at === "reader" || state.tour.at === "done" : inMargin() === null || mg.whole(state.margin, column(), short()))) {
    // the margin shut: the page is put back where it was
    if (!state.tour && inMargin() === null) {
      const back = mg.unbring(state.brought, main.scrollTop);
      if (back !== null) main.scrollTo({ top: back, behavior: "instant" });
      state.brought = null;
    }
    return;
  }
  const total = main.offsetHeight, rest = $("rest").offsetHeight, need = Math.max(rest, over.offsetHeight);
  let { ends, line } = lineEnds();
  // the word's line is brought into the area first, at once: the cut shows nothing that is outside it
  const by = mg.bring(ends, total, line), at = main.scrollTop;
  if (by) {
    main.scrollBy({ top: by, behavior: "instant" });
    ({ ends, line } = lineEnds());
    // (moved again while it is open: still put back to where it was at first)
    state.brought = { from: mg.unbring(state.brought, at) ?? at, to: main.scrollTop };
  }
  const view = state.shownPart = mg.cut(ends, total, mg.room(total, rest, need, ends, line), line);
  if (view.height >= total) return;
  over.style.maxHeight = "none";
  over.style.height = `${total + rest - view.height}px`;
  turner.lift(view.top);
}
/** A button of the foot line: its pane, with the focus in it. */
export function openFrom(from: HTMLElement, tab: mg.Tab) {
  opener = from;
  setMargin(mg.openTab(state.margin, tab, column()));
}

/** "Key", met in a card or at the foot of the choices: the Settings tab with what is marked unfolded, at its top. */
export function openKey() {
  // under the page, shutting it gives the focus to the button at the foot that opens it
  openFrom([$("options-open"), $("cmp-menu")].find((b) => b.offsetParent !== null) ?? $("options-open"), "settings");
  const key = $<HTMLDetailsElement>("key"), pane = PANES.settings;
  key.open = true;
  pane.scrollTop += key.getBoundingClientRect().top - pane.getBoundingClientRect().top;
  key.querySelector("summary")!.focus({ preventScroll: true });
}

/** Takes what the section asks for. */
export function initSheet(deps: SheetDeps) {
  ({ cancelCompare, cardHolds, closeWhy, fillGoto, fillPicker, followArea, fromCard, onDevice, paint, scrolling, surfaces, syncBack, turner } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountSheet() {
  state.shownPart = { top: 0, height: 0 };
  state.margin = mg.AT_REST;
  ownPageButtons();
  drawer.addEventListener("toggle", () => fitMargin(), true);   // (a verse unfolded)

  for (const tab of mg.TABS) tabOf(tab).addEventListener("click", () => {
    if (tab === "reader" && inMargin() === "reader" && state.pickMode === "compare") { cancelCompare(); return; }
    const to = mg.pressTab(state.margin, tab, column());
    // (pressed again it shuts the margin: the focus goes back to what opened it, not away with the tab)
    if (mg.showing(to, column()) === null) shut(); else setMargin(to);
  });
  // the tabs: ← → move between them (and never turn the page)
  $("mtabs").addEventListener("keydown", (e) => {
    const to = mg.tabAfter(state.margin.tab, across(e.key));
    if (!to) return;
    e.preventDefault();
    setMargin(mg.openTab(state.margin, to, column()));
    tabOf(to).focus();
  });
  // (comparing, the choices' tab is the differences': the count opens it)
  for (const b of [optBtn, $("cmp-count")]) b.addEventListener("click", () => { openFrom(b, "choices"); tabOf("choices").focus({ preventScroll: true }); });
  // the margin dragged down by its tabs or the card's head, as a sheet is (src/sheetdrag.ts)
  dragToClose(drawer, { active: () => !column(), handle: (e) => !!(e.target as Element).closest("#mtabs, #card .ch"), dir: () => 1, close: () => shut() });
}
