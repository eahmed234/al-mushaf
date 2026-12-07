// Mirror the deployed site (https://al-mushaf.pages.dev) into the Capacitor web folder, www/, for the mobile spike.
//
// A clone of this repo cannot build web/ (its public/ folder is generated from gitignored sources), so the spike takes
// the web app exactly as deployed:
//   - index.html, and every hashed JS / CSS / WASM file it references, followed through the JS files;
//   - the font the JS names (a string literal ending in .otf) and its licence (<font>.LICENSE.txt);
//   - the pack index, pack/v{N}/index.json (docs/packs.md), and from it, for the chosen ruwāt only, the options
//     catalogue and every pack bundle, each checked against the index's bytes and sha256;
//   - site.json (sūrahs, and page views for pages no pack covers: none since packs cover pages 1-604).
// N, the pack schema, is read from the deployed JS (the demo's `pack/v${PACK_SCHEMA}/index.json`), not set here;
// --pack-schema N overrides it. File names come from the index, not from this script.
//
// It then adds the spike harness (harness/ → www/spike/), injects one <script src="/spike/probe.js"> into the copied
// index.html, and cuts the pack index and site.json down to the mirrored ruwāt (the demo builds its rāwī menu from
// the index, and a rāwī without files would fail when picked); the deployed ones are kept as spike/pack-index.full.json
// and spike/site.full.json. Everything it changed is listed in www/spike/manifest.json, with every file's sha256.
//
// It fails, and leaves www/ as it was, if any file is missing (the site answers a missing path with its index.html,
// so a text/html answer where a file is expected counts as missing), is not valid JSON, has the wrong magic bytes,
// bytes or sha256 other than the index says, a font hash other than the one the JS expects, an index of another
// schema, or a pack / catalogue for another rāwī, bundle or pages than its index entry.
//
//   node scripts/mirror.mjs                         Ḥafṣ and Warsh (about 23 MB)
//   node scripts/mirror.mjs --ruwat hafs,qalun      a chosen set
//   node scripts/mirror.mjs --ruwat all             all twenty ruwāt (about 200 MB)
//   options: --site URL  --out DIR (default www)  --jobs N (default 8)  --pack-schema N
import { createHash } from "node:crypto";
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
export const DEFAULT_SITE = "https://al-mushaf.pages.dev";
export const DEFAULT_RUWAT = ["hafs", "warsh"];
/** The site.json shape this script reads; a different schema is reported but read if the fields are there. */
const KNOWN_SITE_SCHEMA = 2;
const PLACEHOLDERS = new Set(["rawi", "page3"]);
const HEX64 = /^[0-9a-f]{64}$/;

/** The pack schema the deployed JS reads: a literal "pack/v5/index.json", or the demo's
 *  `const X=5, f=(t=X)=>\`pack/v${t}/index.json\`` (web/src/pack.ts `packIndexPath`) as minified. */
