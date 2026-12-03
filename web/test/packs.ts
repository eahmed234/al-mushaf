/** Test helper: a page pack from the repo's build/pack/ (render/pack.py). */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { bundleOf, type Bundle, type Pack } from "../src/pack.ts";
import { need, REPO } from "../scripts/node.ts";

export const PACK_HOW = "build the packs with: PYTHONPATH=.:../mushaf ../mushaf/.venv/bin/python -m render.pack build --jobs 8 && … -m render.pack vectors";
const bundles = new Map<string, Bundle>();
export function loadPack(rawi: string, page: number): Pack {
  const f = join(need(join(REPO, "build/pack/madinah15", rawi), PACK_HOW), `${bundleOf(page)}.json`);
  if (!bundles.has(f)) bundles.set(f, JSON.parse(readFileSync(f, "utf8")));
  return bundles.get(f)!.pages[String(page)];
}
