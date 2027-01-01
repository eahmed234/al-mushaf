/**
 * Shaping parity: harfbuzzjs (WASM) against the Python HarfBuzz's shapes of every text the page views draw
 * (build/page/shapes.json, render/shapes.py), glyph for glyph (g, cl, ax, dx, dy) and in total advance. No tolerance.
 * The words are shaped by the corpus runner (test/corpus.ts, unit `shapes`, check `checkDump` in test/view_checks.ts), a
 * slice at a time on worker threads; the unit `views` holds the file to the views (`checkShaped`).
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { MADINA } from "../src/shape.ts";
import { fontBytes, loadShaper, loadShapes } from "../scripts/node.ts";
import { noFailures, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";

const theirs = loadShapes();
const shaper = await loadShaper();

pageTest("font is the one HarfBuzz shaped with", async () => {
  const sha = createHash("sha256").update(fontBytes()).digest("hex");
  const want = theirs.font.sha256;
  if (sha !== want) {
    throw new Error(`FONT MISMATCH: hb-madina.otf sha256 ${sha}, but shapes.json was shaped with ${want}. ` +
      "Parity is meaningless until both use the same font file.");
  }
  noFailures(await usable("shapes"), "font");
  assert.equal(MADINA.sha256, want, "MADINA.sha256 in src/shape.ts");
  assert.equal(theirs.font.upem, shaper.upem);
});

pageTest("font map in the config equals shapes.json's", async () => {
  noFailures(await usable("shapes"), "font_map");
});

test("HarfBuzz version", (t) => {
  t.diagnostic(`harfbuzzjs HarfBuzz ${shaper.hbVersion}; Python: HarfBuzz ${theirs.harfbuzz} (uharfbuzz ${theirs.uharfbuzz})`);
});

pageTest("every word shapes as HarfBuzz shaped it", async (t) => {
  const r = await usable("shapes");
  noFailures(r, "words");
  assert.equal(total(r, (c) => c.words), theirs.words.length, "every word of the file");
  t.diagnostic(`${total(r, (c) => c.words)} words, ${total(r, (c) => c.glyphs)} glyphs compared; 0 mismatches`);
});

pageTest("HarfBuzz's file holds every text of the views", async (t) => {
  const r = await usable("views");
  noFailures(r, "shaped");
  t.diagnostic(`${total(r, (c) => c.shaped)} runs on ${r.items} views`);
});

pageTest("every page view names the font HarfBuzz shaped with", async (t) => {
  const r = await usable("views");
  noFailures(r, "fontblock");
  t.diagnostic(`${r.items} views`);
});
