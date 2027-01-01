/** After a choice, the words of a page that now read otherwise (or a word gone to), marked for a moment in the look of "Highlight what my
 *  choices change" (docs/render.md). Pure: the reader keeps what each page read before the press (src/reader/flash.ts)
 *  and draws the boxes. */
import { changedSlots } from "./pack.ts";
import { wordSlots } from "./edition.ts";
import type { PageView } from "./layout.ts";

/** How long the marks stay, ms; the last part of it is the fade (app.css `rect.flash`). */
export const FLASH_MS = 1200;

export interface Flash {
  /** Each page as it read before the press, by `flashKey`. */
  was: ReadonlyMap<string, PageView>;
  /** Instead: the words to mark whatever they read, on whichever page has them. */
  only?: ReadonlySet<string>;
  /** When the marks were first drawn; null till then. */
  at: number | null;
}
export const flashKey = (rawi: string, page: number): string => `${rawi}:${page}`;

const NONE: ReadonlySet<string> = new Set();
/** The words `view` reads otherwise than before the press, while the mark lasts, and how far into it `now` is. */
export function flashed(flash: Flash | null, key: string, view: PageView, now: number): { slots: ReadonlySet<string>; since: number } {
  const was = flash?.was.get(key), since = flash?.at == null ? 0 : now - flash.at;
  if (!flash || since >= FLASH_MS) return { slots: NONE, since };
  if (flash.only) return { slots: new Set(wordSlots(view).filter((s) => flash.only!.has(s))), since };
  return { slots: was && was !== view ? changedSlots(was, view) : NONE, since };
}
