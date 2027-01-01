/**
 * The landing page's choices (web/landing.html, which reads whole without this): a reader's letter sets al-Fātiḥah in that
 * reading and says who else shares the page; a cell of the badal and imālah grid sets the two lines of page 3; a marked word
 * of the word figure shows its card; a cell that is not read says why when pressed, as the app's dimmed ways do; the lines to a page set the page beside them. Every picture is drawn beforehand
 * (scripts/landing.ts) and named in the markup; it is fetched when it is wanted. The words that a press has changed are
 * marked for a moment, from their boxes and readings, which the page holds (#words). In the black-and-white page colour each
 * picture is the one drawn for it (#bw), the words still known by the day picture's name. Its install buttons are install.ts's.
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

/** A radiogroup of buttons: one stop of Tab, the arrows moving the choice. One that is `aria-disabled` is never chosen: the
 *  arrows only come to it, and a press on it is `refused`'s. */
function radios(group: HTMLElement, rtl: boolean, chosen: (b: HTMLButtonElement) => void, refused?: (b: HTMLButtonElement) => void) {
  const all = [...group.querySelectorAll<HTMLButtonElement>("[role=radio]")];
  const mark = (on: HTMLButtonElement) => {
    for (const b of all) { b.setAttribute("aria-checked", String(b === on)); b.tabIndex = b === on ? 0 : -1; }
  };
  const off = (b: HTMLButtonElement) => b.getAttribute("aria-disabled") === "true";
  const choose = (b: HTMLButtonElement) => { if (off(b)) refused?.(b); else { mark(b); chosen(b); } };
  mark(all.find((b) => b.getAttribute("aria-checked") === "true") ?? all[0]);
  for (const [i, b] of all.entries()) {
    b.addEventListener("click", () => choose(b));
    b.addEventListener("keydown", (e) => {
      const to = e.altKey || e.ctrlKey || e.metaKey ? null : step(e.key, i, all.length, rtl);
      if (to === null) return;
      e.preventDefault();
      if (!off(all[to])) choose(all[to]);
      all[to].focus();
    });
  }
}

