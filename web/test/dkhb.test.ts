/** TRIAL engine (src/dkhb.ts): DigitalKhatt's own hb.wasm gives the same glyphs and advances as stock harfbuzzjs, so
 *  the fit is the same (build/print_sheets/justify/dk_hb/). Skipped when the binary is not fetched (sources/ is not
 *  committed). The broken input: a feature the comparison must see (cv01 on a letter changes the glyph). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { DkHarfBuzz } from "../src/dkhb.ts";
import { MADINA, Shaper } from "../src/shape.ts";
import { DK_HB_WASM, fontBytes, loadShaper } from "../scripts/node.ts";

const have = existsSync(DK_HB_WASM);

test("DigitalKhatt's hb.wasm: same glyphs and advances as stock; a feature is seen", { skip: !have && "hb.wasm not fetched" }, async () => {
  const stock = await loadShaper();
  const dk = await Shaper.load(fontBytes(), MADINA, await DkHarfBuzz.load(readFileSync(DK_HB_WASM), fontBytes()));
  assert.match(dk.hbVersion, /^10\.4\.0 /);
  const key = (s: ReturnType<Shaper["shapeWord"]>) => JSON.stringify(s.glyphs.map((g) => [g.g, g.cl, g.ax]));
  for (const w of ["بِسۡمِ", "ٱلرَّحۡمَٰنِ", "ٱلۡعَٰلَمِينَ", "عَلَيۡهِمۡ", "فِيهِ هُدٗى", " "]) {
    assert.equal(key(dk.shapeWord(w)), key(stock.shapeWord(w)), w);
    if (w === " ") continue; // a lone space: stock guesses script Common, the DK call sets Arab (cv01 then applies)
    const f = [{ tag: "cv01", value: 3, start: 0, end: 1 }];
    assert.equal(key(dk.shapeWord(w, f)), key(stock.shapeWord(w, f)), `${w} cv01`);
  }
  // broken input: the comparison sees a feature that changes the word
  const w = "عَلَيۡهِمۡ";
  assert.notEqual(key(dk.shapeWord(w, [{ tag: "cv01", value: 3, start: 0, end: 1 }])), key(stock.shapeWord(w)));
});
