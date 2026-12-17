/** Justification invariants on a fixed sample (the whole corpus: npm run justify-report). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { fitNatural, layoutPage, lineRuns, naturalWidth, type DrawList, type PageView, type Run, type ViewLine } from "../src/layout.ts";
import { DEFAULT_JUSTIFY, DEFAULT_TEXT_WIDTH, DK_JUSTIFY, fitDigitalKhatt, fitWidth, justify, madinaGeometry, MADINA_TEXT_WIDTH, PASSES, PASSES2, passesFor, type JustifyOptions } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView } from "../scripts/node.ts";
import { SIGN_GLYPH } from "../src/shape.ts";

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

test("geometry: one text width for the muṣḥaf, 16,500 font units by default, DigitalKhatt's 15,437.65 for its fit", () => {
  const textWidth = (g: typeof geom) => (g.width - g.marginLeft - g.marginRight) / (g.fontSize / shaper.upem);
  assert.equal(DEFAULT_TEXT_WIDTH, 16500);
  assert.ok(Math.abs(MADINA_TEXT_WIDTH - 15437.647) < 1e-3);
  assert.ok(Math.abs(textWidth(geom) - DEFAULT_TEXT_WIDTH) < 1e-6);
  assert.equal(fitWidth(false), DEFAULT_TEXT_WIDTH);
  assert.equal(fitWidth(true), MADINA_TEXT_WIDTH);
  const dkGeom = madinaGeometry(1040, shaper.upem, fitWidth(true));
  assert.ok(Math.abs(textWidth(dkGeom) - MADINA_TEXT_WIDTH) < 1e-6);
  // the same page at either width: page width, margins, top and line pitch; only the letters are smaller
  for (const k of ["width", "marginLeft", "marginRight", "top", "lineHeight"] as const) assert.equal(geom[k], dkGeom[k], k);
  assert.ok(Math.abs(geom.fontSize / dkGeom.fontSize - MADINA_TEXT_WIDTH / DEFAULT_TEXT_WIDTH) < 1e-9);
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
        assert.ok(Math.abs(d.target - DEFAULT_TEXT_WIDTH * (l.width ?? 1)) < 1e-6);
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
    for (const target of [DEFAULT_TEXT_WIDTH, MADINA_TEXT_WIDTH, nat * 1.35]) {
      const f = justify(runs, { shaper, space, target, naturalWidth: nat, centred: false, type: "text", page: 19, line: l });
      checkRuns(f.runs, `ibn_wardan p19:${l.n} target ${target.toFixed(0)}`);
      if (f.just.mode === "stretch" && !f.just.noSpace) {
        const w = f.runs.reduce((a, r) => a + r.advance, 0) + f.gaps.reduce((a, g) => a + g, 0);
        assert.ok(Math.abs(w - target) <= 0.5);
      }
      f.runs.forEach((r, k) => {
        if (r.item.t !== "word" || !r.item.dot?.length) return;
        dotWords++;
        // the dot is still drawn as the eased hamzah's diamond (scaled; SIGN_FORMS), with no tatweel
        assert.ok(r.pieces.some((p) => p.g === SIGN_GLYPH.diamond && p.scale !== 1), `${r.item.slot} dot`);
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

/** A run's ink bearings: [start (right), end (left)], font units, positive = white inside the advance. */
function bear(r: Run): [number, number] {
  let L = Infinity, R = -Infinity;
  for (const p of r.pieces) {
    const b = shaper.inkBounds(p.g);
    if (b[0] === b[2]) continue;
    L = Math.min(L, p.x + b[0] * p.scale); R = Math.max(R, p.x + b[2] * p.scale);
  }
  return Number.isFinite(L) ? [r.advance - R, L] : [0, 0];
}
const SILAH = new Set([shaper.glyphOf(0x06e5), shaper.glyphOf(0x06e6)]);
const endsSilah = (r: Run) => {
  let L = Infinity, g = -1;
  for (const p of r.pieces) { const b = shaper.inkBounds(p.g); if (b[0] !== b[2] && p.x + b[0] * p.scale < L) { L = p.x + b[0] * p.scale; g = p.g; } }
  return r.kind === "word" && SILAH.has(g);
};

test("DigitalKhatt's fit is still there, at its own width: every gap of a line one width (plain or āyah), never below the space", () => {
  const space = shaper.shapeWord(" ").advance;
  const dkGeom = madinaGeometry(1040, shaper.upem, fitWidth(true));
  for (const v of views) {
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: dkGeom, fitLine: fitDigitalKhatt });
    dl.lines.forEach((d) => {
      if (d.type !== "text" || !d.just) return;
      assert.equal(d.just.tightened, 0);
      assert.equal(d.just.shrinkWords, 0);
      for (const g of d.gaps) {
        assert.ok(g >= space - 1e-9);
        assert.ok(Math.abs(g - d.just.simpleSpacing) < 1e-9 || Math.abs(g - d.just.ayaSpacing) < 1e-9);
      }
      assert.ok(Math.abs(d.target - MADINA_TEXT_WIDTH * (v.lines.find((l): l is Text => l.n === d.n && l.type === "text")?.width ?? 1)) < 1e-6);
      if (d.just.mode === "shrink") assert.ok(Math.abs(d.xScale - d.target / d.naturalWidth) < 1e-9);
    });
  }
});

