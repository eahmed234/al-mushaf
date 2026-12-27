// From nothing to a result, unattended: build the web bundle, add/sync the Android project, build the debug APK, boot
// the emulator if none runs, install, launch, check, and write the evidence to mobile/report/android/.
//   node scripts/android.mjs [--no-web] [--no-gradle] [--keep-emulator] [--only a,b,c,d,e,f] [--port 8802]
// Exit code 0 only if every check passed. State is read from the web view through its devtools socket
// (adb forward → localabstract:webview_devtools_remote_<pid>, then the Chrome DevTools protocol; scripts/lib/cdp.mjs).
// Screenshots are the web view's own (Page.captureScreenshot): adb screencap aborts surfaceflinger on this emulator.
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { ADB, adb, airplane, ensureEmulator, onlyEmulator, pidOf, run, san, sh } from "./lib/adb.mjs";
import { connect, sleep } from "./lib/cdp.mjs";
import { applyAndroid } from "./lib/resources.mjs";
import { DATA, foundCurrent, makeHost, newFiles, pageWords, readIndex, requests, serve, STOP_PROBE } from "./lib/datahost.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const mobile = join(here, "..");
const web = join(mobile, "..", "web");
const androidDir = join(mobile, "android");
const out = join(mobile, "report", "android");
const args = process.argv.slice(2);
const flag = (k) => args.includes(k);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const only = new Set((opt("--only", "a,b,c,d,e,f")).split(","));
const PORT = +opt("--port", 8802);
const DEBUG_PORT = 9333;
const PKG = JSON.parse(readFileSync(join(mobile, "capacitor.config.json"), "utf8")).appId;
const APP = join(web, "dist-app");
const HOSTDIR = process.env.DATAHOST_DIR ?? join(tmpdir(), "al-mushaf-mobile", "datahost");
const LIVE = "https://al-mushaf.pages.dev";
// web/src/store.ts `syncLine`
const OFFLINE = "Offline or too slow: using the readings already in the app.";
const RETIRED = "This version of the app is too old: update it. The built-in readings still work.";
const DRAWN = "document.querySelectorAll('#pages .page svg path').length";
const T0 = Date.now();
const say = (s) => console.log(`[${((Date.now() - T0) / 1000).toFixed(0).padStart(4)}s] ${s}`);
const sha256 = (b) => createHash("sha256").update(b).digest("hex");

process.env.JAVA_HOME ??= "/usr/lib/jvm/java-21-openjdk";
process.env.ANDROID_HOME ??= join(process.env.HOME, "Android", "Sdk");
mkdirSync(out, { recursive: true });
const result = { run: { started: new Date().toISOString(), note: "emulator only; numbers are emulator numbers" }, build: {}, sizes: {}, checks: {}, pageErrors: [] };
const write = (name, data) => writeFileSync(join(out, name), typeof data === "string" || Buffer.isBuffer(data) ? (typeof data === "string" ? san(data) : data) : san(JSON.stringify(data, null, 2)) + "\n");
const check = (id, pass, detail) => { result.checks[id] = { pass: !!pass, ...detail }; say(`check ${id}: ${pass ? "PASS" : "FAIL"} ${san(JSON.stringify(detail)).slice(0, 400)}`); };
const guard = async (id, f) => { try { await f(); } catch (e) { check(id, false, { error: san(e.stack ?? e.message ?? e).slice(0, 1500) }); } };

// ---- build ---------------------------------------------------------------------------------------------------------
async function build() {
  if (!flag("--no-web")) {
    say("npm run build:app (web/)");
    const r = await run("npm", ["run", "build:app"], { cwd: web });
    if (r.code !== 0) throw new Error(`build:app failed:\n${r.tail}`);
    result.build.webBytes = dirSize(join(web, "dist-app"));
  }
  if (!existsSync(join(mobile, "node_modules"))) { say("npm ci"); const r = await run("npm", ["ci"], { cwd: mobile }); if (r.code) throw new Error(`npm ci failed:\n${r.tail}`); }
  if (!existsSync(androidDir)) { say("npx cap add android"); const r = await run("npx", ["cap", "add", "android"], { cwd: mobile }); if (r.code) throw new Error(`cap add failed:\n${r.tail}`); }
  say("npx cap sync android");
  const s = await run("npx", ["cap", "sync", "android"], { cwd: mobile });
  if (s.code) throw new Error(`cap sync failed:\n${s.tail}`);
  applyAndroid(androidDir);   // the icon, the splash and the bar colours (mobile/resources/)
  if (flag("--no-gradle")) return;
  say("gradlew assembleDebug");
  let g = await run("./gradlew", ["assembleDebug"], { cwd: androidDir });
  result.build.ipv6Retry = false;
  if (g.code !== 0 && /Could not (find|resolve|GET)|404/.test(g.tail)) {
    // this machine: Google's Maven answers 404 over IPv4 and 200 over IPv6
    say("gradle could not fetch a dependency; retrying with -Djava.net.preferIPv6Addresses=true");
    result.build.ipv6Retry = true;
    g = await run("./gradlew", ["assembleDebug"], { cwd: androidDir, env: { JAVA_TOOL_OPTIONS: "-Djava.net.preferIPv6Addresses=true" } });
  }
  const line = g.tail.split("\n").find((l) => /BUILD (SUCCESSFUL|FAILED)/.test(l)) ?? "no BUILD line";
  result.build.gradle = line.trim();
  write("gradle-tail.txt", g.tail.split("\n").slice(-40).join("\n"));
  if (g.code !== 0) throw new Error(`gradle failed: ${line}`);
  await run("./gradlew", ["--stop"], { cwd: androidDir });
}
function dirSize(d) { let n = 0; for (const e of readdirSync(d, { withFileTypes: true })) n += e.isDirectory() ? dirSize(join(d, e.name)) : statSync(join(d, e.name)).size; return n; }
const apkPath = join(androidDir, "app", "build", "outputs", "apk", "debug", "app-debug.apk");

