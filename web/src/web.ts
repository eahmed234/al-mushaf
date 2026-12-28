/** The site's entry (index.html): the reader itself is demo.ts; this keeps a failure of its start-up from leaving a
 *  blank page (src/startup.ts), and once the first page is drawn registers the service worker (src/sw.ts). The app's
 *  entry is app.ts, which does the same start-up around its own and has no worker. */
import { guarded } from "./startup.ts";
import { registerWorker } from "./sw.register.ts";

/** vite.config.ts: true in the web build, unless the worker is switched off. */
declare const __SW__: boolean;

// the page about the muṣḥaf is the site's alone: the Settings tab's way to it (the app has none)
document.getElementById("about-link")!.hidden = false;
await guarded(() => import("./demo.ts"));   // demo.ts ends with its first draw
if (__SW__ && document.body.dataset.startup !== "failed") registerWorker();
