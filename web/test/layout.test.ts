/** Layout invariants over every exported page view, and line widths against render/slice.py's measures. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { layoutPage, lineRuns, naturalWidth, pieces, sliceGeometry, type PageView } from "../src/layout.ts";
import { toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView, SLICE, viewFiles } from "../scripts/node.ts";

const shaper = await loadShaper();
const views: PageView[] = viewFiles().map(({ rawi, page }) => loadView(rawi, page));
const geom = sliceGeometry(0.05, shaper.upem);

test("every word item yields glyphs; every cp mark range colours a glyph", (t) => {
  let words = 0, ranges = 0;
  for (const v of views) {
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
    assert.deepEqual(dl.warnings, [], `${v.rawi} p${v.page}`);
    const bySlot = new Map<string, number>();
    for (const g of dl.glyphs) if (g.slot) bySlot.set(g.slot, (bySlot.get(g.slot) ?? 0) + 1);
    const rules = new Map(v.rules.map((r) => [r.id, r]));
    for (const ln of v.lines) for (const it of ln.items) {
      if (it.t !== "word") continue;
      words++;
      assert.ok((bySlot.get(it.slot) ?? 0) > 0, `${v.rawi} p${v.page} ${it.slot} has no glyphs`);
      for (const m of it.marks ?? []) {
        for (const [a, b] of m.cp) {
          ranges++;
          // the glyphs of this word whose cluster is in [a, b)
          const run = lineRuns(shaper, { ...ln, items: [it] })[0];
          assert.ok(run.pieces.some((p) => p.ch >= a && p.ch < b),
            `${v.rawi} p${v.page} ${it.slot} rule ${m.rule} [${a},${b}) colours no glyph`);
          if (rules.get(m.rule)!.differs) {
            assert.ok(dl.glyphs.some((g) => g.slot === it.slot && g.rule === m.rule), `${v.rawi} ${it.slot} rule ${m.rule} not drawn`);
          }
        }
      }
    }
  }
  t.diagnostic(`${views.length} views, ${words} word items, ${ranges} mark ranges`);
});

test("rules that differ and aren't placed get a bar; farsh words a dashed bar; marks off draws neither", () => {
  for (const v of views) {
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
    const want = v.rules.filter((r) => r.differs && !r.placed && !r.off_page).length;
    const bars = dl.decorations.filter((d) => d.kind === "bar");
    assert.equal(bars.filter((b) => b.kind === "bar" && !b.dash).length, want, `${v.rawi} p${v.page} rule bars`);
    const farsh = v.lines.flatMap((l) => l.items).filter((i) => i.t === "word" && i.farsh).length;
    assert.equal(bars.filter((b) => b.kind === "bar" && b.dash).length, farsh, `${v.rawi} p${v.page} farsh bars`);
    const off = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, marks: false });
    assert.equal(off.decorations.filter((d) => d.kind !== "label" || d.size !== SLICE_STYLE.lineNumbers!.size).length, 0);
    assert.ok(off.glyphs.every((g) => g.colour === SLICE_STYLE.ink && g.rule === undefined));
    assert.equal(off.glyphs.length, dl.glyphs.length);
  }
});

const measures = join(SLICE, "measures_p019.json");
test("line natural widths equal render/slice.py's (Ḥafṣ, Warsh, al-Sūsī, page 19)", { skip: !existsSync(measures) && "no measures_p019.json" }, (t) => {
  const m = JSON.parse(readFileSync(measures, "utf8"));
  const sp = shaper.shapeWord(" ").advance;
  for (const rawi of ["hafs", "warsh", "susi"]) {
    const v = loadView(rawi, 19);
    const got = v.lines.map((l) => naturalWidth(lineRuns(shaper, l), sp));
    assert.deepEqual(got.map((w) => Math.round(w * 1000) / 1000), m.widths[rawi], rawi);
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
    assert.deepEqual(dl.lines.map((l) => l.naturalWidth), got);
  }
  t.diagnostic("widths_all_p019.json carries only ratios (max/min/over_widest_hafs per rāwī), not widths: not compared");
});

test("tas-hīl dot letter: placed as checks/sheets/render.py (values from uharfbuzz + fontTools)", (t) => {
  let seen = 0;
  for (const rawi of ["ibn_wardan", "ibn_jammaz"]) {
    const v = loadView(rawi, 19);
    const it = v.lines.flatMap((l) => l.items).find((i) => i.t === "word" && i.slot === "2:122:2");
    assert.ok(it && it.t === "word" && it.text && it.text.includes("۬"), `${rawi} 2:122:2 has the dot letter`);
    const ref = JSON.parse(readFileSync(new URL("./dot_reference.json", import.meta.url), "utf8"));
    const r = ref[it.text!];
    assert.ok(r, "reference for this text (test/dot_reference.json, made by test/dot_reference.py)");
    const got = pieces(shaper, it.text!);
    assert.ok(Math.abs(got.advance - r.advance) < 1e-6, `advance ${got.advance} vs ${r.advance}`);
    assert.equal(got.pieces.length, r.pieces.length);
    got.pieces.forEach((p, k) => {
      const [g, x, y, sc, ch, cl] = r.pieces[k];
      assert.deepEqual([p.g, p.ch, p.letter, p.scale], [g, ch, cl, sc], `piece ${k}`);
      assert.ok(Math.abs(p.x - x) < 1e-6 && Math.abs(p.y - y) < 1e-6, `piece ${k} at ${p.x},${p.y} vs ${x},${y}`);
    });
    seen++;
  }
  t.diagnostic(`${seen} words`);
});

test("SVG paints every glyph", () => {
  const v = loadView("warsh", 19);
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
  const svg = toSVG(dl, shaper);
  const drawn = dl.glyphs.filter((g) => shaper.glyphPath(g.g)).length;
  assert.equal(svg.split("<use ").length - 1, drawn);
});
