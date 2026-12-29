/**
 * The site's service worker: what was read once opens again with no connection. No library. vite.config.ts builds this
 * one file (no imports) into `sw.js` of the web build; the app build and `vite dev` have none.
 *
 * Two caches.
 *   mushaf-shell-{id}   the seven pages (the landing page at /, the app at /read/, about it at /about/, the privacy page at /privacy/,
 *                       all but the app in Arabic too under /ar/) and everything they need to start (their bundles, the WASM, the
 *                       font, the manifest and icons), and the licence texts, so that each opens with no connection; put in all
 *                       together at install; one per build, `{id}` a hash of all of them.
 *   mushaf-data-v2      the readings (/data/v6/): files named by their content (cache first), and what changes under its name
 *                       (their one index, site.json, ayat/: network first). At most `DATA_MAX` content files, the oldest
 *                       dropped. Also the IndoPak script's font (`USED_FONT`), one version of it.
 *
 * The other page layouts' site.json and ayat/ are the same ones under /indopak13/, /indopak16/ and /indopak15/ (scripts/site_files.ts
 * `LAYOUTS`): they and its font are cached when they are used, none of them is in the shell.
 *
 * The page and the index it reads must match, with a deploy possible between any two visits:
 * - A cached page is only ever the one installed with its own bundles (all or nothing, and `strangers` refuses a page
 *   that names a bundle of another build), and it is answered from this worker's own shell cache, never from a
 *   newer worker's. Each address gets its own page (`PAGES`). A navigation answered by the network is not stored. So
 *   old bundles gone from the server do not matter, and a page and its code never mix.
 * - Code and data: a file of another format is under another path (`v{schema}`, docs/packs.md), so
 *   old code cannot read new formats. A page that came from the cache also reads the cached site.json and index (and
 *   refreshes them for next time); a page that came from the network reads the network's.
 * - The cached index never points away from what was read: when the index changes, the new versions of the files held are
 *   fetched first, and only when all are in does it replace the cached one (`carryOver`). Then the files that neither names go.
 * - A new worker waits until every page of the old one is closed (no skipWaiting): nothing changes under a reader.
 * - The app was at / until 2026-12-27. A reader whose worker is from then gets the network's / when there is one (the
 *   landing page, which sends him on to /read/, web/landing.html) and the app he has at / when there is none.
 *
 * The kill switch (docs/deploy.md): `SW_OFF = true` in vite.config.ts and a push. The `sw.js` that build ships takes
 * over at once, empties the caches and unregisters; the page is not reloaded. Never just delete sw.js: a browser keeps
 * the worker it has when the script is missing.
 */

export const SHELL_PREFIX = "mushaf-shell-";
export const DATA_CACHE = "mushaf-data-v2";
/** Content files kept: the whole muṣḥaf of all the ruwāt in every layout is about 320 of them, and two builds of it are here
 *  while a page still reads the one before. */
export const DATA_MAX = 700;
/** How long the network has to start answering before the cached copy is used. */
export const NET_TIMEOUT_MS = 3000;

/** `page`: the reader's own navigation. `fixed`: a file whose name (or `?v=`) is its content: cache first. `fresh`: a
 *  file that changes under its name: network first. `pass`: the browser's business. */
export type Kind = "page" | "fixed" | "fresh" | "pass";

const CONTENT = /^\/data\/v\d+\/.+\.([0-9a-f]{16})\.json$/;
const INDEX = /^\/data\/v\d+\/index\.json$/;
// (no imports here, so the layout's prefix is written out: web/test/sw.test.ts holds it to site_files.ts `LAYOUTS`)
const FRESH = /^(?:(?:\/indopak1[356])?\/(?:site\.json|ayat\/[^/]+\.json)|\/(?:manifest\.webmanifest|apple-touch-icon\.png|icons\/[^/]+))$/;
/** The IndoPak script's font: not of the shell, so it is kept in the data cache, which a new build's worker leaves. */
const USED_FONT = "/indopak.otf";
/** The landing page's pictures (scripts/landing.ts), named by their content: kept as they are seen, none of the shell. */
const LANDING = /^\/landing\/[^/]+\.[0-9a-f]{16}\.(?:svg|png)$/;
/** The licence texts and the credit a layout owes (vite.config.ts `licenceFiles`, scripts/site_files.ts `layoutCredit`): in the
 *  shell, so a credit opens offline, whether read by the app or opened as a page of its own. */
