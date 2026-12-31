/** The unit `pauses`: pause_signs.test.ts, the Indo-Pak pause signs on the Madinah print's pages. */
import { checkPauses, withTable } from "../pause_checks.ts";
import { ctx, initCtx } from "./drawing.ts";
import { pairUnit } from "./pairs.ts";

export const pauses = pairUnit("pauses", {
  layout: "madinah15",
  shaper: async () => { await initCtx(); return ctx().shaper; },
  signed: withTable,
  also: { name: "pauses", check: checkPauses },
});
