/** So that turning pages does not wait: when the browser is idle, the pack bundles beside the one being read (the one
 *  before and the one after, the same rāwī) are fetched, unless the reader asked to save data. The service worker (or the
 *  browser's own cache: these files are served immutable) keeps them; nothing is parsed here. */
import { PACK_SCHEMA, type PackIndex } from "./pack.ts";

/** The files to fetch for a reader on `rawi`'s `page`, the next one first: none if the rāwī has no pack for the page. */
export function prefetchFiles(index: Pick<PackIndex, "bundles">, rawi: string, page: number): string[] {
  const mine = Object.entries(index.bundles).filter(([k]) => k.split("/")[0] === rawi).map(([, e]) => e)
    .sort((a, b) => a.pages[0] - b.pages[0]);
  const at = mine.findIndex((e) => page >= e.pages[0] && page <= e.pages[1]);
  if (at < 0) return [];
  return [mine[at + 1], mine[at - 1]].filter((e) => e !== undefined).map((e) => e.file);
}

export interface PrefetchEnv {
  fetch: (url: string, init?: RequestInit) => Promise<Response>;
  saveData: () => boolean;
  idle: (f: () => void) => void;
}
const browser: PrefetchEnv = {
  fetch: (url, init) => fetch(url, init),
  // the app's packs are on the device already (the shell defines `Capacitor`): nothing to fetch ahead there
  saveData: () => "Capacitor" in globalThis || (navigator as { connection?: { saveData?: boolean } }).connection?.saveData === true,
  idle: (f) => {
    const ric = (globalThis as { requestIdleCallback?: (f: () => void, o?: { timeout: number }) => void }).requestIdleCallback;
    if (ric) ric(f, { timeout: 4000 }); else setTimeout(f, 1000);
  },
};

const asked = new Set<string>();
/** Call after a page is drawn. Each file is asked for once a visit (again after a failure); nothing waits, nothing is
 *  said. `base`: the folder of the layout read (src/edition.ts), "" for the default. */
export function prefetchAround(index: Pick<PackIndex, "bundles">, rawi: string, page: number, env: PrefetchEnv = browser, base = ""): void {
  env.idle(() => {
    if (env.saveData()) return;
    for (const file of prefetchFiles(index, rawi, page)) {
      const url = `${base}/pack/v${PACK_SCHEMA}/${file}`;
      if (asked.has(url)) continue;
      asked.add(url);
      // the body is read to the end, so that the download is not cut off and the cache gets it
      env.fetch(url, { priority: "low" } as RequestInit)
        .then(async (r) => { if (!r.ok) throw new Error(); await r.arrayBuffer(); })
        .catch(() => asked.delete(url));
    }
  });
}
