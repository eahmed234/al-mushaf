// Publish into web/public/ (gitignored) what the site reads, from the repo's build/ and sources/. The site has three page
// layouts (scripts/site_files.ts `LAYOUTS`): the Madinah print's (madinah15, read from build/) at the root, and the
// 13-line and 16-line IndoPak prints' (indopak13, indopak16, read from build/{id}/) with the same files under /{id}/: pack/,
// stop/, madd/, page/, ayat/ and site.json. All are published by the same code (`publishLayout`). At the root, once:
//   hb-madina.otf                          the font
//   hb-madina.otf.LICENSE.txt              its licence: the font's own name-table notice and the OFL 1.1 text the font
//                                          project ships (src/fontlicence.ts; fails if the font does not name the OFL)
//   indopak.otf, indopak.otf.LICENSE.txt   the IndoPak script's font (digitalkhatt-js d562f16); its licence is the one its
//                                          own name table holds in full
// and for a layout, under its prefix (below, the first one's paths):
//   pack/v{schema}/index.json              the pack contract (docs/packs.md, scripts/pack_contract.ts): the index of
//   pack/v{schema}/madinah15/{rawi}/{bundle}.{sha16}.json   the reading packs (engine/src/pack.rs; 8 pages a file),
//   pack/v{schema}/options/{rawi}.{sha16}.json              and the options catalogues (src/publish.ts), each named
//                                          by its content; the site and the apps read the same files
//   stop/v{schema}/index.json              the stop data (docs/packs.md "Stop data", scripts/stop_contract.ts), only
//   stop/v{schema}/madinah15/{rawi}/{bundle}.{sha16}.json   where engine/src/stops.rs built it: how each word is drawn
//                                          when the reader stops on it; each page's stops must have been made against
//                                          the pack page published here (`base`), else the publish fails
//   madd/v{schema}/index.json              the madd data (docs/packs.md "Madd data", scripts/madd_contract.ts), only
//   madd/v{schema}/madinah15/{rawi}/{bundle}.{sha16}.json   where engine/src/madd_data.rs built it:
//                                          where each madd rule puts its sign; made against the pack page published here
//                                          (`base`), with a page for every page of the pack bundle, else the publish fails
//   shawahid/v{schema}/shawahid.{sha16}.json   the verses that give the rulings (render/shawahid_data.py; src/shawahid.ts),
//                                          named in site.json (`shawahid`)
//   search/v{schema}/search.{sha16}.json   every āyah's words in plain spelling, for Go to's search (src/search.ts), from
//                                          KFGQPC's Ḥafṣ data (`aya_text_emlaey`), named in site.json (`search`)
//   _headers                               Cloudflare Pages: the content-named files cached for good (scripts/site_files.ts)
//   manifest.webmanifest, apple-touch-icon.png, icons/   from web/icons/ (tracked), for adding the site to a home screen
//                                          (the worker, sw.js, is the web build's: vite.config.ts, src/sw.ts)
//   landing/                               the landing page's pictures and the Open Graph picture, drawn from the packs
//                                          published here (scripts/landing.ts, run last)
//   404.html                               what Pages serves, with status 404, for a path the site does not have
//                                          (without it Pages answers 200 with the app); pack/v{schema}/index.json also
//                                          carries `build`: the commit and day of this publish
//   page/madinah15/{rawi}_p{NNN}.json      default page views (engine/src/page.rs), only for pages that have no pack
//   site.json                              the views per rāwī and the sūrahs (name and first page, from the Ḥafṣ views'
//                                          surah_header lines); each sūrah's Latin name (`en`) and the juzʾ each page
//                                          begins in (`juz`, page 1 first), from KFGQPC's Ḥafṣ data (sources/kfgqpc/
//                                          mirror/hafs/hafsData_v18.json: `jozz`, `sora_name_en` per āyah) over the
//                                          first word of each Ḥafṣ view; both left out when that file is not on disk;
//                                          the twenty ruwāt for the picker (`ruwat`: src/ruwat.ts, from
//                                          mushaf_core/ruwat.py and data/readers.yaml), each rāwī's āyah numbering
//                                          (`ayat`), and where each quarter of the ḥizb (`hizb`, src/hizb.ts) and
//                                          each juzʾ (`juzStart`) begins, with KFGQPC's data;
//                                          the layouts of the site (`layouts`: id, prefix, first and last page, lines of a
//                                          page) and which one this file is of (`layout`). `juz` starts at page 1, null for
//                                          a page the layout has not; `views.file` and `ayat[rawi].file` are relative to the
//                                          layout's prefix, `shawahid` to the root
//   ayat/{count}.json                      the page each āyah starts on, one file per numbering in use (src/nav.ts
//                                          ayahStarts, over the packs' default views); Ḥafṣ's on madinah15 must equal KFGQPC's
//                                          pages
//   CREDIT.txt                             for a layout drafted from another's data (the 16 lines: QUL's, CC BY 4.0), whose it is
//                                          and that it was changed (scripts/site_files.ts `layoutCredit`)
// Book text is never published but for the two poems of the shawāhid file (docs/decisions.md, "The two poems"): every cite is
// reduced to book and page, and this script fails if an Arabic letter is left in any published cite. Of the catalogues' free text only labels are published (src/publish.ts `assertPublic`).
// Fails too if the font, the packs or the views are missing, if the packs' schema is not the resolver's
// (src/pack.ts PACK_SCHEMA), or if a published tree is not what its index says.
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { assertNoBookText, assertPublic, slimCatalogue } from "../src/publish.ts";
import { PACK_SCHEMA } from "../src/pack.ts";
import { cacheHeaders, packTree } from "./pack_contract.ts";
import { onWorkers, workerCount } from "./pool.ts";
import { slimLines, treeDir, TREES } from "./publish_rawi.ts";
import { assetHeaders, baseOf, buildStamp, juzProblems, layoutCredit, LAYOUTS, notFoundPage, siteLayout, unlistedHeaders } from "./site_files.ts";
import { stopHeaders, stopTree } from "./stop_contract.ts";
import { maddHeaders, maddTree } from "./madd_contract.ts";
import { fontLicence, fontNames } from "../src/fontlicence.ts";
import { SW_HEADERS } from "../src/sw.ts";
import { SHAWAHID_SCHEMA, shawahidProblems } from "../src/shawahid.ts";
import { SEARCH_SCHEMA, searchText } from "../src/search.ts";
import { buildQuarters, juzStarts, parseUnsigned } from "../src/hizb.ts";
import { ayahIndexProblems, ayahStarts, latinMarks } from "../src/nav.ts";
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
  return { packs: join(top, "pack", id), options: join(top, "pack/options"), stops: join(top, "stop", id),
    madds: join(top, "madd_data", id), views: join(top, "page", id) };
};
for (const id of LAYOUTS) {
  const d = folders(id);
  if (!existsSync(d.views) || !readdirSync(d.views).some((f) => f.endsWith(".json")))
    fail(`no page views in ${d.views}\n  build them with: ./mushaf build (from the repo root)`);
  if (!existsSync(join(d.packs, "index.json")) || !existsSync(d.options))
    fail(`no reading packs in ${d.packs}\n  build them with: ./mushaf build (from the repo root)`);
}
if (!existsSync(verses)) fail(`missing ${verses}\n  build it with: .venv/bin/python -m render.shawahid_data build (from the repo root)`);

