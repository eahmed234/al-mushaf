// The spike harness: drives the mirrored demo (/index.html, in the iframe below) and measures what the spike exists to
// answer. It uses only what the deployed demo already offers: the URL hash (#r=<rāwī>&p=<page>) to choose a page, and
// window.__last, which the demo sets after every page it draws (recorded by /spike/probe.js).
//
//   a. Engine: the WASM and the font load, HarfBuzz shapes, the demo draws a page; errors are listed.
//   b. Page turns: time to first page drawn and per page turn, for two ruwāt.
//   c. Long run: many pages in a row; DOM size and (where the browser has it) JS heap; a crash marker.
//   d. Download: docs/packs.md's sync in small: the live pack index (plain fetch, and Capacitor's native HTTP), then a
//      rāwī not in the app, every file checked against the live index, stored with the Filesystem plugin, read back.
// e (rendering by eye) is done by hand: "Demo full screen", and Safari on the same device (mobile/README.md). In an
// automatic run with a `pages` list (autorun.json, "hafs:3,warsh:3,..."), showPages() below, after the export, puts the demo
// full screen at each page and leaves a marker file for scripts/simulator.sh to screenshot; its outcome is results.e
// (not part of a-d's pass) and Documents/spike-e-result.json.
//
// Parameters, from the URL or from /spike/autorun.json (written by scripts/autostart.mjs: Capacitor cannot start
// the app on a URL with a query): turns=20 ruwat=hafs,warsh start=3 long=100 longRawi=hafs longStart=250 dlRawi=qalun
// auto=1 (run all, export, show `pages`, set window.__spikeDone) only=a|b|c|d pages=hafs:3,warsh:50
"use strict";

const $ = (id) => document.getElementById(id);
const q = new URLSearchParams(location.search);
const T0 = performance.now();
const RUN_KEY = "al-mushaf-spike:run";
const DRAW_TIMEOUT = 60000;
const results = { spike: 1, started: new Date().toISOString(), env: null, mirror: null, previousRun: null };
let manifest = null, site = null, packIndex = null;

// ---- output ---------------------------------------------------------------------------------------------------

function say(text, cls) {
  const line = document.createElement("div");
  if (cls) line.className = cls;
  text = spikeRedact(text);
  line.textContent = text;
  $("out").append(line);
  $("out").scrollTop = $("out").scrollHeight;
  console.log("[spike] " + text);
}
const status = (t) => { $("status").textContent = t; };
const ms = (x) => (x == null ? "n/a" : `${Math.round(x)} ms`);
function stats(xs) {
  const s = xs.filter((x) => typeof x === "number").sort((a, b) => a - b);
  if (!s.length) return null;
  const at = (p) => s[Math.min(s.length - 1, Math.floor(p * s.length))];
  return { n: s.length, min: s[0], median: at(0.5), p90: at(0.9), max: s[s.length - 1], mean: s.reduce((a, b) => a + b, 0) / s.length };
}
const errText = (e) => (e && (e.stack || e.message)) || String(e);

// ---- sha256 (crypto.subtle where the page is a secure context, else a plain JS version) ----------------------

const K = new Uint32Array([0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786,
  0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
  0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb,
  0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f,
  0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2]);