async function apkSizes() {
  const st = statSync(apkPath);
  const z = await run("unzip", ["-v", apkPath]);
  const m = z.tail.match(/\n\s*(\d+)\s+\S+\s+\d+\s+\d+%\s+\d+\s+files?/) ?? z.tail.match(/(\d+)\s+(\d+)\s+(\d+)%\s+(\d+) files/);
  result.sizes.apkBytes = st.size;
  result.sizes.webBytesRaw = result.build.webBytes ?? dirSize(join(web, "dist-app"));
  if (m) result.sizes.apkUncompressedBytes = +m[1];
}

// ---- the app on the device -------------------------------------------------------------------------------------------
const uid = () => sh(`pm list packages -U ${PKG}`).match(/uid:(\d+)/)?.[1];
let cdp = null;
const consoleErrors = [];
function drainErrors(tag) {
  for (const e of cdp?.events.splice(0) ?? []) {
    if (e.method === "Runtime.exceptionThrown") result.pageErrors.push({ tag, text: san(e.params.exceptionDetails.exception?.description ?? e.params.exceptionDetails.text).slice(0, 600) });
    if (e.method === "Runtime.consoleAPICalled" && e.params.type === "error") result.pageErrors.push({ tag, text: san(e.params.args.map((a) => a.value ?? (a.preview ? `{${a.preview.properties.map((q) => `${q.name}: ${q.value}`).join(", ")}}` : a.description)).join(" ")).slice(0, 600) });
  }
}
/** Stop the app, start it, attach devtools. Returns {pid, amMs, procStartEpoch}. */
async function launch(tag, opts = {}) {
  try { return await launchOnce(tag, opts); }
  catch (e) {   // the emulator is slow now and then: one more try
    say(`launch (${tag}) failed once: ${san(e.message).slice(0, 200)}; trying again`);
    return launchOnce(tag, opts);
  }
}
async function launchOnce(tag, { url } = {}) {
  cdp?.close(); cdp = null;
  sh(`am force-stop ${PKG}`);
  await sleep(500);
  const t = Date.now();
  const am = adb(["shell", "am", "start", "-W", "-n", `${PKG}/.MainActivity`]);
  const amMs = +(am.match(/TotalTime: (\d+)/)?.[1] ?? NaN);
  let pid = null;
  for (let i = 0; i < 100 && !pid; i++) { pid = pidOf(PKG); if (!pid) await sleep(100); }
  if (!pid) throw new Error(`${PKG} did not start: ${am}`);
  // process start on the device clock: starttime (jiffies since boot, 100 Hz) against /proc/uptime and `date`
  const probe = sh(`cat /proc/${pid}/stat; cat /proc/uptime; date +%s%N`).split("\n");
  const ticks = +probe[0].slice(probe[0].lastIndexOf(")") + 2).split(" ")[19];
  const procStartEpoch = Math.floor(+probe[2] / 1e6) - (parseFloat(probe[1]) - ticks / 100) * 1000;
  for (let i = 0; i < 100; i++) { if (sh(`cat /proc/net/unix | grep -c webview_devtools_remote_${pid}`, { check: false }) !== "0") break; await sleep(100); }
  adb(["forward", `tcp:${DEBUG_PORT}`, `localabstract:webview_devtools_remote_${pid}`]);
  cdp = await connect(`http://localhost:${DEBUG_PORT}`);
  cdp.events.length = 0;
  if (url) {
    // (a link with another query is another page: what follows must not be read off the page before it)
    await cdp.ev("window.__before = true").catch(() => {});
    await cdp.send("Page.navigate", { url });
    if (new URL(url).search) await cdp.waitFor("!window.__before", "the page of the link", 30_000);
  }
  return { pid, amMs, procStartEpoch, launchedAt: t };
}
const status = () => cdp.ev("document.getElementById('pack-status')?.textContent ?? ''");
const settled = (s) => s && !s.startsWith("Checking") && !s.startsWith("Downloading");
async function waitStatus(ms = 120_000) { await cdp.waitFor("(() => { const t = document.getElementById('pack-status')?.textContent ?? ''; return t && !t.startsWith('Checking') && !t.startsWith('Downloading'); })()", "the sync's status", ms); return status(); }
const shot = async (name) => { write(name, await cdp.screenshot()); return `report/android/${name}`; };
/** Draw a page by setting the hash; wait for the header to name it; return {ms, paths, header}. */
async function turn(rawi, page) {
  const r = await cdp.ev(`(async () => {
    const t = performance.now();
    const want = (rawi, page) => { const h = document.querySelector('#pages .page h2'); const sel = document.querySelector('#rawi')?.selectedOptions[0]?.textContent ?? ''; return h && h.textContent.startsWith(sel) && sel && h.textContent.includes('page ' + page + ' ') && document.querySelectorAll('#pages .page svg path').length > 20; };
    location.hash = '#r=${rawi}&p=${page}';
    const ok = await new Promise((res) => { const i = setInterval(() => { if (want('${rawi}', ${page})) { clearInterval(i); res(true); } else if (performance.now() - t > 60000) { clearInterval(i); res(false); } }, 5); });
    const d = window.__last ?? {};
    return { ok, ms: performance.now() - t, paths: document.querySelectorAll('#pages .page svg path').length, header: document.querySelector('#pages .page h2')?.textContent ?? '', layoutMs: d.layout, paintMs: d.paint, error: document.getElementById('error')?.textContent ?? '' };
  })()`);
  return r;
}
// the files of the readings the page asked of the app's own copy, by their paths
const resources = () => cdp.ev("performance.getEntriesByType('resource').map((e) => e.name.replace(location.origin, '')).filter((n) => n.startsWith('/data/')).filter((n) => !n.endsWith('/index.json'))");
const offline = async (on) => {
  airplane(on);
  for (let i = 0; i < 30; i++) {
    await sleep(500);
    if (sh("settings get global airplane_mode_on") === (on ? "1" : "0")) break;
  }
  await sleep(2500);
};
async function liveReachable() { return cdp.ev(`fetch('${LIVE}/${DATA}index.json', { cache: 'no-store', signal: AbortSignal.timeout(8000) }).then((r) => r.status).catch((e) => 'ERR ' + e.name)`); }
const freshData = () => { sh(`am force-stop ${PKG}`); sh(`pm clear ${PKG}`); };
// The app's store (web/src/store.ts): readings/v6/ under LIBRARY_NO_CLOUD, which is the app's files/ folder here.
const STORE = DATA.replace(/^data\//, "readings/");
/** The files below folders of the app's files/, by their paths there. */
const filesOnDevice = (...dirs) => sh(`run-as ${PKG} find ${dirs.map((d) => `files/${d}`).join(" ")} -type f`, { check: false }).split("\n").filter((n) => n.startsWith("files/")).map((n) => n.slice("files/".length)).sort();
// (state.next.json is the state's copy while it is written: there or not by the moment, so it is not counted)
const stored = () => filesOnDevice("readings").map((n) => n.replace(STORE, "")).filter((n) => n !== "state.next.json").sort();
const storedBytes = (name) => adb(["exec-out", "run-as", PKG, "cat", `files/${STORE}${name}`], { binary: true });
const storedState = () => { const raw = storedBytes("state.json").toString("utf8"); try { return { ...JSON.parse(raw), bytes: raw.length }; } catch { return { bytes: raw.length }; } };
/** The ṭūl signs drawn on the page: its paths that are the outline the key shows for that sign. Null: no key to read it from. */
const tulSigns = () => cdp.ev(`(() => { const d = document.querySelectorAll('#key-madd li')[2]?.querySelector('path')?.getAttribute('d'); return d ? [...document.querySelectorAll('#pages .page svg path')].filter((p) => p.getAttribute('d') === d).length : null; })()`);

/** A fresh install opens on the introduction (web/src/tour.ts), over the first page: skipped, and waited out. */
async function skipIntro() {
  await cdp.ev("document.querySelector('#tour [data-tour=skip]')?.click(); document.querySelector('#tour [data-tour=finish]')?.click();");
  await cdp.waitFor("!document.body.dataset.tour && localStorage.getItem('al-mushaf:reader:v1') !== null", "the introduction skipped", 30_000);
}

// ---- the checks ----------------------------------------------------------------------------------------------------
async function checkAB() {
  freshData();
  await offline(true);
  const l = await launch("a");
  // first page: poll until drawn; the page's clock is the device's
  let first = null;
  for (let i = 0; i < 600 && !first; i++) {
    first = await cdp.ev(`${DRAWN} > 20 ? performance.timeOrigin + performance.now() : 0`).catch(() => 0);
    if (!first) await sleep(50);
  }
  const startToFirst = first ? Math.round(first - l.procStartEpoch) : null;
  await skipIntro();
  // the browser's own paint times (page clock, epoch ms) give a tighter figure than the polling above
  const paints = await cdp.ev(`new Promise((res) => { const got = {}; new PerformanceObserver((l) => { for (const e of l.getEntries()) got[e.entryType === 'paint' ? e.name : e.entryType] = performance.timeOrigin + e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true }); new PerformanceObserver((l) => { for (const e of l.getEntries()) got[e.name] = performance.timeOrigin + e.startTime; }).observe({ type: 'paint', buffered: true }); setTimeout(() => res(got), 300); })`);
  const sincePs = (t) => (t ? Math.round(t - l.procStartEpoch) : null);
  const inPageCold = await cdp.ev("window.__last?.coldStart");
  const offlineLive = await liveReachable();
  const startupRes = await resources();
  // a: a page of a rāwī other than Ḥafṣ, drawn from the seed, status says offline
  const t = await turn("qalun", 3);
  const st = await waitStatus(30_000);
  const res = await resources();
  const img = await shot("a_qalun_p3_offline.png");
    check("a", l.pid && t.ok && t.paths > 20 && String(st).startsWith(OFFLINE) && String(offlineLive).startsWith("ERR"),
    { pageUrl: await cdp.ev("location.origin + location.pathname"), header: t.header, glyphPaths: t.paths, status: st, liveSiteFromWebView: offlineLive, filesReadFromTheApp: res, airplaneMode: sh("settings get global airplane_mode_on"), screenshot: img });
  drainErrors("a");
  // b: more pages and ruwāt; timings (emulator numbers)
  const plan = [["hafs", 300], ["warsh", 50], ["warsh", 600], ["khallad", 120], ["ibn_wardan", 400], ["hafs", 1]];
  const pages = [];
  for (const [r, p] of plan) {
    const x = await turn(r, p);
    pages.push({ rawi: r, page: p, ok: x.ok, header: x.header, glyphPaths: x.paths, turnMs: Math.round(x.ms), layoutMs: x.layoutMs != null ? Math.round(x.layoutMs) : null, paintMs: x.paintMs != null ? Math.round(x.paintMs) : null, error: x.error || undefined, screenshot: await shot(`b_${r}_p${p}.png`) });
  }
  const turns = pages.map((p) => p.turnMs).sort((x, y) => x - y);
  check("b", pages.every((p) => p.ok && p.glyphPaths > 20 && !p.error), {
    pages, note: "emulator numbers (software GPU, x86_64 emulation under KVM)",
    timeToFirstPageFromProcessStartMs: startToFirst, timeToFirstPageNote: "device clock; upper bound: first poll that saw the page drawn (every ~50 ms, after the devtools connection was up)", firstContentfulPaintFromProcessStartMs: sincePs(paints?.["first-contentful-paint"]), largestContentfulPaintFromProcessStartMs: sincePs(paints?.["largest-contentful-paint"]), amStartTotalTimeMs: l.amMs, inPageColdStartMs: inPageCold != null ? Math.round(inPageCold) : null,
    pageTurnMs: { median: turns[turns.length >> 1], min: turns[0], max: turns[turns.length - 1] }, startupFileReads: startupRes.length });
  drainErrors("b");
  // a13: still offline, the 13-line layout from the app's own copy, with the words and their madd signs; a page of the 15-line one is not taken
  // for it (the page before, whose answer must be no)
  const thirteen = () => cdp.ev(`(() => ({ on: document.querySelector('[data-layout="indopak13"]').getAttribute('aria-pressed') === 'true', offered: !document.getElementById('layout-row').hidden,
    paths: document.querySelectorAll('#pages .page svg path').length, notices: document.getElementById('notices').textContent.trim(), said: document.getElementById('editionnote').hidden ? '' : document.getElementById('editionnote').textContent.trim(),
    read: performance.getEntriesByType('resource').map((e) => e.name.replace(location.origin, '')).filter((n) => n.startsWith('/data/') && !n.endsWith('index.json')) }))()`);
  const was = await thirteen();
  await launch("a13", { url: "https://localhost/#r=warsh&p=848&l=indopak13" });
  // (the app is open when the link comes, so the 15-line page may be drawn first; what is there after 30 s is judged)
  await cdp.waitFor(`${DRAWN} > 20 && document.querySelector('[data-layout="indopak13"]')?.getAttribute('aria-pressed') === 'true'`, "a 13-line page drawn", 30_000).catch(() => {});
  await sleep(1500);
  const is = await thirteen();
  const good = (x) => x.on && x.offered && x.paths > 20 && !x.notices && !x.said && x.read.some((n) => n.startsWith(`/${DATA}pages/indopak13/`)) && x.read.some((n) => n.startsWith(`/${DATA}text/`));
  check("a13_lines_offline", good(is) && !good(was), { page: is, theFifteenLinePageBefore: { on: was.on, read: was.read.length }, screenshot: await shot("a13_warsh_p848_offline.png") });
  drainErrors("a13");
}

async function checkC() {
  await offline(false);
  await sleep(3000);
  const l = await launch("c");
  const reach = await cdp.waitFor(`fetch('${LIVE}/${DATA}index.json', { cache: 'no-store' }).then((r) => r.status).catch(() => 0)`, "the live site", 60_000).catch(() => "unreachable");
  const st = await waitStatus(180_000);
  const img = await shot("c_online_status.png");
  const files = stored();
  check("c", st === "Readings are up to date.", { status: st, liveIndexHttp: reach, filesStoredOnDevice: files.length, drawnPaths: await cdp.ev(DRAWN), screenshot: img, note: st === "Readings are up to date." ? "the live site is the build the seed was made from" : "the live site differs from the seed: see status" });
  drainErrors("c");
}

async function checkD() {
  // the host differs from the app's copy in two files, those of the part with page 50: Warsh's words there have lost their
  // madd letters, and the card of a word written the same at a stop says the host's words (lib/datahost.mjs)
  const host = makeHost(APP, HOSTDIR, "warsh", 50);
  const differ = newFiles(readIndex(APP), readIndex(HOSTDIR)).map((e) => e.file);
  const { text, stop, slot } = host, two = [text, stop];
  const want = ["state.json", ...two.map((e) => e.file)].sort();
  const origin = `http://localhost:${PORT}`;
  const link = (hash) => ({ url: `https://localhost/?dev&site=${encodeURIComponent(origin)}#${hash}` });
  const opened = async (tag, o) => {   // (Android's system may restart under it: lib/adb.mjs `ensureEmulator`)
    await launch(tag, o);
    try { await cdp.waitFor(`${DRAWN} > 20`, "a page drawn", 20_000); }
    catch (e) { say(`${tag}: ${san(e.message)}; opened again`); await launch(tag, o); await cdp.waitFor(`${DRAWN} > 20`, "a page drawn", 60_000); }
  };
  const sorted = (a) => JSON.stringify([...a].sort());
  const asked = (files) => sorted([`${DATA}index.json`, ...files.map((e) => DATA + e.file)]);
  let srv = await serve(HOSTDIR, PORT);
  adb(["reverse", `tcp:${PORT}`, `tcp:${PORT}`]);
  try {
    // d1: sync into storage. Airplane mode all through d: the one site the app can reach is the host, over adb.
    await offline(true);
    freshData();
    await opened("d1", link("r=warsh&p=50"));
    await skipIntro();
    await turn("warsh", 50);
    const st = await waitStatus(180_000);
    await sleep(500);
    const files = stored();
    const bytesOk = {};
    for (const e of two) { const b = storedBytes(e.file); bytesOk[e.file] = { bytes: b.length, expected: e.bytes, sha256Ok: sha256(b) === e.sha256 }; }
    const state = storedState();
    const lists = state.index?.parts?.[host.part];
    const stateOk = state.schema === 6 && Object.keys(state.index?.ruwat ?? {}).length === 20 && !!state.index?.layouts?.madinah15 && lists?.text.file === text.file && lists?.stop.file === stop.file && Array.isArray(state.drop) && state.drop.length === 0 && !!state.seed;
    // read back through the plugin (base64, as CapacitorStorage.get does) and check against the index
    const back = await cdp.ev(`(async () => {
      const fs = Capacitor.Plugins.Filesystem, out = {};
      const hex = async (u8) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', u8))].map((x) => x.toString(16).padStart(2, '0')).join('');
      for (const n of ${JSON.stringify(two.map((e) => e.file))}) {
        try { const r = await fs.readFile({ path: '${STORE}' + n, directory: 'LIBRARY_NO_CLOUD' }); const u8 = Uint8Array.from(atob(r.data), (c) => c.charCodeAt(0)); out[n] = { bytes: u8.length, sha256: await hex(u8), type: typeof r.data }; }
        catch (e) { out[n] = { error: (e.code ?? '') + ' ' + (e.message ?? e) }; }
      }
      return out; })()`);
    const backOk = two.every((e) => back[e.file]?.sha256 === e.sha256 && back[e.file]?.bytes === e.bytes);
    const reqs = requests(srv.log);
    const img = await shot("d1_sync_status.png");
    // the page open keeps the files it started with: its signs and its stop are the app's own still
    const tulWas = await tulSigns(), cardWas = await stopOn(slot);
    check("d1_sync_to_storage", /^updated: 2 files downloaded /.test(st) && differ.length === 2 && sorted(reqs) === asked(two) && JSON.stringify(files) === JSON.stringify(want) && Object.values(bytesOk).every((x) => x.sha256Ok && x.bytes === x.expected) && stateOk && backOk && tulWas > 0 && !cardWas.includes(STOP_PROBE),
      { status: st, hostDiffersFromTheAppIn: differ, requestsToHost: reqs, filesInDeviceStorage: files, storedBytesVsIndex: bytesOk, stateJson: { bytes: state.bytes, schema: state.schema, ruwat: Object.keys(state.index?.ruwat ?? {}).length, drop: state.drop, hasSeedId: !!state.seed, listsNewText: lists?.text.file === text.file, listsNewStops: lists?.stop.file === stop.file }, readBackThroughPluginBase64: back, theOpenPage: { tulSigns: tulWas, stopCardIsTheAppsOwn: !cardWas.includes(STOP_PROBE) }, screenshot: img });
    drainErrors("d1");

    // d2: close, the host unreachable, reopen on the default site: both changes must be there, from storage
    adb(["reverse", "--remove", `tcp:${PORT}`]);
    const since = sh("date +'%m-%d %H:%M:%S.000'");
    await opened("d2", { url: "https://localhost/?dev#r=warsh&p=50" });
    const st2 = await waitStatus(30_000);
    const t50 = await turn("warsh", 50);
    const tulNow = await tulSigns();
    const img50 = await shot("d2_warsh_p50_from_storage_offline.png");
    const card = await stopOn(slot);
    const imgStop = await shot("d2_stop_from_storage_offline.png");
    const after50 = await resources();
    const t600 = await turn("warsh", 600);
    const after600 = await resources();
    const img600 = await shot("d2_warsh_p600_from_seed_offline.png");
    const read = (names, e) => names.some((n) => n.endsWith(e.file));
    const readsOld = host.changed.filter((c) => read(after50, c.old)).map((c) => c.old.file), readsNew = two.filter((e) => read(after50, e)).map((e) => e.file);
    const part600 = pageWords(APP, 600);
    const seedRead600 = read(after600, part600.index.parts[part600.part].text);
    const log = adb(["logcat", "-d", "-v", "time", "-T", since, `--uid=${uid()}`], { check: false }).split("\n");
    const pluginReads = Object.fromEntries(two.map((e) => [e.file, log.filter((x) => /methodName: readFile/.test(x) && x.includes(e.file.replace(/\//g, "\\/"))).length]));
    const storedAfter = stored();
    check("d2_reopen_offline", String(st2).startsWith(OFFLINE) && t50.ok && t50.paths > 20 && tulNow !== null && tulNow < tulWas && card.includes(STOP_PROBE) && !readsOld.length && !readsNew.length && Object.values(pluginReads).every((n) => n >= 1) && t600.ok && t600.paths > 20 && seedRead600 && JSON.stringify(storedAfter) === JSON.stringify(want),
      { statusAfterReopen: st2, page50: { header: t50.header, glyphPaths: t50.paths, tulSignsBefore: tulWas, tulSignsNow: tulNow }, stopCardSaysTheHostsWords: card.includes(STOP_PROBE), card: card.slice(0, 300), oldFilesReadFromTheApp: readsOld, newFilesAskedOfTheApp: readsNew, filesystemReadFileCalls: pluginReads, page600: { header: t600.header, glyphPaths: t600.paths, itsPartReadFromTheApp: seedRead600 }, storageStillHolds: storedAfter, screenshots: [img50, imgStop, img600] });
    drainErrors("d2");

    // d3: reopen with the host reachable: the store sees nothing to do
    adb(["reverse", `tcp:${PORT}`, `tcp:${PORT}`]);
    srv.log.length = 0;
    await opened("d3", link("r=warsh&p=50"));
    const st3 = await waitStatus(60_000);
    check("d3_reopen_online_current", foundCurrent(st3, srv.log), { status: st3, requestsToHost: requests(srv.log) });
    drainErrors("d3");

    // d5: the host changes the same two files again: the old stored files are kept until the next launch, then deleted
    await srv.close();
    const host2 = makeHost(APP, HOSTDIR + "-2", "warsh", 50, 2), two2 = [host2.text, host2.stop];
    srv = await serve(HOSTDIR + "-2", PORT);
    await opened("d5", link("r=warsh&p=50"));
    const st5 = await waitStatus(120_000);
    await sleep(500);
    const files5 = stored(), state5 = storedState(), reqs5 = requests(srv.log);
    await opened("d5b", link("r=warsh&p=50"));
    const st5b = await waitStatus(60_000);
    const files5b = stored(), state5b = storedState();
    const want5b = ["state.json", ...two2.map((e) => e.file)].sort();
    check("d5_second_update_then_cleanup", /^updated: 2 files downloaded /.test(st5) && sorted(reqs5) === asked(two2) && files5.length === 5 && sorted(state5.drop ?? []) === sorted(two.map((e) => e.file)) && state5.drop.every((n) => files5.includes(n)) && st5b === "Readings are up to date." && JSON.stringify(files5b) === JSON.stringify(want5b) && state5b.drop?.length === 0,
      { statusAfterSecondUpdate: st5, requestsToHost: reqs5, filesRightAfter: files5.length, dropListedInState: state5.drop, statusAfterReopen: st5b, filesAfterReopen: files5b, note: "exercises CapacitorStorage.list (walk), delete and the state.json rewrite in open()" });
    drainErrors("d5");

    // d4: the broken input: the host serves the changed words' file with one byte flipped (length right, sha256 not the index's)
    await srv.close();
    srv = await serve(HOSTDIR, PORT, { corrupt: [text.file] });
    freshData();
    await opened("d4", link("r=warsh&p=50"));
    await skipIntro();
    const st4 = await waitStatus(180_000);
    await sleep(500);
    const files4 = stored();
    const t = await turn("warsh", 50);
    const img4 = await shot("d4_bad_bytes_update_failed.png");
    // the file is served as immutable, so a plain fetch is answered from the web view's HTTP cache: a second request at the
    // host is one that went past it
    const bad = () => srv.log.filter((x) => x.path.endsWith(text.file)).length;
    const during = bad();
    await cdp.ev(`fetch('${origin}/${DATA}${text.file}').then((r) => r.arrayBuffer())`);
    const afterPlain = bad();
    await cdp.ev(`fetch('${origin}/${DATA}${text.file}', { cache: 'reload' }).then((r) => r.arrayBuffer())`);
    const afterReload = bad();
    check("d4_bad_bytes", /^Update failed/.test(st4) && during >= 3 && !files4.includes(text.file) && !files4.includes("state.json") && t.ok && t.paths > 20,
      { status: st4, filesInDeviceStorage: files4, badFileStored: files4.includes(text.file), stateJsonWritten: files4.includes("state.json"), page50AfterFailure: { header: t.header, glyphPaths: t.paths }, requestsToHostForTheBadFileDuringTheSync: during, retryCacheExperiment: { afterPlainFetchOfTheSameUrl: afterPlain, afterFetchWithCacheReload: afterReload }, note: "the stops' file, which downloaded correctly, may be stored (only a file equal to its index entry is ever stored); state.json is the switch and is not written", screenshot: img4 });
    drainErrors("d4");

    // d6: the host has no index for this app's schema: the app says it is too old, stores nothing and keeps reading
    await srv.close();
    srv = await serve(HOSTDIR, PORT, { gone: [`/${DATA}index.json`] });
    freshData();
    await opened("d6", link("r=warsh&p=50"));
    await skipIntro();
    const st6 = await waitStatus(60_000);
    const t6 = await turn("warsh", 50);
    const files6 = stored(), noteShown = await cdp.ev("!document.getElementById('pack-note').hidden"), reqs6 = requests(srv.log);
    check("d6_no_index_too_old", st6 === RETIRED && noteShown && sorted(reqs6) === asked([]) && !files6.length && t6.ok && t6.paths > 20,
      { status: st6, noteOverThePage: noteShown, requestsToHost: reqs6, filesInDeviceStorage: files6, page50: { header: t6.header, glyphPaths: t6.paths }, screenshot: await shot("d6_no_index.png") });
    drainErrors("d6");
  } finally { await srv.close().catch(() => {}); adb(["reverse", "--remove", `tcp:${PORT}`], { check: false }); await offline(false); }
}

/** e: what CapacitorStorage's calls do on Android: exact plugin results and error texts. */
async function checkE() {
  await offline(false);
  freshData();
  await launch("e", { url: "https://localhost/#r=warsh&p=3" });
  await cdp.waitFor(`${DRAWN} > 20`, "a page drawn", 60_000);
  await waitStatus(120_000);
  const probe = await cdp.ev(`(async () => {
    const fs = Capacitor.Plugins.Filesystem, out = {};
    const t = async (k, f) => { try { const v = await f(); out[k] = { ok: true, value: v }; } catch (e) { out[k] = { ok: false, code: e.code ?? null, message: String(e.message ?? e) }; } };
    const D = 'LIBRARY_NO_CLOUD', P = 'probe-e/v6/';
    for (const d of ['LIBRARY_NO_CLOUD', 'LIBRARY', 'DATA', 'CACHE']) await t('writeFile directory=' + d + ' (base64, recursive)', () => fs.writeFile({ path: 'probe-e-' + d + '/a/b.bin', data: btoa('hello'), directory: d, recursive: true }));
    const big = new Uint8Array(190000).map((_, i) => (i * 31) & 255); let s = ''; for (let i = 0; i < big.length; i += 0x8000) s += String.fromCharCode(...big.subarray(i, i + 0x8000));
    await t('writeFile 190000 bytes base64, recursive', () => fs.writeFile({ path: P + 'madinah15/x/big.bin', data: btoa(s), directory: D, recursive: true }));
    await t('readFile without encoding', async () => { const r = await fs.readFile({ path: P + 'madinah15/x/big.bin', directory: D }); const u = Uint8Array.from(atob(r.data), (c) => c.charCodeAt(0)); return { dataType: typeof r.data, bytes: u.length, equal: u.every((x, i) => x === big[i]) }; });
    await t('writeFile options/ (second directory)', () => fs.writeFile({ path: P + 'options/o.json', data: btoa('{}'), directory: D, recursive: true }));
    await t('readdir root', () => fs.readdir({ path: P, directory: D }));
    await t('readdir subdirectory', () => fs.readdir({ path: P + 'madinah15/x/', directory: D }));
    await t('readdir missing directory', () => fs.readdir({ path: 'nonesuch/', directory: D }));
    await t('readFile missing file', () => fs.readFile({ path: P + 'nonesuch.json', directory: D }));
    await t('deleteFile missing file', () => fs.deleteFile({ path: P + 'nonesuch.json', directory: D }));
    await t('writeFile without recursive into a new directory', () => fs.writeFile({ path: 'probe-e-nr/x/y.bin', data: btoa('hi'), directory: D }));
    await t('deleteFile existing', () => fs.deleteFile({ path: P + 'options/o.json', directory: D }));
    await t('getUri', () => fs.getUri({ path: P, directory: D }));
    return out; })()`);
  // CapacitorStorage's own use, through the app: the d1/d2 runs exercised put/get/list/delete; list() walks readdir
  write("e_plugin_probe.json", probe);
  const names = Object.keys(probe);
  const must = ["writeFile 190000 bytes base64, recursive", "readFile without encoding", "readdir root", "readdir subdirectory"];
  const eq = probe["readFile without encoding"]?.value;
  const shape = probe["readdir root"]?.value?.files?.[0];
  check("e_capacitor_storage_calls", must.every((k) => probe[k]?.ok) && eq?.equal === true && !!shape && typeof shape.name === "string" && shape.type === "directory",
    { callsThatFailed: names.filter((k) => !probe[k].ok && !/missing|without recursive/.test(k)), expectedFailures: Object.fromEntries(names.filter((k) => !probe[k].ok).map((k) => [k, `${probe[k].code} ${probe[k].message.replace(/'[^']*dev\.almushaf\.app[^']*'/g, "'<app files>'")}`])), readdirEntryShape: shape ? Object.keys(shape) : null, directoryNamesAccepted: names.filter((k) => k.startsWith("writeFile directory=")).map((k) => `${k}: ${probe[k].ok ? probe[k].value.uri.replace(/^file:\/\/\/data\/user\/0\/[^/]+/, "…") : probe[k].message}`), evidence: "report/android/e_plugin_probe.json" });
  drainErrors("e");
}

/** Open a word's card by a long press and stop on it; the card's words. The page is opened with `?dev`, which gives `wordRect`. */
async function stopOn(slot) {
  await cdp.waitFor(`wordRect('${slot}')`, `the word ${slot}`, 60_000);
  await cdp.ev(`(() => { const b = wordRect('${slot}'); document.querySelector('main').scrollTop += b.top - innerHeight / 3; })()`);
  await sleep(400);
  const b = await cdp.ev(`wordRect('${slot}')`), at = { x: (b.left + b.right) / 2, y: (b.top + b.bottom) / 2, button: "left", clickCount: 1 };
  await cdp.send("Input.dispatchMouseEvent", { type: "mousePressed", ...at });
  await sleep(700);
  await cdp.send("Input.dispatchMouseEvent", { type: "mouseReleased", ...at });
  await cdp.waitFor(`document.getElementById('card').dataset.slot === '${slot}' && document.querySelector('#card [data-stop]')`, "the word's card", 15_000);
  await cdp.ev("document.querySelector('#card [data-stop]').click()");
  await cdp.waitFor("document.querySelector('#card [data-readon], #card .note.warn')", "the stop, or why not", 30_000);
  return cdp.ev("document.getElementById('card').innerText.replace(/\\s+/g, ' ')");
}
/** f: what apps built before schema 6 kept (a store for each kind of file, web/src/store.ts `dropOld`) is removed at the start,
 *  and nothing else is. */
async function checkF() {
  await offline(true);
  freshData();
  const old = ["packs/v5/state.json", "packs/indopak13/v5/state.json", "stop/v1/state.json", "stop/indopak16/v1/state.json", "madd/v1/state.json", "shawahid/v1/state.json"];
  const other = "kept-by-the-check/a.json";
  for (const f of [...old, other]) sh(`run-as ${PKG} sh -c 'mkdir -p files/${dirname(f)} && echo {} > files/${f}'`);
  const look = () => filesOnDevice("packs", "stop", "madd", "shawahid", dirname(other));
  const before = look();
  await launch("f");
  await cdp.waitFor(`${DRAWN} > 20`, "a page drawn", 60_000);
  const st = await waitStatus(60_000);   // (the sync starts when the removal is done: web/src/app.ts)
  const after = look();
  check("f_old_stores_removed", before.length === old.length + 1 && JSON.stringify(after) === JSON.stringify([other]), { status: st, plantedBeforeTheStart: before, afterIt: after });
  drainErrors("f");
  await offline(false);
}

/** The app's own lines, without the verbose plugin traffic and console echoes (those carry whole files of the readings, base64):
 *  errors and warnings, the Capacitor lifecycle lines, lines cut at 240 characters. */
function appLog(raw) {
  return raw.split("\n").filter((l) => /^\d\d-\d\d \S+ [DIWEF]\//.test(l) && !/\/Capacitor\/(Console|Plugin)|"data"|methodData|Handling local request/.test(l) && /[WEF]\/|Capacitor|chromium|AndroidRuntime|ev\.almushaf\.app/.test(l)).map((l) => l.slice(0, 240)).join("\n") + "\n";
}

// ---- main --------------------------------------------------------------------------------------------------------------
let code = 1;
let startedEmulator = false;
onlyEmulator();   // never a phone that is connected too
try {
  await build();
  await apkSizes();
  const em = await ensureEmulator();
  startedEmulator = em.started;
  result.run.device = { model: sh("getprop ro.product.model"), android: sh("getprop ro.build.version.release"), sdk: sh("getprop ro.build.version.sdk"), webview: sh("dumpsys webviewupdate").match(/package.*?: \(([^)]*)\)/)?.[1] ?? sh("dumpsys webviewupdate").split("\n").find((l) => /Current WebView package/.test(l)), startedByScript: em.started };
  say(`installing ${PKG}`);
  adb(["uninstall", PKG], { check: false });
  adb(["install", "-r", apkPath]);
  adb(["logcat", "-c"]);
  const dumps = sh(`dumpsys package ${PKG}`);
  const codePath = dumps.match(/codePath=(\S+)/)?.[1];
  result.sizes.installedApkOnDeviceBytes = codePath ? +sh(`du -sk ${codePath}`).split(/\s+/)[0] * 1024 : null;
  result.sizes.installedApkOnDeviceNote = "du -sk of the package folder (base.apk and, if any, oat/lib), as the device reports it";
  if (only.has("a") || only.has("b")) await guard("a", checkAB);
  if (only.has("c")) await guard("c", checkC);
  if (only.has("d")) await guard("d", checkD);
  if (only.has("e")) await guard("e", checkE);
  if (only.has("f")) await guard("f", checkF);
  const dataKb = sh(`run-as ${PKG} du -sk .`, { check: false }).split(/\s+/)[0];
  result.sizes.appDataDirBytesAtEnd = dataKb ? +dataKb * 1024 : null;
  result.sizes.sizesNote = "apkBytes is the file; the JSON files compress inside it (apkUncompressedBytes is the same archive unpacked)";
  const u = uid();
  if (u) write("app-logcat.txt", appLog(adb(["logcat", "-d", "-v", "time", `--uid=${u}`], { check: false })));
  result.pageErrorsCount = result.pageErrors.length;
  result.run.finished = new Date().toISOString();
  result.run.seconds = Math.round((Date.now() - T0) / 1000);
  const failed = Object.entries(result.checks).filter(([, v]) => !v.pass).map(([k]) => k);
  result.pass = failed.length === 0 && Object.keys(result.checks).length > 0;
  write("result.json", result);
  say(result.pass ? "ALL CHECKS PASSED" : `FAILED: ${failed.join(", ")}`);
  code = result.pass ? 0 : 1;
} catch (e) {
  result.error = san(e.stack ?? e.message ?? e);
  write("result.json", result);
  console.error(result.error);
} finally {
  cdp?.close();
  adb(["reverse", "--remove-all"], { check: false });
  try { airplane(false); } catch { /* no device */ }
  if (startedEmulator && !flag("--keep-emulator")) adb(["emu", "kill"], { check: false });
  process.exit(code);
}
