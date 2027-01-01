/** The app's entry (the Capacitor shell bundles this build; docs/render.md "The app entry"): the same reader as the
 *  web app (reader.ts). The build carries all the readings (its own `data/v6/`, the seed); one store on the device holds what a
 *  sync from the site found newer (store.ts, docs/packs.md). Reading never waits on the sync. */
import { dataPath, type DataIndex } from "./readings.ts";
import { useSource, useWaysOrigin } from "./source.ts";
import { DEFAULT_ORIGIN, defaultStorage, dropOld, ReadingsStore, syncAsks, syncLine, type Progress } from "./store.ts";
import { packNote } from "./packnote.ts";
import { useLinkSite } from "./share.ts";
import { fetchJson } from "./load.ts";
import { guarded } from "./startup.ts";
import { num, startLang, t } from "./i18n.ts";
import { SITE } from "./name.ts";

/** The site the updates come from: the build's VITE_SITE_ORIGIN, else the live site. For trying the app against a
 *  local host only, `?site=http://localhost:PORT` (or 127.0.0.1): never another host, so that no link can point
 *  an installed app at someone else's readings. */
function siteOrigin(): string {
  const q = new URLSearchParams(location.search).get("site");
  if (q && /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?\/?$/.test(q)) return q;
  return ((import.meta as { env?: Record<string, string> }).env?.VITE_SITE_ORIGIN) || DEFAULT_ORIGIN;
}

// the whole start is guarded: a failure shows the error box with the cause and a Retry (src/startup.ts), not a blank page
await guarded(async () => {
  startLang(document);
  const site = siteOrigin();
  // what the sync found: a line at the foot of the Settings tab, and a note over the page only where it asks something of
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

  /** The readings brought to the site's. The page keeps reading the files it started with (the replaced ones are removed at the
   *  next launch), so what changed applies then. */
  const sync = async (store: ReadingsStore) => {
    if (store.stateProblem) box.say(store.stateProblem, true);
    else box.say(t("Checking for updated readings…"), false);
    const progress = (p: Progress) => box.say(t("Downloading updated readings: {0} of {1} files · {2} of {3} MB", p.files, p.totalFiles, num((p.bytes / 1e6).toFixed(1)), num((p.totalBytes / 1e6).toFixed(1))), false);
    // (whatever goes wrong here, the line is still said)
    const r = await store.update(progress).catch((error: unknown) => ({ error }));
    box.say(syncLine(r), syncAsks(r));
  };
  useSource(async () => {
    const folder = `/${dataPath()}`, index = await fetchJson<DataIndex>(`${folder}index.json`, { what: "the index of the app's built-in readings" });
    const read = async (file: string) => {
      const r = await fetch(folder + file);
      return r.ok ? new Uint8Array(await r.arrayBuffer()) : null;
    };
    const store = new ReadingsStore(defaultStorage(), { index, read }, { origin: site });
    await store.open();   // throws StorageError if the device would not open its storage
    void dropOld().then(() => sync(store));
    return { index: store.index, json: (file) => store.json(file) };
  });
  useLinkSite(SITE);
  useWaysOrigin(site);

  await import("./reader.ts");
});
