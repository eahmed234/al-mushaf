/** Test helper: the madd data as the site serves it, made from build/madd_data (`./mushaf build`) with the
 *  publish's own tree (scripts/madd_contract.ts), and a page read the way the reader reads it (src/madd_reader.ts). */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { PACK_SCHEMA, bundleOf, pageChoice, resolve, type Pack } from "../src/pack.ts";
import { MaddData, type FetchJson } from "../src/madd_data.ts";
import { readMadd, type MaddShown } from "../src/madd_reader.ts";
import type { PageView } from "../src/layout.ts";
import { slimCatalogue, type SlimCatalogue } from "../src/publish.ts";
import { wholeChoice } from "../src/options.ts";
import { maddTree } from "../scripts/madd_contract.ts";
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

/** What the site serves for the bundles holding `pages` of `rawi`: `get` is `MaddData`'s fetch, and `hits` the paths asked. */
export function servedMadd(rawi: string, pages: number[], tweak: (key: string, text: string) => string = (_, t) => t, layout = "madinah15"): { get: FetchJson; hits: string[] } {
  const texts: Record<string, string> = {};
  for (const p of pages) { const name = bundleOf(p); texts[`${rawi}/${name}`] = tweak(`${rawi}/${name}`, readFileSync(join(built(layout), rawi, `${name}.json`), "utf8")); }
  const t = maddTree(layout, PACK_SCHEMA, texts), hits: string[] = [];
  const get: FetchJson = async (path) => {
    hits.push(path);
    if (path === "madd/v1/index.json") return structuredClone(t.index);
    const f = t.files.get(path.replace("madd/v1/", ""));
    if (f === undefined) throw new Error(`${path}: HTTP 404`);
    return JSON.parse(f);
  };
  return { get, hits };
}

const catalogues = new Map<string, SlimCatalogue>();
/** A layout's slim catalogue of the rāwī, made once. */
function catalogueOf(rawi: string, layout?: string): SlimCatalogue {
  const f = options(rawi, layout);
  let c = catalogues.get(f);
  if (!c) catalogues.set(f, (c = slimCatalogue(JSON.parse(readFileSync(f, "utf8")))));
  return c;
}
/** A page as the reader reads it with `choice` (default: the page's own): the pack, the resolved view, and what the madd
 *  path made of it (`readMadd`, the one the reader calls). */
export async function readerPage(data: MaddData, rawi: string, page: number, on = true, choice: Record<string, string> = {}, layout?: string, stops: (pack: Pack, view: PageView, choice: Record<string, string>) => PageView = (_, view) => view): Promise<{ pack: Pack; view: PageView; madd: MaddShown }> {
  const cat = catalogueOf(rawi, layout);
  const pack = loadPack(rawi, page, layout);
  const own = pageChoice(pack, wholeChoice(cat, choice)).choice, view = stops(pack, resolve(pack, own), own);
  return { pack, view, madd: await readMadd(data, pack, view, on) };
}
