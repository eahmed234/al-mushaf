/**
 * Shaping parity: harfbuzzjs (WASM) against the Python HarfBuzz dump in build/page/shape/, every word of every rāwī
 * on every exported page, glyph for glyph (g, cl, ax, dx, dy) and in total advance. No tolerance.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { MADINA } from "../src/shape.ts";
import { fontBytes, loadShaper, loadView, need, SHAPES, VIEW_HOW, viewFiles } from "../scripts/node.ts";

const dir = need(SHAPES, VIEW_HOW);
const dumps = readdirSync(dir).filter((f) => f.endsWith(".json")).sort()
  .map((f) => ({ f, d: JSON.parse(readFileSync(join(dir, f), "utf8")) }));
const shaper = await loadShaper();

test("font is the one the dump was made with", () => {
  const sha = createHash("sha256").update(fontBytes()).digest("hex");
  const want = dumps[0].d.font.sha256;
  if (sha !== want) {
    throw new Error(`FONT MISMATCH: hb-madina.otf sha256 ${sha}, but ${dumps[0].f} was shaped with ${want}. ` +
      "Parity is meaningless until both use the same font file.");
  }
  for (const { f, d } of dumps) assert.equal(d.font.sha256, want, `${f} font sha256`);
  assert.equal(MADINA.sha256, want, "MADINA.sha256 in src/shape.ts");
  assert.equal(d0().font.upem, shaper.upem);
});

test("font map in the config equals the dump's", () => {
  const cfg = Object.fromEntries(Object.entries(MADINA.map).map(([k, v]) =>
    [`U+${(+k).toString(16).toUpperCase().padStart(4, "0")}`, `U+${v.toString(16).toUpperCase().padStart(4, "0")}`]));
  for (const { f, d } of dumps) assert.deepEqual(cfg, d.font_map, f);
});

test("HarfBuzz version", (t) => {
  t.diagnostic(`harfbuzzjs HarfBuzz ${shaper.hbVersion}; dump: HarfBuzz ${d0().harfbuzz} (uharfbuzz ${d0().uharfbuzz})`);
});

test("every word shapes as in the dump", (t) => {
  let words = 0, glyphs = 0;
  const bad: string[] = [];
  for (const { f, d } of dumps) {
    for (const w of d.words) {
      words++;
      const s = shaper.shapeWord(w.text);
      glyphs += s.glyphs.length;
      const got = s.glyphs.map((g) => [g.g, g.cl, g.ax, g.dx, g.dy]);
      const want = w.glyphs.map((g: any) => [g.g, g.cl, g.ax, g.dx, g.dy]);
      try {
        assert.deepEqual(got, want);
        assert.equal(s.advance, w.advance);
      } catch {
        bad.push(`${f} ${w.slots.join(",")} ${JSON.stringify(w.text)}: got ${JSON.stringify(got)} advance ${s.advance}, ` +
          `dump ${JSON.stringify(want)} advance ${w.advance}`);
      }
    }
  }
  t.diagnostic(`${dumps.length} dumps, ${words} words, ${glyphs} glyphs compared; ${bad.length} mismatches`);
  assert.deepEqual(bad.slice(0, 20), [], `${bad.length} words differ`);
});

test("every page view names the font the dumps were shaped with", (t) => {
  const sha = createHash("sha256").update(fontBytes()).digest("hex");
  const vf = viewFiles();
  for (const { rawi, page } of vf) {
    const v = loadView(rawi, page);
    assert.equal(v.font.sha256, sha, `${rawi} p${page}: the view's font block`);
    assert.equal(v.font.file, MADINA.file);
  }
  t.diagnostic(`${vf.length} views`);
});

function d0() {
  return dumps[0].d;
}
