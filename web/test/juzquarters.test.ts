/** The quarters of the juzʾ as the Indo-Pak print has them (src/juzquarters.ts): the table built from the data file, which part a
 *  page is in, the running head, Go to's list, the words in the margin (src/layout.ts `quarterWords`) and the page without its ḥizb
 *  signs. Each with an input it must refuse. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { buildJuzQuarters, juzStartPages, marginWords, partHead, partList, partOn, withoutHizb, wordsBefore } from "../src/juzquarters.ts";
import { layoutPage, type PageView } from "../src/layout.ts";
import { madinaGeometry } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { arDigits } from "../src/i18n.ts";
import { loadShaper, loadView, REPO, VIEW_HOW, VIEWS } from "../scripts/node.ts";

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
const COL = 56, RUKU = 56;
const geom = (col: number, ruku = 0) => ({ ...madinaGeometry(1040, shaper.upem), outer: col + ruku, quarterCol: col });
const WORD = data.words.rub, words = marginWords({ words: ["", WORD, "", ""], before: ["1:1:1", "2:46:8"] });

test("the margin: the word sideways beside the line of the word before the quarter, the text as it was", { skip: !has && VIEW_HOW }, () => {
  assert.deepEqual([...words], [["2:46:8", WORD]]);   // (a juzʾ's own word is not written)
  const v = loadView("hafs", 7);
  const plain = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(0) });
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(COL), quarterWords: words });
  assert.deepEqual(dl.warnings, []);
  assert.deepEqual(dl.glyphs.filter((g) => g.mark !== "quarter"), plain.glyphs);
  const [q] = dl.quarters, line = v.lines.findIndex((l) => l.type === "text" && l.items.some((it) => it.slot === "2:46:8"));
  assert.deepEqual([dl.quarters.length, q.slot, q.line, q.word], [1, "2:46:8", line + 1, WORD]);
  assert.ok(q.box.x0 >= 1040 - 10 && q.box.x1 <= 1040 + COL, "in the column and the near half of the page's white, right of an odd page");
  assert.ok(q.box.y0 >= geom(0).top + line * geom(0).lineHeight && q.box.y1 <= geom(0).top + (line + 1) * geom(0).lineHeight, "in its line");
  assert.ok(q.box.y1 - q.box.y0 > q.box.x1 - q.box.x0, "sideways");
  // on the other side it is turned the other way, so that its letters' tops are still towards the text
  const left = layoutPage(shaper, { ...v, page: 8 }, { style: SLICE_STYLE, geometry: geom(COL), quarterWords: words });
  const numbers = (d: typeof dl) => d.glyphs.find((g) => g.mark === "quarter")!.path!.match(/-?[\d.]+/g)!.map(Number);
  assert.ok(left.quarters[0].box.x1 <= 10 && left.x0 === -COL);
  assert.deepEqual(numbers(left), numbers(dl).map((n) => (n ? -n : n)));
  // broken input: no column for it is said, and a page without the word has nothing and says nothing
  assert.match(layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(0), quarterWords: words }).warnings.join(), /quarter after 2:46:8: no margin/);
  const other = layoutPage(shaper, loadView("hafs", 2), { style: SLICE_STYLE, geometry: geom(COL), quarterWords: words });
  assert.deepEqual([other.quarters, other.warnings], [[], []]);
});

test("with the rukūʿ marks on, their stacks are next to the text and the word outside them, as the print has them", { skip: !has && VIEW_HOW }, () => {
  const v = loadView("hafs", 7);
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom(COL, RUKU), ruku: true, quarterWords: words });
  assert.ok(dl.ruku.some((r) => r.line === dl.quarters[0].line), "one line has both");
  for (const r of dl.ruku) assert.ok(r.box.x0 >= 1040 && r.box.x1 <= 1040 + RUKU, r.slot);
  assert.ok(dl.quarters[0].box.x0 >= 1040 + RUKU && dl.quarters[0].box.x1 <= 1040 + RUKU + COL);
  // broken input: without its own column the word is drawn over the stacks' place
  const one = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: { ...geom(0, RUKU), quarterCol: RUKU }, ruku: true, quarterWords: words });
  assert.ok(one.quarters[0].box.x0 < 1040 + RUKU);
  // and on a left-hand page the same, mirrored
  const left = layoutPage(shaper, { ...v, page: 8 }, { style: SLICE_STYLE, geometry: geom(COL, RUKU), ruku: true, quarterWords: words });
  assert.ok(left.quarters[0].box.x1 <= -RUKU && left.ruku.every((r) => r.box.x0 >= -RUKU && r.box.x1 <= 0));
});

test("a page without the ḥizb signs keeps every other item", { skip: !has && VIEW_HOW }, () => {
  const v: PageView = loadView("hafs", 5);
  const items = (x: PageView) => x.lines.flatMap((l) => (l.type === "text" ? l.items : []));
  const signs = items(v).filter((it) => it.t === "hizb").length;
  assert.ok(signs > 0);   // (broken input: a page that has one)
  assert.equal(items(withoutHizb(v)).length, items(v).length - signs);
  assert.ok(!items(withoutHizb(v)).some((it) => it.t === "hizb"));
});
