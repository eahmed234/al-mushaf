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
import { foundCurrent, makeHost, packRequests, serve, STOP_PROBE, stopHost } from "./lib/packhost.mjs";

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
const SEED_PACK = join(web, "dist-app", "pack", "v5");
const HOSTDIR = process.env.PACKHOST_DIR ?? join(tmpdir(), "al-mushaf-mobile", "packhost");
const LIVE = "https://al-mushaf.pages.dev";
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
  if (url) await cdp.send("Page.navigate", { url });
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
const resources = () => cdp.ev("performance.getEntriesByType('resource').map((e) => e.name.replace(location.origin, '')).filter((n) => n.includes('/pack/')).filter((n) => !n.endsWith('/index.json'))");
const offline = async (on) => {
  airplane(on);
  for (let i = 0; i < 30; i++) {
    await sleep(500);
    if (sh("settings get global airplane_mode_on") === (on ? "1" : "0")) break;
  }
  await sleep(2500);
};
async function liveReachable() { return cdp.ev(`fetch('${LIVE}/pack/v5/index.json', { cache: 'no-store', signal: AbortSignal.timeout(8000) }).then((r) => r.status).catch((e) => 'ERR ' + e.name)`); }
const freshData = () => { sh(`am force-stop ${PKG}`); sh(`pm clear ${PKG}`); };
// (state.next.json is the state's copy while it is written: there or not by the moment, so it is not counted)
const stored = () => sh(`run-as ${PKG} find files/packs -type f`, { check: false }).split("\n").filter(Boolean).map((p) => p.replace(/^files\/packs\/v5\//, "")).filter((n) => n !== "state.next.json").sort();
const storedBytes = (name) => adb(["exec-out", "run-as", PKG, "cat", `files/packs/v5/${name}`], { binary: true });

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
  const qalunFetches = res.filter((n) => n.includes("/madinah15/qalun/"));
  check("a", l.pid && t.ok && t.paths > 20 && String(st).startsWith("Offline or too slow: using the readings already in the app.") && String(offlineLive).startsWith("ERR"),
    { pageUrl: await cdp.ev("location.origin + location.pathname"), header: t.header, glyphPaths: t.paths, status: st, liveSiteFromWebView: offlineLive, bundleReadFromSeed: qalunFetches, airplaneMode: sh("settings get global airplane_mode_on"), screenshot: img });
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
    pageTurnMs: { median: turns[turns.length >> 1], min: turns[0], max: turns[turns.length - 1] }, startupBundleReads: startupRes.length });
  drainErrors("b");
  // a13: still offline, the 13-line layout from the app's own copy, its madd signs too; a page of the 15-line one is not taken
  // for it (the page before, whose answer must be no)
  const thirteen = () => cdp.ev(`(() => ({ on: document.querySelector('[data-layout="indopak13"]').getAttribute('aria-pressed') === 'true', offered: !document.getElementById('layout-row').hidden,
    paths: document.querySelectorAll('#pages .page svg path').length, notices: document.getElementById('notices').textContent.trim(), said: document.getElementById('editionnote').hidden ? '' : document.getElementById('editionnote').textContent.trim(),
    read: performance.getEntriesByType('resource').map((e) => e.name.replace(location.origin, '')).filter((n) => n.startsWith('/indopak13/') && !n.endsWith('index.json')) }))()`);
  const was = await thirteen();
  await launch("a13", { url: "https://localhost/#r=warsh&p=848&l=indopak13" });
  // (the app is open when the link comes, so the 15-line page may be drawn first; what is there after 30 s is judged)
  await cdp.waitFor(`${DRAWN} > 20 && document.querySelector('[data-layout="indopak13"]')?.getAttribute('aria-pressed') === 'true'`, "a 13-line page drawn", 30_000).catch(() => {});
  await sleep(1500);
  const is = await thirteen();
  const good = (x) => x.on && x.offered && x.paths > 20 && !x.notices && !x.said && x.read.some((n) => n.startsWith("/indopak13/pack/")) && x.read.some((n) => n.startsWith("/indopak13/madd/"));
  check("a13_lines_offline", good(is) && !good(was), { page: is, theFifteenLinePageBefore: { on: was.on, read: was.read.length }, screenshot: await shot("a13_warsh_p848_offline.png") });
  drainErrors("a13");
}

