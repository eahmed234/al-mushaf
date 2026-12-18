/** The start-up guard: any failure before the reader is on screen ends in the error box (#error in index.html) with the
 *  cause and a Retry button, never in a blank page. The entries (web.ts for the site, app.ts for the app) run their
 *  whole start inside `guarded`. The cause comes from src/load.ts. */
import { startupMessage } from "./load.ts";
import { esc } from "./a11y.ts";

/** The box's contents for a start-up failure. `stack` only under ?dev. */
export const startupErrorHtml = (e: unknown, stack = false): string =>
  `<p><b>The reader could not start.</b> ${esc(startupMessage(e).replace(/^./u, (c) => c.toUpperCase()))}.</p><button data-retry>Retry</button>` +
  (stack && e instanceof Error && e.stack ? `<pre>${esc(e.stack)}</pre>` : "");

export function showStartupError(e: unknown): void {
  console.error(e);
  const box = document.getElementById("error");
  const html = startupErrorHtml(e, new URLSearchParams(location.search).has("dev"));
  if (!box) { document.body.innerHTML = html; }
  else box.innerHTML = html;
  (box ?? document.body).querySelector("[data-retry]")?.addEventListener("click", () => location.reload());
  document.body.dataset.startup = "failed";
}

/** Run the start; on failure show the box and resolve (the page then holds only the box and the bars). */
export async function guarded(start: () => Promise<unknown>): Promise<void> {
  try { await start(); } catch (e) { showStartupError(e); }
}
