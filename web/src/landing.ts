/**
 * The landing page's choices (web/landing.html, which reads whole without this): a reader's letter sets al-Fātiḥah in that
 * reading and says who else shares the page; a cell of the badal and imālah grid sets the two lines of page 3; a marked word
 * of the word figure shows its card; the lines to a page set the page beside them. Every picture is drawn beforehand
 * (scripts/landing.ts) and named in the markup; it is fetched when it is wanted. The words that a press has changed are
 * marked for a moment, from their boxes and readings, which the page holds (#words). Its install buttons are install.ts's.
 */
import "./site_lang.ts";
import { wireInstall } from "./install.ts";
import { registerWorker } from "./sw.register.ts";

/** vite.config.ts: true in the web build, unless the worker is switched off. */
declare const __SW__: boolean;

/** Where the reader pressed here is kept, for the muṣḥaf to propose him at its first opening. Not a sign that the visitor
 *  has been here before: `/` still shows the front page. */
export const PICKED = "al-mushaf:picked:v1";

/** A word of a picture: its slot, its box in shares of the picture, and a hash of what it reads. */
export type WordShare = [slot: string, x: number, y: number, w: number, h: number, reading: string];
/** The words of a picture that the one before it read otherwise; none where either's words are not known. */
export function changed(was: readonly WordShare[] | undefined, now: readonly WordShare[] | undefined): WordShare[] {
  if (!was || !now) return [];
  const before = new Map(was.map((w) => [w[0], w[5]]));
  return now.filter((w) => before.get(w[0]) !== w[5]);
}

/** Where an arrow key takes the chosen one of `n` radios from `i`, wrapping; null for another key. `rtl`: the radios run
 *  right to left, so the left arrow is the next. */
export function step(key: string, i: number, n: number, rtl = false): number | null {
  if (key === "Home") return 0;
  if (key === "End") return n - 1;
  const d = key === "ArrowDown" ? 1 : key === "ArrowUp" ? -1 : key === "ArrowRight" ? (rtl ? -1 : 1) : key === "ArrowLeft" ? (rtl ? 1 : -1) : 0;
  return d ? (i + d + n) % n : null;
}

/** A radiogroup of buttons: one stop of Tab, the arrows moving the choice. */
function radios(group: HTMLElement, rtl: boolean, chosen: (b: HTMLButtonElement) => void) {
  const all = [...group.querySelectorAll<HTMLButtonElement>("[role=radio]")];
  const mark = (on: HTMLButtonElement) => {
    for (const b of all) { b.setAttribute("aria-checked", String(b === on)); b.tabIndex = b === on ? 0 : -1; }
  };
  const choose = (b: HTMLButtonElement) => { mark(b); chosen(b); };
  mark(all.find((b) => b.getAttribute("aria-checked") === "true") ?? all[0]);
  for (const [i, b] of all.entries()) {
    b.addEventListener("click", () => choose(b));
    b.addEventListener("keydown", (e) => {
      const to = e.altKey || e.ctrlKey || e.metaKey ? null : step(e.key, i, all.length, rtl);
      if (to === null) return;
      e.preventDefault();
      choose(all[to]);
      all[to].focus();
    });
  }
}

/** How long a changed word stays marked (landing.css fades it out over the same). */
const MARKED_MS = 1200;

/** Frames the words at `boxes` under the picture, in the layer before it, and takes them away after a moment. */
function frame(img: HTMLImageElement, boxes: readonly WordShare[]) {
  const layer = img.previousElementSibling;
  if (!layer) return;
  const marks = boxes.map(([, x, y, w, h]) => {
    const i = img.ownerDocument.createElement("i");
    i.setAttribute("style", `left:${x * 100}%;top:${y * 100}%;width:${w * 100}%;height:${h * 100}%`);
    return i;
  });
  layer.replaceChildren(...marks);
  if (marks.length) setTimeout(() => { for (const m of marks) m.remove(); }, MARKED_MS);
}

/** The picture set once it has arrived, so that the old one stays till then; a later choice wins over an earlier. The words
 *  it reads otherwise than the one it replaces are marked (`words`, by picture). */
function swap(img: HTMLImageElement, src: string, alt: string, words: Readonly<Record<string, WordShare[]>> = {}) {
  img.dataset.want = src;
  const next = new Image();
  const put = () => {
    if (img.dataset.want !== src) return;
    const was = img.getAttribute("src")!;
    img.src = src;
    img.alt = alt;
    frame(img, was === src ? [] : changed(words[was], words[src]));
  };
  next.src = src;
  next.decode().then(put, put);
}

/** A sentence of the markup (`data-says`), which is in the page's language, with what it is said of. */
const said = (group: HTMLElement, what: string, of: string) => group.getAttribute(what)!.replace("{0}", of);

/** The page's words (scripts/landing_html.ts), or none. */
function wordsOfPage(d: Document): Record<string, WordShare[]> {
  try { return JSON.parse(d.getElementById("words")!.textContent!) as Record<string, WordShare[]>; } catch { return {}; }
}

/** Takes up the page's choices. `store`: where the pressed reader is kept; one that refuses (private mode) is let be. */
export function start(d: Document, store: () => Pick<Storage, "setItem">) {
  const byId = <T extends HTMLElement>(id: string) => d.getElementById(id) as T;
  d.documentElement.classList.add("js");
  const words = wordsOfPage(d);
  const fatihah = byId<HTMLImageElement>("fatihah"), who = byId("who"), same = byId("same");
  const rtl = d.documentElement.dir === "rtl", readers = byId("readers"), pairs = byId("pairs"), layouts = byId("layouts");
  radios(readers, true, (b) => {
    const title = said(readers, "data-says", b.getAttribute("aria-label")!);
    who.textContent = title;
    same.textContent = b.dataset.same!;
    swap(fatihah, b.dataset.src!, title, words);
    try { store().setItem(PICKED, b.dataset.rawi!); } catch { /* private mode */ }
  });
  const a = byId<HTMLImageElement>("line-a"), b = byId<HTMLImageElement>("line-b");
  radios(pairs, rtl, (cell) => {
    for (const c of pairs.querySelectorAll<HTMLElement>("[role=radio]")) c.textContent = pairs.getAttribute(c === cell ? "data-on" : "data-off");
    swap(a, cell.dataset.a!, said(pairs, "data-says-a", cell.dataset.badal!), words);
    swap(b, cell.dataset.b!, said(pairs, "data-says-b", cell.dataset.imala!), words);
  });
  // the marked words of the three lines, which run from the right in either language
  const tapped = byId<HTMLImageElement>("tapped"), cards = [...byId("cards").children] as HTMLElement[];
  radios(byId("taps"), true, (w) => {
    cards.forEach((c, i) => c.toggleAttribute("data-off", String(i) !== w.dataset.word));
    swap(tapped, w.dataset.src!, tapped.alt);
  });
  const sheet = byId<HTMLImageElement>("sheet");
  radios(layouts, rtl, (b) => swap(sheet, b.dataset.src!, said(layouts, "data-says", b.textContent!)));
}

if (typeof document !== "undefined") {
  start(document, () => localStorage);
  // (this page has the worker only once the site is installed from it: so that it opens with no connection from its first start)
  wireInstall(window, () => { if (__SW__) registerWorker(); });
}
