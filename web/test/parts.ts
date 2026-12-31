/**
 * The web checks in parts, for machines that run at the same time (`npm test -- --part 2/6`, .github/workflows/ci.yml): every
 * corpus unit (corpus_units.ts) and every test file is in exactly one part, and a test file that reads units is with them.
 *
 * The units that share a test file stay together; the groups go, the dearest first, to the part that has the least to do, and the
 * test files that read no unit fill the parts up. Nothing is listed by hand but a unit's `tests`: a new test file is in a part
 * the day it is written, and one that reads a unit it is not named for fails there (corpus.ts `corpus`).
 */
import { readdirSync } from "node:fs";
import { UNITS, type UnitEntry } from "./corpus_units.ts";

export interface Part { units: string[]; files: string[]; cost: number }

/** What a test file takes, in seconds of CPU on a CI machine (a unit's `cost` is in the same measure): the slow ones, as
 *  measured (build/web_test_cpu.txt has the last run's), and FILE_COST for each of the rest. */
const FILE_COSTS: Record<string, number> = {
  "corpus.test.ts": 22, "settle.test.ts": 17, "indopak.test.ts": 12, "decisions.test.ts": 11, "sign_forms.test.ts": 10,
  "pause_signs.test.ts": 9, "header.test.ts": 9, "reading.test.ts": 8, "pack.test.ts": 7, "stopset.test.ts": 5,
  "shelve.test.ts": 5, "stopgroups.test.ts": 5, "stop_signs.test.ts": 5,
};
const FILE_COST = 2;

export const testFiles = (): string[] => readdirSync(import.meta.dirname).filter((f) => f.endsWith(".test.ts")).sort();

/** The units that must run together: those that share a test file, directly or through others. */
function groups(units: Record<string, Pick<UnitEntry, "tests" | "cost">>): string[][] {
  const out: string[][] = [];
  for (const id of Object.keys(units)) {
    const near = out.filter((g) => g.some((o) => units[o].tests.some((t) => units[id].tests.includes(t))));
    for (const g of near) out.splice(out.indexOf(g), 1);
    out.push([...near.flat(), id]);
  }
  return out;
}

/** The checks in `n` parts. */
export function parts(n: number, units: Record<string, Pick<UnitEntry, "tests" | "cost">> = UNITS, files: string[] = testFiles()): Part[] {
  if (!Number.isInteger(n) || n < 1) throw new Error(`parts: ${n} is no number of parts`);
  const missing = Object.entries(units).flatMap(([id, u]) => u.tests.filter((t) => !files.includes(t)).map((t) => `${id}: ${t}`));
  if (missing.length) throw new Error(`parts: no such test file (corpus_units.ts \`tests\`): ${missing.join(", ")}`);
  const out: Part[] = Array.from({ length: n }, () => ({ units: [], files: [], cost: 0 }));
  const least = () => out.reduce((a, p) => (p.cost < a.cost ? p : a));
  const fileCost = (f: string) => FILE_COSTS[f] ?? FILE_COST;
  const testsOf = (g: string[]) => [...new Set(g.flatMap((id) => units[id].tests))];
  const cost = (g: string[]) => g.reduce((a, id) => a + units[id].cost, 0) + testsOf(g).reduce((a, f) => a + fileCost(f), 0);
  for (const g of groups(units).sort((a, b) => cost(b) - cost(a))) {
    const p = least();
    p.units.push(...g);
    p.files.push(...testsOf(g));
    p.cost += cost(g);
  }
  const read = new Set(Object.values(units).flatMap((u) => u.tests));
  for (const f of files.filter((x) => !read.has(x)).sort((a, b) => fileCost(b) - fileCost(a))) {
    const p = least();
    p.files.push(f);
    p.cost += fileCost(f);
  }
  return out;
}

/** The part an argument `k/n` names. */
export function partOf(arg: string): Part {
  const [, k, n] = /^([1-9]\d*)\/([1-9]\d*)$/.exec(arg) ?? [];
  if (!k || +k > +n) throw new Error(`--part ${arg}: a part is k/n, such as 2/6`);
  return parts(+n)[+k - 1];
}
