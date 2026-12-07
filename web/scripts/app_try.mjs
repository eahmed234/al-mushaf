// Try the app build (npm run build:app → dist-app/, which carries the packs of every rāwī) in a headless Chrome, with no
// dependency: serve dist-app/ on a local port, open it with the site blocked (a page of --rawi must be drawn from the
// seed), then with the site reachable (the background sync runs and its status line is printed). IndexedDB is the
// store here; the Capacitor Filesystem plugin is not exercised.
//   node scripts/app_try.mjs --chrome /path/to/chrome [--site https://al-mushaf.pages.dev] [--rawi qalun] [--port 8801]
//        [--out ../build/app_entry]
// With --site http://127.0.0.1:PORT it works against a local server of web/public (no pack folder is in dist-app).
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const chrome = opt("--chrome", process.env.CHROME);
if (!chrome) { console.error("app_try: give --chrome PATH"); process.exit(2); }
const site = opt("--site", "https://al-mushaf.pages.dev");
const rawi = opt("--rawi", "warsh");
const port = +opt("--port", 8801);
const out = opt("--out", fileURLToPath(new URL("../../build/app_entry/", import.meta.url)));
const dist = fileURLToPath(new URL("../dist-app/", import.meta.url));
if (!existsSync(join(dist, "index.html"))) { console.error("app_try: run npm run build:app first"); process.exit(2); }

const types = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".wasm": "application/wasm", ".otf": "font/otf", ".txt": "text/plain" };
const server = createServer((req, res) => {
  const p = new URL(req.url, "http://x").pathname;
  const f = join(dist, p === "/" ? "index.html" : p);
  if (!f.startsWith(dist) || !existsSync(f)) { res.statusCode = 404; res.end("not found"); return; }
  res.setHeader("content-type", types[extname(f)] ?? "application/octet-stream");
  res.end(readFileSync(f));
}).listen(port, "127.0.0.1");

const profile = mkdtempSync(join(tmpdir(), "app-try-"));
const proc = spawn(chrome, ["--headless", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run", "--window-size=1280,1000", "about:blank"], { stdio: "ignore" });
const sleep = (t) => new Promise((r) => setTimeout(r, t));
let cport;
for (let i = 0; i < 100 && !cport; i++) {
  await sleep(100);
  const f = join(profile, "DevToolsActivePort");
  if (existsSync(f)) cport = readFileSync(f, "utf8").split("\n")[0];
}
if (!cport) { proc.kill(); server.close(); console.error("app_try: Chrome did not start"); process.exit(2); }
const target = await (await fetch(`http://127.0.0.1:${cport}/json/new?about:blank`, { method: "PUT" })).json();
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
let id = 0;
const pending = new Map();
ws.onmessage = (m) => { const x = JSON.parse(m.data);
  if (x.method === "Runtime.exceptionThrown") console.log("  page error:", x.params.exceptionDetails.exception?.description ?? x.params.exceptionDetails.text);
  if (x.method === "Runtime.consoleAPICalled" && x.params.type === "error") console.log("  console.error:", x.params.args.map((a) => a.value ?? a.description).join(" ")); if (x.id && pending.has(x.id)) { pending.get(x.id)(x); pending.delete(x.id); } };
const send = (method, params = {}) => new Promise((r) => { pending.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (expr) => { const r = (await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true })).result; if (r?.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails.exception?.description ?? r.exceptionDetails)); return r?.result?.value; };
const waitFor = async (expr, what, ms = 60_000) => {
  const t0 = Date.now();
  for (;;) {
    try { if (await ev(expr)) return; } catch { /* the page is reloading */ }
    if (Date.now() - t0 > ms) throw new Error(`timed out waiting for ${what}`);
    await sleep(300);
  }
};
const drawn = "document.querySelectorAll('#pages .page svg path').length";

let code = 0;
try {
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 1000, deviceScaleFactor: 1, mobile: false });
  const demo = opt("--demo", "");   // the web demo (e.g. `npx vite preview` of dist/): only check that a page is drawn
  if (demo) {
    await send("Page.navigate", { url: demo });
    await waitFor(`${drawn} > 100`, "the web demo's page drawn");
    console.log(`web demo ${demo}: ${await ev(drawn)} glyph paths; notices: "${(await ev("document.getElementById('notices').innerText")).trim()}"`);
    process.exitCode = 0;
    throw new Error("demo-only");
  }
  const url = `http://127.0.0.1:${port}/${site === "https://al-mushaf.pages.dev" ? "" : `?site=${encodeURIComponent(site)}`}#r=${rawi}&p=3`;
  const text = async (id) => (await ev(`document.getElementById('${id}')?.innerText ?? ''`)).replace(/\s+/g, " ").trim();
  const stored = () => ev(`new Promise((ok) => { const r = indexedDB.open('al-mushaf-packs'); r.onsuccess = () => { const q = r.result.transaction('files').objectStore('files').getAllKeys(); q.onsuccess = () => ok(q.result.length); }; })`);
  // 1. the site is unreachable: the page comes from the seed inside the build
  await send("Network.enable");
  await send("Network.setBlockedURLs", { urls: [`${new URL(site).origin}/*`] });
  await send("Page.navigate", { url });
  await waitFor(`${drawn} > 100`, "a page drawn from the seed with the site blocked");
  await waitFor("document.getElementById('pack-status')?.textContent.startsWith('Offline')", "the offline status");
  console.log(`1. site blocked, empty store: ${rawi} page 3 drawn, ${await ev(drawn)} glyph paths; status: "${await text("pack-status")}"; files in the store: ${await stored()}`);
  mkdirSync(out, { recursive: true });
  const shot = await send("Page.captureScreenshot", { format: "png" });
  const file = join(out, `app_${rawi}_p3_seed_offline.png`);
  writeFileSync(file, Buffer.from(shot.result.data, "base64"));
  console.log(`   screenshot: ${file}`);
  const seedOk = (await ev(drawn)) > 100;
  // 2. the network allowed: the sync runs against the site and says what it found
  await send("Network.setBlockedURLs", { urls: [] });
  await send("Page.reload", { ignoreCache: true });
  await waitFor(`${drawn} > 100`, "the page drawn");
  await waitFor("(() => { const t = document.getElementById('pack-status')?.textContent ?? ''; return t && !t.startsWith('Checking') && !t.startsWith('Downloading'); })()", "the sync's result", 300_000);
  console.log(`2. site reachable: status: "${await text("pack-status")}"; files in the store: ${await stored()}`);
  if (!seedOk) code = 1;
} catch (e) {
  if (e.message === "demo-only") code = 0;
  else { console.error(`app_try: ${e.stack ?? e}`); code = 1; }
} finally {
  ws.close(); proc.kill(); server.close();
  await sleep(300);
  rmSync(profile, { recursive: true, force: true });
}
console.log(code ? "app_try: FAILED" : "app_try: OK");
process.exit(code);
