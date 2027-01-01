/**
 * `npm run sw-proof` (the `site` job of CI, after the build): the built `sw.js` of web/dist in a real headless Chrome. Its
 * decisions are unit-tested (test/sw.test.ts); this holds the built file to what src/sw.ts's header says of it:
 *   1. online, the app opens and draws, the worker takes charge, its shell holds the site's pages and what they need;
 *   2. with no connection the pages open again and a page read before is drawn; one never read says so;
 *   3. a new build's worker waits while a page is open, which still gets its own bundles, and takes over once none is.
 * `--self-test` puts broken builds in place of those and passes only where each is caught.
 *
 * It serves web/dist itself (a folder's index.html for its address, as the host does; none of `_headers`, and nothing kept
 * by the browser, so that offline only the worker can answer). The second build is the first with every bundle renamed, and
 * its sw.js made by vite.config.ts's own plugin. Exit 0: passed; 1: failed; 3: no Chrome (CHROME names one).
 */
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { createServer, type Server } from "node:http";
import { extname, join, relative, resolve, sep } from "node:path";
import viteConfig from "../vite.config.ts";
import { REPO } from "./node.ts";
import { findChrome, launch, type Browser, type Tab } from "./sw_proof_chrome.ts";

const DIST = join(REPO, "web/dist"), SCRATCH = join(REPO, "build/scratch/sw-proof");
/** The pages src/sw.ts's header says the shell holds. */
const PAGES = ["/", "/read/", "/about/", "/ar/", "/ar/about/", "/privacy/", "/ar/privacy/"];
/** A page read before the worker took charge, one read after, and one never read (the app's own words for it). */
const FIRST = 3, SECOND = 50, NEVER = 400;
const SAID = `Page ${NEVER} could not be opened. If you are offline, reconnect and try again.`;
/** How long a new worker is watched for not taking over an open page (one that skips waiting takes some ms). */
const TAKEOVER_MS = 1500;

// --- the site ----------------------------------------------------------------------------------------------------------

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".wasm": "application/wasm",
  ".webmanifest": "application/manifest+json", ".otf": "font/otf", ".woff2": "font/woff2", ".svg": "image/svg+xml", ".png": "image/png",
  ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8",
};

/** A built folder on a port of its own (each is an origin: a worker and caches of its own), which can be taken down, brought
 *  back at the same address, and given another build. The readings are DIST's whatever the build. */
async function serve(folder: string) {
  let root = folder, server: Server | null = null, port = 0;
  const up = async () => {
    server = createServer((req, res) => {
      const path = decodeURIComponent(new URL(req.url ?? "/", "http://x").pathname);
      const base = path.startsWith("/data/") ? DIST : root;
      const file = resolve(base, `.${path.endsWith("/") ? `${path}index.html` : path}`);
      let status = 200, body: Buffer;
      try {
        if (!file.startsWith(base + sep)) throw new Error("outside");
        body = readFileSync(file);
      } catch { status = 404; body = Buffer.from("<!doctype html><title>Not found</title>"); }
      res.writeHead(status, { "content-type": status === 404 ? TYPES[".html"] : TYPES[extname(file)] ?? "application/octet-stream", "cache-control": "no-store" });
      res.end(req.method === "HEAD" ? undefined : body);
    });
    await new Promise<void>((ok, no) => { server!.once("error", no); server!.listen(port, "127.0.0.1", ok); });
    port = (server.address() as { port: number }).port;
  };
  await up();
  return {
    origin: `http://127.0.0.1:${port}`,
    up,
    async down() {
      if (!server) return;
      const s = server;
      server = null;
      s.closeAllConnections();
      await new Promise((ok) => s.close(ok));
    },
    give(next: string) { root = next; },
  };
}
type Site = Awaited<ReturnType<typeof serve>>;

const filesOf = (dir: string) => readdirSync(dir, { recursive: true, withFileTypes: true }).filter((e) => e.isFile())
  .map((e) => relative(dir, join(e.parentPath, e.name)).split(sep).join("/"));

/** DIST without its readings, in the scratch folder. */
function copyOf(name: string): string {
  const to = join(SCRATCH, name);
  cpSync(DIST, to, { recursive: true, filter: (from) => from !== join(DIST, "data") });
  return to;
}

