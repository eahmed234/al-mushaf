/** The web checks in parts (parts.ts): together they are all of them, each once, a unit with the test files that read it. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { UNITS } from "./corpus_units.ts";
import { partOf, parts, testFiles, type Part } from "./parts.ts";

/** What is wrong with a split of the checks. */
function faults(split: Part[], files = testFiles(), units: Record<string, { tests: string[] }> = UNITS): string[] {
  const out: string[] = [];
  for (const [what, all, got] of [["unit", Object.keys(units), split.map((p) => p.units)], ["file", files, split.map((p) => p.files)]] as const) {
    for (const x of all) {
      const n = got.flat().filter((y) => y === x).length;
      if (n !== 1) out.push(`${what} ${x} is in ${n} parts`);
    }
    out.push(...got.flat().filter((x) => !all.includes(x)).map((x) => `${what} ${x} is not one of the checks`));
  }
  for (const p of split) for (const u of p.units) for (const t of units[u].tests) if (!p.files.includes(t)) out.push(`${t} is not with its unit ${u}`);
  return out;
}

test("in any number of parts, every unit and every test file is in one, and with the units it reads", () => {
  for (let n = 1; n <= 12; n++) {
    const split = parts(n);
    assert.equal(split.length, n);
    assert.deepEqual(faults(split), [], `${n} parts`);
    assert.deepEqual(split.map((_, i) => partOf(`${i + 1}/${n}`)), split);
  }
  assert.ok(testFiles().length > 50);
});

/** The parts that take more than a tenth over the mean: each makes the run wait for it. */
const slow = (split: Part[]) => {
  const mean = split.reduce((a, p) => a + p.cost, 0) / split.length;
  return split.flatMap((p, i) => (p.cost > 1.1 * mean ? [`part ${i + 1}: ${p.cost} s, the mean is ${Math.round(mean)} s`] : []));
};

test("no part of CI's six takes much more than the others", (t) => {
  t.diagnostic(parts(6).map((p) => `${p.cost} s`).join(", "));
  assert.deepEqual(slow(parts(6)), []);
  // broken input: one unit with all the work of the rest is found
  assert.match(slow(parts(6, { ...UNITS, views: { tests: UNITS.views.tests, cost: 2000 } })).join(), /^part 1: \d+ s, the mean/);
});

test("broken inputs: a unit left out, a file twice, a test file away from its unit, a file that is not there, no such part", () => {
  const change = (f: (s: Part[]) => void) => { const s = structuredClone(parts(6)); f(s); return faults(s); };
  assert.match(change((s) => s[0].units.pop()).join(), /is in 0 parts/);
  assert.match(change((s) => s[1].files.push(s[0].files[0])).join(), /is in 2 parts/);
  const moved = change((s) => { const p = s.find((x) => x.units.includes("madd"))!, o = s.find((x) => x !== p)!, f = "madd_collisions.test.ts"; p.files.splice(p.files.indexOf(f), 1); o.files.push(f); });
  assert.deepEqual(moved, ["madd_collisions.test.ts is not with its unit madd"]);
  assert.throws(() => parts(2, { ...UNITS, x: { tests: ["gone.test.ts"], cost: 1 } }), /no such test file.*x: gone\.test\.ts/);
  for (const bad of ["0/3", "4/3", "2", "a/b", "1/0", ""]) assert.throws(() => partOf(bad), /a part is k\/n/, bad);
  assert.throws(() => parts(0), /no number of parts/);
});

test("the test files that read a unit by its name are those the unit names", () => {
  // (one that reads it by a variable is caught when it runs: corpus.ts `corpus`)
  let n = 0;
  for (const f of testFiles()) for (const m of readFileSync(join(import.meta.dirname, f), "utf8").matchAll(/\b(?:usable|signsOver)\("(\w+)"\)/g)) {
    assert.ok(UNITS[m[1]]?.tests.includes(f), `${f} reads ${m[1]}`);
    n++;
  }
  assert.ok(n > 15, `${n} reads`);
});
