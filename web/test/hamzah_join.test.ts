/**
 * A hamzah on a tatweel stands clear above the join. With a sukūn (U+0640 U+06E1 U+0654: Ḥafṣ's يَسۡتَـۡٔذِنُكَ 9:44) its sukūn is above it, as the prints set it (Ḥamzah's and ʿĀṣim's, muṣḥaf p. 200, 9:83). The font raises a hamzah only where it
 * follows the tatweel or a vowel; with the sukūn between the two it left it on the line, touching the join, until 2026-12-24.
 * `Shaper.shapeWord` shapes the word with the hamzah before the sukūn (`hamzahJoinAt`). And the one the font hangs too low, after
 * the long kāf of 2:98:8, is raised (`HAMZAH_JOIN.low`). After a dagger alif with no maddah (يَٰـَٔادَمُ 2:33:2 read with qaṣr) the
 * font piled the hamzah on that alif; it stands beside it, over the join (`hamzahBesideAt`; Ibn Kathīr's print, muṣḥaf p. 6).
 *
 * The words are every text the page views draw (build/page/shapes.json), not typed here, and the drawn pages are measured by
 * outline in both layouts. The broken input of each: the font's own order (`HAMZAH_JOIN.on = false`).
 *
 * A hamzah below the line on a kashida (Qālūn's and Warsh's, U+0640 U+0655; Qālūn print p. 9) stands under the stroke, its
 * kasrah under it (layout.ts `HAMZAH_UNDER`; broken input: the font's own place, in the stroke).
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { HAMZAH_JOIN, hamzahBesideAt, hamzahJoinAt, type Glyph } from "../src/shape.ts";
import { loadShaper, loadShapes } from "../scripts/node.ts";
import { layoutSpaced, readerGeometry } from "../src/setting.ts";
import { HAMZAH_UNDER, inkMeets, outlinePolys, pieces, verticalCut } from "../src/layout.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { LINE_PITCH, textWidthOf } from "../src/justify.ts";
import { PAGES } from "../scripts/madd_collisions.ts";
import { clearance } from "../src/madd_check.ts";
import { resolve } from "../src/pack.ts";
import { loadPack } from "./packs.ts";

const shaper = await loadShaper();
const HAMZAH = shaper.inkBounds(shaper.glyphOf(0x0654)!), JOIN = shaper.inkBounds(shaper.glyphOf(0x0640)!)[3];
/** The font has the hamzah as two glyphs of one outline, the free one and the one it raises. */
const isHamzah = (g: number) => { const [a, , c, d] = shaper.inkBounds(g), [A, , C, D] = HAMZAH; return Math.abs(c - a - (C - A)) < 1 && Math.abs(d - D) < 1 && a > -1; };
/** The least room, font units: the font's own least over a join is 29, with a fatḥah. */
const CLEAR = 25;
const cpsOf = (w: string) => Array.from(w, (c) => c.codePointAt(0)!);
const WORDS = loadShapes().words.map((w) => w.text).filter((t) => hamzahJoinAt(cpsOf(t)).length);
const old = <T>(f: () => T): T => { const was = HAMZAH_JOIN.on; HAMZAH_JOIN.on = false; try { return f(); } finally { HAMZAH_JOIN.on = was; } };

/** Why a word's hamzah is not clear between its join and its sukūn, or null. */
function fault(w: string, glyphs: readonly Glyph[]): string | null {
  for (const i of hamzahJoinAt(cpsOf(w))) {
    const own = glyphs.filter((g) => g.cl >= i && g.cl <= i + 2 && g.ax === 0), hz = own.find((g) => isHamzah(g.g)), sukun = own.find((g) => g.g === shaper.glyphOf(0x06e1));
    if (!hz || !sukun) return `${i}: no hamzah or no sukūn`;
    if (sukun.cl !== i + 1) return `${i}: the sukūn has the index ${sukun.cl}`;
    const gap = hz.dy + HAMZAH[1] - JOIN, over = sukun.dy + shaper.inkBounds(sukun.g)[1] - (hz.dy + HAMZAH[3]);
    if (gap < CLEAR) return `${i}: the hamzah is ${Math.round(gap)} over its join`;
    if (over < CLEAR) return `${i}: the sukūn is ${Math.round(over)} over the hamzah`;
  }
  return null;
}

test("a hamzah with a sukūn on a tatweel stands clear between the join and its sukūn", () => {
  assert.ok(WORDS.length >= 15, `${WORDS.length} words`);
  for (const w of WORDS) assert.equal(fault(w, shaper.shapeWord(w).glyphs), null, w);
});

