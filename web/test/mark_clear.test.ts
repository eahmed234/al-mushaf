/**
 * A word's marks stand clear (src/layout/marks.ts `MARK_CLEAR`): three words of the classes the unit `forms` had before the step
 * (their places are those forms_open.json gave). With the step off each touches again.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { MADDAH_OWN, MARK_CLEAR, pieces, type Item, type Piece } from "../src/layout.ts";
import { clearOf, outlinePoints, outlinePolys } from "../src/outline.ts";
import { loadShaper, loadView } from "../scripts/node.ts";
import { touches } from "./form_checks.ts";

const shaper = await loadShaper();
const WORDS: [cls: string, text: string][] = [
  // bazzi p3 2:14:13
  ["mark on another letter U+064F U+06E5", "مَعَكُمُۥ"],
  // abul_harith p11 2:75:1
  ["mark on its own letter U+0637 U+06E1", "أَفَتَطۡمَعُونَ"],
  // khalaf_an_hamzah p6 2:31:11
  ["mark on its own letter U+0627 U+064E", "بِاَۧسۡمَآ"],
];
const off = <T>(f: () => T): T => {
  MARK_CLEAR.on = false;
  try { return f(); } finally { MARK_CLEAR.on = true; }
};

test("a mark that met another piece of its word stands clear: only marks move, none toward its letter, the advance stays", () => {
  for (const [cls, text] of WORDS) {
    const was = off(() => pieces(shaper, text)), is = pieces(shaper, text);
    assert.deepEqual(touches(shaper, text, was.pieces), [cls], `${text}: the step off`);
    assert.deepEqual(touches(shaper, text, is.pieces), [], text);
    assert.equal(is.advance, was.advance, text);
    const moved = is.pieces.flatMap((p, i): [Piece, Piece][] => (p.x !== was.pieces[i].x || p.y !== was.pieces[i].y ? [[was.pieces[i], p]] : []));
    assert.ok(moved.length, text);
    // (every mark these three move is one over its letter)
    for (const [a, b] of moved) assert.ok(a.over && b.y >= a.y, `${text}: glyph ${a.g} from ${a.x},${a.y} to ${b.x},${b.y}`);
  }
});

test("a word in which nothing meets is the same with the step on and off", () => {
  const text = "\u0628\u0651\u064e";   // bāʾ, shaddah, fatḥah
  assert.deepEqual(pieces(shaper, text), off(() => pieces(shaper, text)));
});

test("a maddah on the arm of a long kāf is set clear by the word's own placement, no other piece moved", () => {
  const word = loadView("abul_harith", 15).lines.flatMap((l) => (l.type === "text" ? l.items : []))
    .find((i): i is Extract<Item, { t: "word" }> => i.t === "word" && i.slot === "2:98:8")!, text = word.text!;
  const is = pieces(shaper, text);
  MADDAH_OWN.on = false;
  const was = (() => { try { return pieces(shaper, text); } finally { MADDAH_OWN.on = true; } })();
  assert.deepEqual(touches(shaper, text, was.pieces), ["mark on its own letter U+0643 U+0653"]);
  assert.deepEqual(touches(shaper, text, is.pieces), []);
  const moved = is.pieces.filter((p, i) => p.x !== was.pieces[i].x || p.y !== was.pieces[i].y);
  assert.deepEqual(moved.map((p) => p.g), [shaper.glyphOf(0x0653)]);
});

test("the maddah of 2:98:8 stands between the middle of the hamzah and the kāf's arm, low over the small alif", () => {
  const word = loadView("abul_harith", 15).lines.flatMap((l) => (l.type === "text" ? l.items : []))
    .find((i): i is Extract<Item, { t: "word" }> => i.t === "word" && i.slot === "2:98:8")!, text = word.text!;
  /** How far the maddah's middle is from the middle of the room, and the clearance it keeps 6 units lower. */
  const measure = (ps: ReturnType<typeof pieces>["pieces"]) => {
    const g = (c: number) => ps.find((p) => p.g === shaper.glyphOf(c))!;
    const ink = (p: (typeof ps)[number]) => outlinePolys(shaper.glyphCommands(p.g)).map((q) => q.map(([x, y]): [number, number] => [p.x + x * p.scale, p.y + y * p.scale]));
    const middle = (p: (typeof ps)[number]) => { const [a, , c] = shaper.inkBounds(p.g); return p.x + ((a + c) / 2) * p.scale; };
    const maddah = g(0x0653), hamzah = ps.find((p) => p.over && p.letter === maddah.letter + 1 && p.y + shaper.inkBounds(p.g)[1] > 0)!, kaf = ps.find((p) => !p.over && p.letter === maddah.letter)!;
    const top = kaf.y + shaper.inkBounds(kaf.g)[3];
    const arm = Math.min(...outlinePoints(ink(kaf), 10).filter(([, y]) => y > top / 2).map(([x]) => x));
    const lower = outlinePoints(ink(maddah), 10).map(([x, y]): [number, number] => [x, y - 6]);
    return { off: middle(maddah) - (middle(hamzah) + arm) / 2,
      lowerIsClear: clearOf(lower, ps.filter((p) => p !== maddah).flatMap(ink), 20, [[0, 0]]) !== null };
  };
  const is = measure(pieces(shaper, text).pieces);
  assert.ok(Math.abs(is.off) < 20 && !is.lowerIsClear, `${is.off} units off the middle, lower clear: ${is.lowerIsClear}`);
  // broken input: placed as the line would (the least way up or aside), it hugs the arm's tip
  MADDAH_OWN.between = false;
  try {
    const was = measure(pieces(shaper, text).pieces);
    assert.ok(was.off > 80, `${was.off}: the maddah beside the arm's tip passes`);
  } finally { MADDAH_OWN.between = true; }
});
