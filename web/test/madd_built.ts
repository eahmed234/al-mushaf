/** Test helper: the madd data as the site serves it, made from build/madd_data (render.madd_data build) with the
 *  publish's own tree (scripts/madd_contract.ts), and a page read the way the reader reads it (src/madd_reader.ts). */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { PACK_SCHEMA, bundleOf, pageChoice, resolve, type Pack } from "../src/pack.ts";
import { MaddData, type FetchJson } from "../src/madd_data.ts";
import { readMadd, type MaddShown } from "../src/madd_reader.ts";
import type { PageView } from "../src/layout.ts";
import { slimCatalogue } from "../src/publish.ts";
import { wholeChoice } from "../src/options.ts";
import { maddTree } from "../scripts/madd_contract.ts";
import { REPO } from "../scripts/node.ts";
import { loadPack, PACK_ROOT } from "./packs.ts";

const BUILT = join(REPO, "build/madd_data/madinah15");
/** The built madd data of `rawi` is there, and the packs it was made for. */
export const builtMadd = (rawi = "warsh") => existsSync(join(BUILT, rawi)) && existsSync(join(PACK_ROOT, rawi)) && existsSync(join(REPO, "build/pack/options", `${rawi}.json`));
export const BUILT_WHY = "no build/madd_data (python -m render.madd_data build) or no packs";

/** What the site serves for the bundles holding `pages` of `rawi`: `get` is `MaddData`'s fetch, and `hits` the paths asked. */
export function servedMadd(rawi: string, pages: number[], tweak: (key: string, text: string) => string = (_, t) => t): { get: FetchJson; hits: string[] } {
  const texts: Record<string, string> = {};
  for (const p of pages) { const name = bundleOf(p); texts[`${rawi}/${name}`] = tweak(`${rawi}/${name}`, readFileSync(join(BUILT, rawi, `${name}.json`), "utf8")); }
  const t = maddTree("madinah15", PACK_SCHEMA, texts), hits: string[] = [];
  const get: FetchJson = async (path) => {
    hits.push(path);
    if (path === "madd/v1/index.json") return structuredClone(t.index);
    const f = t.files.get(path.replace("madd/v1/", ""));
    if (f === undefined) throw new Error(`${path}: HTTP 404`);
    return JSON.parse(f);
  };
  return { get, hits };
}

/** A page as the reader reads it with `choice` (default: the page's own): the pack, the resolved view, and what the madd
 *  path made of it (`readMadd`, the one the reader calls). */
export async function readerPage(data: MaddData, rawi: string, page: number, on = true, choice: Record<string, string> = {}): Promise<{ pack: Pack; view: PageView; madd: MaddShown }> {
  const cat = slimCatalogue(JSON.parse(readFileSync(join(REPO, "build/pack/options", `${rawi}.json`), "utf8")));
  const pack = loadPack(rawi, page);
  const view = resolve(pack, pageChoice(pack, wholeChoice(cat, choice)).choice);
  return { pack, view, madd: await readMadd(data, pack, view, on) };
}
