/** The quarters of the juzʾ as the Indo-Pak print has them (src/juzquarters.ts): the table built from the data file, which part a
 *  page is in, the running head, Go to's list, the words in the margin (src/layout.ts `quarterWords`) and the page without its ḥizb
 *  signs; the margin words' outlines (src/margin_words.ts), their size and side. Each with an input it must refuse. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { buildJuzQuarters, juzStartPages, marginWords, PARTS, partHead, partList, partOn, withoutHizb, wordsBefore } from "../src/juzquarters.ts";
import { layoutPage, QUARTER, quarterColumnFor, type DrawList, type Geometry, type PageView } from "../src/layout.ts";
import { LINE_PITCH, madinaGeometry, textWidthOf } from "../src/justify.ts";
import { MARGIN_WORDS } from "../src/margin_words.ts";
import { outlinePolys, pathCommands } from "../src/outline.ts";
import { AMIRI_BOLD, marginOutlines } from "../scripts/margin_words.ts";
import { readerGeometry } from "../src/setting.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { arDigits } from "../src/i18n.ts";
import { loadIndopak, loadShaper, loadView, REPO, VIEW_HOW, VIEWS } from "../scripts/node.ts";

type Mark = { juz: number; mark: string; at: string };
const data = JSON.parse(readFileSync(join(REPO, "data/layout/juz_quarters_indopak13.json"), "utf8")) as { words: Record<string, string>; marks: Mark[] };
// (stand-ins for the build's: the word before each place, and a page of five for every part)
const before = new Map(data.marks.map((m) => { const [s, a] = m.at.split(":").map(Number); return [m.at, a > 1 ? `${s}:${a - 1}:9` : `${s - 1}:200:9`]; }));
const nth = new Map(data.marks.map((m, i) => [m.at, i]));
const pageOf = (s: number, a: number) => (nth.has(`${s}:${a}`) ? 3 + nth.get(`${s}:${a}`)! * 5 : null);
/** The pages' first words: each part's own on its page. */
const firsts = data.marks.map((m, i) => ({ page: 3 + i * 5, ref: `${m.at}:1-${m.at}:9` }));
const allPages = [{ page: 2, ref: "1:1:1-1:7:9" }, ...firsts.flatMap((f) => [f, ...[1, 2, 3, 4].map((k) => ({ page: f.page + k, ref: f.ref }))])];
const build = (d: unknown = data, pages = allPages) => buildJuzQuarters(d, before, pageOf, pages);
const changed = (f: (marks: Mark[]) => void) => { const d = structuredClone(data); f(d.marks); return d; };

test("the table: 30 juzʾ of four parts in order, by the print's words; anything else is refused", () => {
  const q = build();
  assert.deepEqual(q.words, ["juz", "rub", "nisf", "thalatha"].map((k) => data.words[k]));
  assert.deepEqual([q.slots.length, q.before.length, q.pages.length, juzStartPages(q).length], [120, 120, 120, 30]);
  assert.deepEqual([q.slots[1], q.pages[1], juzStartPages(q)[1]], ["2:47:1", 8, 23]);
  // al-Fātiḥah's page is in no juzʾ by this print: its first begins at 2:1
  assert.deepEqual([q.juz[0], q.juz[1], q.juz[2], q.juz.at(-1)], [null, null, 1, 30]);
  assert.throws(() => build(changed((m) => [m[5].at, m[6].at] = [m[6].at, m[5].at])), /is not after/, "a mark out of order");
  assert.throws(() => build(changed((m) => m.splice(6, 1))), /119 marks/, "a juzʾ with three parts");
  assert.throws(() => build(changed((m) => m.splice(6, 1, { ...m[7] }))), /mark 7 .*thalatha/, "a part twice");
  assert.throws(() => build(changed((m) => (m[9].at = "2:999"))), /no āyah 2:999/);
  assert.throws(() => build({ ...data, words: { ...data.words, nisf: "" } }), /no word for nisf/);
  assert.throws(() => build(data, allPages.slice(0, -40)), /the last page is in juzʾ/);
});

