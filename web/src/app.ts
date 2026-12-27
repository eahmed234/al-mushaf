/** The app's entry (the Capacitor shell bundles this build; docs/render.md "The app entry"): the same reader as the
 *  web demo (demo.ts). The build carries the packs of every rāwī in every page layout (its own `pack/v5/`, the seed); a pack
 *  store on the device for each layout holds what a sync from the site found newer (store.ts, docs/packs.md), and one for the stops
 *  and one for the signs of those pages (side_store.ts). Reading never waits on the sync. */
import { PACK_SCHEMA, packIndexPath, type PackIndex } from "./pack.ts";
import { usePackSource, useVerses } from "./source.ts";
import { DEFAULT_ORIGIN, defaultStorage, PackStore, syncAsks, syncLine, updateEach, type Progress } from "./store.ts";
import { offeredLayouts } from "./edition.ts";
import { packNote } from "./packnote.ts";
import { useLinkSite } from "./share.ts";
import { STOP_SCHEMA, useStopStore } from "./stops.ts";
import { MADD_SCHEMA, useMaddStore } from "./madd_data.ts";
import { bringInHand, SideStore, updateLayout, VersesStore, type SideIndex, type SideKind } from "./side_store.ts";
import { SHAWAHID_SCHEMA } from "./shawahid.ts";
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
  /** The build's own copy, by a file's name in its index. */
  const own = (folder: string) => async (file: string) => {
    const r = await fetch(`${folder}/${file}`);
    return r.ok ? new Uint8Array(await r.arrayBuffer()) : null;
  };
  const openStore = async (base: string) => {
    const index = await fetchJson<PackIndex>(`${base}/${packIndexPath()}`, { what: "the app's built-in pack index" });
    const store = new PackStore(defaultStorage(base), { origin: site + base, seed: { index, read: own(`${base}/pack/v${PACK_SCHEMA}`) } });
    await store.open();   // throws StorageError if the device would not open its storage
    return store;
  };
  const storeOf = (base: string) => {
    if (!stores.has(base)) stores.set(base, openStore(base));
    return stores.get(base)!;
  };
  // and beside each its stops and its signs, in the same way
  const sides = new Map<string, Promise<SideStore>>();
  const openSide = async (base: string, kind: SideKind, schema: number) => {
    const folder = `${base}/${kind}/v${schema}`;
    const index = await fetchJson<SideIndex>(`${folder}/index.json`, { what: `the app's built-in ${kind} index` });
    const side = new SideStore(defaultStorage(base, kind, schema), { kind, schema, origin: site + base, seed: { index, read: own(folder) } });
    await side.open();
    return side;
  };
  const sideOf = (kind: SideKind, schema: number) => (base: string) => {
    const id = kind + base;
    if (!sides.has(id)) sides.set(id, openSide(base, kind, schema));
    return sides.get(id)!;
  };
  const stopsOf = sideOf("stop", STOP_SCHEMA), signsOf = sideOf("madd", MADD_SCHEMA);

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
   *  reading the files it started with (the replaced ones are removed at the next launch), so what changed applies then. Then
   *  the stops and signs that changed with no page of the packs, of the rāwī being read. */
  const sync = async (read: string) => {
    box.say(t("Checking for updated readings…"), false);
    const progress = (p: Progress) => box.say(t("Downloading updated readings: {0} of {1} files · {2} of {3} MB", p.files, p.totalFiles, num((p.bytes / 1e6).toFixed(1)), num((p.totalBytes / 1e6).toFixed(1))), false);
    let r = await updateEach([read, ...bases.filter((b) => b !== read)], async (base) => {
      const store = await storeOf(base);
      if (store.stateProblem) box.say(store.stateProblem, true);
      return updateLayout(store, await Promise.all([stopsOf(base), signsOf(base)]), base === read, progress);
    });
    // (whatever goes wrong here, the line is still said)
    const inHand = async () => bringInHand(await Promise.all([stopsOf(read), signsOf(read)]), progress);
    const came = "status" in r && r.status !== "offline" ? await inHand().catch(() => 0) : 0;
    if (came && "status" in r && r.status === "current") r = { status: "beside", message: `${came} files` };
    box.say(syncLine(r), syncAsks(r));
  };
  let began = false, done = () => {};
  const synced = new Promise<void>((ok) => { done = ok; });
  usePackSource(async (base) => {
    const store = await storeOf(base);
    if (!began) { began = true; void sync(base).finally(done); }
    return { index: store.index!, json: (file) => store.json(file) };
  });
  const verses = new VersesStore(defaultStorage("", "shawahid", SHAWAHID_SCHEMA), site);
  useVerses((file) => { void synced.then(() => verses.refresh(file)); return verses.read(file); });
  useStopStore(stopsOf);
  useMaddStore(signsOf);
  useLinkSite(site);

  await import("./demo.ts");
});
