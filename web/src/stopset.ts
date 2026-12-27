/**
 * The stops a page is drawn with unasked (the Settings tab's "Stops"): none, each āyah's end, or each pause sign that allows a
 * stop as well. Here: the values of the setting, what each sign allows, and the words of a page it gives. How they are drawn
 * is src/stops.ts `composed`. No DOM.
 */
import type { PageView } from "./layout.ts";
import type { Pack } from "./pack.ts";
import type { StopOn, StopPage, StopRow } from "./stops.ts";

/** `joined`: each word as it is read into the next, as the pages always were; `ends`: a stop on each āyah's last word by the
 *  rāwī's count; `signs`: and on each word with a sign that allows one (`allowsStop`), of the set of signs shown; `firm`: the
 *  same without the light signs (`LIGHT`). */
export type StopSet = "joined" | "ends" | "firm" | "signs";
/** What the reader picks: one of three, and with `signs` whether the light ones count (`light`). */
export type StopChoice = Exclude<StopSet, "firm">;
export const STOP_CHOICES: readonly StopChoice[] = ["joined", "ends", "signs"];
export const DEFAULT_STOPS: StopChoice = "joined";
/** Every set, for what is measured by one (scripts/madd_collisions.ts). */
export const STOP_SETS: readonly StopSet[] = ["joined", "ends", "firm", "signs"];
/** The set a reader's choice gives. */
export const stopSet = (s: { stops: StopChoice; light: boolean }): StopSet => (s.stops === "signs" && !s.light ? "firm" : s.stops);

/**
 * The signs that allow a stop. Of the Madinah print's: م, قلى, ج and صلى; not لا (the Aseem print, p. 608; al-Ḥamad,
 * sharḥ al-Jazariyyah 572). Of the Indo-Pak print's: م, ط, ج, and ز, a stop for which there is a reason though joining is
 * better (al-Qāriʾ, Qawāʿid al-tajwīd 114); قف (Daryān, al-Tabyīn 565); ق, "some said to stop" (Sulaymān, Durūs al-tajwīd
 * 33); صلى; and ص, for one whose breath runs out, who then goes on without going back (al-Ṭayyār, al-Muḥarrar 274; the
 * maintainer, 2026-12-24). Not سكتة and وقفة, which keep the breath (Sulaymān 33), nor the small ٥, a mark of another count.
 */
const FIRM = /[\u06d8\u06d7\u06da\u0615\u08de]/u;
/** Of those, the ones that allow a stop but do not lean to it: صلى (both prints), ز, ق and ص. The reader may leave them out (the
 *  maintainer, 2026-12-24). */
const LIGHT = /[\u06d6\u0617\u08d7\u08d5]/u;
/** The three dots, two places of which the reader stops at one (the Aseem print, p. 608; al-Qāriʾ 115). */
const ONE_OF_TWO = "\u06db";
/** Whether these signs allow a stop. Where several stand together one that does is enough, but with the three dots none is:
 *  which of the two places to stop at is the reader's to say (Stop here). `light`: whether the light signs count. */
export const allowsStop = (pause: { mark: string } | null | undefined, light = true): boolean =>
  !!pause && !pause.mark.includes(ONE_OF_TWO) && (FIRM.test(pause.mark) || (light && LIGHT.test(pause.mark)));
/** Whether a set puts a stop on a word with these signs. */
const stopsAt = (set: StopSet, pause: { mark: string } | null | undefined) => (set === "signs" || set === "firm") && allowsStop(pause, set === "signs");

/** The words of a page the setting puts a stop on, in reading order. `view`: with the signs that are shown in place
 *  (src/pausesigns.ts). An āyah's end is one whatever sign is over its circle. */
export function stopWords(view: Pick<PageView, "lines">, set: StopSet): string[] {
  const out: string[] = [];
  let last: string | null = null;
  const put = (slot: string | null) => { if (slot !== null && out[out.length - 1] !== slot) out.push(slot); };
  if (set !== "joined") for (const l of view.lines) if (l.type === "text") for (const it of l.items) {
    if (it.t === "word") { last = it.slot; if (stopsAt(set, it.pause)) put(last); }
    else if (it.t === "ayah") put(last);
  }
  return out;
}

/** A stop by its default form. */
const byDefault = (slot: string, row: StopRow | null): StopOn => ({ slot, row, form: row?.d ?? 0, start: 0, value: 0 });
/** The setting's stops on a page, for `composed`: that on the word before it first. `view` as in `stopWords`, `signs` as in
 *  `stopBefore`; `as`: the way a word of the page is stopped on. */
export function stopsOf(pack: Pack, view: Pick<PageView, "lines">, rows: StopPage, set: StopSet, signs?: { mark: string } | null, as: typeof byDefault = byDefault): StopOn[] {
  const own = stopWords(view, set).map((slot) => as(slot, rows.stops[slot] ?? null));
  return rows.b && stopBefore((pack as { before?: string }).before, signs, set) ? [byDefault(...rows.b), ...own] : own;
}

const SIGNS = /[\u06d6-\u06db]/gu;
/** Whether the setting puts a stop on the word before the page: `before`, a pack's, is absent where an āyah ends there;
 *  `signs`: its signs, where they are not its own (src/pausesigns.ts `signsBefore`; null: none). */
export function stopBefore(before: string | undefined, signs: { mark: string } | null | undefined, set: StopSet): boolean {
  if (set === "joined") return false;
  if (before === undefined) return true;
  return stopsAt(set, signs === undefined ? { mark: before.match(SIGNS)?.join("") ?? "" } : signs);
}
