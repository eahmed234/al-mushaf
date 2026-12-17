/** Test helper: a page pack from the repo's build/pack/ (render/pack.py). */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { bundleOf, type Bundle, type Pack } from "../src/pack.ts";
import { need, REPO } from "../scripts/node.ts";

export const PACK_HOW = "build the packs with: .venv/bin/python -m render.pack build --jobs 8 && … -m render.pack vectors";
/** The packs' folder: build/pack/madinah15, or PACK_DIR's (a scratch build, `render.pack build --out DIR`). */
export const PACK_ROOT = join(process.env.PACK_DIR ?? join(REPO, "build/pack"), "madinah15");
const bundles = new Map<string, Bundle>();
export function loadPack(rawi: string, page: number): Pack {
  const f = join(need(join(PACK_ROOT, rawi), PACK_HOW), `${bundleOf(page)}.json`);
  if (!bundles.has(f)) bundles.set(f, JSON.parse(readFileSync(f, "utf8")));
  return bundles.get(f)!.pages[String(page)];
}
