/** After a choice: the words of a page that now read otherwise, marked for a moment in the look of "Highlight what my
 *  choices change" (docs/render.md). Pure: the reader keeps what each page read before the press (src/reader/flash.ts)
 *  and draws the boxes. */
import { changedSlots } from "./pack.ts";
import type { PageView } from "./layout.ts";

/** How long the marks stay, ms; the last part of it is the fade (app.css `rect.flash`). */
export const FLASH_MS = 1200;

export interface Flash {
  /** Each page as it read before the press, by `flashKey`. */
  was: ReadonlyMap<string, PageView>;
  /** When the marks were first drawn; null till then. */
  at: number | null;
}
export const flashKey = (rawi: string, page: number): string => `${rawi}:${page}`;

const NONE: ReadonlySet<string> = new Set();
/** The words `view` reads otherwise than before the press, while the mark lasts, and how far into it `now` is. */
export function flashed(flash: Flash | null, key: string, view: PageView, now: number): { slots: ReadonlySet<string>; since: number } {
  const was = flash?.was.get(key), since = flash?.at == null ? 0 : now - flash.at;
  return { slots: was && was !== view && since < FLASH_MS ? changedSlots(was, view) : NONE, since };
}
