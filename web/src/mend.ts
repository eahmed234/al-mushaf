/**
 * A tab that was open across a deploy and then asks for code of its own build that it has not loaded (a lazy import) gets
 * nothing, where no worker holds it (a first visit, a browser with none). This reloads the page, once. The page comes back
 * where the reader was: the address holds the rāwī, page and choices, storage the place, settings and bookmarks.
 *
 * web.ts wires it to Vite's `vite:preloadError`; never app.ts, whose code is inside the app. No DOM: what it needs of the
 * browser is handed in (test/mend.test.ts).
 */

/** The tab's note that its one reload is spent (sessionStorage: it outlives a reload, not the tab). */
export const SPENT = "al-mushaf:mended:v1";

export interface MendEnv {
  /** May throw (storage refused), and then nothing is reloaded: a reload that cannot be remembered could repeat for ever. */
  store(): Pick<Storage, "getItem" | "setItem" | "removeItem">;
  /** False where the browser knows it has no connection. */
  online(): boolean;
  /** Asks the site for this page, past every cache: a browser may say it is online when nothing answers. */
  ask(): Promise<{ ok: boolean }>;
  reload(): void;
}

export function mender(env: MendEnv) {
  /** A load failed on this page; one is being looked into. */
  let failed = false, busy = false;
  return {
    /** A lazy import failed. True where the page is reloaded for it. */
    async loadFailed(): Promise<boolean> {
      failed = true;
      if (busy) return false;
      busy = true;
      try {
        // (read before anything is awaited: the start may finish meanwhile)
        if (env.store().getItem(SPENT) === null && env.online() && (await env.ask()).ok) {
          env.store().setItem(SPENT, "1");
          env.reload();
          return true;   // (busy for good: the page is going)
        }
      } catch { /* no storage, or no answer: the failure is shown as it always was */ }
      busy = false;
      return false;
    },
    /** The first page is drawn. The note is cleared only where nothing failed on this page: a start that goes on without a
     *  file (the pause signs) is no good start for that file, and must not buy another reload. */
    goodStart(): void {
      if (failed) return;
      try { env.store().removeItem(SPENT); } catch { /* none to clear */ }
    },
  };
}
