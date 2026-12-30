/** The madd signs at every length that can be chosen (test/madd_collisions.test.ts reads the defaults): for every rāwī with
 *  madd data, each length of each graded madd kind, both forms of the sign, none touching other ink (test/corpus_units.ts,
 *  unit `madd_lengths`: `LENGTH_SWEEPS`); the faults the check must catch are put in here, on a page each. Needs the packs
 *  and the madd data (`./mushaf build`). From the command line: `node scripts/madd_collisions.ts --rawi all --lengths`. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { LINE_CLEARED, SMALL_CENTRED, type DrawList } from "../src/layout.ts";
import { lineNeeds } from "../src/setting.ts";
import { lengthChoices, measure, type ByKind } from "../scripts/madd_collisions.ts";
import { loadIndopak } from "../scripts/node.ts";
import { usable, noFailures } from "./corpus.ts";
import { sweepOf, LENGTH_SWEEPS } from "./corpus_units.ts";
import { BUILT_WHY, builtMadd } from "./madd_built.ts";

const skip = !builtMadd() && BUILT_WHY;

/** What a sweep of the corpus runner measured over its pages. */
async function swept(name: keyof typeof LENGTH_SWEEPS): Promise<ByKind> {
  const r = await usable("madd_lengths");
  noFailures(r);
  return sweepOf(r.contrib, name);
}

/** A sweep of length choices: both forms of the sign, none touching and the closest at least `clear`. */
async function atEveryLength(name: keyof typeof LENGTH_SWEEPS, clear: { tul: number; tawassut: number }): Promise<void> {
  const got = await swept(name);
  for (const signs of ["tul", "tawassut"] as const) {
    const c = got[signs]!;
    assert.ok(c.pages > 1000 && c.signs > 1000, `${c.pages} pages, ${c.signs} ${signs}: the check measured too few`);
    assert.equal(c.touching, 0, `${signs}: ${JSON.stringify(c.worst.slice(0, 5))}`);
    assert.ok(c.min >= clear[signs], `${signs}: closest ${c.min}: ${JSON.stringify(c.worst.slice(0, 3))}`);
  }
}

test("every length a rāwī can choose for each graded madd kind: no maddah and no ṭūl sign touches other ink", { skip, timeout: 600_000 }, async () => {
  // (the ṭūl sign's second clearance, TUL_CLEAR: at 43:58:2, p. 493, no place in reach has the first)
  await atEveryLength("lengths", { tul: 14, tawassut: 9 });
});

test("the check catches a sign held to its own word alone: Warsh's badal with tawassuṭ on the round zero before it (54:2:3, p. 528)", { skip, timeout: 600_000 }, async () => {
  const tawassut = lengthChoices("warsh").find((l) => l.name === "2 alifs")!;
  assert.deepEqual([tawassut.choice.badal, tawassut.choice.imala_ya, tawassut.pages.includes(528)], ["tawassut", "taqlil", true]);
  const what = { signs: "tawassut", choice: tawassut.choice } as const;
  assert.ok((await measure("warsh", [528], undefined, what)).min >= 9);
  LINE_CLEARED.on = false;
  try {
    const c = await measure("warsh", [528], undefined, what);
    assert.deepEqual([c.touching, c.worst[0].slot, c.worst[0].other], [1, "54:2:3", "54:2:2"]);
  } finally {
    LINE_CLEARED.on = true;
  }
});

const no15 = skip || (!builtMadd("hafs", "indopak15") && BUILT_WHY), no16 = skip || (!builtMadd("hafs", "indopak16") && BUILT_WHY);
const INDOPAK15 = { layout: "indopak15", script: "indopak", pauses: "indopak" } as const;

test("the same lengths of Warsh's in the IndoPak script, and Khallād's ṭūl signs on the 16-line pages", { skip: no15 || no16, timeout: 600_000 }, async () => {
  // (no sign touches; the closest are by a tashīl's dot or a small alif of its own word, where no place in reach has more)
  await atEveryLength("lengths15_indopak", { tul: 7, tawassut: 8 });
  const c = (await swept("khallad16_indopak")).tul!;
  assert.equal(c.pages, 548);
  assert.equal(c.touching, 0, JSON.stringify(c.worst.slice(0, 5)));
  assert.ok(c.min >= 8, `closest ${c.min}: ${JSON.stringify(c.worst.slice(0, 3))}`);
});

test("the check catches a badal's sign left on the yāʾ before its hamzah (IndoPak script, 2:61:52)", { skip: no15, timeout: 600_000 }, async () => {
  const what = { ...INDOPAK15, signs: "tawassut", choice: lengthChoices("warsh", "indopak15").find((l) => l.name === "2 alifs")!.choice } as const;
  assert.equal((await measure("warsh", [10], undefined, what)).touching, 0);
  SMALL_CENTRED.on = false;
  try {
    assert.equal((await measure("warsh", [10], undefined, what)).touching, 1);
  } finally {
    SMALL_CENTRED.on = true;
  }
});

test("a gap between lines counts a ṭūl sign as it is drawn, with its upright (53:37:3, 16-line p. 476)", { skip: no16, timeout: 600_000 }, async () => {
  let dl: DrawList | undefined;
  await measure("khallad", [476], (d) => (dl = d), { layout: "indopak16", script: "indopak", pauses: "indopak" });
  const shaper = await loadIndopak(), need = (d: DrawList) => lineNeeds(shaper, d).reduce((a, x) => a + x, 0);
  // broken input: each sign measured as the maddah it is made of
  assert.ok(need(dl!) > need({ ...dl!, glyphs: dl!.glyphs.map(({ path: _, ...g }) => g) }));
});
