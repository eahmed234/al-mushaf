/** The sūrah header: all 114 names inside the cartouche, drawn over it and in its middle. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { loadShaper, loadView } from "../scripts/node.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH } from "../src/justify.ts";
import { layoutPage, type DrawList, type PageView } from "../src/layout.ts";
import { toSVG } from "../src/paint.ts";
import { readerGeometry } from "../src/setting.ts";
import { SLICE_STYLE, type Style } from "../src/style.ts";

const shaper = await loadShaper();
const geometry = readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH);
const draw = (v: PageView, style: Style = SLICE_STYLE) => layoutPage(shaper, v, { style: { ...style, lineNumbers: null }, geometry, marks: false, legend: false });

/** The least room between a name's ink and the cartouche's rule, px. */
const CLEAR = 3;

/** Each header's cartouche and the ink of its name, page px, and what is wrong with them. */
function faults(dl: DrawList): { n: number; bad: string[] } {
  const bad: string[] = [], boxes = dl.decorations.filter((d) => d.kind === "poly" && d.under);
  for (const d of boxes) {
    if (d.kind !== "poly") continue;
    const xs = d.points.map((p) => p[0]), ys = d.points.map((p) => p[1]);
    const [l, r, t, b] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)], tip = (b - t) / 2 * 1.5;
    let [x0, x1, y0, y1] = [Infinity, -Infinity, Infinity, -Infinity];
    for (const g of dl.glyphs) {
      if (g.slot || g.y < t || g.y > b + (b - t) / 2) continue;
      const [a, lo, c, hi] = shaper.inkBounds(g.g);
      if (a === c) continue;
      x0 = Math.min(x0, g.x + a * g.scale); x1 = Math.max(x1, g.x + c * g.scale); y0 = Math.min(y0, g.y - hi * g.scale); y1 = Math.max(y1, g.y - lo * g.scale);
    }
    if (x0 === Infinity) { bad.push("no name"); continue; }
    if (x0 < l + tip || x1 > r - tip) bad.push(`wide: ${(x1 - x0).toFixed(0)} in ${(r - l - 2 * tip).toFixed(0)}`);
    if (y0 < t + CLEAR || y1 > b - CLEAR) bad.push(`tall: ${y0.toFixed(1)}-${y1.toFixed(1)} in ${t.toFixed(1)}-${b.toFixed(1)}`);
    if (Math.abs((x0 + x1) / 2 - (l + r) / 2) > 6 || Math.abs((y0 + y1) / 2 - (t + b) / 2) > 1) bad.push("off the middle");
  }
  return { n: boxes.length, bad };
}

test("all 114 names stand inside the cartouche, in its middle", () => {
  let n = 0;
  const pages: PageView[] = [];
  for (let p = 1; p <= 604; p++) {
    const v = loadView("hafs", p);
    if (!v.lines.some((l) => l.type === "surah_header")) continue;
    pages.push(v);
    const f = faults(draw(v));
    n += f.n;
    assert.deepEqual(f.bad, [], `p${p}`);
  }
  assert.equal(n, 114);
  // broken inputs: a narrow cartouche, a name too large for it
  const S = SLICE_STYLE.header;
  assert.ok(pages.some((v) => faults(draw(v, { ...SLICE_STYLE, header: { ...S, cartouche: 0.12 } })).bad.length));
  assert.ok(pages.some((v) => faults(draw(v, { ...SLICE_STYLE, header: { ...S, nameScale: 1.8 } })).bad.length));
});

test("the cartouche is painted under the name", () => {
  const dl = draw(loadView("hafs", 106));
  const before = (l: DrawList) => { const s = toSVG(l, shaper); return s.lastIndexOf("<polygon", s.indexOf("<use")) >= 0; };
  assert.ok(before(dl));
  // broken input: the cartouche among what is painted over the words
  assert.ok(!before({ ...dl, decorations: dl.decorations.map((d) => (d.kind === "poly" ? { ...d, under: false } : d)) }));
});
