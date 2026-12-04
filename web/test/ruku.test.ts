/** The rukūʿ marks (page view schema 4 `ruku`, LayoutOptions.ruku, Geometry.outer): the text's draw list is the same
 *  with the marks on and off; the marks sit where the print puts them; marks on one line or neighbouring lines never
 *  meet. The whole export: `node scripts/ruku_proof.ts`. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { join } from "node:path";
import { layoutPage, outerSide, type Item, type PageView, type ViewLine } from "../src/layout.ts";
import { madinaGeometry } from "../src/justify.ts";
import { toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { decodeHash, encodeHash } from "../src/options.ts";
import { loadShaper, loadView, VIEWS } from "../scripts/node.ts";
import { emptyResult, OUTER, proveView } from "../scripts/ruku_proof.ts";

const shaper = await loadShaper();
const has = (rawi: string, page: number) => existsSync(join(VIEWS, `${rawi}_p${String(page).padStart(3, "0")}.json`));
const geom = (outer = OUTER) => ({ ...madinaGeometry(1040, shaper.upem), outer });
const textLines = (v: PageView) => v.lines.filter((l): l is Extract<ViewLine, { type: "text" }> => l.type === "text");

test("on and off draw the same text; every mark placed, inside its column and line box, none overlapping", () => {
  const res = emptyResult();
  // 2:39 and 2:46 (p7), al-Fātiḥah (p1), juzʾ 30 (p601-604: three marks a page), a page with none (p2)
  for (const rawi of ["hafs", "warsh", "susi", "khallad"]) {
    for (const page of [1, 2, 7, 601, 602, 603, 604]) if (has(rawi, page)) proveView(shaper, loadView(rawi, page), res);
  }
  assert.deepEqual(res.failures, []);
  assert.ok(res.views >= 14 && res.marks >= 20, `${res.views} views, ${res.marks} marks`);
});

test("the view's ruku is the same for every rāwī of a page and holds the print's numbers", () => {
  const h = loadView("hafs", 7), w = loadView("warsh", 7);
  assert.equal(h.schema, 5);
  assert.deepEqual(h.ruku, w.ruku);
  assert.deepEqual(h.ruku!.marks["2:46:8"], { in_surah: 5, ayat: 7, in_juz: 5 });
  assert.deepEqual(loadView("hafs", 1).ruku!.marks["1:7:9"], { in_surah: 1, ayat: 7, in_juz: null });
  assert.deepEqual(loadView("hafs", 2).ruku!.marks, {});
});

test("outer margin: right on an odd page, left on an even one; zero-width when off", () => {
  assert.equal(outerSide(7), "right");
  assert.equal(outerSide(8), "left");
  const odd = layoutPage(shaper, loadView("hafs", 7), { style: SLICE_STYLE, geometry: geom(), ruku: true });
  assert.equal(odd.x0, 0);
  assert.equal(odd.width, 1040 + OUTER);
  for (const r of odd.ruku) assert.ok(r.box.x0 >= 1040, `${r.slot} in the right margin`);
  const v = loadView("hafs", 604);
  const even = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(), ruku: true });
  assert.equal(even.x0, -OUTER);
  for (const r of even.ruku) assert.ok(r.box.x1 <= 0, `${r.slot} in the left margin`);
  assert.match(toSVG(even, shaper), new RegExp(`viewBox="${-OUTER} 0 ${1040 + OUTER} `));
  const off = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(0) });
  assert.equal(off.x0, 0);
  assert.equal(off.width, 1040);
  assert.deepEqual(off.ruku, []);
  assert.ok(!off.glyphs.some((g) => g.mark === "ruku"));
});

test("the small ع sits over the āyah end after the word, above its ink", () => {
  const v = loadView("hafs", 7);
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(), ruku: true });
  const r = dl.ruku.find((x) => x.slot === "2:46:8")!;
  assert.equal(r.over, "ayah");
  assert.equal(r.line, 12);
  const ln = dl.lines.find((l) => l.n === 12)!;
  const ain = shaper.shapeWord("ع").glyphs[0].g;
  // the first rukūʿ glyphs after the text's: the small ع of each mark, in the view's order, then the stacks
  const small = dl.glyphs.filter((g) => g.mark === "ruku" && g.g === ain && g.scale < dl.scale * 0.5);
  assert.equal(small.length, 2);
  const s = small[1];
  assert.ok(s.y < ln.y, "above the baseline");
  assert.ok(s.x >= ln.x0 - 1 && s.x <= ln.x1, "within the line");
});

test("where the rāwī's count has no āyah end at the mark, the small ع stands over the word's end", () => {
  // no rāwī's count lacks an end at a rukūʿ today (render.ruku_marks report): a view with the āyah end taken out
  const v = structuredClone(loadView("hafs", 7));
  for (const l of textLines(v)) l.items = l.items.filter((it: Item) => !(it.t === "ayah" && it.slot === "2:46:8"));
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(), ruku: true });
  const r = dl.ruku.find((x) => x.slot === "2:46:8")!;
  assert.equal(r.over, "end");
  assert.equal(r.line, 12);
  const word = dl.words.find((w) => w.slot === "2:46:8")!;
  const ain = shaper.shapeWord("ع").glyphs[0].g;
  const small = dl.glyphs.filter((g) => g.mark === "ruku" && g.g === ain && g.scale < dl.scale * 0.5);
  const s = small[small.length - 1];
  const [bx0, , bx1] = shaper.inkBounds(ain);
  const cx = s.x + ((bx0 + bx1) / 2) * s.scale;
  assert.ok(cx >= word.x0 && cx <= word.x0 + (word.x1 - word.x0) / 2, "over the word's left (last) half");
  // the text itself is still drawn as without the marks
  const off = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(0) });
  assert.deepEqual(off.glyphs, dl.glyphs.slice(0, off.glyphs.length));
});

test("two marks on one line stand side by side; marks on neighbouring lines stay in their line boxes", () => {
  const v = structuredClone(loadView("hafs", 7));
  const l12 = textLines(v).find((l) => l.n === 12)!, l13 = textLines(v).find((l) => l.n === 13)!;
  const w12 = l12.items.filter((it) => it.t === "word").map((it) => it.slot);
  const w13 = l13.items.filter((it) => it.t === "word").map((it) => it.slot);
  v.ruku!.marks[w12[0]] = { in_surah: 12, ayat: 30, in_juz: 17 };
  v.ruku!.marks[w13[1]] = { in_surah: 40, ayat: 11, in_juz: null };
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(), ruku: true });
  const on12 = dl.ruku.filter((r) => r.line === 12);
  assert.equal(on12.length, 2);
  const [a, b] = on12.map((r) => r.box);
  assert.ok(a.x1 <= b.x0 || b.x1 <= a.x0, "side by side");
  const G = geom();
  for (const r of dl.ruku) {
    const li = v.lines.findIndex((l) => l.n === r.line);
    assert.ok(r.box.y0 >= G.top + li * G.lineHeight && r.box.y1 <= G.top + (li + 1) * G.lineHeight, `${r.slot} in its line box`);
    assert.ok(r.box.x0 >= 1040 && r.box.x1 <= 1040 + OUTER, `${r.slot} in the column`);
  }
  // the reading order runs from the text outwards: the first word's mark (right of the line) nearest the text
  const first = on12.find((r) => r.slot === w12[0])!;
  const second = on12.find((r) => r.slot !== w12[0])!;
  assert.ok(second.box.x0 >= first.box.x1, "the later mark further out");
});

test("al-Fātiḥah's stack has no number below (in_juz null)", () => {
  const v = loadView("hafs", 1);
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(), ruku: true });
  const ain = shaper.shapeWord("ع").glyphs[0].g;
  const stack = dl.glyphs.filter((g) => g.mark === "ruku" && !(g.g === ain && g.scale < dl.scale * 0.5));
  // the ع, ١ above, ٧ inside: three glyphs
  assert.equal(stack.length, 3);
  const big = stack.find((g) => g.g === ain)!;
  const bottom = (g: typeof big) => g.y - shaper.inkBounds(g.g)[1] * g.scale;   // ink bottom, px (y down)
  assert.ok(stack.every((g) => g === big || bottom(g) < bottom(big)), "nothing below the ع");
});

test("the option is kept in the URL hash", () => {
  const h = encodeHash({ rawi: "warsh", page: 7, choice: {}, ruku: true }, () => undefined);
  assert.match(h, /ruku=1/);
  assert.equal(decodeHash(h, () => undefined).ruku, true);
  assert.equal(decodeHash(encodeHash({ rawi: "warsh", page: 7, choice: {} }, () => undefined), () => undefined).ruku, undefined);
});
