/** Test helper: a page pack from the repo's build/pack/ (`./mushaf build`). */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { bundleOf, type Bundle, type Pack } from "../src/pack.ts";
import { need, REPO } from "../scripts/node.ts";

export const PACK_HOW = "build the packs with: ./mushaf build (from the repo root)";
/** The packs' folder: build/pack/madinah15, or PACK_DIR's (a scratch build of some ruwāt: `./mushaf build RAWI … --out DIR`,
 *  then PACK_DIR=DIR/pack). */
export const PACK_ROOT = join(process.env.PACK_DIR ?? join(REPO, "build/pack"), "madinah15");
/** A page layout's packs: PACK_ROOT for the default, build/{layout}/pack/{layout} for another. */
export const packRoot = (layout = "madinah15") => (layout === "madinah15" ? PACK_ROOT : join(REPO, "build", layout, "pack", layout));
const bundles = new Map<string, Bundle>();
export function loadPack(rawi: string, page: number, layout?: string): Pack {
  const f = join(need(join(packRoot(layout), rawi), PACK_HOW), `${bundleOf(page)}.json`);
  if (!bundles.has(f)) {
    // (the last few only: a run over every page of all twenty would keep 1,520 of them)
    if (bundles.size >= 100) bundles.delete(bundles.keys().next().value!);
    bundles.set(f, JSON.parse(readFileSync(f, "utf8")));
  }
  return bundles.get(f)!.pages[String(page)];
}
