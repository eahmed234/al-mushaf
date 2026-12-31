/** The unit `pauses`: pause_signs.test.ts, the Indo-Pak pause signs on the Madinah print's pages. */
import { table } from "../../src/pause_table.ts";
import { checkPauses } from "../pause_checks.ts";
import { ctx, initCtx } from "./drawing.ts";
import { pairUnit } from "./pairs.ts";

export const pauses = pairUnit("pauses", {
  layout: "madinah15",
  shaper: async () => { await initCtx(); return ctx().shaper; },
  pauses: table,
  also: { name: "pauses", check: checkPauses },
});
