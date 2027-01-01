/**
 * The reader's settings of the page (the Settings tab), each set on its own (but that a new page layout brings its print's script, pause signs and divisions, `onLayout`): the page layout, as a print sets its pages, the
 * script the words are drawn in, whose pause signs stand between them, how the juzʾ is divided, whose count of the sajdahs is marked (src/sajdahs.ts), and which of the stops are drawn unasked
 * (src/stopset.ts), and whether the words a stop changes are signed (src/stopmarks.ts). Here: their values and how they are kept, the layouts a site offers, how a link names a layout, and how the same words are found again on another layout's pages (a page number means nothing there). No DOM.
 */
import { fitWidth, textWidthOf } from "./justify.ts";
import { DEFAULT_SAJDAHS, SAJDAH_COUNTS, type SajdahCount } from "./sajdahs.ts";
import { DEFAULT_STOPS, STOP_CHOICES, type StopChoice } from "./stopset.ts";
import { readFree, type FreeText } from "./free.ts";

export type Script = "madinah" | "indopak";
export const SCRIPTS: readonly Script[] = ["madinah", "indopak"];
export const DEFAULT_SCRIPT: Script = "madinah";
/** Whose pause signs are drawn: the Madinah print's, which the page packs carry, or the 13-line Indo-Pak one's (src/pausesigns.ts). */
export type PauseSet = "madinah" | "indopak";
export const PAUSE_SETS: readonly PauseSet[] = ["madinah", "indopak"];
export const DEFAULT_PAUSES: PauseSet = "madinah";
/** Which divisions of the juzʾ are shown: the Madinah print's, its two aḥzāb and their quarters (src/hizb.ts), or the 13-line
 *  Indo-Pak one's, the quarters of the juzʾ and no ḥizb (src/juzquarters.ts). */
export type DivisionSet = "madinah" | "indopak";
export const DIVISION_SETS: readonly DivisionSet[] = ["madinah", "indopak"];
export const DEFAULT_DIVISIONS: DivisionSet = "madinah";

/** A layout as site.json's `layouts` lists it: its files are under `base` of the site, its pages are `first` to `last`. */
export interface Layout { id: string; base: string; first: number; last: number; rows: number }
/** The default layout, the Madinah print, its files at the site's root: also what a site that lists none has. */
export const MADINAH15: Layout = { id: "madinah15", base: "", first: 1, last: 604, rows: 15 };

/** The script, the pause signs and the divisions of the print whose pages a layout is. Choosing a layout sets all three to its print's
 *  (`onLayout`), and
 *  each stays a setting of its own after that. The 16-line print has the Madinah muṣḥaf's signs where the others have the Indo-Pak
 *  ones, and on its pages the Madinah set is drawn as that print has it (src/pausesigns.ts `usesPrint`). */
const PRINTS: Readonly<Record<string, { script: Script; pauses: PauseSet; divisions: DivisionSet }>> = {
  madinah15: { script: "madinah", pauses: "madinah", divisions: "madinah" },
  indopak15: { script: "indopak", pauses: "indopak", divisions: "indopak" },
  indopak13: { script: "indopak", pauses: "indopak", divisions: "indopak" },
  indopak16: { script: "indopak", pauses: "madinah", divisions: "indopak" },
};
/** What a change to the layout `id` sets: the layout, printed and not free, and its print's script, pause signs and divisions; a layout
 *  of no print known here leaves those three as they are. */
export function onLayout(id: string): Pick<Settings, "layout" | "free"> & Partial<Pick<Settings, "script" | "pauses" | "divisions">> {
  return { layout: id, free: false, ...(Object.hasOwn(PRINTS, id) ? PRINTS[id] : {}) };
}

/**
 * The settings of one visit. A visit to `opened` because the link names it (`linked`, `linkLayout`), where it is not the stored layout,
 * is drawn as a change to that layout would set it (`onLayout`: printed, with its print's script, pause signs and divisions). The reader's
 * own stay the stored ones, each until he sets it himself. `settings`, as stored, is changed in place to what the visit is drawn by; the
 * layout in it stays the stored one.
 */
export function visitOf(settings: Settings, linked: string | null, opened: string) {
  const own: Partial<Settings> = {};
  if (linked === opened && opened !== settings.layout) {
    const { layout: _, ...brought } = onLayout(opened);
    for (const k of Object.keys(brought) as (keyof typeof brought)[]) Object.assign(own, { [k]: settings[k] });
    Object.assign(settings, brought);
  }
  return {
    /** What is to be stored now. */
    stored: (): Settings => ({ ...settings, ...own }),
    /** The reader sets these himself: drawn, and stored as they are. */
    set(to: Partial<Settings>): void {
      for (const k of Object.keys(to) as (keyof Settings)[]) delete own[k];
      Object.assign(settings, to);
    },
  };
}

