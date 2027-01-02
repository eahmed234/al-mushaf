/**
 * The lām-alif whose alif is a hamzah and its own alif, أٓ in the texts (`LAM_HAMZAH_ALIF`, src/shape.ts): drawn as the prints
 * have it (muṣḥaf p. 320, 20:116; p. 3, 2:8; p. 40, 2:248), the hamzah and its fatḥah between the lām and the alif and no maddah;
 * a length read there puts its sign on that alif (Warsh's print, the same pages: madd.test.ts). Every word form is held to it by the unit
 * `forms` (form_checks.ts).
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { letterIndex } from "../src/layout/chars.ts";
import { pieces } from "../src/layout.ts";
import { respell } from "../src/indopak.ts";
import { LAM_HAMZAH_ALIF, lamHamzahAlif } from "../src/shape.ts";
import { loadShaper } from "../scripts/node.ts";
import { touches } from "./form_checks.ts";

const WORD = "\u0644\u0650\u0623\u0653\u062f\u064e\u0645\u064e", LENGTH = WORD.replace("\u0653", "\u0653\u0653");   // (20:116:5, as the packs have it)
const CLASS = "maddah of the spelling drawn U+0623 U+0653";
const shaper = await loadShaper();
const glyph = (c: number) => shaper.glyphOf(c)!;
const on = (text: string) => { const l = letterIndex(Array.from(text))[2]; return pieces(shaper, text).pieces.filter((p) => p.letter === l); };
const off = <T>(f: () => T): T => { LAM_HAMZAH_ALIF.on = false; try { return f(); } finally { LAM_HAMZAH_ALIF.on = true; } };

test("the hamzah and its fatḥah stand right of the alif's head, and no maddah is drawn; typed as it is, the maddah is found", () => {
  const ps = on(WORD), alif = ps.find((p) => !p.over)!, fathah = ps.find((p) => p.g === glyph(0x064e))!;
  assert.ok(alif && fathah);
  assert.ok(!ps.some((p) => p.g === glyph(0x0653)));
  const [x0] = shaper.inkBounds(alif.g), mid = (p: typeof alif) => { const [a, , c] = shaper.inkBounds(p.g); return p.x + (a + c) / 2; };
  for (const m of ps.filter((p) => p.over)) assert.ok(mid(m) > alif.x + x0 + 60, "a mark is not between the lām and the alif");
  assert.deepEqual(touches(shaper, WORD, pieces(shaper, WORD).pieces), []);
  assert.deepEqual(off(() => touches(shaper, WORD, pieces(shaper, WORD).pieces)), [CLASS]);   // (the broken input)
});

test("every glyph keeps a code point of its own letter, and a feature its letters", () => {
  const { text, at } = lamHamzahAlif(LENGTH)!;
  assert.equal(Array.from(text).length, at.length);
  assert.deepEqual(at, [0, 1, 2, 2, 2, 3, 2, 4, 5, 6, 7, 8]);
  assert.equal(lamHamzahAlif(WORD.slice(2)), null);   // (no lām before it)
  const all = new Set(pieces(shaper, LENGTH).pieces.map((p) => p.ch));
  for (let i = 0; i < Array.from(LENGTH).length; i++) if (i !== 4) assert.ok(all.has(i), `code point ${i} draws nothing`);   // (4, the length's maddah: HarfBuzz gives it its alif's)
});

test("the IndoPak script keeps its own spelling of the word, whatever the length", () => {
  const around = { before: null, after: "\u0642", begins: true, stops: false };
  assert.equal(respell(WORD, around).text, "\u0644\u0650\u0627\u0670\u062f\u064e\u0645\u064e");
  assert.equal(respell(LENGTH, around).text, respell(WORD, around).text);
});