/** The next build: every bundle under a new name, each saying it is the second's, and the sw.js that the build's own plugin
 *  makes of the folder. */
async function secondBuild(name: string): Promise<string> {
  const to = copyOf(name);
  const names = readdirSync(join(to, "assets")).filter((f) => f.endsWith(".js")).map((f) => [f, f.replace(/\.js$/, "-2.js")]);
  for (const f of filesOf(to).filter((x) => /\.(html|js)$/.test(x) && x !== "sw.js")) {
    const was = readFileSync(join(to, f), "utf8");
    const now = names.reduce((s, [old, next]) => s.replaceAll(old, next), was) + (f.startsWith("assets/") && f.endsWith(".js") ? "\n;globalThis.secondBuild = true;\n" : "");
    if (now !== was) writeFileSync(join(to, f), now);
  }
  for (const [old, next] of names) renameSync(join(to, "assets", old), join(to, "assets", next));
  const plugin = (viteConfig as any)({ command: "build", mode: "production" }).plugins.find((p: { name: string }) => p.name === "al-mushaf-sw");
  plugin.configResolved({ root: to, build: { outDir: "." } });
  await plugin.closeBundle();
  return to;
}

// --- what is looked at in the page ---------------------------------------------------------------------------------------

/** The page drawn: its number, its paths and a sum of their outlines; null while there is none. */
const DRAWN = `(() => {
  const paths = document.querySelectorAll("#pages .page svg path");
  if (paths.length <= 20 || document.querySelector("#pages .placeholder")) return null;
  let sum = 2166136261;
  for (const p of paths) { const d = p.getAttribute("d") ?? ""; for (let i = 0; i < d.length; i += 7) sum = Math.imul(sum ^ d.charCodeAt(i), 16777619); }
  return { page: document.getElementById("page").value, paths: paths.length, sum: sum >>> 0 };
})()`;
interface Drawn { page: string; paths: number; sum: number }

const drawn = (tab: Tab, page: number, other?: Drawn) =>
  tab.until<Drawn>(`((d) => d && d.page === "${page}" && d.sum !== ${other?.sum ?? -1} ? d : null)(${DRAWN})`, `page ${page} is not drawn`);
const drawnAgain = (tab: Tab, was: Drawn) =>
  tab.until<Drawn>(`((d) => d && d.page === "${was.page}" && d.sum === ${was.sum} && d.paths === ${was.paths} ? d : null)(${DRAWN})`, `page ${was.page} is not drawn as it was`);
const turnTo = (tab: Tab, page: number) => tab.ev(`void (location.hash = "#r=hafs&p=${page}")`);

/** A worker in charge of this page. */
const CHARGE = (ms: number) => `new Promise((ok, no) => {
  const t = setTimeout(() => no(new Error("no worker became active")), ${ms});
  navigator.serviceWorker.ready.then((r) => {
    const look = () => { if (navigator.serviceWorker.controller && r.active.state === "activated") { clearTimeout(t); ok(true); } };
    navigator.serviceWorker.addEventListener("controllerchange", look);
    r.active.addEventListener("statechange", look);
    look();
  });
})`;

/** Every file of the readings this page has loaded is in a cache: waited for by the protocol's word of each store. */
async function kept(tab: Tab): Promise<void> {
  const missing = `Promise.all(performance.getEntriesByType("resource").map((e) => e.name).filter((u) => /\\/data\\/.*\\.json$/.test(u))
    .map(async (u) => (await caches.match(u, { ignoreVary: true })) ? null : new URL(u).pathname)).then((l) => l.filter(Boolean))`;
  for (;;) {
    const stored = tab.next("Storage.cacheStorageContentUpdated", 5000);
    try {
      const left = await tab.ev<string[]>(missing);
      if (!left.length) return;
      await stored.came.catch(() => { throw new Error(`read and not kept: ${left[0]}${left.length > 1 ? ` and ${left.length - 1} more` : ""}`); });
    } finally { stored.drop(); }
  }
}

const shellNames = (tab: Tab) => tab.ev<string[]>(`caches.keys().then((k) => k.filter((n) => n.startsWith("mushaf-shell-")))`);

