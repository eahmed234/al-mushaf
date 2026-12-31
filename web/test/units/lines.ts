/** The units `lines13`, `lines16`, `lines15`: lines.test.ts, the Indo-Pak prints' pages in the Madinah script. */
import { ctx, initCtx } from "./drawing.ts";
import { pairUnit } from "./pairs.ts";

const shaper = async () => { await initCtx(); return ctx().shaper; };
export const lines13 = pairUnit("lines13", { layout: "indopak13", shaper });
export const lines16 = pairUnit("lines16", { layout: "indopak16", shaper });
export const lines15 = pairUnit("lines15", { layout: "indopak15", shaper });
