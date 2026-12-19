// Publish into web/public/ (gitignored) what the site reads, from the repo's build/ and sources/:
//   hb-madina.otf                          the font
//   hb-madina.otf.LICENSE.txt              its licence: the font's own name-table notice and the OFL 1.1 text the font
//                                          project ships (src/fontlicence.ts; fails if the font does not name the OFL)
//   pack/v{schema}/index.json              the pack contract (docs/packs.md, scripts/pack_contract.ts): the index of
//   pack/v{schema}/madinah15/{rawi}/{bundle}.{sha16}.json   the reading packs (render/pack.py; 8 pages a file),
//   pack/v{schema}/options/{rawi}.{sha16}.json              and the options catalogues (src/publish.ts), each named
//                                          by its content; the site and the apps read the same files
//   stop/v{schema}/index.json              the stop data (docs/packs.md "Stop data", scripts/stop_contract.ts), only
//   stop/v{schema}/madinah15/{rawi}/{bundle}.{sha16}.json   where render/stops.py built it: how each word is drawn
//                                          when the reader stops on it; each page's stops must have been made against
//                                          the pack page published here (`base`), else the publish fails
//   madd/v{schema}/index.json              the madd data (docs/packs.md "Madd data", scripts/madd_contract.ts), only
//   madd/v{schema}/madinah15/{rawi}/{bundle}.{sha16}.json   where render/madd_data.py built it (the ruwāt of its MADD_RUWAT):
//                                          where each madd rule puts its sign; made against the pack page published here
//                                          (`base`), with a page for every page of the pack bundle, else the publish fails
//   _headers                               Cloudflare Pages: the content-named files cached for good (scripts/site_files.ts)
//   404.html                               what Pages serves, with status 404, for a path the site does not have
//                                          (without it Pages answers 200 with the app); pack/v{schema}/index.json also
//                                          carries `build`: the commit and day of this publish
//   page/madinah15/{rawi}_p{NNN}.json      default page views (render/page.py), only for pages that have no pack
//   site.json                              the views per rāwī and the sūrahs (name and first page, from the Ḥafṣ views'
//                                          surah_header lines); each sūrah's Latin name (`en`) and the juzʾ each page
//                                          begins in (`juz`, page 1 first), from KFGQPC's Ḥafṣ data (sources/kfgqpc/
//                                          mirror/hafs/hafsData_v18.json: `jozz`, `sora_name_en` per āyah) over the
//                                          first word of each Ḥafṣ view; both left out when that file is not on disk;
//                                          the twenty ruwāt for the picker (`ruwat`: src/ruwat.ts, from
//                                          mushaf_core/ruwat.py and data/readers.yaml), each rāwī's āyah numbering
//                                          (`ayat`) and the first page of each juzʾ (`juzStart`, with KFGQPC's data)
//   ayat/{count}.json                      the page each āyah starts on, one file per numbering in use (src/nav.ts
//                                          ayahStarts, over the packs' default views); Ḥafṣ's must equal KFGQPC's pages
// Book text is never published: every cite is reduced to book and page, and this script fails if an Arabic letter is
// left in any published cite. Of the catalogues' free text only labels are published (src/publish.ts `assertPublic`).
// Fails too if the font, the packs or the views are missing, if the packs' schema is not the resolver's
// (src/pack.ts PACK_SCHEMA), or if the published pack tree is not what its index says.
import { createHash } from "node:crypto";
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { assertNoBookText, assertPublic, slimCatalogue } from "../src/publish.ts";
import { PACK_SCHEMA } from "../src/pack.ts";
import { cacheHeaders, packTree, packTreeProblems, publishBundle } from "./pack_contract.ts";
import { assetHeaders, buildStamp, notFoundPage } from "./site_files.ts";
import { baseProblems, publishStops, stopHeaders, stopTree, stopTreeProblems } from "./stop_contract.ts";
import { STOP_SCHEMA } from "../src/stops.ts";
import { maddBaseProblems, maddHeaders, maddTree, maddTreeProblems } from "./madd_contract.ts";
import { MADD_SCHEMA } from "../src/madd_data.ts";
import { fontLicence, fontNames } from "../src/fontlicence.ts";
import { defaultView } from "../src/pack.ts";
import { ayahIndexProblems, ayahStarts, latinMarks } from "../src/nav.ts";
import { buildRuwat, parseCountNames } from "../src/ruwat.ts";