test("the word before each āyah, from Ḥafṣ's āyah ends", { skip: !existsSync(VIEWS) && VIEW_HOW }, () => {
  const got = wordsBefore([1, 2, 7].map((p) => [p, loadView("hafs", p)]));
  assert.deepEqual([got.get("2:1"), got.get("2:47"), got.get("1:1")], ["1:7:9", "2:46:8", undefined]);
  // broken input: pages with no āyah end give nothing
  assert.equal(wordsBefore([[1, { lines: [] }]]).size, 0);
});

test("which part a page is in, and what the running head says of it", () => {
  const q = build(), ar = q.words;
  assert.deepEqual(partOn(q, 8), { i: 1, juz: 1, part: 1, begins: true });
  assert.deepEqual(partOn(q, 9), { i: 1, juz: 1, part: 1, begins: false });
  assert.equal(partOn(q, 2), null);
  assert.equal(partHead(q, 3, 1, arDigits), `${ar[0]} ١`);
  assert.equal(partHead(q, 9, 1, arDigits), `${ar[0]} ١ · ${ar[1]}`);
  assert.equal(partHead(q, 14, 1, arDigits), `${ar[0]} ١ · ${ar[2]}`);
  assert.equal(partHead(q, 19, 1, arDigits), `${ar[0]} ١ · ${ar[3]}`);
  // a juzʾ that begins further down the page is named beside the one the page begins in
  assert.equal(partHead(q, 23, 1, arDigits), `${ar[0]} ١ · ${ar[0]} ٢`);
  assert.equal(partHead(q, 24, 2, arDigits), `${ar[0]} ٢`);
  // broken input: a page before the first juzʾ says nothing
  assert.equal(partHead(q, 2, null, arDigits), "");
});

test("Go to lists a juzʾ's four parts, the one the page is in marked", () => {
  const q = build(), list = partList(q, 2, 29);
  assert.deepEqual(list.map((x) => [x.word, x.page]), q.words.map((w, k) => [w, 23 + k * 5]));
  assert.deepEqual(list.map((x) => x.current), [false, true, false, false]);
  assert.equal(list[1].slot, q.slots[5]);
  // broken input: a page of another juzʾ marks none
  assert.ok(partList(q, 3, 29).every((x) => !x.current));
});

const shaper = await loadShaper();
const has = existsSync(VIEWS);
const G = madinaGeometry(1040, shaper.upem), RUKU = 56, COL = quarterColumnFor(G.fontSize, G.marginRight);
const geom = (col: number, ruku = 0, more: Partial<Geometry> = {}): Geometry => ({ ...G, outer: col + ruku, quarterCol: col, ...more });
const WORD = data.words.rub, words = marginWords({ words: ["", WORD, "", ""], before: ["1:1:1", "2:46:8"] });
const numbers = (d: DrawList) => d.glyphs.find((g) => g.mark === "quarter")!.path!.match(/-?[\d.]+/g)!.map(Number);
/** What is wrong with where a page's quarter words stand, or null: on the print's side (the right of an even page, the left of
 *  an odd one), in the margin (its column and the near half of the page's white), clear of the text column. */
function placeFault(d: DrawList, page: number, g: Geometry): string | null {
  const col = g.quarterCol ?? 0;
  for (const { box } of d.quarters) {
    const right = box.x0 > g.width / 2;
    if (right !== (page % 2 === 0)) return `on the ${right ? "right" : "left"} of page ${page}`;
    if (right ? box.x0 < g.width - g.marginRight / 2 : box.x1 > g.marginLeft / 2) return "over the text column";
    if (right ? box.x1 > g.width + col + (d.x0 < 0 ? 0 : (g.outer ?? 0) - col) : box.x0 < d.x0) return "off the page";
  }
  return null;
}