const LICENCE = /^\/(?:licenses\/[^/]+\.txt|[^/]+\.LICENSE\.txt|indopak1[356]\/CREDIT\.txt)$/;
/** The site's pages, and by every address they are asked for, the address each is kept under. */
const SHELL_PAGES = ["/", "/read/", "/about/", "/ar/", "/ar/about/", "/privacy/", "/ar/privacy/"] as const;
const PAGES: Readonly<Record<string, string>> = Object.fromEntries(SHELL_PAGES.flatMap((p) => [[p, p], [`${p}index.html`, p], ...(p === "/" ? [] : [[p.slice(0, -1), p]])]));
const pageOf = (path: string) => (Object.hasOwn(PAGES, path) ? PAGES[path] : null);
/** The file of the built folder that a page's address answers with. */
export const fileOf = (url: string) => (url.endsWith("/") ? `${url}index.html` : url);

export function route(req: { url: string; method: string; mode?: string }, origin: string): Kind {
  const u = new URL(req.url);
  if (req.method !== "GET" || u.origin !== origin) return "pass";
  if (req.mode === "navigate") return pageOf(u.pathname) ? "page" : LICENCE.test(u.pathname) ? "fixed" : "pass";
  if (u.pathname.startsWith("/assets/") || CONTENT.test(u.pathname) || LANDING.test(u.pathname) || LICENCE.test(u.pathname)) return "fixed";
  if (u.pathname === "/hb-madina.otf" || u.pathname === USED_FONT) return u.searchParams.has("v") ? "fixed" : "pass";
  if (INDEX.test(u.pathname) || FRESH.test(u.pathname)) return "fresh";
  return "pass";
}

/** May this answer be kept (or stand in for the file)? Never an error, an opaque or redirected answer, or a web page where
 *  a file was asked for (the site answers some missing files with one, src/load.ts). */
export function cacheable(kind: Kind, r: { status: number; type: string; redirected?: boolean; headers: { get(n: string): string | null } }): boolean {
  if (kind === "pass" || r.status !== 200 || r.redirected || (r.type !== "basic" && r.type !== "default")) return false;
  const html = (r.headers.get("content-type") ?? "").toLowerCase().includes("text/html");
  return kind === "page" ? html : !html;
}

/** For a file named `….{16 hex}.json`: are these bytes the ones its name says? */
export async function rightBytes(path: string, bytes: ArrayBuffer): Promise<boolean> {
  const want = CONTENT.exec(path)?.[1];
  if (!want) return true;
  const d = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return [...d.slice(0, 8)].map((b) => b.toString(16).padStart(2, "0")).join("") === want;
}

/** What `html` (one of the pages) loads from /assets/ that is not in `shell`: any, and it is another build's page. */
export function strangers(html: string, shell: readonly string[]): string[] {
  const has = new Set(shell);
  return [...html.matchAll(/(?:src|href)="(\/assets\/[^"]+)"/g)].map((m) => m[1]).filter((a) => !has.has(a));
}

/** The `_headers` lines for the worker (assets.mjs): a browser must see a new or switched-off worker at once. */
export const SW_HEADERS = "/sw.js\n  Cache-Control: no-cache\n";

/** The content files past the cap, the oldest first (a cache lists its keys oldest first). */
export function beyondCap(urls: readonly string[], max = DATA_MAX): string[] {
  const content = urls.filter((u) => CONTENT.test(new URL(u).pathname));
  return content.slice(0, Math.max(0, content.length - max));
}

/** The paths of the files an index names, whatever its shape, by what they are: the name without the content's hash. `base`
 *  is the index's folder, "/data/v6/". */
export function namedIn(index: unknown, base: string): Map<string, string> {
  const out = new Map<string, string>();
  const walk = (x: unknown): void => {
    if (typeof x !== "object" || x === null) return;
    const file = (x as { file?: unknown }).file, hash = typeof file === "string" && CONTENT.exec(base + file)?.[1];
    if (hash) out.set((base + file).slice(0, -`.${hash}.json`.length), base + file);
    else Object.values(x).forEach(walk);
  };
  walk(index);
  return out;
}
/** The index changed: the files of the new one that stand for files held from the old one (`held`: paths), which must be
 *  in the cache before the new index may replace the old. */
export function carryOver(was: unknown, now: unknown, base: string, held: ReadonlySet<string>): string[] {
  const next = namedIn(now, base);
  return [...namedIn(was, base)].filter(([, file]) => held.has(file)).flatMap(([what]) => next.get(what) ?? []).filter((file) => !held.has(file));
}

/** The shell's files, from the built folder's paths ("assets/x.js"): "/" is index.html, "/read/" read/index.html. `font`: the `?v=` of the font's
 *  URL (vite.config.ts `__FONT_V__`), or null without one. */
export function shellOf(files: readonly string[], font: string | null): string[] {
  const out: string[] = [...SHELL_PAGES];
  for (const f of [...files].sort()) {
    if ((f.startsWith("assets/") && !f.endsWith(".map")) || (f.startsWith("icons/") && !f.startsWith("icons/screenshot-")) || f === "manifest.webmanifest" || f === "apple-touch-icon.png" || LICENCE.test("/" + f)) out.push("/" + f);
    if (f === "hb-madina.otf" && font) out.push(`/hb-madina.otf?v=${font}`);
  }
  return out;
}