/** The text width a page of `layout` is set at, the same in both scripts (`dk`: the dev option of DigitalKhatt's own). */
export const textWidth = (layout: string, dk = false): number => (dk ? fitWidth(true) : textWidthOf(layout));

// --- the stored settings ---------------------------------------------------------------------------------------

/** One page at a time, turned; or the pages one under another, scrolled (src/scroller.ts). */
export type Flow = "pages" | "scroll";
export const FLOWS: readonly Flow[] = ["pages", "scroll"];

export const EDITION_STORE = "al-mushaf:edition:v1";
/** `free`: the text of `layout`'s pages in lines of the reader's own, set as `text` says (src/free.ts), and not in the print's. */
export interface Settings {
  layout: string; script: Script; pauses: PauseSet; divisions: DivisionSet; sajdahs: SajdahCount; stops: StopChoice; light: boolean; stopMarks: boolean;
  flow: Flow; free: boolean; text: FreeText;
  /** The experimental readings beside the twenty are offered (src/beside.ts). */
  ways: boolean;
}

/** The stored settings (`EDITION_STORE`'s text), each the default where it is missing or not a value. */
export function readSettings(raw: string | null | undefined): Settings {
  let got: Partial<Record<keyof Settings, unknown>> = {};
  try { got = JSON.parse(raw ?? "{}") ?? {}; } catch { /* bad: the defaults */ }
  return {
    layout: typeof got.layout === "string" && /^[a-z0-9_]+$/.test(got.layout) ? got.layout : MADINAH15.id,
    script: SCRIPTS.includes(got.script as Script) ? (got.script as Script) : DEFAULT_SCRIPT,
    pauses: PAUSE_SETS.includes(got.pauses as PauseSet) ? (got.pauses as PauseSet) : DEFAULT_PAUSES,
    divisions: DIVISION_SETS.includes(got.divisions as DivisionSet) ? (got.divisions as DivisionSet) : DEFAULT_DIVISIONS,
    sajdahs: SAJDAH_COUNTS.includes(got.sajdahs as SajdahCount) ? (got.sajdahs as SajdahCount) : DEFAULT_SAJDAHS,
    stops: STOP_CHOICES.includes(got.stops as StopChoice) ? (got.stops as StopChoice) : DEFAULT_STOPS,
    light: got.light !== false,
    stopMarks: got.stopMarks !== false,
    flow: FLOWS.includes(got.flow as Flow) ? (got.flow as Flow) : "pages",
    free: got.free === true,
    text: readFree(got.text),
    ways: got.ways === true,
  };
}

// --- the layouts a site offers ---------------------------------------------------------------------------------

/** A layout this reader can set: a text width is known for it, its base is a folder of this site, its pages are a range. */
function usable(l: Partial<Layout> | null | undefined): l is Layout {
  if (!l || typeof l.id !== "string" || typeof l.base !== "string" || !/^(\/[a-z0-9_-]+)?$/.test(l.base)) return false;
  if (![l.first, l.last, l.rows].every((n) => Number.isInteger(n) && n! > 0) || l.first! > l.last!) return false;
  try { textWidthOf(l.id); } catch { return false; }
  return true;
}

/** The layouts of a site.json, the default first. A site that lists none, or lists nonsense, has the default alone. */
export function offeredLayouts(site: unknown): Layout[] {
  const listed = (site as { layouts?: unknown } | null)?.layouts;
  const ok = Array.isArray(listed) ? (listed as Partial<Layout>[]).filter(usable) : [];
  return [ok.find((l) => l.id === MADINAH15.id) ?? MADINAH15, ...ok.filter((l) => l.id !== MADINAH15.id)];
}

/** The files of the layout asked for, or of the default where the site does not offer it or its files do not load
 *  (`missing` then names what was asked). The default's own failure is thrown. */
export async function openLayout<T>(asked: string, offered: readonly Layout[], load: (l: Layout) => Promise<T>): Promise<{ layout: Layout; files: T; missing: string | null }> {
  const want = offered.find((l) => l.id === asked);
  if (want && want !== offered[0]) {
    try { return { layout: want, files: await load(want), missing: null }; }
    catch (e) { console.error(e); }
  }
  return { layout: offered[0], files: await load(offered[0]), missing: asked === offered[0].id ? null : asked };
}

