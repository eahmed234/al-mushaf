/** Failures before the reader is on screen (audit 2026-12-17 §2): a file that is missing, a web page where a file should be,
 *  a stall, a lost connection, and the error box that names the cause. Each test feeds the loader an input that must not
 *  get through. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { fetchBytes, fetchJson, during, LoadError, StartupError, startupMessage } from "../src/load.ts";
import { startupErrorHtml } from "../src/startup.ts";
import { StorageError } from "../src/store.ts";
import { versionLine, versionSaid } from "../src/version.ts";

const here = (f: string) => fileURLToPath(new URL(`../${f}`, import.meta.url));
const reply = (body: string, status = 200, type = "application/json"): typeof fetch =>
  async () => new Response(body, { status, headers: { "content-type": type } });
const opts = (f: typeof fetch, more = {}) => ({ what: "the pack index", fetch: f, retryMs: 0, headersMs: 100, stallMs: 100, ...more });
const kind = async (p: Promise<unknown>) => { try { await p; return "ok"; } catch (e) { return e instanceof LoadError ? e.kind : `other: ${e}`; } };

test("fetchJson tells a missing file, a web page, an error status, a stall, a lost connection and a bad file apart", async () => {
  assert.deepEqual(await fetchJson("/x", opts(reply('{"a":1}'))), { a: 1 });
  assert.equal(await kind(fetchJson("/x", opts(reply("<!doctype html>", 404, "text/html")))), "missing");
  // the case the site had before 404.html: 200 and the app's own page
  assert.equal(await kind(fetchJson("/x", opts(reply("<!doctype html><title>Wujūh</title>", 200, "text/html; charset=utf-8")))), "html");
  assert.equal(await kind(fetchJson("/x", opts(reply("", 500)))), "http");
  assert.equal(await kind(fetchJson("/x", opts(reply("not json")))), "bad");
  assert.equal(await kind(fetchJson("/x", opts(async () => { throw new TypeError("Failed to fetch"); }))), "network");
  const hang: typeof fetch = (_u, i) => new Promise((_, no) => i?.signal?.addEventListener("abort", () => no(i.signal!.reason)));
  assert.equal(await kind(fetchJson("/x", opts(hang))), "timeout");
});

test("a body that stalls after the headers is a timeout too", async () => {
  const slow: typeof fetch = async (_u, i) => {
    const body = new ReadableStream({ start(c) { i?.signal?.addEventListener("abort", () => c.error(i.signal!.reason)); } });
    return new Response(body, { headers: { "content-type": "application/octet-stream" } });
  };
  assert.equal(await kind(fetchBytes("/x", opts(slow, { what: "the font" }))), "timeout");
});

/** A body of `n` chunks, one every `gapMs`; with `stopAfter` it goes silent after that many chunks and never closes. */
const trickle = (n: number, gapMs: number, stopAfter?: number) => {
  let i = 0;
  return new ReadableStream<Uint8Array>({
    async pull(c) {
      if (stopAfter !== undefined && i >= stopAfter) return new Promise<void>(() => {});
      if (i >= n) return c.close();
      await new Promise((ok) => setTimeout(ok, gapMs));
      c.enqueue(new TextEncoder().encode(i++ === 0 ? "[0" : ",0"));
      if (i === n) c.enqueue(new TextEncoder().encode("]"));
    },
  });
};
const serve = (body: () => ReadableStream<Uint8Array>): typeof fetch => async () => new Response(body(), { headers: { "content-type": "application/json" } });

test("a slow body that keeps moving loads, however long it takes in all (the limit is on silence)", async () => {
  // 40 chunks, one every 30 ms: 1.2 s in all, eight times the 150 ms stall limit, and no gap longer than the limit
  const got = await fetchJson<number[]>("/x", opts(serve(() => trickle(40, 30)), { stallMs: 150, tries: 1 }));
  assert.equal(got.length, 40);
  const bytes = await fetchBytes("/x", opts(serve(() => trickle(40, 30)), { stallMs: 150, tries: 1, what: "the font" }));
  assert.ok(bytes.length > 40);
});

test("a body that stops half way is a timeout, after the bytes that did come", async () => {
  const t0 = Date.now();
  assert.equal(await kind(fetchJson("/x", opts(serve(() => trickle(40, 30, 10)), { stallMs: 200, tries: 1 }))), "timeout");
  assert.ok(Date.now() - t0 < 1000, "it gave up on the silence, it did not wait the 1.2 s the whole body would take");
  await assert.rejects(fetchJson("/x", opts(serve(() => trickle(40, 30, 10)), { stallMs: 200, tries: 1 })), /the download stalled: no data for 0\.2 s/);
});

test("a stall or a lost connection is tried again; a missing file or a web page is not", async () => {
  let n = 0;
  const flaky: typeof fetch = async () => { if (n++ === 0) throw new TypeError("reset"); return new Response('{"ok":true}', { headers: { "content-type": "application/json" } }); };
  assert.deepEqual(await fetchJson("/x", opts(flaky)), { ok: true });
  assert.equal(n, 2);
  let m = 0;
  const gone: typeof fetch = async () => { m++; return new Response("", { status: 404 }); };
  assert.equal(await kind(fetchJson("/x", opts(gone))), "missing");
  assert.equal(m, 1, "a 404 is an answer");
});

test("the message names the file and the cause", () => {
  const e = new LoadError("missing", "the pack index");
  assert.match(e.message, /the pack index is not on the site \(HTTP 404\)/);
  assert.match(new LoadError("html", "the font").message, /the font: .*web page/);
  assert.match(new LoadError("timeout", "site.json").message, /site\.json did not arrive in time/);
  assert.match(new LoadError("network", "the font", "Failed to fetch").message, /no connection while loading the font \(Failed to fetch\)/);
});

