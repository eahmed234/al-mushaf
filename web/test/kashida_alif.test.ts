/**
 * A tatweel directly under a dagger alif (U+0640 U+0670: Hishām's Ibrāhīm read with the alif at 33 places, Warsh's and
 * al-Sūsī's يَسۡتَـٰ…) is a stretched joint in the prints. The font ligates the pair into the
 * dagger alif alone and shapes the letter before plain: a short join. `Shaper.withKashidaAlif` shapes the word as the
 * font stretches it under a small yāʾ and puts the dagger alif back on it.
 *
 * `fault` is the check. Its broken inputs: the font's own short join (`KASHIDA_ALIF.on = false`), and the dagger alif left
 * where the plain shaping sets it while its letter's body has moved with the stretch.
 * The words are the views' own (build/page/madinah15), not typed here.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { KASHIDA_ALIF, kashidaAlifAt, type Glyph, type Shaped } from "../src/shape.ts";
import { loadShaper, loadView } from "../scripts/node.ts";

const shaper = await loadShaper();
const PAGES: [string, number][] = [["hisham", 19], ["hisham", 308], ["hisham", 527], ["ibn_dhakwan", 19], ["abul_harith", 164],
  ["duri_kisai", 164], // the same word with the imālah's low dot after the dagger alif
  ["abul_harith", 561], ["bazzi", 291], ["ibn_jammaz", 185], ["ibn_jammaz", 194], ["ibn_jammaz", 487], ["susi", 517], ["warsh", 19]];
/** A tatweel that carries a hamzah or a vowel of its own before the dagger alif is another letter's seat. */
const SEAT_PAGES: [string, number][] = [["hafs", 214], ["hafs", 19]];

function wordsOf(pages: [string, number][], re: RegExp): string[] {
  const out = new Set<string>();
  for (const [r, p] of pages)
    for (const l of loadView(r, p).lines) if (l.type === "text") for (const it of l.items) {
      const t = (it as { text?: string }).text;
      if (t && re.test(t)) out.add(t);
    }
  return [...out];
}
const WORDS = wordsOf(PAGES, /ـٰ/);
const SEATS = wordsOf(SEAT_PAGES, /ـ[ً-ٟ]+ٰ/);

const plain = (w: string): Shaped => {
  KASHIDA_ALIF.on = false;
  try { return shaper.shapeWord(w); } finally { KASHIDA_ALIF.on = true; }
};
/** The glyph that is a dagger alif's (any glyph of the tatweel's cluster with no advance), and the marks of the vowel before. */
const baseOf = (gs: readonly Glyph[], k: number) => gs.slice(k + 1).find((g) => g.ax > 0)!;

/** Why a word's tatweel is not a stretched joint carrying the dagger alif on its letter, or null. */
function fault(w: string, s: Shaped): string | null {
  const cps = Array.from(w).map((c) => c.codePointAt(0)!), at = kashidaAlifAt(cps), p = plain(w);
  if (!at.length) return "no tatweel under a dagger alif";
  if (s.glyphs.length !== p.glyphs.length) return "not the plain shaping's glyphs";
  for (const i of at) {
    // the dagger alif, not a sign that follows it in the cluster (the imālah's low dot of سحّار for Dūrī al-Kisāʾī)
    // (glyphs run right to left, so the cluster's first sign in reading order is its last glyph)
    const marks = s.glyphs.map((g, j) => (g.cl === i && g.ax === 0 ? j : -1)).filter((j) => j >= 0);
    const k = marks.length ? marks[marks.length - 1] : -1;
    if (k < 0 || s.glyphs[k].g !== p.glyphs[k].g || p.glyphs[k].g === shaper.glyphOf(0x06e7)) return `${i}: the dagger alif is not the font's`;
    const gain = baseOf(s.glyphs, k).ax - baseOf(p.glyphs, k).ax;
    if (gain < 100) return `${i}: the joint is ${gain} units longer than the font's short join`;
    // the vowel before the tatweel stands on the same body: the dagger alif keeps its place beside it as in the plain shaping
    const v = s.glyphs.findIndex((g) => g.cl === i - 1 && g.ax === 0), v0 = p.glyphs.findIndex((g) => g.cl === i - 1 && g.ax === 0);
    if (v >= 0 && v0 >= 0) {
      const d = s.glyphs[k].dx - s.glyphs[v].dx, d0 = p.glyphs[k].dx - p.glyphs[v0].dx;
      if (Math.abs(d - d0) > 1) return `${i}: the dagger alif is ${d - d0} units off its letter's vowel`;
    }
    if (s.glyphs[k].dy - s.glyphs[v >= 0 ? v : k].dy !== p.glyphs[k].dy - p.glyphs[v0 >= 0 ? v0 : k].dy) return `${i}: the dagger alif is not at its height`;
    // a sign after the dagger alif stands under it on the stretched joint, as the print draws the low dot (kisai p. 164, margin)
    for (const j of marks) if (j !== k && Math.abs(s.glyphs[j].dx - s.glyphs[k].dx) > 150)
      return `${i}: a sign of the dagger alif is ${s.glyphs[j].dx - s.glyphs[k].dx} units from it`;
  }
  return null;
}

