/** Test helper: a small made-up `data/v{schema}/` that is what its index says (scripts/data_tree.ts), for the tests of what refuses a
 *  spoilt one. Its files hold nothing a reader could read. */
import { rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { DATA_SCHEMA, dataPath, waysPath, type DataIndex } from "../src/readings.ts";
import { BESIDE } from "../scripts/beside.ts";
import { put } from "../scripts/data_tree.ts";
import { LAYOUTS } from "../scripts/site_files.ts";

/** Writes it under `root`, in place of what is there; gives its folder and its index. `beside`: the tree of the readings
 *  beside the twenty instead. */
export function smallTree(root: string, beside = false): { dir: string; index: DataIndex } {
  const dir = join(root, beside ? waysPath() : dataPath()), ruwat = beside ? BESIDE.map((b) => b.id) : Array.from({ length: 20 }, (_, i) => `r${i}`);
  rmSync(join(root, "data"), { recursive: true, force: true });
  const file = (stem: string) => put(dir, stem, JSON.stringify({ stem }));
  const index: DataIndex = {
    schema: DATA_SCHEMA, font: "f", ruku: {}, alifs: {}, ruwat: Object.fromEntries(ruwat.map((r) => [r, { ayah_count: "kufi", signs: null }])),
    ...(beside ? { readings: structuredClone([...BESIDE]) } : {}),
    parts: [0, 1].map((i) => ({ words: 9, text: file(`text/0${i}`), stop: file(`stop/0${i}`) })),
    layouts: Object.fromEntries(LAYOUTS.map((id) => [id, {
      pages: ([[1, 32], [33, 40]] as [number, number][]).map((pages) => ({ ...file(`pages/${id}/0${String(pages[0]).padStart(2, "0")}`), pages })),
      options: Object.fromEntries(ruwat.map((r) => [r, file(`options/${id}/${r}`)])),
    }])),
    more: { shawahid: file("more/shawahid"), search: file("more/search") },
  };
  writeFileSync(join(dir, "index.json"), JSON.stringify(index));
  return { dir, index };
}
