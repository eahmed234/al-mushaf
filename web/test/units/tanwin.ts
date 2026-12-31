/** The unit `tanwin`: over_signs.test.ts, the small ḍammah at each of its places, in both scripts. */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { VIEW_HOW } from "../../scripts/node.ts";
import { checkTanwinPage, TANWINS } from "../tanwin_checks.ts";
import { ctx, fitsOf, indopak, initBoth, stems, viewsDir } from "./drawing.ts";
import { one, sha256, type Unit } from "./unit.ts";

export const tanwin: Unit = {
  id: "tanwin",
  files: [],
  items() {
    const ruwat = [...new Set(stems(viewsDir(), VIEW_HOW).map((x) => x.slice(0, -5)))];
    return ["madinah", "indopak"].flatMap((script) => TANWINS.flatMap((p) => ruwat.map((rawi) => `${script}|${rawi}|${p}`)));
  },
  chunk: 20,
  weight: 5,
  group: (item) => { const [script, , page] = item.split("|"); return `${script} ${page}`; },
  init: initBoth,
  prepare(item) {
    const [script, rawi, page] = item.split("|");
    const bytes = readFileSync(join(viewsDir(), `${rawi}_p${page.padStart(3, "0")}.json`)), isIndopak = script === "indopak";
    return one(sha256(bytes), () => checkTanwinPage(isIndopak ? indopak() : ctx().shaper, ctx().shaper, JSON.parse(bytes.toString("utf8")), isIndopak, undefined, fitsOf(`${script} tanwin ${page}`)));
  },
};
