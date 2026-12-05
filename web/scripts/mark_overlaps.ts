/**
 * The marks' text and bars against each other and the text, over every pack page (1-293) of every rāwī, with the
 * default choice and with a worst-case choice per rāwī (every offered key set to a non-default wajh, greedily, where
 * the whole choice still breaks no constraint: `globalConflicts`). Counts (`markOverlaps`, src/marks_check.ts):
 * a bar label over another label, another bar or a glyph of the text; a legend entry over another; bars of
 * neighbouring words that touch; a bar over a glyph of the text.
 *
 *   node scripts/mark_overlaps.ts [--ruwat warsh,hafs] [--list] [--out build/mark_overlaps.json] [--fit '{"spaceFloor":75}']
 *
 * --fit: the default fit with the JSON's options over it (a trial).
 */
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { layoutPage } from "../src/layout.ts";
import { DEFAULT_JUSTIFY, fitJustified, fitMadina, madinaGeometry } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { catalogueLabeller } from "../src/labels.ts";
import { slimCatalogue, type SlimCatalogue } from "../src/publish.ts";
import { pageChoice, resolve, Refused, type Bundle, type Pack } from "../src/pack.ts";
import { globalConflicts, offered, wholeChoice } from "../src/options.ts";
import { markOverlaps, KINDS, type Overlap } from "../src/marks_check.ts";
import { loadShaper, REPO } from "./node.ts";

const { values: a } = parseArgs({ options: { ruwat: { type: "string" }, list: { type: "boolean" }, out: { type: "string" }, fit: { type: "string" } } });
const PACKS = join(REPO, "build/pack/madinah15"), OPT = join(REPO, "build/pack/options");
const shaper = await loadShaper();
const geometry = madinaGeometry(1040, shaper.upem);
const fitLine = a.fit ? fitJustified({ ...DEFAULT_JUSTIFY, ...JSON.parse(a.fit) }) : fitMadina;
const ruwat = a.ruwat ? a.ruwat.split(",") : readdirSync(PACKS).filter((r) => !r.includes(".")).sort();

/** Every offered key at a non-default wajh (its last), kept only while the whole choice breaks no constraint. */
export function worstChoice(cat: SlimCatalogue): Record<string, string> {
  const want: Record<string, string> = {};
  for (const k of cat.keys.filter(offered)) {
    const ws = [...new Set([...k.wujuh.map((w) => w.wajh), ...(k.wujuh_vary ?? []).flatMap((v) => v.wujuh)])];
    for (const w of ws.slice(1).reverse()) {
      want[k.key] = w;
      if (!globalConflicts(cat, want).length) break;
      delete want[k.key];
    }
  }
  return want;
}

const total: Record<string, Record<string, number>> = { default: {}, worst: {} };
const perPage: { rawi: string; page: number; mode: string; n: number }[] = [];
const list: (Overlap & { rawi: string; page: number; mode: string })[] = [];
let pages = 0, refused = 0, nonDefault = 0;
for (const rawi of ruwat) {
  const cat = slimCatalogue(JSON.parse(readFileSync(join(OPT, `${rawi}.json`), "utf8")));
  const label = catalogueLabeller(cat);
  const worst = worstChoice(cat);
  nonDefault += Object.keys(worst).length;
  for (const f of readdirSync(join(PACKS, rawi)).filter((x) => x.endsWith(".json")).sort()) {
    const b: Bundle = JSON.parse(readFileSync(join(PACKS, rawi, f), "utf8"));
    for (const [p, pack] of Object.entries(b.pages) as [string, Pack][]) {
      for (const [mode, want] of [["default", {}], ["worst", worst]] as const) {
        let view;
        try { view = resolve(pack, pageChoice(pack, wholeChoice(cat, want)).choice); }
        catch (e) { if (e instanceof Refused) { refused++; continue; } throw e; }
        if (mode === "default") pages++;
        const dl = layoutPage(shaper, view, { style: SLICE_STYLE, geometry, label, fitLine });
        const o = markOverlaps(shaper, dl);
        for (const x of o) total[mode][x.kind] = (total[mode][x.kind] ?? 0) + 1;
        if (o.length) perPage.push({ rawi, page: +p, mode, n: o.length });
        if (a.list) for (const x of o) list.push({ ...x, rawi, page: +p, mode });
      }
    }
  }
}
const worstPages = [...perPage].sort((x, y) => y.n - x.n).slice(0, 12);
console.log(`${ruwat.length} ruwāt, ${pages} pages × (default, worst); worst choices set ${nonDefault} keys; ${refused} page refusals`);
for (const mode of ["default", "worst"]) {
  const t = total[mode];
  console.log(`${mode}: ${KINDS.map((k) => `${k} ${t[k] ?? 0}`).join(", ")}; total ${Object.values(t).reduce((s, n) => s + n, 0)}`);
}
console.log("worst pages:", worstPages.map((w) => `${w.rawi} p${w.page} ${w.mode} (${w.n})`).join(", "));
const out = a.out ?? join(REPO, "build/mark_overlaps.json");
writeFileSync(out, JSON.stringify({ fit: a.fit ?? null, ruwat, pages, refused, total, worstPages, list }, null, 1));
console.log(`wrote ${out}`);
