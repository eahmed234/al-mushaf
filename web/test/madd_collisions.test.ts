/** The madd signs against other ink over every page of Warsh as the reader draws it (scripts/madd_collisions.ts): no ṭūl sign,
 *  no sign of either length on a līn letter, and no square under a lām or a rāʾ touches another glyph, the line above or
 *  below included, and the closest keeps its clearance. Needs build/pack and build/madd_data
 *  (`python -m render.madd_data build`); about 20 s on seven threads (WEB_JOBS sets them; 0: this thread, about 75 s). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { MADD_OVER_SUKUN } from "../src/layout.ts";
import { MAST } from "../src/madd_shapes.ts";
import { measure, measureAll, type Fault } from "../scripts/madd_collisions.ts";
import { loadShaper } from "../scripts/node.ts";
import { workerCount } from "../scripts/pool.ts";
import { BUILT_WHY, builtMadd } from "./madd_built.ts";

const skip = !builtMadd() && BUILT_WHY;
const all = Array.from({ length: 604 }, (_, i) => i + 1);

test("all 604 Warsh pages: no ṭūl sign touches other ink, and each keeps its clearance", { skip, timeout: 600_000 }, async () => {
  const c = await measureAll("warsh", all, workerCount());
  assert.equal(c.pages, 604);
  assert.ok(c.signs > 5000, `${c.signs} signs: the check measured too few`);
  assert.equal(c.touching, 0, JSON.stringify(c.worst.slice(0, 5)));
  assert.ok(c.min >= 20, `closest ${c.min}: ${JSON.stringify(c.worst.slice(0, 3))}`);
  // (last measured, 2026-12-23: 23 within 40 units of other ink, none under 23)
  assert.ok(c.within < 0.02 * c.signs, `${c.within} of ${c.signs} within 40 units`);
});

/** The faults the check must catch, each on pages where the sign stands near other ink (p3, p77: a small alif under the
 *  sign; p15, p497: others). */
const SAMPLE = [3, 15, 77, 497];
const signs = (g: { maddB?: boolean; path?: string }) => g.maddB === true && g.path !== undefined;
const FAULTS: Record<string, Fault> = {
  "the sign forced onto the line above": (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (signs(g) ? { ...g, y: g.y - 0.6 * (dl.height / 15) } : g)) }),
  "no lift, the sign down on the small alif": (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (signs(g) ? { ...g, y: g.y + MAST.lift * g.scale } : g)) }),
};

test("the check catches the faults: a sign on the line above, no lift over a small alif", { skip, timeout: 600_000 }, async () => {
  const ok = await measure("warsh", SAMPLE);
  assert.equal(ok.touching, 0);
  assert.ok(ok.min >= 20, `closest ${ok.min}`);
  const up = await measure("warsh", SAMPLE, FAULTS["the sign forced onto the line above"]);
  assert.ok(up.touching >= 1, `forced up: ${up.touching} touching`);
  const flat = await measure("warsh", SAMPLE, FAULTS["no lift, the sign down on the small alif"]);
  assert.ok(flat.min < 20, `no lift: closest ${flat.min}`);   // (15.8 at 4:4:14: under the 20 every page is held to)
});

/** The līn words read with ṭūl: allowed only with the badal's ṭūl (dabba 201-202), its own option at 10:51:7 too. */
const LIN_TUL = { badal: "tul", "badal@10:51:7": "tul", lin_hamz: "tul" };

test("all 604 Warsh pages: the sign on a līn letter stands clear of its sukūn, in tawassuṭ and in ṭūl", { skip, timeout: 600_000 }, async () => {
  for (const [name, choice] of Object.entries({ tawassuṭ: {}, ṭūl: LIN_TUL })) {
    const c = await measureAll("warsh", all, workerCount(), { signs: "lin", choice });
    assert.ok(c.signs > 250, `${name}: ${c.signs} signs: the check measured too few`);
    assert.equal(c.touching, 0, `${name}: ${JSON.stringify(c.worst.slice(0, 5))}`);
    assert.equal(c.within, 0, `${name}: ${JSON.stringify(c.worst.slice(0, 5))}`);
  }
});

