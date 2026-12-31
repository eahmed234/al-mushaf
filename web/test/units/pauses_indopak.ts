/** The units `pauses13_indopak`, `pauses16_indopak`, `pauses15_indopak`: pause_lines.test.ts, the Indo-Pak pause signs on the
 *  Indo-Pak prints' pages in their script. */
import { indopakView } from "../../src/indopak.ts";
import { checkPauses, withTable } from "../pause_checks.ts";
import { initIndopak } from "./drawing.ts";
import { pairUnit, type Pair } from "./pairs.ts";

const own: Omit<Pair, "layout"> = { shaper: initIndopak, written: (v) => indopakView(v), signed: withTable, also: { name: "pauses", check: checkPauses } };
export const pauses13_indopak = pairUnit("pauses13_indopak", { layout: "indopak13", ...own });
export const pauses16_indopak = pairUnit("pauses16_indopak", { layout: "indopak16", ...own });
export const pauses15_indopak = pairUnit("pauses15_indopak", { layout: "indopak15", ...own });
