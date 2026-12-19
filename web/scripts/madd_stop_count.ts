/**
 * The madd signs on a stopped word (src/demo.ts "Stop here", src/stops.ts): the stop data redraws the stopped word and the
 * next as a fresh start from its own items, whose text may differ from the page's, and the madd data has rows only for
 * the texts the page's choices give. A redrawn word whose text has no row keeps the text as it has it (no sign, no bar).
 * This counts them, over every stop of a rāwī, every form, at the page's default options (a stop is drawn only at those,
 * src/stops.ts `stopBlockers`): per kind, the redrawn words that carry a madd rule of a graded kind (src/madd.ts
 * `GRADED`), with and without a row.
 *
 *   node scripts/madd_stop_count.ts [--rawi warsh] [--stop DIR] [--examples 5]
 *     --stop DIR   a stop data folder (default build/stop/madinah15; `python -m render.stops build` writes it, for the
 *                  ruwāt of STOP_RUWAT only: another rāwī's is built into a scratch folder by a script that sets
 *                  `render.stops.OUT` first)
 */
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { bundleOf, pageChoice } from "../src/pack.ts";
import { slimCatalogue } from "../src/publish.ts";
import { wholeChoice } from "../src/options.ts";
import { stoppedView, type StopBundle } from "../src/stops.ts";
import { GRADED, maddView } from "../src/madd.ts";
import { MaddData } from "../src/madd_data.ts";
import { REPO } from "./node.ts";
import { loadPack } from "../test/packs.ts";
import { servedMadd } from "../test/madd_built.ts";

const { values: a } = parseArgs({ options: { rawi: { type: "string", default: "warsh" }, stop: { type: "string" }, examples: { type: "string", default: "5" } } });
const rawi = a.rawi!, dir = join(a.stop ?? join(REPO, "build/stop/madinah15"), rawi);
if (!existsSync(dir)) { console.error(`no stop data of ${rawi} in ${dir}`); process.exit(2); }
const cat = slimCatalogue(JSON.parse(readFileSync(join(REPO, "build/pack/options", `${rawi}.json`), "utf8")));

const files = readdirSync(dir).filter((f) => /^p\d+-\d+\.json$/.test(f)).sort();
const pageList = files.flatMap((f) => Object.keys((JSON.parse(readFileSync(join(dir, f), "utf8")) as StopBundle).pages).map(Number));
const data = new MaddData(servedMadd(rawi, pageList).get);

type Kind = { occurrences: number; withRow: number; noRow: number; words: Set<string>; noRowWords: Set<string>; examples: string[] };
const per = new Map<string, Kind>();
let stops = 0, forms = 0, redrawn = 0, redrawnGraded = 0;
const gradedWords = new Set<string>();
for (const f of files) {
  const b: StopBundle = JSON.parse(readFileSync(join(dir, f), "utf8"));
  for (const p of Object.keys(b.pages).map(Number)) {
    const pack = loadPack(rawi, p), choice = pageChoice(pack, wholeChoice(cat, {})).choice;
    const got = await data.side(pack);
    if (got.kind !== "ok") throw new Error(`page ${p}: madd data ${got.kind}`);
    for (const [slot, row] of Object.entries(b.pages[String(p)].stops)) {
      row.f.forEach((fm, i) => {
        if (!fm[2]) return;
        stops++; forms++;
        const view = stoppedView(pack, choice, b, row, i);
        const mine = new Set(Object.keys(fm[2]));
        const { placed } = maddView(view, got.side);
        redrawn += mine.size;
        const graded = new Set(placed.filter((x) => mine.has(x.slot) && GRADED.has(x.cat)).map((x) => x.slot));
        redrawnGraded += graded.size;
        for (const g of graded) gradedWords.add(`${p} ${g}`);
        for (const x of placed) {
          if (!mine.has(x.slot) || !GRADED.has(x.cat)) continue;
          const k = per.get(x.cat) ?? { occurrences: 0, withRow: 0, noRow: 0, words: new Set(), noRowWords: new Set(), examples: [] };
          per.set(x.cat, k);
          k.occurrences++;
          k.words.add(`${p} ${x.slot}`);
          if (x.form === "no side row") {
            k.noRow++; k.noRowWords.add(`${p} ${x.slot}`);
            if (k.examples.length < +a.examples!) k.examples.push(`page ${p}, stop ${slot} form ${i}: ${x.slot} (${x.cat}:${x.wajh})`);
          } else k.withRow++;
        }
      });
    }
  }
}
console.log(`${rawi}: ${files.length} stop bundles, ${pageList.length} pages, ${stops} stop forms drawn at the default options, ${redrawn} redrawn words, ${redrawnGraded} of them with a graded madd rule (${gradedWords.size} distinct words)`);
let total = 0, totalWords = new Set<string>();
for (const [c, k] of [...per].sort()) {
  total += k.noRow; for (const w of k.noRowWords) totalWords.add(`${c} ${w}`);
  console.log(`${c}: ${k.occurrences} rules on redrawn words, ${k.withRow} with a side row, ${k.noRow} with none (${k.noRowWords.size} distinct words of ${k.words.size})`);
  for (const e of k.examples) console.log(`    ${e}`);
}
console.log(`no side row, graded kinds: ${total} rules on ${totalWords.size} distinct words`);
