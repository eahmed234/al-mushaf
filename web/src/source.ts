/** Where the demo gets its reading packs: the index and the files it lists, by index-relative name. The web demo's
 *  source reads the site's own `pack/v{schema}/` (same origin); the app's (app.ts) reads the pack store, which is
 *  filled from the site (store.ts, docs/packs.md). Everything else the demo loads (the font, site.json) is the same. */
import { packIndexPath, PACK_SCHEMA, type PackIndex } from "./pack.ts";

export interface PackSource {
  /** Lists the bundles and catalogues; every file it lists can be read. */
  index: PackIndex;
  json<T>(file: string): Promise<T>;
}

/** The deployed site's own packs, same origin: what the demo has always done. */
export async function webSource(): Promise<PackSource> {
  const index = await fetch("/" + packIndexPath()).then((r) => r.json() as Promise<PackIndex>);
  return {
    index,
    json: (file) => fetch(`/pack/v${PACK_SCHEMA}/${file}`).then((r) => {
      if (!r.ok) throw new Error(`${file}: HTTP ${r.status}`);
      return r.json();
    }),
  };
}

let chosen: Promise<PackSource> | null = null;
/** The app's entry (app.ts) names its source before it loads the demo; without that the demo reads the site's. */
export const usePackSource = (s: PackSource) => { chosen = Promise.resolve(s); };
export const packSource = () => (chosen ??= webSource());
