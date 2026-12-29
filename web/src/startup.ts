/** The start-up guard: any failure before the reader is on screen ends in the error box (#error in index.html) with what
 *  to do and a button to try again, never in a blank page. The entries (web.ts for the site, app.ts for the app) run their
 *  whole start inside `guarded`. The cause comes from src/load.ts. */
import { LoadError, startupMessage } from "./load.ts";
import { StorageError } from "./store.ts";
import { startLang, t } from "./i18n.ts";
import { esc } from "./a11y.ts";

/** What a reader is told of a start-up failure: what he can do about it. The cause, with the file's name, is not for him. */
export const startupSaid = (e: unknown): string =>
  e instanceof LoadError && (e.kind === "network" || e.kind === "timeout") ? t("If you are offline, reconnect and try again.")
    : e instanceof StorageError ? t("The browser would not open this device’s storage. It may be blocked, for instance in a private window.")
      : t("Something went wrong while opening it. Try again.");

/** The box's contents for a start-up failure. `dev` (?dev): the cause and the stack too. */
export const startupErrorHtml = (e: unknown, dev = false): string =>
  `<p><b>${t("The reader could not start.")}</b> ${esc(startupSaid(e))}</p><button data-retry>${t("Try again")}</button>` +
  (dev ? `<pre>${esc(`${startupMessage(e)}\n${e instanceof Error ? e.stack ?? "" : ""}`)}</pre>` : "");

export function showStartupError(e: unknown): void {
  console.error(e);
  // (the failure may be of what would have set the language)
  try { startLang(document); } catch { /* English */ }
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
