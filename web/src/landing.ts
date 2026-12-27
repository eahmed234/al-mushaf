/**
 * The landing page's two choices (web/landing.html, which reads whole without this): a reader's letter sets al-Fātiḥah in
 * that reading and says who else shares the page; a cell of the badal and imālah grid sets the two lines of page 3. Every
 * picture is drawn beforehand (scripts/landing.ts) and named in the markup; it is fetched when it is wanted.
 */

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

function start() {
  const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
  document.documentElement.classList.add("js");
  const fatihah = byId<HTMLImageElement>("fatihah"), who = byId("who"), same = byId("same");
  radios(byId("readers"), true, (b) => {
    const title = `Al-Fātiḥah as ${b.getAttribute("aria-label")} reads it`;
    who.textContent = title;
    same.textContent = b.dataset.same!;
    swap(fatihah, b.dataset.src!, title);
  });
  const a = byId<HTMLImageElement>("line-a"), b = byId<HTMLImageElement>("line-b");
  radios(byId("pairs"), false, (cell) => {
    for (const c of cell.parentElement!.querySelectorAll<HTMLElement>("[role=radio]")) c.textContent = c === cell ? "shown" : "read";
    swap(a, cell.dataset.a!, `A line of page 3 with the badal: ${cell.dataset.badal}`);
    swap(b, cell.dataset.b!, `A line of page 3 with the alif from yāʾ: ${cell.dataset.imala}`);
  });
}

/** The footer's link to the credits opens them. */
function openCredits() {
  const d = document.getElementById("credits") as HTMLDetailsElement;
  const follow = () => { if (location.hash === "#credits") d.open = true; };
  addEventListener("hashchange", follow);
  document.querySelector('a[href="#credits"]')!.addEventListener("click", () => { d.open = true; });
  follow();
}

if (typeof document !== "undefined") { start(); openCredits(); }
