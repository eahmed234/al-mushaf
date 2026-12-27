/**
 * The page /decisions/ (web/decisions.html). The page is whole without this: it adds finding a place (by reader, by sūrah,
 * by words of its title, places and readers) and copying an entry's address. What is found is what is printed.
 */

export interface Sought { reader: string; surah: string; text: string }
export interface Kept { readers: string; surahs: string; find: string }

/** As decisions_html.ts folds `data-find`: no marks, hamzah signs or hyphens, small letters. */
export const fold = (s: string): string =>
  s.normalize("NFD").replace(/[\u0300-\u036f\u0640\u064b-\u065f\u0670\u06d6-\u06ed\u02be\u02bf'\u2018\u2019`-]/g, "").toLowerCase();

/** Whether an entry is one of those sought. An entry of every reader is each reader's. */
export function matches(e: Kept, s: Sought): boolean {
  if (s.reader && e.readers !== "all" && !e.readers.split(" ").includes(s.reader)) return false;
  if (s.surah && !e.surahs.split(" ").includes(s.surah)) return false;
  return fold(s.text).split(/\s+/).filter(Boolean).every((t) => e.find.includes(t));
}

export const counted = (shown: number, all: number): string => (shown === all ? `${all} places` : `${shown} of ${all} places`);

/** Opened at an entry's address, the page is brought to it again once its fonts are in: the browser goes there before, and the lines
 *  above then change height, by many screens so far down. Not where the reader has moved meanwhile. */
async function toEntry(): Promise<void> {
  if (location.hash.length < 2) return;
  let moved = false;
  const at = location.hash, on = () => { moved = true; }, by = ["wheel", "touchmove", "keydown", "pointerdown"];
  for (const e of by) addEventListener(e, on, { once: true, passive: true });
  if (document.readyState !== "complete") await new Promise((ok) => addEventListener("load", ok, { once: true }));
  await document.fonts.ready;
  if (!moved && location.hash === at) document.getElementById(decodeURIComponent(at.slice(1)))?.scrollIntoView();
  for (const e of by) removeEventListener(e, on);
}

function start(): void {
  const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
  const form = document.querySelector<HTMLFormElement>(".find")!;
  const reader = $<HTMLSelectElement>("f-reader"), surah = $<HTMLSelectElement>("f-surah"), text = $<HTMLInputElement>("f-text");
  const entries = [...document.querySelectorAll<HTMLElement>(".entry")];
  const groups = [...document.querySelectorAll<HTMLElement>(".group")];
  const apply = () => {
    const s: Sought = { reader: reader.value, surah: surah.value, text: text.value };
    let shown = 0;
    for (const e of entries) {
      e.hidden = !matches({ readers: e.dataset.readers!, surahs: e.dataset.surahs!, find: e.dataset.find! }, s);
      shown += e.hidden ? 0 : 1;
    }
    const seeking = !!(s.reader || s.surah || s.text.trim());
    for (const g of groups) {
      g.hidden = !g.querySelector(".entry:not([hidden])");
      const li = document.querySelector(`.contents a[href="#${g.id}"]`)?.parentElement;
      if (li) li.hidden = g.hidden;
    }
    const rules = $("sec-rules"), toRules = document.querySelector('.contents a[href="#sec-rules"]')?.parentElement;
    if (rules) rules.hidden = seeking;
    if (toRules) toRules.hidden = seeking;
    $("f-none").hidden = shown > 0;
    $("f-clear").hidden = !seeking;
    $("f-count").textContent = counted(shown, entries.length);
  };
  form.addEventListener("input", apply);
  form.addEventListener("change", apply);
  form.addEventListener("submit", (ev) => ev.preventDefault());
  form.addEventListener("reset", () => setTimeout(() => { apply(); reader.focus(); }));
  apply();
  void toEntry();

  for (const b of document.querySelectorAll<HTMLButtonElement>(".copy")) {
    b.hidden = false;
    const label = b.innerHTML;
    b.addEventListener("click", async () => {
      const url = `${location.origin}${location.pathname}#${b.dataset.id}`;
      try {
        await navigator.clipboard.writeText(url);
        b.textContent = "Link copied";
      } catch {
        location.hash = b.dataset.id!;
        b.textContent = "Copy it from the address bar";
      }
      setTimeout(() => { b.innerHTML = label; }, 3000);
    });
  }
}

if (typeof document !== "undefined") start();
