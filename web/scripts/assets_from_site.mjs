// Fill web/public/ for `vite build --mode app` from a built site instead of build/ and sources/ (which are not in git):
// for a clean machine. The site is a folder (the artifact `site` of a CI run, as .github/workflows/ios.yml uses it) or,
// without --dir, the deployed one.
//   node scripts/assets_from_site.mjs [--dir FOLDER | --site https://al-mushaf.pages.dev] [--to web/public] [--jobs 16]
// Fetches the two fonts and their licences, the shawāhid file and the text to search, and for each page layout the root's site.json
// lists (the default at the root, another under its folder) its site.json, the āyah indexes it names, and of pack/v{schema}/,
// madd/v{schema}/ and stop/v{schema}/ (the signs' and the stops' data) the index.json and every file it lists, each checked
// against the index's sha256 and byte count; any mismatch, missing file or wrong schema fails the script (exit 1).
// It is the same data `npm run assets` publishes, so the app build made from it carries that site's packs.
// The local flow is unchanged: `npm run build:app` still runs assets.mjs first. `npm run build:app:site` is this one.
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const dir = opt("--dir", null);
const site = dir ? resolve(dir) : opt("--site", "https://al-mushaf.pages.dev").replace(/\/$/, "");
const jobs = +opt("--jobs", 16);
const pub = resolve(opt("--to", fileURLToPath(new URL("../public/", import.meta.url))));
const PACK_SCHEMA = 5; // src/pack.ts PACK_SCHEMA; checked against the index below
// the data beside the packs, each with an index of its own: the signs' (src/madd_data.ts MADD_SCHEMA) and the stops' (src/stops.ts
// STOP_SCHEMA); the same
const BESIDE = { madd: 1, stop: 1 };
const fail = (m) => { console.error(`assets_from_site: ${m}`); process.exit(1); };
const sha = (b) => createHash("sha256").update(b).digest("hex");

async function get(path, tries = 4) {
  if (dir) try { return readFileSync(join(site, path)); } catch (e) { fail(`${site}/${path}: ${e.code ?? e.message}`); }
  let last;
  for (let i = 0; i < tries; i++) {
    try {
      const r = await fetch(`${site}/${path}`, { cache: "no-store" });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return Buffer.from(await r.arrayBuffer());
    } catch (e) { last = e; await new Promise((ok) => setTimeout(ok, 500 * (i + 1))); }
  }
  fail(`${site}/${path}: ${last.message}`);
}
const put = (rel, bytes) => { const f = join(pub, rel); mkdirSync(dirname(f), { recursive: true }); writeFileSync(f, bytes); };

const t0 = Date.now();
const small = {};
for (const f of ["hb-madina.otf", "hb-madina.otf.LICENSE.txt", "indopak.otf", "indopak.otf.LICENSE.txt", "site.json"]) small[f] = await get(f);
const root = JSON.parse(small["site.json"].toString("utf8"));
/** The folders of the page layouts, the default's ("") first; "/x" is "x/" in a path here. */
const bases = (root.layouts ?? []).map((l) => l.base);
if (bases[0] !== "" || bases.some((b) => !/^(\/[a-z0-9_-]+)?$/.test(b)) || new Set(bases).size !== bases.length) fail(`site.json lists odd page layouts: ${JSON.stringify(root.layouts ?? null)}`);
const at = (base, path) => (base ? `${base.slice(1)}/${path}` : path);
for (const b of bases) if (b) small[at(b, "site.json")] = await get(at(b, "site.json"));
// the āyah indexes of Go to (one per numbering), as each site.json names them; a page of HTML in their place fails here
let ayat = 0;
for (const b of bases) {
  let named;
  try { named = [...new Set(Object.values(JSON.parse(small[at(b, "site.json")].toString("utf8")).ayat ?? {}).map((a) => a.file))]; } catch { fail(`${at(b, "site.json")} is not JSON`); }
  if (!named.length) fail(`${at(b, "site.json")} names no āyah index`);
  for (const n of named) {
    if (!/^ayat\/[\w-]+\.json$/.test(n)) fail(`${at(b, "site.json")} names an odd āyah index: ${n}`);
    const f = at(b, n);
    small[f] = await get(f);
    try { JSON.parse(small[f].toString("utf8")); } catch { fail(`${f} is not JSON`); }
    ayat++;
  }
}
// the verses that give the rulings and the text to search, each named by its content (a site from before one has none: the app
// then shows the pages, or has no search)
for (const [what, file] of [["shawahid", root.shawahid], ["search", root.search]]) {
  if (!file) continue;
  const want = new RegExp(`^${what}/v\\d+/${what}\\.([0-9a-f]{16})\\.json$`).exec(file)?.[1];
  if (!want) fail(`site.json names an odd ${what} file: ${file}`);
  small[file] = await get(file);
  if (sha(small[file]).slice(0, 16) !== want) fail(`${file} is not what its name says`);
}

