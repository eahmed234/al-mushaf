/**
 * The page as the reader draws it, from Node: the published readings and fonts of web/public/ (`npm run assets`), read,
 * dressed (src/dress.ts) and set as the reader does. The landing page's pictures (landing.ts) and the words of /decisions/
 * (decisions_words.ts) are drawn through here. Apart from node.ts, which the checks of the packs import: what draws a page
 * there would be part of their code, and a change to it would have them run again (test/corpus.ts).
 */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { dress, layoutOptions, withMadd, type Dressing } from "../src/dress.ts";
import { textWidth, type Script } from "../src/edition.ts";
import { fitMadina, LINE_PITCH } from "../src/justify.ts";
import { catalogueLabeller } from "../src/labels.ts";
import type { PageView } from "../src/layout.ts";
import type { Pack } from "../src/pack.ts";
import { table as print16 } from "../src/pause_print16.ts";
import { table as pauses13 } from "../src/pause_table.ts";
import type { SlimCatalogue } from "../src/publish.ts";
import type { PageData } from "../src/readings.ts";
import { layoutSpaced, readerGeometry } from "../src/setting.ts";
import { INDOPAK, MADINA, Shaper } from "../src/shape.ts";
import { SLICE_STYLE, type Style } from "../src/style.ts";
import { publishedReadings } from "./node.ts";

export const PUB = fileURLToPath(new URL("../public/", import.meta.url));

/** The page as the reader draws it by day, the sūrah header in ink lines on the page's white. */
export const STYLE: Style = { ...SLICE_STYLE, lineNumbers: null, header: { ...SLICE_STYLE.header, rule: SLICE_STYLE.ink, ground: "#ffffff", panel: "#ffffff" } };

export interface Rawi { id: string; full: string; label: string; ar: string; qari: string; qariEn: string }
interface Site { ruwat: Rawi[]; surahs: { n: number; name: string; en: string }[]; layouts: { id: string; base: string; first: number; last: number; rows: number }[] }

/** A file of web/public/ that must be there: its path. */
export const need = (path: string): string => {
  const f = join(PUB, path);
  if (!existsSync(f)) throw new Error(`web/public/${path} is missing: run npm run assets first`);
  return f;
};
export const site = (): Site => JSON.parse(readFileSync(need("site.json"), "utf8")) as Site;

export const catalogueOf = (rawi: string, layout = "madinah15"): Promise<SlimCatalogue> => publishedReadings(layout).catalogue<SlimCatalogue>(rawi);
async function pageOf(rawi: string, page: number, layout: string): Promise<PageData> {
  const p = await publishedReadings(layout).page(rawi, page);
  if (!p) throw new Error(`no published page ${page} of ${rawi} (${layout})`);
  return p;
}
export const packOf = async (rawi: string, page: number, layout = "madinah15"): Promise<Pack> => (await pageOf(rawi, page, layout)).pack;

/** The reader's two shapers, by script, of the published fonts. */
export const SHAPERS: Readonly<Record<Script, Shaper>> = {
  madinah: await Shaper.load(readFileSync(need("hb-madina.otf")), MADINA), indopak: await Shaper.load(readFileSync(need("indopak.otf")), INDOPAK) };

/** The draw list of `view`, a resolved view of `pack`'s page (or that page with a stop drawn), dressed as the reader's is
 *  (src/dress.ts), and `written`, the view so dressed. In the IndoPak script the 13 and the 15 lines have the Indo-Pak pause signs; the 16 have their print's in either. */
export async function drawn(rawi: string, pack: Pack, view: PageView, layout = "madinah15", style: Style = STYLE, marks = true, script: Script = "madinah") {
  const shaper = SHAPERS[script];
  const cat = await catalogueOf(rawi, layout), madd = withMadd(view, (await pageOf(rawi, pack.page, layout)).side);
  const settings: Dressing = { layout, script, pauses: script === "indopak" && (layout === "indopak13" || layout === "indopak15") ? pauses13 : null, print: print16 };
  const written = dress({ pack, madd }, settings);
  const l = site().layouts.find((x) => x.id === layout)!;
  const geometry = readerGeometry(shaper.upem, textWidth(layout), LINE_PITCH, l.rows);
  const dl = layoutSpaced(shaper, written, { style, geometry, marks, label: catalogueLabeller(cat), legend: false, ...layoutOptions(madd, settings), fitLine: fitMadina });
  return { dl, shaper, written };
}
