// Fill web/public/ for `vite build --mode app` from a built site instead of build/ and sources/ (which are not in git):
// for a clean machine. The site is a folder (the artifact `site` of a CI run, as .github/workflows/ios.yml uses it) or,
// without --dir, the deployed one.
//   node scripts/assets_from_site.mjs [--dir FOLDER | --site https://al-mushaf.pages.dev] [--to web/public] [--jobs 16]
// Fetches the two fonts and their licences, site.json, the āyah indexes and the shawāhid file it names, and of pack/v{schema}/ and madd/v{schema}/ (the
// signs' data) the index.json and every file it lists, each checked against the index's sha256 and byte count; any mismatch, missing file or wrong schema fails the script (exit 1).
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
const MADD_SCHEMA = 1; // src/madd_data.ts MADD_SCHEMA; the same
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
// (the app ships the default page layout alone: the files of another, under its prefix, are not fetched)
// the āyah indexes of Go to (one per numbering), as site.json names them; a page of HTML in their place fails here
const ayat = [...new Set(Object.values(JSON.parse(small["site.json"].toString("utf8")).ayat ?? {}).map((a) => a.file))];
if (!ayat.length) fail("site.json names no āyah index");
for (const f of ayat) {
  if (!/^ayat\/[\w-]+\.json$/.test(f)) fail(`site.json names an odd āyah index: ${f}`);
  small[f] = await get(f);
  try { JSON.parse(small[f].toString("utf8")); } catch { fail(`${f} is not JSON`); }
}
// the verses that give the rulings, named by its content
const verses = JSON.parse(small["site.json"].toString("utf8")).shawahid;
if (verses) {   // (a site from before them has none: the app then shows the pages)
  const want = /^shawahid\/v\d+\/shawahid\.([0-9a-f]{16})\.json$/.exec(verses)?.[1];
  if (!want) fail(`site.json names an odd shawāhid file: ${verses}`);
  small[verses] = await get(verses);
  if (sha(small[verses]).slice(0, 16) !== want) fail(`${verses} is not what its name says`);
}

const indexBytes = await get(`pack/v${PACK_SCHEMA}/index.json`);
const index = JSON.parse(indexBytes.toString("utf8"));
if (index.schema !== PACK_SCHEMA) fail(`the site's index is schema ${index.schema}; this build reads ${PACK_SCHEMA}`);
const maddBytes = await get(`madd/v${MADD_SCHEMA}/index.json`);
const madd = JSON.parse(maddBytes.toString("utf8"));
if (madd.schema !== MADD_SCHEMA || madd.pack !== PACK_SCHEMA) fail(`the site's madd index is schema ${madd.schema} for packs ${madd.pack}; this build reads ${MADD_SCHEMA} for ${PACK_SCHEMA}`);
if (Object.keys(madd.bundles).length !== Object.keys(index.bundles).length) fail(`the madd index has ${Object.keys(madd.bundles).length} bundles, the packs' ${Object.keys(index.bundles).length}`);
for (const d of ["pack", "madd", "shawahid"]) rmSync(join(pub, d), { recursive: true, force: true }); // only once the site has answered
for (const [f, b] of Object.entries(small)) put(f, b);
const PACK = `pack/v${PACK_SCHEMA}`, MADD = `madd/v${MADD_SCHEMA}`;
const entries = [...[...Object.values(index.bundles), ...Object.values(index.options)].map((e) => ({ ...e, at: `${PACK}/${e.file}` })),
  ...Object.values(madd.bundles).map((e) => ({ ...e, at: `${MADD}/${e.file}` }))];
if (Object.keys(index.options).length !== 20 || Object.keys(index.bundles).length < 1000)
  fail(`the index looks wrong: ${Object.keys(index.bundles).length} bundles, ${Object.keys(index.options).length} catalogues`);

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
put(`${PACK}/index.json`, indexBytes);
put(`${MADD}/index.json`, maddBytes);
console.log(`assets_from_site: ${site}: fonts, licences, site.json, ${ayat.length} āyah indexes, two indexes and ${entries.length} files (${(bytes / 1e6).toFixed(1)} MB), all matching them, in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
