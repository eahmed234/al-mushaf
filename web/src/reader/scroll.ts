/** Scrolling: the pages under one another, those near the view drawn, and the place kept in them. */
import { wordSlots } from "../edition.ts";
import type { PageView } from "../layout.ts";
import { lineNeeds, LINE_CLEAR } from "../setting.ts";
import { prefetchAround } from "../prefetch.ts";
import { lineOf } from "../free.ts";
import { makeScroller, READ_AT, type Made } from "../scroller.ts";
import { arDigits } from "../i18n.ts";
import { esc } from "../a11y.ts";
import { $, main, card, rawiSel, pageIn, errorBox } from "./dom.ts";
import type { Reading, Section, Goal, Anchor } from "./types.ts";
import { state } from "./state.ts";
import { allPages, settings, catalogues, loadCat, NAMES, readings } from "./book.ts";
import { renderKey } from "./legend.ts";
import { renderNotices } from "./notes.ts";
import { renderPanel } from "./panel.ts";
import { openCard } from "./card.ts";
import { readRows, stopState, signStops, chunkOf, frameNow, pageBeside, compose, firstSought, placeOfSlot, plainView } from "./freetext.ts";
import { paintCanvas, sizePages, showZoom } from "./zoom.ts";
import { zoomed } from "./pinch.ts";
import { wordsHeld } from "./keys.ts";

/** What this asks of the rest of the reader. */
export interface ScrollDeps {
  areaKey: () => string;
  buildSection: (r: Reading, chosen: string | null, ayah?: ReadonlySet<string>) => Section;
  drawFailed: (e: unknown, page: number) => void;
  go: (page: number, fromPage?: boolean, seek?: { page: number; words: (v: PageView) => string[]; } | null, goal?: Goal) => void;
  juzOf: (page: number) => number | null;
  juzSide: (r: Reading | undefined, page: number, j: number | null) => string;
  keyFor: (page: number, line?: number) => string;
  layOut: (rs: Reading[]) => number;
  leftOut: Map<string, [key: string, wajh: string][]>;
  partsOf: (r: Reading) => Reading[];
  placeholderHtml: (page: number) => string;
  prepareAround: () => void;
  putText: (x: Section, now: boolean) => void;
  read: (rawi: string, page: number) => Promise<Reading>;
  reduced: () => boolean;
  saveState: (page: number) => void;
  scrolling: () => boolean;
  showBeside: (turning: boolean) => void;
  shown: () => Reading[];
  shownOf: (rs: Reading[]) => Reading[];
  showPosition: (page: number) => void;
  soughtIn: (r: Reading) => ReadonlySet<string>;
  storePlace: (page: number) => void;
  surahAt: (page: number) => number;
  surahName: (n: number) => { n: number; name: string | null; en?: string | null | undefined; page: number; } | undefined;
  timed: (tl: number, tp: number, ahead: boolean) => void;
  wordStops: () => HTMLElement | null;
}
let areaKey: ScrollDeps["areaKey"];
let buildSection: ScrollDeps["buildSection"];
let drawFailed: ScrollDeps["drawFailed"];
let go: ScrollDeps["go"];
let juzOf: ScrollDeps["juzOf"];
let juzSide: ScrollDeps["juzSide"];
let keyFor: ScrollDeps["keyFor"];
let layOut: ScrollDeps["layOut"];
let leftOut: ScrollDeps["leftOut"];
let partsOf: ScrollDeps["partsOf"];
let placeholderHtml: ScrollDeps["placeholderHtml"];
let prepareAround: ScrollDeps["prepareAround"];
let putText: ScrollDeps["putText"];
let read: ScrollDeps["read"];
let reduced: ScrollDeps["reduced"];
let saveState: ScrollDeps["saveState"];
let scrolling: ScrollDeps["scrolling"];
let showBeside: ScrollDeps["showBeside"];
let shown: ScrollDeps["shown"];
let shownOf: ScrollDeps["shownOf"];
let showPosition: ScrollDeps["showPosition"];
let soughtIn: ScrollDeps["soughtIn"];
let storePlace: ScrollDeps["storePlace"];
let surahAt: ScrollDeps["surahAt"];
let surahName: ScrollDeps["surahName"];
let timed: ScrollDeps["timed"];
let wordStops: ScrollDeps["wordStops"];

// --- continuous scrolling: the pages, or the free text, one under another (src/scroller.ts) --------------------------------------