/** A word's first letter, the alif at the right end of its outline. */
const alifOf = (d: string) => outlinePolys(pathCommands(d)).reduce((a, b) => (Math.max(...b.map((p) => p[0])) > Math.max(...a.map((p) => p[0])) ? b : a));
/** The width of its stem, half-way up (font units). */
function stem(d: string): number {
  const P = alifOf(d);
  const ys = P.map((p) => p[1]), y = (Math.min(...ys) + Math.max(...ys)) / 2;
  const xs = P.flatMap(([ax, ay], i) => { const [bx, by] = P[(i + 1) % P.length]; return (ay > y) === (by > y) ? [] : [ax + (bx - ax) * (y - ay) / (by - ay)]; }).sort((a, b) => a - b);
  return xs.at(-1)! - xs.at(-2)!;
}

test("the margin's words are the data's, their stroke as heavy as the text's", async () => {
  assert.deepEqual(Object.keys(MARGIN_WORDS), PARTS.slice(1).map((p) => data.words[p]));
  const ip = await loadIndopak(), alif = ip.glyphCommands(ip.glyphOf(0x0627)!);
  const text = stem(alif.map((c) => c.type + c.values.join(" ")).join("")) * G.fontSize / ip.upem;   // (px, the Indo-Pak text's alif)
  const heavy = (d: string) => stem(d) * G.fontSize * QUARTER.em / 1000 >= 0.9 * text;
  for (const [word, d] of Object.entries(MARGIN_WORDS)) assert.ok(heavy(d), `${word}: a stem of ${stem(d).toFixed(0)} units`);
  // broken input: a stem as Amiri's regular draws its alif, 60 units
  assert.ok(!heavy("M0 0L60 0L60 700L0 700Z"));
  // nothing floats over the alif, as a dagger alif would (broken input: a stroke there)
  const floats = (d: string) => {
    const top = Math.max(...alifOf(d).map((p) => p[1]));
    return outlinePolys(pathCommands(d)).some((p) => Math.min(...p.map((q) => q[1])) > top);
  };
  const thalatha = MARGIN_WORDS[data.words.thalatha];
  assert.ok(!floats(thalatha));
  assert.ok(floats(`${thalatha}M500 900L560 900L560 1100Z`));
});

const noBold = !existsSync(AMIRI_BOLD.path) && `no ${AMIRI_BOLD.path} (scripts/margin_words.ts)`;
test("the outlines are Amiri Bold's of the words, none drawn out, الثلٰثة without its dagger alif", { skip: noBold }, async () => {
  assert.deepEqual(await marginOutlines(AMIRI_BOLD.path), { ...MARGIN_WORDS }, "node scripts/margin_words.ts");
  // broken input: another file of the font
  await assert.rejects(marginOutlines(join(REPO, "web/src/fonts/amiri.woff2")), /is not Amiri Bold/);
});

