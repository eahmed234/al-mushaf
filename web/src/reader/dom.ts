/** The reader's elements, and what needs no more than them. */
import { RUKU_COL } from "../layout.ts";
import { PHONE } from "../screen.ts";
import { isArabic } from "../i18n.ts";

export const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
export const rawiSel = $<HTMLSelectElement>("rawi"), pageIn = $<HTMLInputElement>("page");
export const prev = $<HTMLButtonElement>("prev"), next = $<HTMLButtonElement>("next"), pageInfo = $("pageinfo");
/** Whether an element's focus is to be shown: the keys', and not one the reader moved after a finger's press
 *  (`data-touch`, src/reader/keys.ts). */
export const seen = (el: Element) => !document.documentElement.hasAttribute("data-touch") && el.matches(":focus-visible");
export const marks = $<HTMLInputElement>("marks"), painter = $<HTMLSelectElement>("painter");
export const rukuBox = $<HTMLInputElement>("ruku");
export const fitSel = $<HTMLSelectElement>("fit"), hlBox = $<HTMLInputElement>("highlight"), copyBtn = $<HTMLButtonElement>("copy");
export const stats = $("stats"), main = $("pages"), notices = $("notices"), panel = $("panel"), panelBody = $("panel-body");
export const card = $("card"), errorBox = $("error");
export const optBtn = $<HTMLButtonElement>("options-open"), gotoBtn = $<HTMLButtonElement>("goto-open"), rawiBtn = $<HTMLButtonElement>("rawi-open");
export const tourEl = $("tour"), keyEl = $("key"), gotoEl = $("goto"), marginEl = $("margin"), drawer = $("drawer"), reader = main.parentElement!;
export const linkNote = $("linknote"), editionNote = $("editionnote"), live = $("live");
/** A note come up over the foot line (and the Settings tab's own copy of it) is said here, once: the notes themselves are
 *  shown and hidden, which a screen reader does not reliably hear. */
export const noteLive = $("note-live");
export const cmpBtn = $<HTMLButtonElement>("cmp-open"), cmpDone = $<HTMLButtonElement>("cmp-done"), cmpA = $<HTMLButtonElement>("cmp-a"), cmpB = $<HTMLButtonElement>("cmp-b");
/** `?dev`: the margin line numbers, the timing line, the Painter choice, the slot range in the heading, an error's stack. */
export const DEV = new URLSearchParams(location.search).has("dev");
/** A phone: the page alone, the bars summoned by a tap (src/screen.ts). */
export const phone = () => matchMedia(PHONE).matches;
const icon = (d: string) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`;
export const CLOSE_ICON = icon("M6 6l12 12M18 6L6 18");
/** A line of text, running as Arabic does, with a bar at its end (Stop here) and running on without it (Read on). */
export const READ_ON_ICON = icon("M21 12H3");
export const STOP_ICON = icon("M21 12H8M4 7v10"), MARK_ICON = icon("M7 4h10v16l-5-4-5 4z"), SHARE_ICON = icon("M12 15V4M8 8l4-4 4 4M5 13v6h14v-6"),
  FLAG_ICON = icon("M6 21V4h11l-2 4 2 4H6");

/** The outer margin for the rukūʿ marks, px on the 1040 px page (about the scan's proportion: its margin column is
 *  some 4% of the page's width, with the stack's own white beside it). */
export const RUKU_MARGIN = RUKU_COL;

/** An arrow key as a control laid out in the interface's direction takes it: right to left, ← is onward. The page's own
 *  arrows (a turn) are the muṣḥaf's in both. */
export const across = (key: string) => (!isArabic() ? key : key === "ArrowLeft" ? "ArrowRight" : key === "ArrowRight" ? "ArrowLeft" : key);
