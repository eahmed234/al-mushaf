/**
 * The landing page's three choices (web/landing.html, which reads whole without this): a reader's letter sets al-Fātiḥah in
 * that reading and says who else shares the page; a cell of the badal and imālah grid sets the two lines of page 3; the
 * lines to a page set the page beside them. Every picture is drawn beforehand (scripts/landing.ts) and named in the markup; it is fetched when it is wanted.
 */
import "./site_lang.ts";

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

/** The picture set once it has arrived, so that the old one stays till then; a later choice wins over an earlier. */
function swap(img: HTMLImageElement, src: string, alt: string) {
  img.dataset.want = src;
  const next = new Image();
  const put = () => { if (img.dataset.want === src) { img.src = src; img.alt = alt; } };
  next.src = src;
  next.decode().then(put, put);
}

/** A sentence of the markup (`data-says`), which is in the page's language, with what it is said of. */
const said = (group: HTMLElement, what: string, of: string) => group.getAttribute(what)!.replace("{0}", of);

function start() {
  const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
  document.documentElement.classList.add("js");
  const fatihah = byId<HTMLImageElement>("fatihah"), who = byId("who"), same = byId("same");
  const rtl = document.documentElement.dir === "rtl", readers = byId("readers"), pairs = byId("pairs"), layouts = byId("layouts");
  radios(readers, true, (b) => {
    const title = said(readers, "data-says", b.getAttribute("aria-label")!);
    who.textContent = title;
    same.textContent = b.dataset.same!;
    swap(fatihah, b.dataset.src!, title);
  });
  const a = byId<HTMLImageElement>("line-a"), b = byId<HTMLImageElement>("line-b");
  radios(pairs, rtl, (cell) => {
    for (const c of pairs.querySelectorAll<HTMLElement>("[role=radio]")) c.textContent = pairs.getAttribute(c === cell ? "data-on" : "data-off");
    swap(a, cell.dataset.a!, said(pairs, "data-says-a", cell.dataset.badal!));
    swap(b, cell.dataset.b!, said(pairs, "data-says-b", cell.dataset.imala!));
  });
  const sheet = byId<HTMLImageElement>("sheet");
  radios(layouts, rtl, (b) => swap(sheet, b.dataset.src!, said(layouts, "data-says", b.textContent!)));
}

if (typeof document !== "undefined") start();
