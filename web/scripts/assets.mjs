// Copy the font and the exported page views into web/public/ (gitignored) for the demo. Fails if they're missing.
import { cpSync, existsSync, mkdirSync, readdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const repo = fileURLToPath(new URL("../../", import.meta.url));
const pub = fileURLToPath(new URL("../public/", import.meta.url));
const font = join(repo, "sources/digitalkhatt/digitalkhatt-js/hb-madina.otf");
const views = join(repo, "build/page/madinah15");
const shapes = join(repo, "build/page/shape");
const fail = (msg) => { console.error(`assets: ${msg}`); process.exit(1); };
if (!existsSync(font)) fail(`missing ${font}\n  fetch it with: python3 tools/fetch_sources.py (from the repo root)`);
if (!existsSync(views) || !readdirSync(views).some((f) => f.endsWith(".json")))
  fail(`no page views in ${views}\n  export them with: PYTHONPATH=.:../mushaf ../mushaf/.venv/bin/python -m render.page --page 3 19 --all --shape-dump`);
mkdirSync(pub, { recursive: true });
cpSync(font, join(pub, "hb-madina.otf"));
cpSync(views, join(pub, "page/madinah15"), { recursive: true });
if (existsSync(shapes)) cpSync(shapes, join(pub, "page/shape"), { recursive: true });
const index = readdirSync(views).flatMap((f) => {
  const m = /^(.+)_p(\d{3})\.json$/.exec(f);
  return m ? [{ rawi: m[1], page: +m[2], file: `page/madinah15/${f}` }] : [];
});
writeFileSync(join(pub, "page/index.json"), JSON.stringify(index));
console.log(`assets: font + ${index.length} page views → web/public/`);
