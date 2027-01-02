/** The page by the keys and a screen reader (the hidden words over the drawing), and by gestures. */
import { hitTest } from "../layout.ts";
import type { Place } from "../free.ts";
import { aloneClicks, wordMove } from "../a11y.ts";
import { pageAt, speed, type Turn } from "../turn.ts";
import type { makeTurner } from "../turner.ts";
import * as mg from "../margin.ts";
import { TOUR_RAWI, TOUR_WORD } from "../tour.ts";
import { rawiSel, main, pageIn, card, DEV, $, phone, seen } from "./dom.ts";
import type { Section, Reading } from "./types.ts";
import { state } from "./state.ts";
import { column, shut } from "./sheet.ts";
import { openCard, closeCard, cardFrom } from "./card.ts";
import { tourMove } from "./tour.ts";
import { flowBy } from "./scroll.ts";

/** What this asks of the rest of the reader. */
export interface KeysDeps {
  neighbour: (d: Turn) => Place | null;
  paint: (turning?: boolean, come?: string, ahead?: Section[] | undefined) => void;
  scrolling: () => boolean;
  surfaces: () => { el: HTMLElement; r: Reading; }[];
  turnBy: (d: 1 | -1) => void;
  turner: ReturnType<typeof makeTurner>;
}
let neighbour: KeysDeps["neighbour"];
let paint: KeysDeps["paint"];
let scrolling: KeysDeps["scrolling"];
let surfaces: KeysDeps["surfaces"];
let turnBy: KeysDeps["turnBy"];
let turner: KeysDeps["turner"];

// --- taps, swipes and long presses on the page ---------------------------------------------------------------

/** The word under a point, and the reading it is in. */
export function wordAt(x: number, y: number): { slot: string; r: Reading } | null {
  for (const { el, r } of surfaces()) {
    const b = el.getBoundingClientRect();
    if (x < b.left || x > b.right || y < b.top || y > b.bottom) continue;
    const dl = r.dl!, k = dl.width / b.width;   // (one scale both ways: a screen of free text can be higher than its lines)
    const slot = hitTest(dl, dl.x0 + (x - b.left) * k, (y - b.top) * k);
    return slot ? { slot, r } : null;
  }
  return null;
}
export function showWord(hit: { slot: string; r: Reading } | null) {
  state.cardBack = null;
  state.sought = null;
  state.selected = hit?.slot ?? null;
  state.cardRawi = hit?.r.rawi ?? rawiSel.value;
  paint();
  if (state.selected) openCard(state.selected); else closeCard();
}

/** The word pressed: the one drawn where the press is, else the one whose element it fell on (a screen reader's press,
 *  whose coordinates need be nowhere). */
function hitAt(e: MouseEvent, word: HTMLElement | null): { slot: string; r: Reading } | null {
  const at = wordAt(e.clientX, e.clientY);
  if (at || !word) return at;
  const r = readingAt(word);
  return r ? { slot: word.dataset.word!, r } : null;
}
/** A word pressed on the page. By touch the focus goes into its card and comes back to the word (a screen reader's double
 *  tap is a touch); a mouse's press leaves it. */
function pressed(hit: { slot: string; r: Reading }, touch: boolean) {
  if (touch) cardFrom(() => wordEl(hit.r.rawi, hit.slot), hit);
  else showWord(hit);
}

// --- the page's words, by the keys and by a screen reader (the hidden text, a11y.ts) ----------------------------------

/** The word the keys were last on. */
let cursor: { rawi: string; slot: string } | null = null;
/** Past a page's edge by an arrow: the page is turned, and its first or last word taken. `was`: the text left. */
let pastEdge: { rawi: string; was: string; last: boolean } | null = null;
const layerOf = (w: Element) => w.closest<HTMLElement>(".text-layer")!;
const layersNow = () => [...main.querySelectorAll<HTMLElement>(".text-layer")].filter((x) => !x.closest(".ghost"));
const wordsOf = (layer: Element) => [...layer.querySelectorAll<HTMLElement>("[data-word]")];
export const wordEl = (rawi: string, slot: string) =>
  layersNow().filter((x) => x.dataset.rawi === rawi).flatMap(wordsOf).find((w) => w.dataset.word === slot) ?? null;
const readingAt = (w: Element) => surfaces().find((x) => x.el.closest(".page") === w.closest(".page"))?.r ?? null;
const inView = (el: Element) => {
  const b = el.closest(".page")!.getBoundingClientRect(), m = main.getBoundingClientRect();
  return b.bottom > m.top && b.top < m.bottom;
};
/** The words are one Tab stop (two with two readings side by side): the word last in hand where it is on the page read,
 *  else the page's first. The rest are reached by the arrows. Returns the one of the reading last in hand. */
