/** Test helper: where the madd signs of a page sit, from build/madd_data (`./mushaf build`; the publish holds the reader's own to
 *  it, scripts/shelve.ts), and a page read the way the reader reads it (src/dress.ts). */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { choiceOn, withMadd, withStops, type StopsAsked, type StopsDrawn } from "../src/dress.ts";
import { bundleOf, resolve, type Pack } from "../src/pack.ts";
import type { MaddSide } from "../src/madd.ts";
import type { MaddShown } from "../src/madd_reader.ts";
import type { SignsShown } from "../src/pausesigns.ts";
import type { PageView } from "../src/layout.ts";
import { slimCatalogue, type SlimCatalogue } from "../src/publish.ts";
import { REPO } from "../scripts/node.ts";
import { loadPack, packRoot } from "./packs.ts";

const built = (layout = "madinah15") => join(REPO, "build", ...(layout === "madinah15" ? [] : [layout]), "madd_data", layout);
const options = (rawi: string, layout?: string) => join(packRoot(layout), "../options", `${rawi}.json`);
/** The built madd data of `rawi` is there, and the packs it was made for. */
export const builtMadd = (rawi = "warsh", layout?: string) => existsSync(join(built(layout), rawi)) && existsSync(join(packRoot(layout), rawi)) && existsSync(options(rawi, layout));
export const BUILT_WHY = "no build/madd_data (./mushaf build) or no packs";

/** The files a page of `rawi` is made from: its madd data and pack of those eight pages, and the rāwī's catalogue. */
export const builtFiles = (rawi: string, bundle: string, layout?: string): string[] =>
  [join(built(layout), rawi, `${bundle}.json`), join(packRoot(layout), rawi, `${bundle}.json`), options(rawi, layout)];

const bundles = new Map<string, { alifs: MaddSide["alifs"]; pages: Record<string, Pick<MaddSide, "places">> }>();
/** Where the signs of a page sit. */
export function maddSide(rawi: string, page: number, layout?: string): MaddSide {
  const f = join(built(layout), rawi, `${bundleOf(page)}.json`);
  let b = bundles.get(f);
  if (!b) {
    if (bundles.size >= 100) bundles.delete(bundles.keys().next().value!);   // (as test/packs.ts `loadPack`)
    bundles.set(f, (b = JSON.parse(readFileSync(f, "utf8")) as NonNullable<typeof b>));
  }
  return { alifs: b.alifs, places: b.pages[String(page)].places };
}

const catalogues = new Map<string, SlimCatalogue>();
/** A layout's slim catalogue of the rāwī, made once. */
function catalogueOf(rawi: string, layout?: string): SlimCatalogue {
  const f = options(rawi, layout);
  let c = catalogues.get(f);
  if (!c) catalogues.set(f, (c = slimCatalogue(JSON.parse(readFileSync(f, "utf8")))));
  return c;
}
/** A page as the reader reads it with `choice` (default: the page's own): the pack, the resolved view, the stops drawn in it
 *  (`stops`, with the pause signs shown), and that view with its madd signs. */
export function readerPage(rawi: string, page: number, choice: Record<string, string> = {}, layout?: string,
  stops?: StopsAsked & { signs: SignsShown | null }): { pack: Pack; view: PageView; stops: StopsDrawn | null; madd: MaddShown } {
  const cat = catalogueOf(rawi, layout), pack = loadPack(rawi, page, layout);
  const own = choiceOn(pack, cat, choice).choice, resolved = resolve(pack, own);
  const drawn = stops ? withStops(pack, own, resolved, stops.signs, stops) : null, view = drawn?.view ?? resolved;
  return { pack, view, stops: drawn, madd: withMadd(view, maddSide(rawi, page, layout), drawn) };
}
