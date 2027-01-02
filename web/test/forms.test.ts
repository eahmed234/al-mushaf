/**
 * Every form of every word the app can draw, placed once (test/corpus_units.ts, unit `forms`; form_checks.ts): where a mark, a
 * dot or a sign of a word touches another or a letter, its class is one of forms_open.json's, with no more texts than
 * registered and no fewer. Needs the packs and the stop data (`./mushaf build`).
 *
 * A class found that is not registered is a fault, mended or put to the maintainer. When one is mended, take the register down:
 * `node scripts/registers.ts forms` (registers.ts; `--add` only for a check new or widened).
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { DAGGER_SHADDAH, pieces, type Piece } from "../src/layout.ts";
import { outlinePolys } from "../src/outline.ts";
import { loadShaper } from "../scripts/node.ts";
import { noFailures, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";
import { measureWord, touches } from "./form_checks.ts";
import { FORMS_OPEN, formsFaults, formsFound, formsWritten, readRegister, type FormsFound, type FormsRegister } from "./registers.ts";

pageTest("every word form: its marks and dots touch one another and its letters only as forms_open.json has it", async (t) => {
  const r = await usable("forms");
  noFailures(r);
  const n = total(r, (c) => c.forms);
  assert.ok(n > 2_000_000, `${n} word items placed: the check measured too few`);
  const found = formsFound(r.contrib), faults = formsFaults(found, readRegister<FormsRegister>(FORMS_OPEN));
  assert.equal(faults.length, 0, `${faults.length} against forms_open.json:\n${faults.slice(0, 10).join("\n")}`);
  t.diagnostic(`${r.items} bundles, ${n} word items, ${found.size} classes of touch, ${[...found.values()].reduce((a, m) => a + m.size, 0)} texts in them`);
});

test("a mark moved onto another of its letter is found, under the two marks' name", async () => {
  const shaper = await loadShaper();
  // (bāʾ, shaddah, fatḥah: a letter and its two marks, clear of each other and of it as the font sets them)
  const text = "\u0628\u0651\u064e", set = pieces(shaper, text).pieces;
  assert.deepEqual(touches(shaper, text, set), []);
  assert.deepEqual(measureWord(shaper, { t: "word", slot: "0:0:0", text }), { text, classes: [] });
  const of = (ch: number) => set.find((p) => p.ch === ch && p.over)!, shaddah = of(1), fathah = of(2);
  const middle = (p: Piece) => { const [a, b, c, d] = shaper.inkBounds(p.g); return [p.x + ((a + c) / 2) * p.scale, p.y + ((b + d) / 2) * p.scale]; };
  const [x, y] = middle(shaddah), [u, v] = middle(fathah);
  const moved = set.map((p) => (p === fathah ? { ...p, x: p.x + x - u, y: p.y + y - v } : p));
  assert.deepEqual(touches(shaper, text, moved), ["marks of one letter U+064E U+0651"]);
  // and onto the letter itself, its middle on the letter's outline
  const letter = set.find((p) => !p.over)!, [lx, ly] = outlinePolys(shaper.glyphCommands(letter.g))[0][0], bx = letter.x + lx * letter.scale, by = letter.y + ly * letter.scale;
  assert.deepEqual(touches(shaper, text, set.map((p) => (p === fathah ? { ...p, x: p.x + bx - u, y: p.y + by - v } : p))), ["mark on its own letter U+0628 U+064E"]);
});

test("a small alif on its letter's shaddah is found: 40:42:15 as the font sets it (DAGGER_SHADDAH off)", async () => {
  const shaper = await loadShaper(), text = "\u0641\u0651\u065c\u0670\u0631", said = () => touches(shaper, text, pieces(shaper, text).pieces);
  assert.deepEqual(said(), []);
  // (its maddah stands over the small alif, at the height it has with a fatḥah)
  const high = (t: string) => { const m = pieces(shaper, t).pieces.find((p) => p.g === shaper.glyphOf(0x0653))!; return [m.x, m.y]; };
  assert.deepEqual(high("\u0641\u0651\u065c\u0670\u0653\u0631"), high("\u0641\u0651\u064e\u0670\u0653\u0631"));
  DAGGER_SHADDAH.on = false;
  try { assert.deepEqual(said(), ["small alif on its letter's shaddah U+0651 U+0670"]); } finally { DAGGER_SHADDAH.on = true; }
});

const found: FormsFound = new Map([["a class", new Map([["one", "hafs p1 1:1:1"], ["two", "warsh p2 2:1:1"]])]]);
const register = (classes: FormsRegister["classes"]): FormsRegister => ({ about: "", classes });
const AS_FOUND = { "a class": { n: 2, example: "hafs p1 1:1:1 one" } };

test("the register: a class it lacks fails, and more texts than it has", () => {
  assert.deepEqual(formsFaults(found, register(AS_FOUND)), []);
  assert.match(formsFaults(found, register({})).join(), /^new class "a class": 2 texts, among them\n    hafs p1 1:1:1 one\n    warsh p2 2:1:1 two$/);
  assert.match(formsFaults(found, register({ "a class": { n: 1, example: "" } })).join(), /^"a class": 2 texts, 1 registered/);
  // and writing it takes no new class and no higher count in without `add`
  assert.deepEqual(formsWritten(found, {}, false), {});
  assert.equal(formsWritten(found, { "a class": { n: 1, example: "" } }, false)["a class"].n, 1);
  assert.deepEqual(formsWritten(found, {}, true), AS_FOUND);
});

test("the register: an entry no longer found fails, and one found with fewer texts", () => {
  assert.match(formsFaults(found, register({ ...AS_FOUND, gone: { n: 1, example: "" } })).join(), /^"gone": no longer found/);
  assert.match(formsFaults(found, register({ "a class": { n: 3, example: "" } })).join(), /take it down to 2$/);
  assert.deepEqual(formsWritten(found, { "a class": { n: 3, example: "" }, gone: { n: 1, example: "" } }, false), AS_FOUND);
});
