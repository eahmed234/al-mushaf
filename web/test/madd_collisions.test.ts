/** The madd signs against other ink over every page of Warsh, and over every page once among the other nineteen ruwāt, as the
 *  reader draws it (scripts/madd_collisions.ts): no ṭūl sign, no sign of either length on a līn letter, and no square under a lām
 *  or a rāʾ touches another glyph, the line above or below included, and the closest keeps its clearance. The pages are measured by
 *  the corpus runner (test/corpus_units.ts, unit `madd`: `SWEEPS`), whose totals are read here; the faults the check must catch are
 *  put in here, on a few pages. Needs the packs and the madd data of every page layout (`./mushaf build`). All
 *  pages of all twenty: `node scripts/madd_collisions.ts --rawi all`, a few minutes. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { MADD_OVER_SUKUN } from "../src/layout.ts";
import { MAST } from "../src/madd_shapes.ts";
import { measure, type ByKind, type Fault } from "../scripts/madd_collisions.ts";
import { loadIndopak, loadShaper } from "../scripts/node.ts";
import { usable, noFailures } from "./corpus.ts";
import { pageTest } from "./page_test.ts";
import { others, sweepOf, SWEEPS } from "./units/madd.ts";
import { BUILT_WHY, builtMadd } from "./madd_built.ts";

const skip = !builtMadd() && BUILT_WHY;

/** What a sweep of the corpus runner measured over its pages. */
async function swept(name: keyof typeof SWEEPS): Promise<ByKind> {
  const r = await usable("madd");
  noFailures(r);
  return sweepOf(r.contrib, name);
}

pageTest("all 604 Warsh pages: no ṭūl sign touches other ink, and each keeps its clearance", { skip, timeout: 600_000 }, async () => {
  const { tul, tawassut } = await swept("warsh"), c = tul!;
  assert.equal(tawassut!.touching, 0);
  assert.ok(tawassut!.min >= 19, `closest maddah ${tawassut!.min}: ${JSON.stringify(tawassut!.worst.slice(0, 3))}`);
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

pageTest("all 604 of Khallād's, whose muttaṣil and munfaṣil are ṭūl: no sign touches other ink", { skip, timeout: 600_000 }, async () => {
  const c = (await swept("khallad")).tul!;
  assert.equal(c.pages, 604);
  assert.ok(c.signs > 5000, `${c.signs} signs: the check measured too few`);
  assert.equal(c.touching, 0, JSON.stringify(c.worst.slice(0, 5)));
  assert.ok(c.min >= 20, `closest ${c.min}: ${JSON.stringify(c.worst.slice(0, 3))}`);   // (2:98:8, p. 15: off the kāf's arm)
});

/** The ṭūl signs and the ordinary maddahs of the pages the other nineteen share (either is moved where it comes nearer than
 *  20; 19 here: the move is by points along the sign, the measure by its outline). */
async function bothSigns(sweep: "others" | "others13_indopak" | "others16_indopak" | "others15_indopak", pages: number): Promise<void> {
  const got = await swept(sweep);
  for (const [signs, least, clear] of [["tul", 600, 20], ["tawassut", 2000, 19]] as const) {
    const c = got[signs]!;
    assert.equal(c.pages, pages);
    assert.ok(c.signs > least, `${c.signs} ${signs}: the check measured too few`);
    assert.equal(c.touching, 0, `${signs}: ${JSON.stringify(c.worst.slice(0, 5))}`);
    assert.ok(c.min >= clear, `${signs}: closest ${c.min}: ${JSON.stringify(c.worst.slice(0, 3))}`);
  }
}

pageTest("the other nineteen ruwāt, every page once: no ṭūl sign and no ordinary maddah touches other ink", { skip, timeout: 600_000 }, async () => {
  assert.equal(others().length, 19);
  await bothSigns("others", 604);
});

pageTest("the same on the 13-line pages, in the IndoPak script with the IndoPak pause signs", { skip: skip || (!builtMadd("hafs", "indopak13") && BUILT_WHY), timeout: 600_000 }, async () => {
  const { what } = SWEEPS.others13_indopak;
  await bothSigns("others13_indopak", 847);
  // broken input: the sign back where the font has its maddah, against the shaddah beside it (1:7:9)
  const back: Fault = (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (g.maddB ? { ...g, x: g.x - 24 * g.scale } : g)) });
  assert.ok((await measure("hafs", [2], undefined, what)).min >= 20);
  assert.ok((await measure("hafs", [2], back, what)).min < 20);
});

