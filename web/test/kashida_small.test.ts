/** A kashida of the word's own (U+0640 with no tas-hīl dot on it) is drawn where the font gives its glyph: the stroke joins
 *  the letters on both sides (layout/seats.ts KASHIDA_DRAWN). Abū Jaʿfar's تُـࣳوِيهِ 70:13 and وَتُـࣳوِي 33:51 (the high wāw on the
 *  kashida, his print p569) and the stop forms' ـُࣳ and ـَۧ lost the stroke until 2026-12-17: every tatweel glyph was taken
 *  for a dot letter's and left a gap. (Ḥafṣ's 9:44 did too; since 2026-12-24 its stroke is of the letter before,
 *  `hamzah_join.test.ts`.) The words: every stop form of the references and every word of the exported views. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { KASHIDA_DRAWN, pieces, DOT, type Piece } from "../src/layout.ts";
import { loadShaper, loadView, viewFiles } from "../scripts/node.ts";

const shaper = await loadShaper();
const TW = shaper.glyphOf(0x0640)!;
const flat = (x: unknown): string[] => typeof x === "string" ? [x] : Array.isArray(x) ? x.flatMap(flat)
  : x && typeof x === "object" ? Object.values(x).flatMap(flat) : [];
const words = new Set<string>(["تُـࣳوِيهِ", "وَتُـࣳوِي"]);
for (const f of ["stop_signs_reference.json", "seat_small_reference.json", "waw_dot_reference.json"])
  for (const w of flat(JSON.parse(readFileSync(new URL(`./${f}`, import.meta.url), "utf8")))) if (w.includes("ـ")) words.add(w);
for (const { rawi, page } of viewFiles()) for (const l of loadView(rawi, page).lines) if (l.type === "text")
  for (const it of l.items) if (it.t === "word" && it.text?.includes("ـ")) words.add(it.text);
const DOT_RX = /ـ[ً-ٰٟۖ-ۭ]*۬[ً-ٰٟۖ-ۭ]*/gu;
const dots = (t: string) => [...t.matchAll(DOT_RX)].map((m) => { const s = Array.from(t.slice(0, m.index!)).length; return [s, s + Array.from(m[0]).length] as [number, number]; });

/** The kashidas the font draws as a glyph of their own, for tatweels with no U+06EC on them, against those drawn. */
function lost(t: string): number {
  const cps = Array.from(t);
  const own = cps.filter((c, j) => c === "ـ" && !cps.slice(j + 1).join("").match(/^[ً-ٰٟۖ-ۭࣳ]*۬/u)).length;
  if (!own) return 0;
  const font = shaper.shapeWord(t).glyphs.filter((g) => g.g === TW && cps[g.cl] === "ـ"
    && !cps.slice(g.cl + 1).join("").match(/^[ً-ٰٟۖ-ۭࣳ]*۬/u)).length;
  const drawn = pieces(shaper, t, undefined, DOT, dots(t), []).pieces.filter((p: Piece) => p.g === TW && !(p as { kash?: boolean }).kash).length;
  return Math.max(0, font - drawn);
}

test("every kashida of the word's own is drawn", () => {
  const bad = [...words].filter((t) => lost(t) > 0);
  assert.deepEqual(bad, []);
  assert.ok(words.size > 50);
});

test("broken input: the drawing before 2026-12-17 (each tatweel a dot letter's) is caught", () => {
  KASHIDA_DRAWN.on = false;
  try {
    for (const t of ["تُـࣳوِيهِ", "وَتُـࣳوِي", "مُتَّكِـُࣳونَ"]) assert.ok(lost(t) > 0, t);
  } finally { KASHIDA_DRAWN.on = true; }
});