async function checkC() {
  await offline(false);
  await sleep(3000);
  const l = await launch("c");
  const reach = await cdp.waitFor(`fetch('${LIVE}/pack/v5/index.json', { cache: 'no-store' }).then((r) => r.status).catch(() => 0)`, "the live site", 60_000).catch(() => "unreachable");
  const st = await waitStatus(180_000);
  const img = await shot("c_online_status.png");
  const files = stored();
  check("c", st === "Readings are up to date.", { status: st, liveIndexHttp: reach, filesStoredOnDevice: files.length, drawnPaths: await cdp.ev(DRAWN), screenshot: img, note: st === "Readings are up to date." ? "the live site is the build the seed was made from" : "the live site differs from the seed: see status" });
  drainErrors("c");
}

async function checkD() {
  // the host differs from the seed in one bundle (Warsh, the one holding page 50) and Warsh's catalogue
  const host = makeHost(SEED_PACK, HOSTDIR, "warsh", 50);
  const index = JSON.parse(readFileSync(join(HOSTDIR, "pack", "v5", "index.json"), "utf8"));
  const seedIndex = JSON.parse(readFileSync(join(SEED_PACK, "index.json"), "utf8"));
  const diff = [...Object.keys(index.bundles).filter((k) => index.bundles[k].sha256 !== seedIndex.bundles[k]?.sha256), ...Object.keys(index.options).filter((k) => index.options[k].sha256 !== seedIndex.options[k]?.sha256).map((k) => "options/" + k)];
  const newBundle = index.bundles[host.bundleKey], newCat = index.options.warsh;
  const origin = `http://localhost:${PORT}`;
  const srv = await serve(HOSTDIR, PORT);
  adb(["reverse", `tcp:${PORT}`, `tcp:${PORT}`]);
  try {
    // d1: sync into storage
    freshData();
    await offline(false);
    const l = await launch("d1", { url: `https://localhost/?site=${encodeURIComponent(origin)}#r=warsh&p=3` });
    await cdp.waitFor(`${DRAWN} > 20`, "a page drawn", 60_000);
    const st = await waitStatus(180_000);
    await sleep(500);
    const files = stored();
    const expect = ["state.json", newBundle.file, newCat.file].sort();
    const bytesOk = {};
    for (const [name, e] of [[newBundle.file, newBundle], [newCat.file, newCat]]) { const b = storedBytes(name); bytesOk[name] = { bytes: b.length, expected: e.bytes, sha256Ok: sha256(b) === e.sha256 }; }
    const stateRaw = storedBytes("state.json").toString("utf8");
    let state = {}; try { state = JSON.parse(stateRaw); } catch { /* reported below */ }
    const stateOk = state.schema === 5 && Array.isArray(state.ruwat) && state.ruwat.length === 20 && state.index?.bundles?.[host.bundleKey]?.file === newBundle.file && state.index?.options?.warsh?.file === newCat.file && Array.isArray(state.drop) && state.drop.length === 0 && state.seed;
    // read back through the plugin (base64, as CapacitorStorage.get does) and check against the index
    const back = await cdp.ev(`(async () => {
      const fs = Capacitor.Plugins.Filesystem, out = {};
      const hex = async (u8) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', u8))].map((x) => x.toString(16).padStart(2, '0')).join('');
      for (const n of ${JSON.stringify([newBundle.file, newCat.file, "state.json"])}) {
        try { const r = await fs.readFile({ path: 'packs/v5/' + n, directory: 'LIBRARY_NO_CLOUD' }); const u8 = Uint8Array.from(atob(r.data), (c) => c.charCodeAt(0)); out[n] = { bytes: u8.length, sha256: await hex(u8), type: typeof r.data }; }
        catch (e) { out[n] = { error: (e.code ?? '') + ' ' + (e.message ?? e) }; }
      }
      return out; })()`);
    const backOk = back[newBundle.file]?.sha256 === newBundle.sha256 && back[newCat.file]?.sha256 === newCat.sha256 && back[newBundle.file]?.bytes === newBundle.bytes && back[newCat.file]?.bytes === newCat.bytes;
    const reqs = packRequests(srv.log);
    const img = await shot("d1_sync_status.png");
    check("d1_sync_to_storage", /^updated: 2 files downloaded /.test(st) && JSON.stringify(files) === JSON.stringify(expect) && Object.values(bytesOk).every((x) => x.sha256Ok && x.bytes === x.expected) && stateOk && backOk && diff.length === 2,
      { status: st, hostDiffersFromSeedIn: diff, requestsToHost: reqs, filesInDeviceStorage: files, storedBytesVsIndex: bytesOk, stateJson: { bytes: stateRaw.length, schema: state.schema, ruwat: state.ruwat?.length, drop: state.drop, hasSeedId: !!state.seed, listsNewBundle: state.index?.bundles?.[host.bundleKey]?.file === newBundle.file, listsNewCatalogue: state.index?.options?.warsh?.file === newCat.file }, readBackThroughPluginBase64: back, onlyTheTwoChangedFilesAndTheIndexesRequested: JSON.stringify([...reqs].sort()) === JSON.stringify(["index.json", "indopak13/index.json", newBundle.file, newCat.file].sort()), screenshot: img });
    drainErrors("d1");

    // d2: close, network off, reopen on the default site (unreachable): the changed bundle must come from storage
    adb(["reverse", "--remove", `tcp:${PORT}`]);
    await offline(true);
    const l2 = await launch("d2");
    await cdp.waitFor(`${DRAWN} > 20`, "the first page", 60_000);
    const st2 = await waitStatus(30_000);
    const before = await resources();
    const oldB = host.changed[0].old.file, newB = newBundle.file;
    const t50 = await turn("warsh", 50);
    const after50 = await resources();
    const img50 = await shot("d2_warsh_p50_from_storage_offline.png");
    const t600 = await turn("warsh", 600);
    const after600 = await resources();
    const img600 = await shot("d2_warsh_p600_from_seed_offline.png");
    
    const readsOld50 = after50.some((n) => n.endsWith(oldB)), readsNew50 = after50.some((n) => n.endsWith(newB));
    const seedRead600 = after600.filter((n) => n.includes("p577-584") || /p5[7-9]\d-\d+/.test(n)).length > 0;
    const storedAfter = stored();
    const pluginReads = adb(["logcat", "-d", "-v", "time", `--uid=${uid()}`], { check: false }).split("\n").filter((x) => /methodName: readFile/.test(x) && x.includes(newB.replace(/\//g, "\\/"))).length;
    check("d2_reopen_offline", String(st2).startsWith("Offline or too slow: using the readings already in the app.") && t50.ok && t50.paths > 20 && !readsOld50 && !readsNew50 && pluginReads >= 1 && t600.ok && t600.paths > 20 && seedRead600 && JSON.stringify(storedAfter) === JSON.stringify(expect),
      { statusAfterReopen: st2, page50: { header: t50.header, glyphPaths: t50.paths, changedBundleNameNotRequestedFromAppAssets: !readsNew50, seedCopyOfThatBundleNotRead: !readsOld50 }, page600: { header: t600.header, glyphPaths: t600.paths, seedBundleRead: after600.filter((n) => !after50.includes(n)) }, seedBundleReadsBeforePage50: before.length, filesystemReadFileCallsForTheChangedBundle: pluginReads, storageStillHolds: storedAfter, screenshots: [img50, img600], proof: "offline, the host not reachable, the page-50 bundle (only in device storage under its new name) drew with no read of the seed's copy of it, so it was read through CapacitorStorage.get" });
    drainErrors("d2");

    // d3: reopen with the host reachable: the store sees nothing to do
    adb(["reverse", `tcp:${PORT}`, `tcp:${PORT}`]);
    await offline(false);
    srv.log.length = 0;
    await launch("d3", { url: `https://localhost/?site=${encodeURIComponent(origin)}#r=warsh&p=50` });
    await cdp.waitFor(`${DRAWN} > 20`, "a page drawn", 60_000);
    const st3 = await waitStatus(60_000);
    check("d3_reopen_online_current", foundCurrent(st3, srv.log), { status: st3, requestsToHost: packRequests(srv.log) });
    drainErrors("d3");

    // d5: the host changes the same two files again: the old stored files are kept until the next launch, then deleted
    await srv.close();
    const host2 = makeHost(SEED_PACK, HOSTDIR + "-2", "warsh", 50, 2);
    const idx2 = JSON.parse(readFileSync(join(HOSTDIR + "-2", "pack", "v5", "index.json"), "utf8"));
    const nb2 = idx2.bundles[host2.bundleKey], nc2 = idx2.options.warsh;
    const srv2 = await serve(HOSTDIR + "-2", PORT);
    try {
      await launch("d5", { url: `https://localhost/?site=${encodeURIComponent(origin)}#r=warsh&p=50` });
      await cdp.waitFor(`${DRAWN} > 20`, "a page drawn", 60_000);
      const st5 = await waitStatus(120_000);
      await sleep(500);
      const files5 = stored();
      const state5 = JSON.parse(storedBytes("state.json").toString("utf8"));
      await launch("d5b", { url: `https://localhost/?site=${encodeURIComponent(origin)}#r=warsh&p=50` });
      await cdp.waitFor(`${DRAWN} > 20`, "a page drawn", 60_000);
      const st5b = await waitStatus(60_000);
      const files5b = stored();
      const want5b = ["state.json", nb2.file, nc2.file].sort();
      const state5b = JSON.parse(storedBytes("state.json").toString("utf8"));
      check("d5_second_update_then_cleanup", /^updated: 2 files downloaded /.test(st5) && files5.length === 5 && state5.drop.length === 2 && state5.drop.every((n) => files5.includes(n)) && st5b === "Readings are up to date." && JSON.stringify(files5b) === JSON.stringify(want5b) && state5b.drop.length === 0,
        { statusAfterSecondUpdate: st5, filesRightAfter: files5.length, dropListedInState: state5.drop, statusAfterReopen: st5b, filesAfterReopen: files5b, newFilesOnly: JSON.stringify(files5b) === JSON.stringify(want5b), note: "exercises CapacitorStorage.list (walk), delete and the state.json rewrite in open()" });
      drainErrors("d5");
    } finally { await srv2.close(); }
    const srvB = await serve(HOSTDIR, PORT);   // back to the first host for d4
    // d4: the broken input: the host serves the changed bundle with one byte flipped (length right, sha256 not the index's)
    await srvB.close();
    const bad = await serve(HOSTDIR, PORT, { corrupt: [newBundle.file] });
    try {
      freshData();
      await launch("d4", { url: `https://localhost/?site=${encodeURIComponent(origin)}#r=warsh&p=50` });
      await cdp.waitFor(`${DRAWN} > 20`, "a page drawn", 60_000);
      const st4 = await waitStatus(180_000);
      await sleep(500);
      const files4 = stored();
      const t = await turn("warsh", 50);
      const img4 = await shot("d4_bad_bytes_update_failed.png");
      // why was the bad file asked for only once? the web view's HTTP cache answers the retries (the site's files are `immutable`)
      const before = bad.log.filter((x) => x.path.endsWith(newBundle.file)).length;
      await cdp.ev(`fetch('${origin}/pack/v5/${newBundle.file}').then((r) => r.arrayBuffer())`);
      const afterPlain = bad.log.filter((x) => x.path.endsWith(newBundle.file)).length;
      await cdp.ev(`fetch('${origin}/pack/v5/${newBundle.file}', { cache: 'reload' }).then((r) => r.arrayBuffer())`);
      const afterReload = bad.log.filter((x) => x.path.endsWith(newBundle.file)).length;
      check("d4_bad_bytes", /^Update failed/.test(st4) && !files4.includes(newBundle.file) && !files4.includes("state.json") && t.ok && t.paths > 20,
        { status: st4, filesInDeviceStorage: files4, badFileStored: files4.includes(newBundle.file), stateJsonWritten: files4.includes("state.json"), page50AfterFailure: { header: t.header, glyphPaths: t.paths }, requestsToHostForTheBadFileDuringTheSync: before, retryCacheExperiment: { afterPlainFetchOfTheSameUrl: afterPlain, afterFetchWithCacheReload: afterReload, meaning: "a plain fetch is answered from the web view cache (no new request), cache:reload asks the host again" }, note: "the catalogue, which downloaded correctly, may be stored (only a file equal to its index entry is ever stored); state.json is the switch and is not written", screenshot: img4 });
      drainErrors("d4");
    } finally { await bad.close(); }
  } finally { await srv.close().catch(() => {}); adb(["reverse", "--remove", `tcp:${PORT}`], { check: false }); }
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
    const D = 'LIBRARY_NO_CLOUD', P = 'probe-e/v5/';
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
const beside = () => sh(`run-as ${PKG} find files/stop files/madd -type f`, { check: false }).split("\n").filter(Boolean).map((p) => p.replace(/^files\//, "")).filter((n) => !/state(\.next)?\.json$/.test(n)).sort();

/** f: corrected stops and signs reach the installed app from the site (web/src/side_store.ts), and stay offline. */
async function checkF() {
  const app = join(web, "dist-app"), origin = `http://localhost:${PORT}`, at = (hash) => ({ url: `https://localhost/?dev&site=${encodeURIComponent(origin)}#${hash}` });
  const opened = async (tag, o) => {   // (Android's system may restart under it: lib/adb.mjs `ensureEmulator`)
    await launch(tag, o);
    try { await cdp.waitFor(`${DRAWN} > 20`, "a page drawn", 20_000); }
    catch (e) { say(`${tag}: ${san(e.message)}; opened again`); await launch(tag, o); await cdp.waitFor(`${DRAWN} > 20`, "a page drawn", 60_000); }
  };
  // f1: one stop bundle changed, no pack. The page opened first keeps the app's own words, the next page has the site's
  const one = await stopHost(app, "hafs", 3);
  let srv = await serve(app, PORT, { instead: one.files });
  adb(["reverse", `tcp:${PORT}`, `tcp:${PORT}`]);
  try {
    freshData();
    await offline(false);
    await opened("f1", at("r=hafs&p=3"));
    await skipIntro();
    const st = await waitStatus(120_000), first = await stopOn("2:14:5"), files = beside();
    const asked = srv.log.filter((x) => /\/(pack|stop|madd)\/.*\/p\d/.test(x.path)).map((x) => x.path.slice(1));
    check("f1_stops_alone", st.startsWith("Stops and signs updated.") && !first.includes(STOP_PROBE) && JSON.stringify(asked) === JSON.stringify(one.changed) && JSON.stringify(files) === JSON.stringify(one.changed),
      { status: st, fetched: asked, kept: files, theOpenPageKeepsWhatItHad: !first.includes(STOP_PROBE), screenshot: await shot("f1_stop_before_reopening.png") });
    drainErrors("f1");
    // f2: reopened with no network: the site's words, from the device
    await srv.close();
    await offline(true);
    await opened("f2", { url: "https://localhost/?dev#r=hafs&p=3" });
    const st2 = await waitStatus(60_000), then = await stopOn("2:14:5");
    check("f2_stops_offline", st2.startsWith("Offline or too slow") && then.includes(STOP_PROBE), { status: st2, card: then.slice(0, 400), screenshot: await shot("f2_stop_offline.png") });
    drainErrors("f2");
    // f3: a page changed with its stops and signs: they come with its pack, and the page is whole offline
    const two = await stopHost(app, "hafs", 3, { rawi: "warsh", page: 50 });
    srv = await serve(app, PORT, { instead: two.files });
    await offline(false);
    await opened("f3", at("r=hafs&p=3"));
    const st3 = await waitStatus(120_000), files3 = beside();
    await srv.close();
    await offline(true);
    await opened("f3b", { url: "https://localhost/?dev#r=warsh&p=50" });
    await waitStatus(60_000);
    const slot = await cdp.ev("(() => { for (let a = 1; a < 200; a++) for (let w = 1; w < 6; w++) { const s = `3:${a}:${w}`; if (wordRect(s)) return s; } return null; })()");
    const card = await stopOn(slot), notices = await cdp.ev("document.getElementById('notices').textContent.trim()"), stopped = await cdp.ev("!!document.querySelector('#card [data-readon]')");
    check("f3_page_with_its_stops", /^updated: 1 files downloaded /.test(st3) && two.changed.filter((f) => !f.startsWith("pack/")).every((f) => files3.includes(f)) && stopped && !notices,
      { status: st3, kept: files3, offlineThen: { slot, stopped, notices, card: card.slice(0, 200) }, screenshot: await shot("f3_warsh_p50_stop_offline.png") });
    drainErrors("f3");
  } finally { await srv.close().catch(() => {}); adb(["reverse", "--remove", `tcp:${PORT}`], { check: false }); await offline(false); }
}

/** The app's own lines, without the verbose plugin traffic and console echoes (those carry whole pack files, base64):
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
  result.sizes.sizesNote = "apkBytes is the file; the JSON packs compress inside it (apkUncompressedBytes is the same archive unpacked)";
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
