/** The page's side of the service worker (src/sw.ts): registering it, after the first page is drawn. web.ts calls this in
 *  the web build only (`__SW__`, vite.config.ts): not under `vite dev`, not in the app. */

/** A driven browser (tests, scripts) gets no worker unless the URL says `?sw=1`. */
export function shouldRegister(nav: { serviceWorker?: unknown; webdriver?: boolean }, search: string): boolean {
  return !!nav.serviceWorker && (!nav.webdriver || new URLSearchParams(search).get("sw") === "1");
}

/** Register when the browser is idle, and tell the worker what this page has already loaded. Every failure is silent:
 *  the site reads the same without it. */
export function registerWorker(): void {
  if (!shouldRegister(navigator, location.search)) return;
  const start = async () => {
    try {
      await navigator.serviceWorker.register("/sw.js");
      const reg = await navigator.serviceWorker.ready;
      reg.active?.postMessage({ type: "keep", urls: performance.getEntriesByType("resource").map((e) => e.name) });
    } catch { /* private mode, storage refused, no script: nothing to say */ }
  };
  const idle = (globalThis as { requestIdleCallback?: (f: () => void, o?: { timeout: number }) => void }).requestIdleCallback;
  if (idle) idle(() => void start(), { timeout: 5000 });
  else setTimeout(() => void start(), 1500);
}
