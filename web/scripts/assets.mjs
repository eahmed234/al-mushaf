// Publish into web/public/ (gitignored) what the site reads, from the repo's build/ and sources/. At the root, once:
//   hb-madina.otf                          the font
//   hb-madina.otf.LICENSE.txt              its licence: the font's own name-table notice and the OFL 1.1 text the font
//                                          project ships (src/fontlicence.ts; fails if the font does not name the OFL)
//   indopak.otf, indopak.otf.LICENSE.txt   the IndoPak script's font (digitalkhatt-js d562f16); its licence is the one its
//                                          own name table holds in full
//   data/v{schema}/                        the readings of the twenty in every page layout (docs/packs.md; src/readings.ts has the
//                                          files' form, scripts/shelve.ts writes and proves them), each file named by its
//                                          content; the site and the apps read the same files:
//     index.json                           every file, and `build`: the commit and day of this publish
//     text/NN, stop/NN                     the words of a part of the muṣḥaf, and the stops on them
//     pages/{layout}/PPP                   a layout's pages
//     options/{layout}/{rawi}              the options catalogues (src/publish.ts)
//     more/shawahid                        the verses that give the rulings (render/shawahid_data.py; src/shawahid.ts)
//     more/search                          every āyah's words in plain spelling, for Go to's search (src/search.ts), from
//                                          KFGQPC's Ḥafṣ data (`aya_text_emlaey`); none when that file is not on disk
//   data/v{schema}-ways/                   the readings beside the twenty (scripts/beside.ts: Ḥafṣ by al-Ṭayyibah), by the same
//                                          code and of the same form, with `readings` in its index.json and no search. The
//                                          site reads it only for a reader who turns it on; no app build carries it
//   _headers                               Cloudflare Pages: the content-named files cached for good (scripts/data_tree.ts,
//                                          scripts/site_files.ts)
//   manifest.webmanifest, apple-touch-icon.png, favicon.ico, icons/   from web/icons/ (tracked), for adding the site to a home screen
//                                          (the worker, sw.js, is the web build's: vite.config.ts, src/sw.ts)
//   landing/                               the landing page's pictures and the Open Graph picture, drawn from the readings
//                                          published here (scripts/landing.ts, run last)
//   404.html                               what Pages serves, with status 404, for a path the site does not have
//                                          (without it Pages answers 200 with the app)
// and for each page layout (scripts/site_files.ts `LAYOUTS`), the Madinah print's (madinah15, read from build/) at the root and the
// IndoPak prints' of 13, 16 and 15 lines (indopak13, indopak16, indopak15, read from build/{id}/) under /{id}/:
//   site.json                              the sūrahs (name and first page, from the Ḥafṣ pages' surah_header lines); each
//                                          sūrah's Latin name (`en`) and the juzʾ each page begins in (`juz`, page 1 first),
//                                          from KFGQPC's Ḥafṣ data (sources/kfgqpc/mirror/hafs/hafsData_v18.json: `jozz`,
//                                          `sora_name_en` per āyah) over the first word of each Ḥafṣ page; both left out when
//                                          that file is not on disk;
//                                          the twenty ruwāt for the picker (`ruwat`: src/ruwat.ts, from
//                                          mushaf_core/ruwat.py and data/readers.yaml), each rāwī's āyah numbering
//                                          (`ayat`), and where each quarter of the ḥizb (`hizb`, src/hizb.ts) and
//                                          each juzʾ (`juzStart`) begins, with KFGQPC's data;
//                                          the quarters of the juzʾ as the 13-line Indo-Pak print has them (`juzQuarters`,
//                                          src/juzquarters.ts, data/layout/juz_quarters_indopak13.json);
//                                          the layouts of the site (`layouts`: id, prefix, first and last page, lines of a
//                                          page) and which one this file is of (`layout`). `juz` starts at page 1, null for
//                                          a page the layout has not; `ayat[rawi].file` is relative to the layout's prefix
//   ayat/{count}.json                      the page each āyah starts on, one file per numbering in use (src/nav.ts
//                                          ayahStarts); Ḥafṣ's on madinah15 must equal KFGQPC's pages. `hafs`: his number of
//                                          each āyah, for the sūrahs a numbering divides otherwise (nav.ts hafsAyat)
//   CREDIT.txt                             for a layout drafted from another's data (the 16 lines: QUL's, CC BY 4.0), whose it is
//                                          and that it was changed (scripts/site_files.ts `layoutCredit`)
// Book text is never published but for the two poems of the shawāhid file (docs/decisions.md, "The two poems"): every cite is
// reduced to book and page, and this script fails if an Arabic letter is left in any published cite. Of the catalogues' free text only labels are published (src/publish.ts `assertPublic`).
// Fails too if the font or a page of the build is missing, if a page the reader puts together from the published files is not the
// page that was built, or if the published folder is not what its index says. web/public/ is made anew each time; the parts and
// pages of data/ whose code and bundles have not changed are taken from the run that passed them (scripts/shelve_cache.ts).
import { spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { assertNoBookText, assertPublic, slimCatalogue } from "../src/publish.ts";
import { PACK_SCHEMA } from "../src/pack.ts";
import { dataPath, waysPath } from "../src/readings.ts";
import { BESIDE, readingProblems } from "./beside.ts";
import { dataHeaders, dataTreeProblems, filesOf, put } from "./data_tree.ts";
import { publishCache, shelve } from "./shelve_all.ts";
import { assetHeaders, baseOf, buildStamp, juzProblems, layoutCredit, LAYOUTS, notFoundPage, siteLayout, unlistedHeaders } from "./site_files.ts";
import { fontLicence, fontNames } from "../src/fontlicence.ts";
import { SW_HEADERS } from "../src/sw.ts";
import { shawahidProblems } from "../src/shawahid.ts";
import { searchText } from "../src/search.ts";
import { buildQuarters, juzStarts, parseUnsigned } from "../src/hizb.ts";
import { buildJuzQuarters, wordsBefore } from "../src/juzquarters.ts";
import { ayahIndexProblems, ayahStarts, hafsAyat, latinMarks } from "../src/nav.ts";
import { buildRuwat, parseCountNames } from "../src/ruwat.ts";

const repo = fileURLToPath(new URL("../../", import.meta.url));
const pub = fileURLToPath(new URL("../public/", import.meta.url));
const font = join(repo, "sources/digitalkhatt/digitalkhatt-js/hb-madina.otf");
const fontLicenceText = join(repo, "sources/digitalkhatt/digitalkhatt-js-be4e771/fonts-madina/LICENSE");
const FONT_SOURCE = "https://github.com/DigitalKhatt/digitalkhatt-js, commit 78372d7, apps/site-angular/src/assets/fonts/hb/madina.otf (tools/sources.tsv)";
const fontIndopak = join(repo, "sources/digitalkhatt/digitalkhatt-js-d562f16/indopak.otf");
const FONT_INDOPAK_SOURCE = "https://github.com/DigitalKhatt/digitalkhatt-js, commit d562f16, apps/site-angular/src/assets/fonts/hb/indopak.otf (tools/sources.tsv)";
const kfgqpcHafs = join(repo, "sources/kfgqpc/mirror/hafs/hafsData_v18.json");
const verses = join(repo, "build/shawahid/shawahid.json");
const fail = (msg) => { console.error(`assets: ${msg}`); process.exit(1); };
for (const f of [font, fontLicenceText, fontIndopak])
  if (!existsSync(f)) fail(`missing ${f}\n  fetch it with: python3 tools/fetch_sources.py (from the repo root)`);

/** A layout's folders in the build (engine/src/main.rs: the default's is build/, another's build/{id}/). */
const folders = (id) => {
  const top = join(repo, "build", baseOf(id).slice(1));
  return { packs: join(top, "pack", id), options: join(top, "pack/options"), stops: join(top, "stop", id), madds: join(top, "madd_data", id) };
};
for (const id of LAYOUTS) for (const d of Object.values(folders(id)))
  if (!existsSync(d)) fail(`missing ${d}\n  build it with: ./mushaf build (from the repo root)`);
if (!existsSync(verses)) fail(`missing ${verses}\n  build it with: .venv/bin/python -m render.shawahid_data build (from the repo root)`);

// each layout as both site.json files list it: its pages from the index that was built, its lines from its data file
let layouts;
try {
  layouts = LAYOUTS.map((id) => siteLayout(id, JSON.parse(readFileSync(join(folders(id).packs, "index.json"), "utf8")).bundles,
    JSON.parse(readFileSync(join(repo, `data/layout/${id}.json`), "utf8"))));
} catch (e) { fail(e.message); }

const t0 = Date.now();
rmSync(pub, { recursive: true, force: true });   // (all of it is made here)
mkdirSync(pub, { recursive: true });
cpSync(font, join(pub, "hb-madina.otf"));
cpSync(fontIndopak, join(pub, "indopak.otf"));
try {
  writeFileSync(join(pub, "hb-madina.otf.LICENSE.txt"),
    fontLicence(fontNames(readFileSync(font)), readFileSync(fontLicenceText, "utf8"), FONT_SOURCE));
  writeFileSync(join(pub, "indopak.otf.LICENSE.txt"),
    fontLicence(fontNames(readFileSync(fontIndopak)), null, FONT_INDOPAK_SOURCE, "indopak.otf"));
} catch (e) { fail(`the font's licence: ${e.message}`); }
for (const id of LAYOUTS) {
  let credit;
  try { credit = layoutCredit(JSON.parse(readFileSync(join(repo, `data/layout/${id}.json`), "utf8"))); } catch (e) { fail(e.message); }
  if (!credit) continue;
  mkdirSync(join(pub, baseOf(id)), { recursive: true });
  writeFileSync(join(pub, baseOf(id), "CREDIT.txt"), credit);
}
// the install files (web/icons/, tracked: scripts/icons.ts draws them, so no build needs the font for them): the manifest
// the apple-touch-icon and favicon.ico at the root, the manifest's icons under icons/
const iconDir = fileURLToPath(new URL("../icons/", import.meta.url));
mkdirSync(join(pub, "icons"), { recursive: true });
for (const f of readdirSync(iconDir)) cpSync(join(iconDir, f), join(pub, ["manifest.webmanifest", "apple-touch-icon.png", "favicon.ico"].includes(f) ? f : `icons/${f}`));

const data = join(pub, dataPath());
// the verses that give the rulings, once for all the layouts
const verseText = readFileSync(verses, "utf8");
const versesWrong = shawahidProblems(JSON.parse(verseText));
if (versesWrong.length) fail(`${verses}:\n  ${versesWrong.slice(0, 20).join("\n  ")}`);
const more = { shawahid: put(data, "more/shawahid", verseText) };

// KFGQPC's Ḥafṣ data: per āyah its juzʾ (`jozz`) and its sūrah's Latin name, for the running head (docs/render.md §7)
const kf = existsSync(kfgqpcHafs) ? JSON.parse(readFileSync(kfgqpcHafs, "utf8")) : null;
const juzOfAyah = new Map(kf?.map((a) => [`${a.sora}:${a.aya_no}`, a.jozz]) ?? []);
// the text to search, once for all layouts and ruwāt
if (kf) {
  try { more.search = put(data, "more/search", JSON.stringify(searchText(kf))); } catch (e) { fail(`${kfgqpcHafs}: ${e.message}`); }
}
// where the quarters of the ḥizb begin (src/hizb.ts), and KFGQPC's first āyah of each juzʾ
const signs = JSON.parse(readFileSync(join(repo, "data/layout/signs.json"), "utf8"));
const unsigned = parseUnsigned(readFileSync(join(repo, "data/layout/hizb_quarters.yaml"), "utf8"));
const quartersData = JSON.parse(readFileSync(join(repo, "data/layout/juz_quarters_indopak13.json"), "utf8"));
const juzFirst = [];
for (const a of kf ?? []) juzFirst[a.jozz - 1] ??= [a.sora, a.aya_no];
// ‘ ’ in KFGQPC's names become the app's ʿ ʾ (nav.ts latinMarks); the publish fails on any other quote mark left
const enOfSurah = new Map(kf?.map((a) => [a.sora, latinMarks(a.sora_name_en)]) ?? []);
for (const [n, en] of enOfSurah) if (/['`‘’ʻʼ]/.test(en)) throw new Error(`site.json: sūrah ${n}'s Latin name "${en}" has a quote mark not mapped to ʿ or ʾ`);
// the twenty ruwāt (src/ruwat.ts: order, pairs and Arabic names from the repo's data; fails unless each is there once)
let ruwat;
try { ruwat = buildRuwat(readFileSync(join(repo, "mushaf_core/ruwat.py"), "utf8"), readFileSync(join(repo, "data/readers.yaml"), "utf8")); }
catch (e) { fail(e.message); }
const countNames = parseCountNames(readFileSync(join(repo, "mushaf_core/counts.py"), "utf8"));
// the twelve ruwāt with no KFGQPC print keep the Kūfī numbering with no ruling yet (data/layout/numbering.yaml `ruling: none`)
const numberingText = readFileSync(join(repo, "data/layout/numbering.yaml"), "utf8");
const noRuling = new Set([...numberingText.matchAll(/^  (\w+):\n    count: \w+\n    ruling: none/gm)].map((m) => m[1]));

const sizes = [0, 0];   // (the catalogues' letters as built and as published)
/** Writes under `into` the catalogue of each of `readings` of a layout; gives their entries in the index. */
function publishOptions(id, into, readings) {
  const { options } = folders(id), out = {};
  for (const rawi of [...readings].sort()) {
    const f = `${rawi}.json`;
    if (!existsSync(join(options, f))) fail(`missing ${join(options, f)}\n  build it with: ./mushaf build (from the repo root)`);
    const text = readFileSync(join(options, f), "utf8"), built = JSON.parse(text), where = `${id}: options ${f}`;
    if (built.schema !== PACK_SCHEMA || built.rawi !== rawi) fail(`${where}: ${built.rawi}'s, schema ${built.schema}; publishing ${PACK_SCHEMA}`);
    const c = slimCatalogue(built);
    assertNoBookText(c, where);
    assertPublic(c, where);
    const slim = JSON.stringify(c);
    out[rawi] = put(into, `options/${id}/${rawi}`, slim);
    sizes[0] += text.length;
    sizes[1] += slim.length;
  }
  return out;
}

/** The rest of a layout under its prefix, from what its pages say (`lines` by rāwī, `heads` of Ḥafṣ's): the āyah indexes and
 *  site.json. Gives the line about it. */
function publishLayout({ id, base, first, last }, { lines, heads }, index) {
  const out = join(pub, base), of = (what) => `${id}: ${what}`;
  const surahs = heads.flatMap(({ page, surahs }) => surahs.map(({ n, name }) => ({ n, name, ...(kf ? { en: enOfSurah.get(n) ?? null } : {}), page })));
  // the juzʾ each page begins in, page 1 first (its first word's āyah: the page's ref starts with it): null for a page the
  // layout has not
  const juz = [];
  for (let p = 1; p < first; p++) juz[p - 1] = null;
  if (kf) for (const { page, ref } of heads) juz[page - 1] = juzOfAyah.get(ref.split("-")[0].split(":").slice(0, 2).join(":")) ?? null;
  surahs.sort((a, b) => a.n - b.n);
  // the sūrah of each page's first word, page 1 first, as the juzʾ is indexed (src/nav.ts surahOfPage)
  const pageSurah = [];
  for (let p = 1; p < first; p++) pageSurah[p - 1] = null;
  for (const { page, ref } of heads) pageSurah[page - 1] = +ref.split(":")[0];
  // the juzʾ: every page of the layout has one, they run 1 to 30 without a step back or a gap; else none is published
  if (kf) {
    const bad = juzProblems(juz, first, last);
    if (bad.length) fail(of(`the juzʾ per page from ${kfgqpcHafs} do not run 1 to 30 over the Ḥafṣ pages: ${bad.slice(0, 5).join("; ")}`));
  }

  // the page each āyah starts on, per numbering (src/nav.ts); one file per distinct index, named by its count
  const ayat = {}, ayatFiles = new Map(), ayatSizes = {};
  mkdirSync(join(out, "ayat"), { recursive: true });
  let hafsIx = null;
  for (const { id: r } of ruwat) {
    const count = index.ruwat[r].ayah_count;
    let ix;
    try { ix = ayahStarts(lines[r]); } catch (e) { fail(of(`the āyah index of ${r}: ${e.message}`)); }
    const problems = ayahIndexProblems(ix, last, first);
    if (problems.length) fail(of(`the āyah index of ${r}: ${problems.slice(0, 10).join("; ")}`));
    if (r === "hafs") hafsIx = ix;
    const text = JSON.stringify({ schema: 1, count, surahs: ix, hafs: hafsAyat(lines[r]) });
    let name = ayatFiles.get(text);
    if (!name) {
      name = [...ayatFiles.values()].includes(count) ? `${count}-${r}` : count;
      ayatFiles.set(text, name);
      writeFileSync(join(out, `ayat/${name}.json`), text);
      ayatSizes[name] = text.length;
    }
    ayat[r] = { file: `ayat/${name}.json`, count, name: countNames[count] ?? count, ...(noRuling.has(r) ? { ruling: false } : {}) };
  }
  // the quarters of the ḥizb and the first page of each juzʾ, by the print's signs; on the Madinah print, Ḥafṣ's index against
  // KFGQPC's own page of every āyah
  let hizb = null;
  if (kf && hafsIx) {
    if (id === LAYOUTS[0]) {
      const off = kf.filter((a) => hafsIx[a.sora - 1]?.[a.aya_no - 1] !== a.page);
      if (off.length) fail(of(`Ḥafṣ's āyah index differs from KFGQPC's page at ${off.length} āyāt, e.g. ${off.slice(0, 5).map((a) => `${a.sora}:${a.aya_no} (KFGQPC p${a.page}, here p${hafsIx[a.sora - 1]?.[a.aya_no - 1]})`).join(", ")}`));
    }
    try { hizb = buildQuarters(signs, unsigned, (s, a) => hafsIx[s - 1]?.[a - 1] ?? null, juzFirst); } catch (e) { fail(of(e.message)); }
  }

  // the quarters of the juzʾ as the Indo-Pak print has them, on this layout's pages
  let juzQuarters;
  try { juzQuarters = buildJuzQuarters(quartersData, wordsBefore(lines.hafs), (s, a) => hafsIx[s - 1]?.[a - 1] ?? null, heads); } catch (e) { fail(of(e.message)); }

  writeFileSync(join(out, "site.json"), JSON.stringify({
    schema: 3,
    surahs,
    pageSurah,
    ...(kf ? { juz } : {}),
    ruwat,
    ayat,
    ...(hizb ? { juzStart: juzStarts(hizb), hizb } : {}),
    juzQuarters,
    layouts,
    layout: id,
  }));
  return `${id} (pages ${first}-${last}): ${surahs.length} sūrahs + āyah index${ayatFiles.size > 1 ? "es" : ""} ${Object.entries(ayatSizes).map(([n, b]) => `${n} (${(b / 1024).toFixed(1)} KB)`).join(", ")}`;
}

const twenty = ruwat.map((r) => r.id), besideIds = BESIDE.map((b) => b.id);
for (const id of LAYOUTS) {
  const built = readdirSync(folders(id).packs, { withFileTypes: true }).filter((x) => x.isDirectory()).map((x) => x.name);
  const wrong = readingProblems(built, twenty);
  if (wrong.length) fail(`${folders(id).packs}: ${wrong.join("; ")}`);
}
// which build this is, so that a bug report can name the data the reader saw (src/version.ts shows it)
const stamp = buildStamp(repo);
const dirs = Object.fromEntries(LAYOUTS.map((id) => [id, folders(id)]));
// a part or a file of pages whose code and bundles are those of a run that passed is not made again (scripts/shelve_cache.ts)
const cache = publishCache();
/** A tree under `into`: its files and its index.json, and every file of it read again. `rest`: what its index says beside. */
async function publishTree(into, readings, more, rest = {}) {
  let made;
  try {
    made = await shelve(into, dirs, readings, Object.fromEntries(LAYOUTS.map((id) => [id, publishOptions(id, into, readings)])), more, cache);
  } catch (e) { fail(e.message); }
  for (const l of layouts) {
    const at = made.index.layouts[l.id].pages;
    if (at[0].pages[0] !== l.first || at.at(-1).pages[1] !== l.last) fail(`${l.id}: pages ${at[0].pages[0]}-${at.at(-1).pages[1]} are published, the layout has ${l.first}-${l.last}`);
  }
  writeFileSync(join(into, "index.json"), JSON.stringify({ ...made.index, ...rest, build: stamp }));
  // the published folder is what its index says: every file read again
  const wrong = dataTreeProblems(into);
  if (wrong.length) fail(`the published files are not their index:\n  ${wrong.slice(0, 20).join("\n  ")}`);
  return made;
}
const { index, pages, own } = await publishTree(data, twenty, more);
// the readings beside the twenty, apart (scripts/beside.ts); the verses with them, so that the tree is whole by itself
const ways = join(pub, waysPath());
const beside = await publishTree(ways, besideIds, { shawahid: put(ways, "more/shawahid", verseText) }, { readings: BESIDE });
cache?.prune();   // (both trees are whole: what neither asked for is of an older build)
const notes = layouts.map((l) => publishLayout(l, pages[l.id], index));
writeFileSync(join(pub, "_headers"), dataHeaders() + unlistedHeaders() + assetHeaders() + SW_HEADERS);
// a path the site does not have answers 404, not 200 with the app (site_files.ts notFoundPage)
writeFileSync(join(pub, "404.html"), notFoundPage());
console.log(`assets: two fonts and their licences + the shawāhid (${(verseText.length / 1024).toFixed(0)} KB) + ${ruwat.length} ruwāt → web/public/ in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
const listed = filesOf(index).map(([, f]) => f.bytes), besideListed = filesOf(beside.index).map(([, f]) => f.bytes);
console.log(`assets: ${dataPath()}: ${listed.length} files, ${(listed.reduce((a, b) => a + b, 0) / 1e6).toFixed(1)} MB, the options cut from ${(sizes[0] / 1e6).toFixed(2)} to ${(sizes[1] / 1e6).toFixed(2)} MB; every page of every rāwī as built`);
console.log(`assets: ${waysPath()}: ${besideIds.join(", ")}: ${besideListed.length} files, ${(besideListed.reduce((a, b) => a + b, 0) / 1e6).toFixed(1)} MB; every page as built`);
if (cache) console.log(`assets: ${cache.tally.put} parts and files of pages made, ${cache.tally.taken} as a run that passed left them (build/cache/web/assets/; WEB_NO_CACHE=1: all made)`);
console.log(`assets: written with a page and not with its part: ${Object.entries(own).map(([k, n]) => `${k} ${n}`).join(", ")}`);
for (const n of notes) console.log(`assets: ${n}`);
// the landing page's pictures, drawn from what was just published (the site build reads them: vite.config.ts)
if (spawnSync(process.execPath, [fileURLToPath(new URL("./landing.ts", import.meta.url))], { stdio: "inherit" }).status !== 0)
  fail("the landing page's pictures were not drawn (scripts/landing.ts)");
