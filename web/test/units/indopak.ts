/** The unit `indopak`: indopak.test.ts, the Madinah print's pages in the IndoPak script, with the script's own checks. */
import { TEXT } from "../../scripts/indopak_text.ts";
import { checkScript, scriptCtx, type ScriptCtx } from "../indopak_checks.ts";
import { initIndopak } from "./drawing.ts";
import { pairUnit } from "./pairs.ts";

let script: ScriptCtx | undefined;
export const indopak = pairUnit("indopak", {
  layout: "madinah15",
  files: [TEXT],
  shaper: async () => (script ??= await scriptCtx(await initIndopak())).shaper,
  script: "indopak",
  also: { name: "script", check: (_c, engine, drawn, _fit, _unmarked, spelt) => checkScript(script!, engine, spelt(), drawn) },
});
