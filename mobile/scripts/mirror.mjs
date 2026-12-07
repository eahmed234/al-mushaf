// Mirror the deployed site (https://al-mushaf.pages.dev) into the Capacitor web folder, www/, for the mobile spike.
//
// A clone of this repo cannot build web/ (its public/ folder is generated from gitignored sources), so the spike takes
// the web app exactly as deployed:
//   - index.html, and every hashed JS / CSS / WASM file it references, followed through the JS files;
//   - the font the JS names (a string literal ending in .otf) and its licence (<font>.LICENSE.txt);
//   - site.json, and from it, for the chosen ruwāt only: the options catalogue, every pack bundle and every page view.
// Paths come from site.json's templates (packs.file, options, views.file), not from this script.
//
// It then adds the spike harness (harness/ → www/spike/), injects one <script src="/spike/probe.js"> into the copied
// index.html, and writes site.json cut down to the mirrored ruwāt (the deployed one is kept as spike/site.full.json).
// Everything it changed is listed in www/spike/manifest.json, with every file's size and sha256.
//
// It fails, and leaves www/ as it was, if any file is missing (the site answers a missing path with its index.html,
// so a text/html answer where a file is expected counts as missing), is not valid JSON, has the wrong magic bytes, a
// wrong size, a font hash other than the one the JS expects, or a pack / view / catalogue for another rāwī, bundle or
// page than site.json says.
//
//   node scripts/mirror.mjs                         Ḥafṣ and Warsh
//   node scripts/mirror.mjs --ruwat hafs,qalun      a chosen set
//   node scripts/mirror.mjs --ruwat all             all ruwāt (about 20 × 3.7 MB of packs)
//   options: --site URL  --out DIR (default www)  --jobs N (default 8)
//            --download-test RAWI|none: the rāwī whose bundles harness check d downloads at runtime (default qalun,
//            or the first rāwī not mirrored); the mirror fetches them only to record their sha256, and stores none
//
// The site publishes no hash index (web/scripts/assets.mjs drops each bundle's `hash` and does not publish
// build/pack/madinah15/index.json), so the hashes here are the mirror's own, taken when it fetched the files.
import { createHash } from "node:crypto";
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
export const DEFAULT_SITE = "https://al-mushaf.pages.dev";
export const DEFAULT_RUWAT = ["hafs", "warsh"];
/** The site.json shape this script reads; a different schema is reported but read if the fields are there. */
const KNOWN_SITE_SCHEMA = 1;
const PLACEHOLDERS = new Set(["rawi", "bundle", "page3"]);

export class MirrorError extends Error {}
const fail = (msg) => { throw new MirrorError(msg); };

const sha256 = (buf) => createHash("sha256").update(buf).digest("hex");
const isHtml = (buf) => /^\s*<!doctype html|^\s*<html/i.test(buf.subarray(0, 64).toString("utf8"));

