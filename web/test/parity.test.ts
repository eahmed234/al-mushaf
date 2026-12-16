/**
 * Shaping parity: harfbuzzjs (WASM) against the Python HarfBuzz dump in build/page/shape/, every word of every rāwī
 * on every exported page, glyph for glyph (g, cl, ax, dx, dy) and in total advance. No tolerance. The dumps are read
 * and shaped by the corpus runner (test/corpus.ts, unit `shapes`, check `checkDump` in test/view_checks.ts), a dump
 * at a time on worker threads; the first dump is read here for the version and the font's size.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { MADINA } from "../src/shape.ts";
import { fontBytes, loadShaper, need, SHAPES, VIEW_HOW } from "../scripts/node.ts";
import { noFailures, total, usable } from "./corpus.ts";

const dir = need(SHAPES, VIEW_HOW);
const first = readdirSync(dir).filter((f) => f.endsWith(".json")).sort()[0];
const dump0 = JSON.parse(readFileSync(join(dir, first), "utf8"));
const shaper = await loadShaper();

test("font is the one the dump was made with", async () => {
  const sha = createHash("sha256").update(fontBytes()).digest("hex");
  const want = dump0.font.sha256;
  if (sha !== want) {
    throw new Error(`FONT MISMATCH: hb-madina.otf sha256 ${sha}, but ${first} was shaped with ${want}. ` +
      "Parity is meaningless until both use the same font file.");
  }
  noFailures(await usable("shapes"), "font");   // every dump names this font
  assert.equal(MADINA.sha256, want, "MADINA.sha256 in src/shape.ts");
  assert.equal(dump0.font.upem, shaper.upem);
});

test("font map in the config equals the dump's", async () => {
  noFailures(await usable("shapes"), "font_map");
});

test("HarfBuzz version", (t) => {
  t.diagnostic(`harfbuzzjs HarfBuzz ${shaper.hbVersion}; dump: HarfBuzz ${dump0.harfbuzz} (uharfbuzz ${dump0.uharfbuzz})`);
});

test("every word shapes as in the dump", async (t) => {
  const r = await usable("shapes");
  noFailures(r, "words");
  t.diagnostic(`${r.items} dumps, ${total(r, (c) => c.words)} words, ${total(r, (c) => c.glyphs)} glyphs compared; 0 mismatches`);
});

test("every page view names the font the dumps were shaped with", async (t) => {
  const r = await usable("views");
  noFailures(r, "fontblock");
  t.diagnostic(`${r.items} views`);
});
