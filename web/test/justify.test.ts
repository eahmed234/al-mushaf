/** Justification invariants on a fixed sample (the whole corpus: npm run justify-report). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { fitNatural, layoutPage, lineRuns, naturalWidth, type DrawList, type PageView, type Run, type ViewLine } from "../src/layout.ts";
import { justify, madinaGeometry, MADINA_TEXT_WIDTH } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView } from "../scripts/node.ts";

const shaper = await loadShaper();
const geom = madinaGeometry(1040, shaper.upem);
const SAMPLE: [string, number][] = [
  ...["hafs", "warsh", "susi"].flatMap((r) => [1, 2, 3, 19, 50, 604].map((p): [string, number] => [r, p])),
  ["ibn_wardan", 19],
];
const views = SAMPLE.map(([r, p]) => loadView(r, p));
const lay = (v: PageView) => layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
type Text = Extract<ViewLine, { type: "text" }>;

/** Every cp range of every word colours at least one glyph of its run as fitted; every glyph's cluster lies in its
 *  word's text. */
function checkRuns(runs: readonly Run[], where: string) {
  for (const r of runs) {
    const n = Array.from(r.text).length;
    for (const p of r.pieces) assert.ok(p.ch >= 0 && p.ch < n, `${where} ${JSON.stringify(r.text)}: cluster ${p.ch} outside the word`);
    if (r.item.t !== "word") continue;
    for (const m of r.item.marks ?? []) for (const [a, b] of m.cp) {
      assert.ok(r.pieces.some((p) => p.ch >= a && p.ch < b), `${where} ${r.item.slot} rule ${m.rule} [${a},${b}) colours no glyph`);
    }
  }
}

test("geometry: one text width for the muṣḥaf, 15437.65 font units", () => {
  assert.ok(Math.abs(MADINA_TEXT_WIDTH - 15437.647) < 1e-3);
  assert.ok(Math.abs((geom.width - geom.marginLeft - geom.marginRight) / (geom.fontSize / shaper.upem) - MADINA_TEXT_WIDTH) < 1e-6);
});

test("every text line ends within ±0.5 font units of its target; headers and basmalahs as before", (t) => {
  let n = 0, shrunk = 0;
  for (const v of views) {
    const dl = lay(v);
    assert.deepEqual(dl.warnings, [], `${v.rawi} p${v.page}`);
    v.lines.forEach((l, k) => {
      const d = dl.lines[k];
      if (l.type === "text") {
        n++;
        assert.ok(Math.abs(d.width - d.target) <= 0.5, `${v.rawi} p${v.page}:${l.n} width ${d.width} target ${d.target}`);
        assert.ok(Math.abs(d.target - MADINA_TEXT_WIDTH * (l.width ?? 1)) < 1e-6);
        assert.ok(Math.abs(d.x1 - d.x0 - d.width * dl.scale) < 1e-6, `${v.rawi} p${v.page}:${l.n} drawn extent`);
        if (d.xScale < 1) shrunk++;
      } else if (l.type === "basmalah") {
        assert.equal(d.xScale, 1);
        assert.equal(d.width, d.naturalWidth);
      }
    });
  }
  t.diagnostic(`${n} text lines, ${shrunk} scaled horizontally`);
});

test("marks still colour: every differing cp range draws a coloured glyph; fitted clusters map into the word", () => {
  for (const v of views) {
    const dl = lay(v);
    const rules = new Map(v.rules.map((r) => [r.id, r]));
    for (const l of v.lines) {
      if (l.type !== "text") continue;
      for (const it of l.items) {
        if (it.t !== "word") continue;
        for (const m of it.marks ?? []) {
          if (!rules.get(m.rule)?.differs) continue;
          assert.ok(dl.glyphs.some((g) => g.slot === it.slot && g.rule === m.rule), `${v.rawi} p${v.page} ${it.slot} rule ${m.rule}`);
        }
      }
    }
  }
});

test("feature ranges survive the dot letter's ZWNJs and keep marks (Ibn Wardān p19, forced to stretch)", (t) => {
  const v = loadView("ibn_wardan", 19);
  const space = shaper.shapeWord(" ").advance;
  let dotWords = 0, featured = 0;
  for (const l of v.lines) {
    if (l.type !== "text") continue;
    const runs = lineRuns(shaper, l);
    const nat = naturalWidth(runs, space);
    for (const target of [MADINA_TEXT_WIDTH, nat * 1.35]) {
      const f = justify(runs, { shaper, space, target, naturalWidth: nat, centred: false, type: "text", page: 19, line: l });
      checkRuns(f.runs, `ibn_wardan p19:${l.n} target ${target.toFixed(0)}`);
      if (f.just.mode === "stretch" && !f.just.noSpace) {
        const w = f.runs.reduce((a, r) => a + r.advance, 0) + f.gaps.reduce((a, g) => a + g, 0);
        assert.ok(Math.abs(w - target) <= 0.5);
      }
      f.runs.forEach((r, k) => {
        if (r.item.t !== "word" || !r.item.dot?.length) return;
        dotWords++;
        // the dot is still drawn as the dot (scaled), with no tatweel
        assert.ok(r.pieces.some((p) => p.g === shaper.glyphOf(0x06ec) && p.scale !== 1), `${r.item.slot} dot`);
        assert.ok(!r.pieces.some((p) => p.g === shaper.glyphOf(0x0640)), `${r.item.slot} tatweel drawn`);
        if (r.features?.length) featured++;
        assert.ok(r.advance > 0 && runs[k].text === r.text);
      });
    }
  }
  assert.ok(dotWords > 0, "the page has the dot letter");
  t.diagnostic(`${dotWords} dot words fitted, ${featured} with features`);
});

test("determinism: the same input gives an identical draw list (same shaper, and a fresh one)", async () => {
  const other = await loadShaper();
  for (const v of views) {
    const a = JSON.stringify(lay(v));
    assert.equal(JSON.stringify(lay(v)), a, `${v.rawi} p${v.page}`);
    assert.equal(JSON.stringify(layoutPage(other, v, { style: SLICE_STYLE, geometry: geom })), a, `${v.rawi} p${v.page} fresh shaper`);
  }
});

test("fitNatural is still there: natural widths, no horizontal scale", () => {
  const v = loadView("warsh", 19);
  const dl: DrawList = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, fitLine: fitNatural });
  assert.ok(dl.glyphs.every((g) => g.sx === undefined));
  dl.lines.forEach((d, k) => {
    if (v.lines[k].type === "text") assert.ok(Math.abs(d.width - d.naturalWidth) < 1e-9);
  });
  const t = v.lines.filter((l): l is Text => l.type === "text");
  assert.ok(t.length > 0);
});