test("broken input: the font's own order leaves every one of them on the join", () => {
  for (const w of WORDS) assert.match(fault(w, old(() => shaper.shapeWord(w)).glyphs) ?? "", /the hamzah is -\d+ over its join/, w);
});

/** The feet of a text's hamzahs on a tatweel, whatever their vowel. */
const feet = (t: string): number[] => { const cps = cpsOf(t); return shaper.shapeWord(t).glyphs.filter((g) => isHamzah(g.g) && /^\u0640\p{Mn}*$/u.test(String.fromCodePoint(...cps.slice(cps.lastIndexOf(0x0640, g.cl), g.cl + 1)))).map((g) => g.dy); };
test("no hamzah on a tatweel stands under the font's usual heights, with any vowel, in any text", () => {
  const all = loadShapes().words.map((w) => w.text).filter((t) => /\u0640\p{Mn}*\u0654/u.test(t));
  const low = (t: string) => feet(t).some((y) => y < JOIN + CLEAR);
  assert.ok(all.length > 200 && all.every((t) => feet(t).length > 0), `${all.length} texts`);
  assert.deepEqual(all.filter(low), []);
  const was = old(() => all.filter(low)), other = was.filter((t) => !WORDS.includes(t));
  assert.ok(WORDS.every((w) => was.includes(w)), "the broken input: every one with a sukūn");
  assert.deepEqual(other.map((t) => /\u0643\p{Mn}*\u0640\u0650\u0654/u.test(t)), [true], `the broken input: 2:98:8, ${other.join(" ")}`);
});

