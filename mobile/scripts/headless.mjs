// Run the spike harness in a headless desktop Chrome (no Capacitor), as a check of the mirror and the harness before
// the app is built. Checks a-c must pass; of d, the download half (storage needs the native shell).
// Without --url it opens the harness with ?auto=1; a www/spike/autorun.json (autostart.mjs) also starts it.
//   node scripts/serve.mjs &   then   node scripts/headless.mjs --chrome /path/to/chrome [--url URL] [--out DIR]
// Writes <out>/headless-result.json and <out>/headless-demo.png (default out: www/spike-headless/, gitignored).
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const chrome = opt("--chrome", process.env.CHROME);
if (!chrome) { console.error("headless: give --chrome PATH (or CHROME=PATH)"); process.exit(2); }
const url = opt("--url", "http://127.0.0.1:8798/spike/index.html?auto=1&turns=20&long=100&pages=hafs:3,warsh:3,hafs:300,warsh:50,warsh:600");
const out = opt("--out", fileURLToPath(new URL("../www/spike-headless/", import.meta.url)));
const width = +opt("--width", 390), height = +opt("--height", 844);

const profile = mkdtempSync(join(tmpdir(), "spike-chrome-"));
const proc = spawn(chrome, ["--headless", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run",
  `--window-size=${width},${height}`, "about:blank"], { stdio: "ignore" });
const sleep = (t) => new Promise((r) => setTimeout(r, t));
let port;
for (let i = 0; i < 100 && !port; i++) {
  await sleep(100);
  const f = join(profile, "DevToolsActivePort");
  if (existsSync(f)) port = readFileSync(f, "utf8").split("\n")[0];
}
if (!port) { proc.kill(); console.error("headless: Chrome did not start"); process.exit(2); }

const target = await (await fetch(`http://127.0.0.1:${port}/json/new?${encodeURI("about:blank")}`, { method: "PUT" })).json();
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
let id = 0;
const pending = new Map();
ws.onmessage = (m) => { const x = JSON.parse(m.data); if (x.id && pending.has(x.id)) { pending.get(x.id)(x); pending.delete(x.id); } };
const send = (method, params = {}) => new Promise((r) => { pending.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
const evaluate = async (expr) => (await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true })).result?.result?.value;

let code = 0;
try {
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 3, mobile: true });
  await send("Page.navigate", { url });
  const t0 = Date.now();
  while (!(await evaluate("window.__spikeDone === true"))) {
    if (Date.now() - t0 > 600_000) throw new Error("the harness did not finish in 10 minutes");
    await sleep(500);
  }
  const res = JSON.parse(await evaluate("document.getElementById('json').value"));
  res.e = await evaluate("window.__spikeE ?? null"); // the page-showing step runs after the export
  const lines = await evaluate("[...document.querySelectorAll('#out div')].map(d => d.textContent).join('\\n')");
  // the demo page on screen at the end, for a look
  await evaluate("document.getElementById('demo').scrollIntoView()");
  const shot = await send("Page.captureScreenshot", { format: "png" });
  mkdirSync(out, { recursive: true });
  writeFileSync(join(out, "headless-result.json"), JSON.stringify(res, null, 1));
  writeFileSync(join(out, "headless-demo.png"), Buffer.from(shot.result.data, "base64"));
  console.log(lines);
  // d without the native shell: the live index and one rāwī downloaded and checked against it; storage is not run
  const dl = !!(res.d?.method && res.d?.download && res.d.download.bad.length === 0 && !res.d.error);
  const ok = ["a", "b", "c"].every((k) => res[k]?.pass) && dl;
  console.log(`headless: a ${res.a?.pass} · b ${res.b?.pass} · c ${res.c?.pass} · d download ${dl} (storage needs the native shell) → ${ok ? "OK" : "FAILED"}; ${out}`);
  console.log(`headless: e (pages on screen, not gated) ${res.e ? `${res.e.pages.filter((x) => x.ok).length}/${res.e.pages.length} shown${res.e.error ? ", " + res.e.error : ""}` : "not run"}`);
  code = ok ? 0 : 1;
} catch (e) {
  console.error(`headless: ${e.stack ?? e}`);
  code = 1;
} finally {
  ws.close();
  proc.kill();
  await sleep(300);
  rmSync(profile, { recursive: true, force: true });
}
process.exit(code);