// --- the steps -----------------------------------------------------------------------------------------------------------

interface Run { tab: Tab; site: Site; first?: Drawn; second?: Drawn }

async function open(browser: Browser, folder: string): Promise<Run> {
  const site = await serve(folder), tab = await browser.tab();
  await tab.call("Storage.trackCacheStorageForOrigin", { origin: site.origin });
  return { site, tab };
}

/** 1. `ms`: how long a worker may take to be in charge. */
async function online(run: Run, ms = 8000): Promise<string> {
  const { tab, site } = run;
  await tab.open(`${site.origin}/read/?sw=1#r=hafs&p=${FIRST}`);
  run.first = await drawn(tab, FIRST);
  await tab.ev(CHARGE(ms));
  // (the shell first: a worker whose install fetches nothing takes charge while files are still coming, which `kept` would trip on)
  const names = await shellNames(tab);
  if (names.length !== 1) throw new Error(`not one shell cache: ${names.join(", ") || "none"}`);
  const held = new Set(await tab.ev<string[]>(`caches.open("${names[0]}").then((c) => c.keys()).then((k) => k.map((r) => new URL(r.url).pathname + new URL(r.url).search))`));
  const files = filesOf(DIST);
  const need = [...PAGES, ...files.filter((f) => (f.startsWith("assets/") && !f.endsWith(".map")) || f.startsWith("licenses/") || f === "manifest.webmanifest").map((f) => `/${f}`)];
  const lacks = need.filter((p) => !held.has(p));
  if (![...held].some((p) => p.startsWith("/hb-madina.otf?v="))) lacks.push("/hb-madina.otf?v=…");
  if (lacks.length) throw new Error(`the shell cache lacks ${lacks[0]}${lacks.length > 1 ? ` and ${lacks.length - 1} more` : ""}`);
  await turnTo(tab, SECOND);
  run.second = await drawn(tab, SECOND, run.first);
  await kept(tab);
  return `pages ${FIRST} and ${SECOND} drawn (${run.first.paths} and ${run.second.paths} paths) and kept, worker in charge, ${names[0]} holds the ${PAGES.length} pages among ${held.size} files`;
}

/** 2. */
async function offline(run: Run): Promise<string> {
  const { tab, site } = run;
  await site.down();
  await tab.offline(true);
  tab.errors.length = 0;
  const title = (f: string) => /<title>([^<]*)<\/title>/.exec(readFileSync(join(DIST, f), "utf8"))![1];
  await tab.reload("/read/");
  await drawnAgain(tab, run.second!);
  await tab.open(`${site.origin}/?home`);
  await tab.until(`location.pathname === "/" && document.title === ${JSON.stringify(title("index.html"))}`, "/ is not the front page");
  await tab.open(`${site.origin}/about/`);
  await tab.until(`location.pathname === "/about/" && document.title === ${JSON.stringify(title("about/index.html"))}`, "/about/ is not the page about it");
  await tab.open(`${site.origin}/read/`);
  await drawnAgain(tab, run.second!);   // (the place kept)
  await turnTo(tab, FIRST);
  await drawnAgain(tab, run.first!);
  await turnTo(tab, NEVER);
  await tab.until(`document.getElementById("error").querySelector("p")?.textContent === ${JSON.stringify(SAID)}`, `page ${NEVER}, never read, does not say it cannot be reached`);
  if (tab.errors.length) throw new Error(`threw: ${tab.errors[0].split("\n")[0]}`);
  return `network cut: /read/ reloaded at page ${SECOND}, /?home and /about/ opened, page ${FIRST} drawn again, page ${NEVER} said it could not be opened, nothing thrown`;
}

