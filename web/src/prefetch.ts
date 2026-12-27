/** So that turning pages does not wait: when the browser is idle, the words after and before those of the page being read are
 *  fetched, unless the reader asked to save data. The service worker (or the browser's own cache: these files are served
 *  immutable) keeps them; nothing is parsed here. One file has the words of all the ruwāt, so another rāwī's page needs no other. */
import { dataPath, type Readings } from "./readings.ts";

/** How many pages on the next words are looked for: more than the words of one file fill, in any layout. */
const AHEAD = 16;

/** The files to fetch for a reader on `page`: the first with words this page has not, on the pages after it and on those
 *  before it. */
export async function prefetchFiles(readings: Pick<Readings, "filesOf">, page: number): Promise<string[]> {
  const here = new Set(await readings.filesOf(page)), out: string[] = [];
  for (const step of [1, -1]) for (let d = 1; d <= AHEAD; d++) {
    const on = await readings.filesOf(page + d * step), other = (step > 0 ? on : on.reverse()).find((f) => !here.has(f));
    if (other !== undefined) out.push(other);
    if (other !== undefined || !on.length) break;
  }
  return out;
}

export interface PrefetchEnv {
  fetch: (url: string, init?: RequestInit) => Promise<Response>;
  saveData: () => boolean;
  idle: (f: () => void) => void;
}
const browser: PrefetchEnv = {
  fetch: (url, init) => fetch(url, init),
  // the app's readings are on the device already (the shell defines `Capacitor`): nothing to fetch ahead there
  saveData: () => "Capacitor" in globalThis || (navigator as { connection?: { saveData?: boolean } }).connection?.saveData === true,
  idle: (f) => {
    const ric = (globalThis as { requestIdleCallback?: (f: () => void, o?: { timeout: number }) => void }).requestIdleCallback;
    if (ric) ric(f, { timeout: 4000 }); else setTimeout(f, 1000);
  },
};

const asked = new Set<string>();
/** Call after a page is drawn. Each file is asked for once a visit (again after a failure); nothing waits, nothing is said. */
export function prefetchAround(readings: Pick<Readings, "filesOf">, page: number, env: PrefetchEnv = browser): void {
  env.idle(() => {
    if (env.saveData()) return;
    void prefetchFiles(readings, page).then((files) => {
      for (const file of files) {
        if (asked.has(file)) continue;
        asked.add(file);
        // the body is read to the end, so that the download is not cut off and the cache gets it
        env.fetch(`/${dataPath()}${file}`, { priority: "low" } as RequestInit)
          .then(async (r) => { if (!r.ok) throw new Error(); await r.arrayBuffer(); })
          .catch(() => asked.delete(file));
      }
    }, () => {});   // (the pages' own file did not load: the next page asks again)
  });
}
