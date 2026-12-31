/** Test helper: a built page view as the reader draws it (src/dress.ts), the words beside it out of its pack. */
import { dress, type Dressing } from "../src/dress.ts";
import type { PageView } from "../src/layout.ts";
import { table as print } from "../src/pause_print16.ts";
import { table } from "../src/pause_table.ts";
import { loadPack } from "./packs.ts";

/** The words beside a page (its pack's `before` and `after`). */
export function besideOf(v: Pick<PageView, "rawi" | "page">, layout = "madinah15"): { before?: string; after?: string } {
  const { before, after } = loadPack(v.rawi, v.page!, layout);
  return { before, after };
}

/** A built view in the Madinah script with the Indo-Pak pause signs' table. */
export const withTable = (v: PageView, layout = "madinah15"): PageView => dress({ pack: {}, view: v }, { layout, script: "madinah", pauses: table, print: null });

/** The reader's settings for a layout in the IndoPak script with the app's own pause signs, which on the 16 lines are that
 *  print's. */
export const indopakOn = (layout = "madinah15"): Dressing => ({ layout, script: "indopak", pauses: null, print });

/** A built view in the IndoPak script, as the reader writes it on that layout: by `d`'s settings. No madd signs are put in
 *  (the views are the engine's; the signs have their own checks). */
export const inIndopak = (v: PageView, layout = "madinah15", d: Dressing = indopakOn(layout)): PageView =>
  dress({ pack: besideOf(v, layout), view: v }, d);
