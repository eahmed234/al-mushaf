/** Where the reader gets the published readings (src/readings.ts): the one index of all of them, and the files it lists by their
 *  names there. The site's reader reads its own `data/v{schema}/` (same origin); the app's (app.ts) reads the store on the
 *  device, which is filled from the site (store.ts, docs/packs.md). Everything else that is loaded (the font, site.json, the
 *  āyah indexes) is the same. */
import { DATA_SCHEMA, dataPath, waysPath, type DataIndex, type ReadFile } from "./readings.ts";
import { fetchJson, LoadError } from "./load.ts";

export interface DataSource {
  /** Every file it lists can be read. */
  index: DataIndex;
  json: ReadFile;
}

/** A published tree at `folder` (with its slash): its index of this reader's schema, and its files. A file that is missing,
 *  a web page where a file should be, a stall: each is a `LoadError` that names the file (src/load.ts). */
async function treeAt(folder: string): Promise<DataSource> {
  const what = "the index of the readings", index = await fetchJson<DataIndex>(`${folder}index.json`, { what });
  if (index.schema !== DATA_SCHEMA) throw new LoadError("bad", what, `schema ${index.schema}, this reader reads ${DATA_SCHEMA}`);
  return { index, json: (file) => fetchJson(`${folder}${file}`, { what: `the reading file ${file}`, headersMs: 30_000, stallMs: 30_000 }) };
}
/** The deployed site's own, same origin. */
export const webSource = (): Promise<DataSource> => treeAt(`/${dataPath()}`);

let waysOrigin = "";
/** The app's entry says which site the readings beside the twenty are read from (its own origin has none of them: no app build
 *  carries them, and nothing of them is stored). */
export const useWaysOrigin = (origin: string) => { waysOrigin = origin; };
/** The tree of the readings beside the twenty (docs/packs.md): the site's own, or the app's from its site. */
export const waysSource = (): Promise<DataSource> => treeAt(`${waysOrigin}/${waysPath()}`);

let opener: () => Promise<DataSource> = webSource;
/** The app's entry (app.ts) says how the readings are opened before it loads the reader; without that they are the site's. */
export const useSource = (open: () => Promise<DataSource>) => { opener = open; };
export const openSource = () => opener();
