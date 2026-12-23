/**
 * An eased hamzah on a yāʾ seat (أئنكم, أئمة) is drawn as KFGQPC (Ibn Kathīr, Abū ʿAmr) and the printed muṣḥafs draw it: a bare
 * seat with the dot under it. The font alone sets U+06EC on the baseline after the letter, over the next one.
 * `fault` is the check; its broken input is the dot where the font leaves it, after a wāw.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { easedYa, type Shaped } from "../src/shape.ts";
import { loadShaper } from "../scripts/node.ts";

const shaper = await loadShaper();
const DOTS = [0x06ec, 0x065c].map((c) => shaper.glyphOf(c)!);

/** Why a word's tas-hīl dot is not a low dot clear of the line's letters, or null. */
function fault(s: Shaped): string | null {
  const dots = s.glyphs.filter((g) => DOTS.includes(g.g));
  if (dots.length !== 1) return `${dots.length} dots`;
  const [, y0, , y1] = shaper.inkBounds(dots[0].g), share = (y1 + dots[0].dy) / (y1 - y0);
  return share > 0.1 ? `${share.toFixed(2)} of the dot is over the baseline` : null;
}

const A = "أَ", NN = "نَّ";
const WORDS = [A + "ي۬" + NN, A + "ٰي۬" + NN, A + "ي۬ذَا",
  A + "ي۬مَّةً"];

test("the dot is under a bare seat", () => {
  for (const w of WORDS) {
    assert.equal(fault(shaper.shapeWord(w)), null, w);
    const i = Array.from(w).indexOf("ي");
    const seat = (s: Shaped) => s.glyphs.filter((g) => g.cl === i).map((g) => g.g);
    assert.deepEqual(seat(shaper.shapeWord(w)), seat(shaper.shapeWord(w.replace("ي۬", "ىٜ"))), w);
    assert.equal(easedYa(w).length, w.length, "one code point to one");
  }
});

test("a dot left on the baseline is caught", () => {
  assert.match(fault(shaper.shapeWord(A + "و۬نَ"))!, /over the baseline/);
});

test("only a yāʾ seat: an alif, a wāw, the standalone dot and a plain yāʾ stay", () => {
  for (const w of ["ءَا۬ن", A + "و۬ن", "اـِ۬", "فِيا۬"])
    assert.equal(easedYa(w), w);
});
