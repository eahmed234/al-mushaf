/**
 * The kasrah and low mīm of an iqlāb on a last jīm or ḥāʾ stand under the whole letter (src/layout.ts `BOWL_IQLAB`): the three
 * words the packs have them in. With the step off they are in the bowl, the jīm's dot lifted over them.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { BOWL_IQLAB, pieces, type Piece } from "../src/layout.ts";
import { loadShaper } from "../scripts/node.ts";
import { touches } from "./form_checks.ts";

const shaper = await loadShaper();
// hafs p332 22:5:68, p531 54:50:5, p97 4:114:14
const WORDS = ["زَوۡجِۭ", "كَلَمۡحِۭ", "إِصۡلَٰحِۭ"];
const off = <T>(f: () => T): T => {
  BOWL_IQLAB.on = false;
  try { return f(); } finally { BOWL_IQLAB.on = true; }
};
const box = (p: Piece) => { const [a, b, c, d] = shaper.inkBounds(p.g); return [p.x + a * p.scale, p.y + b * p.scale, p.x + c * p.scale, p.y + d * p.scale]; };
/** The last letter, and its kasrah and mīm. */
function end(text: string, ps: readonly Piece[]) {
  const cps = Array.from(text), mim = ps.find((p) => cps[p.ch] === "\u06ed")!, kasrah = ps.find((p) => p.letter === mim.letter && cps[p.ch] === "\u0650")!;
  return { base: ps.find((p) => p.letter === mim.letter && !p.over)!, kasrah, mim, dot: ps.find((p) => p.letter === mim.letter && p.over && p !== kasrah && p !== mim) };
}

test("the kasrah and the mīm stand under the letter, centred under it, the word as wide as before and nothing met", () => {
  for (const text of WORDS) {
    const is = pieces(shaper, text), { base, kasrah, mim } = end(text, is.pieces), [l, foot, r] = box(base);
    for (const m of [kasrah, mim]) {
      const [a, , c, top] = box(m);
      assert.ok(top < foot && a > l && c < r, `${text}: ${box(m)} under ${box(base)}`);
    }
    assert.ok(box(mim)[3] <= box(kasrah)[3], `${text}: the mīm under the kasrah`);
    assert.deepEqual(touches(shaper, text, is.pieces), [], text);
    const was = off(() => pieces(shaper, text));
    assert.ok(box(end(text, was.pieces).kasrah)[1] > foot, `${text}: the step off, in the bowl`);
    assert.equal(is.advance, was.advance, text);
  }
});

test("the jīm's dot stands where it stands with no mark under it", () => {
  const text = WORDS[0], rel = (t: string, ps: readonly Piece[]) => {
    const cps = Array.from(t), at = cps.lastIndexOf("ج"), base = ps.find((p) => p.ch === at && !p.over)!, dot = ps.find((p) => p.ch === at && p.over)!;
    return [dot.x - base.x, dot.y - base.y];
  };
  const bare = text.replace(/[\u0650\u06ed]/gu, ""), want = rel(bare, pieces(shaper, bare).pieces);
  assert.deepEqual(rel(text, pieces(shaper, text).pieces), want);
  assert.notDeepEqual(off(() => rel(text, pieces(shaper, text).pieces)), want);
});