const repo = fileURLToPath(new URL("../../", import.meta.url));
const pub = fileURLToPath(new URL("../public/", import.meta.url));
const font = join(repo, "sources/digitalkhatt/digitalkhatt-js/hb-madina.otf");
const fontLicenceText = join(repo, "sources/digitalkhatt/digitalkhatt-js-be4e771/fonts-madina/LICENSE");
const FONT_SOURCE = "https://github.com/DigitalKhatt/digitalkhatt-js, commit 78372d7, apps/site-angular/src/assets/fonts/hb/madina.otf (tools/sources.tsv)";
const views = join(repo, "build/page/madinah15");
const kfgqpcHafs = join(repo, "sources/kfgqpc/mirror/hafs/hafsData_v18.json");
const packs = join(repo, "build/pack/madinah15");
const stops = join(repo, "build/stop/madinah15");
const madds = join(repo, "build/madd_data/madinah15");
const options = join(repo, "build/pack/options");
const PY = ".venv/bin/python";
const fail = (msg) => { console.error(`assets: ${msg}`); process.exit(1); };
if (!existsSync(font)) fail(`missing ${font}\n  fetch it with: python3 tools/fetch_sources.py (from the repo root)`);
if (!existsSync(fontLicenceText)) fail(`missing ${fontLicenceText}\n  fetch it with: python3 tools/fetch_sources.py (from the repo root)`);
if (!existsSync(views) || !readdirSync(views).some((f) => f.endsWith(".json")))
  fail(`no page views in ${views}\n  export them with: ${PY} -m render.page --pages 1-604 --shape-dump`);
if (!existsSync(join(packs, "index.json")) || !existsSync(options))
  fail(`no reading packs in ${packs}\n  build them with: ${PY} -m render.pack build --jobs 8`);

const t0 = Date.now();
mkdirSync(pub, { recursive: true });
cpSync(font, join(pub, "hb-madina.otf"));
try {
  writeFileSync(join(pub, "hb-madina.otf.LICENSE.txt"),
    fontLicence(fontNames(readFileSync(font)), readFileSync(fontLicenceText, "utf8"), FONT_SOURCE));
} catch (e) { fail(`the font's licence: ${e.message}`); }
for (const d of ["page", "pack", "options", "_headers", "ayat", "stop", "madd"]) rmSync(join(pub, d), { recursive: true, force: true });

// packs: every bundle, published (scripts/pack_contract.ts publishBundle), and the catalogues
const idx = JSON.parse(readFileSync(join(packs, "index.json"), "utf8"));
const LAYOUT = "madinah15";
const bundleText = {};
const bundles = {};
/** Per rāwī: [page, the default view's text lines cut to what the āyah index reads], and the counts the views name. */
const ayahPages = {}, ayahCount = {};
const slimLines = (v) => v.lines.filter((l) => l.type === "text").map((l) => ({ type: "text", items: l.items.map((it) => ({ t: it.t, slot: it.slot, n: it.n })) }));
/** A bundle published, and what the āyah index reads of it: kept in build/cache/publish/ under the sha256 of the built
 *  bundle and of the code that publishes it, so only a changed bundle is read, checked and published again. */
const sha = (...parts) => parts.reduce((h, p) => h.update(p).update("\0"), createHash("sha256")).digest("hex");
const publishCode = sha(process.version, ...["scripts/assets.mjs", "scripts/pack_contract.ts", "src/publish.ts", "src/pack.ts"]
  .map((f) => readFileSync(join(repo, "web", f))));
