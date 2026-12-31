/** What the units that draw pages share: the page views, and the fonts a worker (or the test process) holds. */
import { createHash } from "node:crypto";
import { readdirSync } from "node:fs";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH } from "../../src/justify.ts";
import { readerGeometry } from "../../src/setting.ts";
import { rawiOf } from "../../src/ruwat.ts";
import type { Shaper } from "../../src/shape.ts";
import { fontBytes, loadIndopak, loadShaper, need, VIEWS } from "../../scripts/node.ts";
import { pageFits, type ViewCtx } from "../fits.ts";

let viewCtx: ViewCtx | undefined;
export async function initCtx(): Promise<void> {
  if (viewCtx) return;
  const shaper = await loadShaper();
  shaper.placed = new Map();
  viewCtx = { shaper, geom: readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH), fontSha: createHash("sha256").update(fontBytes()).digest("hex") };
}
export const ctx = (): ViewCtx => viewCtx ?? (() => { throw new Error("corpus: the unit's init() has not run"); })();

let indopakShaper: Shaper | undefined;
/** The IndoPak font, its placed words kept (src/shape.ts `placed`). */
export async function initIndopak(): Promise<Shaper> {
  if (!indopakShaper) {
    indopakShaper = await loadIndopak();
    indopakShaper.placed = new Map();
  }
  return indopakShaper;
}
/** The font of each script. */
export async function initBoth(): Promise<void> {
  await initCtx();
  await initIndopak();
}
export const indopak = (): Shaper => indopakShaper ?? (() => { throw new Error("corpus: the unit's init() has not run"); })();

/** The page views' folder (a test may point WEB_CORPUS_VIEWS at a folder of its own). */
export const viewsDir = () => process.env.WEB_CORPUS_VIEWS ?? VIEWS;
export const stems = (dir: string, how: string): string[] =>
  readdirSync(need(dir, how)).flatMap((f) => (/^(.+)_p(\d{3})\.json$/.test(f) ? [f.slice(0, -5)] : [])).sort();

/** The fits of the pages a worker draws again (madd's choices, the sajdah counts), by font, layout and page. */
export const fitsOf = pageFits();
/** A reading beside the twenty (its id has a hyphen: src/ruwat.ts). Where the twenty's pages are sampled or shared out, it
 *  takes no place among them, so that theirs stay what they were. */
export const beside = (rawi: string) => rawiOf(rawi) !== rawi;
/** The page of a view's id, `hafs_p003`. */
export const pageOf = (id: string) => id.slice(-3);
/** Those ids by their pages, the rāwīs of a page together. */
export const byPage = (ids: string[]): string[] => ids.sort((a, b) => +pageOf(a) - +pageOf(b));