export interface WorkerEnv {
  origin: string;
  /** This build's id and shell files (`shellOf`). */
  id: string;
  shell: readonly string[];
  caches: CacheStorage;
  fetch: (input: any, init?: RequestInit) => Promise<Response>;
  saveData?: () => boolean;
  timeoutMs?: number;
  max?: number;
}
export interface WorkerRequest { url: string; method: string; mode?: string; cache?: string }
type Wait = (p: Promise<unknown>) => void;

export function worker(env: WorkerEnv) {
  const SHELL = SHELL_PREFIX + env.id;
  const ms = env.timeoutMs ?? NET_TIMEOUT_MS;
  const abs = (path: string) => new URL(path, env.origin).href;
  const match = { ignoreVary: true };
  /** The pages that were answered from the cache: they read the cached data too. (Lost if the browser stops the worker,
   *  by which time the page has its index.) */
  const offlinePages = new Set<string>();

  const within = <T>(p: Promise<T>) => new Promise<T>((ok, no) => {
    const t = setTimeout(() => no(new Error("too slow")), ms);
    p.then((v) => { clearTimeout(t); ok(v); }, (e) => { clearTimeout(t); no(e); });
  });

  /** A content file into the data cache, if its bytes are its name's; then the cap. */
  async function keepData(url: string, r: Response): Promise<boolean> {
    const path = new URL(url).pathname;
    if (!cacheable("fixed", r) || !(await rightBytes(path, await r.clone().arrayBuffer()))) return false;
    const c = await env.caches.open(DATA_CACHE);
    await c.put(url, r);
    for (const old of beyondCap((await c.keys()).map((k) => k.url), env.max)) await c.delete(old);
    return true;
  }
  const keepFixed = async (url: string, r: Response) => {
    const path = new URL(url).pathname;
    if (CONTENT.test(path)) return keepData(url, r);
    if (!cacheable("fixed", r)) return true;
    if (path !== USED_FONT) { await (await env.caches.open(SHELL)).put(url, r); return true; }
    const c = await env.caches.open(DATA_CACHE);
    await c.put(url, r);
    for (const k of await c.keys()) if (k.url !== url && new URL(k.url).pathname === path) await c.delete(k);   // (an older font)
    return true;
  };

  /** A changing file into the data cache; the index only once the files it replaces are replaced. */
  async function keepFresh(url: string, r: Response): Promise<void> {
    if (!cacheable("fresh", r)) return;
    const c = await env.caches.open(DATA_CACHE);
    const path = new URL(url).pathname;
    const old = INDEX.test(path) ? await c.match(url, match) : undefined;
    const base = path.replace(/index\.json$/, ""), named = new Set<string>();
    if (old) {
      const held = new Set((await c.keys()).map((k) => new URL(k.url).pathname));
      let need: string[];
      try {
        const was: unknown = await old.json(), now: unknown = await r.clone().json();
        need = carryOver(was, now, base, held);
        for (const i of [was, now]) for (const file of namedIn(i, base).values()) named.add(file);
      } catch { return; }   // one of them is not JSON: keep what was there
      if (need.length && env.saveData?.()) return;
      for (const p of need) {
        try { if (!(await keepData(abs(p), await env.fetch(abs(p))))) return; } catch { return; }
      }
    }
    await c.put(url, r);
    if (named.size) for (const k of await c.keys()) { const p = new URL(k.url).pathname; if (p.startsWith(base) && CONTENT.test(p) && !named.has(p)) await c.delete(k); }
  }

  async function page(req: WorkerRequest, resulting: string): Promise<Response> {
    // this worker's own shell only: a newer worker's page must not answer beside this one's bundles
    const u = new URL(req.url), at = pageOf(u.pathname)!;
    const cached = await (await env.caches.open(SHELL)).match(abs(at), match);
    const net = env.fetch(req);
    if (!cached) return net;
    try {
      const r = await within(net);
      if (r.ok || r.type === "opaqueredirect") return r;
    } catch { net.catch(() => {}); }
    // /read, without its slash: sent on to /read/, as the site does, so that the page stands at its own address
    if (`${u.pathname}/` === at) return Response.redirect(abs(at + u.search), 308);
    offlinePages.add(resulting);
    if (offlinePages.size > 50) offlinePages.delete(offlinePages.values().next().value!);
    return cached;
  }

  async function fixed(req: WorkerRequest, wait: Wait): Promise<Response> {
    // a retry asks past every cache (cache: "reload")
    const hit = req.cache === "reload" || req.cache === "no-store" ? undefined : await env.caches.match(req.url, match);
    if (hit) return hit;
    const r = await env.fetch(req);
    if (cacheable("fixed", r)) wait(keepFixed(req.url, r.clone()).catch(() => {}));
    return r;
  }

  function fresh(req: WorkerRequest, client: string, wait: Wait): Promise<Response> {
    const net = env.fetch(req);
    // (asked for before anything is awaited, so that the browser keeps the worker alive for the store)
    wait(net.then((r) => keepFresh(req.url, r.clone())).catch(() => {}));
    return (async () => {
      const hit = (await (await env.caches.open(DATA_CACHE)).match(req.url, match)) ?? (await (await env.caches.open(SHELL)).match(req.url, match));
      if (!hit) return net;
      if (offlinePages.has(client)) return hit;
      try {
        const r = await within(net);
        return cacheable("fresh", r) ? r : hit;
      } catch { return hit; }
    })();
  }

  return {
    shellName: SHELL,
    /** All of the shell or none: a failure leaves the worker that was there. */
    async install(): Promise<void> {
      const c = await env.caches.open(SHELL);
      await Promise.all(env.shell.map(async (path) => {
        const kind: Kind = pageOf(path) ? "page" : "fixed";
        const r = await env.fetch(abs(path), { cache: path.startsWith("/assets/") || path.includes("?v=") ? "default" : "no-cache" });
        if (!cacheable(kind, r)) throw new Error(`${path}: not the file (HTTP ${r.status})`);
        if (kind === "page") {
          const other = strangers(await r.clone().text(), env.shell);
          if (other.length) throw new Error(`${fileOf(path).slice(1)} is another build's: it loads ${other[0]}`);
        }
        await c.put(abs(path), r);
      }));
    },
    async activate(): Promise<void> {
      for (const n of await env.caches.keys()) if (n.startsWith("mushaf-") && n !== SHELL && n !== DATA_CACHE) await env.caches.delete(n);
    },
    /** The answer for a request, or null to leave it to the browser. */
    respond(req: WorkerRequest, client: string, resulting: string, wait: Wait): Promise<Response> | null {
      const kind = route(req, env.origin);
      if (kind === "page") return page(req, resulting);
      if (kind === "fixed") return fixed(req, wait);
      if (kind === "fresh") return fresh(req, client, wait);
      return null;
    },
    /** Files a page loaded before this worker was in charge of it (the first visit): keep them too. */
    async keep(urls: readonly string[]): Promise<void> {
      for (const url of urls) {
        const kind = route({ url, method: "GET" }, env.origin);
        if (kind !== "fixed" && kind !== "fresh") continue;
        try {
          if (await env.caches.match(url, match)) continue;
          if (kind === "fixed") await keepFixed(url, await env.fetch(url));
          else await keepFresh(url, await env.fetch(url));
        } catch { /* offline, or storage full: what is in stays */ }
      }
    },
  };
}

