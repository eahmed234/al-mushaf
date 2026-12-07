// Publish into web/public/ (gitignored) what the site reads, from the repo's build/ and sources/:
//   hb-madina.otf                          the font
//   hb-madina.otf.LICENSE.txt              its licence: the font's own name-table notice and the OFL 1.1 text the font
//                                          project ships (src/fontlicence.ts; fails if the font does not name the OFL)
//   pack/v{schema}/index.json              the pack contract (docs/packs.md, scripts/pack_contract.ts): the index of
//   pack/v{schema}/madinah15/{rawi}/{bundle}.{sha16}.json   the reading packs (render/pack.py; 8 pages a file),
//   pack/v{schema}/options/{rawi}.{sha16}.json              and the options catalogues (src/publish.ts), each named
//                                          by its content; the site and the apps read the same files
//   _headers                               Cloudflare Pages: the content-named files cached for good
//   page/madinah15/{rawi}_p{NNN}.json      default page views (render/page.py), only for pages that have no pack
//   site.json                              the views per rāwī and the sūrahs (name and first page, from the Ḥafṣ views'
//                                          surah_header lines); each sūrah's Latin name (`en`) and the juzʾ each page
//                                          begins in (`juz`, page 1 first), from KFGQPC's Ḥafṣ data (sources/kfgqpc/
//                                          mirror/hafs/hafsData_v18.json: `jozz`, `sora_name_en` per āyah) over the
//                                          first word of each Ḥafṣ view; both left out when that file is not on disk
// Book text is never published: every cite is reduced to book and page, and this script fails if an Arabic letter is
// left in any published cite. Of the catalogues' free text only labels are published (src/publish.ts `assertPublic`).
// Fails too if the font, the packs or the views are missing, if the packs' schema is not the resolver's
// (src/pack.ts PACK_SCHEMA), or if the published pack tree is not what its index says.
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { assertNoBookText, assertPublic, slimCatalogue } from "../src/publish.ts";
import { PACK_SCHEMA } from "../src/pack.ts";
import { cacheHeaders, packTree, packTreeProblems, publishBundle } from "./pack_contract.ts";
import { fontLicence, fontNames } from "../src/fontlicence.ts";

const repo = fileURLToPath(new URL("../../", import.meta.url));
const pub = fileURLToPath(new URL("../public/", import.meta.url));
const font = join(repo, "sources/digitalkhatt/digitalkhatt-js/hb-madina.otf");
const fontLicenceText = join(repo, "sources/digitalkhatt/digitalkhatt-js-be4e771/fonts-madina/LICENSE");
const FONT_SOURCE = "https://github.com/DigitalKhatt/digitalkhatt-js, commit 78372d7, apps/site-angular/src/assets/fonts/hb/madina.otf (tools/sources.tsv)";
const views = join(repo, "build/page/madinah15");
const kfgqpcHafs = join(repo, "sources/kfgqpc/mirror/hafs/hafsData_v18.json");
const packs = join(repo, "build/pack/madinah15");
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
for (const d of ["page", "pack", "options", "_headers"]) rmSync(join(pub, d), { recursive: true, force: true });

// packs: every bundle, published (scripts/pack_contract.ts publishBundle), and the catalogues
const idx = JSON.parse(readFileSync(join(packs, "index.json"), "utf8"));
const LAYOUT = "madinah15";
const bundleText = {};
const bundles = {};
for (const [name, b] of Object.entries(idx.bundles).sort()) {
  const [rawi] = name.split("/");
  const text = publishBundle(JSON.parse(readFileSync(join(packs, `${name}.json`), "utf8")), `pack ${name}`);
  const schema = JSON.parse(text).schema;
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
writeFileSync(join(vdir, "index.json"), JSON.stringify(tree.index));
const problems = packTreeProblems(vdir);
if (problems.length) fail(`the published packs are not their index:\n  ${problems.slice(0, 20).join("\n  ")}`);
writeFileSync(join(pub, "_headers"), cacheHeaders(PACK_SCHEMA, LAYOUT));
const nb = Object.keys(tree.index.bundles).length;

// default views for pages without a pack; the sūrahs from Ḥafṣ's
const viewPages = {};
const surahs = [];
let nv = 0;
// KFGQPC's Ḥafṣ data: per āyah its juzʾ (`jozz`) and its sūrah's Latin name, for the running head (docs/render.md §7)
const kf = existsSync(kfgqpcHafs) ? JSON.parse(readFileSync(kfgqpcHafs, "utf8")) : null;
const juzOfAyah = new Map(kf?.map((a) => [`${a.sora}:${a.aya_no}`, a.jozz]) ?? []);
const enOfSurah = new Map(kf?.map((a) => [a.sora, a.sora_name_en]) ?? []);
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
writeFileSync(join(pub, "site.json"), JSON.stringify({
  schema: 2,
  views: { file: "page/madinah15/{rawi}_p{page3}.json", ruwat: viewPages },
  surahs,
  ...(kf ? { juz } : {}),
}));
console.log(`assets: font and its licence + pack/v${PACK_SCHEMA}: ${nb} bundles (${Object.keys(bundles).length} ruwāt) + ${Object.keys(bundles).length} catalogues ` +
  `(${(raw / 1e6).toFixed(2)} MB → ${(slim / 1e6).toFixed(2)} MB) + ${nv} page views without a pack + ${surahs.length} sūrahs → web/public/ ` +
  `in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
