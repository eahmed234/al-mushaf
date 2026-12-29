/** al-lāt stopped on with a hāʾ has the empty square of tarqīq under its middle lām (src/madd.ts `lightLamAt`, drawn by
 *  src/layout.ts): for al-Kisāʾī's two, on every layout and in both scripts, clear of all ink, with or without the madd
 *  signs; nowhere else. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { join } from "node:path";
import { layoutSpaced, readerGeometry } from "../src/setting.ts";
import { LINE_PITCH, textWidthOf } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { LIGHT_LAM_SLOT, lightLamAt } from "../src/madd.ts";
import { indopakView } from "../src/indopak.ts";
import { bundleOf, resolve, type Pack } from "../src/pack.ts";
import { stoppedView, type StopBundle } from "../src/stops.ts";
import { drawnPolys, outlineDist } from "../src/outline.ts";
import { SIGN_GLYPH, type Shaper } from "../src/shape.ts";
import type { DrawList, PageView } from "../src/layout.ts";
import { loadIndopak, loadShaper } from "../scripts/node.ts";
import { loadPack, loadStops, packRoot } from "./packs.ts";

const HA = "ٱللَّٰهۡ", TA = "ٱللَّٰتَ";

test("the lām: the second of al-lāt with a hāʾ, in either script's spelling; of no other word", () => {
  assert.equal(lightLamAt(LIGHT_LAM_SLOT, HA), 2);
  assert.equal(lightLamAt(LIGHT_LAM_SLOT, "اَللّٰهْ"), 3, "the IndoPak spelling");
  assert.equal(lightLamAt(LIGHT_LAM_SLOT, TA), null, "with its tāʾ");
  assert.equal(lightLamAt("2:255:1", HA), null, "another word, however written");
});

/** A layout's page with 53:19, and the folder of its packs under build/. */
const PAGES: Record<string, number> = {};
for (const layout of ["madinah15", "indopak13", "indopak16", "indopak15"]) {
  for (let p = 400; p <= 850 && !(layout in PAGES); p++) {
    const root = packRoot(layout);
    if (!existsSync(root)) break;
    if (!existsSync(join(root, "duri_kisai", `${bundleOf(p)}.json`))) break;   // (past the layout's last page, or no packs)
    const view = loadPack("duri_kisai", p, layout)?.view;
    if (view?.lines.some((l) => l.items?.some((i) => i.t === "word" && i.slot === LIGHT_LAM_SLOT))) PAGES[layout] = p;
  }
}

const built = Object.keys(PAGES).length === 4 && ["duri_kisai", "abul_harith", "bazzi"].every((r) => Object.entries(PAGES).every(([layout, p]) => loadStops(r, p, layout)));
test("on the page: the square under that lām, at the stop with hāʾ alone", { skip: !built && "no packs or stop data (./mushaf build)" }, async () => {
  const shapers: [string, Shaper][] = [["madinah", await loadShaper()], ["indopak", await loadIndopak()]];
  let drawn = 0;
  for (const [layout, page] of Object.entries(PAGES)) for (const rawi of ["duri_kisai", "abul_harith", "bazzi"]) {
    const pack = loadPack(rawi, page, layout) as Pack, stops = loadStops(rawi, page, layout) as StopBundle;
    const row = stops.pages[String(page)].stops[LIGHT_LAM_SLOT];
    const joined = resolve(pack, {}), stopped = stoppedView(pack, {}, stops, row, row.d ?? 0);
    for (const [script, shaper] of shapers) {
      const draw = (v: PageView) => layoutSpaced(shaper, script === "indopak" ? indopakView(v, {}) : v,
        { style: SLICE_STYLE, geometry: readerGeometry(shaper.upem, textWidthOf(layout), LINE_PITCH, layout === "indopak13" ? 13 : layout === "indopak16" ? 16 : 15), legend: false });
      const squares = (dl: DrawList) => dl.glyphs.filter((g) => g.mark === "sound" && g.slot === LIGHT_LAM_SLOT);
      const at = `${layout} ${rawi} ${script}`, dl = draw(stopped);
      // (broken inputs: read joined, and al-Bazzī's stop with its tāʾ, have none)
      assert.deepEqual(squares(draw(joined)), [], `${at}: joined`);
      if (rawi === "bazzi") { assert.deepEqual(squares(dl), [], `${at}: the tāʾ`); continue; }
      const [q, ...more] = squares(dl);
      assert.ok(q && !more.length, `${at}: one square`);
      assert.equal(q.g, SIGN_GLYPH.square, at);
      // under its own word, below the line, clear of all ink
      const word = dl.words.find((w) => w.slot === LIGHT_LAM_SLOT)!, line = dl.lines.find((l) => l.n === word.line)!;
      assert.ok(q.y > line.y && q.x > word.x0 - 1 && q.x < word.x1, `${at}: ${q.x} ${q.y} in ${word.x0} ${word.x1} ${line.y}`);
      const own = drawnPolys(shaper, q);
      for (const g of dl.glyphs) if (g !== q) assert.ok(outlineDist(own, drawnPolys(shaper, g), 1) > 0, `${at}: touches glyph ${g.g} of ${g.slot}`);
      drawn++;
    }
  }
  assert.equal(drawn, Object.keys(PAGES).length * 2 * shapers.length, `${drawn} squares`);
});
