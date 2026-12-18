/** The app's entry (the Capacitor shell bundles this build; docs/render.md "The app entry"): the same reader as the
 *  web demo (demo.ts). The build carries the packs of every rāwī (its own `pack/v5/`, the seed); the pack store on the
 *  device holds what a sync from the site found newer (store.ts, docs/packs.md). Reading never waits on the sync. */
import { PACK_SCHEMA, packIndexPath, type PackIndex } from "./pack.ts";
import { usePackSource } from "./source.ts";
import { DEFAULT_ORIGIN, defaultStorage, PackStore } from "./store.ts";
import { useStopOrigin } from "./stops.ts";
import { fetchJson } from "./load.ts";
import { guarded } from "./startup.ts";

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
  // the seed: this build's own pack/v5/, same origin
  const seedIndex = await fetchJson<PackIndex>("/" + packIndexPath(), { what: "the app's built-in pack index" });
  const store = new PackStore(defaultStorage(), {
    origin: siteOrigin(),
    seed: {
      index: seedIndex,
      read: async (file) => {
        const r = await fetch(`/pack/v${PACK_SCHEMA}/${file}`);
        return r.ok ? new Uint8Array(await r.arrayBuffer()) : null;
      },
    },
  });
  await store.open();   // throws StorageError if the device would not open its storage
  usePackSource({ index: store.index!, json: (file) => store.json(file) });
  // the stop data is not in the seed: it is fetched from the site when the reader first stops on a word (src/stops.ts)
  useStopOrigin(siteOrigin());

  // one plain status line (styled by index.html's #pack-status: on a phone it shows with the bars); nothing waits on it
  const status = document.createElement("div");
  status.id = "pack-status";
  status.className = "notice info";
  status.setAttribute("aria-live", "polite");
  status.textContent = store.stateProblem ?? "Checking for updated readings…";
  document.querySelector(".app")!.before(status);
  const say = (t: string) => { status.textContent = t; (window as unknown as { __packStatus: string }).__packStatus = t; };
  if (store.stateProblem) say(store.stateProblem);

  // the page keeps reading the files it started with (the replaced ones are removed at the next launch), so what a sync
  // changed applies then
  store.update((p) => say(`Downloading updated readings: ${p.files} of ${p.totalFiles} files · ${(p.bytes / 1e6).toFixed(1)} of ${(p.totalBytes / 1e6).toFixed(1)} MB`), { keepOld: true }).then((r) => {
    say(r.status === "ok" ? `${r.message}. Close and reopen the app to use them.`
      : r.status === "current" ? "Readings are up to date."
      : r.status === "offline" ? `Offline or too slow: using the readings built into the app. (${r.message})`
      : r.status === "retired" ? "This version of the app is too old: update it. The built-in readings still work."
      : `Update failed: ${r.message}`);
  });

  await import("./demo.ts");
});
