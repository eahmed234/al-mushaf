/**
 * The madd signs as the reader draws a page, signs on and off, for a look by eye: the reader's path (src/madd_reader.ts,
 * the madd data of build/madd_data) over `layoutPage` with the reader's options, written as PNG.
 *
 *   node scripts/madd_live.ts [--rawi warsh] [--pages 3,77,497] [--out ../build/print_sheets/madd/live] [--zoom 1.6]
 *   → {rawi}_p{NNN}_signs_on.png and {rawi}_p{NNN}_signs_off.png (the setting off: the page as it was drawn before the signs)
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { execFileSync } from "node:child_process";
import { parseArgs } from "node:util";
import { layoutPage } from "../src/layout.ts";
import { madinaGeometry } from "../src/justify.ts";
import { toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { catalogueLabeller } from "../src/labels.ts";
import { slimCatalogue } from "../src/publish.ts";
import { MaddData } from "../src/madd_data.ts";
import { loadShaper, REPO } from "./node.ts";
import { readerPage, servedMadd } from "../test/madd_built.ts";

const { values: a } = parseArgs({ options: { rawi: { type: "string", default: "warsh" }, pages: { type: "string", default: "3,77,497" },
  out: { type: "string", default: join(REPO, "build/print_sheets/madd/live") }, zoom: { type: "string", default: "1.6" } } });
const pages = a.pages!.split(",").map(Number), rawi = a.rawi!;
mkdirSync(a.out!, { recursive: true });
const shaper = await loadShaper();
const geometry = madinaGeometry(1040, shaper.upem);
const cat = slimCatalogue(JSON.parse(readFileSync(join(REPO, "build/pack/options", `${rawi}.json`), "utf8")));
const data = new MaddData(servedMadd(rawi, pages).get);
for (const page of pages) {
  for (const on of [true, false]) {
    const r = await readerPage(data, rawi, page, on);
    const dl = layoutPage(shaper, r.madd.view, { style: SLICE_STYLE, geometry, marks: true, label: catalogueLabeller(cat), legend: false, ...r.madd.layout });
    const f = join(a.out!, `${rawi}_p${String(page).padStart(3, "0")}_signs_${on ? "on" : "off"}`);
    writeFileSync(`${f}.svg`, toSVG(dl, shaper));
    execFileSync("rsvg-convert", ["-z", a.zoom!, "-b", "white", "-o", `${f}.png`, `${f}.svg`]);
    console.log(`${f}.png (${r.madd.state}, ${dl.glyphs.filter((g) => g.maddB && g.path).length} ṭūl signs)`);
  }
}
