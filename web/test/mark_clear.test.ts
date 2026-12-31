/**
 * A word's marks stand clear (src/layout.ts `MARK_CLEAR`): three words of the classes the unit `forms` had before the step
 * (their places are those forms_open.json gave). With the step off each touches again.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { MARK_CLEAR, pieces, type Piece } from "../src/layout.ts";
import { loadShaper } from "../scripts/node.ts";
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