/** Shows in `box` (a live region) why the way of `cell` is not read; pressed again, or with null, puts it away. */
function reasonBox(box: HTMLElement) {
  let open: HTMLElement | null = null;
  return (cell: HTMLElement | null) => {
    const next = cell === open ? null : cell;
    if (!next && !open) return;
    open?.removeAttribute("data-open");
    open?.removeAttribute("aria-describedby");
    open = next;
    if (!next) { box.replaceChildren(); return; }
    next.setAttribute("data-open", "");
    next.setAttribute("aria-describedby", box.id);
    box.replaceChildren(...(["b:who", "#:why", "span:cites"] as const).map((part) => {
      const [tag, key] = part.split(":"), text = next.dataset[key]!;
      if (tag === "#") return text;
      const e = box.ownerDocument.createElement(tag);
      e.textContent = text;
      return e;
    }));
  };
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

/** The file to show for the day picture `day`: in the black-and-white page colour its own, where it has one (`bw`). */
export const shownAs = (day: string, theme: string | null | undefined, bw: Readonly<Record<string, string>>): string => (theme === "mono" ? bw[day] ?? day : day);

/** The picture of the day picture `src`, set once it has arrived, so that the old one stays till then; a later choice wins over an
 *  earlier. The words it reads otherwise than the one it replaces are marked (`words`, by day picture; `img.dataset.day` is
 *  the one shown). */
function swap(img: HTMLImageElement, src: string, alt: string, shown: (day: string) => string, words: Readonly<Record<string, WordShare[]>> = {}) {
  img.dataset.want = src;
  const next = new Image();
  const put = () => {
    if (img.dataset.want !== src) return;
    const was = img.dataset.day ?? img.getAttribute("src")!;
    img.dataset.day = src;
    img.src = shown(src);
    img.alt = alt;
    frame(img, was === src ? [] : changed(words[was], words[src]));
  };
  next.src = shown(src);
  next.decode().then(put, put);
}

/** Every picture of the page as the page colour has it, now and whenever the colour is changed (the first script sets it
 *  again when the device turns, and when Back brings the page out of the browser's memory). */
function dressPictures(d: Document, shown: (day: string) => string) {
  const dress = () => {
    for (const img of d.querySelectorAll?.<HTMLImageElement>("img") ?? []) {
      const day = img.dataset.day ?? img.getAttribute("src")!, want = shown(day);
      img.dataset.day = day;
      if (img.getAttribute("src") !== want) img.src = want;
    }
  };
  dress();
  const Observer = d.defaultView?.MutationObserver;
  if (Observer) new Observer(dress).observe(d.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
}

/** A sentence of the markup (`data-says`), which is in the page's language, with what it is said of. */
const said = (group: HTMLElement, what: string, of: string) => group.getAttribute(what)!.replace("{0}", of);

/** What the page holds under `id` (scripts/landing_html.ts), or nothing. */
function heldByPage<T>(d: Document, id: "words" | "bw"): Record<string, T> {
  try { return JSON.parse(d.getElementById(id)!.textContent!) as Record<string, T>; } catch { return {}; }
}

/** Takes up the page's choices. `store`: where the pressed reader is kept; one that refuses (private mode) is let be. */
export function start(d: Document, store: () => Pick<Storage, "setItem">) {
  const byId = <T extends HTMLElement>(id: string) => d.getElementById(id) as T;
  d.documentElement.classList.add("js");
  const words = heldByPage<WordShare[]>(d, "words"), bw = heldByPage<string>(d, "bw");
  const shown = (day: string) => shownAs(day, d.documentElement.getAttribute?.("data-theme"), bw);
  dressPictures(d, shown);
  const fatihah = byId<HTMLImageElement>("fatihah"), who = byId("who"), same = byId("same");
  const rtl = d.documentElement.dir === "rtl", readers = byId("readers"), pairs = byId("pairs"), layouts = byId("layouts");
  radios(readers, true, (b) => {
    const title = said(readers, "data-says", b.getAttribute("aria-label")!);
    who.textContent = title;
    same.textContent = b.dataset.same!;
    swap(fatihah, b.dataset.src!, title, shown, words);
    try { store().setItem(PICKED, b.dataset.rawi!); } catch { /* private mode */ }
  });
  const a = byId<HTMLImageElement>("line-a"), b = byId<HTMLImageElement>("line-b");
  const whyNot = reasonBox(byId("why"));
  pairs.addEventListener("keydown", (e) => { if (e.key === "Escape") whyNot(null); });
  radios(pairs, rtl, (cell) => {
    whyNot(null);
    for (const c of pairs.querySelectorAll<HTMLElement>("[role=radio]:not([aria-disabled])")) c.textContent = pairs.getAttribute(c === cell ? "data-on" : "data-off");
    swap(a, cell.dataset.a!, said(pairs, "data-says-a", cell.dataset.badal!), shown, words);
    swap(b, cell.dataset.b!, said(pairs, "data-says-b", cell.dataset.imala!), shown, words);
  }, whyNot);
  // the marked words of the three lines, which run from the right in either language
  const tapped = byId<HTMLImageElement>("tapped"), cards = [...byId("cards").children] as HTMLElement[];
  radios(byId("taps"), true, (w) => {
    cards.forEach((c, i) => c.toggleAttribute("data-off", String(i) !== w.dataset.word));
    swap(tapped, w.dataset.src!, tapped.alt, shown);
  });
  const sheet = byId<HTMLImageElement>("sheet");
  radios(layouts, rtl, (b) => swap(sheet, b.dataset.src!, said(layouts, "data-says", b.textContent!), shown));
}

if (typeof document !== "undefined") {
  start(document, () => localStorage);
  // (this page has the worker only once the site is installed from it: so that it opens with no connection from its first start)
  wireInstall(window, () => { if (__SW__) registerWorker(); });
}
