/** Where the demo gets its reading packs: the index and the files it lists, by index-relative name. The web demo's
 *  source reads the site's own `pack/v{schema}/` (same origin); the app's (app.ts) reads the pack store, which is
 *  filled from the site (store.ts, docs/packs.md). Everything else the demo loads (the font, site.json) is the same. */
import { packIndexPath, PACK_SCHEMA, type PackIndex } from "./pack.ts";
import { fetchJson } from "./load.ts";

export interface PackSource {
  /** Lists the bundles and catalogues; every file it lists can be read. */
  index: PackIndex;
  json<T>(file: string): Promise<T>;
}

/** The deployed site's own packs, same origin: what the demo has always done. `base`: the folder of a layout other than the
 *  default (src/edition.ts). A file that is missing, a web page where a file should be, a stall: each is a `LoadError` that
 *  names the file (src/load.ts). */
export async function webSource(base = ""): Promise<PackSource> {
  const index = await fetchJson<PackIndex>(`${base}/${packIndexPath()}`, { what: "the pack index" });
  return {
    index,
    json: (file) => fetchJson(`${base}/pack/v${PACK_SCHEMA}/${file}`, { what: `the reading file ${file}`, headersMs: 30_000, stallMs: 30_000 }),
  };
}

let opener: (base: string) => Promise<PackSource> = webSource;
/** The app's entry (app.ts) says how a layout's packs are opened before it loads the demo; without that they are the site's. */
export const usePackSource = (open: (base: string) => Promise<PackSource>) => { opener = open; };
/** The packs of the layout under `base` ("" for the default). */
export const packSource = (base = "") => opener(base);

/** The verses of the rulings (src/shawahid.ts), by the file's path in site.json: the site's own, unless the app's entry has a
 *  newer one. */
let verses = (file: string): Promise<unknown> => fetchJson("/" + file, { what: "the verses of the rulings" });
export const useVerses = (newer: (file: string) => Promise<unknown>) => { const own = verses; verses = async (file) => await newer(file) ?? own(file); };
export const readVerses = (file: string) => verses(file);
