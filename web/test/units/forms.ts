/** The unit `forms`: forms.test.ts, every word form a rāwī's packs and stop data draw, placed alone. */
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { bundleOf } from "../../src/pack.ts";
import { need } from "../../scripts/node.ts";
import { checkForms } from "../form_checks.ts";
import { PACK_HOW, packRoot } from "../packs.ts";
import { ctx, initCtx } from "./drawing.ts";
import { one, sha256, type Unit } from "./unit.ts";

/** An item is a rāwī's bundle of eight pages, `rawi|001`, the readings beside the twenty as any other; the rāwīs of a bundle
 *  stand together, so that a job places a word they share once. */
export const forms: Unit = {
  id: "forms",
  files: [],
  items() {
    const root = need(packRoot(), PACK_HOW);
    return readdirSync(root, { withFileTypes: true }).filter((d) => d.isDirectory())
      .flatMap((d) => readdirSync(join(root, d.name)).flatMap((f) => (/^p\d{3}-\d{3}\.json$/.test(f) ? [`${d.name}|${f.slice(1, 4)}`] : [])))
      .map((id) => { const [rawi, first] = id.split("|"); return [`${first} ${rawi}`, id]; }).sort(([a], [b]) => (a < b ? -1 : 1)).map(([, id]) => id);
  },
  chunk: 20,
  weight: 5,
  group: (id) => id.split("|")[1],
  init: initCtx,
  prepare(id) {
    const [rawi, first] = id.split("|"), file = `${bundleOf(+first)}.json`;
    const pack = readFileSync(join(packRoot(), rawi, file)), stops = readFileSync(join(packRoot(), "../../stop/madinah15", rawi, file));
    return one(sha256(pack, stops), () => checkForms(ctx().shaper, JSON.parse(pack.toString("utf8")), JSON.parse(stops.toString("utf8"))));
  },
};