export function wordStops(): HTMLElement | null {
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
/** Whether the words of the pages drawn next are needed at once: the focus is on one, or a card is up that goes back to
 *  one. Asked before the drawings are taken down. */
export const wordsHeld = () => state.cardBack !== null || !!document.activeElement?.closest(".text-layer");
/** The drawings are to be built again: the keys stay on their word, or go on to the page turned to. */
export function keepWords(redraw: () => void) {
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
  const on = land === null ? undefined : layersNow().find((x) => x.dataset.page !== land);
  if (on) {
    land = null;
    const head = on.closest(".page")!.querySelector<HTMLElement>("h2")!;
    head.tabIndex = -1;
    if (!card.contains(document.activeElement)) head.focus({ preventScroll: true });
  }
}
/** A frame round the word the keys are on, on the drawing: the words themselves are not seen. */
function frameWord(w: HTMLElement | null) {
  for (const x of main.querySelectorAll(".wfocus")) x.remove();
  if (!w || !seen(w)) return;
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
  if (state.tour) { if (state.tour.at === "word" && r.rawi === TOUR_RAWI && slot === TOUR_WORD) tourMove("word"); return; }
  cursor = { rawi: r.rawi, slot };
  cardFrom(() => wordEl(r.rawi, slot), { slot, r });
}
/** An arrow past the page's last word or before its first: the page turned, as the arrows do elsewhere. */
function pastPage(w: HTMLElement, d: 1 | -1) {
  if (state.tour) return;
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

const LONG_PRESS = 500, SLOP = 10;
/** `axis`: which way a touch went first; sideways, the page is dragged from `from` on. */
let gesture: { id: number; x: number; y: number; dx: number; dy: number; long: boolean; timer: number; touch: boolean; axis: "" | "x" | "y"; from: number; at: number; samples: [number, number][]; word: HTMLElement | null } | null = null;
/** Where the dragged page is: with the finger, held back past the first and the last page. */
const dragged = (dx: number) => pageAt(dx, main.offsetWidth, (d) => neighbour(d) !== null);
/** The gesture is over with no release of its own: a dragged page goes back. */
export function dropGesture() {
  if (!gesture) return;
  clearTimeout(gesture.timer);
  if (gesture.axis === "x") turner.back();
  gesture = null;
}
/** The click a browser sends after a tap goes to what is under the finger by then: a button of the bars the tap brought up.
 *  It is the page's tap, not that button's; the next touch is its own again. */
let tapped = false;
/** The page a swipe turned from: the next one drawn takes the focus at its heading, so that a screen reader, whose place
 *  went with the old page, lands on it. */
let land: string | null = null;

/** Takes what the section asks for. */
export function initKeys(deps: KeysDeps) {
  ({ neighbour, paint, scrolling, surfaces, turnBy, turner } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountKeys() {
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
  // (a pointer's click is the gesture's below: a word is opened here by a screen reader's click alone)
  const spentClick = aloneClicks(main, (e) => { const w = (e.target as Element).closest<HTMLElement>(".text-layer [data-word]"); if (w) openWord(w); });
  // the focus the reader moves after a finger's press (into a card, back to a word) shows no ring and no frame; a key does
  addEventListener("pointerdown", (e) => document.documentElement.toggleAttribute("data-touch", e.pointerType !== "mouse"), true);
  addEventListener("keydown", () => document.documentElement.removeAttribute("data-touch"), true);
  // a press of the mouse or a finger on a page is the page's: the focus does not go to the word pressed, whose arrows move
  // among the words and turn no page, and is not taken out of the card (the words may not be laid over the drawing yet)
  main.addEventListener("mousedown", (e) => {
    if (!(e.target as Element).closest(".surface")) return;
    e.preventDefault();
    if (!card.contains(document.activeElement)) main.focus({ preventScroll: true });
  });
  main.addEventListener("focusin", (e) => {
    const w = (e.target as Element).closest<HTMLElement>(".text-layer [data-word]");
    if (!w) return;
    cursor = { rawi: layerOf(w).dataset.rawi!, slot: w.dataset.word! };
    for (const x of wordsOf(layerOf(w))) x.tabIndex = x === w ? 0 : -1;
    frameWord(w);
  });
  main.addEventListener("focusout", () => frameWord(null));
  $("skip").addEventListener("click", (e) => { e.preventDefault(); (wordStops() ?? main).focus(); });   // (no #pages in the address: that is the reader's place)
  main.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || state.tour) return;
    land = null;
    // a second finger (a pinch): neither a turn nor a tap
    if (gesture && e.pointerId !== gesture.id && !e.isPrimary) { dropGesture(); return; }
    dropGesture();   // a gesture whose pointerup went elsewhere
    turner.finish();
    try { main.setPointerCapture(e.pointerId); } catch { /* a synthetic event: no capture */ }
    const g = { id: e.pointerId, x: e.clientX, y: e.clientY, dx: 0, dy: 0, long: false, timer: 0, touch: e.pointerType !== "mouse", axis: "" as const, from: 0, at: 0, samples: [[e.timeStamp, e.clientX]] as [number, number][], word: (e.target as Element).closest<HTMLElement>(".text-layer [data-word]") };
    // a long press on any word opens its card
    const hit = hitAt(e, g.word);
    if (hit) g.timer = window.setTimeout(() => { g.long = true; pressed(hit, g.touch); }, LONG_PRESS);
    gesture = g;
  });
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
  main.addEventListener("pointercancel", dropGesture);
  addEventListener("pointerdown", () => { tapped = false; }, true);
  addEventListener("click", (e) => {
    if (tapped && !main.contains(e.target as Node)) { e.stopPropagation(); e.preventDefault(); spentClick(); }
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
      land = pageIn.value;
      turner.end(dragged(g.dx - g.from), speed(g.samples, e.timeStamp));
      return;
    }
    if (Math.abs(g.dx) > SLOP || Math.abs(g.dy) > SLOP) return;
    const hit = hitAt(e, g.word);
    // a touch on the page: the āyah asked for has been found
    if (state.sought) { state.sought = null; paint(); }
    // any word opens its card; a tap turns no page (src/margin.ts `tap`)
    const act = mg.tap({ word: !!hit, open: state.margin.card || mg.holdsBack(state.margin, column()) });
    if (act === "card") pressed(hit!, g.touch);
    else if (act === "close") shut();
  });
  main.addEventListener("contextmenu", (e) => { if (phone()) e.preventDefault(); });
}
