/** The service worker (src/sw.ts): what it does with each request, what it will keep, and that a page and the data it
 *  reads do not mix across a deploy. The caches and the network are stand-ins. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { beyondCap, cacheable, carryOver, DATA_CACHE, DATA_MAX, namedIn, rightBytes, route, selfRemove, shellOf, strangers, SW_HEADERS, worker } from "../src/sw.ts";
import { shouldRegister } from "../src/sw.register.ts";
import viteConfig, { SW_OFF } from "../vite.config.ts";
import { baseOf, LAYOUTS } from "../scripts/site_files.ts";
import { dataPath, indexFiles } from "../src/readings.ts";
import { publishedIndex } from "../scripts/node.ts";

const O = "https://site.test";
const get = (path: string, more: object = {}) => ({ url: new URL(path, O).href, method: "GET", mode: "cors", ...more });
const nav = (path: string) => get(path, { mode: "navigate" });
const hex = (s: string) => createHash("sha256").update(s).digest("hex").slice(0, 16);

test("which requests are whose", () => {
  const of = (p: string) => route(get(p), O);
  assert.equal(route(nav("/"), O), "page");
  assert.equal(route(nav("/?sw=1#r=warsh"), O), "page");
  for (const p of ["/index.html", "/read/", "/read/?dev", "/read/index.html", "/?home", "/about/", "/about/index.html", "/ar/", "/ar/about/", "/ar/about/index.html"]) assert.equal(route(nav(p), O), "page", p);
  for (const p of ["/reader", "/reader/", "/read/other.html", "/landing/og.0123456789abcdef.png"]) assert.equal(route(nav(p), O), "pass", p);
  // the landing page's pictures, by their content; the list of them beside them is not one
  for (const p of ["/landing/og.0123456789abcdef.png", "/landing/fatihah.0123456789abcdef.svg"]) assert.equal(of(p), "fixed", p);
  for (const p of ["/landing/pictures.json", "/landing/og.png", "/landing/og.0123.png"]) assert.equal(of(p), "pass", p);
  for (const p of ["/assets/reader-abc.js", "/hb-madina.otf?v=123", ...["text/p001-008", "stop/00", "pages/madinah15/001", "options/indopak13/hafs", "more/shawahid", "search"].map((f) => `/data/v6/${f}.0123456789abcdef.json`)])
    assert.equal(of(p), "fixed", p);
  for (const p of ["/site.json", "/data/v6/index.json", "/ayat/kufi.json", "/manifest.webmanifest"])
    assert.equal(of(p), "fresh", p);
  // not ours: another site, a POST, a page that is not the reader, the font with no hash, the worker itself
  assert.equal(route({ url: "https://other.test/assets/x.js", method: "GET" }, O), "pass");
  assert.equal(route({ ...get("/site.json"), method: "POST" }, O), "pass");
  // the licence texts and QUL's credit, read by the app or opened as a page, are kept; another text is not
  for (const p of ["/hb-madina.otf.LICENSE.txt", "/indopak.otf.LICENSE.txt", "/amiri.woff2.LICENSE.txt", "/licenses/harfbuzz.txt", "/indopak16/CREDIT.txt"])
    assert.deepEqual([route(nav(p), O), of(p)], ["fixed", "fixed"], p);
  for (const p of ["/notes.txt", "/robots.txt", "/data/LICENSE.txt", "/licenses/a/b.txt", "/indopak13/notes.txt"]) assert.deepEqual([route(nav(p), O), of(p)], ["pass", "pass"], p);
  for (const p of ["/hb-madina.otf", "/sw.js", "/build.json"]) assert.equal(of(p), "pass", p);
  assert.equal(of("/data/v6/text/00.0123.json"), "pass", "a name that is not a content hash is not kept for good");
  // what an older page still asks for is the browser's business
  for (const p of ["/pack/v5/index.json", "/pack/v5/options/hafs.0123456789abcdef.json", "/stop/v1/index.json", "/page/madinah15/hafs_p001.json"]) assert.equal(of(p), "pass", p);
});

test("every layout's files are routed as the first's are, the second font too", () => {
  const of = (p: string) => route(get(p), O);
  for (const id of LAYOUTS) {
    const b = baseOf(id);
    for (const p of [`${b}/site.json`, `${b}/ayat/kufi.json`]) assert.equal(of(p), "fresh", p);
  }
  assert.equal(of("/indopak.otf?v=123"), "fixed");
  // not ours: the font with no hash, a prefix no layout has, a layout's copy of what is at the root once
  for (const p of ["/indopak.otf", "/other13/site.json", "/indopak13/data/v6/index.json", "/indopak13/data/v6/text/00.0123456789abcdef.json", "/indopak13/manifest.webmanifest"])
    assert.equal(of(p), "pass", p);
});

test("the second font is not of the shell: kept when used, past a new build's worker, one version of it", async () => {
  assert.ok(!shellOf(["index.html", "hb-madina.otf", "indopak.otf", "indopak13/site.json"], "abc").some((p) => p.includes("indopak")));
  const font = () => new Response("glyphs", { headers: { "content-type": "font/otf" } });
  const caches = fakeCaches();
  const old = rig({ ...site(), "/indopak.otf": font }, { caches });
  await old.w.install();
  await old.ask(get("/indopak.otf?v=1")); await old.settle();
  assert.deepEqual([...caches.all.get(DATA_CACHE)!.keys()], [`${O}/indopak.otf?v=1`]);
  assert.ok(![...caches.all.get(old.w.shellName)!.keys()].some((k) => k.includes("indopak")));
  const next = rig({ ...site(), "/indopak.otf": font }, { id: "two", caches });
  await next.w.install();
  await next.w.activate();
  next.net.down = true;
  assert.equal((await next.ask(get("/indopak.otf?v=1"))).text, "glyphs", "offline after an update");
  // a font that cannot be had leaves the one there; a new one replaces it
  await assert.rejects(next.ask(get("/indopak.otf?v=2")), /Failed to fetch/);
  next.net.down = false;
  await next.ask(get("/indopak.otf?v=2")); await next.settle();
  assert.deepEqual([...caches.all.get(DATA_CACHE)!.keys()], [`${O}/indopak.otf?v=2`]);
});

test("only a whole, successful, same-origin answer of the right sort is kept", () => {
  const r = (status: number, type: string, ct: string, redirected = false) => ({ status, type, redirected, headers: new Headers({ "content-type": ct }) });
  assert.ok(cacheable("fixed", r(200, "basic", "application/json")));
  assert.ok(cacheable("page", r(200, "basic", "text/html; charset=utf-8")));
  assert.ok(!cacheable("fixed", r(404, "basic", "application/json")), "an error");
  assert.ok(!cacheable("fresh", r(500, "basic", "application/json")));
  assert.ok(!cacheable("fixed", r(0, "opaque", "")), "an opaque answer");
  assert.ok(!cacheable("fixed", r(200, "basic", "application/json", true)), "a redirect");
  assert.ok(!cacheable("fixed", r(200, "basic", "text/html")), "a web page where a file was asked for");
  assert.ok(!cacheable("fresh", r(200, "default", "TEXT/HTML")));
  assert.ok(!cacheable("page", r(200, "basic", "application/json")), "a page that is not one");
});

test("a content-named file's bytes are checked against its name", async () => {
  const path = `/data/v6/text/00.${hex("abc")}.json`;
  const b = (s: string) => new TextEncoder().encode(s).buffer as ArrayBuffer;
  assert.ok(await rightBytes(path, b("abc")));
  assert.ok(!(await rightBytes(path, b("abd"))), "one byte off");
  assert.ok(!(await rightBytes(path, b("ab"))), "cut short");
});

test("the shell, another build's page, the cap and the carry-over", () => {
  assert.deepEqual(shellOf(["sw.js", "index.html", "assets/b.js", "assets/a.js", "assets/a.js.map", "hb-madina.otf", "site.json", "icons/i.png", "icons/screenshot-wide.webp", "manifest.webmanifest", "data/v6/index.json"], "abc"),
    ["/", "/read/", "/about/", "/ar/", "/ar/about/", "/privacy/", "/ar/privacy/", "/assets/a.js", "/assets/b.js", "/hb-madina.otf?v=abc", "/icons/i.png", "/manifest.webmanifest"]);
  assert.deepEqual(shellOf(["licenses/wujuh.txt", "indopak.otf.LICENSE.txt", "indopak16/CREDIT.txt", "robots.txt"], null).filter((p) => p.endsWith(".txt")),
    ["/indopak.otf.LICENSE.txt", "/indopak16/CREDIT.txt", "/licenses/wujuh.txt"], "the licence texts go in with the shell")
  assert.ok(!shellOf(["index.html", "read/index.html", "landing/og.0123456789abcdef.png", "landing/pictures.json"], null).some((p) => p.includes("landing")), "the pictures are not of the shell");
  const html = '<script type="module" src="/assets/a.js"></script><link rel="modulepreload" href="/assets/b.js">';
  assert.deepEqual(strangers(html, ["/", "/assets/a.js", "/assets/b.js"]), []);
  assert.deepEqual(strangers(html, ["/", "/assets/a.js"]), ["/assets/b.js"]);

  const f = (n: number) => `${O}/data/v6/text/${n}.000000000000000${n}.json`;
  assert.deepEqual(beyondCap([`${O}/site.json`, f(1), f(2), f(3)], 2), [f(1)], "the oldest, and never an index");
  assert.deepEqual(beyondCap([f(1), f(2)], 2), []);

  const e = (what: string, n: number) => ({ file: `${what}.000000000000000${n}.json` }), at = (what: string, n: number) => `/data/v6/${e(what, n).file}`;
  const was = { parts: [{ text: e("text/00", 1), stop: e("stop/00", 1) }, { text: e("text/01", 1) }], layouts: { a: { pages: [e("pages/a/001", 1)], options: { hafs: e("options/a/hafs", 1) } } } };
  const now = { parts: [{ text: e("text/00", 2), stop: e("stop/00", 1) }, { text: e("text/01", 2) }], layouts: { a: { pages: [], options: { hafs: e("options/a/hafs", 2) } } } };
  const held = new Set([at("text/00", 1), at("stop/00", 1), at("options/a/hafs", 1), at("pages/a/001", 1)]);
  assert.deepEqual(carryOver(was, now, "/data/v6/", held), [at("text/00", 2), at("options/a/hafs", 2)], "what was held and changed; not the unchanged, not the never read, not what there is no more");
  assert.deepEqual(carryOver(was, was, "/data/v6/", held), []);
  assert.deepEqual(carryOver(was, now, "/data/v6/", new Set([...held, at("text/00", 2)])), [at("options/a/hafs", 2)], "what is in already is not fetched");
});

test("the published index: every file it lists is found, is kept for good, and two builds of them are within the cap", { skip: !publishedIndex() && "nothing published (npm run assets)" }, () => {
  const index = publishedIndex()!, base = `/${dataPath()}`, files = indexFiles(index).map((e) => base + e.file);
  assert.deepEqual([...namedIn(index, base).values()].sort(), [...files].sort());
  for (const f of files) assert.equal(route(get(f), O), "fixed", f);
  assert.ok(files.length * 2 <= DATA_MAX, `${files.length} files`);
});

// --- the worker with stand-ins ----------------------------------------------------------------------------------

function fakeCaches() {
  const all = new Map<string, Map<string, Response>>();
  const url = (k: any) => (typeof k === "string" ? k : k.url);
  const open = async (name: string) => {
    if (!all.has(name)) all.set(name, new Map());
    const m = all.get(name)!;
    return {
      match: async (k: any) => m.get(url(k))?.clone(),
      put: async (k: any, r: Response) => { const body = await r.arrayBuffer(); m.delete(url(k)); m.set(url(k), new Response(body, r)); },
      delete: async (k: any) => m.delete(url(k)),
      keys: async () => [...m.keys()].map((u) => ({ url: u })),
    };
  };
  return {
    all,
    storage: {
      open, keys: async () => [...all.keys()], delete: async (n: string) => all.delete(n),
      match: async (k: any) => { for (const m of all.values()) { const r = m.get(url(k)); if (r) return r.clone(); } return undefined; },
    } as unknown as CacheStorage,
  };
}
const json = (v: unknown) => new Response(typeof v === "string" ? v : JSON.stringify(v), { headers: { "content-type": "application/json" } });
const htm = (s: string) => new Response(s, { headers: { "content-type": "text/html" } });
const gone = () => new Response("<h1>Not found</h1>", { status: 404, headers: { "content-type": "text/html" } });

/** A site (path → answer) that can be taken down or made slow; a worker over it. */
function rig(files: Record<string, () => Response>, opts: { id?: string; shell?: string[]; caches?: ReturnType<typeof fakeCaches> } = {}) {
  const caches = opts.caches ?? fakeCaches();
  const net = { down: false, hang: false, asked: [] as string[] };
  const w = worker({
    origin: O, id: opts.id ?? "one", shell: opts.shell ?? ["/", "/read/", "/about/", "/assets/app-1.js"], caches: caches.storage, timeoutMs: 20,
    fetch: async (input: any) => {
      const u = new URL(typeof input === "string" ? input : input.url, O);
      net.asked.push(u.pathname);
      if (net.down) throw new TypeError("Failed to fetch");
      if (net.hang) return new Promise<Response>(() => {});
      return files[u.pathname]?.() ?? gone();
    },
  });
  const waits: Promise<unknown>[] = [];
  const ask = async (req: ReturnType<typeof get>, client = "c", resulting = "c") => {
    const r = await w.respond(req, client, resulting, (p) => waits.push(p))!;
    const text = await r.text();
    return { status: r.status, text };
  };
  const settle = async () => { while (waits.length) await waits.shift(); };
  return { w, caches, net, ask, settle };
}
const SHELL_HTML = '<script src="/assets/app-1.js"></script>one';
const APP_HTML = '<script src="/assets/app-1.js"></script>the app', ABOUT_HTML = "about it";
const site = () => ({ "/": () => htm(SHELL_HTML), "/read/": () => htm(APP_HTML), "/about/": () => htm(ABOUT_HTML), "/assets/app-1.js": () => new Response("code", { headers: { "content-type": "text/javascript" } }) });

