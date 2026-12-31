/** The units `lines13_indopak`, `lines16_indopak`, `lines15_indopak`: lines.test.ts, the Indo-Pak prints' pages in their script. */
import { initIndopak } from "./drawing.ts";
import { pairUnit } from "./pairs.ts";

const script = { shaper: initIndopak, script: "indopak" as const };
export const lines13_indopak = pairUnit("lines13_indopak", { layout: "indopak13", ...script });
export const lines16_indopak = pairUnit("lines16_indopak", { layout: "indopak16", ...script });
export const lines15_indopak = pairUnit("lines15_indopak", { layout: "indopak15", ...script });