test("a step that is not a fetch is named when it fails; a startup error keeps its own words", async () => {
  await assert.rejects(during("the text shaper would not start", async () => { throw new Error("wasm: bad magic"); }), (e: Error) => e instanceof StartupError && e.message === "the text shaper would not start: wasm: bad magic");
  const own = new LoadError("missing", "the font");
  await assert.rejects(during("x", Promise.reject(own)), (e) => e === own);
  assert.match(startupMessage(new TypeError("x is not a function")), /^unexpected error: x is not a function/);
});

test("the start-up box says what to do; the file and the cause are for ?dev", () => {
  const offline = startupErrorHtml(new LoadError("network", "the font", "Failed to fetch"));
  assert.match(offline, /The reader could not start\./);
  assert.match(offline, /If you are offline, reconnect and try again\./);
  assert.match(offline, /<button data-retry>Try again<\/button>/);
  assert.match(startupErrorHtml(new StorageError("the browser would not open this device's storage (SecurityError)")), /private window/);
  // neither a file's name, the browser's words, nor "unexpected error" reaches a reader
  for (const e of [new LoadError("network", "site.json", "Failed to fetch"), new LoadError("missing", "the font"), new Error("boom")]) {
    const html = startupErrorHtml(e);
    assert.doesNotMatch(html, /site\.json|Failed to fetch|the font|unexpected|boom|<pre>/);
    // broken input: under ?dev they are there, so the check above can see them
    assert.match(startupErrorHtml(e, true), /<pre>[^<]*(site\.json|the font|unexpected error: boom)/);
  }
  const evil = startupErrorHtml(new StartupError("<img src=x onerror=alert(1)>"), true);
  assert.ok(!evil.includes("<img"), "the cause is text, not markup");
});

test("the site's page starts through the guard, says what to do without JavaScript, and the app build still finds its entry", () => {
  const html = readFileSync(here("index.html"), "utf8");
  assert.match(html, /<noscript>[\s\S]*JavaScript[\s\S]*<\/noscript>/);
  assert.match(html, /<script type="module" src="\/src\/web\.ts"><\/script>/, "the entry that guards reader.ts");
  const web = readFileSync(here("src/web.ts"), "utf8");
  assert.match(web, /guarded\(\(\) => import\("\.\/reader\.ts"\)\)/);
  // the app build swaps the entry by text: the text it looks for must be in the page
  const vite = readFileSync(here("vite.config.ts"), "utf8");
  const swapped = /html\.replace\('([^']+)', '([^']+)'\)/.exec(vite);
  assert.ok(swapped && html.includes(swapped[1]), "vite.config.ts replaces an entry that index.html has");
  assert.match(readFileSync(here("src/app.ts"), "utf8"), /await guarded\(async \(\) => \{/);
  assert.ok(html.includes('id="version"'), "the version line has its place");
});

test("the version line names the commit and the day; only a development build says what is wrong with them", () => {
  assert.equal(versionLine({ schema: 5, build: { commit: "3b9d29f0aa", date: "2026-12-17" } }), "Readings: v5 · 3b9d29f0aa · built 2026-12-17");
  assert.equal(versionLine({ schema: 6, build: { commit: "3b9d29f0aa", date: "2026-12-28", version: "6.1.0" } }), "Readings: v6.1.0 · 3b9d29f0aa · built 2026-12-28");
  const dirty = { schema: 5, build: { commit: "3b9d29f0aa", date: "2026-12-17", dirty: true as const } };
  assert.match(versionSaid(dirty, true), /3b9d29f0aa\+local edits/);
  assert.match(versionSaid({ schema: 5 }, true), /no build id/);
  // broken input: what a reader is shown says neither
  for (const line of [versionLine(dirty), versionLine({ schema: 5 })]) assert.doesNotMatch(line, /local edits|no build id/);
});

test("a response with no body stream cannot hang the loader: it ends as a timeout", async () => {
  // arrayBuffer() that never settles, and no `body` to watch for silence
  const never = { ok: true, status: 200, headers: new Headers({ "content-type": "application/octet-stream" }), body: null, arrayBuffer: () => new Promise<ArrayBuffer>(() => {}) } as unknown as Response;
  assert.equal(await kind(fetchBytes("/x", opts(async () => never, { what: "the font", tries: 1 }))), "timeout");
  // one that does answer is read
  const ok = { ok: true, status: 200, headers: new Headers({ "content-type": "application/octet-stream" }), body: null, arrayBuffer: async () => new Uint8Array([1, 2, 3]).buffer } as unknown as Response;
  assert.deepEqual([...(await fetchBytes("/x", opts(async () => ok, { what: "the font", tries: 1 })))], [1, 2, 3]);
});

test("app.ts shows the sync's line on a rejection too", () => {
  // `update` never rejects (store.test.ts), but what is awaited around it may: uncaught, "Checking…" would stay on the screen
  const app = readFileSync(here("src/app.ts"), "utf8");
  const awaited = /const r = await store\.update\(progress\)\.catch\(\(error: unknown\) => \(\{ error \}\)\);\n +box\.say\(syncLine\(r\), syncAsks\(r\)\);/;
  assert.match(app, awaited);
  assert.doesNotMatch(app.replace(".catch((error: unknown) => ({ error }))", ""), awaited);
  assert.equal(app.match(/store\.update\(/g)?.length, 1, "no sync beside it");
});