const kept = join(repo, "build/cache/publish");
mkdirSync(kept, { recursive: true });
function publishedOnce(name) {
  const bytes = readFileSync(join(packs, `${name}.json`));
  const file = join(kept, `${name.replace("/", "_")}.json`), key = sha(publishCode, bytes);
  if (existsSync(file)) {
    try {
      const { key: was, ...got } = JSON.parse(readFileSync(file, "utf8"));
      if (was === key) return got;
    } catch { /* a file cut short: published again */ }
  }
  const built = JSON.parse(bytes.toString("utf8"));
  const pages = [], counts = new Set();
  for (const [p, pk] of Object.entries(built.pages)) {
    const v = defaultView(pk);
    pages.push([+p, slimLines(v)]);
    counts.add(v.ayah_count);
  }
  const text = publishBundle(built, `pack ${name}`);
  const got = { text, schema: JSON.parse(text).schema, pages, counts: [...counts] };
  writeFileSync(file, JSON.stringify({ key, ...got }));
  return got;
}
for (const [name, b] of Object.entries(idx.bundles).sort()) {
  const [rawi] = name.split("/");
  const { text, schema, pages, counts } = publishedOnce(name);
  for (const [p, lines] of pages) (ayahPages[rawi] ??= []).push([p, { lines }]);
  for (const n of counts) (ayahCount[rawi] ??= new Set()).add(n);
  if (schema !== PACK_SCHEMA) fail(`pack ${name} is schema ${schema}; the resolver (src/pack.ts PACK_SCHEMA) reads ${PACK_SCHEMA}`);
  bundleText[name] = text;
  (bundles[rawi] ??= []).push([b.pages[0], b.pages[b.pages.length - 1]]);
}
let raw = 0, slim = 0;
const optionText = {};
for (const f of readdirSync(options).filter((f) => f.endsWith(".json")).sort()) {
  const text = readFileSync(join(options, f), "utf8");
  const c = slimCatalogue(JSON.parse(text));
  assertNoBookText(c, `options ${f}`);
  assertPublic(c, `options ${f}`);
  optionText[f.replace(/\.json$/, "")] = JSON.stringify(c);
  raw += text.length;
  slim += optionText[f.replace(/\.json$/, "")].length;
}
const tree = packTree(PACK_SCHEMA, LAYOUT, bundleText, optionText);
const vdir = join(pub, `pack/v${PACK_SCHEMA}`);
for (const [file, text] of tree.files) {
  mkdirSync(dirname(join(vdir, file)), { recursive: true });
  writeFileSync(join(vdir, file), text);
}
// which build this is, so that a bug report can name the data the reader saw (src/version.ts shows it)
tree.index.build = buildStamp(repo);
writeFileSync(join(vdir, "index.json"), JSON.stringify(tree.index));
const problems = packTreeProblems(vdir);
if (problems.length) fail(`the published packs are not their index:\n  ${problems.slice(0, 20).join("\n  ")}`);
// the stop data, where it was built: each bundle beside the pack bundle it was made against
let stopNote = "";
if (existsSync(join(stops, "index.json"))) {
  const sidx = JSON.parse(readFileSync(join(stops, "index.json"), "utf8"));
  const stopText = {}, bad = [];
  let sraw = 0;
  for (const name of Object.keys(sidx.bundles).sort()) {
    const built = JSON.parse(readFileSync(join(stops, `${name}.json`), "utf8"));
    bad.push(...baseProblems(built, bundleText[name] ? JSON.parse(bundleText[name]) : null, `stop ${name}`));
    stopText[name] = publishStops(built, `stop ${name}`);
    sraw += stopText[name].length;
  }
  if (bad.length) fail(`the stop data was made against other pack pages (build it again: ${PY} -m render.stops build):\n  ${bad.slice(0, 20).join("\n  ")}`);
  const st = stopTree(LAYOUT, PACK_SCHEMA, stopText);
  const sdir = join(pub, `stop/v${STOP_SCHEMA}`);
  for (const [file, text] of st.files) {
    mkdirSync(dirname(join(sdir, file)), { recursive: true });
    writeFileSync(join(sdir, file), text);
  }
  writeFileSync(join(sdir, "index.json"), JSON.stringify(st.index));
  const sp = stopTreeProblems(sdir);
  if (sp.length) fail(`the published stop data is not its index:\n  ${sp.slice(0, 20).join("\n  ")}`);
  const ruw = new Set(Object.keys(st.index.bundles).map((k) => k.split("/")[0]));
  stopNote = ` + stop/v${STOP_SCHEMA}: ${st.files.size} bundles (${ruw.size} ruwāt, ${(sraw / 1e6).toFixed(2)} MB)`;
}
// the madd data, where it was built: each bundle beside the pack bundle it was made against
let maddNote = "";
if (existsSync(join(madds, "index.json"))) {
  const midx = JSON.parse(readFileSync(join(madds, "index.json"), "utf8"));
  const maddText = {}, bad = [];
  let mraw = 0;
  for (const name of Object.keys(midx.bundles).sort()) {
    const text = readFileSync(join(madds, `${name}.json`), "utf8").trim();
    bad.push(...maddBaseProblems(JSON.parse(text), bundleText[name] ? JSON.parse(bundleText[name]) : null, `madd ${name}`));
    maddText[name] = text;
    mraw += text.length;
  }
  // a rāwī's pack bundles are all there is to cover: none of them may be left without madd data
  for (const r of new Set(Object.keys(maddText).map((k) => k.split("/")[0])))
    for (const k of Object.keys(bundleText)) if (k.startsWith(`${r}/`) && !maddText[k]) bad.push(`madd ${k}: no madd data for this pack bundle`);
  if (bad.length) fail(`the madd data was made against other pack pages (build it again: ${PY} -m render.madd_data build):\n  ${bad.slice(0, 20).join("\n  ")}`);
  const mt = maddTree(LAYOUT, PACK_SCHEMA, maddText);
  const mdir = join(pub, `madd/v${MADD_SCHEMA}`);
  for (const [file, text] of mt.files) {
    mkdirSync(dirname(join(mdir, file)), { recursive: true });
    writeFileSync(join(mdir, file), text);
  }
  writeFileSync(join(mdir, "index.json"), JSON.stringify(mt.index));
  const mp = maddTreeProblems(mdir);
  if (mp.length) fail(`the published madd data is not its index:\n  ${mp.slice(0, 20).join("\n  ")}`);
  const mruw = new Set(Object.keys(mt.index.bundles).map((k) => k.split("/")[0]));
  maddNote = ` + madd/v${MADD_SCHEMA}: ${mt.files.size} bundles (${mruw.size} ruwāt, ${(mraw / 1e6).toFixed(2)} MB)`;
}
writeFileSync(join(pub, "_headers"), cacheHeaders(PACK_SCHEMA, LAYOUT) + (stopNote ? stopHeaders(LAYOUT) : "") + (maddNote ? maddHeaders(LAYOUT) : "") + assetHeaders());
// a path the site does not have answers 404, not 200 with the app (site_files.ts notFoundPage)
writeFileSync(join(pub, "404.html"), notFoundPage());
const nb = Object.keys(tree.index.bundles).length;