test("the views carry the words this is about", () => {
  assert.ok(WORDS.length >= 8, `${WORDS.length} words`);
  assert.ok(SEATS.length >= 1, "a tatweel with its own hamzah before the dagger alif");
});

test("a tatweel under a dagger alif is a stretched joint, the dagger alif on its letter", () => {
  for (const w of WORDS) assert.equal(fault(w, shaper.shapeWord(w)), null, w);
});

test("the font's short join is caught", () => {
  for (const w of WORDS) assert.match(fault(w, plain(w))!, /units longer than the font's short join/, w);
});

test("a dagger alif left behind its letter's stretch is caught", () => {
  for (const w of WORDS) {
    const s = shaper.shapeWord(w), at = kashidaAlifAt(Array.from(w).map((c) => c.codePointAt(0)!));
    const glyphs = s.glyphs.map((g) => (at.includes(g.cl) && g.ax === 0 ? { ...g, dx: g.dx - 123 } : g));
    assert.match(fault(w, { glyphs, advance: s.advance })!, /off its letter's vowel|not at its height/, w);
  }
});

test("a sign after the dagger alif left away from it is caught", () => {
  const dotted = WORDS.filter((w) => /\u0640\u0670\u065c/.test(w));
  assert.ok(dotted.length >= 1, "a low dot after the dagger alif (duri_kisai p. 164)");
  for (const w of dotted) {
    const s = shaper.shapeWord(w), at = kashidaAlifAt(Array.from(w).map((c) => c.codePointAt(0)!));
    const first = s.glyphs.findIndex((g) => at.includes(g.cl) && g.ax === 0);
    const glyphs = s.glyphs.map((g, j) => (j === first ? { ...g, dx: g.dx + 400 } : g));
    assert.match(fault(w, { glyphs, advance: s.advance })!, /a sign of the dagger alif is/, w);
  }
});

test("a tatweel with a vowel or a hamzah of its own before the dagger alif is not drawn differently", () => {
  for (const w of SEATS) {
    assert.deepEqual(kashidaAlifAt(Array.from(w).map((c) => c.codePointAt(0)!)), [], w);
    assert.deepEqual(shaper.shapeWord(w), plain(w), w);
  }
});

test("a word without the pair is the plain shaping, features and all", () => {
  const free = wordsOf([["hafs", 19], ["hisham", 19]], /^(?!.*\u0640\u0670)/).slice(0, 60);
  assert.ok(free.length > 30);
  for (const w of free) {
    assert.deepEqual(shaper.shapeWord(w), plain(w), w);
    const f = [{ tag: "cv01", value: 1, start: 0, end: 2 }];
    KASHIDA_ALIF.on = false;
    const a = shaper.shapeWord(w, f);
    KASHIDA_ALIF.on = true;
    assert.deepEqual(shaper.shapeWord(w, f), a, w);
  }
});

test("clusters still index the word's code points, and an advance is the glyphs' sum", () => {
  for (const w of WORDS) {
    const s = shaper.shapeWord(w), n = Array.from(w).length;
    assert.ok(s.glyphs.every((g) => g.cl >= 0 && g.cl < n), w);
    assert.equal(s.advance, s.glyphs.reduce((a, g) => a + g.ax, 0), w);
    assert.ok(s.advance > plain(w).advance, w);
  }
});