test("default fit: tightened gaps keep the ink clearance; the ṣilah pad and a pause sign's floor are on their gaps; scaling only after the floor", (t) => {
  const space = shaper.shapeWord(" ").advance;
  const floor = DEFAULT_JUSTIFY.spaceFloor!, pad = DEFAULT_JUSTIFY.silahPad ?? 0;
  let tightened = 0, padded = 0;
  for (const v of views) {
    for (const l of v.lines) {
      if (l.type !== "text") continue;
      const runs = lineRuns(shaper, l);
      if (!runs.length) continue;
      const nat = naturalWidth(runs, space);
      const target = DEFAULT_TEXT_WIDTH * (l.width ?? 1);
      const f = justify(runs, { shaper, space, target, naturalWidth: nat, centred: l.width !== undefined, type: "text", page: v.page, line: l }, DEFAULT_JUSTIFY);
      // DigitalKhatt's fit with the same pause-sign floors (it has none of its own: its signs are in the words)
      const dk = justify(runs, { shaper, space, target, naturalWidth: nat, centred: l.width !== undefined, type: "text", page: v.page, line: l }, { ...DK_JUSTIFY, pauseGap: true });
      const w = (f.runs.reduce((a, r) => a + r.advance, 0) + f.gaps.reduce((a, g) => a + g, 0)) * (f.xScale ?? 1);
      assert.ok(Math.abs(w - target) <= 0.5, `${v.rawi} p${v.page}:${l.n}`);
      // never more squeezed than DigitalKhatt's
      assert.ok((f.xScale ?? 1) >= (dk.xScale ?? 1) - 1e-9, `${v.rawi} p${v.page}:${l.n} scale ${f.xScale} < dk ${dk.xScale}`);
      const sil = f.runs.slice(0, -1).map((r) => (pad && endsSilah(r) ? pad : 0));
      // a gap carrying a pause sign starts at its floor (Run.gapMin, set on the unfitted runs)
      const fl = runs.slice(0, -1).map((r) => r.gapMin ?? 0);
      const ex = sil.map((x, k) => Math.max(x, fl[k] - space));
      if (f.just.tightened > 0) {
        tightened++;
        f.gaps.forEach((g, k) => {
          const clear = g + bear(f.runs[k])[1] + bear(f.runs[k + 1])[0];
          assert.ok(g >= fl[k] - 1e-6, `${v.rawi} p${v.page}:${l.n} gap ${k}: ${g.toFixed(1)} under the pause floor ${fl[k]}`);
          assert.ok(g >= space + ex[k] - 1e-9 || clear >= floor + sil[k] - 1e-6 || g <= 1e-9 && clear >= floor + sil[k] - 1e-6,
            `${v.rawi} p${v.page}:${l.n} gap ${k}: ${g.toFixed(1)}, ink clearance ${clear.toFixed(1)}`);
          assert.ok(g >= -1e-9);
        });
        if ((f.xScale ?? 1) < 1) {
          // the floor was reached everywhere it could be
          f.gaps.forEach((g, k) => {
            const min = Math.max(0, floor + sil[k] - bear(f.runs[k])[1] - bear(f.runs[k + 1])[0], fl[k]);
            assert.ok(Math.abs(g - Math.min(space + ex[k], min)) < 1e-6, `${v.rawi} p${v.page}:${l.n} gap ${k} ${g} min ${min}`);
          });
        }
      }
      if (f.just.mode === "stretch" || f.just.tightened === 0) {
        f.gaps.forEach((g, k) => {
          if (!ex[k]) return;
          padded++;
          const plain = f.gaps.filter((_, j) => !ex[j]);
          if (plain.length) assert.ok(Math.min(...plain.map((x) => Math.abs(g - ex[k] - x))) < 1e-6, `${v.rawi} p${v.page}:${l.n} ṣilah or pause gap ${g}`);
        });
      }
    }
  }
  assert.ok(tightened > 0);
  t.diagnostic(`${tightened} lines tightened, ${padded} ṣilah or pause gaps checked`);
});