pageTest("the same on the 16-line pages", { skip: skip || (!builtMadd("hafs", "indopak16") && BUILT_WHY), timeout: 600_000 }, async () => {
  await bothSigns("others16_indopak", 548);
});

pageTest("the same on the Indo-Pak print's 15-line pages", { skip: skip || (!builtMadd("hafs", "indopak15") && BUILT_WHY), timeout: 600_000 }, async () => {
  await bothSigns("others15_indopak", 610);
});

test("a maddah over a sukūn that the IndoPak font places itself stays there (3:49:11), clear of the shaddah", { skip: skip || (!builtMadd("hafs", "indopak13") && BUILT_WHY), timeout: 600_000 }, async () => {
  const what = { layout: "indopak13", script: "indopak", signs: "tawassut" } as const;
  assert.equal((await measure("hafs", [77], undefined, what)).touching, 0);
  // broken input: lifted as over the Madinah font's sukūn
  const maddah = (await loadIndopak()).glyphOf(0x0653);
  const lifted: Fault = (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (g.slot === "3:49:11" && g.g === maddah ? { ...g, y: g.y - 60 * g.scale } : g)) });
  assert.equal((await measure("hafs", [77], lifted, what)).touching, 1);
});

test("the short maddah that stands for the length in the IndoPak script is moved off the fatḥah beside it (18:98:11)", { skip: skip || (!builtMadd("hafs", "indopak13") && BUILT_WHY), timeout: 600_000 }, async () => {
  const what = { layout: "indopak13", script: "indopak", signs: "tawassut" } as const;
  const c = await measure("hafs", [424], undefined, what);
  assert.equal(c.touching, 0);
  assert.ok(c.min >= 19, `closest ${c.min}`);
  // broken input: back towards the font's place for it
  const maddah = (await loadIndopak()).glyphOf(0x0653);
  const back: Fault = (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (g.slot === "18:98:11" && g.g === maddah ? { ...g, x: g.x + 48 * g.scale } : g)) });
  assert.equal((await measure("hafs", [424], back, what)).touching, 1);
});

pageTest("all 604 Warsh pages: the sign on a līn letter stands clear of its sukūn, in tawassuṭ and in ṭūl", { skip, timeout: 600_000 }, async () => {
  for (const [name, sweep] of [["tawassuṭ", "warsh"], ["ṭūl", "warsh_lin_tul"]] as const) {
    const c = (await swept(sweep)).lin!;
    assert.equal(c.pages, 604);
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

pageTest("all 604 Warsh pages: every lām with taghlīẓ and rāʾ with tarqīq has its one square, clear of other ink", { skip, timeout: 600_000 }, async () => {
  const c = (await swept("warsh")).squares!;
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

pageTest("the IndoPak script, all 604 Warsh pages: no ṭūl sign touches other ink; each letter with a square has its one", { skip, timeout: 600_000 }, async () => {
  const { tul: c, squares: q } = await swept("warsh_indopak") as Required<ByKind>;
  assert.deepEqual([c.pages, q.pages], [604, 604]);
  assert.ok(c.signs > 5000, `${c.signs} signs: the check measured too few`);
  assert.equal(c.touching, 0, JSON.stringify(c.worst.slice(0, 5)));
  assert.ok(c.min >= 20, `closest ${c.min}: ${JSON.stringify(c.worst.slice(0, 3))}`);
  assert.deepEqual([q.touching, q.missing], [0, 0], JSON.stringify(q.worst.slice(0, 5)));
  // broken input: every sign set down on what is under it
  const down: Fault = (dl) => ({ ...dl, glyphs: dl.glyphs.map((g) => (g.maddB ? { ...g, y: g.y + 200 * g.scale } : g)) });
  assert.ok((await measure("warsh", [4], down, { script: "indopak" })).touching >= 1);
});
