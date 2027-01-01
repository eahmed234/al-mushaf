/** The site's entry (index.html): the reader itself is reader.ts; this keeps a failure of its start-up from leaving a
 *  blank page (src/startup.ts), reloads a tab that a deploy has left without its code (src/mend.ts), and once the first
 *  page is drawn registers the service worker (src/sw.ts). The app's entry is app.ts, which does the same start-up around
 *  its own and has no worker, nothing to mend, and nothing to install (install.ts). */
import { guarded } from "./startup.ts";
import { registerWorker } from "./sw.register.ts";
import { mender } from "./mend.ts";
import { wireInstall } from "./install.ts";
import { opened } from "./opening.ts";
import { LANG_STORE, readLang, SITE_PAGES } from "./lang.ts";

/** vite.config.ts: true in the web build, unless the worker is switched off. */
declare const __SW__: boolean;

// the front page and the page about the muṣḥaf are the site's alone (the app has neither): the ways to them. /?home, since /
// sends a reader with a stored place back here
let chosen: string | null = null;
try { chosen = localStorage.getItem(LANG_STORE); } catch { /* private mode: the device's */ }
const { home, about } = SITE_PAGES[readLang(chosen, navigator.languages)], mark = document.getElementById("home") as HTMLAnchorElement;
for (const [id, to] of [["goto-home", home], ["about-link", about]]) {
  const way = document.getElementById(id) as HTMLAnchorElement;
  way.href = to;
  way.hidden = false;
}
mark.href = home;
mark.title = "Front page";   // (before reader.ts, which puts the markup in Arabic)
wireInstall(window);   // (Settings, "On this device"; before the reader's code comes, so that the browser's event is not missed)
opened();   // (the bar, empty, while the reader's code comes)
const mend = mender({
  store: () => sessionStorage,
  online: () => navigator.onLine,
  // (a HEAD is not the worker's to answer, src/sw.ts)
  ask: () => fetch(location.pathname, { method: "HEAD", cache: "no-store", signal: AbortSignal.timeout(5000) }),
  reload: () => location.reload(),
});
// (not prevented: the import still fails where it was asked for, and what is said there stands until the reload)
addEventListener("vite:preloadError", () => void mend.loadFailed());
await guarded(() => import("./reader.ts"));   // reader.ts ends with its first draw
if (document.body.dataset.startup !== "failed") {
  mend.goodStart();
  if (__SW__) registerWorker();
}