/** The worker the kill switch ships: everything of ours dropped, and the registration with it. */
export async function selfRemove(caches: CacheStorage, registration: { unregister(): Promise<boolean> }): Promise<void> {
  for (const n of await caches.keys()) if (n.startsWith("mushaf-")) await caches.delete(n);
  await registration.unregister();
}

// --- the worker itself (nothing below runs when a test or the build imports this file) -------------------------------

/** Filled in by vite.config.ts. */
declare const __SHELL_ID__: string;
declare const __SHELL__: string[];
declare const __SW_OFF__: boolean;

const scope = globalThis as any;
if (typeof scope.ServiceWorkerGlobalScope === "function" && scope instanceof scope.ServiceWorkerGlobalScope) {
  if (__SW_OFF__) {
    scope.addEventListener("install", () => scope.skipWaiting());
    scope.addEventListener("activate", (e: any) => e.waitUntil(selfRemove(scope.caches, scope.registration)));
  } else {
    const w = worker({
      origin: scope.location.origin, id: __SHELL_ID__, shell: __SHELL__, caches: scope.caches,
      fetch: (input, init) => scope.fetch(input, init),
      saveData: () => scope.navigator.connection?.saveData === true,
    });
    scope.addEventListener("install", (e: any) => e.waitUntil(w.install()));
    // claim: on the first visit the open page's later files are kept (a later worker activates only with no page open)
    scope.addEventListener("activate", (e: any) => e.waitUntil(w.activate().then(() => scope.clients.claim())));
    scope.addEventListener("fetch", (e: any) => {
      const r = w.respond(e.request, e.clientId, e.resultingClientId, (p) => e.waitUntil(p));
      if (r) e.respondWith(r);
    });
    scope.addEventListener("message", (e: any) => {
      // (`ports`: who asks to be told when they are in, src/offline.ts)
      if (e.data?.type === "keep" && Array.isArray(e.data.urls)) e.waitUntil(w.keep(e.data.urls).then(() => e.ports?.[0]?.postMessage("done")));
    });
  }
}