test("the margin: the word sideways beside its line, on the print's side, the text as it was", { skip: !has && VIEW_HOW }, () => {
  assert.deepEqual([...words], [["2:46:8", WORD]]);   // (a juzʾ's own word is not written)
  const v = loadView("hafs", 7);
  const plain = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(0) });
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(COL), quarterWords: words });
  assert.deepEqual(dl.warnings, []);
  assert.deepEqual(dl.glyphs.filter((g) => g.mark !== "quarter"), plain.glyphs);
  const [q] = dl.quarters, line = v.lines.findIndex((l) => l.type === "text" && l.items.some((it) => it.slot === "2:46:8"));
  assert.deepEqual([dl.quarters.length, q.slot, q.line, q.word], [1, "2:46:8", line + 1, WORD]);
  assert.equal(placeFault(dl, 7, geom(COL)), null);
  assert.ok(dl.x0 === -COL && dl.width === G.width + COL);
  assert.ok(q.box.y0 >= G.top + line * G.lineHeight && q.box.y1 <= G.top + (line + 1) * G.lineHeight, "in its line");
  assert.ok(q.box.y1 - q.box.y0 > q.box.x1 - q.box.x0, "sideways");
  // on an even page it is on the right, turned the other way, so that its letters' tops are still towards the text
  const even = layoutPage(shaper, { ...v, page: 8 }, { style: SLICE_STYLE, geometry: geom(COL), quarterWords: words });
  assert.equal(placeFault(even, 8, geom(COL)), null);
  assert.equal(even.x0, 0);
  assert.deepEqual(numbers(even), numbers(dl).map((n) => (n ? -n : n)));
  // broken inputs: the Madinah margin's side, a column over the text, no column, and a word with no outline
  const old = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(COL, 0, { outerOn: "right" }), quarterWords: words });
  assert.equal(placeFault(old, 7, geom(COL)), "on the right of page 7");
  const inText = { ...dl, quarters: dl.quarters.map((w) => ({ ...w, box: { ...w.box, x0: w.box.x0 + COL, x1: w.box.x1 + COL } })) };
  assert.equal(placeFault(inText, 7, geom(COL)), "over the text column");
  assert.match(layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(0), quarterWords: words }).warnings.join(), /quarter after 2:46:8: no margin/);
  assert.match(layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(COL), quarterWords: new Map([["2:46:8", data.words.juz]]) }).warnings.join(), /no outline of/);
  // a page without the word has the same margin, and nothing in it
  const other = loadView("hafs", 2), bare = layoutPage(shaper, other, { style: SLICE_STYLE, geometry: geom(COL), quarterWords: words });
  assert.deepEqual([bare.quarters, bare.warnings, bare.x0, bare.width], [[], [], 0, G.width + COL]);
});

test("one size for every word, the text's on every layout: a shorter word is shorter", { skip: !has && VIEW_HOW }, () => {
  const v = loadView("hafs", 7);
  const drawn = (g: Geometry, col: number, word: string) => layoutPage(shaper, v, { style: SLICE_STYLE, geometry: { ...g, outer: col, quarterCol: col }, quarterWords: new Map([["2:46:8", word]]) });
  for (const [layout, column] of [["madinah15", 55], ["indopak13", 68], ["indopak15", 55], ["indopak16", 53]] as const) {
    const g = readerGeometry(shaper.upem, textWidthOf(layout), LINE_PITCH), col = quarterColumnFor(g.fontSize, g.marginRight);
    assert.equal(col, column, layout);
    const long = PARTS.slice(1).map((p) => {
      const d = drawn(g, col, data.words[p]), { box } = d.quarters[0];
      // (none made smaller to fit, none scaled up to fill its line)
      assert.equal(d.glyphs.find((q) => q.mark === "quarter")!.scale, g.fontSize * QUARTER.em / 1000, `${layout} ${p}`);
      return (box.y1 - box.y0) / g.lineHeight;
    });
    const [rub, nisf, thalatha] = long;
    assert.ok(nisf > 0.9 && nisf <= QUARTER.fill, `${layout}: النصف ${nisf.toFixed(2)} of its line`);
    assert.ok(rub < 0.65 && thalatha < 0.65, `${layout}: ${rub.toFixed(2)} and ${thalatha.toFixed(2)}, drawn out`);
  }
  // broken input: a column too narrow for the tallest word makes it smaller than the others
  const g = readerGeometry(shaper.upem, textWidthOf("indopak13"), LINE_PITCH);
  assert.ok(drawn(g, 56, data.words.rub).glyphs.find((q) => q.mark === "quarter")!.scale < g.fontSize * QUARTER.em / 1000);
});

