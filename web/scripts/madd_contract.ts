/**
 * The madd data as published (docs/packs.md "Madd data"; engine/src/madd_data.rs): `madd/v{MADD_SCHEMA}/` beside the packs,
 * its own index and files named by their sha256, as the stop data's are (scripts/stop_contract.ts).
 *
 *   madd/v1/index.json                                {schema, layout, pack, bundles: {"rawi/pAAA-BBB": {file, sha256, bytes, pages}}}
 *   madd/v1/madinah15/{rawi}/{bundle}.{sha16}.json    a rāwī's places for 8 pages (src/madd_data.ts `MaddBundle`)
 *
 * A bundle is published only beside the pack bundle it was made against: it holds a page for every page of the pack
 * bundle and none besides, and each page's `base` is the hash of the published pack page's view (src/stops.ts
 * `baseHash`), else the publish fails (`maddBaseProblems`).
 */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { MADD_SCHEMA, type MaddIndex } from "../src/madd_data.ts";
import { named } from "./pack_contract.ts";
import { baseProblems, stopTreeProblems } from "./stop_contract.ts";

/** What is wrong between a madd bundle and the published pack bundle of the same rāwī and pages: a page with no pack
 *  page, a pack page with no madd page, or a `base` that is not the pack page view's hash (made against another build). */
export function maddBaseProblems(madd: any, pack: any, where: string): string[] {
  const out = baseProblems(madd, pack, where);
  if (pack) for (const p of Object.keys(pack.pages)) if (!madd.pages[p]) out.push(`${where} page ${p}: in the pack bundle, not in the madd data`);
  return out;
}

/** The tree under `madd/v{MADD_SCHEMA}/`: the published bundles (`{"rawi/pAAA-BBB": text}`) named by content, and the
 *  index. Fails if a bundle's schema is not MADD_SCHEMA or it was made for other pack files than the ones published. `parse`:
 *  as in `packTree`. */
export function maddTree(layout: string, packSchema: number, bundles: Record<string, string>, parse: (text: string) => any = JSON.parse): { index: MaddIndex; files: Map<string, string> } {
  const index: MaddIndex = { schema: MADD_SCHEMA, layout, pack: packSchema, bundles: {} };
  const files = new Map<string, string>();
  for (const key of Object.keys(bundles).sort()) {
    const text = bundles[key];
    const b = parse(text);
    if (b.schema !== MADD_SCHEMA) throw new Error(`madd bundle ${key}: schema ${b.schema}, publishing ${MADD_SCHEMA}`);
    if (b.pack !== packSchema) throw new Error(`madd bundle ${key}: made against pack schema ${b.pack}, publishing ${packSchema}`);
    if (b.layout !== layout) throw new Error(`madd bundle ${key}: of ${b.layout}, publishing ${layout}`);
    const pages = Object.keys(b.pages).map(Number).sort((x, y) => x - y);
    const f = named(`${layout}/${key}`, text);
    index.bundles[key] = { ...f, pages: [pages[0], pages[pages.length - 1]] };
    files.set(f.file, text);
  }
  return { index, files };
}

/** What is wrong with a published `madd/v{N}/` folder: the index's schema not N, a listed file missing or not its
 *  bytes and sha256 or not named by it, a bundle whose rāwī, name or schema differ from its entry, a file the index
 *  does not list, an index entry whose pages are not the file's. `rawi`: of the listed files only that rāwī's are read, as
 *  in `packTreeProblems`. */
export function maddTreeProblems(dir: string, rawi?: string): string[] {
  if (!/(?:^|[\\/])v\d+[\\/]?$/.test(dir)) return [`${dir}: not a madd/v{schema} folder`];
  const out = stopTreeProblems(dir, rawi);   // (the same index and the same file rules)
  const idx = join(dir, "index.json");
  if (!existsSync(idx)) return out;
  const index: MaddIndex = JSON.parse(readFileSync(idx, "utf8"));
  for (const [key, e] of Object.entries(index.bundles)) {
    if (rawi !== undefined && key.split("/")[0] !== rawi) continue;
    const f = join(dir, e.file);
    if (!existsSync(f)) continue;
    const b = JSON.parse(readFileSync(f, "utf8"));
    const pages = Object.keys(b.pages).map(Number).sort((x, y) => x - y);
    if (pages[0] !== e.pages[0] || pages[pages.length - 1] !== e.pages[1]) out.push(`${key}: the index says pages ${e.pages.join("-")}, the file has ${pages[0]}-${pages[pages.length - 1]}`);
    if (b.pack !== index.pack) out.push(`${key}: made against pack schema ${b.pack}, the index says ${index.pack}`);
  }
  return out;
}

/** Cloudflare Pages `_headers` lines for the madd files: named by content, cached for good; the index is left to the
 *  default (revalidated). `base`: the layout's prefix (site_files.ts `baseOf`). */
export function maddHeaders(layout: string, base = ""): string {
  return `${base}/madd/v${MADD_SCHEMA}/${layout}/*\n  Cache-Control: public, max-age=31536000, immutable\n`;
}
