/** Failures before the reader is on screen (audit 2026-12-17 §2): a file that is missing, a web page where a file should be,
 *  a stall, a lost connection, and the error box that names the cause. Each test feeds the loader an input that must not
 *  get through. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { fetchBytes, fetchJson, during, LoadError, StartupError, startupMessage } from "../src/load.ts";
import { startupErrorHtml } from "../src/startup.ts";
import { versionLine } from "../src/version.ts";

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

test("the start-up error box names the cause, has a Retry button, and is escaped", () => {
  const html = startupErrorHtml(new LoadError("missing", "the font"));
  assert.match(html, /The reader could not start\./);
  assert.match(html, /The font is not on the site/, "a sentence: it starts with a capital");
  assert.match(html, /<button data-retry>Retry<\/button>/);
  assert.ok(!html.includes("<pre>"), "no stack for a reader");
  assert.ok(startupErrorHtml(new Error("boom"), true).includes("<pre>"), "the stack under ?dev");
  const evil = startupErrorHtml(new StartupError("<img src=x onerror=alert(1)>"));
  assert.ok(!evil.includes("<img"), "the cause is text, not markup");
});

test("the site's page starts through the guard, says what to do without JavaScript, and the app build still finds its entry", () => {
  const html = readFileSync(here("index.html"), "utf8");
  assert.match(html, /<noscript>[\s\S]*JavaScript[\s\S]*<\/noscript>/);
  assert.match(html, /<script type="module" src="\/src\/web\.ts"><\/script>/, "the entry that guards demo.ts");
  const web = readFileSync(here("src/web.ts"), "utf8");
  assert.match(web, /guarded\(\(\) => import\("\.\/demo\.ts"\)\)/);
  // the app build swaps the entry by text: the text it looks for must be in the page
  const vite = readFileSync(here("vite.config.ts"), "utf8");
  const swapped = /html\.replace\('([^']+)', '([^']+)'\)/.exec(vite);
  assert.ok(swapped && html.includes(swapped[1]), "vite.config.ts replaces an entry that index.html has");
  assert.match(readFileSync(here("src/app.ts"), "utf8"), /await guarded\(async \(\) => \{/);
  assert.ok(html.includes('id="version"'), "the version line has its place");
});

test("the version line names the commit and the day, and says so when there is no build id", () => {
  assert.equal(versionLine({ schema: 5, build: { commit: "3b9d29f0aa", date: "2026-12-17" } }), "Readings: pack v5 · 3b9d29f0aa · built 2026-12-17");
  assert.match(versionLine({ schema: 5, build: { commit: "3b9d29f0aa", date: "2026-12-17", dirty: true } }), /3b9d29f0aa\+local edits/);
  assert.match(versionLine({ schema: 5 }), /no build id/);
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
  // updateEach never rejects (store.test.ts); app.ts must sync through it and say what it answers
  const app = readFileSync(here("src/app.ts"), "utf8");
  const said = /let r = await updateEach\([\s\S]*?\n    \}\);\n([\s\S]*?)    box\.say\(syncLine\(r\), syncAsks\(r\)\);/.exec(app);
  assert.ok(said);
  // what is awaited between the two is caught: a rejection there would leave "Checking…" on the screen
  const uncaught = (code: string) => code.split("\n").filter((l) => /\bawait\b/.test(l) && !/=> 0\) : 0;$/.test(l) && !/const inHand = async/.test(l));
  assert.deepEqual(uncaught(said[1]), []);
  assert.equal(uncaught("    const came = await bringInHand(await Promise.all([stopsOf(read)]), progress).catch(() => 0);").length, 1);
  assert.equal(app.match(/store\.update\(/g), null, "no sync beside it (side_store.ts `updateLayout` has the packs')");
});
