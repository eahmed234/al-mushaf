// Publish into web/public/ (gitignored) what the site reads, from the repo's build/ and sources/:
//   hb-madina.otf                          the font
//   hb-madina.otf.LICENSE.txt              its licence: the font's own name-table notice and the OFL 1.1 text the font
//                                          project ships (src/fontlicence.ts; fails if the font does not name the OFL)
//   pack/madinah15/{rawi}/{bundle}.json    the reading packs (render/pack.py; 8 pages a file), constraint cites reduced
//   options/{rawi}.json                    the options catalogues, reduced to what the site uses (src/publish.ts)
//   page/madinah15/{rawi}_p{NNN}.json      default page views (render/page.py), only for pages that have no pack
//   site.json                              what exists: pack bundles per rāwī, views per rāwī, the sūrahs (name and
//                                          first page, from the Ḥafṣ views' surah_header lines)
// Book text is never published: every cite is reduced to book and page, and this script fails if an Arabic letter is
// left in any published cite. Of the catalogues' free text only labels are published (src/publish.ts `assertPublic`).
// Fails too if the font, the packs or the views are missing.
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { assertNoBookText, assertPublic, reduceCite, slimCatalogue } from "../src/publish.ts";
import { fontLicence, fontNames } from "../src/fontlicence.ts";

const repo = fileURLToPath(new URL("../../", import.meta.url));
const pub = fileURLToPath(new URL("../public/", import.meta.url));
const font = join(repo, "sources/digitalkhatt/digitalkhatt-js/hb-madina.otf");
const fontLicenceText = join(repo, "sources/digitalkhatt/digitalkhatt-js-be4e771/fonts-madina/LICENSE");
const FONT_SOURCE = "https://github.com/DigitalKhatt/digitalkhatt-js, commit 78372d7, apps/site-angular/src/assets/fonts/hb/madina.otf (tools/sources.tsv)";
const views = join(repo, "build/page/madinah15");
const packs = join(repo, "build/pack/madinah15");
const options = join(repo, "build/pack/options");
const PY = "PYTHONPATH=.:../mushaf ../mushaf/.venv/bin/python";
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
for (const d of ["page", "pack", "options"]) rmSync(join(pub, d), { recursive: true, force: true });

// packs: every bundle, cites reduced (the resolver reads no cite), rewritten compact
const idx = JSON.parse(readFileSync(join(packs, "index.json"), "utf8"));
const bundles = {};
let nb = 0;
for (const [name, b] of Object.entries(idx.bundles).sort()) {
  const [rawi, bundle] = name.split("/");
  const x = JSON.parse(readFileSync(join(packs, rawi, `${bundle}.json`), "utf8"));
  delete x.hash;
  for (const p of Object.values(x.pages))
    for (const c of p.constraints) if (c.cite) c.cite = String(c.cite).split(/;\s*/).map(reduceCite).join("; ");
  assertNoBookText(x, `pack ${name}`);
  mkdirSync(join(pub, "pack/madinah15", rawi), { recursive: true });
  writeFileSync(join(pub, "pack/madinah15", rawi, `${bundle}.json`), JSON.stringify(x));
  (bundles[rawi] ??= []).push([bundle, b.pages[0], b.pages[b.pages.length - 1]]);
  nb++;
}
for (const r in bundles) bundles[r].sort((a, b) => a[1] - b[1]);

// catalogues
mkdirSync(join(pub, "options"), { recursive: true });
let raw = 0, slim = 0;
for (const f of readdirSync(options).filter((f) => f.endsWith(".json")).sort()) {
  const text = readFileSync(join(options, f), "utf8");
  const c = slimCatalogue(JSON.parse(text));
  assertNoBookText(c, `options ${f}`);
  assertPublic(c, `options ${f}`);
  const out = JSON.stringify(c);
  writeFileSync(join(pub, "options", f), out);
  raw += text.length;
  slim += out.length;
}

// default views for pages without a pack; the sūrahs from Ḥafṣ's
const viewPages = {};
const surahs = [];
let nv = 0;
mkdirSync(join(pub, "page/madinah15"), { recursive: true });
for (const f of readdirSync(views).sort()) {
  const m = /^(.+)_p(\d{3})\.json$/.exec(f);
  if (!m) continue;
  const [, rawi, p3] = m, page = +p3;
  if (rawi === "hafs") {
    const v = JSON.parse(readFileSync(join(views, f), "utf8"));
    for (const l of v.lines) if (l.type === "surah_header") surahs.push({ n: l.surah, name: l.name ?? null, page });
  }
  const covered = (bundles[rawi] ?? []).some(([, a, b]) => page >= a && page <= b);
  if (covered) continue;
  cpSync(join(views, f), join(pub, "page/madinah15", f));
  (viewPages[rawi] ??= []).push(page);
  nv++;
}
surahs.sort((a, b) => a.n - b.n);
writeFileSync(join(pub, "site.json"), JSON.stringify({
  schema: 1,
  packs: { file: "pack/madinah15/{rawi}/{bundle}.json", bundles },
  options: "options/{rawi}.json",
  views: { file: "page/madinah15/{rawi}_p{page3}.json", ruwat: viewPages },
  surahs,
}));
console.log(`assets: font and its licence + ${nb} pack bundles (${Object.keys(bundles).length} ruwāt) + ${Object.keys(bundles).length} catalogues ` +
  `(${(raw / 1e6).toFixed(2)} MB → ${(slim / 1e6).toFixed(2)} MB) + ${nv} page views without a pack + ${surahs.length} sūrahs → web/public/ ` +
  `in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