/** 3. `next`: the build put in the first's place. */
async function newBuild(run: Run, browser: Browser, next: string): Promise<string> {
  const { tab, site } = run;
  await site.up();
  await tab.offline(false);
  // (a page still loading holds the old worker, and Chrome may then leave even an eager new one waiting)
  await tab.open(`${site.origin}/read/?sw=1#r=hafs&p=${FIRST}`, true);
  await drawn(tab, FIRST);
  await tab.ev(CHARGE(8000));
  const [was] = await shellNames(tab);
  site.give(next);
  await tab.ev(`(async () => {
    const r = await navigator.serviceWorker.getRegistration();
    globalThis.proof = { r, was: r.active };
    await r.update();
    const w = r.installing ?? r.waiting;
    if (!w) throw new Error(r.active === proof.was ? "no new worker was installed" : "the new worker did not wait while the page was open");
    proof.next = w;
    if (w.state === "installing") await new Promise((ok, no) => {
      const t = setTimeout(() => no(new Error("the new worker is still installing")), 8000);
      w.addEventListener("statechange", () => { clearTimeout(t); ok(); });
    });
    if (w.state === "redundant") throw new Error("the new worker failed to install");
    // one that takes over by itself does so once the old one is idle, which it is now: given that long to change
    if (w.state === "installed") await new Promise((ok) => { setTimeout(ok, ${TAKEOVER_MS}); w.addEventListener("statechange", ok); });
  })()`);
  const waits = async () => {
    if (!(await tab.ev<boolean>(`proof.r.waiting === proof.next && proof.next.state === "installed" && proof.r.active === proof.was && navigator.serviceWorker.controller === proof.was`)))
      throw new Error("the new worker did not wait while the page was open");
  };
  await waits();
  // the old build's bundles, which the site no longer has: its own lazy code, then every one of them
  const old = readdirSync(join(DIST, "assets")).filter((f) => !f.endsWith(".map"));
  const lazy = old.find((f) => f.startsWith("pause_table-"))!;
  await tab.ev(`import("/assets/${lazy}").then((m) => { if (!m.table) throw new Error("no table"); })`)
    .catch((e) => { throw new Error(`the open page does not get its own bundles: ${lazy} (${e.message})`); });
  const lost = await tab.ev<string[]>(`Promise.all(${JSON.stringify(old)}.map(async (f) => {
    const r = await fetch("/assets/" + f).catch(() => null);
    return r?.ok && !(r.headers.get("content-type") ?? "").includes("html") ? null : f;
  })).then((l) => l.filter(Boolean))`);
  if (lost.length) throw new Error(`the open page does not get its own bundles: ${lost[0]}`);
  await waits();

  // every page closed: watched from a tab that is not the site's
  const watch = await browser.tab();
  const state = new Map<string, { status: string; url: string }>();
  let changed = () => {};
  watch.on("ServiceWorker.workerVersionUpdated", (p) => { for (const v of p.versions) state.set(v.versionId, { status: v.status, url: v.scriptURL }); changed(); });
  const until = (found: () => string | undefined, what: string) => new Promise<string>((ok, no) => {
    const t = setTimeout(() => no(new Error(what)), 8000);
    (changed = () => { const v = found(); if (v) { clearTimeout(t); changed = () => {}; ok(v); } })();
  });
  await watch.call("ServiceWorker.enable");
  const waiting = await until(() => [...state].find(([, v]) => v.url.startsWith(site.origin) && v.status === "installed")?.[0], "the browser knows of no waiting worker");
  await tab.close();
  await until(() => (state.get(waiting)?.status === "activated" ? waiting : undefined), "the new worker did not take over once every page was closed");
  await watch.close();

  run.tab = await browser.tab();
  await run.tab.open(`${site.origin}/read/?sw=1#r=hafs&p=${FIRST}`);
  await drawn(run.tab, FIRST);
  await run.tab.ev(CHARGE(8000));
  const names = await shellNames(run.tab);
  if (names.length !== 1 || names[0] === was) throw new Error(`the old shell cache is not gone: ${names.join(", ")}`);
  // (with the site down, what is shown is the new worker's shell)
  await site.down();
  await run.tab.offline(true);
  await run.tab.reload("/read/");
  await drawn(run.tab, FIRST);
  const theirs = await run.tab.ev<boolean>(`globalThis.secondBuild === true && [...document.scripts].filter((s) => s.src).every((s) => s.src.endsWith("-2.js"))`);
  if (!theirs) throw new Error("the page opened afterwards is not the new build's");
  if (run.tab.errors.length) throw new Error(`threw: ${run.tab.errors[0].split("\n")[0]}`);
  return `the new worker waited, the open page got its ${old.length} old bundles, and once it was closed the new build's page and bundles were served from ${names[0]}, ${was} gone`;
}