/** GET with retries (the site sometimes drops a TLS connection); returns {buf, type, etag}. */
async function get(site, path, { tries = 4, timeoutMs = 60_000 } = {}) {
  const url = new URL(path, site).href;
  let last;
  for (let i = 0; i < tries; i++) {
    try {
      const r = await fetch(url, { signal: AbortSignal.timeout(timeoutMs), headers: { "cache-control": "no-cache" } });
      if (r.status === 404) fail(`${path}: HTTP 404`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const buf = Buffer.from(await r.arrayBuffer());
      const len = r.headers.get("content-length");
      if (len !== null && !r.headers.get("content-encoding") && +len !== buf.length)
        throw new Error(`got ${buf.length} bytes, Content-Length says ${len}`);
      return { buf, type: r.headers.get("content-type") ?? "", etag: r.headers.get("etag") };
    } catch (e) {
      if (e instanceof MirrorError) throw e;
      last = e;
      await new Promise((res) => setTimeout(res, 500 * 2 ** i));
    }
  }
  fail(`${path}: could not fetch from ${url} after ${tries} tries: ${last?.cause?.message ?? last?.message ?? last}`);
}

/** Expect a non-HTML file (the site's fallback for a missing path is its index.html with status 200). */
function notFallback(path, f) {
  if (/text\/html/i.test(f.type) || isHtml(f.buf)) fail(`${path}: missing on the site (the answer is an HTML page, the site's fallback for a missing file)`);
}
function json(path, f) {
  notFallback(path, f);
  try { return JSON.parse(f.buf.toString("utf8")); } catch (e) { fail(`${path}: not valid JSON: ${e.message}`); }
}
function fill(template, vars, what) {
  for (const m of template.matchAll(/\{(\w+)\}/g)) if (!PLACEHOLDERS.has(m[1]))
    fail(`site.json ${what} "${template}" has a placeholder {${m[1]}} this script does not know (it knows ${[...PLACEHOLDERS].join(", ")}): update scripts/mirror.mjs`);
  return template.replace(/\{(\w+)\}/g, (_, k) => {
    if (vars[k] === undefined) fail(`site.json ${what} "${template}" needs {${k}}, which this script has no value for here`);
    return vars[k];
  });
}
/** Same-origin paths in HTML attributes (src=, href=), as root paths. */
function htmlRefs(html) {
  const out = new Set();
  for (const m of html.matchAll(/\b(?:src|href)\s*=\s*["']([^"'#?]+)["']/gi)) {
    const v = m[1];
    if (/^[a-z]+:|^\/\//i.test(v)) continue;
    out.add(new URL(v, "http://x/").pathname);
  }
  return [...out];
}
/** Hashed build files (name-HASH.js/.css/.wasm, as Vite writes them) named in a JS or CSS file, as root paths. */
function codeRefs(text, from) {
  const out = new Set();
  for (const m of text.matchAll(/["'`(]((?:\.{1,2}\/|\/)?(?:[\w.-]+\/)*[\w.-]+-[\w-]{8}\.(?:js|mjs|css|wasm))["'`)]/g)) {
    const v = m[1];
    // "./x.js" and "x.js" are relative to the referring file; "assets/x.js" (Vite's preload list) to the site root
    const base = v.startsWith(".") || !v.includes("/") ? new URL(from, "http://x/") : new URL("/", "http://x/");
    out.add(new URL(v, base).pathname);
  }
  return [...out];
}

/**
 * Mirror `site` into `out`. Returns the manifest. Throws MirrorError (and leaves `out` untouched) on any problem.
 * `harness`: the folder copied to <out>/spike/ (must hold probe.js).
 */
export async function mirror({ site = DEFAULT_SITE, ruwat = DEFAULT_RUWAT, out, harness = join(HERE, "../harness"), jobs = 8, downloadTest, log = console.log,
  capacitorJs = join(HERE, "../node_modules/@capacitor/core/dist/capacitor.js") } = {}) {
  if (!out) fail("no output folder");
  if (!existsSync(join(harness, "probe.js"))) fail(`no harness at ${harness} (probe.js missing)`);
  if (!existsSync(capacitorJs)) fail(`missing ${capacitorJs}: run npm install in mobile/ first`);
  site = site.replace(/\/?$/, "/");
  const t0 = Date.now();
  const files = {};      // root path → {bytes, sha256, type, etag}
  const bodies = new Map();
  const keep = (path, f) => {
    files[path] = { bytes: f.buf.length, sha256: sha256(f.buf), type: f.type, etag: f.etag };
    bodies.set(path, f.buf);
  };

  // 1. the app: index.html and the build files it reaches
  const index = await get(site, "/");
  if (!/text\/html/i.test(index.type) || !isHtml(index.buf)) fail(`/: expected the app's index.html, got ${index.type || "no content type"}`);
  const html = index.buf.toString("utf8");
  if (!/<script[^>]*type=["']module["']/i.test(html)) fail("/: index.html has no <script type=module>: is this the al-Mushaf demo?");
  const entry = /<script[^>]*type=["']module["'][^>]*src=["']([^"']+)["']|<script[^>]*src=["']([^"']+)["'][^>]*type=["']module["']/i.exec(html);
  const entryPath = entry ? new URL(entry[1] ?? entry[2], "http://x/").pathname : fail("/: index.html has no module script with a src");
  const queue = htmlRefs(html), seen = new Set(queue);
  const code = [];
  while (queue.length) {
    const path = queue.shift();
    const f = await get(site, path);
    notFallback(path, f);
    if (path.endsWith(".wasm") && f.buf.readUInt32BE(0) !== 0x0061736d) fail(`${path}: not a WebAssembly module (no \\0asm magic)`);
    keep(path, f);
    if (/\.(m?js|css)$/.test(path)) {
      const text = f.buf.toString("utf8");
      code.push(text);
      for (const ref of codeRefs(text, path)) if (!seen.has(ref)) { seen.add(ref); queue.push(ref); }
    }
  }
  const wasm = Object.keys(files).filter((p) => p.endsWith(".wasm"));
  if (wasm.length !== 1) fail(`expected one .wasm file (HarfBuzz) reachable from index.html, found ${wasm.length}: ${wasm.join(", ") || "none"}`);
  const js = code.join("\n");

  // 2. the font the JS names, its expected sha256 if the JS states one, and its licence
  const fontNames = [...new Set([...js.matchAll(/["']\/?([\w.-]+\.otf)["']/g)].map((m) => m[1]))];
  if (fontNames.length !== 1) fail(`expected one .otf file named in the JS, found ${fontNames.length}: ${fontNames.join(", ") || "none"}`);
  const fontPath = "/" + fontNames[0];
  const font = await get(site, fontPath);
  notFallback(fontPath, font);
  const magic = font.buf.readUInt32BE(0);
  if (magic !== 0x4f54544f && magic !== 0x00010000) fail(`${fontPath}: not an OpenType font (magic ${magic.toString(16)})`);
  keep(fontPath, font);
  const want = new RegExp(`["']${fontNames[0].replace(/\./g, "\\.")}["']\\s*,\\s*sha256\\s*:\\s*["']([0-9a-f]{64})["']`).exec(js)?.[1] ?? null;
  if (want && files[fontPath].sha256 !== want) fail(`${fontPath}: sha256 ${files[fontPath].sha256}, the JS expects ${want}`);
  if (!want) log(`mirror: WARNING: no sha256 for ${fontNames[0]} found in the JS; the font's hash is recorded but not checked`);
  const licPath = fontPath + ".LICENSE.txt";
  const lic = await get(site, licPath);
  notFallback(licPath, lic);
  if (!/SIL OPEN FONT LICENSE/i.test(lic.buf.toString("utf8"))) fail(`${licPath}: does not hold the SIL Open Font License text`);
  keep(licPath, lic);

  // 3. site.json and the chosen ruwāt's data
  const siteFile = await get(site, "/site.json");
  const s = json("/site.json", siteFile);
  keep("/spike/site.full.json", siteFile);
  const warnings = [];
  if (s.schema !== KNOWN_SITE_SCHEMA) warnings.push(`site.json schema is ${s.schema}; this script was written for schema ${KNOWN_SITE_SCHEMA}`);
  if (typeof s.packs?.file !== "string" || !s.packs.bundles || typeof s.options !== "string" || typeof s.views?.file !== "string" || !s.views.ruwat || !Array.isArray(s.surahs))
    fail("site.json: expected packs.file, packs.bundles, options, views.file, views.ruwat and surahs (site.json changed shape: update scripts/mirror.mjs)");
  const all = Object.keys(s.packs.bundles);
  const chosen = ruwat === "all" || (ruwat.length === 1 && ruwat[0] === "all") ? all : ruwat;
  const unknown = chosen.filter((r) => !all.includes(r));
  if (unknown.length) fail(`unknown rāwī ${unknown.join(", ")}; site.json has: ${all.join(", ")}`);
  if (!chosen.includes("warsh")) warnings.push("warsh is not mirrored: the demo opens on Warsh when the URL names no rāwī, so open it with #r=<rāwī>");

  const tasks = [];
  for (const rawi of chosen) {
    tasks.push(async () => {
      const path = "/" + fill(s.options, { rawi }, "options");
      const f = await get(site, path);
      const c = json(path, f);
      if (c.rawi !== rawi) fail(`${path}: catalogue of "${c.rawi}", expected "${rawi}"`);
      keep(path, f);
    });
    for (const [bundle, first, last] of s.packs.bundles[rawi]) tasks.push(async () => {
      const path = "/" + fill(s.packs.file, { rawi, bundle }, "packs.file");
      const f = await get(site, path);
      const b = json(path, f);
      if (b.rawi !== rawi || b.bundle !== bundle) fail(`${path}: holds ${b.rawi}/${b.bundle}, expected ${rawi}/${bundle}`);
      const got = Object.keys(b.pages ?? {}).map(Number).sort((x, y) => x - y);
      const exp = Array.from({ length: last - first + 1 }, (_, i) => first + i);
      if (got.join() !== exp.join()) fail(`${path}: pages ${got.join(",")}, site.json says ${first}-${last}`);
      keep(path, f);
    });
    for (const page of s.views.ruwat[rawi] ?? []) tasks.push(async () => {
      const path = "/" + fill(s.views.file, { rawi, page3: String(page).padStart(3, "0") }, "views.file");
      const f = await get(site, path);
      const v = json(path, f);
      if (v.rawi !== rawi || v.page !== page) fail(`${path}: holds ${v.rawi} page ${v.page}, expected ${rawi} page ${page}`);
      if (!Array.isArray(v.lines)) fail(`${path}: no lines`);
      keep(path, f);
    });
  }
  // the runtime download test (harness check d): a rāwī not mirrored, its bundles fetched here only for their sha256
  const testRawi = downloadTest === false ? null
    : downloadTest ?? (all.includes("qalun") && !chosen.includes("qalun") ? "qalun" : all.find((r) => !chosen.includes(r)) ?? chosen[0]);
  if (testRawi && !all.includes(testRawi)) fail(`unknown rāwī for the download test: ${testRawi}`);
  const testFiles = [];
  if (testRawi) for (const [bundle, first, last] of s.packs.bundles[testRawi]) tasks.push(async () => {
    const path = "/" + fill(s.packs.file, { rawi: testRawi, bundle }, "packs.file");
    const f = await get(site, path);
    const b = json(path, f);
    if (b.rawi !== testRawi || b.bundle !== bundle) fail(`${path}: holds ${b.rawi}/${b.bundle}, expected ${testRawi}/${bundle}`);
    testFiles.push({ path, first, last, bytes: f.buf.length, sha256: sha256(f.buf) });
  });

  let done = 0;
  const workers = Array.from({ length: Math.max(1, jobs) }, async () => {
    while (tasks.length) {
      await tasks.shift()();
      if (++done % 100 === 0) log(`mirror: ${done} data files`);
    }
  });
  await Promise.all(workers);

  // 4. the mirrored site.json: only the ruwāt mirrored, so the demo offers only what is on disk
  const cut = {
    ...s,
    packs: { ...s.packs, bundles: Object.fromEntries(chosen.map((r) => [r, s.packs.bundles[r]])) },
    views: { ...s.views, ruwat: Object.fromEntries(chosen.filter((r) => s.views.ruwat[r]).map((r) => [r, s.views.ruwat[r]])) },
  };
  const cutBuf = Buffer.from(JSON.stringify(cut));
  keep("/site.json", { buf: cutBuf, type: "application/json", etag: null });

  // 5. index.html with the probe; the harness
  const tag = `<script src="/spike/probe.js"></script>`;
  const injected = html.replace(/(<script[^>]*type=["']module["'])/i, `${tag}\n  $1`);
  if (injected === html) fail("could not inject the probe into index.html");
  keep("/index.html", { buf: Buffer.from(injected), type: "text/html", etag: index.etag });

  const manifest = {
    site: site.replace(/\/$/, ""),
    fetched: new Date().toISOString(),
    seconds: (Date.now() - t0) / 1000,
    ruwat: chosen,
    siteRuwat: all,
    siteSchema: s.schema,
    entry: entryPath,
    wasm: wasm[0],
    downloadTest: testRawi ? { rawi: testRawi, files: testFiles.sort((a, b) => a.first - b.first) } : null,
    font: { file: fontPath, sha256: files[fontPath].sha256, expected: want },
    templates: { packs: s.packs.file, options: s.options, views: s.views.file },
    changed: {
      "/index.html": `one line added before the module script: ${tag} (the deployed file's sha256: ${sha256(index.buf)})`,
      "/site.json": "packs.bundles and views.ruwat cut to the mirrored ruwāt; the deployed file is /spike/site.full.json",
      "/spike/": "the spike harness, from mobile/harness/ (not part of the deployed site)",
    },
    warnings,
    files,
  };

  // write to a fresh folder and swap it in, so a failed run never leaves a half mirror
  const dest = resolve(out), tmp = `${dest}.tmp-${process.pid}`;
  rmSync(tmp, { recursive: true, force: true });
  for (const [path, buf] of bodies) {
    const p = join(tmp, path === "/" ? "index.html" : path);
    mkdirSync(dirname(p), { recursive: true });
    writeFileSync(p, buf);
  }
  cpSync(harness, join(tmp, "spike"), { recursive: true });
  cpSync(capacitorJs, join(tmp, "spike/capacitor.js"));
  files["/spike/capacitor.js"] = { bytes: readFileSync(capacitorJs).length, sha256: sha256(readFileSync(capacitorJs)), type: null, etag: null, from: "node_modules/@capacitor/core/dist/capacitor.js" };
  for (const f of readdirSync(harness)) {
    const buf = readFileSync(join(harness, f));
    files[`/spike/${f}`] = { bytes: buf.length, sha256: sha256(buf), type: null, etag: null, from: "mobile/harness" };
  }
  writeFileSync(join(tmp, "spike/manifest.json"), JSON.stringify(manifest, null, 1));
  rmSync(dest, { recursive: true, force: true });
  renameSync(tmp, dest);
  return manifest;
}

function parseArgs(argv) {
  const o = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i], v = () => { const x = argv[++i]; if (x === undefined) fail(`${a} needs a value`); return x; };
    if (a === "--site") o.site = v();
    else if (a === "--ruwat") o.ruwat = v().split(",").map((x) => x.trim()).filter(Boolean);
    else if (a === "--out") o.out = v();
    else if (a === "--jobs") o.jobs = +v();
    else if (a === "--download-test") { const x = v(); o.downloadTest = x === "none" ? false : x; }
    else if (a === "-h" || a === "--help") { console.log("usage: node scripts/mirror.mjs [--ruwat hafs,warsh|all] [--site URL] [--out DIR] [--jobs N]"); process.exit(0); }
    else fail(`unknown argument ${a}`);
  }
  return o;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const o = parseArgs(process.argv.slice(2));
    o.out ??= join(HERE, "../www");
    const m = await mirror(o);
    const n = Object.keys(m.files).length;
    const mb = Object.values(m.files).reduce((a, f) => a + (f.bytes ?? 0), 0) / 1e6;
    for (const w of m.warnings) console.log(`mirror: WARNING: ${w}`);
    console.log(`mirror: ${n} files, ${mb.toFixed(1)} MB, ruwāt ${m.ruwat.join(", ")} of ${m.siteRuwat.length}, from ${m.site} ` +
      `in ${m.seconds.toFixed(1)} s → ${o.out} (wasm ${m.wasm}, font sha256 ${m.font.sha256.slice(0, 12)}… ${m.font.expected ? "matches the JS" : "not checked"})`);
  } catch (e) {
    console.error(`mirror: FAILED: ${e instanceof MirrorError ? e.message : e.stack}`);
    console.error("mirror: www/ was left as it was.");
    process.exit(1);
  }
}