// default views for pages without a pack; the sūrahs from Ḥafṣ's
const viewPages = {};
const surahs = [];
let nv = 0;
// KFGQPC's Ḥafṣ data: per āyah its juzʾ (`jozz`) and its sūrah's Latin name, for the running head (docs/render.md §7)
const kf = existsSync(kfgqpcHafs) ? JSON.parse(readFileSync(kfgqpcHafs, "utf8")) : null;
const juzOfAyah = new Map(kf?.map((a) => [`${a.sora}:${a.aya_no}`, a.jozz]) ?? []);
// ‘ ’ in KFGQPC's names become the app's ʿ ʾ (nav.ts latinMarks); the publish fails on any other quote mark left
const enOfSurah = new Map(kf?.map((a) => [a.sora, latinMarks(a.sora_name_en)]) ?? []);
for (const [n, en] of enOfSurah) if (/['`‘’ʻʼ]/.test(en)) throw new Error(`site.json: sūrah ${n}'s Latin name "${en}" has a quote mark not mapped to ʿ or ʾ`);
const juz = [];
mkdirSync(join(pub, "page/madinah15"), { recursive: true });
for (const f of readdirSync(views).sort()) {
  const m = /^(.+)_p(\d{3})\.json$/.exec(f);
  if (!m) continue;
  const [, rawi, p3] = m, page = +p3;
  if (rawi === "hafs") {
    const v = JSON.parse(readFileSync(join(views, f), "utf8"));
    for (const l of v.lines) if (l.type === "surah_header") surahs.push({ n: l.surah, name: l.name ?? null, ...(kf ? { en: enOfSurah.get(l.surah) ?? null } : {}), page });
    // the juzʾ the page begins in: its first word's āyah (the view's ref starts with it)
    if (kf) juz[page - 1] = juzOfAyah.get(v.ref.split("-")[0].split(":").slice(0, 2).join(":")) ?? null;
  }
  const covered = (bundles[rawi] ?? []).some(([a, b]) => page >= a && page <= b);
  if (covered) continue;
  cpSync(join(views, f), join(pub, "page/madinah15", f));
  const v = JSON.parse(readFileSync(join(views, f), "utf8"));
  (ayahPages[rawi] ??= []).push([page, { lines: slimLines(v) }]);
  (ayahCount[rawi] ??= new Set()).add(v.ayah_count);
  (viewPages[rawi] ??= []).push(page);
  nv++;
}
surahs.sort((a, b) => a.n - b.n);
// the juzʾ: every page has one, they run 1 to 30 without a step back or a gap; else none is published
if (kf) {
  let bad = juz[juz.length - 1] !== 30;
  for (let i = 0; i < juz.length; i++) {   // a loop, not .some: a page with no view is a hole .some would skip
    const j = juz[i];
    if (!Number.isInteger(j) || (i ? j < juz[i - 1] || j > juz[i - 1] + 1 : j !== 1)) bad = true;
  }
  if (bad) fail(`the juzʾ per page from ${kfgqpcHafs} do not run 1 to 30 over the Ḥafṣ views: ${JSON.stringify(juz)}`);
}

// the twenty ruwāt (src/ruwat.ts: order, pairs and Arabic names from the repo's data; fails unless each is there once)
let ruwat;
try { ruwat = buildRuwat(readFileSync(join(repo, "mushaf_core/ruwat.py"), "utf8"), readFileSync(join(repo, "data/readers.yaml"), "utf8")); }
catch (e) { fail(e.message); }
const missing = Object.keys(bundles).filter((r) => !ruwat.some((x) => x.id === r));
if (missing.length) fail(`ruwāt with packs but not in mushaf_core/ruwat.py: ${missing.join(", ")}`);

// the page each āyah starts on, per numbering (src/nav.ts); one file per distinct index, named by its count
const countNames = parseCountNames(readFileSync(join(repo, "mushaf_core/counts.py"), "utf8"));
// the twelve ruwāt with no KFGQPC print keep the Kūfī numbering with no ruling yet (data/layout/numbering.yaml `ruling: none`)
const numberingText = readFileSync(join(repo, "data/layout/numbering.yaml"), "utf8");
const noRuling = new Set([...numberingText.matchAll(/^  (\w+):\n    count: \w+\n    ruling: none/gm)].map((m) => m[1]));
const ayat = {}, ayatFiles = new Map(), ayatSizes = {};
mkdirSync(join(pub, "ayat"), { recursive: true });
let hafsIx = null;
for (const r of ruwat.map((x) => x.id).filter((r) => ayahPages[r])) {
  const counts = [...ayahCount[r]];
  if (counts.length !== 1) fail(`${r}'s page views name ${counts.length} āyah counts (${counts.join(", ")})`);
  let ix;
  try { ix = ayahStarts(ayahPages[r].sort((a, b) => a[0] - b[0])); } catch (e) { fail(`the āyah index of ${r}: ${e.message}`); }
  const problems = ayahIndexProblems(ix);
  if (problems.length) fail(`the āyah index of ${r}: ${problems.slice(0, 10).join("; ")}`);
  if (r === "hafs") hafsIx = ix;
  const text = JSON.stringify({ schema: 1, count: counts[0], surahs: ix });
  let name = ayatFiles.get(text);
  if (!name) {
    name = [...ayatFiles.values()].includes(counts[0]) ? `${counts[0]}-${r}` : counts[0];
    ayatFiles.set(text, name);
    writeFileSync(join(pub, `ayat/${name}.json`), text);
    ayatSizes[name] = text.length;
  }
  ayat[r] = { file: `ayat/${name}.json`, count: counts[0], name: countNames[counts[0]] ?? counts[0], ...(noRuling.has(r) ? { ruling: false } : {}) };
}
// Ḥafṣ's index against KFGQPC's own page of every āyah, and the first page of each juzʾ (its first āyah's page)
let juzStart = null;
if (kf && hafsIx) {
  const off = kf.filter((a) => hafsIx[a.sora - 1]?.[a.aya_no - 1] !== a.page);
  if (off.length) fail(`Ḥafṣ's āyah index differs from KFGQPC's page at ${off.length} āyāt, e.g. ${off.slice(0, 5).map((a) => `${a.sora}:${a.aya_no} (KFGQPC p${a.page}, here p${hafsIx[a.sora - 1]?.[a.aya_no - 1]})`).join(", ")}`);
  juzStart = [];
  for (const a of kf) if (juzStart[a.jozz - 1] === undefined) juzStart[a.jozz - 1] = hafsIx[a.sora - 1][a.aya_no - 1];
  if (juzStart.length !== 30 || juzStart.some((p, i) => !p || (i && p < juzStart[i - 1]))) fail(`the juzʾ starts do not run over 30 juzʾ: ${JSON.stringify(juzStart)}`);
}

writeFileSync(join(pub, "site.json"), JSON.stringify({
  schema: 2,
  views: { file: "page/madinah15/{rawi}_p{page3}.json", ruwat: viewPages },
  surahs,
  ...(kf ? { juz } : {}),
  ruwat,
  ayat,
  ...(juzStart ? { juzStart } : {}),
}));
console.log(`assets: font and its licence + pack/v${PACK_SCHEMA}: ${nb} bundles (${Object.keys(bundles).length} ruwāt) + ${Object.keys(bundles).length} catalogues ` +
  `(${(raw / 1e6).toFixed(2)} MB → ${(slim / 1e6).toFixed(2)} MB)${stopNote}${maddNote} + ${nv} page views without a pack + ${surahs.length} sūrahs + ${ruwat.length} ruwāt + āyah index${ayatFiles.size > 1 ? "es" : ""} ` +
  `${Object.entries(ayatSizes).map(([n, b]) => `${n} (${(b / 1024).toFixed(1)} KB)`).join(", ")} → web/public/ ` +
  `in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