const PACK = `pack/v${PACK_SCHEMA}`;
const indexes = {}, entries = [];
for (const b of bases) {
  const pack = at(b, PACK);
  indexes[`${pack}/index.json`] = await get(`${pack}/index.json`);
  const index = JSON.parse(indexes[`${pack}/index.json`].toString("utf8"));
  if (index.schema !== PACK_SCHEMA) fail(`${pack}: the site's index is schema ${index.schema}; this build reads ${PACK_SCHEMA}`);
  for (const [d, schema] of Object.entries(BESIDE)) {
    const path = at(b, `${d}/v${schema}`), bytes = await get(`${path}/index.json`), own = JSON.parse(bytes.toString("utf8"));
    if (own.schema !== schema || own.pack !== PACK_SCHEMA) fail(`${path}: the site's ${d} index is schema ${own.schema} for packs ${own.pack}; this build reads ${schema} for ${PACK_SCHEMA}`);
    if (Object.keys(own.bundles).length !== Object.keys(index.bundles).length) fail(`${path}: the ${d} index has ${Object.keys(own.bundles).length} bundles, the packs' ${Object.keys(index.bundles).length}`);
    indexes[`${path}/index.json`] = bytes;
    entries.push(...Object.values(own.bundles).map((e) => ({ ...e, at: `${path}/${e.file}` })));
  }
  if (Object.keys(index.options).length !== 20 || Object.keys(index.bundles).length < 1000)
    fail(`${pack}: the index looks wrong: ${Object.keys(index.bundles).length} bundles, ${Object.keys(index.options).length} catalogues`);
  entries.push(...[...Object.values(index.bundles), ...Object.values(index.options)].map((e) => ({ ...e, at: `${pack}/${e.file}` })));
}
for (const b of bases) for (const d of ["pack", ...Object.keys(BESIDE), ...(b ? [] : ["shawahid", "search"])]) rmSync(join(pub, at(b, d)), { recursive: true, force: true }); // only once the site has answered
for (const [f, b] of Object.entries(small)) put(f, b);

let next = 0, bytes = 0;
const bad = [];
await Promise.all(Array.from({ length: jobs }, async () => {
  while (next < entries.length) {
    const e = entries[next++];
    const b = await get(e.at);
    if (b.length !== e.bytes || sha(b) !== e.sha256) { bad.push(`${e.at}: ${b.length} bytes sha256 ${sha(b)}, index says ${e.bytes} and ${e.sha256}`); continue; }
    bytes += b.length;
    put(e.at, b);
  }
}));
if (bad.length) fail(`${bad.length} files differ from their index:\n  ${bad.slice(0, 10).join("\n  ")}`);
for (const [f, b] of Object.entries(indexes)) put(f, b);
console.log(`assets_from_site: ${site}: ${bases.length} page layouts: fonts, licences, site.json, ${ayat} āyah indexes, the packs', signs' and stops' indexes and ${entries.length} files (${(bytes / 1e6).toFixed(1)} MB), all matching them, in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
