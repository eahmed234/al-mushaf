/** "Keep everything offline" of the site (the app has it all inside): every file of the readings, in every page layout, asked of the
 *  service worker a few at a time, so that it can be stopped, goes on where it was, and says how far it is. What is kept is kept up to
 *  date by the worker itself (src/sw.ts `carryOver`). No DOM. */
import { indexFiles, type DataIndex } from "./readings.ts";

/** What there is to keep: the content files of the index, and what each layout and the IndoPak script need beside them. */
export function offlineFiles(index: DataIndex, folder: string, bases: readonly { base: string; ayat: readonly string[] }[], fonts: readonly string[]): string[] {
  return [...indexFiles(index).map((f) => folder + f.file), `${folder}index.json`,
    ...bases.flatMap(({ base, ayat }) => [`${base}/site.json`, ...new Set(ayat.map((f) => `${base}/${f}`))]), ...fonts];
}

export interface Keeper {
  /** Which of these addresses are kept already. */
  held(urls: readonly string[]): Promise<Set<string>>;
  /** Ask the worker to fetch and keep them; the ones it has when it is done. */
  keep(urls: readonly string[]): Promise<Set<string>>;
}
export interface Step { done: number; total: number }

/** Keeps every file, `batch` at a time. True when all are in; false when a batch brought nothing (no connection, or no room) or it was
 *  stopped. */
export async function keepAll(files: readonly string[], by: Keeper, say: (s: Step) => void, stopped: () => boolean, batch = 8): Promise<boolean> {
  const have = await by.held(files), todo = files.filter((f) => !have.has(f));
  let done = files.length - todo.length;
  say({ done, total: files.length });
  for (let i = 0; i < todo.length; i += batch) {
    if (stopped()) return false;
    const some = todo.slice(i, i + batch), got = await by.keep(some);
    done += got.size;
    say({ done, total: files.length });
    if (got.size < some.length) return false;
  }
  return true;
}

/** The worker of this page, once it is in charge; null where there is none (the app, `vite dev`, a private window). */
export async function workerKeeper(waitMs = 10_000): Promise<Keeper | null> {
  const sw = (globalThis.navigator as Navigator | undefined)?.serviceWorker;
  if (!sw || typeof caches === "undefined" || !(await sw.getRegistration().catch(() => undefined))) return null;
  const late = new Promise<null>((ok) => setTimeout(() => ok(null), waitMs));
  const reg = await Promise.race([sw.ready, late]);
  if (!reg?.active) return null;
  const held = async (urls: readonly string[]) => {
    const out = new Set<string>();
    await Promise.all(urls.map(async (u) => { if (await caches.match(u, { ignoreVary: true })) out.add(u); }));
    return out;
  };
  return {
    held,
    async keep(urls) {
      const { port1, port2 } = new MessageChannel();
      await new Promise<void>((ok) => {
        const t = setTimeout(ok, 120_000);
        port1.onmessage = () => { clearTimeout(t); ok(); };
        reg.active!.postMessage({ type: "keep", urls: urls.map((u) => new URL(u, location.origin).href) }, [port2]);
      });
      port1.close();
      return held(urls);
    },
  };
}
