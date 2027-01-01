/**
 * Pause signs touching other glyphs, over every exported page view (build/page/madinah15/): `pauseCollisions` on the
 * layout the reader draws (the sign in the gap after its word, `PAUSE_SIGN`). Writes build/pause_collisions.json and
 * prints the count, the worst pages and, with --list, every hit.
 *
 *   node scripts/pause_collisions.ts [--list] [--min UNITS] [--out FILE]
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";
import { layoutPage, PAUSE_SIGN } from "../src/layout.ts";
import { pauseCollisions, type PauseHit } from "../test/pause_hits.ts";
import { fitMadina, madinaGeometry } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView, REPO, viewFiles } from "./node.ts";

const { values: a } = parseArgs({ options: { list: { type: "boolean" }, min: { type: "string" }, out: { type: "string" } } });
const min = a.min ? +a.min : PAUSE_SIGN.clear / 2;
const shaper = await loadShaper();
const geometry = madinaGeometry(1040, shaper.upem);
const pages = viewFiles().sort((x, y) => x.rawi.localeCompare(y.rawi) || x.page - y.page);
let signs = 0;
const hits: (PauseHit & { rawi: string; page: number })[] = [];
const perPage = new Map<string, number>();
for (const { rawi, page } of pages) {
  const v = loadView(rawi, page);
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry, fitLine: fitMadina });
  signs += v.lines.reduce((n, l) => n + (l.type === "text" ? l.items.filter((it) => it.t === "word" && it.pause).length : 0), 0);
  const h = pauseCollisions(shaper, dl, min);
  for (const x of h) hits.push({ ...x, rawi, page });
  if (h.length) perPage.set(`${rawi} ${page}`, h.length);
}
const worst = [...perPage].sort((x, y) => y[1] - x[1]).slice(0, 15);
console.log(`${pages.length} pages, ${signs} pause signs, min ${min} font units`);
console.log(`${hits.length} signs within ${min} units of another glyph, on ${perPage.size} pages`);
console.log("worst pages:", worst.map(([k, n]) => `${k} (${n})`).join(", "));
if (a.list) for (const h of hits) console.log(`  ${h.rawi} p${h.page} ${h.slot}: ${h.dist.toFixed(0)} units from glyph ${h.otherG} of ${h.other ?? "(no slot)"}`);
const out = a.out ?? join(REPO, "build/pause_collisions.json");
mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, JSON.stringify({ min, pages: pages.length, signs, hits: hits.length, worst, list: hits }, null, 1));
console.log(`wrote ${out}`);
