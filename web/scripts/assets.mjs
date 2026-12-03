// Copy the font and the exported page views into web/public/ (gitignored) for the demo, and write
// public/page/index.json: {"ruwat": {rawi: [pages]}, "file": "page/madinah15/{rawi}_p{page3}.json"} — what exists, so
// the demo needn't know which pages were exported. Shape dumps are for the tests only and are not copied. Fails if the
// font or the views are missing.
import { cpSync, existsSync, mkdirSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const repo = fileURLToPath(new URL("../../", import.meta.url));
const pub = fileURLToPath(new URL("../public/", import.meta.url));
const font = join(repo, "sources/digitalkhatt/digitalkhatt-js/hb-madina.otf");
const views = join(repo, "build/page/madinah15");
const fail = (msg) => { console.error(`assets: ${msg}`); process.exit(1); };
if (!existsSync(font)) fail(`missing ${font}\n  fetch it with: python3 tools/fetch_sources.py (from the repo root)`);
if (!existsSync(views) || !readdirSync(views).some((f) => f.endsWith(".json")))
  fail(`no page views in ${views}\n  export them with: PYTHONPATH=.:../mushaf ../mushaf/.venv/bin/python -m render.page --pages 1-604 --shape-dump`);
mkdirSync(pub, { recursive: true });
cpSync(font, join(pub, "hb-madina.otf"));
rmSync(join(pub, "page"), { recursive: true, force: true });
cpSync(views, join(pub, "page/madinah15"), { recursive: true });
const ruwat = {};
let n = 0;
for (const f of readdirSync(views).sort()) {
  const m = /^(.+)_p(\d{3})\.json$/.exec(f);
  if (!m) continue;
  (ruwat[m[1]] ??= []).push(+m[2]);
  n++;
}
for (const r in ruwat) ruwat[r].sort((a, b) => a - b);
writeFileSync(join(pub, "page/index.json"), JSON.stringify({ file: "page/madinah15/{rawi}_p{page3}.json", ruwat }));
console.log(`assets: font + ${n} page views (${Object.keys(ruwat).length} ruwāt) → web/public/`);