// each layout as both site.json files list it: its pages from the index that was built, its lines from its data file
let layouts;
try {
  layouts = LAYOUTS.map((id) => siteLayout(id, JSON.parse(readFileSync(join(folders(id).packs, "index.json"), "utf8")).bundles,
    JSON.parse(readFileSync(join(repo, `data/layout/${id}.json`), "utf8"))));
} catch (e) { fail(e.message); }

const t0 = Date.now();
mkdirSync(pub, { recursive: true });
cpSync(font, join(pub, "hb-madina.otf"));
cpSync(fontIndopak, join(pub, "indopak.otf"));
try {
  writeFileSync(join(pub, "hb-madina.otf.LICENSE.txt"),
    fontLicence(fontNames(readFileSync(font)), readFileSync(fontLicenceText, "utf8"), FONT_SOURCE));
  writeFileSync(join(pub, "indopak.otf.LICENSE.txt"),
    fontLicence(fontNames(readFileSync(fontIndopak)), null, FONT_INDOPAK_SOURCE, "indopak.otf"));
} catch (e) { fail(`the font's licence: ${e.message}`); }
for (const d of ["page", "pack", "options", "_headers", "ayat", "stop", "madd", "shawahid", "search", "landing", "icons", "manifest.webmanifest", "apple-touch-icon.png",
  ...LAYOUTS.map((id) => baseOf(id).slice(1)).filter(Boolean)]) rmSync(join(pub, d), { recursive: true, force: true });