/** A page in the scrolled strip: its readings, and its element, with a section for each one shown. `over`: the room left over its first line, px;
 *  `inner`, `up`: how wide its drawings are and how far down it they begin, px (kept, for the browser may not have laid it out).
 *  `look`: what was chosen on it when it was built. */
interface Row { page: number; key: string; rs: Reading[]; over: number; secs: Section[]; el: HTMLElement; h: number; inner: number; up: number; look: string }
export const rows = new Map<number, Row>();
/** The row an element is: the one put in the strip is the one kept, whatever was made of its page meanwhile. */
const rowAs = new WeakMap<HTMLElement, Row>();
/** Where a page is measured. */
export const bench = document.createElement("div");
export const strip = document.createElement("div");
const flowHead = $("flowhead");
/** The page the draw asks for: one that will not load is an error to say; one near it is left out, and tried again as the reader comes near. */
let mustLoad = 0;
export const scroller = makeScroller<HTMLElement>({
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
  held: () => state.fingers > 0,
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
      if (state.current === rs) { renderKey(); if (state.selected && !card.hidden) openCard(state.selected); }
    });
    return row;
  } catch (e) {
    if (page === mustLoad) throw e;
    console.error(e);
    return null;
  }
}
async function printRow(page: number): Promise<Reading[]> {
  const ruw = state.cmpRawi ? [rawiSel.value, state.cmpRawi] : [rawiSel.value], rs = await Promise.all(ruw.map((r) => read(r, page)));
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
  if (before && z) for (const r of compose([before, c], [{ page: before.page, from: z - 1, to: z }, { page, from: 0, to: 1 }], f.geometry)) need = Math.max(need, ...lineNeeds(state.shaper, r.dl!));
  return { rs: compose([c], [{ page, from: 0, to: n }], f.geometry), over: need ? Math.max(0, need + LINE_CLEAR - settings.text.spacing) * f.size / 1000 : 0 };
}
/** A row's sections, built again where what is chosen on it is other than when they were. */
export function dressRow(row: Row) {
  const rs = shownOf(row.rs), ayah = rs.map(soughtIn);
  const look = JSON.stringify(rs.map((r, i) => {
    const has = (slot: string | null) => !!slot && r.dl!.words.some((w) => w.slot === slot);
    return [has(state.selected) ? state.selected : "", [...ayah[i]], state.bookmarks.some((b) => b.rawi === r.rawi && has(b.slot)), state.theme];
  }));
  if (row.look === look) return;
  row.look = look;
  row.secs = rs.map((r, i) => buildSection(r, state.selected, ayah[i]));
  const held = wordsHeld();
  for (const x of row.secs) putText(x, held);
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
  const as = `${areaKey()} ${JSON.stringify(state.zoom)} ${els.length} ${dl.width} ${dl.height}`;
  if (rowSize?.as !== as) {
    const el = document.createElement("div");
    el.className = row.el.className;
    bench.replaceChildren(el);
    el.append(...els);
    state.sizes = sizePages(els);
    const { surface } = row.secs[0], b = el.getBoundingClientRect();
    rowSize = { as, w: state.sizes.w, inner: surface.clientWidth, up: surface.getBoundingClientRect().top + surface.clientTop - b.top, h: Math.ceil(b.height) };
    row.el.append(...els);
    bench.replaceChildren();
  }
  put(rowSize.w, rowSize.inner, rowSize.up, rowSize.h);
}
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
export function lineAt(y: number): Anchor | null {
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
export function anchorHere(): Anchor | null {
  if (state.anchor) {
    const row = rows.get(state.anchor.page), top = scroller.topOf(state.anchor.page), y = row && top !== null ? lineIn(row, state.anchor.slot, false) : null;
    if (y !== null && Math.abs(top! + y - state.anchor.down) < 2) return state.anchor;
  }
  return (state.anchor = lineAt(main.clientHeight * READ_AT));
}

/** The strip drawn as everything is set now: at the words asked for, else with those in view where they are. */
export async function drawScroll(seq: number, page: number, to: Goal | null) {
  const who = `${rawiSel.value}|${state.cmpRawi ?? ""}`, H = main.clientHeight, turning = !state.shownKey.startsWith(`${who}|`) || (!!to && !to.quiet);
  const hold = to ? null : anchorHere();
  const wait = strip.childElementCount ? 0 : setTimeout(() => { if (seq === state.drawSeq && !strip.childElementCount) strip.innerHTML = placeholderHtml(page); }, 120);
  let at = to?.page ?? hold?.page ?? page, slot = to ? to.slot : hold?.slot, down = to ? (to.share ?? 0) * H : hold?.down ?? 0;
  try {
    await Promise.all([rawiSel.value, state.cmpRawi].map((r) => r && (catalogues.get(r) ?? loadCat(r))));
    const firstOf = to && state.sought ? await firstSought() : undefined;
    if (firstOf) { slot = firstOf; down = H * READ_AT; }
    mustLoad = at;
    // (the word may be on the page before: the line at the top of the view was; in free text its āyah may have begun there)
    if (slot) at = settings.free ? (await placeOfSlot(slot, at))?.page ?? at : await pageHolding(slot, at);
    if (seq !== state.drawSeq) return;
    mustLoad = at;
    if (areaKey() !== state.laidArea) scroller.forget();
    const tl = performance.now(), exact = hold !== null || to?.share !== undefined;
    await scroller.show(at, () => { const row = rows.get(at); return (slot && row && lineIn(row, slot, !exact)) || 0; }, down);
    if (seq !== state.drawSeq) return;
    state.goTo = null;
    clearTimeout(wait);
    for (const x of [...main.children, ...strip.children]) if (x.matches(".ghost, .placeholder")) x.remove();
    zoomed(1);
    state.laidArea = areaKey();
    state.anchor = slot && exact ? { page: at, slot, down } : null;
    if (main.scrollWidth > main.clientWidth + 1) main.scrollLeft = main.scrollWidth;
    movedTo(scroller.reading() || at);
    state.shownKey = `${who}|`;
    state.drawnAs = "";
    if (leftOut.size) saveState(+pageIn.value);
    storePlace(+pageIn.value);
    if (settings.free) state.sizes = sizePages([]);
    showZoom();
    restedOn = state.current;
    showBeside(turning);
    timed(tl, performance.now(), false);
    prepareAround();
    errorBox.replaceChildren();
  } catch (e) {
    clearTimeout(wait);
    if (seq === state.drawSeq) drawFailed(e, at);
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
  if (row?.rs.length) state.current = row.rs;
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
  const spans = [s?.name ? `سورة ${s.name.replace(/[ً-ٰٟۖ-ۭ]/g, "")}` : "", arDigits(page), juzSide(state.current[0], page, j)];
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
  if (!scrolling() || !state.current.length) return;
  saveState(page);
  for (const [p, row] of rows) if (row.el.parentElement !== strip) { row.el.remove(); rows.delete(p); }
  bench.replaceChildren();
  wordStops();   // (the Tab stop goes with the page read)
  if (restedOn === state.current) return;
  restedOn = state.current;
  prefetchAround(readings, page);
  renderNotices(state.current[0], state.current);
  renderPanel(state.current[0]);
  renderKey();
}
let saying = 0;
/** The page the keys or the buttons are bringing up, till it is there: pressed again meanwhile, they go on from it. */
let bound: number | null = null;
/** The next printed page, or the top of this one and then the one before: to where the finger would have scrolled. */
export function flowBy(d: 1 | -1) {
  const page = bound ?? +pageIn.value, top = scroller.topOf(page), to = d < 0 && bound === null && top !== null && top < -8 ? page : pageBeside(page, d);
  if (to === undefined) return;
  const y = scroller.topOf(to);
  if (y === null || reduced() || Math.abs(y) > main.clientHeight * 2) { bound = null; go(to); return; }
  bound = to;
  main.scrollBy({ top: y, behavior: "smooth" });
}

/** Takes what the section asks for. */
export function initScroll(deps: ScrollDeps) {
  ({ areaKey, buildSection, drawFailed, go, juzOf, juzSide, keyFor, layOut, leftOut, partsOf, placeholderHtml, prepareAround, putText, read, reduced, saveState, scrolling, showBeside, shown, shownOf, showPosition, soughtIn, storePlace, surahAt, surahName, timed, wordStops } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountScroll() {
  bench.className = "bench";
  strip.className = "strip";
  main.addEventListener("scroll", () => {
    if (!scrolling()) return;
    scroller.scrolled();
    if (!saying) saying = requestAnimationFrame(() => { saying = 0; sayWhere(); });
  }, { passive: true });
  for (const e of ["wheel", "touchstart", "pointerdown"]) main.addEventListener(e, () => { bound = null; }, { passive: true });
}
