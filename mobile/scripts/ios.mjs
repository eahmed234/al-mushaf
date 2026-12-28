// From a built web app to a result, unattended, on a Mac with Xcode (the GitHub-hosted runner in .github/workflows/ios.yml):
// a web build with the test probe added, `cap add ios`, the simulator build, then checks a-g in the iOS simulator;
// evidence goes to mobile/report/ios/. The test build's site is a local host (PORT below): nothing listens there (offline),
// or it serves the readings the app was built with, or a copy of them with a change (lib/datahost.mjs). So what the live site holds, or a deploy
// while this runs, changes no result; of the live site only `c_live_site_answers` asks anything, and any build answers it.
//   node scripts/ios.mjs [--no-web] [--no-build] [--only ab,c,d,e,f,g] [--port 8802] [--keep-sim]
// Needs web/public/ (npm run assets, or node web/scripts/assets_from_site.mjs) and mobile/node_modules (npm ci).
// Exit code 0 only if every check passed. The page is driven by mobile/ios-test/probe.js (TEST BUILDS ONLY), which talks
// to this script through files in the app's Documents folder: this script writes phase.json, the probe writes
// shot-<name>.marker (this script takes `simctl io screenshot`, writes ack-<name>) and result-<phase>.json.
import { createHash } from "node:crypto";
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { pickDevice, run, san, screenshot, sleep, xc } from "./lib/simctl.mjs";
import { DATA, foundCurrent, makeHost, newFiles, pageWords, readIndex, requests, serve } from "./lib/datahost.mjs";
import { addProbe } from "./lib/probe.mjs";
import { applyIos } from "./lib/resources.mjs";
import { checkGenerated } from "./lib/project.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const mobile = join(here, "..");
const web = join(mobile, "..", "web");
const iosDir = join(mobile, "ios");
const out = join(mobile, "report", "ios");
const build = join(mobile, "build", "ios");
const args = process.argv.slice(2);
const flag = (k) => args.includes(k);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const only = new Set(opt("--only", "ab,c,d,e,f,g").split(","));
const PORT = +opt("--port", 8802);
const LOCAL = `http://localhost:${PORT}`;
const LIVE = "https://al-mushaf.pages.dev";
const ID = JSON.parse(readFileSync(join(mobile, "capacitor.config.json"), "utf8")).appId;
const HOSTDIR = process.env.DATAHOST_DIR ?? join(tmpdir(), "al-mushaf-mobile", "datahost-ios");
// web/src/store.ts `syncLine` (the offline line goes on to name the cause in brackets)
const OFFLINE = "Offline or too slow: using the readings already in the app.";
const RETIRED = "This version of the app is too old: update it. The built-in readings still work.";
// the app's store (web/src/store.ts), by its path under Library/NoCloud: readings/v6/
const STORE = DATA.replace(/^data\//, "readings/");
// check b's pages (the rāwī keys are the index's)
const PAGES = [["hafs", 3], ["warsh", 3], ["hafs", 300], ["warsh", 50], ["warsh", 600], ["khallad", 120], ["ibn_wardan", 400]];
const T0 = Date.now();
const say = (s) => console.log(`[${((Date.now() - T0) / 1000).toFixed(0).padStart(4)}s] ${s}`);
const sha256 = (b) => createHash("sha256").update(b).digest("hex");
const median = (a) => { const s = [...a].sort((x, y) => x - y); return s[s.length >> 1]; };

mkdirSync(out, { recursive: true });
const result = { run: { started: new Date().toISOString(), note: "iOS simulator on a Mac; numbers are simulator numbers" }, build: {}, sizes: {}, checks: {}, pageErrors: [] };
const write = (name, data) => writeFileSync(join(out, name), san(typeof data === "string" ? data : JSON.stringify(data, null, 2) + "\n"));
const check = (id, pass, detail) => { result.checks[id] = { pass: !!pass, ...detail }; say(`check ${id}: ${pass ? "PASS" : "FAIL"} ${san(JSON.stringify(detail)).slice(0, 400)}`); };
const guard = async (id, f) => { try { await f(); } catch (e) { check(id, false, { error: san(e.stack ?? e.message ?? e).slice(0, 1500) }); } };

// ---- web builds and the test app ------------------------------------------------------------------------------------------
const www = join(build, "www");
async function webBuild() {
  say(`vite build --mode app (site origin ${LOCAL})`);
  const r = await run("npx", ["vite", "build", "--mode", "app"], { cwd: web, env: { VITE_SITE_ORIGIN: LOCAL } });
  if (r.code !== 0) throw new Error(`vite build failed:\n${r.tail}`);
  rmSync(www, { recursive: true, force: true });
  cpSync(join(web, "dist-app"), www, { recursive: true });
  addProbe(www, { pages: PAGES, localOrigin: LOCAL, liveOrigin: LIVE, data: DATA, store: STORE });
  result.build.webBytes = dirSize(join(web, "dist-app"));
}
function dirSize(d) { let n = 0; for (const e of readdirSync(d, { withFileTypes: true })) n += e.isDirectory() ? dirSize(join(d, e.name)) : statSync(join(d, e.name)).size; return n; }

const appPath = join(build, "dd", "Build", "Products", "Debug-iphonesimulator", "App.app");
const testApp = join(build, "App-test.app");
async function nativeBuild() {
  checkGenerated("ios");
  if (!existsSync(iosDir)) { say("npx cap add ios"); const r = await run("npx", ["cap", "add", "ios"], { cwd: mobile }); if (r.code) throw new Error(`cap add failed:\n${r.tail}`); }
  applyIos(iosDir);   // the icon and the launch screen (mobile/resources/)
  // the test app's web content is the build with the probe (cap add copied the plain dist-app there)
  const pub = join(iosDir, "App", "App", "public");
  rmSync(pub, { recursive: true, force: true });
  cpSync(www, pub, { recursive: true });
  say("xcodebuild (simulator, unsigned)");
  const log = [];
  const r = await run("xcodebuild", ["-project", join(iosDir, "App", "App.xcodeproj"), "-scheme", "App", "-configuration", "Debug", "-destination", "generic/platform=iOS Simulator", "-derivedDataPath", join(build, "dd"), "CODE_SIGNING_ALLOWED=NO", "build"], { cwd: mobile, onLine: (s) => log.push(s) });
  const tail = log.join("").split("\n").slice(-40).join("\n");
  write("xcodebuild-tail.txt", tail);
  result.build.xcodebuild = (tail.match(/\*\* BUILD (SUCCEEDED|FAILED) \*\*/) ?? ["no BUILD line"])[0];
  if (r.code !== 0) throw new Error(`xcodebuild failed: ${result.build.xcodebuild}\n${san(tail)}`);
}
/** The copy of the built .app that is installed: check d1 may add an ATS exception to its Info.plist (no code signature
 *  covers resources here, CODE_SIGNING_ALLOWED=NO). */
function copyApp() {
  rmSync(testApp, { recursive: true, force: true });
  cpSync(appPath, testApp, { recursive: true });
  result.sizes.appBundleBytes = dirSize(testApp);
  result.sizes.webBytesInAppBundle = dirSize(join(testApp, "public"));
  result.sizes.note = "unsigned simulator .app, Debug, unpacked (an .ipa would be zipped); includes the probe's few kB";
}

// ---- the simulator ------------------------------------------------------------------------------------------------
let dev, installed = false;
const dataDir = () => xc(["simctl", "get_app_container", dev.udid, ID, "data"], { check: false }).trim() || null;
const docs = () => join(dataDir(), "Documents");
async function install(fresh) {
  if (fresh) xc(["simctl", "uninstall", dev.udid, ID], { check: false });
  if (fresh || !installed) { xc(["simctl", "install", dev.udid, testApp]); installed = true; }
}
const shotTo = (name) => { screenshot(dev.udid, join(out, name + ".png")); return `report/ios/${name}.png`; };
const stripDocs = () => { const d = dataDir(); if (!d || !existsSync(join(d, "Documents"))) return; for (const f of readdirSync(join(d, "Documents"))) if (/^(phase|result-|shot-|ack-|\.phase)/.test(f)) rmSync(join(d, "Documents", f), { force: true }); };

/** Install (fresh: on an empty data folder), launch, tell the probe which phase to run, take a screenshot at each marker,
 *  and return the probe's result JSON plus when the app was launched. */
async function phase(name, params = {}, { fresh = false, timeoutMs = 420_000 } = {}) {
  await install(fresh);
  xc(["simctl", "terminate", dev.udid, ID], { check: false });
  await sleep(500);
  stripDocs();
  const logBase = join(out, `app-${name}`);   // absolute: a relative --stdout path fails the launch
  const launchedAt = Date.now();
  xc(["simctl", "launch", `--stdout=${logBase}.stdout.log`, `--stderr=${logBase}.stderr.log`, dev.udid, ID]);
  const launchReturnedAt = Date.now();
  let data = null;
  for (let i = 0; i < 120 && !data; i++) { data = dataDir(); if (!data) await sleep(500); }
  if (!data) throw new Error("no data container for the app after launch");
  const documents = join(data, "Documents");
  mkdirSync(documents, { recursive: true });
  const tmp = join(documents, ".phase.tmp");
  writeFileSync(tmp, JSON.stringify({ phase: name, ...params }));
  renameSync(tmp, join(documents, "phase.json"));
  const seen = new Set();
  const shots = [];
  const t0 = Date.now();
  for (;;) {
    for (const f of readdirSync(documents)) {
      const m = /^shot-(.+)\.marker$/.exec(f);
      if (m && !seen.has(m[1])) { seen.add(m[1]); shots.push(shotTo(m[1])); writeFileSync(join(documents, `ack-${m[1]}`), "ok"); }
    }
    const rf = join(documents, `result-${name}.json`);
    const ef = join(documents, "result-error.json");
    if (existsSync(ef)) throw new Error(`phase ${name}: the probe failed before it had a phase: ${readFileSync(ef, "utf8").slice(0, 600)}`);
    if (existsSync(rf)) {
      await sleep(200);
      const r = JSON.parse(readFileSync(rf, "utf8"));
      for (const e of r.pageErrors ?? []) result.pageErrors.push({ tag: name, kind: e.kind, text: san(e.text) });
      return { r, launchedAt, launchReturnedAt, shots, data };
    }
    if (Date.now() - t0 > timeoutMs) { const img = shotTo(`timeout_${name}`); throw new Error(`phase ${name}: no result in ${timeoutMs / 1000} s (${img}); markers seen: ${[...seen].join(", ") || "none"}`); }
    await sleep(250);
  }
}
const noteResult = (name, r) => { write(`phase_${name}.json`, r); return r; };

/** The app's store in its data folder, from the host's side (plain folders on the Mac). */
const noCloud = (data) => join(data, "Library", "NoCloud");
function filesUnder(root, dirs) {
  const files = [];
  const walk = (rel) => { if (!existsSync(join(root, rel))) return; for (const e of readdirSync(join(root, rel), { withFileTypes: true })) e.isDirectory() ? walk(`${rel}${e.name}/`) : files.push(rel + e.name); };
  for (const d of dirs) walk(d);
  return files.sort();
}
function storedOnDisk(data) {
  const root = join(noCloud(data), STORE);
  return { files: filesUnder(root, [""]).filter((n) => n !== "state.next.json"), bytes: (n) => readFileSync(join(root, n)) };
}

// ---- the checks ----------------------------------------------------------------------------------------------------
/** What the first opening of check a said of the language, for check g. */
let opened = null;
async function checkAB() {
  // nothing listens on the test build's site origin (localhost:PORT): the sync cannot reach a site, as if offline. The
  // simulator shares the Mac's network, so airplane mode cannot be used.
  const { r, launchedAt, shots } = await phase("ab", {}, { fresh: true });
  noteResult("ab", r);
  opened = r.opening;
  if (!r.ok) throw new Error(r.error);
  check("a", r.a.ok && r.a.glyphPaths > 20 && r.a.rawi === "qalun" && String(r.a.status).startsWith(OFFLINE) && /^ERR/.test(r.siteFetch),
    { how: `offline simulated by an unreachable site origin (the test build's VITE_SITE_ORIGIN=${LOCAL}, nothing listening), not airplane mode`, header: r.a.header, selectedRawi: r.a.rawi, glyphPaths: r.a.glyphPaths, status: r.a.status, siteOriginFromWebView: r.siteFetch, screenshot: shots.find((s) => s.includes("a_qalun")) });
  const b = r.bars;
  check("a_bars_safe_area", b.insets.top > 20 && b.insets.bottom > 0 && ["rawi-open", "options-open", "goto-open", "mclose", "pack-note"].every((x) => b.controlsSeen.includes(x)) && b.noteShownUnasked === false && b.problems.length === 0 && b.brokenInputProblems.length >= 2,
    { ...b, status: b.problems.join("; ") || `clear of the clock (${b.insets.top} px) and the home indicator (${b.insets.bottom} px)`, screenshot: shots.find((s) => s.includes("a_bars")) });
  const turns = r.pages.map((p) => p.turnMs);
  // (fileReadsAtStart: none counted means the probe is blind, and d2 could not tell which files were read)
  check("b", r.fileReadsAtStart > 0 && r.pages.length === PAGES.length && r.pages.every((p, i) => p.ok && p.selectedRawi === PAGES[i][0] && p.glyphPaths > 20 && !p.error), {
    pages: r.pages.map((p) => ({ ...p, screenshot: `report/ios/b_${p.rawi}_p${p.page}.png` })), note: "iOS simulator numbers (Mac CPU, not a phone's)",
    timeToFirstPageFromLaunchCommandMs: r.firstDrawn.epochMs - launchedAt, timeToFirstPageNote: "Mac clock; from just before `simctl launch` to the probe's first poll (every 50 ms) that saw the page drawn: an upper bound, simctl's own start-up included",
    firstPageInPageClockMs: r.firstDrawn.perfMs, paintsInPageClockMs: r.firstDrawn.paint,
    pageTurnMs: { median: median(turns), min: Math.min(...turns), max: Math.max(...turns) }, fileReadsAtStart: r.fileReadsAtStart });
  result.run.userAgent = r.userAgent; result.run.pageOrigin = r.origin;
}

async function checkC() {
  const srv = await serve(www, PORT);   // the site holds the build the app was made from
  try {
    const { r, shots, data } = await phase("c", {}, { fresh: true });
    noteResult("c", r);
    if (!r.ok) throw new Error(r.error);
    const onDisk = storedOnDisk(data).files.length;
    check("c", foundCurrent(r.status, srv.log) && r.filesInStorage === 0 && onDisk === 0 && r.drawnPaths > 20,
      { status: r.status, requestsToHost: requests(srv.log), filesStoredOnDevice: r.filesInStorage, filesOnDiskFromHost: onDisk, drawnPaths: r.drawnPaths, screenshot: shots[0] });
    // the real site over https from the app's own origin (CORS, App Transport Security), whichever build it holds
    check("c_live_site_answers", r.liveIndexFromWebView === "HTTP 200", { status: r.liveIndexFromWebView, url: `${LIVE}/${DATA}index.json` });
  } finally { await srv.close().catch(() => {}); }
}

async function checkD() {
  // the host differs from the app's copy in two files, those of the part with page 50: Warsh's words there have lost their
  // madd letters, and the card of a word written the same at a stop says the host's words (lib/datahost.mjs)
  const host = makeHost(www, HOSTDIR, "warsh", 50);
  const differ = newFiles(readIndex(www), readIndex(HOSTDIR)).map((e) => e.file);
  const two = [host.text, host.stop];
  const want = ["state.json", ...two.map((e) => e.file)].sort();
  const sorted = (a) => JSON.stringify([...a].sort());
  const asked = (files) => sorted([`${DATA}index.json`, ...files.map((e) => DATA + e.file)]);
  const changed = { rawi: "warsh", page: 50 };
  let srv = await serve(HOSTDIR, PORT);
  try {
    // d1: sync into storage. If the first try never reaches the host, App Transport Security may be the cause: record it,
    // add the narrowest exception (NSAllowsLocalNetworking) to the TEST app's Info.plist only, try again.
    let ats = null;
    let p = await phase("d1", { expect: two, changed }, { fresh: true });
    if (!/^updated:/.test(p.r.status ?? "") && srv.log.length === 0) {
      ats = { firstAttempt: { status: p.r.status, requestsReachingTheHost: 0, pageErrors: result.pageErrors.filter((e) => e.tag === "d1").map((e) => e.text).slice(0, 5) } };
      say("d1: the host saw no request; adding NSAllowsLocalNetworking to the test app's Info.plist and trying again");
      const plist = join(testApp, "Info.plist");
      for (const c of ["Add :NSAppTransportSecurity dict", "Add :NSAppTransportSecurity:NSAllowsLocalNetworking bool true"]) await run("/usr/libexec/PlistBuddy", ["-c", c, plist]);
      installed = false;
      p = await phase("d1", { expect: two, changed }, { fresh: true });
      ats.exceptionAdded = "NSAppTransportSecurity > NSAllowsLocalNetworking = true (test app only, added by scripts/ios.mjs to the built copy)";
    }
    const { r, shots, data } = p;
    noteResult("d1", r);
    if (!r.ok) throw new Error(r.error);
    const disk = storedOnDisk(data);
    const bytesOk = {};
    for (const e of two) { const b = disk.files.includes(e.file) ? disk.bytes(e.file) : null; bytesOk[e.file] = { bytes: b?.length ?? null, expected: e.bytes, sha256Ok: !!b && sha256(b) === e.sha256 }; }
    let state = {}; try { state = JSON.parse(disk.files.includes("state.json") ? disk.bytes("state.json").toString("utf8") : "{}"); } catch { /* reported below */ }
    const lists = state.index?.parts?.[host.part];
    const stateOk = state.schema === 6 && Object.keys(state.index?.ruwat ?? {}).length === 20 && !!state.index?.layouts?.madinah15 && lists?.text.file === host.text.file && lists?.stop.file === host.stop.file && Array.isArray(state.drop) && state.drop.length === 0 && !!state.seed;
    const back = r.readBackThroughPlugin;
    const backOk = two.every((e) => back[e.file]?.sha256 === e.sha256 && back[e.file]?.bytes === e.bytes);
    const reqs = requests(srv.log);
    check("d1_sync_to_storage", /^updated: 2 files downloaded /.test(r.status) && differ.length === 2 && sorted(reqs) === asked(two) && JSON.stringify(disk.files) === JSON.stringify(want) && JSON.stringify([...r.files].sort()) === JSON.stringify(want) && Object.values(bytesOk).every((x) => x.sha256Ok && x.bytes === x.expected) && stateOk && backOk && r.page.tulSigns > 0
      && !foundCurrent(r.status, srv.log),   // (the broken input of c and d3: a site whose readings are not the app's)
      { status: r.status, hostDiffersFromTheAppIn: differ, requestsToHost: reqs, filesInAppStorageFromPlugin: r.files, filesOnDiskFromHost: disk.files, folder: `Library/NoCloud/${STORE} in the app's data container`, storedBytesVsIndex: bytesOk, stateJson: { schema: state.schema, ruwat: Object.keys(state.index?.ruwat ?? {}).length, drop: state.drop, hasSeedId: !!state.seed }, readBackThroughPluginBase64: back, theOpenPage: r.page, appTransportSecurity: ats ?? "cleartext http://localhost needed no exception", screenshot: shots[0] });

    // d2: the host is down, relaunch (data kept): the change must be there, read back from storage
    const tulWas = r.page.tulSigns;
    await srv.close();
    const p2 = await phase("d2", { changed, seedPage: 600 });
    noteResult("d2", p2.r);
    if (!p2.r.ok) throw new Error(p2.r.error);
    const r2 = p2.r;
    const read = (names, e) => names.some((n) => n.endsWith(e.file));
    const readsOld = host.changed.filter((c) => read(r2.resourceNamesAfterChangedPage, c.old)).map((c) => c.old.file), readsNew = two.filter((e) => read(r2.resourceNamesAfterChangedPage, e)).map((e) => e.file);
    const part600 = pageWords(www, 600);
    const seedRead600 = read(r2.resourceNamesAtEnd, part600.index.parts[part600.part].text);
    const after = storedOnDisk(p2.data).files;
    check("d2_reopen_offline", String(r2.status).startsWith(OFFLINE) && r2.changed.ok && r2.changed.glyphPaths > 20 && r2.changed.tulSigns !== null && r2.changed.tulSigns < tulWas && !readsOld.length && !readsNew.length && r2.seed.ok && r2.seed.glyphPaths > 20 && seedRead600 && JSON.stringify(after) === JSON.stringify(want),
      { statusAfterReopen: r2.status, tulSignsOnPage50Before: tulWas, page50: r2.changed, page600: r2.seed, oldFilesReadFromTheApp: readsOld, newFilesAskedOfTheApp: readsNew, page600PartReadFromTheApp: seedRead600, storageStillHolds: after, screenshots: p2.shots,
        proof: "offline, the host not reachable: page 50 is drawn with fewer ṭūl signs than the app's own copy gives it, which only the file in device storage says, and the app's old copy of that file is not read" });

    // d3: the host is back, relaunch: the store sees nothing to do
    srv = await serve(HOSTDIR, PORT);
    const p3 = await phase("d3");
    noteResult("d3", p3.r);
    if (!p3.r.ok) throw new Error(p3.r.error);
    check("d3_reopen_online_current", foundCurrent(p3.r.status, srv.log), { status: p3.r.status, requestsToHost: requests(srv.log) });

    // d4: the broken input: the host serves the changed words' file with one byte flipped (right length, sha256 not the index's)
    await srv.close();
    srv = await serve(HOSTDIR, PORT, { corrupt: [host.text.file] });
    const p4 = await phase("d4", { changed }, { fresh: true });
    noteResult("d4", p4.r);
    if (!p4.r.ok) throw new Error(p4.r.error);
    const disk4 = storedOnDisk(p4.data).files;
    const bad = srv.log.filter((x) => x.path.endsWith(host.text.file)).length;
    // (the file is served as immutable: a second request at the host is one that went past the web view's HTTP cache)
    check("d4_bad_bytes", /^Update failed/.test(p4.r.status) && bad >= 3 && !disk4.includes(host.text.file) && !disk4.includes("state.json") && !p4.r.files.includes(host.text.file) && p4.r.page.ok && p4.r.page.glyphPaths > 20,
      { status: p4.r.status, filesOnDiskFromHost: disk4, badFileStored: disk4.includes(host.text.file), stateJsonWritten: disk4.includes("state.json"), page50AfterFailure: p4.r.page, requestsToHostForTheBadFile: bad, note: "the stops' file, which downloaded correctly, may be stored (only a file equal to its index entry is ever stored); state.json is the switch and is not written", screenshot: p4.shots[0] });

    // d6: the host has no index for this app's schema: the app says it is too old, stores nothing and keeps reading
    await srv.close();
    srv = await serve(HOSTDIR, PORT, { gone: [`/${DATA}index.json`] });
    const p6 = await phase("d6", { changed }, { fresh: true });
    noteResult("d6", p6.r);
    if (!p6.r.ok) throw new Error(p6.r.error);
    const disk6 = storedOnDisk(p6.data).files, reqs6 = requests(srv.log);
    check("d6_no_index_too_old", p6.r.status === RETIRED && p6.r.noteShown && sorted(reqs6) === asked([]) && !disk6.length && p6.r.page.ok && p6.r.page.glyphPaths > 20,
      { status: p6.r.status, noteOverThePage: p6.r.noteShown, requestsToHost: reqs6, filesOnDiskFromHost: disk6, page50: p6.r.page, screenshot: p6.shots[0] });
  } finally { await srv.close().catch(() => {}); }
}

/** e: what CapacitorStorage's calls do on iOS: exact plugin results and error texts. */
async function checkE() {
  const { r } = await phase("e", {}, { fresh: true });
  if (!r.ok) throw new Error(r.error);
  noteResult("e", r);
  const probe = Object.fromEntries(Object.entries(r).filter(([k]) => !["ok", "phase", "firstDrawn", "opening", "userAgent", "origin", "pageErrors"].includes(k)));
  write("e_plugin_probe.json", probe);
  const names = Object.keys(probe);
  const must = ["writeFile 190000 bytes base64, recursive", "readFile without encoding", "readdir root", "readdir subdirectory"];
  const eq = probe["readFile without encoding"]?.value;
  const shape = probe["readdir root"]?.value?.files?.[0];
  check("e_capacitor_storage_calls", must.every((k) => probe[k]?.ok) && eq?.equal === true && !!shape && typeof shape.name === "string",
    { callsThatFailed: names.filter((k) => !probe[k].ok && !/missing|without recursive/.test(k)), expectedFailures: Object.fromEntries(names.filter((k) => !probe[k].ok).map((k) => [k, `${probe[k].code} ${probe[k].message}`])), readdirEntryShape: shape ?? null, directoryNamesAccepted: names.filter((k) => k.startsWith("writeFile directory=")).map((k) => `${k}: ${probe[k].ok ? probe[k].value.uri : probe[k].message}`), evidence: "report/ios/e_plugin_probe.json" });
}

/** f: what apps built before schema 6 kept (a store for each kind of file, web/src/store.ts `dropOld`) is removed at the
 *  start, and nothing else is. */
async function checkF() {
  // a first start makes the data folder; the old stores are put in it while the app is closed
  const first = await phase("f", {}, { fresh: true });
  if (!first.r.ok) throw new Error(first.r.error);
  xc(["simctl", "terminate", dev.udid, ID], { check: false });
  const root = noCloud(first.data);
  const old = ["packs/v5/state.json", "packs/indopak13/v5/state.json", "stop/v1/state.json", "stop/indopak16/v1/state.json", "madd/v1/state.json", "shawahid/v1/state.json"];
  const other = "kept-by-the-check/a.json";
  for (const f of [...old, other]) { mkdirSync(dirname(join(root, f)), { recursive: true }); writeFileSync(join(root, f), "{}"); }
  const look = () => filesUnder(root, ["packs/", "stop/", "madd/", "shawahid/", `${dirname(other)}/`]);
  const before = look();
  const p = await phase("f");
  noteResult("f", p.r);
  if (!p.r.ok) throw new Error(p.r.error);
  const after = look();
  check("f_old_stores_removed", before.length === old.length + 1 && JSON.stringify(after) === JSON.stringify([other]), { status: p.r.status, plantedBeforeTheStart: before, afterIt: after });
}

/** The phone in Arabic: a fresh install opens in Arabic by itself. In English (check a's start) it opens in English, or this says
 *  nothing. The simulator's own language is changed, as a person would, and put back. */
async function checkG(english) {
  const spawn = (...a) => xc(["simctl", "spawn", dev.udid, "defaults", ...a], { check: false }).trim();
  const restart = () => { xc(["simctl", "shutdown", dev.udid]); xc(["simctl", "boot", dev.udid]); xc(["simctl", "bootstatus", dev.udid, "-b"]); };
  const was = spawn("read", "-g", "AppleLanguages");
  spawn("write", "-g", "AppleLanguages", "-array", "ar-SA", "en-US");
  restart();
  try {
    const { r, shots } = await phase("g", {}, { fresh: true });
    noteResult("g", r);
    if (!r.ok) throw new Error(r.error);
    const o = r.opening;
    check("g_opens_in_arabic", o.lang === "ar" && o.dir === "rtl" && o.pressed === "ar" && english?.lang === "en" && english.pressed === "en",
      { status: `in Arabic: ${o.lang}, ${o.dir}, device ${o.device.join(" ")}; in English: ${english?.lang}`, opening: o, english, screenshot: shots[0] });
  } finally { if (was) spawn("write", "-g", "AppleLanguages", was.replace(/\s+/g, " ")); }
}

// ---- main ------------------------------------------------------------------------------------------------------------
let code = 1;
let bootedBySelf = false;
try {
  result.run.xcode = xc(["xcodebuild", "-version"], { check: false }).trim().replace(/\n/g, "; ");
  result.run.macos = (await run("sw_vers", [])).tail.trim().replace(/\n/g, "; ");
  result.run.runtimes = xc(["simctl", "list", "runtimes"], { check: false }).trim().split("\n");
  result.run.node = process.version;
  say(`${result.run.xcode}`);
  if (!flag("--no-web")) await webBuild();
  if (!flag("--no-build")) await nativeBuild();
  copyApp();
  dev = pickDevice();
  result.run.device = { name: dev.name, runtime: dev.runtime, udid: "<udid>" };
  say(`simulator: ${dev.name}, ${dev.runtime}`);
  if (!/Booted/.test(xc(["simctl", "list", "devices", dev.udid], { check: false }))) { bootedBySelf = true; xc(["simctl", "boot", dev.udid], { check: false }); }
  xc(["simctl", "bootstatus", dev.udid, "-b"]);
  if (only.has("ab")) await guard("a", checkAB);
  if (only.has("c")) await guard("c", checkC);
  if (only.has("d")) await guard("d", checkD);
  if (only.has("e")) await guard("e", checkE);
  if (only.has("f")) await guard("f", checkF);
  if (only.has("g")) await guard("g", () => checkG(opened));   // (the last: it starts the simulator again)
  const dd = dataDir();
  if (dd) result.sizes.appDataFolderBytesAtEnd = dirSize(dd);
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
  if (dev && bootedBySelf && !flag("--keep-sim")) xc(["simctl", "shutdown", dev.udid], { check: false });
  process.exit(code);
}