test("skipOverflow: a step that would overflow is skipped and the passes go on; a line with no such step is unchanged", (t) => {
  assert.equal(DEFAULT_JUSTIFY.skipOverflow, true);
  assert.equal(DK_JUSTIFY.skipOverflow, undefined);
  const space = shaper.shapeWord(" ").advance;
  const off: JustifyOptions = { ...DEFAULT_JUSTIFY, skipOverflow: false };
  const fitLineOf = (v: PageView, l: Text, o: JustifyOptions) => {
    const runs = lineRuns(shaper, l);
    return justify(runs, { shaper, space, target: DEFAULT_TEXT_WIDTH * (l.width ?? 1), naturalWidth: naturalWidth(runs, space), centred: l.width !== undefined, type: "text", page: v.page, line: l }, o);
  };
  // Ḥafṣ p145:14: a kāf step too wide for the line ended DigitalKhatt's stretch at pass 6, 269.75 units a space past
  // the cap; with the remaining steps tried, 22.75 (build/justify_wide/README.md: 4.70x → 2.23x the natural space).
  // 274.75 and 27.75 since the round zero (U+0652 → U+06DF, 2026-12-05): the font sets the alif under it 20 units
  // narrower (وَلِيَلۡبِسُواْ), so the line has 20 more to fill (4.75x → 2.28x)
  const v145 = loadView("hafs", 145), l14 = v145.lines.find((l): l is Text => l.type === "text" && l.n === 14)!;
  const before = fitLineOf(v145, l14, off), after = fitLineOf(v145, l14, DEFAULT_JUSTIFY);
  assert.ok(before.just.stoppedAt >= 0 && before.just.stoppedAt < PASSES.length);
  assert.ok(Math.abs(before.just.simpleSpacing - space - before.just.capSimple - 274.75) < 1e-6);
  assert.ok(after.just.simpleSpacing - space - after.just.capSimple <= 27.75 + 1e-6, `p145:14 ${after.just.simpleSpacing}`);
  assert.ok(after.just.skipped! > 0);
  // on the sample: a line whose passes never overflowed is drawn exactly as before; every changed line had one
  let same = 0, changed = 0;
  for (const v of views) for (const l of v.lines) {
    if (l.type !== "text" || !l.items.length) continue;
    const a = fitLineOf(v, l, off), b = fitLineOf(v, l, DEFAULT_JUSTIFY);
    const draw = (f: typeof a) => JSON.stringify([f.runs.map((r) => [r.text, r.advance, r.pieces, r.features]), f.gaps, f.start, f.xScale]);
    const overflowed = a.just.stoppedAt >= 0 && a.just.stoppedAt < PASSES.length;
    if (draw(a) === draw(b)) same++;
    else {
      changed++;
      assert.ok(overflowed, `${v.rawi} p${v.page}:${l.n} changed with no overflowing step`);
    }
    if (!overflowed) assert.equal(draw(b), draw(a), `${v.rawi} p${v.page}:${l.n}`);
  }
  assert.ok(changed > 0);
  t.diagnostic(`${changed} sample lines changed, ${same} the same`);
});

test("passOrder: the default keeps applyExperimentalJust's order; experimental2 is DigitalKhatt's newer one", () => {
  assert.equal(DEFAULT_JUSTIFY.passOrder, undefined);
  assert.equal(passesFor(DEFAULT_JUSTIFY), PASSES);
  const e2 = { ...DEFAULT_JUSTIFY, passOrder: "experimental2" as const };
  assert.equal(passesFor(e2), PASSES2);
  // FeatureJustifier.cpp applyExperimental2Just: 20 passes, the bāʾ pair from the start first, the kāf 4th
  assert.equal(PASSES2.length, 20);
  assert.deepEqual(PASSES2.slice(0, 4).map((p) => p[1]), ["BehFirst", "بتثكن", "FinaAscendant", "Kaf"]);
  assert.equal(PASSES.findIndex((p) => p[1] === "Kaf"), 5);
  // Ḥafṣ p69:1: the kāf of كفروا (the line's last word) is drawn long (cv03) by the new order only, as the print has
  // it (build/print_sheets/justify/order/); the old order stretches it elsewhere
  const space = shaper.shapeWord(" ").advance;
  const v = loadView("hafs", 69), l = v.lines.find((x): x is Text => x.type === "text" && x.n === 1)!;
  const fit = (o: JustifyOptions) => {
    const runs = lineRuns(shaper, l);
    return justify(runs, { shaper, space, target: DEFAULT_TEXT_WIDTH, naturalWidth: naturalWidth(runs, space), centred: false, type: "text", page: 69, line: l }, o);
  };
  const kaf = (f: ReturnType<typeof fit>) => (f.runs.at(-1)!.features ?? []).some((x) => x.tag === "cv03");
  assert.equal(kaf(fit(DEFAULT_JUSTIFY)), false);
  assert.equal(kaf(fit(e2)), true);
  assert.ok(Math.abs(fit(e2).runs.reduce((a, r) => a + r.advance, 0) + fit(e2).gaps.reduce((a, g) => a + g, 0) - DEFAULT_TEXT_WIDTH) < 0.5);
});
