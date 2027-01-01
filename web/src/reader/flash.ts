/** The marks a choice leaves for a moment (src/flash.ts): held from the press, drawn with the page, taken off its drawing
 *  without drawing it again. */
import { FLASH_MS, flashKey, flashed, type Flash } from "../flash.ts";
import type { Reading } from "./types.ts";
import { state } from "./state.ts";

const partsOf = (r: Reading): Reading[] => r.parts ?? [r];

/** A choice is about to be made: what the pages on screen read now, for the draw that follows it. */
export function holdFlash(): void {
  state.flash = { was: new Map(state.current.flatMap(partsOf).map((r) => [flashKey(r.rawi, r.page), r.view])), at: null };
}
/** These words are to be marked for a moment as their page is drawn, whatever they read. */
export function holdSlots(slots: readonly string[]): void {
  state.flash = { was: new Map(), at: null, only: new Set(slots) };
}
/** The marks are over. */
function end(flash: Flash): void {
  if (state.flash !== flash) return;
  state.flash = null;
  for (const el of document.querySelectorAll("rect.flash")) el.remove();
}
/** The words of a reading to mark as it is drawn, and how far the fade has got (ms). The first that are drawn start it. */
export function flashOf(r: Reading): { slots: ReadonlySet<string>; since: number } {
  const flash = state.flash, now = performance.now();
  const all = partsOf(r).map((x) => flashed(flash, flashKey(x.rawi, x.page), x.view, now));
  const slots = new Set(all.flatMap((x) => [...x.slots]));
  if (flash && flash.at === null && slots.size) {
    flash.at = now;
    setTimeout(() => end(flash), FLASH_MS);
  }
  return { slots, since: all[0]?.since ?? 0 };
}
