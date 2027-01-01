/** "On this device" and the credits, in Settings. */
import { INDOPAK } from "../shape.ts";
import { dataPath } from "../readings.ts";
import { offlineFiles } from "../offline.ts";
import { makeDevice } from "../device.ts";
import { creditsHtml } from "../credits.ts";
import { fetchJson } from "../load.ts";
import type { Bookmark } from "../bookmarks.ts";
import { t } from "../i18n.ts";
import { $ } from "./dom.ts";
import type { Reading, Site } from "./types.ts";
import { state } from "./state.ts";
import { ruwat, layouts, layout, site, index } from "./book.ts";
import { keepSets } from "./sets.ts";

/** What this asks of the rest of the reader. */
export interface OfflineDeps {
  renderPanel: (r: Reading) => void;
  setBookmarks: (to: Bookmark[]) => void;
}
let renderPanel: OfflineDeps["renderPanel"];
let setBookmarks: OfflineDeps["setBookmarks"];
export let onDevice: ReturnType<typeof makeDevice>;
const credits = $<HTMLDetailsElement>("credits");

/** Takes what the section asks for. */
export function initOffline(deps: OfflineDeps) {
  ({ renderPanel, setBookmarks } = deps);
}

/** Sets the section up: its elements and listeners. */
export function mountOffline() {

  // --- on this device: everything offline, and a copy of the bookmarks and the sets (src/device.ts); the credits --------------

  onDevice = makeDevice({
    ruwat,
    now: () => ({ bookmarks: state.bookmarks, sets: state.sets }),
    put: (k) => { keepSets(k.sets); setBookmarks([...k.bookmarks]); if (state.current[0]) renderPanel(state.current[0]); },
    files: async () => {
      const folders = await Promise.all(layouts.map(async ({ base }) => {
        const x = base === layout.base ? site : await fetchJson<Site>(`${base}/site.json`, { what: "a page layout" });
        return { base, ayat: Object.values(x.ayat ?? {}).map((a) => a.file) };
      }));
      return offlineFiles(index, `/${dataPath()}`, folders, [`/${INDOPAK.file}${typeof __FONT_IP_V__ === "string" ? `?v=${__FONT_IP_V__}` : ""}`]);
    },
  });
  credits.addEventListener("toggle", () => { if (credits.open && !$("credits-list").firstChild) $("credits-list").innerHTML = creditsHtml("Capacitor" in globalThis); });
  $("credits-list").addEventListener("click", async (e) => {
    const b = (e.target as Element).closest<HTMLElement>("[data-licence]"), li = b?.closest("li");
    if (!b || !li) return;
    const shown = li.querySelector("pre");
    b.setAttribute("aria-expanded", String(!shown));
    if (shown) { shown.remove(); return; }
    const pre = document.createElement("pre");
    pre.lang = "en";
    pre.dir = "ltr";
    pre.tabIndex = 0;
    li.append(pre);
    try {
      const got = await fetch(b.dataset.licence!);
      if (!got.ok || (got.headers.get("content-type") ?? "").includes("html")) throw new Error(`HTTP ${got.status}`);
      pre.textContent = await got.text();
    } catch (x) { console.error(x); pre.textContent = t("The licence could not be loaded. Check the connection and try again."); }
  });
}
