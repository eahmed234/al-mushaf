/** The sūrah header: all 114 names inside the cartouche, drawn over it and in its middle; and where the print has the basmalah in
 *  the header, the two of them, each in its own. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { loadIndopak, loadShaper, loadView, REPO } from "../scripts/node.ts";
import { inIndopak } from "./dressed.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH, textWidthOf } from "../src/justify.ts";
import { layoutPage, type DrawList, type PageView } from "../src/layout.ts";
import { toSVG } from "../src/paint.ts";
import { readerGeometry } from "../src/setting.ts";
import { SLICE_STYLE, type Style } from "../src/style.ts";

const shaper = await loadShaper();
const geometry = readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH);
const draw = (v: PageView, style: Style = SLICE_STYLE) => layoutPage(shaper, v, { style: { ...style, lineNumbers: null }, geometry, marks: false, legend: false });

/** The least room between the ink and the cartouche's rule, px. */
const CLEAR = 3;

/** Each header's cartouches and the ink of the words in them, page px, and what is wrong with them. `empty`: how many have none
 *  (the star's, beside a header's basmalah). */
function faults(dl: DrawList, ink: Pick<typeof shaper, "inkBounds"> = shaper, empty = 0): { n: number; bad: string[] } {
  const bad: string[] = [], boxes = dl.decorations.filter((d) => d.kind === "poly" && d.under);
  let none = 0;
  for (const d of boxes) {
    if (d.kind !== "poly") continue;
    const xs = d.points.map((p) => p[0]), ys = d.points.map((p) => p[1]);
    const [l, r, t, b] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    // where its sides are straight: between its drawn-in ends
    const flat = d.points.filter((p) => p[1] < t + 0.01).map((p) => p[0]), [l1, r1] = [Math.min(...flat), Math.max(...flat)];
    let [x0, x1, y0, y1] = [Infinity, -Infinity, Infinity, -Infinity];
    for (const g of dl.glyphs) {
      if (g.slot || g.y < t || g.y > b + (b - t) / 2) continue;
      const [a, lo, c, hi] = ink.inkBounds(g.g), at = g.x + (a + c) / 2 * g.scale;
      if (a === c || at < l || at > r) continue;
      x0 = Math.min(x0, g.x + a * g.scale); x1 = Math.max(x1, g.x + c * g.scale); y0 = Math.min(y0, g.y - hi * g.scale); y1 = Math.max(y1, g.y - lo * g.scale);
    }
    if (x0 === Infinity) { if (++none > empty) bad.push("no name"); continue; }
    if (x0 < l1 || x1 > r1) bad.push(`wide: ${(x1 - x0).toFixed(0)} in ${(r1 - l1).toFixed(0)}`);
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

const VIEWS16 = join(REPO, "build/indopak16/page/indopak16");
for (const script of ["madinah", "indopak"] as const)
  test(`the 80 headers of the 16 lines with the basmalah in them (${script}): it and the name, each in the middle of its cartouche`, { skip: !existsSync(VIEWS16) && "no pages of 16 lines: ./mushaf build" }, async (t) => {
    const sh = script === "madinah" ? shaper : await loadIndopak(), geometry = readerGeometry(sh.upem, textWidthOf("indopak16"), LINE_PITCH);
    const view = (p: number): PageView => {
      const v = JSON.parse(readFileSync(join(VIEWS16, `hafs_p${String(p).padStart(3, "0")}.json`), "utf8")) as PageView, own = script === "madinah" ? v : inIndopak(v, "indopak16");
      return { ...own, lines: own.lines.filter((l) => l.type === "surah_header" && l.text !== undefined) };   // (its headers alone)
    };
    const set = (v: PageView, header: Partial<Style["header"]> = {}) =>
      faults(layoutPage(sh, v, { style: { ...SLICE_STYLE, header: { ...SLICE_STYLE.header, ...header }, lineNumbers: null }, geometry, marks: false, legend: false }), sh, v.lines.length);
    let n = 0;
    const pages: PageView[] = [], S = SLICE_STYLE.header.shared, bad: string[] = [];
    for (let p = 2; p <= 549; p++) {
      const v = view(p);
      if (!v.lines.length) continue;
      pages.push(v);
      const f = set(v);
      assert.equal(f.n, 3 * v.lines.length, `p${p}: three cartouches a header`);
      n += v.lines.length;
      bad.push(...f.bad.map((x) => `p${p} ${x}`));
    }
    t.diagnostic(`${n} headers`);
    assert.deepEqual(bad, []);
    assert.equal(n, 80);
    // broken inputs: the name or the basmalah too large, and a header that has lost its basmalah's words
    for (const shared of [{ ...S, nameScale: 1.1 }, { ...S, textScale: 1.3 }]) assert.ok(pages.some((v) => set(v, { shared }).bad.length));
    assert.ok(set({ ...pages[0], lines: pages[0].lines.map((l) => ({ ...l, text: " " }) as typeof l) }).bad.includes("no name"));
  });

test("the cartouche is painted under the name", () => {
  const dl = draw(loadView("hafs", 106));
  const before = (l: DrawList) => { const s = toSVG(l, shaper); return s.lastIndexOf("<polygon", s.indexOf("<use")) >= 0; };
  assert.ok(before(dl));
  // broken input: the cartouche among what is painted over the words
  assert.ok(!before({ ...dl, decorations: dl.decorations.map((d) => (d.kind === "poly" ? { ...d, under: false } : d)) }));
});