/** What is wrong with a page's margin with the rukūʿ marks on, or null: the stacks on the words' side, no word over one. */
function rukuFault(d: DrawList, page: number, g: Geometry): string | null {
  for (const { box } of d.ruku) if ((box.x0 > g.width / 2) !== (page % 2 === 0)) return `a rukūʿ mark on the other side of page ${page}`;
  for (const { box: a } of d.quarters) for (const { box: b } of d.ruku) {
    if (a.x1 > b.x0 && b.x1 > a.x0 && a.y1 > b.y0 && b.y1 > a.y0) return "a word over a rukūʿ mark";
  }
  return placeFault(d, page, g);
}

test("under the Indo-Pak divisions the rukūʿ marks share the words' margin: the stack next to the text, the word outside it", { skip: !has && VIEW_HOW }, () => {
  const v = loadView("hafs", 7), g = geom(COL, RUKU), w = G.marginRight / 2;
  const scale = (d: DrawList) => d.glyphs.find((q) => q.mark === "quarter")!.scale;
  const alone = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(COL), quarterWords: words });
  for (const [page, x0] of [[7, -COL - RUKU], [8, 0]] as const) {
    const dl = layoutPage(shaper, { ...v, page }, { style: SLICE_STYLE, geometry: g, ruku: true, quarterWords: words });
    assert.ok(dl.ruku.some((r) => r.line === dl.quarters[0].line), "one line has both");
    assert.equal(rukuFault(dl, page, g), null);
    assert.deepEqual([dl.x0, dl.width], [x0, G.width + COL + RUKU]);
    assert.equal(scale(dl), scale(alone), "the word at its size");
    // how far out from the text's side of the page: the stacks first, then the word
    const out = (b: { x0: number; x1: number }) => (page % 2 ? [-b.x1, -b.x0] : [b.x0 - G.width, b.x1 - G.width]);
    for (const r of dl.ruku) assert.ok(out(r.box)[0] >= -w && out(r.box)[1] <= RUKU - w, r.slot);
    assert.ok(out(dl.quarters[0].box)[0] >= RUKU - w);
    // broken inputs: a stack where the Madinah divisions have it, and the word moved in onto the stack
    const mirror = (b: (typeof dl.ruku)[0]["box"]) => ({ ...b, x0: G.width - b.x1, x1: G.width - b.x0 });
    assert.equal(rukuFault({ ...dl, ruku: dl.ruku.map((r) => ({ ...r, box: mirror(r.box) })) }, page, g), `a rukūʿ mark on the other side of page ${page}`);
    const by = (page % 2 ? 1 : -1) * RUKU;
    const onto = dl.quarters.map((q) => ({ ...q, box: { ...q.box, x0: q.box.x0 + by, x1: q.box.x1 + by } }));
    assert.equal(rukuFault({ ...dl, quarters: onto }, page, g), "a word over a rukūʿ mark");
  }
  // with no stack at its line or the next, the word stands next to the text, where it does with the marks off
  const bare = layoutPage(shaper, { ...v, ruku: { ...v.ruku!, marks: {} } }, { style: SLICE_STYLE, geometry: g, ruku: true, quarterWords: words });
  assert.deepEqual(bare.quarters[0].box, alone.quarters[0].box);
  // free text has both on the left
  const one = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(COL, RUKU, { outerOn: "left" }), ruku: true, quarterWords: words });
  assert.ok(one.ruku.every((r) => r.box.x1 <= w) && one.quarters[0].box.x1 <= w - RUKU && one.quarters[0].box.x0 >= -RUKU - COL);
});

test("a page without the ḥizb signs keeps every other item", { skip: !has && VIEW_HOW }, () => {
  const v: PageView = loadView("hafs", 5);
  const items = (x: PageView) => x.lines.flatMap((l) => (l.type === "text" ? l.items : []));
  const signs = items(v).filter((it) => it.t === "hizb").length;
  assert.ok(signs > 0);   // (broken input: a page that has one)
  assert.equal(items(withoutHizb(v)).length, items(v).length - signs);
  assert.ok(!items(withoutHizb(v)).some((it) => it.t === "hizb"));
});