for (const id of LAYOUTS) {
  let credit;
  try { credit = layoutCredit(JSON.parse(readFileSync(join(repo, `data/layout/${id}.json`), "utf8"))); } catch (e) { fail(e.message); }
  if (!credit) continue;
  mkdirSync(join(pub, baseOf(id)), { recursive: true });
  writeFileSync(join(pub, baseOf(id), "CREDIT.txt"), credit);
}
// the install files (web/icons/, tracked: scripts/icons.ts draws them, so no build needs the font for them): the manifest
// and the apple-touch-icon at the root, the manifest's icons under icons/
const iconDir = fileURLToPath(new URL("../icons/", import.meta.url));
mkdirSync(join(pub, "icons"), { recursive: true });
for (const f of readdirSync(iconDir)) cpSync(join(iconDir, f), join(pub, f === "manifest.webmanifest" || f === "apple-touch-icon.png" ? f : `icons/${f}`));

// the verses that give the rulings, one file named by its content, once for all the layouts
const verseText = readFileSync(verses, "utf8");
const versesWrong = shawahidProblems(JSON.parse(verseText));
if (versesWrong.length) fail(`${verses}:\n  ${versesWrong.slice(0, 20).join("\n  ")}`);
const shawahid = `shawahid/v${SHAWAHID_SCHEMA}/shawahid.${createHash("sha256").update(verseText).digest("hex").slice(0, 16)}.json`;
mkdirSync(dirname(join(pub, shawahid)), { recursive: true });
writeFileSync(join(pub, shawahid), verseText);

// KFGQPC's Ḥafṣ data: per āyah its juzʾ (`jozz`) and its sūrah's Latin name, for the running head (docs/render.md §7)
const kf = existsSync(kfgqpcHafs) ? JSON.parse(readFileSync(kfgqpcHafs, "utf8")) : null;
const juzOfAyah = new Map(kf?.map((a) => [`${a.sora}:${a.aya_no}`, a.jozz]) ?? []);
// the text to search, once for all layouts and ruwāt
let search = null;
if (kf) {
  let text;
  try { text = JSON.stringify(searchText(kf)); } catch (e) { fail(`${kfgqpcHafs}: ${e.message}`); }
  search = `search/v${SEARCH_SCHEMA}/search.${createHash("sha256").update(text).digest("hex").slice(0, 16)}.json`;
  mkdirSync(dirname(join(pub, search)), { recursive: true });
  writeFileSync(join(pub, search), text);
}
// where the quarters of the ḥizb begin (src/hizb.ts), and KFGQPC's first āyah of each juzʾ
const signs = JSON.parse(readFileSync(join(repo, "data/layout/signs.json"), "utf8"));
const unsigned = parseUnsigned(readFileSync(join(repo, "data/layout/hizb_quarters.yaml"), "utf8"));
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

// each rāwī's bundles of each layout, held against each other and written (scripts/publish_rawi.ts), on worker threads
const onRuwat = (jobs) => onWorkers(new URL("./publish_rawi.ts", import.meta.url), jobs, Math.max(1, workerCount()));
const jobsOf = ({ id, base }) => {
  const { packs, stops, madds } = folders(id);
  const built = (dir) => (existsSync(join(dir, "index.json")) ? Object.keys(JSON.parse(readFileSync(join(dir, "index.json"), "utf8")).bundles).sort() : []);
  const names = { packs: built(packs), stops: built(stops), madds: built(madds) };
  const under = (rawi, list) => list.filter((n) => n.startsWith(`${rawi}/`));
  return [...new Set(Object.values(names).flat().map((n) => n.split("/")[0]))].map((rawi) =>
    ({ layout: id, out: join(pub, base), rawi, packs: under(rawi, names.packs), stops: under(rawi, names.stops), madds: under(rawi, names.madds), dirs: { packs, stops, madds } }));
};

/** The rest of a layout under its prefix, from what the threads wrote of it (`all`): the indexes, the catalogues, the page views
 *  without a pack, the āyah indexes and site.json. Gives its `_headers` lines, the line about it and its trees. */