/** The words with the hamzah after a dagger alif that has no maddah, and why one is not beside it, or null. */
const AFTER = loadShapes().words.map((w) => w.text).filter((t) => hamzahBesideAt(cpsOf(t)) >= 0);
function piled(w: string, s: { glyphs: readonly Glyph[] }): string | null {
  const i = hamzahBesideAt(cpsOf(w)), at: Record<string, readonly number[]> = {};
  let x = 0;
  for (const g of s.glyphs) {
    const [a, b, c, d] = shaper.inkBounds(g.g), box = [x + g.dx + a, g.dy + b, x + g.dx + c, g.dy + d];
    if (g.ax === 0 && g.cl === i) at.alif = box;
    if (g.ax === 0 && g.cl === i + 1 && isHamzah(g.g)) at.hamzah = box;
    if (g.g === shaper.glyphOf(0x0653)) return "a maddah is drawn";
    x += g.ax;
  }
  if (!at.alif || !at.hamzah) return "no dagger alif or no hamzah";
  if (at.hamzah[1] > at.alif[1]) return `the hamzah's foot is ${Math.round(at.hamzah[1] - at.alif[1])} over the alif's`;
  return at.hamzah[1] < JOIN + CLEAR ? "the hamzah is on the join" : (at.hamzah[0] + at.hamzah[2]) / 2 > at.alif[0] ? "the hamzah is not left of the alif" : null;
}
test("after a dagger alif with no maddah the hamzah stands beside it, not on it, and no maddah is drawn", () => {
  assert.ok(AFTER.length >= 2, `${AFTER.length} words`);
  for (const w of AFTER) {
    const now = shaper.shapeWord(w), i = hamzahBesideAt(cpsOf(w));
    assert.equal(piled(w, now), null, w);
    assert.match(piled(w, old(() => shaper.shapeWord(w))) ?? "", /foot is \d+ over the alif's/, `${w}: the broken input`);
    // the word with its maddah, less that sign: the same places, each mark with its own index
    const cps = cpsOf(w), full = shaper.shapeWord(String.fromCodePoint(...cps.slice(0, i + 1), 0x0653, ...cps.slice(i + 1)));
    assert.deepEqual(now.glyphs, full.glyphs.filter((g) => g.cl !== i + 1).map((g) => (g.cl > i ? { ...g, cl: g.cl - 1 } : g)), w);
    assert.equal(now.glyphs.length, full.glyphs.length - 1, w);
    // a feature of a letter after the alif is that letter's here too
    const f = (d: number) => [{ tag: "cv01", value: 1, start: i + 1 + d, end: i + 2 + d }];
    assert.equal(shaper.shapeWord(w, f(0)).advance, shaper.shapeWord(String.fromCodePoint(...cps.slice(0, i + 1), 0x0653, ...cps.slice(i + 1)), f(1)).advance, w);
  }
});

test("the word's other marks keep their letters, and a word without the three signs is shaped as before", () => {
  for (const w of WORDS) {
    const n = cpsOf(w).length, at = hamzahJoinAt(cpsOf(w)), rest = (gs: readonly Glyph[]) => gs.filter((g) => !at.some((i) => g.cl >= i - 2 && g.cl <= i + 2)).map((g) => [g.g, g.cl]);
    const now = shaper.shapeWord(w).glyphs;
    assert.ok(now.every((g, k) => g.cl >= 0 && g.cl < n && (k === 0 || g.cl <= now[k - 1].cl)), w);
    assert.deepEqual(rest(now), rest(old(() => shaper.shapeWord(w)).glyphs), w);
  }
  const free = loadShapes().words.map((w) => w.text).filter((t) => t.includes("\u0654") && !hamzahJoinAt(cpsOf(t)).length && hamzahBesideAt(cpsOf(t)) < 0 && !old(() => feet(t).some((y) => y < JOIN + CLEAR)));
  assert.ok(free.length > 100);
  for (const w of free) assert.deepEqual(shaper.shapeWord(w), old(() => shaper.shapeWord(w)), w);
});

/** The page as the reader draws it: its raised hamzahs against all other ink. */
function drawn(rawi: string, page: number, layout: keyof typeof PAGES) {
  const view = resolve(loadPack(rawi, page, layout), {});
  const wrong = (t: string) => hamzahBesideAt(cpsOf(t)) >= 0 || old(() => feet(t).some((y) => y < JOIN + CLEAR));
  const slots = new Set(view.lines.flatMap((l) => (l.type === "text" ? l.items : [])).flatMap((i) => (i.t === "word" && i.text && wrong(i.text) ? [i.slot] : [])));
  const dl = layoutSpaced(shaper, view, { style: SLICE_STYLE, geometry: readerGeometry(shaper.upem, textWidthOf(layout), LINE_PITCH, PAGES[layout].rows), legend: false });
  return clearance(shaper, dl, (g) => g.slot !== null && slots.has(g.slot) && isHamzah(g.g), 20);
}
test("on the drawn pages it is clear of all other ink, in both layouts", () => {
  for (const [rawi, page, layout] of [["hafs", 194, "madinah15"], ["khalaf_an_hamzah", 200, "madinah15"], ["khalaf_an_hamzah", 278, "indopak13"], ["bazzi", 15, "madinah15"]] as const) {
    const now = drawn(rawi, page, layout), was = old(() => drawn(rawi, page, layout)), at = `${rawi} ${layout} p${page}`;
    assert.ok(now.n > 0 && now.within === 0, `${at}: ${now.n} hamzahs, ${now.within} close, ${now.min}`);
    assert.ok(was.touching > 0, `${at}: the broken input touches nothing`);
  }
  const adam = drawn("bazzi", 6, "madinah15");   // (its broken input touches nothing: it is out of place, above)
  assert.ok(adam.n >= 2 && adam.within === 0, `bazzi p6: ${adam.n} hamzahs, ${adam.within} close, ${adam.min}`);
});

/** The words with a hamzah and kasrah on a tatweel, the hamzah written below the line (Qālūn's and Warsh's: U+0640 U+0655),
 *  whichever hamzah the views write them with. */
const UNDER = [...new Set(loadShapes().words.map((w) => w.text).filter((t) => /\u0640(?:\u0650[\u0654\u0655]|[\u0654\u0655]\u0650)/u.test(t))
  .map((t) => t.replace(/\u0640(?:\u0650[\u0654\u0655]|[\u0654\u0655]\u0650)/gu, "\u0640\u0655\u0650")))];
const unplaced = <T>(f: () => T): T => { HAMZAH_UNDER.on = false; try { return f(); } finally { HAMZAH_UNDER.on = true; } };

/** Why a word's hamzah below is not under its kashida with its kasrah under it, clear of the stroke and all else, or null. */
function underFault(w: string): string | null {
  const { pieces: ps } = pieces(shaper, w), of = (cp: number) => shaper.glyphOf(cp)!;
  const hz = ps.find((q) => q.g === of(0x0655) && ps.some((s) => s.letter === q.letter && !s.over && Array.from(w)[s.ch] === "\u0640"));
  if (!hz) return "no hamzah on a kashida";
  const box = (q: (typeof ps)[number]) => { const [a, b, c, d] = shaper.inkBounds(q.g); return [q.x + a, q.y + b, q.x + c, q.y + d] as const; };
  const stroke = ps.find((q) => q.letter === hz.letter && !q.over), kasrah = ps.find((q) => q.letter === hz.letter && q.g === of(0x0650));
  if (!stroke || !kasrah) return "no stroke or no kasrah";
  const [h, s, k] = [box(hz), box(stroke), box(kasrah)];
  if (s[1] - h[3] < CLEAR) return `the hamzah is ${Math.round(s[1] - h[3])} under its stroke`;
  if ((h[0] + h[2]) / 2 < s[0] || (h[0] + h[2]) / 2 > s[2]) return "the hamzah is not under its stroke";
  if (k[3] > h[1] + 5 || h[1] - k[3] > CLEAR || k[0] > h[2] || k[2] < h[0]) return `the kasrah is not just under the hamzah (${Math.round(h[1] - k[3])})`;
  for (const q of [hz, kasrah]) {
    const [x0, y0, x1, y1] = box(q), C = CLEAR;
    const hit = ps.find((o) => o !== hz && o !== kasrah && inkMeets(shaper, o, x0 - C, x1 + C, y0 - C, y1 + C));
    if (hit) return `${q === hz ? "the hamzah" : "the kasrah"} is within ${C} of letter ${hit.letter - hz.letter} from its own`;
  }
  // the stroke meets the letter before it, level with it (the font's does neither at a word's end after a lām)
  const before = ps.filter((q) => !q.over && q.letter < stroke.letter).at(0);
  if (before) {
    let met = false;
    for (let x = box(before)[0]; x <= s[2] && !met; x += 4) for (let y = -30; y <= 90 && !met; y += 6) met = inkMeets(shaper, stroke, x, x + 1, y, y + 1) && inkMeets(shaper, before, x, x + 1, y, y + 1);
    const top = (q: typeof stroke) => { const x = shaper.inkBounds(q.g)[0] + 8; return q.y + verticalCut(outlinePolys(shaper.glyphCommands(q.g)), x)[1]; };
    if (!met || Math.abs(top(stroke) - top(before)) > 10) return "the stroke does not meet the letter before";
  }
  return null;
}

test("a hamzah below the line on a kashida stands under the stroke, its kasrah under it, clear, in either order of the two", () => {
  // no word ends at such a hamzah since the yāʾ of the rasm is written after it (33:4:12): one is cut there, so the
  // stroke at a word's end is still held
  const ends = UNDER.map((w) => /^(.*\u0640\u0655\u0650)\u064a\u0652?$/u.exec(w)?.[1]).filter((w): w is string => !!w);
  assert.ok(UNDER.length >= 30 && ends.length >= 1, `${UNDER.length} words, ${ends.length} cut at the hamzah`);
  for (const w of [...UNDER, ...new Set(ends)]) {
    assert.equal(underFault(w), null, w);
    const other = w.replace(/\u0655\u0650/gu, "\u0650\u0655"), at = (t: string) => pieces(shaper, t).pieces.map((p) => [p.g, p.x, p.y]);
    assert.deepEqual(at(other), at(w), w);
  }
});

test("broken input: the font's own place leaves every one in its stroke", () => {
  for (const w of UNDER) assert.match(unplaced(() => underFault(w)) ?? "", /^the hamzah is -\d+ under its stroke$/, w);
});

test("on Qālūn's drawn page 9, justified, the hamzah below of 2:61 is clear of all other ink", () => {
  const view = resolve(loadPack("qalun", 9, "madinah15"), {}), slots = new Set<string>();
  for (const l of view.lines) if (l.type === "text") for (const it of l.items) if (it.t === "word" && it.text && UNDER.includes(it.text.replace("\u0650\u0654", "\u0655\u0650").replace("\u0650\u0655", "\u0655\u0650"))) {
    it.text = it.text.replace(/\u0640(?:\u0650[\u0654\u0655]|[\u0654\u0655]\u0650)/u, "\u0640\u0655\u0650");
    slots.add(it.slot);
  }
  const draw = () => clearance(shaper, layoutSpaced(shaper, view, { style: SLICE_STYLE, geometry: readerGeometry(shaper.upem, textWidthOf("madinah15"), LINE_PITCH, PAGES.madinah15.rows), legend: false }),
    (g) => g.slot !== null && slots.has(g.slot) && g.g === shaper.glyphOf(0x0655), 20);
  const now = draw(), was = unplaced(draw);
  assert.ok(now.n > 0 && now.within === 0, `${now.n} hamzahs, ${now.within} close, ${now.min}`);
  assert.ok(was.touching > 0, "the broken input touches nothing");
});
