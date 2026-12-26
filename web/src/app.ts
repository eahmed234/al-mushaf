/** The app's entry (the Capacitor shell bundles this build; docs/render.md "The app entry"): the same reader as the
 *  web demo (demo.ts). The build carries the packs of every rāwī in every page layout (its own `pack/v5/`, the seed); a pack
 *  store on the device for each layout holds what a sync from the site found newer (store.ts, docs/packs.md). Reading never waits on the sync. */
import { PACK_SCHEMA, packIndexPath, type PackIndex } from "./pack.ts";
import { usePackSource } from "./source.ts";
import { DEFAULT_ORIGIN, defaultStorage, PackStore, syncAsks, syncLine, updateEach } from "./store.ts";
import { offeredLayouts } from "./edition.ts";
import { packNote } from "./packnote.ts";
import { useLinkSite } from "./share.ts";
import { useStopOrigin, useStopSeed } from "./stops.ts";
import { useMaddOrigin, useMaddSeed } from "./madd_data.ts";
import { fetchJson } from "./load.ts";
import { guarded } from "./startup.ts";
import { num, startLang, t } from "./i18n.ts";

/** The site the updates come from: the build's VITE_SITE_ORIGIN, else the live site. For trying the app against a
 *  local pack host only, `?site=http://localhost:PORT` (or 127.0.0.1): never another host, so that no link can point
 *  an installed app at someone else's packs. */
function siteOrigin(): string {
  const q = new URLSearchParams(location.search).get("site");
  if (q && /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?\/?$/.test(q)) return q;
  return ((import.meta as { env?: Record<string, string> }).env?.VITE_SITE_ORIGIN) || DEFAULT_ORIGIN;
}

// the whole start is guarded: a failure shows the error box with the cause and a Retry (src/startup.ts), not a blank page
await guarded(async () => {
  startLang(document);
  const site = siteOrigin();
  /** The folders of the page layouts the app carries (src/edition.ts), the default's ("") first. */
  const bases = offeredLayouts(await fetchJson("/site.json", { what: "the app's list of page layouts (site.json)" })).map((l) => l.base);
  // a store for each layout, opened when it is first asked for: over the seed, this build's own `{base}/pack/v5/`, same origin
  const stores = new Map<string, Promise<PackStore>>();
  const openStore = async (base: string) => {
    const index = await fetchJson<PackIndex>(`${base}/${packIndexPath()}`, { what: "the app's built-in pack index" });
    const read = async (file: string) => {
      const r = await fetch(`${base}/pack/v${PACK_SCHEMA}/${file}`);
      return r.ok ? new Uint8Array(await r.arrayBuffer()) : null;
    };
    const store = new PackStore(defaultStorage(base), { origin: site + base, seed: { index, read } });
    await store.open();   // throws StorageError if the device would not open its storage
    return store;
  };
  const storeOf = (base: string) => {
    if (!stores.has(base)) stores.set(base, openStore(base));
    return stores.get(base)!;
  };

  // what the sync found: a line at the foot of the View sheet, and a note over the page only where it asks something of
  // the reader (src/packnote.ts; index.html's #pack-note: on a phone it shows with the bars). Nothing waits on it.
  const line = document.createElement("p");
  line.id = "pack-status";
  line.className = "note";
  document.getElementById("version")!.after(line);
  const note = document.createElement("div");
  note.id = "pack-note";
  note.className = "notice info";
  note.setAttribute("role", "status");
  note.hidden = true;
  note.innerHTML = `<span></span><button class="x" aria-label="${t("Dismiss this note")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button>`;
  document.querySelector(".app")!.before(note);
  const box = packNote({ line, note, words: note.querySelector("span")! });
  note.querySelector("button")!.addEventListener("click", () => box.dismiss());

  /** Every layout brought to the site's, the one read first, so that a corrected reading reaches each of them. The page keeps
   *  reading the files it started with (the replaced ones are removed at the next launch), so what changed applies then. */
  const sync = async (read: string) => {
    box.say(t("Checking for updated readings…"), false);
    const r = await updateEach([read, ...bases.filter((b) => b !== read)], async (base) => {
      const store = await storeOf(base);
      if (store.stateProblem) box.say(store.stateProblem, true);
      return store.update((p) => box.say(t("Downloading updated readings: {0} of {1} files · {2} of {3} MB", p.files, p.totalFiles, num((p.bytes / 1e6).toFixed(1)), num((p.totalBytes / 1e6).toFixed(1))), false), { keepOld: true });
    });
    box.say(syncLine(r), syncAsks(r));
  };
  let began = false;
  usePackSource(async (base) => {
    const store = await storeOf(base);
    if (!began) { began = true; void sync(base); }
    return { index: store.index!, json: (file) => store.json(file) };
  });
  // the stop data and the madd data are in the app for the seed's own pages, so that both work with no connection; a page a
  // sync has changed gets its stops and signs from the site (src/stops.ts, src/madd_data.ts)
  useStopOrigin(site);
  useLinkSite(site);
  useStopSeed();
  useMaddOrigin(site);
  useMaddSeed();

  await import("./demo.ts");
});