// --- the runs ------------------------------------------------------------------------------------------------------------

async function step(name: string, f: () => Promise<string>): Promise<boolean> {
  try { console.log(`${name}: ok, ${await f()}`); return true; }
  catch (e) { console.log(`${name}: FAILED, ${(e as Error).message}`); return false; }
}

async function proof(browser: Browser): Promise<boolean> {
  const run = await open(browser, DIST);
  try {
    return await step("step 1, online", () => online(run))
      && await step("step 2, offline", () => offline(run))
      && await step("step 3, a new build", async () => newBuild(run, browser, await secondBuild("second")));
  } finally { await run.site.down(); }
}

/** Passes where `f` fails and says what was wanted of it. */
async function caught(what: string, want: RegExp, f: () => Promise<string>): Promise<boolean> {
  let said: string;
  try { await f(); said = "it passed"; }
  catch (e) { said = (e as Error).message; }
  const ok = want.test(said);
  console.log(`self-test, ${what}: ${ok ? "caught" : "NOT CAUGHT"} (${said})`);
  return ok;
}

async function selfTest(browser: Browser): Promise<boolean> {
  const results: boolean[] = [];
  const over = async (folder: string, f: (run: Run) => Promise<void>) => {
    const run = await open(browser, folder);
    try { await f(run); } finally { await run.site.down(); await run.tab.close().catch(() => {}); }
  };

  const empty = copyOf("empty-shell"), sw = readFileSync(join(empty, "sw.js"), "utf8");
  const emptied = sw.replace(/\[\s*"\/",\s*"\/read\/",[^\]]*\]/, "[]");
  if (emptied === sw) throw new Error("self-test: sw.js has no shell list to empty");
  writeFileSync(join(empty, "sw.js"), emptied);
  await over(empty, async (run) => {
    results.push(await caught("the shell list emptied, step 1", /the shell cache lacks \//, () => online(run)));
    results.push(await caught("the shell list emptied, step 2", /^\/read\/ does not open$/, () => offline(run)));
  });

  const none = copyOf("no-worker");
  rmSync(join(none, "sw.js"));
  await over(none, async (run) => {
    results.push(await caught("sw.js removed, step 1", /no worker became active/, () => online(run, 2000)));
    results.push(await caught("sw.js removed, step 2", /^\/read\/ does not open$/, () => offline(run)));
  });

  const eager = await secondBuild("eager");
  writeFileSync(join(eager, "sw.js"), `${readFileSync(join(eager, "sw.js"), "utf8")}\nself.addEventListener("install", () => self.skipWaiting());\n`);
  for (const [what, next, want] of [
    ["a new worker that does not wait, step 3", eager, /did not wait|does not get its own bundles/],
    ["a second build that is the first, step 3", DIST, /no new worker was installed/],
  ] as const) await over(DIST, async (run) => {
    await online(run);
    await run.site.down();
    results.push(await caught(what, want, () => newBuild(run, browser, next)));
  });
  return results.every(Boolean);
}

const t0 = Date.now(), self = process.argv.includes("--self-test"), name = self ? "sw proof self-test" : "sw proof";
const bin = findChrome();
if (!bin) {
  console.log(`${name}: no Chrome (set CHROME to one, or install google-chrome or chromium); nothing was checked`);
  process.exit(3);
}
if (!existsSync(join(DIST, "sw.js"))) {
  console.log(`${name}: web/dist has no sw.js (npm run bundle)`);
  process.exit(1);
}
rmSync(SCRATCH, { recursive: true, force: true });
mkdirSync(SCRATCH, { recursive: true });
let passed = false, browser: Browser | null = null;
try {
  browser = await launch(bin, join(SCRATCH, "profile"));
  passed = await (self ? selfTest(browser) : proof(browser));
} catch (e) {
  console.log(`${name}: ${(e as Error).message}`);
} finally {
  await browser?.close();
  rmSync(SCRATCH, { recursive: true, force: true, maxRetries: 3 });
}
console.log(`${name}: ${passed ? "passed" : "FAILED"} in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
process.exit(passed ? 0 : 1);
