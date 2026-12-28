// TEST BUILDS ONLY. This file is never part of web/dist-app or of an app that ships: scripts/ios.mjs copies it into the
// copy of the web build that goes into the *test* app (ios/App/App/public) and adds one <script> tag for it to that
// copy's index.html. It is not in web/src.
//
// On iOS there is no devtools socket to drive the page from outside (Android's run uses one), so the page drives
// itself and reports through files: after the app's own entry (src/app.ts) has drawn a page, this script
//   1. waits for the host script to write Documents/phase.json (which check to run now),
//   2. runs that phase against the page the way the Android run does (location.hash = "#r=<rawi>&p=<page>", then waits
//      for the header and the glyph paths),
//   3. writes Documents/result-<phase>.json, and for each screenshot Documents/shot-<name>.marker, then waits for the
//      host's Documents/ack-<name> (the host has taken `simctl io screenshot` by then),
// all through the Capacitor Filesystem plugin. The host (scripts/ios.mjs) decides pass or fail from the numbers.
// Static parameters (the pages to draw) are in the bundle's /ios-test.json. A launch with no phase.json does nothing.
(() => {
  const DRAWN = () => document.querySelectorAll("#pages .page svg path").length;
  const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));
  const fs = () => window.Capacitor?.Plugins?.Filesystem;
  const pageErrors = [];
  const text = (x) => String(x?.stack ?? x?.message ?? x).slice(0, 600);
  window.addEventListener("error", (e) => pageErrors.push({ kind: "error", text: text(e.error ?? e.message) }));
  window.addEventListener("unhandledrejection", (e) => pageErrors.push({ kind: "unhandledrejection", text: text(e.reason) }));
  const consoleError = console.error.bind(console);
  console.error = (...a) => { pageErrors.push({ kind: "console.error", text: a.map(text).join(" ").slice(0, 600) }); consoleError(...a); };

  // Every file the page asks for, by its path: WebKit lists none of an app's own (capacitor:) under performance's
  // "resource", so the page's fetch is counted here, before any script of the app has run.
  const asked = [], plainFetch = window.fetch.bind(window);
  window.fetch = (what, ...a) => { asked.push(new URL(what?.url ?? what, location.href)); return plainFetch(what, ...a); };

  async function waitFor(f, ms, what) {
    const t0 = Date.now();
    for (;;) { const v = await f(); if (v) return v; if (Date.now() - t0 > ms) throw new Error(`timed out (${ms} ms) waiting for ${what}`); await sleep(50); }
  }
  // the folders of the readings on a site and in the app's storage (web/src/readings.ts), from /ios-test.json
  let DATA = "", STORE = "";

  // Documents/ through the plugin. A missing file is found with readdir, not by a failed read: Capacitor logs each
  // failed call as a console error.
  const documents = async () => {
    let r;
    try { r = await fs().readdir({ path: "", directory: "DOCUMENTS" }); } catch { r = await fs().readdir({ path: ".", directory: "DOCUMENTS" }); }
    return r.files.map((f) => (typeof f === "string" ? f : f.name));
  };
  const readDoc = async (name) => (await fs().readFile({ path: name, directory: "DOCUMENTS", encoding: "utf8" })).data;
  const writeDoc = (name, s) => fs().writeFile({ path: name, data: s, directory: "DOCUMENTS", encoding: "utf8" });

  /** The page is drawn and settled: ask the host for a screenshot, wait until it says it has it. */
  async function shot(name) {
    await sleep(500);
    await writeDoc(`shot-${name}.marker`, name);
    await waitFor(async () => (await documents()).includes(`ack-${name}`), 150_000, `the host's screenshot ${name}`);
  }

  const status = () => document.getElementById("pack-status")?.textContent ?? "";
  const settled = () => { const s = status(); return s && !s.startsWith("Checking") && !s.startsWith("Downloading") ? s : ""; };
  const waitStatus = async (ms = 120_000) => { await waitFor(settled, ms, "the sync's status"); return status(); };

  /** Draw a page by the hash; wait until the page drawn is that rāwī's and that page's ({ok, ms, paths, header}). The Android
   *  run's wait, plus two guards: the rāwī select must name the rāwī and the demo must have drawn again (window.__last
   *  is replaced after each draw), or "Ḥafṣ 3" right after "Qālūn 3" would be satisfied by Qālūn's header. */
  async function turn(rawi, page) {
    const t = performance.now();
    const target = `#r=${rawi}&p=${page}`, already = location.hash === target, before = window.__last;
    const want = () => {
      const h = document.querySelector("#pages .page h2");
      const sel = document.querySelector("#rawi")?.selectedOptions[0]?.textContent ?? "";
      return !!(h && sel && document.querySelector("#rawi").value === rawi && h.textContent.startsWith(sel) && h.textContent.includes(`page ${page} `) && DRAWN() > 20 && (already || window.__last !== before));
    };
    location.hash = target;
    let ok = false;
    while (performance.now() - t < 60_000) { if (want()) { ok = true; break; } await sleep(5); }
    const d = window.__last ?? {};
    return { ok, ms: performance.now() - t, rawi: document.querySelector("#rawi")?.value ?? "", paths: DRAWN(), header: document.querySelector("#pages .page h2")?.textContent ?? "", layoutMs: d.layout, paintMs: d.paint, error: document.getElementById("error")?.textContent ?? "" };
  }
  // the files of the readings the page asked of the app's own copy, by their paths
  const resources = () => asked.filter((u) => u.protocol === location.protocol && u.host === location.host).map((u) => u.pathname).filter((n) => n.startsWith(`/${DATA}`) && !n.endsWith("/index.json"));
  /** The ṭūl signs drawn on the page: its paths that are the outline the key shows for that sign. Null: no key to read it from. */
  const tulSigns = () => {
    const d = document.querySelectorAll("#key-madd li")[2]?.querySelector("path")?.getAttribute("d");
    return d ? [...document.querySelectorAll("#pages .page svg path")].filter((p) => p.getAttribute("d") === d).length : null;
  };
  /** Draw a page and say what was drawn on it. */
  const drawn = async (rawi, page) => {
    const t = await turn(rawi, page);
    return { ok: t.ok, header: t.header, glyphPaths: t.paths, tulSigns: tulSigns() };
  };
  const hex = async (u8) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", u8))].map((x) => x.toString(16).padStart(2, "0")).join("");

  /** Every file below readings/v6/ in the app's storage (LIBRARY_NO_CLOUD), as the plugin lists it. */
  async function stored() {
    const out = [];
    const walk = async (rel) => {
      let r; try { r = await fs().readdir({ path: `${STORE}${rel}`, directory: "LIBRARY_NO_CLOUD" }); } catch { return; }
      for (const e of r.files) { const n = typeof e === "string" ? e : e.name; if (typeof e !== "string" && e.type === "directory") await walk(`${rel}${n}/`); else out.push(rel + n); }
    };
    await walk("");
    return out.sort();
  }
  async function readBack(name) {
    try {
      const r = await fs().readFile({ path: STORE + name, directory: "LIBRARY_NO_CLOUD" });
      const u8 = Uint8Array.from(atob(r.data), (c) => c.charCodeAt(0));
      return { bytes: u8.length, sha256: await hex(u8), dataType: typeof r.data };
    } catch (e) { return { error: `${e.code ?? ""} ${e.message ?? e}` }; }
  }

  /** The phone's controls against the screen's safe area (the clock and notch above, the home indicator below): what is
   *  wrong, as sentences; none = all clear. `insets` are the page's own env() values, so a screen without a notch gives 0. */
  function safeArea(what) {
    const m = document.createElement("div");
    m.style.cssText = "position:fixed;visibility:hidden;padding-top:env(safe-area-inset-top);padding-bottom:env(safe-area-inset-bottom)";
    document.body.append(m);
    const cs = getComputedStyle(m), insets = { top: parseFloat(cs.paddingTop), bottom: parseFloat(cs.paddingBottom) };
    m.remove();
    const problems = [], seen = [];
    const box = (e) => { const b = e.getBoundingClientRect(); return { top: Math.round(b.top), bottom: Math.round(b.bottom) }; };
    for (const e of document.querySelectorAll(what)) {
      if (!e.getClientRects().length || getComputedStyle(e).visibility === "hidden") continue;
      const b = box(e), id = e.id || e.textContent.trim().slice(0, 20);
      seen.push(id);
      if (b.top < insets.top - 1) problems.push(`${id} at ${b.top} is under the clock (safe from ${insets.top})`);
      if (b.bottom > innerHeight - insets.bottom + 1) problems.push(`${id} ends at ${b.bottom}, under the home indicator (safe to ${innerHeight - insets.bottom})`);
    }
    const s = document.getElementById("pack-note"), drawer = document.getElementById("drawer");
    if (seen.includes("pack-note") && drawer.getClientRects().length && box(s).bottom > box(drawer).top) problems.push(`pack-note ends at ${box(s).bottom}, over the margin (from ${box(drawer).top})`);
    return { insets, controlsSeen: seen, problems };
  }
  /** The foot line measured at rest, then the margin's tabs with it open and shown; each measured again with the notch
   *  spacing taken out, which must be caught. The app's note, which an offline start does not show, is put up for it. */
  async function barsCheck(shoot) {
    const broken = document.createElement("style");
    broken.textContent = "#rest { transform: translateY(40px) !important } #pack-note { top: 0 !important }";
    const measured = (what) => {
      const good = safeArea(what);
      document.head.append(broken);
      const bad = safeArea(what);
      broken.remove();
      return { good, bad: bad.problems };
    };
    const rest = measured("#foot button");
    const note = document.getElementById("pack-note"), was = note.hidden;
    const unasked = !was;   // a note at an offline start would be over the page at every launch
    document.getElementById("options-open").click();
    note.querySelector("span").textContent = document.getElementById("pack-status").textContent;
    note.hidden = false;
    await sleep(400);
    const open = measured("#mtabs button, #mclose, #pack-note");
    if (shoot) await shoot();
    note.hidden = was;
    document.getElementById("mclose").click();
    await sleep(500);   // closing goes back one history entry: a link set before that is done would be undone by it
    return { insets: rest.good.insets, controlsSeen: [...rest.good.controlsSeen, ...open.good.controlsSeen],
      problems: [...rest.good.problems, ...open.good.problems], noteShownUnasked: unasked, brokenInputProblems: [...rest.bad, ...open.bad] };
  }
  window.__barsCheck = barsCheck;

  // ---- phases: each returns what the host's check needs -------------------------------------------------------------------
  const phases = {
    // a and b: the test build's site origin is unreachable (nothing listens), so the app starts on the readings in the bundle
    async ab(cfg) {
      const siteFetch = await fetch(`${cfg.localOrigin}/${DATA}index.json`, { cache: "no-store" }).then((r) => `HTTP ${r.status}`, (e) => `ERR ${e.name}: ${e.message}`);
      const a = await turn("qalun", 3);
      const st = await waitStatus(30_000);
      await shot("a_qalun_p3_offline");
      const bars = await barsCheck(() => shot("a_bars_safe_area"));
      const pages = [];
      for (const [rawi, page] of cfg.pages) {
        const x = await turn(rawi, page);
        await shot(`b_${rawi}_p${page}`);
        pages.push({ rawi, page, selectedRawi: x.rawi, ok: x.ok, header: x.header, glyphPaths: x.paths, turnMs: Math.round(x.ms), layoutMs: x.layoutMs != null ? Math.round(x.layoutMs) : null, paintMs: x.paintMs != null ? Math.round(x.paintMs) : null, error: x.error || undefined });
      }
      return { siteFetch, bars, a: { rawi: a.rawi, header: a.header, glyphPaths: a.paths, ok: a.ok, status: st }, pages, fileReadsAtStart: resources().length };
    },
    async c(cfg) {
      let live = "";
      for (let i = 0; i < 4 && live !== "HTTP 200"; i++) {
        if (i) await sleep(5000);
        live = await fetch(`${cfg.liveOrigin}/${DATA}index.json`, { cache: "no-store" }).then((r) => `HTTP ${r.status}`, (e) => `ERR ${e.name}`);
      }
      const st = await waitStatus(180_000);
      await shot("c_online_status");
      return { status: st, liveIndexFromWebView: live, drawnPaths: DRAWN(), filesInStorage: (await stored()).length };
    },
    async d1(cfg, ph) {
      const st = await waitStatus(180_000);
      await sleep(500);
      // the page open keeps the files it started with: its signs are the app's own still
      const page = await drawn(ph.changed.rawi, ph.changed.page);
      await shot("d1_sync_status");
      const back = {};
      for (const f of ph.expect) back[f.file] = await readBack(f.file);
      return { status: st, page, files: await stored(), readBackThroughPlugin: back };
    },
    // the host is down: the changed words (only in storage, under their new name) must be drawn; another part's from the app
    async d2(cfg, ph) {
      const st = await waitStatus(60_000);
      const changed = await drawn(ph.changed.rawi, ph.changed.page);
      await shot("d2_warsh_p50_from_storage_offline");
      const after50 = resources();
      const seed = await drawn(ph.changed.rawi, ph.seedPage);
      await shot("d2_warsh_p600_from_seed_offline");
      return { status: st, changed, seed, resourceNamesAfterChangedPage: after50, resourceNamesAtEnd: resources(), files: await stored() };
    },
    async d3() { return { status: await waitStatus(60_000), files: await stored() }; },
    async d4(cfg, ph) {
      const st = await waitStatus(180_000);
      await sleep(500);
      const page = await drawn(ph.changed.rawi, ph.changed.page);
      await shot("d4_bad_bytes_update_failed");
      return { status: st, files: await stored(), page };
    },
    async d6(cfg, ph) {
      const st = await waitStatus(60_000);
      const noteShown = !document.getElementById("pack-note").hidden;
      const page = await drawn(ph.changed.rawi, ph.changed.page);
      await shot("d6_no_index");
      return { status: st, noteShown, page };
    },
    // g: what the first opening said (`opening`), and the app in that language, its settings open
    async g() {
      await waitStatus(60_000);
      document.getElementById("rawi-open").click();
      document.getElementById("mtab-settings").click();
      await shot("g_language");
      return {};
    },
    // f: the start only; the host looks at the folders
    async f() { return { status: await waitStatus(60_000) }; },
    // e: what the Filesystem calls CapacitorStorage uses do on iOS (the same list as the Android run, and Documents)
    async e() {
      await waitStatus(120_000);
      const f = fs(), out = {};
      const t = async (k, g) => { try { out[k] = { ok: true, value: await g() }; } catch (e) { out[k] = { ok: false, code: e.code ?? null, message: String(e.message ?? e) }; } };
      const D = "LIBRARY_NO_CLOUD", P = "probe-e/v6/";
      for (const d of ["LIBRARY_NO_CLOUD", "LIBRARY", "DATA", "DOCUMENTS", "CACHE"]) await t(`writeFile directory=${d} (base64, recursive)`, () => f.writeFile({ path: `probe-e-${d}/a/b.bin`, data: btoa("hello"), directory: d, recursive: true }));
      const big = new Uint8Array(190000).map((_, i) => (i * 31) & 255); let s = "";
      for (let i = 0; i < big.length; i += 0x8000) s += String.fromCharCode(...big.subarray(i, i + 0x8000));
      await t("writeFile 190000 bytes base64, recursive", () => f.writeFile({ path: P + "madinah15/x/big.bin", data: btoa(s), directory: D, recursive: true }));
      await t("readFile without encoding", async () => { const r = await f.readFile({ path: P + "madinah15/x/big.bin", directory: D }); const u = Uint8Array.from(atob(r.data), (c) => c.charCodeAt(0)); return { dataType: typeof r.data, bytes: u.length, equal: u.every((x, i) => x === big[i]) }; });
      await t("writeFile options/ (second directory)", () => f.writeFile({ path: P + "options/o.json", data: btoa("{}"), directory: D, recursive: true }));
      await t("readdir root", () => f.readdir({ path: P, directory: D }));
      await t("readdir subdirectory", () => f.readdir({ path: P + "madinah15/x/", directory: D }));
      await t("readdir missing directory", () => f.readdir({ path: "nonesuch/", directory: D }));
      await t("readFile missing file", () => f.readFile({ path: P + "nonesuch.json", directory: D }));
      await t("deleteFile missing file", () => f.deleteFile({ path: P + "nonesuch.json", directory: D }));
      await t("writeFile without recursive into a new directory", () => f.writeFile({ path: "probe-e-nr/x/y.bin", data: btoa("hi"), directory: D }));
      await t("deleteFile existing", () => f.deleteFile({ path: P + "options/o.json", directory: D }));
      await t("getUri", () => f.getUri({ path: P, directory: D }));
      return out;
    },
  };

  async function main() {
    // the app's own entry has drawn: the first page is the app's start page
    await waitFor(() => DRAWN() > 20, 120_000, "the app's first page");
    const firstDrawn = { epochMs: Date.now(), perfMs: Math.round(performance.now()), paint: Object.fromEntries(performance.getEntriesByType("paint").map((e) => [e.name, Math.round(e.startTime)])) };
    if (!fs()) return; // a plain browser: nothing to drive
    // the language it opened in, and the introduction's own switch as it stands (none: it is not a fresh install)
    const html = document.documentElement, opening = { lang: html.lang, dir: html.dir, device: [...navigator.languages],
      pressed: document.querySelector("#tour [data-lang][aria-pressed=true]")?.dataset.lang ?? null, says: document.querySelector("#tour h2")?.textContent ?? "" };
    // a fresh install opens on the introduction (web/src/tour.ts): skipped, and waited out
    if (document.body.dataset.tour) {
      for (const step of ["skip", "finish"]) document.querySelector(`#tour [data-tour=${step}]`)?.click();
      await waitFor(() => !document.body.dataset.tour && localStorage.getItem("al-mushaf:reader:v1") !== null, 30_000, "the introduction skipped");
    }
    const cfg = await fetch("/ios-test.json").then((r) => r.json());
    ({ data: DATA, store: STORE } = cfg);
    await waitFor(async () => (await documents()).includes("phase.json"), 600_000, "Documents/phase.json");
    const ph = JSON.parse(await readDoc("phase.json"));
    let result;
    try { result = { ok: true, ...(await phases[ph.phase](cfg, ph)) }; }
    catch (e) { result = { ok: false, error: text(e) }; }
    result.phase = ph.phase;
    result.firstDrawn = firstDrawn;
    result.opening = opening;
    result.userAgent = navigator.userAgent;
    result.origin = location.origin;
    result.pageErrors = pageErrors;
    await writeDoc(`result-${ph.phase}.json`, JSON.stringify(result));
  }
  main().catch((e) => {
    consoleError("ios probe:", e);
    // the host would wait for a result that never comes: tell it
    try { fs().writeFile({ path: "result-error.json", data: JSON.stringify({ error: text(e), pageErrors }), directory: "DOCUMENTS", encoding: "utf8" }); } catch { /* no plugin */ }
  });
})();