// --- the link --------------------------------------------------------------------------------------------------

/** The layout a link names: its `l=`; a link that gives a page and no `l=` is of the default layout (every link made
 *  before there were two); null where it names no page, so the reader's own setting holds. */
export function linkLayout(hash: string, search: string): string | null {
  const l = /(?:^#|&)l=([^&]*)/.exec(hash)?.[1];
  if (l !== undefined) return l || MADINAH15.id;
  return /(?:^#|&)p=\d/.test(hash) || new URLSearchParams(search).has("page") ? MADINAH15.id : null;
}
/** Whether a link is of another layout that is offered here: the document is then loaded again on it. */
export const leadsAway = (hash: string, search: string, layout: Layout, offered: readonly Layout[]): boolean => {
  const asks = linkLayout(hash, search);
  return asks !== null && asks !== layout.id && offered.some((l) => l.id === asks);
};
/** The link the reader starts on, applied. Nothing listens for a changed link until the start is over, so one that comes
 *  while the files load or while it is being applied is looked for here. `opened` is the link the layout was chosen by.
 *  False: the link that came is of another layout, and the document has to be loaded again; never for `opened` itself,
 *  whose layout was tried and could not be had (`openLayout`), or it would load again for ever. */
export async function startLink(now: () => string, opened: string, away: (hash: string) => boolean, apply: (hash: string) => Promise<void>): Promise<boolean> {
  for (;;) {
    const hash = now();
    if (hash !== opened && away(hash)) return false;
    await apply(hash);
    if (now() === hash) return true;
  }
}
/** The hash of a reading on `layout`: it says so, but for the default. */
export const withLayout = (hash: string, layout: string): string => (layout === MADINAH15.id ? hash : `${hash}&l=${layout}`);

const SLOT = /^\d+:\d+:\d+$/;
/** The word a link names in place of a page (`at=2:255:1`): written while the layout changes. */
export function linkSlot(hash: string): string | null {
  const at = /(?:^#|&)at=([^&]*)/.exec(hash)?.[1];
  return at !== undefined && SLOT.test(at) ? at : null;
}
/** The hash a change of layout leaves for the next load: the reading's own without its page, naming the word the page
 *  began with and the new layout. */
export function carryHash(hash: string, slot: string | null, layout: string): string {
  const kept = hash.replace(/^#/, "").split("&").filter((p) => p && !/^(p|l|at)=/.test(p));
  if (slot) kept.push(`at=${slot}`);
  return withLayout(`#${kept.join("&")}`, layout);
}

// --- the same words on another layout's pages ------------------------------------------------------------------

/** The reader's saved place: a page of `layout` (absent: saved before there were two), and the word it began with. */
export interface SavedPlace { page: number; layout?: string; slot?: string }
/** The saved place as `layout` may read it: its page only where it was saved on this layout, else the word. */
export function placeIn(saved: SavedPlace, layout: string): { page?: number; slot?: string } {
  if ((saved.layout ?? MADINAH15.id) === layout) return { page: saved.page };
  return typeof saved.slot === "string" && SLOT.test(saved.slot) ? { slot: saved.slot } : {};
}

/** The slots of a page view's words, in reading order. */
export function wordSlots(view: { lines: readonly unknown[] }): string[] {
  const out: string[] = [];
  for (const l of view.lines as { items?: { t: string; slot?: string }[] }[])
    for (const it of l.items ?? []) if (it.t === "word" && it.slot) out.push(it.slot);
  return out;
}

/** Slots in the muṣḥaf's order (sūrah, āyah, word as numbers). */
export function compareSlots(a: string, b: string): number {
  const x = a.split(":").map(Number), y = b.split(":").map(Number);
  return x[0] - y[0] || x[1] - y[1] || x[2] - y[2];
}

/** The page, of `first` to `last`, that holds `slot`: walked to from `guess` (the āyah index's page of its āyah), a page
 *  at a time by the words each page holds (`on`). */
export async function findPage(slot: string, guess: number, first: number, last: number, on: (page: number) => Promise<readonly string[]>): Promise<number> {
  let page = Math.min(last, Math.max(first, guess));
  const seen = new Set<number>();
  while (!seen.has(page)) {
    seen.add(page);
    const words = await on(page);
    if (!words.length) break;
    if (compareSlots(slot, words[0]) < 0 && page > first) page--;
    else if (compareSlots(slot, words[words.length - 1]) > 0 && page < last) page++;
    else break;
  }
  return page;
}