test("install takes the whole shell or nothing", async () => {
  const good = rig(site());
  await good.w.install();
  assert.equal(good.caches.all.get(good.w.shellName)!.size, 4);
  const noApp: Record<string, () => Response> = site();
  delete noApp["/read/"];
  await assert.rejects(rig(noApp).w.install(), /\/read\//);
  await assert.rejects(rig({ ...site(), "/read/": () => htm('<script src="/assets/app-2.js"></script>') }).w.install(), /read\/index\.html is another build's/);
  const missing: Record<string, () => Response> = site();
  delete missing["/assets/app-1.js"];
  await assert.rejects(rig(missing).w.install(), /app-1\.js/);
  await assert.rejects(rig({ ...site(), "/assets/app-1.js": () => htm("the app's page") }).w.install(), /app-1\.js/, "a web page in its place");
  await assert.rejects(rig({ ...site(), "/": () => htm('<script src="/assets/app-2.js"></script>') }).w.install(), /another build/, "a deploy between the worker and its files");
});

test("the page: the network's when it answers, else this worker's own shell and never a newer one's", async () => {
  const r = rig({ ...site() });
  await r.w.install();
  // a newer worker is waiting, with its own index.html
  await (await r.caches.storage.open("mushaf-shell-two")).put(`${O}/`, htm("two"));
  const files = rig({ ...site(), "/": () => htm("two") }, { caches: r.caches });
  assert.equal((await files.ask(nav("/"))).text, "two", "online: the network's");
  assert.equal(await (await (await r.caches.storage.open(r.w.shellName)).match(`${O}/`))!.text(), SHELL_HTML, "and it is not stored");
  r.net.down = true;
  assert.equal((await r.ask(nav("/?rawi=hafs"))).text, SHELL_HTML, "offline");
  r.net.down = false; r.net.hang = true;
  assert.equal((await r.ask(nav("/"))).text, SHELL_HTML, "no answer in time");
  const broken = rig({ "/": () => new Response("oops", { status: 503 }) }, { caches: r.caches });
  assert.equal((await broken.ask(nav("/"))).text, SHELL_HTML, "a server error");
});

test("each of the pages is answered by its own, by every address it is asked for", async () => {
  const r = rig(site());
  await r.w.install();
  r.net.down = true;
  for (const p of ["/", "/index.html", "/?home"]) assert.equal((await r.ask(nav(p))).text, SHELL_HTML, p);
  for (const p of ["/read/", "/read/index.html", "/read/?dev"]) assert.equal((await r.ask(nav(p))).text, APP_HTML, p);
  for (const p of ["/about/", "/about/index.html"]) assert.equal((await r.ask(nav(p))).text, ABOUT_HTML, p);
});

test("offline, a page asked for without its last slash is sent on to the page's own address", async () => {
  const r = rig(site());
  await r.w.install();
  const sent = async (p: string) => {
    const a = (await r.w.respond(nav(p), "c", "c", () => {}))!;
    return [a.status, a.headers.get("location")];
  };
  r.net.down = true;
  // (left to the network, `respond` gives null and the browser shows its own error)
  for (const [p, to] of [["/read", "/read/"], ["/about", "/about/"], ["/read?dev", "/read/?dev"]]) assert.deepEqual(await sent(p), [308, O + to], p);
  assert.equal(route(nav("/reader"), O), "pass", "not one of the pages");
  // online the site's own redirect stands: a navigation's redirect reaches the worker unread, as "opaqueredirect"
  const theirs = { ok: false, type: "opaqueredirect" } as Response;
  const online = rig({ ...site(), "/read": () => theirs }, { caches: r.caches });
  assert.equal(await online.w.respond(nav("/read"), "c", "c", () => {}), theirs);
});

test("a reader whose worker is from when the app was at / comes through", async () => {
  const OLD = '<script src="/assets/old.js"></script>the app at /';
  const code = () => new Response("code", { headers: { "content-type": "text/javascript" } });
  const caches = fakeCaches();
  // the worker he has: the shell of one page, the app, at / (what it does with / is what this one does)
  const before = { id: "before", shell: ["/", "/assets/old.js"], caches };
  await rig({ "/": () => htm(OLD), "/assets/old.js": code }, before).w.install();
  // online after the deploy: the network's / (the landing page, which sends him on), and /read/ from the network
  const old = rig(site(), before);
  assert.equal((await old.ask(nav("/"))).text, SHELL_HTML);
  assert.equal((await old.ask(nav("/read/"))).text, APP_HTML);
  // offline: the app he has, at /
  old.net.down = true;
  assert.equal((await old.ask(nav("/"))).text, OLD);
  // the new worker, installed beside it and in charge at the next launch: both pages offline, the old shell gone
  const next = rig(site(), { id: "after", caches });
  await next.w.install();
  await next.w.activate();
  assert.deepEqual([...caches.all.keys()], ["mushaf-shell-after"]);
  next.net.down = true;
  assert.equal((await next.ask(nav("/read/"))).text, APP_HTML);
  assert.equal((await next.ask(nav("/"))).text, SHELL_HTML);
  // a deploy that fails half way through installing leaves him the app he has
  const half = fakeCaches(), was = { ...before, caches: half };
  await rig({ "/": () => htm(OLD), "/assets/old.js": code }, was).w.install();
  await assert.rejects(rig({ "/": () => htm(SHELL_HTML), "/assets/app-1.js": code }, { id: "after", caches: half }).w.install(), /read/);
  const still = rig({}, was);
  still.net.down = true;
  assert.equal((await still.ask(nav("/"))).text, OLD);
});

test("a landing page's picture is kept when it is seen, and is there offline", async () => {
  const path = "/landing/fatihah.0123456789abcdef.svg";
  const r = rig({ ...site(), [path]: () => new Response("<svg/>", { headers: { "content-type": "image/svg+xml" } }) });
  await r.w.install();
  assert.ok(![...r.caches.all.get(r.w.shellName)!.keys()].some((k) => k.includes("/landing/")), "not at install");
  await r.ask(get(path)); await r.settle();
  r.net.down = true;
  assert.equal((await r.ask(get(path))).text, "<svg/>");
  await assert.rejects(r.ask(get("/landing/fatihah.fedcba9876543210.svg")), /Failed to fetch/, "one never seen is not there");
});

test("the worker of a build is another where any page is another", async () => {
  const plugin = (viteConfig as any)({ command: "build", mode: "production" }).plugins.find((p: { name: string }) => p.name === "al-mushaf-sw");
  const built = async (landing: string, app: string, about = "about", arabic = "ar") => {
    const dir = mkdtempSync(join(tmpdir(), "al-mushaf-sw-"));
    try {
      for (const d of ["read", "about", "privacy", "ar", "ar/about", "ar/privacy"]) mkdirSync(join(dir, d));
      for (const f of ["ar/index.html", "ar/about/index.html", "privacy/index.html", "ar/privacy/index.html"]) writeFileSync(join(dir, f), arabic);
      writeFileSync(join(dir, "about/index.html"), about);
      writeFileSync(join(dir, "index.html"), landing);
      writeFileSync(join(dir, "read/index.html"), app);
      plugin.configResolved({ root: dir, build: { outDir: "." } });
      await plugin.closeBundle();
      return readFileSync(join(dir, "sw.js"), "utf8");
    } finally { rmSync(dir, { recursive: true, force: true }); }
  };
  const id = (code: string) => code.match(/"([0-9a-f]{12})"/)![1];
  const one = await built("landing", "app");
  assert.match(one, /"\/",\s*"\/read\/",\s*"\/about\/",\s*"\/ar\/",\s*"\/ar\/about\/",\s*"\/privacy\/",\s*"\/ar\/privacy\/"/, "the shell holds them");
  assert.equal(id(await built("landing", "app")), id(one));
  assert.notEqual(id(await built("landing 2", "app")), id(one));
  assert.notEqual(id(await built("landing", "app 2")), id(one));
  assert.notEqual(id(await built("landing", "app", "about 2")), id(one));
  assert.notEqual(id(await built("landing", "app", "about", "ar 2")), id(one));
});

test("a page from the cache reads the cached index; a page from the network reads the network's", async () => {
  const r = rig({ ...site(), "/data/v6/index.json": () => json({ n: 1 }) });
  await r.w.install();
  await r.ask(get("/data/v6/index.json"), "first"); await r.settle();
  const next = rig({ ...site(), "/data/v6/index.json": () => json({ n: 2 }) }, { caches: r.caches });
  assert.equal((await next.ask(get("/data/v6/index.json"), "online")).text, '{"n":2}', "network first");
  await next.settle();
  // the shell from the cache (the network slow for the page only), then the index
  const slow = rig({ ...site(), "/data/v6/index.json": () => json({ n: 3 }) }, { caches: r.caches });
  slow.net.hang = true;
  await slow.ask(nav("/"), "", "old");
  slow.net.hang = false;
  assert.equal((await slow.ask(get("/data/v6/index.json"), "old")).text, '{"n":2}', "the cached page reads the cache");
  await slow.settle();
  assert.equal((await slow.ask(get("/data/v6/index.json"), "other")).text, '{"n":3}');
  // a web page or an error in place of the index: the cached one, and it stays
  const bad = rig({ ...site(), "/data/v6/index.json": () => htm("sign in to this network") }, { caches: r.caches });
  assert.equal((await bad.ask(get("/data/v6/index.json"), "x")).text, '{"n":3}');
  await bad.settle();
  assert.equal(await (await (await r.caches.storage.open(DATA_CACHE)).match(`${O}/data/v6/index.json`))!.text(), '{"n":3}');
});

test("a changed index replaces the cached one only when the files that were read are in again", async () => {
  const file = (body: string) => `text/00.${hex(body)}.json`;
  const index = (body: string) => JSON.stringify({ parts: [{ words: 1, text: { file: file(body) } }] });
  const serve = (body: string, withFile: boolean) => ({
    "/data/v6/index.json": () => json(index(body)),
    ...(withFile ? { [`/data/v6/${file(body)}`]: () => json(body) } : {}),
  });
  const caches = fakeCaches();
  const cached = async () => (await (await caches.storage.open(DATA_CACHE)).match(`${O}/data/v6/index.json`))!.text();
  const first = rig(serve("v1", true), { caches });
  await first.ask(get("/data/v6/index.json")); await first.ask(get(`/data/v6/${file("v1")}`)); await first.settle();
  // the new file cannot be had: the old index stays, so offline still reads what was read
  const half = rig(serve("v2", false), { caches });
  await half.ask(get("/data/v6/index.json")); await half.settle();
  assert.equal(await cached(), index("v1"));
  // nor on a save-data connection, or where the file is not the bytes its name says
  const wrong = rig({ ...serve("v2", false), [`/data/v6/${file("v2")}`]: () => json("v9") }, { caches });
  await wrong.ask(get("/data/v6/index.json")); await wrong.settle();
  assert.equal(await cached(), index("v1"));
  const whole = rig(serve("v2", true), { caches });
  await whole.ask(get("/data/v6/index.json")); await whole.settle();
  assert.equal(await cached(), index("v2"));
  whole.net.down = true;
  assert.equal((await whole.ask(get(`/data/v6/${file("v2")}`))).text, "v2", "offline, with the new name");
  // the replaced file stays while a page may still read the old index, and goes with the next change of it
  const held = () => [...caches.all.get(DATA_CACHE)!.keys()].filter((u) => !u.endsWith("index.json"));
  assert.deepEqual(held().sort(), [`${O}/data/v6/${file("v1")}`, `${O}/data/v6/${file("v2")}`].sort());
  const third = rig(serve("v3", true), { caches });
  await third.ask(get("/data/v6/index.json")); await third.settle();
  assert.deepEqual(held().sort(), [`${O}/data/v6/${file("v2")}`, `${O}/data/v6/${file("v3")}`].sort());
});

test("content files: cache first; an error, a web page or wrong bytes are never kept; the oldest go past the cap", async () => {
  const path = (body: string) => `/data/v6/text/00.${hex(body)}.json`;
  const r = rig({ [path("a")]: () => json("a"), [path("b")]: () => htm("b"), [path("c")]: () => json("not c") });
  assert.equal((await r.ask(get(path("a")))).text, "a"); await r.settle();
  r.net.down = true;
  assert.equal((await r.ask(get(path("a")))).text, "a", "from the cache");
  await assert.rejects(r.ask(get(path("a"), { cache: "reload" })), /Failed to fetch/, "a retry goes to the network");
  r.net.down = false;
  for (const b of ["b", "c", "d"]) await r.ask(get(path(b)));   // a web page, wrong bytes, a 404
  await r.settle();
  assert.deepEqual([...r.caches.all.get(DATA_CACHE)!.keys()], [`${O}${path("a")}`]);

  const caches = fakeCaches(), names = ["1", "2", "3"];
  const w = worker({ origin: O, id: "one", shell: [], caches: caches.storage, max: 2, fetch: async (i: any) => json(names.find((n) => (i.url ?? i).includes(hex(n)))!) });
  await w.keep(names.map((n) => `${O}${path(n)}`));
  assert.deepEqual([...caches.all.get(DATA_CACHE)!.keys()], [`${O}${path("2")}`, `${O}${path("3")}`]);
});

test("activate drops our old caches and no one else's; the switched-off worker drops all of ours and unregisters", async () => {
  const caches = fakeCaches();
  for (const n of ["mushaf-shell-old", "mushaf-data-v1", "mushaf-shell-one", DATA_CACHE, "another-app"]) await caches.storage.open(n);
  await rig({}, { caches }).w.activate();
  assert.deepEqual([...caches.all.keys()].sort(), ["another-app", DATA_CACHE, "mushaf-shell-one"].sort());
  let unregistered = false;
  await selfRemove(caches.storage, { unregister: async () => (unregistered = true) });
  assert.deepEqual([...caches.all.keys()], ["another-app"]);
  assert.ok(unregistered);
});

test("registered in the web build only, and not for a driven browser unless ?sw=1", () => {
  const nav = { serviceWorker: {}, webdriver: false };
  assert.ok(shouldRegister(nav, ""));
  assert.ok(!shouldRegister({ ...nav, webdriver: true }, ""));
  assert.ok(shouldRegister({ ...nav, webdriver: true }, "?sw=1"));
  assert.ok(!shouldRegister({ webdriver: false }, "?sw=1"), "no service workers in this browser");
  const sw = (command: "build" | "serve", mode: string) => (viteConfig as any)({ command, mode }).define.__SW__;
  assert.equal(sw("build", "production"), String(!SW_OFF));
  assert.equal(sw("serve", "development"), "false");
  assert.equal(sw("build", "app"), "false");
});

test("the app build drops the site's install tags and keeps the rest of the head", () => {
  const plugin = (viteConfig as any)({ command: "build", mode: "app" }).plugins[0];
  const html = `<head>\n  <meta name="viewport" content="x">\n  <link rel="manifest" href="/manifest.webmanifest">\n  <link rel="icon" href="/favicon.ico" sizes="32x32">\n  <link rel="icon" href="/icons/tab-2.svg" type="image/svg+xml">\n  <link rel="apple-touch-icon" href="/apple-touch-icon.png">\n  <meta name="mobile-web-app-capable" content="yes">\n  <meta name="apple-mobile-web-app-title" content="Wujūh">\n  <title>Wujūh</title>\n</head>\n<script type="module" src="/src/web.ts"></script>`;
  assert.equal(plugin.transformIndexHtml.handler(html), `<head>\n  <meta name="viewport" content="x">\n  <title>Wujūh</title>\n</head>\n<script type="module" src="/src/app.ts"></script>`);
});

const published = fileURLToPath(new URL("../public/_headers", import.meta.url));
const stale = existsSync(published) && readFileSync(published, "utf8").includes("/sw.js") ? false : "web/public/ not built with the worker's header: npm run assets";
test("sw.js is revalidated on every visit", () => {
  assert.match(SW_HEADERS, /^\/sw\.js\n {2}Cache-Control: no-cache\n$/);
  // assets.mjs puts the lines in _headers
  assert.match(readFileSync(fileURLToPath(new URL("../scripts/assets.mjs", import.meta.url)), "utf8"), /assetHeaders\(\) \+ SW_HEADERS\)/);
});
test("published (npm run assets): _headers carries them", { skip: stale }, () => {
  assert.ok(readFileSync(published, "utf8").includes(SW_HEADERS));
});