function publishLayout({ id, base, first, last }, all) {
  const { options, views } = folders(id), out = join(pub, base);
  const of = (what) => `${id}: ${what}`;
  const wrong = all.flatMap((r) => r.problems);
  if (wrong.length) fail(of(`the build does not hold together (build it again: ./mushaf build):\n  ${wrong.slice(0, 20).join("\n  ")}`));
  /** The index entries of a tree's files, in the order of their names. */
  const entries = (tree) => Object.fromEntries(all.flatMap((r) => Object.entries(r.entries[tree])).sort(([a], [b]) => (a < b ? -1 : 1)));
  const bundles = Object.fromEntries(all.map((r) => [r.rawi, r.ranges]));
  /** Per rāwī: [page, the default view's text lines cut to what the āyah index reads], and the counts the views name. */
  const ayahPages = Object.fromEntries(all.map((r) => [r.rawi, r.lines])), ayahCount = Object.fromEntries(all.map((r) => [r.rawi, new Set(r.counts)]));
  let raw = 0, slim = 0;
  const optionText = {};
  for (const f of readdirSync(options).filter((f) => f.endsWith(".json")).sort()) {
    const text = readFileSync(join(options, f), "utf8");
    const c = slimCatalogue(JSON.parse(text));
    assertNoBookText(c, of(`options ${f}`));
    assertPublic(c, of(`options ${f}`));
    optionText[f.replace(/\.json$/, "")] = JSON.stringify(c);
    raw += text.length;
    slim += optionText[f.replace(/\.json$/, "")].length;
  }
  const tree = packTree(PACK_SCHEMA, id, {}, optionText), packed = treeDir(out, "pack");
  mkdirSync(join(packed, "options"), { recursive: true });
  for (const [file, text] of tree.files) writeFileSync(join(packed, file), text);
  tree.index.bundles = entries("pack");
  // which build this is, so that a bug report can name the data the reader saw (src/version.ts shows it)
  tree.index.build = buildStamp(repo);
  writeFileSync(join(packed, "index.json"), JSON.stringify(tree.index));
  const trees = ["pack"];
  /** The index of the stop or madd data, where it was built, and what the note of the run says of it. */
  function indexBeside(what, treeOf) {
    const bundles = entries(what), files = Object.values(bundles);
    if (!files.length) return "";
    writeFileSync(join(treeDir(out, what), "index.json"), JSON.stringify({ ...treeOf(id, PACK_SCHEMA, {}).index, bundles }));
    trees.push(what);
    const ruwat = new Set(Object.keys(bundles).map((k) => k.split("/")[0]));
    return ` + ${what}/v${TREES[what].schema}: ${files.length} bundles (${ruwat.size} ruwāt, ${(files.reduce((a, x) => a + x.bytes, 0) / 1e6).toFixed(2)} MB)`;
  }
  const stopNote = indexBeside("stop", stopTree), maddNote = indexBeside("madd", maddTree);
  const headers = cacheHeaders(PACK_SCHEMA, id, base) + (stopNote ? stopHeaders(id, base) : "") + (maddNote ? maddHeaders(id, base) : "");
  const nb = Object.keys(tree.index.bundles).length;

  // default views for pages without a pack; the sūrahs from Ḥafṣ's
  const viewPages = {};
  const surahs = [];
  let nv = 0;
  // the juzʾ each page begins in, page 1 first: null for a page the layout has not
  const juz = [];
  for (let p = 1; p < first; p++) juz[p - 1] = null;
  mkdirSync(join(out, `page/${id}`), { recursive: true });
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
    cpSync(join(views, f), join(out, `page/${id}`, f));
    const v = JSON.parse(readFileSync(join(views, f), "utf8"));
    (ayahPages[rawi] ??= []).push([page, { lines: slimLines(v) }]);
    (ayahCount[rawi] ??= new Set()).add(v.ayah_count);
    (viewPages[rawi] ??= []).push(page);
    nv++;
  }
  surahs.sort((a, b) => a.n - b.n);
  // the juzʾ: every page of the layout has one, they run 1 to 30 without a step back or a gap; else none is published
  if (kf) {
    const bad = juzProblems(juz, first, last);
    if (bad.length) fail(of(`the juzʾ per page from ${kfgqpcHafs} do not run 1 to 30 over the Ḥafṣ views: ${bad.slice(0, 5).join("; ")}`));
  }
  const missing = Object.keys(bundles).filter((r) => !ruwat.some((x) => x.id === r));
  if (missing.length) fail(of(`ruwāt with packs but not in mushaf_core/ruwat.py: ${missing.join(", ")}`));

  // the page each āyah starts on, per numbering (src/nav.ts); one file per distinct index, named by its count
  const ayat = {}, ayatFiles = new Map(), ayatSizes = {};
  mkdirSync(join(out, "ayat"), { recursive: true });
  let hafsIx = null;
  for (const r of ruwat.map((x) => x.id).filter((r) => ayahPages[r])) {
    const counts = [...ayahCount[r]];
    if (counts.length !== 1) fail(of(`${r}'s page views name ${counts.length} āyah counts (${counts.join(", ")})`));
    let ix;
    try { ix = ayahStarts(ayahPages[r].sort((a, b) => a[0] - b[0])); } catch (e) { fail(of(`the āyah index of ${r}: ${e.message}`)); }
    const problems = ayahIndexProblems(ix, last, first);
    if (problems.length) fail(of(`the āyah index of ${r}: ${problems.slice(0, 10).join("; ")}`));
    if (r === "hafs") hafsIx = ix;
    const text = JSON.stringify({ schema: 1, count: counts[0], surahs: ix });
    let name = ayatFiles.get(text);
    if (!name) {
      name = [...ayatFiles.values()].includes(counts[0]) ? `${counts[0]}-${r}` : counts[0];
      ayatFiles.set(text, name);
      writeFileSync(join(out, `ayat/${name}.json`), text);
      ayatSizes[name] = text.length;
    }
    ayat[r] = { file: `ayat/${name}.json`, count: counts[0], name: countNames[counts[0]] ?? counts[0], ...(noRuling.has(r) ? { ruling: false } : {}) };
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

  writeFileSync(join(out, "site.json"), JSON.stringify({
    schema: 2,
    views: { file: `page/${id}/{rawi}_p{page3}.json`, ruwat: viewPages },
    surahs,
    ...(kf ? { juz } : {}),
    ruwat,
    ayat,
    ...(hizb ? { juzStart: juzStarts(hizb), hizb } : {}),
    shawahid,
    ...(search ? { search } : {}),
    layouts,
    layout: id,
  }));
  return { headers, trees, note: `${id} (pages ${first}-${last}): pack/v${PACK_SCHEMA}: ${nb} bundles (${Object.keys(bundles).length} ruwāt) + ${Object.keys(bundles).length} catalogues ` +
    `(${(raw / 1e6).toFixed(2)} MB → ${(slim / 1e6).toFixed(2)} MB)${stopNote}${maddNote} + ${nv} page views without a pack + ${surahs.length} sūrahs + āyah index${ayatFiles.size > 1 ? "es" : ""} ` +
    `${Object.entries(ayatSizes).map(([n, b]) => `${n} (${(b / 1024).toFixed(1)} KB)`).join(", ")}` };
}

