/** Searching the text (src/search.ts), the quarters of the ḥizb (src/hizb.ts) and large text (src/wrap.ts), on the real data. Each
 *  with an input it must refuse. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { foldLetters, search, searchable, searchText, snippet } from "../src/search.ts";
import { buildQuarters, juzStarts, parseUnsigned, quarterAr, quarterOn } from "../src/hizb.ts";
import { breaks, WRAP_STEPS, wrapGeometry, wrapView } from "../src/wrap.ts";
import { arDigits } from "../src/i18n.ts";
import { layoutSpaced } from "../src/setting.ts";
import { SLICE_STYLE } from "../src/style.ts";
import type { PageView, Run } from "../src/layout.ts";
import { loadShaper, loadView, REPO } from "../scripts/node.ts";

const DATA = join(REPO, "sources/kfgqpc/mirror/hafs/hafsData_v18.json");
type Row = { sora: number; aya_no: number; aya_text_emlaey: string; page: number; jozz: number };
const rows: Row[] = existsSync(DATA) ? JSON.parse(readFileSync(DATA, "utf8")) : [];
const skip = !rows.length && "no KFGQPC data";

test("search: words as a keyboard writes them find their āyāt", { skip }, () => {
  const t = searchText(rows), find = (q: string) => search(t, q);
  assert.equal(t.surahs.reduce((n, s) => n + s.length, 0), 6236);
  // taken out of the data itself: a run of its words, with other hamzahs, with vowels, finds the āyah they came from
  const text = t.surahs[17][9], some = text.split(" ").slice(2, 6).join(" ");
  for (const q of [some, foldLetters(some), some.replace(/ /g, "  "), [...some].join("\u064e")])
    assert.ok(find(q).hits.some((h) => h.surah === 18 && h.ayah === 10 && foldLetters(h.text.slice(...h.at!)) === foldLetters(some)), q);
  // a word begun is before a word that only holds it, and every place counts once
  const got = search(t, some.split(" ")[1].slice(0, 3), 10_000);
  assert.equal(got.hits.length, got.total);
  assert.equal(new Set(got.hits.map((h) => `${h.surah}:${h.ayah}`)).size, got.total);
  const order = got.hits.map((h) => (h.at![0] === 0 || h.text[h.at![0] - 1] === " " ? 0 : 1));
  assert.deepEqual(order, [...order].sort());
  // written without its alif, as another reader has it: near it, and said so
  const alif = t.surahs[0][3], less = alif.replace(/^(.)ا/, "$1");
  assert.notEqual(less, alif);
  assert.deepEqual([find(less).near, find(less).hits[0].surah, find(less).hits[0].at], [true, 1, null]);
  // the piece shown holds what was found, and all three parts are the āyah's own words
  const long = t.surahs[1][281], w = long.split(" ")[40], cut = snippet({ surah: 2, ayah: 282, text: long, at: [long.indexOf(` ${w} `) + 1, long.indexOf(` ${w} `) + 1 + w.length] });
  assert.equal(cut[1], w);
  assert.ok(long.includes(cut.join("").replace(/^… | …$/g, "")) && cut.join("").length < 90);
  // nothing: not Arabic, one letter, no such words
  assert.ok(!searchable("kahf") && !searchable("ا") && !searchable("18:10") && searchable(some));
  assert.deepEqual(find("ظظظظ"), { hits: [], total: 0, near: false });
});

test("search: data with an āyah missing or a mark in it is not published", { skip }, () => {
  assert.throws(() => searchText(rows.filter((r) => !(r.sora === 2 && r.aya_no === 5))), /2:6 after 2:4/);
  assert.throws(() => searchText(rows.map((r, i) => (i === 9 ? { ...r, aya_text_emlaey: `${r.aya_text_emlaey}\u064e` } : r))), /not plain letters/);
  assert.throws(() => searchText(rows.filter((r) => r.sora !== 114)), /113 sūrahs/);
});

const signs = JSON.parse(readFileSync(join(REPO, "data/layout/signs.json"), "utf8"));
const yaml = readFileSync(join(REPO, "data/layout/hizb_quarters.yaml"), "utf8");
test("the quarters of the ḥizb: 240, eight to a juzʾ, each on the page the print has it", { skip }, () => {
  const page = new Map(rows.map((r) => [`${r.sora}:${r.aya_no}`, r.page])), pageOf = (s: number, a: number) => page.get(`${s}:${a}`) ?? null;
  const juz: [number, number][] = [];
  for (const r of rows) juz[r.jozz - 1] ??= [r.sora, r.aya_no];
  const unsigned = parseUnsigned(yaml), q = buildQuarters(signs, unsigned, pageOf, juz);
  assert.equal(q.slots.length, 240);
  for (const [s, p] of unsigned) assert.equal(pageOf(s, 1), p, `sūrah ${s}`);
  // the plaques of the print: p. 579 three quarters of ḥizb 58, p. 591 ḥizb 60, p. 599 its three quarters at 100:9 (which KFGQPC's
  // Ḥafṣ has on p. 600); p. 580 has none
  const head = (p: number) => { const x = quarterOn(q, "hafs", p)!; return [quarterAr(x, arDigits), x.begins]; };
  assert.deepEqual(head(579), ["ثلاثة أرباع الحزب ٥٨", true]);
  assert.deepEqual(head(591), ["الحزب ٦٠", true]);
  assert.deepEqual(head(600), ["ثلاثة أرباع الحزب ٦٠", true]);
  assert.deepEqual(head(580), ["ثلاثة أرباع الحزب ٥٨", false]);
  // juzʾ 11 begins on p. 201, as its plaque says (KFGQPC's table has it an āyah later, on p. 202)
  assert.deepEqual([juzStarts(q).length, juzStarts(q)[10], quarterOn(q, "hafs", 201)!.juz, quarterOn(q, "hafs", 201)!.begins], [30, 201, 11, true]);
  assert.deepEqual(quarterOn(q, "hafs", 1), { i: 0, juz: 1, hizb: 1, part: 0, begins: true });
  // those whose print has eighths: nothing is said
  assert.deepEqual(Object.keys(signs.ruwat).filter((r) => !q.ruwat.includes(r)).sort(), ["duri_abuamr", "qalun", "susi", "warsh"]);
  assert.equal(quarterOn(q, "warsh", 5), null);
  // broken: one left out, one put at another sūrah
  const less = new Map(unsigned); less.delete(24);
  assert.throws(() => buildQuarters(signs, less, pageOf, juz), /239 quarters/);
  assert.throws(() => buildQuarters(signs, new Map([...less, [28, 385]]), pageOf, juz), /juzʾ 19 begins/);
  assert.throws(() => parseUnsigned("unsigned: none\n"), /no `unsigned`/);
});

test("large text: every word in its order, no line longer than the page, an āyah's end with its last word", async () => {
  const shaper = await loadShaper();
  const flat = (v: PageView) => v.lines.flatMap((l): unknown[] => (l.type === "text" ? l.items : [l.type]));
  for (const [rawi, page] of [["hafs", 293], ["warsh", 2], ["khalaf_an_hamzah", 604]] as const) for (const f of WRAP_STEPS) {
    const v = loadView(rawi, page), g = wrapGeometry(shaper.upem, 17500, f), target = (g.width - g.marginLeft - g.marginRight) / (g.fontSize / shaper.upem);
    const big = wrapView(shaper, v, target), where = `${rawi} p${page} ×${f}`;
    assert.deepEqual(flat(big), flat(v), where);
    for (const l of big.lines) if (l.type === "text") assert.notEqual(l.items[0].t, "ayah", where);
    assert.deepEqual(big.lines.map((l) => l.n), big.lines.map((_, i) => i + 1));
    const dl = layoutSpaced(shaper, big, { style: SLICE_STYLE, geometry: g, legend: false });
    assert.ok(dl.words.every((w) => w.x0 >= g.marginLeft - 1 && w.x1 <= g.width - g.marginRight + 1), `${where}: a word outside the page`);
    assert.ok(dl.lines.every((l) => l.xScale === undefined || l.xScale > 0.9), `${where}: a line squeezed`);
    assert.deepEqual(dl.warnings, [], where);
  }
});

test("large text: a basmalah the print has in the header stands on a line of its own", async () => {
  const shaper = await loadShaper(), v = loadView("hafs", 50), at = v.lines.findIndex((l) => l.type === "surah_header"), bas = v.lines[at + 1];
  assert.ok(bas.type === "basmalah");
  const shared = { ...v, lines: v.lines.flatMap((l, i) => (i === at ? [{ ...l, text: bas.text } as typeof l] : i === at + 1 ? [] : [l])) };
  assert.equal(shared.lines.length, v.lines.length - 1);
  assert.deepEqual(wrapView(shaper, shared, 9000).lines, wrapView(shaper, { ...v, lines: v.lines.map((l) => (l === bas ? { n: l.n, type: bas.type, surah: bas.surah, text: bas.text } : l)) }, 9000).lines);
});

test("large text: the lines are broken where they come out even, and never inside what is held together", () => {
  const run = (advance: number, kind = "word") => ({ kind, advance, pieces: [], item: {}, text: "" }) as unknown as Run;
  // a greedy setting would leave 40 30 | 60 | 20: this evens the first two
  assert.deepEqual(breaks([run(40), run(30), run(60), run(20)], 0, 100), [0, 2]);
  assert.deepEqual(breaks([run(50), run(40), run(30), run(80), run(10)], 0, 100), [0, 1, 3]);
  // the āyah's end goes with its word, a ḥizb sign with the word after it
  assert.deepEqual(breaks([run(60), run(40), run(20, "ayah"), run(30)], 0, 100), [0, 1]);
  assert.deepEqual(breaks([run(60), run(30, "hizb"), run(40)], 0, 100), [0, 1]);
  // a word wider than the line has a line of its own
  assert.deepEqual(breaks([run(20), run(150), run(20)], 0, 100), [0, 1, 2]);
});