test("the check catches a līn sign set down on its sukūn", { skip, timeout: 600_000 }, async () => {
  const down: Fault = (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (g.slot === "2:20:24" && g.g === maddah ? { ...g, y: g.y + (MADD_OVER_SUKUN + 40) * g.scale } : g)) });
  const maddah = (await loadShaper()).glyphOf(0x0653);
  assert.equal((await measure("warsh", [4], undefined, { signs: "lin" })).touching, 0);
  assert.equal((await measure("warsh", [4], down, { signs: "lin" })).touching, 1);
});

test("all 604 Warsh pages: every lām with taghlīẓ and rāʾ with tarqīq has its one square, clear of other ink", { skip, timeout: 600_000 }, async () => {
  const c = await measureAll("warsh", all, workerCount(), { signs: "squares" });
  assert.equal(c.pages, 604);
  assert.ok(c.signs > 1800, `${c.signs} squares: the check measured too few`);
  assert.equal(c.missing, 0, "squares too few or too many");
  assert.equal(c.touching, 0, JSON.stringify(c.worst.slice(0, 5)));
  // (last measured, 2026-12-23: 1,899 squares, one within 40 units, at 37: the line below, which is not in the square's own search)
  assert.ok(c.min >= 30, `closest ${c.min}: ${JSON.stringify(c.worst.slice(0, 3))}`);
});

test("the check catches squares set too high, one left out and one too many", { skip, timeout: 600_000 }, async () => {
  const what = { signs: "squares" } as const, sq = (g: { mark?: string }) => g.mark === "sound";
  const ok = await measure("warsh", [4], undefined, what);
  assert.deepEqual([ok.touching, ok.missing], [0, 0]);
  assert.ok(ok.signs >= 4, `${ok.signs} squares`);
  const high: Fault = (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (sq(g) ? { ...g, y: g.y - 60 * g.scale } : g)) });
  assert.ok((await measure("warsh", [4], high, what)).touching >= 1);
  const less: Fault = (dl) => ({ ...dl, glyphs: dl.glyphs.filter((g) => g !== dl.glyphs.find(sq)) });
  assert.equal((await measure("warsh", [4], less, what)).missing, 1);
  // (what a small alif after the rāʾ was given too, 2:22:5, before the square was the letter's own glyph's)
  const more: Fault = (dl) => ({ ...dl, glyphs: [...dl.glyphs, dl.glyphs.find((g) => sq(g) && g.slot === "2:22:5")!] });
  assert.equal((await measure("warsh", [4], more, what)).missing, 1);
});

test("the IndoPak script, all 604 Warsh pages: no ṭūl sign touches other ink; each letter with a square has its one", { skip, timeout: 600_000 }, async () => {
  const c = await measureAll("warsh", all, workerCount(), { script: "indopak" });
  assert.ok(c.signs > 5000, `${c.signs} signs: the check measured too few`);
  assert.equal(c.touching, 0, JSON.stringify(c.worst.slice(0, 5)));
  assert.ok(c.min >= 5, `closest ${c.min}: ${JSON.stringify(c.worst.slice(0, 3))}`);   // (ٱلضَّآلِّينَ: beside the next letter's shaddah)
  const q = await measureAll("warsh", all.filter((p) => p % 3 === 1), workerCount(), { signs: "squares", script: "indopak" });
  assert.deepEqual([q.touching, q.missing], [0, 0], JSON.stringify(q.worst.slice(0, 5)));
  // broken input: every sign set down on what is under it
  const down: Fault = (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (g.maddB ? { ...g, y: g.y + 200 * g.scale } : g)) });
  assert.ok((await measure("warsh", [4], down, { script: "indopak" })).touching >= 1);
});
