/** The site's entry (index.html): the reader itself is demo.ts; this only keeps a failure of its start-up from leaving a
 *  blank page (src/startup.ts). The app's entry is app.ts, which does the same around its own start. */
import { guarded } from "./startup.ts";

await guarded(() => import("./demo.ts"));
