/** The unit `shapes`: parity.test.ts "every word shapes as HarfBuzz shaped it". */
import { loadShapes } from "../../scripts/node.ts";
import { checkDump } from "../view_checks.ts";
import { ctx, initCtx } from "./drawing.ts";
import { one, sha256, type Unit } from "./unit.ts";

/** The words of HarfBuzz's file an item holds. */
const SLICE = 2000;
export const shapes: Unit = {
  id: "shapes",
  files: [],
  items: () => Array.from({ length: Math.ceil(loadShapes().words.length / SLICE) }, (_, i) => String(i * SLICE)),
  chunk: 1,
  weight: 3,
  init: initCtx,
  prepare(id) {
    const { font, font_map, words } = loadShapes();
    const slice = { font, font_map, words: words.slice(+id, +id + SLICE) };
    return one(sha256(JSON.stringify(slice)), () => checkDump(ctx(), slice));
  },
};