function sha256js(bytes) {
  const H = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]);
  const n = bytes.length, total = Math.ceil((n + 9) / 64) * 64, m = new Uint8Array(total);
  m.set(bytes); m[n] = 0x80;
  const dv = new DataView(m.buffer);
  dv.setUint32(total - 8, Math.floor(n / 0x20000000)); dv.setUint32(total - 4, (n << 3) >>> 0);
  const W = new Uint32Array(64);
  const r = (x, k) => (x >>> k) | (x << (32 - k));
  for (let o = 0; o < total; o += 64) {
    for (let i = 0; i < 16; i++) W[i] = dv.getUint32(o + 4 * i);
    for (let i = 16; i < 64; i++) {
      const s0 = r(W[i - 15], 7) ^ r(W[i - 15], 18) ^ (W[i - 15] >>> 3), s1 = r(W[i - 2], 17) ^ r(W[i - 2], 19) ^ (W[i - 2] >>> 10);
      W[i] = (W[i - 16] + s0 + W[i - 7] + s1) >>> 0;
    }
    let [a, b, c, d, e, f, g, h] = H;
    for (let i = 0; i < 64; i++) {
      const t1 = (h + (r(e, 6) ^ r(e, 11) ^ r(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + W[i]) >>> 0;
      const t2 = ((r(a, 2) ^ r(a, 13) ^ r(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) >>> 0;
      h = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0;
    }
    H[0] += a; H[1] += b; H[2] += c; H[3] += d; H[4] += e; H[5] += f; H[6] += g; H[7] += h;
  }
  return [...H].map((x) => x.toString(16).padStart(8, "0")).join("");
}
async function sha256(data) {
  const bytes = typeof data === "string" ? new TextEncoder().encode(data) : new Uint8Array(data);
  if (globalThis.crypto && crypto.subtle) {
    const d = await crypto.subtle.digest("SHA-256", bytes);
    return [...new Uint8Array(d)].map((x) => x.toString(16).padStart(2, "0")).join("");
  }
  return sha256js(bytes);
}

// ---- Capacitor ----------------------------------------------------------------------------------------------

const cap = () => window.Capacitor;
const isNative = () => !!(cap() && cap().isNativePlatform && cap().isNativePlatform());
function plugin(name) {
  const C = cap();
  if (!isNative()) return null;
  if (C.Plugins && C.Plugins[name]) return C.Plugins[name];
  if (C.registerPlugin) return C.registerPlugin(name);
  return null;
}

// ---- the demo in the iframe -----------------------------------------------------------------------------------

let loads = 0;
const frame = () => $("demo");
const win = () => frame().contentWindow;
const sleep = (t) => new Promise((r) => setTimeout(r, t));

/** Load the demo fresh at a page; resolves when the probe saw the first draw, an error, or the timeout. */
async function loadDemo(rawi, page) {
  const t = performance.now();
  frame().src = `/index.html?spikeload=${++loads}#r=${rawi}&p=${page}`;
  for (;;) {
    await sleep(25);
    let w, s;
    try { w = win(); s = w.__spike; } catch (e) { return { ok: false, error: "cannot reach the iframe: " + errText(e) }; }
    const fresh = s && String(w.location.search).includes(`spikeload=${loads}`);
    if (fresh && s.firstDrawAt !== null) {
      await frames(w);
      return { ok: true, firstDrawMs: s.firstDrawAt, harnessMs: performance.now() - t, log: s.log.slice() };
    }
    const err = fresh && (w.document.getElementById("error")?.textContent || s.log.find((l) => l.kind !== "console.warn"));
    if (err && performance.now() - t > 2000) return { ok: false, error: typeof err === "string" ? err : `${err.kind}: ${err.msg}`, log: s.log.slice() };
    if (performance.now() - t > DRAW_TIMEOUT) return { ok: false, error: `no page drawn within ${DRAW_TIMEOUT / 1000} s`, log: s ? s.log.slice() : [] };
  }
}
/** Two animation frames (the drawn page on screen), or 1 s if frames do not come. */
const frames = (w) => Promise.race([new Promise((r) => w.requestAnimationFrame(() => w.requestAnimationFrame(r))), sleep(1000)]);

/** Turn to a page through the hash (as a link would); resolves after the draw is on screen. */
function turnTo(rawi, page) {
  const w = win();
  return new Promise((res) => {
    const t = performance.now();
    let timer;
    const end = (r) => { clearTimeout(timer); w.removeEventListener("spike:drawn", onDraw); w.removeEventListener("spike:error", onErr); res(r); };
    const onDraw = async () => { await frames(w); end({ ok: true, ms: performance.now() - t, last: w.__last }); };
    const onErr = (e) => end({ ok: false, ms: performance.now() - t, error: e.detail });
    w.addEventListener("spike:drawn", onDraw);
    w.addEventListener("spike:error", onErr);
    timer = setTimeout(() => end({ ok: false, ms: performance.now() - t, error: "timeout" }), DRAW_TIMEOUT);
    w.location.hash = `r=${rawi}&p=${page}`;
  });
}
/** What is on screen: the page's header and how many glyph paths it drew. */
function onScreen() {
  const d = win().document, box = [...d.querySelectorAll("#pages .page")].pop();
  if (!box) return { header: null, paths: 0, canvas: false };
  return { header: box.querySelector("h2")?.textContent ?? null, paths: box.querySelectorAll("svg path").length, canvas: !!box.querySelector("canvas") };
}
/** The mirrored pack index's bundles of a rāwī, as [first, last]. */
const bundlesOf = (rawi) => Object.entries(packIndex.bundles).filter(([k]) => k.startsWith(rawi + "/")).map(([, e]) => e.pages);
function pagesOf(rawi) {
  const ps = new Set();
  for (const [a, b] of bundlesOf(rawi)) for (let p = a; p <= b; p++) ps.add(p);
  for (const p of site.views.ruwat[rawi] ?? []) ps.add(p);
  return [...ps].sort((a, b) => a - b);
}
const run = (from, n, rawi) => { const ps = pagesOf(rawi), i = Math.max(0, ps.findIndex((p) => p >= from)); return ps.slice(i, i + n); };
const hasPack = (rawi, p) => bundlesOf(rawi).some(([a, b]) => p >= a && p <= b);

// ---- a. engine ----------------------------------------------------------------------------------------------

async function checkA() {
  status("a. Engine…");
  const a = { pass: false };
  // the WASM file as the shell serves it
  try {
    const t = performance.now();
    const r = await fetch(manifest.wasm, { cache: "no-store" });
    const buf = await r.arrayBuffer();
    a.wasm = { path: manifest.wasm, status: r.status, contentType: r.headers.get("content-type"), bytes: buf.byteLength,
      sha256Matches: (await sha256(buf)) === manifest.files[manifest.wasm].sha256, valid: WebAssembly.validate(buf) };
    const tc = performance.now();
    await WebAssembly.compile(buf);
    a.wasm.compileMs = performance.now() - tc;
    a.wasm.fetchMs = tc - t;
    // the fast path harfbuzzjs tries first; it falls back to compile() if the MIME type is not application/wasm
    try { await WebAssembly.compileStreaming(fetch(manifest.wasm, { cache: "no-store" })); a.wasm.streaming = "ok"; }
    catch (e) { a.wasm.streaming = `failed (the demo falls back to ArrayBuffer): ${e.name}: ${e.message}`; }
    say(`a. wasm ${a.wasm.bytes} B, ${a.wasm.contentType}, sha256 ${a.wasm.sha256Matches ? "matches" : "DIFFERS"}, compile ${ms(a.wasm.compileMs)}, streaming ${a.wasm.streaming}`);
  } catch (e) { a.wasm = { error: errText(e) }; say(`a. wasm: ${errText(e)}`, "fail"); }
  // the font
  try {
    const r = await fetch(manifest.font.file, { cache: "no-store" });
    const buf = await r.arrayBuffer();
    const h = await sha256(buf);
    a.font = { path: manifest.font.file, status: r.status, contentType: r.headers.get("content-type"), bytes: buf.byteLength,
      sha256Matches: h === manifest.font.sha256, hashBy: globalThis.crypto && crypto.subtle ? "crypto.subtle" : "js" };
    say(`a. font ${a.font.bytes} B, sha256 ${a.font.sha256Matches ? "matches" : "DIFFERS"} (${a.font.hashBy})`, a.font.sha256Matches ? "" : "fail");
  } catch (e) { a.font = { error: errText(e) }; say(`a. font: ${errText(e)}`, "fail"); }
  // the demo itself: HarfBuzz shapes the page with the font, the page is drawn
  const rawi = manifest.ruwat.includes("hafs") ? "hafs" : manifest.ruwat[0];
  const page = run(3, 1, rawi)[0];
  const l = await loadDemo(rawi, page);
  a.demo = { rawi, page, ...l, screen: l.ok ? onScreen() : null };
  const errors = (l.log ?? []).filter((x) => x.kind !== "console.warn");
  a.errors = errors;
  a.warnings = (l.log ?? []).filter((x) => x.kind === "console.warn");
  a.pass = !!(l.ok && a.demo.screen && (a.demo.screen.paths > 20 || a.demo.screen.canvas) && !errors.length && a.font?.sha256Matches && a.wasm?.valid);
  say(`a. demo ${rawi} p${page}: ${l.ok ? `drawn in ${ms(l.firstDrawMs)} from the frame's start, ${a.demo.screen.paths} glyph paths, "${a.demo.screen.header}"` : "NOT DRAWN: " + l.error}`, l.ok ? "" : "fail");
  for (const e of errors) say(`a. ${e.kind} at ${e.t} ms: ${e.msg}`, "fail");
  for (const e of a.warnings) say(`a. ${e.kind}: ${e.msg}`, "note");
  say(`a. ${a.pass ? "PASS" : "FAIL"}`, a.pass ? "pass" : "fail");
  results.a = a;
}

// ---- b. page turns ------------------------------------------------------------------------------------------

async function checkB() {
  const turns = +(q.get("turns") ?? 20), start = +(q.get("start") ?? 3);
  const ruwat = (q.get("ruwat") ?? "hafs,warsh").split(",").filter((r) => manifest.ruwat.includes(r));
  const b = { turns, start, ruwat: {}, pass: false };
  for (const rawi of ruwat) {
    status(`b. ${rawi}…`);
    const ps = run(start, turns + 1, rawi);
    const cold = await loadDemo(rawi, ps[0]);
    const per = [];
    if (cold.ok) for (const p of ps.slice(1)) {
      const t = await turnTo(rawi, p);
      const s = t.ok ? onScreen() : null;
      const right = !!(s && s.header && s.header.includes(`page ${p} `));
      per.push({ page: p, pack: hasPack(rawi, p), ok: t.ok && right, ms: t.ms, layout: t.last?.layout, paint: t.last?.paint,
        warnings: t.last?.warnings?.length ?? 0, error: t.ok ? (right ? undefined : `screen shows "${s && s.header}"`) : t.error });
    }
    const r = { coldFirstDrawMs: cold.firstDrawMs ?? null, coldError: cold.ok ? undefined : cold.error, turn: stats(per.map((x) => x.ms)),
      layout: stats(per.map((x) => x.layout)), paint: stats(per.map((x) => x.paint)), failed: per.filter((x) => !x.ok).length, pages: per };
    b.ruwat[rawi] = r;
    say(`b. ${rawi}: first page ${ms(r.coldFirstDrawMs)}; ${per.length} turns: median ${ms(r.turn?.median)}, p90 ${ms(r.turn?.p90)}, max ${ms(r.turn?.max)} ` +
      `(layout median ${ms(r.layout?.median)}, paint ${ms(r.paint?.median)}); failed ${r.failed}`, cold.ok && !r.failed ? "" : "fail");
  }
  b.pass = ruwat.length > 0 && Object.values(b.ruwat).every((r) => !r.coldError && r.failed === 0 && r.pages.length === turns);
  say(`b. ${b.pass ? "PASS (no failures; the numbers are the result)" : "FAIL"}`, b.pass ? "pass" : "fail");
  results.b = b;
}

// ---- c. long run ----------------------------------------------------------------------------------------------

function memory(w) {
  const m = w.performance && w.performance.memory;
  return { domNodes: w.document.getElementsByTagName("*").length, jsHeapUsed: m ? m.usedJSHeapSize : null };
}
async function checkC() {
  const n = +(q.get("long") ?? 100);
  const rawi = q.get("longRawi") ?? (manifest.ruwat.includes("hafs") ? "hafs" : manifest.ruwat[0]);
  const ps = run(+(q.get("longStart") ?? 250), n + 1, rawi);
  const c = { rawi, pages: ps.length - 1, from: ps[0], to: ps[ps.length - 1], pass: false };
  status(`c. long run ${rawi} p${c.from}-${c.to}…`);
  const cold = await loadDemo(rawi, ps[0]);
  if (!cold.ok) { c.error = cold.error; results.c = c; say(`c. FAIL: ${cold.error}`, "fail"); return; }
  const mem0 = memory(win()), times = [], samples = [{ i: 0, page: ps[0], ...mem0 }];
  let failed = 0;
  const t0 = performance.now();
  for (let i = 1; i < ps.length; i++) {
    localStorage.setItem(RUN_KEY, JSON.stringify({ check: "c", rawi, page: ps[i], i, of: ps.length - 1, at: new Date().toISOString() }));
    const t = await turnTo(rawi, ps[i]);
    times.push(t.ms);
    if (!t.ok) { failed++; say(`c. p${ps[i]}: ${t.error}`, "fail"); }
    if (i % 10 === 0 || i === ps.length - 1) { samples.push({ i, page: ps[i], ...memory(win()) }); status(`c. ${i}/${ps.length - 1}…`); }
  }
  localStorage.removeItem(RUN_KEY);
  const mem1 = memory(win());
  Object.assign(c, { seconds: (performance.now() - t0) / 1000, turn: stats(times), firstTen: stats(times.slice(0, 10)), lastTen: stats(times.slice(-10)),
    failed, samples, domGrowth: mem1.domNodes - mem0.domNodes, jsHeap: mem0.jsHeapUsed === null ? "not available in this web view (read memory in Instruments, mobile/README.md)" : mem1.jsHeapUsed - mem0.jsHeapUsed });
  c.pass = failed === 0 && c.pages === n;
  say(`c. ${c.pages} pages in ${c.seconds.toFixed(1)} s: median ${ms(c.turn?.median)}, first ten ${ms(c.firstTen?.median)}, last ten ${ms(c.lastTen?.median)}; ` +
    `DOM ${mem0.domNodes} → ${mem1.domNodes} nodes; JS heap ${typeof c.jsHeap === "number" ? c.jsHeap + " B" : "n/a"}; failed ${failed}`, c.pass ? "" : "fail");
  say(`c. ${c.pass ? "PASS (no crash, no failed page; memory is read in Instruments)" : "FAIL"}`, c.pass ? "pass" : "fail");
  results.c = c;
}

// ---- d. download and storage ------------------------------------------------------------------------------
// What docs/packs.md "Syncing" says an app does, in small: fetch the live pack index, work out what changed since the
// mirror, download one rāwī the app does not have (its catalogue and every bundle), check each file's bytes and
// sha256 against the live index (starting again from the index if a file is missing or wrong, at most three times),
// store them with the Filesystem plugin, read them back and check them again.

const enc = new TextEncoder(), dec = new TextDecoder();
/** GET with the web view's fetch: the exact bytes. */
async function viaFetch(url, headers) {
  const t = performance.now();
  try {
    const r = await fetch(url, { cache: "no-cache", headers });
    const bytes = new Uint8Array(await r.arrayBuffer());
    return { ok: r.ok, status: r.status, type: r.type, contentType: r.headers.get("content-type"), etagVisible: r.headers.get("etag"),
      ms: performance.now() - t, bytes, text: dec.decode(bytes) };
  } catch (e) { return { ok: false, ms: performance.now() - t, error: `${e.name}: ${e.message}` }; }
}
/** GET with Capacitor's native HTTP. A JSON answer comes back parsed (responseType is ignored for JSON), so its bytes
 *  are those of JSON.stringify of it: the published files are written that way (checked on Linux for an index and a
 *  bundle), and the sha256 check shows whether that held. */
async function viaNative(url, headers) {
  const http = plugin("CapacitorHttp");
  if (!http) return { ok: false, error: "not run: not inside the native shell" };
  const t = performance.now();
  try {
    const r = await http.request({ url, method: "GET", responseType: "text", headers: { "Cache-Control": "no-cache", ...headers } });
    const text = typeof r.data === "string" ? r.data : JSON.stringify(r.data);
    const h = Object.fromEntries(Object.entries(r.headers ?? {}).map(([k, v]) => [k.toLowerCase(), v]));
    return { ok: r.status >= 200 && r.status < 300, status: r.status, ms: performance.now() - t, parsedByPlugin: typeof r.data !== "string",
      etagVisible: h.etag ?? null, bytes: enc.encode(text), text };
  } catch (e) { return { ok: false, ms: performance.now() - t, error: errText(e) }; }
}
const brief = (r) => ({ ok: r.ok, status: r.status, ms: r.ms, bytes: r.bytes ? r.bytes.length : null, etagVisible: r.etagVisible ?? null,
  parsedByPlugin: r.parsedByPlugin, error: r.error });

/** Download every file of `entries` ([key, entry]) the given way; check each against its entry. */
async function downloadAll(way, base, entries) {
  const got = [], bad = [];
  let i = 0;
  const worker = async () => {
    while (i < entries.length) {
      const [key, e] = entries[i++];
      const r = await way(base + e.file);
      if (!r.ok) { bad.push({ key, error: r.error ?? `HTTP ${r.status}` }); continue; }
      const h = await sha256(r.bytes);
      if (r.bytes.length !== e.bytes || h !== e.sha256) { bad.push({ key, error: `${r.bytes.length} B sha256 ${h.slice(0, 16)}, the index says ${e.bytes} B ${e.sha256.slice(0, 16)}` }); continue; }
      got.push({ key, e, text: r.text });
    }
  };
  await Promise.all([worker(), worker(), worker(), worker()]);
  return { got, bad };
}

async function checkD() {
  status("d. Download…");
  const d = { site: manifest.site, pass: false };
  const idxUrl = manifest.site + manifest.packIndex, base = idxUrl.replace(/index\.json$/, "");
  // 1. the live index, both ways
  const idxFetch = await viaFetch(idxUrl), idxNative = await viaNative(idxUrl);
  d.index = { url: idxUrl, fetch: brief(idxFetch), native: brief(idxNative) };
  for (const [name, r] of [["fetch", idxFetch], ["native", idxNative]])
    say(`d. index by ${name}: ${r.ok ? `HTTP ${r.status}, ${r.bytes.length} B in ${ms(r.ms)}${r.etagVisible ? `, ETag ${r.etagVisible}` : ", ETag not visible"}` : r.error}`,
      r.ok ? "" : r.error && r.error.startsWith("not run") ? "note" : "fail");
  d.cors = idxFetch.ok ? `plain fetch works from ${location.origin}` : `plain fetch failed from ${location.origin}: ${idxFetch.error ?? "HTTP " + idxFetch.status}`;
  d.method = idxFetch.ok ? "fetch" : idxNative.ok ? "native" : null;
  if (!d.method) { results.d = d; say("d. FAIL: the live index could not be fetched either way", "fail"); return; }
  const way = d.method === "fetch" ? viaFetch : viaNative;
  // a conditional request (If-None-Match): from the web view it needs a CORS preflight; natively it does not
  const etag = idxNative.etagVisible ?? idxFetch.etagVisible ?? "\"spike\"";
  const cf = await viaFetch(idxUrl, { "If-None-Match": etag }), cn = await viaNative(idxUrl, { "If-None-Match": etag });
  d.conditional = { etag, fetch: { status: cf.status ?? null, error: cf.error }, native: { status: cn.status ?? null, error: cn.error } };
  say(`d. If-None-Match: fetch ${cf.error ?? "HTTP " + cf.status}; native ${cn.error ?? "HTTP " + cn.status}`, "note");

  let idx, attempt = 0, rawi, files, res;
  for (;;) {
    attempt++;
    const r = attempt === 1 ? (d.method === "fetch" ? idxFetch : idxNative) : await way(idxUrl);
    try { idx = JSON.parse(r.text); } catch (e) { d.error = `the live index is not JSON: ${errText(e)}`; break; }
    if (idx.schema !== manifest.packSchema) { d.error = `the live index is schema ${idx.schema}, the app reads ${manifest.packSchema}`; break; }
    // 2. what changed since the mirror, for the ruwāt in the app (docs/packs.md step 2)
    if (attempt === 1) {
      const old = await (await fetch("/spike/pack-index.full.json")).json();
      const mine = (k) => manifest.ruwat.includes(k.split("/")[0]);
      const keys = new Set([...Object.keys(old.bundles), ...Object.keys(idx.bundles)].filter(mine));
      let changed = 0, added = 0, gone = 0;
      for (const k of keys) {
        if (!old.bundles[k]) added++; else if (!idx.bundles[k]) gone++; else if (old.bundles[k].sha256 !== idx.bundles[k].sha256) changed++;
      }
      for (const r2 of manifest.ruwat) if (old.options[r2]?.sha256 !== idx.options[r2]?.sha256) changed++;
      d.sinceMirror = { changed, added, gone };
      say(`d. since the mirror, for ${manifest.ruwat.join(", ")}: ${changed} files changed, ${added} new, ${gone} gone`);
    }
    // 3. one rāwī the app does not have: its catalogue and bundles, checked against the live index
    const want = q.get("dlRawi");
    rawi = want && idx.options[want] ? want : idx.options.qalun && !manifest.ruwat.includes("qalun") ? "qalun"
      : Object.keys(idx.options).find((x) => !manifest.ruwat.includes(x));
    if (!rawi) { d.error = "every rāwī of the live index is in the app"; break; }
    files = [[`options/${rawi}`, idx.options[rawi]], ...Object.entries(idx.bundles).filter(([k]) => k.startsWith(rawi + "/"))];
    const t = performance.now();
    res = await downloadAll(way, base, files);
    d.download = { rawi, attempt, files: files.length, bytes: res.got.reduce((a, x) => a + x.e.bytes, 0), seconds: (performance.now() - t) / 1000, bad: res.bad.slice(0, 10) };
    say(`d. ${rawi}: ${res.got.length}/${files.length} files, ${(d.download.bytes / 1e6).toFixed(2)} MB in ${d.download.seconds.toFixed(1)} s by ${d.method}; ` +
      `wrong or missing ${res.bad.length}${res.bad.length ? ` (first: ${res.bad[0].key}: ${res.bad[0].error})` : ""}`, res.bad.length ? "fail" : "");
    if (!res.bad.length || attempt >= 3) break;
    say(`d. starting again from the index (docs/packs.md step 4), attempt ${attempt + 1}`, "note");
  }
  if (d.error) { results.d = d; say(`d. FAIL: ${d.error}`, "fail"); return; }

  // 4. store the index and the files, read them back, check them against the index again
  const fs = plugin("Filesystem");
  if (!fs) {
    d.storage = { error: "not run: not inside the native shell" };
    say("d. storage: not run (not inside the native shell)", "note");
  } else {
    const dir = "LIBRARY_NO_CLOUD", root = `packs/v${manifest.packSchema}/`;
    try {
      const tw = performance.now();
      await fs.writeFile({ path: root + "index.json", data: JSON.stringify(idx), directory: dir, encoding: "utf8", recursive: true });
      for (const x of res.got) await fs.writeFile({ path: root + x.e.file, data: x.text, directory: dir, encoding: "utf8", recursive: true });
      const tr = performance.now();
      let readBad = 0;
      for (const x of res.got) {
        const r = await fs.readFile({ path: root + x.e.file, directory: dir, encoding: "utf8" });
        const b = enc.encode(r.data);
        if (b.length !== x.e.bytes || (await sha256(b)) !== x.e.sha256) readBad++;
      }
      const te = performance.now();
      const st = await fs.stat({ path: root + res.got[0].e.file, directory: dir });
      const cache = await fs.writeFile({ path: "spike-probe.json", data: res.got[0].text, directory: "CACHE", encoding: "utf8" });
      d.storage = { directory: dir, files: res.got.length, writeSeconds: (tr - tw) / 1000, readSeconds: (te - tr) / 1000, readBackMismatches: readBad,
        firstFile: { uri: st.uri, size: st.size }, cacheUri: cache.uri };
      say(`d. stored in ${dir}: write ${d.storage.writeSeconds.toFixed(2)} s, read back ${d.storage.readSeconds.toFixed(2)} s, mismatches ${readBad}; ${st.uri}`, readBad ? "fail" : "");
    } catch (e) { d.storage = { error: errText(e) }; say(`d. storage: ${errText(e)}`, "fail"); }
  }
  // 5. is the live site still the deploy that was mirrored? (for e: Safari shows the live site)
  const live = await viaFetch(manifest.site + "/");
  d.liveSameDeploy = live.ok ? live.text.includes(manifest.entry) : null;
  say(`d. live site ${d.liveSameDeploy === null ? "unreachable" : d.liveSameDeploy ? "is the deploy that was mirrored" : "HAS CHANGED since the mirror (re-run the mirror before comparing screenshots)"}`, d.liveSameDeploy === false ? "note" : "");
  d.pass = !!fs && res.bad.length === 0 && !d.storage.error && d.storage.readBackMismatches === 0;
  say(`d. ${d.pass ? "PASS" : fs || res.bad.length ? "FAIL" : "NOT COMPLETE (the download passed; storage needs the native shell)"}`, d.pass ? "pass" : "fail");
  results.d = d;
}

// ---- export -------------------------------------------------------------------------------------------------

async function exportJSON() {
  results.finished = new Date().toISOString();
  const text = spikeRedact(JSON.stringify(results, null, 1));
  $("json").value = text;
  console.log("SPIKE_RESULT " + spikeRedact(JSON.stringify(results)));
  const fs = plugin("Filesystem");
  if (fs) {
    try {
      const w = await fs.writeFile({ path: `spike-result-${results.finished.replace(/[:.]/g, "-")}.json`, data: text, directory: "DOCUMENTS", encoding: "utf8" });
      results.savedTo = w.uri;
      say(`results saved to ${w.uri}`);
    } catch (e) { say(`could not save the results file: ${errText(e)}`, "fail"); }
  }
  try { await navigator.clipboard.writeText(text); say("results copied to the clipboard"); }
  catch { $("json").select(); say("select the text box and copy it (the clipboard is not available here)", "note"); }
}

// ---- e. pages on screen, for screenshots -------------------------------------------------------------------------
// Not a pass/fail check: it only makes the pages visible so that scripts/simulator.sh can screenshot them (the by-eye
// comparison with Safari stays manual). Per page: the demo fills the screen, loads fresh at the page, and when the page is
// drawn (header says the page, glyph paths on screen) the harness writes Documents/spike-shot-<n>-<rawi>-p<page>.marker
// and holds the page for SHOT_HOLD_MS. The script polls for markers. Without the Filesystem plugin (a desktop browser)
// there is no marker and the hold is short.

const SHOT_HOLD_MS = 5000;
async function showPages(spec) {
  const e = { pages: [], pass: false };
  results.e = e;
  const fs = plugin("Filesystem");
  const write = (path, data) => fs.writeFile({ path, data: spikeRedact(data), directory: "DOCUMENTS", encoding: "utf8" });
  try {
    const list = String(spec).split(",").map((x) => x.trim()).filter(Boolean).map((x) => { const [r, p] = x.split(":"); return { rawi: r, page: +p }; });
    status("e. pages on screen…");
    frame().classList.add("full");
    let n = 0;
    for (const { rawi, page } of list) {
      n++;
      const x = { n, rawi, page, ok: false };
      e.pages.push(x);
      try {
        if (!manifest.ruwat.includes(rawi) || !pagesOf(rawi).includes(page)) { x.error = "not in the mirror"; continue; }
        const l = await loadDemo(rawi, page);
        const s = l.ok ? onScreen() : null;
        x.ok = !!(s && s.header && s.header.includes(`page ${page} `) && (s.paths > 20 || s.canvas));
        x.header = s && s.header; x.paths = s && s.paths;
        if (!x.ok) { x.error = l.ok ? `screen shows "${s && s.header}"` : l.error; say(`e. ${rawi} p${page}: ${x.error}`, "fail"); continue; }
        let held = SHOT_HOLD_MS;
        if (fs) {
          try { await write(`spike-shot-${n}-${rawi}-p${page}.marker`, JSON.stringify({ n, rawi, page, at: new Date().toISOString() })); x.marker = true; }
          catch (err) { x.markerError = errText(err); held = 500; }
        } else { x.marker = false; held = 300; }
        say(`e. ${rawi} p${page} on screen${x.marker ? ", marker written" : ""}`);
        await sleep(held);
      } catch (err) { x.error = errText(err); say(`e. ${rawi} p${page}: ${x.error}`, "fail"); }
    }
    e.pass = e.pages.length > 0 && e.pages.every((x) => x.ok);
  } catch (err) { e.error = errText(err); say(`e. FAILED: ${e.error}`, "fail"); }
  frame().classList.remove("full");
  say(`e. ${e.pass ? "all pages shown" : "NOT ALL PAGES SHOWN"} (screenshots are taken by scripts/simulator.sh)`, e.pass ? "pass" : "note");
  window.__spikeE = e;
  if (fs) { try { await write("spike-e-result.json", JSON.stringify(e)); } catch (err) { say(`e. could not write spike-e-result.json: ${errText(err)}`, "note"); } }
  return e;
}

// ---- start ------------------------------------------------------------------------------------------------------

async function runChecks(which) {
  for (const b of document.querySelectorAll("button")) b.disabled = true;
  try {
    for (const k of which === "all" ? ["a", "b", "c", "d"] : [which]) {
      try { await ({ a: checkA, b: checkB, c: checkC, d: checkD })[k](); }
      catch (e) { results[k] = { pass: false, error: errText(e) }; say(`${k}. FAILED: ${errText(e)}`, "fail"); }
    }
    status("Done. Export the JSON.");
    results.done = (results.done ?? []).concat(which);
  } finally { for (const b of document.querySelectorAll("button")) b.disabled = false; }
}

async function main() {
  const C = cap();
  results.env = {
    userAgent: navigator.userAgent, platform: C && C.getPlatform ? C.getPlatform() : "web (no Capacitor)", native: isNative(),
    origin: location.origin, secureContext: isSecureContext, cryptoSubtle: !!(globalThis.crypto && crypto.subtle),
    webAssembly: typeof WebAssembly === "object", dpr: devicePixelRatio, screen: `${screen.width}x${screen.height}`,
    viewport: `${innerWidth}x${innerHeight}`, harnessStartMs: T0,
  };
  $("env").textContent = `${results.env.platform}${results.env.native ? " (native)" : ""} · ${location.origin} · ${results.env.viewport} @${devicePixelRatio}x · ${navigator.userAgent}`;
  const prev = localStorage.getItem(RUN_KEY);
  if (prev) {
    results.previousRun = JSON.parse(prev);
    localStorage.removeItem(RUN_KEY);
    say(`The previous long run did not finish: it stopped at ${prev}. The web view or the app probably crashed: look in the Xcode console / device log.`, "fail");
  }
  try {
    manifest = await (await fetch("/spike/manifest.json")).json();
    site = await (await fetch("/site.json")).json();
    packIndex = await (await fetch(manifest.packIndex)).json();
    results.mirror = { site: manifest.site, fetched: manifest.fetched, ruwat: manifest.ruwat, packIndex: manifest.packIndex, wasm: manifest.wasm, entry: manifest.entry, font: manifest.font.sha256 };
    say(`Mirror of ${manifest.site} from ${manifest.fetched}: ruwāt ${manifest.ruwat.join(", ")}, packs ${manifest.packIndex}`);
  } catch (e) { say(`Cannot read the mirror's manifest, site.json or pack index: ${errText(e)}. Run npm run mirror, then npx cap sync.`, "fail"); return; }
  // The automatic run: parameters from a file (a missing file is a failed fetch in the app, a 404 elsewhere)
  try {
    const r = await fetch("/spike/autorun.json", { cache: "no-store" });
    if (r.ok) {
      const auto = await r.json();
      for (const [k, v] of Object.entries(auto)) q.set(k, String(v));
      results.autorun = auto;
      say(`Automatic run from /spike/autorun.json: ${JSON.stringify(auto)}`, "note");
    }
  } catch { /* no autorun.json: a manual run */ }
  for (const b of document.querySelectorAll("[data-run]")) b.addEventListener("click", () => runChecks(b.dataset.run));
  $("export").addEventListener("click", exportJSON);
  $("full").addEventListener("click", () => { location.href = "/index.html#r=hafs&p=3"; });
  if (q.get("auto") === "1") { await runChecks(q.get("only") ?? "all"); await exportJSON();
    if (q.get("pages")) await showPages(q.get("pages")); // after the export, own key, cannot change a-d
    window.__spikeDone = true; }
}
main();