export function packSchemaOf(js) {
  const lit = [...new Set([...js.matchAll(/pack\/v(\d+)\/index\.json/g)].map((m) => +m[1]))];
  if (lit.length === 1) return { schema: lit[0], from: "a literal pack/vN/index.json in the JS" };
  const t = /\(\s*([\w$]+)\s*=\s*([\w$]+)\s*\)\s*=>\s*`pack\/v\$\{\s*\1\s*\}\/index\.json`/.exec(js);
  if (t) {
    if (/^\d+$/.test(t[2])) return { schema: +t[2], from: "the default of packIndexPath in the JS" };
    const v = new RegExp(`(?:^|[\\s,;{(])${t[2].replace(/\$/g, "\\$")}\\s*=\\s*(\\d+)\\s*[,;]`).exec(js);
    if (v) return { schema: +v[1], from: `the constant ${t[2]} that packIndexPath defaults to in the JS` };
  }
  return null;
}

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
export async function mirror({ site = DEFAULT_SITE, ruwat = DEFAULT_RUWAT, out, harness = join(HERE, "../harness"), jobs = 8, packSchema, log = console.log,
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

  // 3. the pack index of the schema the JS reads, and site.json
  const warnings = [];
  const found = packSchemaOf(js);
  if (packSchema !== undefined && found && found.schema !== packSchema)
    warnings.push(`--pack-schema ${packSchema} given, but the JS reads schema ${found.schema} (${found.from})`);
  if (packSchema === undefined && !found)
    fail("could not find the pack schema in the deployed JS (no pack/vN/index.json): give it with --pack-schema N, and update packSchemaOf in scripts/mirror.mjs");
  const schema = packSchema ?? found.schema;
  const schemaFrom = packSchema !== undefined ? "--pack-schema" : found.from;
  const packDir = `/pack/v${schema}/`, indexPath = packDir + "index.json";
  const indexFile = await get(site, indexPath);
  const idx = json(indexPath, indexFile);
  keep("/spike/pack-index.full.json", indexFile);
  if (idx.schema !== schema) fail(`${indexPath}: an index of schema ${idx.schema}, expected ${schema}`);
  if (!idx.bundles || typeof idx.bundles !== "object" || !idx.options || typeof idx.options !== "object")
    fail(`${indexPath}: expected "bundles" and "options" (docs/packs.md): update scripts/mirror.mjs`);
  const entryOk = (key, e, what) => {
    if (typeof e?.file !== "string" || !HEX64.test(e.sha256 ?? "") || !Number.isInteger(e.bytes))
      fail(`${indexPath}: ${what} ${key} lacks file, sha256 or bytes`);
    if (e.file.startsWith("/") || e.file.split("/").includes("..") || /^[a-z]+:/i.test(e.file)) fail(`${indexPath}: ${what} ${key} has an unsafe file name ${e.file}`);
    if (!e.file.includes(e.sha256.slice(0, 16))) fail(`${indexPath}: ${what} ${key}: file ${e.file} is not named by its sha256 ${e.sha256.slice(0, 16)}`);
  };
  const byRawi = {};
  for (const [key, e] of Object.entries(idx.bundles)) {
    const m = /^([a-z_]+)\/(p\d{3}-\d{3})$/.exec(key);
    if (!m) fail(`${indexPath}: bundle key "${key}" is not "{rawi}/pAAA-BBB"`);
    entryOk(key, e, "bundle");
    if (!Array.isArray(e.pages) || e.pages.length !== 2) fail(`${indexPath}: bundle ${key} lacks pages [first, last]`);
    (byRawi[m[1]] ??= []).push([m[2], e]);
  }
  for (const [rawi, e] of Object.entries(idx.options)) entryOk(rawi, e, "catalogue");
  const all = Object.keys(idx.options).sort();
  for (const r of Object.keys(byRawi)) if (!idx.options[r]) fail(`${indexPath}: bundles of ${r} but no catalogue`);

  const siteFile = await get(site, "/site.json");
  const s = json("/site.json", siteFile);
  keep("/spike/site.full.json", siteFile);
  if (s.schema !== KNOWN_SITE_SCHEMA) warnings.push(`site.json schema is ${s.schema}; this script was written for schema ${KNOWN_SITE_SCHEMA}`);
  if (typeof s.views?.file !== "string" || !s.views.ruwat || typeof s.views.ruwat !== "object" || !Array.isArray(s.surahs))
    fail("site.json: expected views.file, views.ruwat and surahs (site.json changed shape: update scripts/mirror.mjs)");

  const chosen = ruwat === "all" || (ruwat.length === 1 && ruwat[0] === "all") ? all : ruwat;
  const unknown = chosen.filter((r) => !all.includes(r));
  if (unknown.length) fail(`unknown rāwī ${unknown.join(", ")}; ${indexPath} has: ${all.join(", ")}`);
  if (!chosen.includes("warsh")) warnings.push("warsh is not mirrored: the demo opens on Warsh when the URL names no rāwī, so open it with #r=<rāwī>");

  /** A file of the index: fetched, checked against its entry's bytes and sha256, parsed. */
  const fetchEntry = async (e) => {
    const path = packDir + e.file;
    const f = await get(site, path);
    notFallback(path, f);
    if (f.buf.length !== e.bytes) fail(`${path}: ${f.buf.length} bytes, the index says ${e.bytes}`);
    const h = sha256(f.buf);
    if (h !== e.sha256) fail(`${path}: sha256 ${h}, the index says ${e.sha256}`);
    return { path, f, x: json(path, f) };
  };
  const tasks = [];
  for (const rawi of chosen) {
    tasks.push(async () => {
      const { path, f, x } = await fetchEntry(idx.options[rawi]);
      if (x.rawi !== rawi) fail(`${path}: catalogue of "${x.rawi}", expected "${rawi}"`);
      keep(path, f);
    });
    for (const [bundle, e] of byRawi[rawi] ?? []) tasks.push(async () => {
      const { path, f, x } = await fetchEntry(e);
      if (x.rawi !== rawi || x.bundle !== bundle) fail(`${path}: holds ${x.rawi}/${x.bundle}, expected ${rawi}/${bundle}`);
      if (x.schema !== undefined && x.schema !== schema) fail(`${path}: a bundle of schema ${x.schema} in the schema ${schema} folder`);
      const got = Object.keys(x.pages ?? {}).map(Number).sort((a, b) => a - b);
      const exp = Array.from({ length: e.pages[1] - e.pages[0] + 1 }, (_, i) => e.pages[0] + i);
      if (got.join() !== exp.join()) fail(`${path}: pages ${got.join(",")}, the index says ${e.pages[0]}-${e.pages[1]}`);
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

  let done = 0;
  const workers = Array.from({ length: Math.max(1, jobs) }, async () => {
    while (tasks.length) {
      await tasks.shift()();
      if (++done % 100 === 0) log(`mirror: ${done} data files`);
    }
  });
  await Promise.all(workers);

  // 4. the mirrored index and site.json: only the ruwāt mirrored, so the demo offers only what is on disk
  const cutIdx = {
    ...idx,
    bundles: Object.fromEntries(Object.entries(idx.bundles).filter(([k]) => chosen.includes(k.split("/")[0]))),
    options: Object.fromEntries(chosen.map((r) => [r, idx.options[r]])),
  };
  keep(indexPath, { buf: Buffer.from(JSON.stringify(cutIdx)), type: "application/json", etag: null });
  const cut = { ...s, views: { ...s.views, ruwat: Object.fromEntries(chosen.filter((r) => s.views.ruwat[r]).map((r) => [r, s.views.ruwat[r]])) } };
  keep("/site.json", { buf: Buffer.from(JSON.stringify(cut)), type: "application/json", etag: null });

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
    packSchema: schema,
    packSchemaFrom: schemaFrom,
    packIndex: indexPath,
    entry: entryPath,
    wasm: wasm[0],
    font: { file: fontPath, sha256: files[fontPath].sha256, expected: want },
    changed: {
      "/index.html": `one line added before the module script: ${tag} (the deployed file's sha256: ${sha256(index.buf)})`,
      [indexPath]: "bundles and options cut to the mirrored ruwāt; the deployed file is /spike/pack-index.full.json",
      "/site.json": "views.ruwat cut to the mirrored ruwāt; the deployed file is /spike/site.full.json",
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
    else if (a === "--pack-schema") { o.packSchema = +v(); if (!Number.isInteger(o.packSchema)) fail("--pack-schema needs a number"); }
    else if (a === "-h" || a === "--help") { console.log("usage: node scripts/mirror.mjs [--ruwat hafs,warsh|all] [--site URL] [--out DIR] [--jobs N] [--pack-schema N]"); process.exit(0); }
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
      `in ${m.seconds.toFixed(1)} s → ${o.out}`);
    console.log(`mirror: packs ${m.packIndex} (schema ${m.packSchema}, from ${m.packSchemaFrom}), every file's bytes and sha256 as the index says; ` +
      `wasm ${m.wasm}; font sha256 ${m.font.sha256.slice(0, 12)}… ${m.font.expected ? "matches the JS" : "not checked"}`);
  } catch (e) {
    console.error(`mirror: FAILED: ${e instanceof MirrorError ? e.message : e.stack}`);
    console.error("mirror: www/ was left as it was.");
    process.exit(1);
  }
}
