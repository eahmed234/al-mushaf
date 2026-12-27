/** The readers' letters (src/letters.ts): al-Shāṭibiyyah 45 gives abjad's letters in order, al-Durrah 7 and 8 give each
 *  of the three his aṣl's; who is under whom is mushaf_core/ruwat.py's. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { IMAMS, letterOf, OUTLINES, seal } from "../src/letters.ts";
import { parseRuwatPy, RAWI_LATIN } from "../src/ruwat.ts";

const py = parseRuwatPy(readFileSync(new URL("../../mushaf_core/ruwat.py", import.meta.url), "utf8"));
/** al-Durrah 7: the aṣl of each of the three. */
const ASL: Record<string, string> = { abu_jafar: "nafi", yaqub: "abu_amr", khalaf_ashir: "hamzah" };
const ABJAD = "ابجدهزحطيكلمنصعفضقرست";

/** What a table of letters gets wrong. */
function wrong(table: typeof IMAMS): string[] {
  const out: string[] = [], of = new Map(table.map((i) => [i.qari, i]));
  const said = table.filter((i) => !i.three).map((i) => i.letter + i.ruwat.map(([, l]) => l).join("")).join("");
  if (said !== ABJAD) out.push("the seven are not abjad in order (al-Shāṭibiyyah 45)");
  for (const i of table.filter((x) => x.three)) {
    const asl = of.get(ASL[i.qari])!;
    if (i.letter !== asl.letter || i.ruwat.some(([, l], k) => l !== asl.ruwat[k][1])) out.push(`${i.qari} has not his aṣl's letters (al-Durrah 8)`);
  }
  for (const i of table) if (i.ruwat[0][1] === i.ruwat[1][1]) out.push(`${i.qari}: his two ruwāt share a letter`);
  return out;
}

test("every rāwī has a letter and its outline, under his own imam", () => {
  assert.deepEqual(IMAMS.map((i) => [i.qari, i.ruwat.map(([id]) => id)]), py.qari);
  for (const id of py.ruwat) assert.ok(OUTLINES[letterOf(id)!]?.startsWith("M"), id);
  assert.deepEqual(py.ruwat.toSorted(), Object.keys(RAWI_LATIN).toSorted(), "the twenty the app names");
  const used = new Set(IMAMS.flatMap((i) => [i.letter, ...i.ruwat.map(([, l]) => l)]));
  assert.deepEqual(Object.keys(OUTLINES).toSorted(), [...used].toSorted(), "no outline unused, none missing");
  assert.equal(letterOf("asim"), null);
});

test("the letters are the poems'", () => {
  assert.deepEqual(wrong(IMAMS), []);
  // broken input: a pair swapped, among the seven and among the three
  const swap = (q: string) => IMAMS.map((i) => (i.qari !== q ? i : { ...i, ruwat: [[i.ruwat[0][0], i.ruwat[1][1]], [i.ruwat[1][0], i.ruwat[0][1]]] as [string, string][] }));
  assert.deepEqual(wrong(swap("nafi")), ["the seven are not abjad in order (al-Shāṭibiyyah 45)", "abu_jafar has not his aṣl's letters (al-Durrah 8)"]);
  assert.deepEqual(wrong(swap("yaqub")), ["yaqub has not his aṣl's letters (al-Durrah 8)"]);
});

test("a seal is square for al-Shāṭibiyyah's ruwāt, round for al-Durrah's, filled for the one read", () => {
  const seven = py.ruwat.slice(0, py.seven), three = py.ruwat.slice(py.seven);
  assert.equal(IMAMS.filter((i) => !i.three).length, 7);
  assert.equal(IMAMS.filter((i) => i.three).length, 3);
  for (const id of seven) assert.match(seal(id, false), /^<span class="seal sq" /, id);
  for (const id of three) assert.match(seal(id, true), /^<span class="seal rd on" /, id);
  assert.ok(seal("warsh", true).includes(OUTLINES["ج"]));
  assert.equal(seal("nobody", true), "");
});