const jobs = layouts.flatMap(jobsOf), written = await onRuwat(jobs);
const done = layouts.map((l) => publishLayout(l, written.filter((_, i) => jobs[i].layout === l.id)));
// the published trees are what their indexes say: every file read again
const wrong = await onRuwat(jobs.map(({ layout, out, rawi }) => ({ check: done[layouts.findIndex((l) => l.id === layout)].trees, out, rawi })));
for (const l of layouts) {
  const bad = [...new Set(wrong.flatMap((w, i) => (jobs[i].layout === l.id ? w : [])))];
  if (bad.length) fail(`${l.id}: the published files are not their indexes:\n  ${bad.slice(0, 20).join("\n  ")}`);
}
writeFileSync(join(pub, "_headers"), done.map((d) => d.headers).join("") + unlistedHeaders() + assetHeaders() + SW_HEADERS);
// a path the site does not have answers 404, not 200 with the app (site_files.ts notFoundPage)
writeFileSync(join(pub, "404.html"), notFoundPage());
console.log(`assets: two fonts and their licences + the shawāhid (${(verseText.length / 1024).toFixed(0)} KB) + ${ruwat.length} ruwāt → web/public/ in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
for (const d of done) console.log(`assets: ${d.note}`);
// the landing page's pictures, drawn from what was just published (the site build reads them: vite.config.ts)
if (spawnSync(process.execPath, [fileURLToPath(new URL("./landing.ts", import.meta.url))], { stdio: "inherit" }).status !== 0)
  fail("the landing page's pictures were not drawn (scripts/landing.ts)");
