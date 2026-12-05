/**
 * The round zero (Eisa, 2026-12-05, "The rasm's marks" in docs/decisions.md): a letter written and never read carries
 * the round zero. The data writes it U+0652 (KFGQPC's code point); hb-madina draws U+0652 as its sukūn and has the round
 * zero at U+06DF, so MADINA.map carries 0652 → 06DF. `zeroFaults` is the check: every U+0652 of a word must shape to
 * the font's round zero and none to its sukūn. Its broken input is MADINA with that map entry taken out.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { MADINA, Shaper, type FontConfig } from "../src/shape.ts";
import { fontBytes, loadShaper, loadView, viewFiles } from "../scripts/node.ts";

const shaper = await loadShaper();
const raw = await Shaper.load(fontBytes(), { file: MADINA.file, map: {} });
const ZERO = raw.glyphOf(0x06df)!, SUKUN = raw.glyphOf(0x06e1)!, OVAL = raw.glyphOf(0x06e0)!;
/** U+0652's own glyph: a second glyph with the sukūn's outline (the first test checks it). */
const SUKUN_0652 = raw.glyphOf(0x0652)!;
const sukunShaped = (g: number) => g === SUKUN || g === SUKUN_0652;
const count = (s: string, c: string) => s.split(c).length - 1;

/** Words whose drawn zeros are wrong: the round-zero glyph count must equal the text's U+0652 count, and the count of
 *  sukūn-shaped glyphs (U+06E1's or U+0652's own) its U+06E1 count. */
function zeroFaults(sh: Shaper, words: Iterable<string>): string[] {
  const out: string[] = [];
  for (const w of words) {
    const gs = sh.shapeWord(w).glyphs.map((g) => g.g);
    const z = gs.filter((g) => g === ZERO).length, s = gs.filter(sukunShaped).length;
    const want = count(w, "\u0652"), sukun = count(w, "\u06e1");
    // U+06DF in the text would draw the same round zero (KFGQPC's other riwāyahs use it for other signs, e.g. Qunbul's
    // tas-hīl at 13:5); the engine writes none today
    if (w.includes("\u06df")) out.push(`${w}: U+06DF in the text`);
    else if (z !== want || s !== sukun) out.push(`${w}: zero ${z}/${want}, sukūn ${s}/${sukun}`);
  }
  return out;
}

/** A word's text as the exported view has it. */
function word(rawi: string, page: number, slot: string): string {
  for (const ln of loadView(rawi, page).lines) {
    if (ln.type === "text") for (const it of ln.items) if (it.t === "word" && it.slot === slot && it.text) return it.text;
  }
  throw new Error(`${rawi} p${page}: no word ${slot}`);
}
// never read (U+0652): the wāw of 2:5:1, the plural's alif 2:11:8 (with a sukūn too, 2:16:3), a yāʾ 3:144:10, Ibn Wardān's
// 9:19 on the rasm, Qunbul's 10:16:8; the oval zero (U+06E0) 2:258:21
const SAMPLES = [word("hafs", 2, "2:5:1"), word("hafs", 3, "2:11:8"), word("hafs", 3, "2:16:3"), word("hafs", 68, "3:144:10"),
  word("ibn_wardan", 189, "9:19:2"), word("ibn_wardan", 189, "9:19:4"), word("qunbul", 210, "10:16:8")];
const OVAL_WORD = word("hafs", 43, "2:258:21");

test("the font: U+0652 is drawn as its sukūn, the round zero is U+06DF, the oval zero U+06E0 a third glyph", () => {
  // the same outline, 0.2 units to the right: compare the ink's width and height
  const size = (g: number) => { const [x0, y0, x1, y1] = raw.inkBounds(g); return [x1 - x0, y1 - y0]; };
  const [a, b, z] = [size(SUKUN_0652), size(SUKUN), size(ZERO)];
  assert.ok(Math.abs(a[0] - b[0]) < 0.5 && Math.abs(a[1] - b[1]) < 0.5, `U+0652's outline is the sukūn's: ${a} ${b}`);
  assert.ok(Math.abs(z[0] - b[0]) > 30, `the round zero is another shape: ${z} ${b}`);
  assert.ok(OVAL !== ZERO && OVAL !== SUKUN);
});

test("MADINA maps U+0652 to the round zero: the samples have no fault", () => {
  for (const w of SAMPLES) assert.ok(w.includes("ْ"), w);
  assert.equal(shaper.glyphOf(0x0652), ZERO);
  assert.deepEqual(zeroFaults(shaper, SAMPLES), []);
});

test("broken input: the map without 0652 → 06DF draws every never-read letter with the sukūn", async () => {
  const map = { ...MADINA.map } as Record<number, number>;
  delete map[0x0652];
  const broken = await Shaper.load(fontBytes(), { ...MADINA, map } satisfies FontConfig);
  assert.equal(zeroFaults(broken, SAMPLES).length, SAMPLES.length);
  assert.ok(broken.shapeWord(SAMPLES[0]).glyphs.some((g) => sukunShaped(g.g)));
});

test("broken input: U+06DF written in a text is a fault (it would draw as the round zero)", () => {
  assert.equal(zeroFaults(shaper, [SAMPLES[0].replace("\u0652", "\u06df")]).length, 1);
});

test("the oval zero (2:258:21) is not touched", () => {
  assert.ok(OVAL_WORD.includes("\u06e0"));
  assert.ok(shaper.shapeWord(OVAL_WORD).glyphs.some((g) => g.g === OVAL));
  assert.ok(!shaper.shapeWord(OVAL_WORD).glyphs.some((g) => g.g === ZERO));
});

test("every word of every exported view: each U+0652 a round zero, each U+06E1 a sukūn, no U+06DF", (t) => {
  const words = new Set<string>();
  for (const { rawi, page } of viewFiles()) {
    for (const ln of loadView(rawi, page).lines) {
      if (ln.type === "text") for (const it of ln.items) if (it.t === "word" && /[\u0652\u06df]/u.test(it.text ?? "")) words.add(it.text!);
    }
  }
  t.diagnostic(`${words.size} distinct words with U+0652 or U+06DF`);
  assert.ok(words.size > 1000);
  assert.deepEqual(zeroFaults(shaper, words), []);
});
