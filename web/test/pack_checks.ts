/**
 * The pack-side corpus checks, shared by global.test.ts, reading.test.ts and test/corpus.ts: the whole choice against
 * a rāwī's built pages (global.test.ts's two loops, one rāwī at a time), and the validity vectors against
 * `globalConflicts` (reading.test.ts).
 */
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { globalConflicts, globalFixes, offered, wholeChoice, type Catalogue } from "../src/options.ts";
import { slimCatalogue } from "../src/publish.ts";
import { pageChoice, resolve, Refused, type Bundle, type Choice, type Pack } from "../src/pack.ts";
import { need, REPO } from "../scripts/node.ts";
import { PACK_HOW } from "./packs.ts";
import { SectionsFailed } from "./sections.ts";

/** The build read: build/pack/, or PACK_DIR's (a scratch build of some ruwāt, as test/packs.ts). */
const BUILT = process.env.PACK_DIR ?? join(REPO, "build/pack");
export const OPT = join(BUILT, "options"), PACKS = join(BUILT, "madinah15");

export const cat = (rawi: string): Catalogue => slimCatalogue(JSON.parse(readFileSync(join(OPT, `${rawi}.json`), "utf8")));
const bundleFiles = (rawi: string): string[] => {
  const dir = need(join(PACKS, rawi), PACK_HOW);
  return readdirSync(dir).filter((f) => f.endsWith(".json")).sort().map((f) => join(dir, f));
};
/** The rāwī's pages cut to what refuses a choice: `resolve` throws Refused from a page's keys, ties and constraints, before
 *  it reads a word (the view it then builds is the vectors' and the proof's to check). */
export function allPacks(rawi: string): Pack[] {
  return bundleFiles(rawi).flatMap((f) => Object.values((JSON.parse(readFileSync(f, "utf8")) as Bundle).pages)).map(refusalOf);
}
export const refusalOf = ({ page, rawi, keys, tied, as_base, constraints }: Pack): Pack =>
  ({ page, rawi, keys, tied, as_base, constraints, view: { lines: [] }, var: {} });
/** The pages that refuse the whole choice (a refusal of any kind: a constraint, or a wajh the page lacks). */
export function refusedOn(packs: Pack[], c: Catalogue, choice: Choice): number[] {
  const whole = wholeChoice(c, choice);
  const out: number[] = [];
  for (const p of packs) {
    try { resolve(p, pageChoice(p, whole).choice); } catch (e) { if (!(e instanceof Refused)) throw e; out.push(p.page); }
  }
  return out;
}
export const wujuhOf = (c: Catalogue, key: string): string[] => {
  const k = c.keys.find((x) => x.key === key);
  if (!k) return [];
  const all = [...k.wujuh.map((w) => w.wajh)];
  for (const v of k.wujuh_vary ?? []) for (const w of v.wujuh) if (!all.includes(w)) all.push(w);
  return all;
};

/** The rows only the whole reading has, by the catalogue: those with a position on a farsh word, which no page binds
 *  (engine/src/pack.rs `rows_of`), so no page refuses what they refuse. */
export function wholeOnly(c: Catalogue): Set<string> {
  const farsh = new Set(c.keys.filter((k) => k.kind === "farsh").map((k) => k.key));
  return new Set((c.relations?.rows ?? []).filter((r) => r.over.some((p) => farsh.has(p.key))).map((r) => r.id));
}
/** Does the global check refuse the choice by a row a page can have? */
export const refusedByPageRows = (c: Catalogue, choice: Choice): boolean => {
  const only = wholeOnly(c);
  return globalConflicts(c, choice).some((g) => !only.has(g.constraint.id));
};

/** The rāwī with enforced constraints, in name order; then the readings beside the twenty (their ids have a hyphen), so
 *  that the random choices drawn for the twenty in turn stay what they were. */
export const ruwatWithConstraints = (): string[] =>
  readdirSync(OPT).filter((f) => f.endsWith(".json")).map((f) => f.slice(0, -5)).sort((a, b) => +a.includes("-") - +b.includes("-") || (a < b ? -1 : 1))
    .filter((r) => cat(r).constraints.enforced.length);

/** The random choices of global.test.ts's second loop: 40 for each rāwī in name order, drawn from one generator
 *  (seed 11) that runs on from one rāwī to the next, so a rāwī's choices are what the whole loop would make. */
export function randomChoices(ruwat: string[]): Record<string, Record<string, string>[]> {
  let seed = 11;
  const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31);
  const out: Record<string, Record<string, string>[]> = {};
  for (const rawi of ruwat) {
    const c = cat(rawi);
    const keys = c.keys.filter((k) => offered(k) && k.kind === "usul");
    out[rawi] = [];
    for (let i = 0; i < 40; i++) {
      const choice: Record<string, string> = {};
      for (const k of keys) if (rnd() < 0.5) { const ws = wujuhOf(c, k.key); choice[k.key] = ws[Math.floor(rnd() * ws.length)]; }
      out[rawi].push(choice);
    }
  }
  return out;
}

/** Every pair of wujūh of every enforced constraint's two keys of a rāwī, as the choices to try. */
export function constraintPairs(c: Catalogue): Record<string, string>[] {
  const out: Record<string, string>[] = [];
  for (const con of c.constraints.enforced) {
    const [a, b] = con.cats;
    for (const wa of wujuhOf(c, a)) for (const wb of wujuhOf(c, b)) out.push({ [a]: wa, [b]: wb });
  }
  return out;
}
/** The constraints of a rāwī that bind on no built page, as report lines. */
export const unboundOf = (rawi: string, c: Catalogue): string[] =>
  c.constraints.enforced.filter((con) => !con.binds.length).map((con) => `${rawi} ${con.id}: binds on no built page`);

/** What an item of the `global` unit adds to global.test.ts's totals. */
export interface GlobalContribution {
  pairs: number;
  refused: number;
  unbound: number;
  report: string[];
  random: number;
  randomRefused: number;
}
const none = (): GlobalContribution => ({ pairs: 0, refused: 0, unbound: 0, report: [], random: 0, randomRefused: 0 });

/** global.test.ts's first loop on some of a rāwī's pairs: the global check, its rows that only the whole reading has
 *  apart (`wholeOnly`), refuses exactly when some built page refuses. Throws a `pairs:` failure on a disagreement. */
export function checkPairs(rawi: string, packs: Pack[], pairs: Record<string, string>[]): GlobalContribution {
  const out = none();
  const c = cat(rawi);
  try {
    for (const choice of pairs) {
      const g = refusedByPageRows(c, choice);
      const pages = refusedOn(packs, c, choice);
      out.pairs++;
      if (g) out.refused++;
      assert.equal(g, pages.length > 0, `${rawi} ${JSON.stringify(choice)}: global ${g ? "refuses" : "allows"}, pages refusing: ${pages.slice(0, 5)}`);
    }
  } catch (e) {
    throw new SectionsFailed([`pairs: ${e instanceof Error ? e.message : e}`]);
  }
  return out;
}

/** global.test.ts's second loop on some of a rāwī's random choices, and the fixes of the refused ones. Throws a
 *  `random:` failure on a disagreement. */
export function checkRandom(rawi: string, packs: Pack[], choices: Record<string, string>[]): GlobalContribution {
  const out = none();
  const c = cat(rawi);
  try {
    for (const choice of choices) {
      const g = refusedByPageRows(c, choice);
      const pages = refusedOn(packs, c, choice);
      out.random++;
      if (g) out.randomRefused++;
      assert.equal(g, pages.length > 0, `${rawi} ${JSON.stringify(choice)}: global ${g}, pages ${pages.slice(0, 5)}`);
      if (g) {
        for (const f of globalFixes(c, choice, null)) assert.deepEqual(refusedOn(packs, c, { ...choice, ...f.set }), [], `fix ${JSON.stringify(f.set)}`);
      }
    }
  } catch (e) {
    throw new SectionsFailed([`random: ${e instanceof Error ? e.message : e}`]);
  }
  return out;
}

// --- the validity vectors of a model build ----------------------------------------------------------------

export const MODEL = (): string => process.env.MODEL_PACK ?? join(REPO, "build/pack");
export const VECTORS_HOW = "build the packs and their vectors with ./mushaf build (some ruwāt elsewhere: ./mushaf build " +
  "RAWI … --out DIR, then MODEL_PACK=DIR/pack npm test)";
export interface Vec { keys: [string, string[]][]; left: [string, string[]][]; waqf: string[] | null; count: number; refused: string; rows: Record<string, string[]>; partial: [Record<string, string>, string[]][] }

export const ids = (c: Catalogue, ch: Record<string, string>) => [...new Set(globalConflicts(c, ch).map((g) => g.constraint.id))].sort();

/** The vectors' file (`vectors/validity.json` of the model build), or null when it is not there. */
export function readVectors(): Record<string, Vec> | null {
  try {
    return JSON.parse(readFileSync(join(MODEL(), "vectors/validity.json"), "utf8")).ruwat as Record<string, Vec>;
  } catch (e) {
    if ((e as NodeJS.ErrnoException).code === "ENOENT") return null;
    throw e;
  }
}
/** The slim catalogue of a rāwī in the model build, or null when a catalogue has no `relations` (an old build). */
export const modelCatalogue = (r: string): Catalogue => slimCatalogue(JSON.parse(readFileSync(join(MODEL(), `options/${r}.json`), "utf8")));

export function vectorData(): { cats: Map<string, Catalogue>; vec: Record<string, Vec> } | null {
  const vec = readVectors();
  if (!vec) return null;
  const cats = new Map<string, Catalogue>();
  for (const r of Object.keys(vec)) {
    const c = modelCatalogue(r);
    if (!c.relations) return null;
    cats.set(r, c);
  }
  return { cats, vec };
}

/** Selection n of the vectors: the keys' wujūh, the last key fastest, the stop label (unset first) fastest of all. */
export function selection(v: Vec, n: number): Record<string, string> {
  const out: Record<string, string> = {};
  if (v.waqf) {
    const j = n % (v.waqf.length + 1);
    n = Math.floor(n / (v.waqf.length + 1));
    if (j) out.waqf = v.waqf[j - 1];
  }
  for (let i = v.keys.length - 1; i >= 0; i--) {
    const [k, ws] = v.keys[i];
    out[k] = ws[n % ws.length];
    n = Math.floor(n / ws.length);
  }
  return out;
}

/** The catalogue of a rāwī with one thing wrong, for the broken-input scans of reading.test.ts "the vectors catch":
 *  `binds` keeps today's check over binds alone, `drop` a row dropped, `cut` a tuple removed. */
export function brokenCatalogue(variant: string, c: Catalogue): Catalogue {
  if (variant === "binds") {
    const b = { ...c };
    delete b.relations;
    return b;
  }
  const out = structuredClone(c);
  if (variant === "drop") out.relations!.rows = out.relations!.rows.filter((x) => x.id !== "warsh_alan_badal_10_91_1");
  else if (variant === "cut") {
    const row = out.relations!.rows.find((x) => x.id === "warsh_badal_lin")!;
    row.allowed = row.allowed.slice(1);
  } else throw new Error(`no broken catalogue ${variant}`);
  return out;
}
/** A made-whole that skips the keys the choice leaves unset: only the set keys (and their ties) on the rows. */
export const skipUnset = (cat: Catalogue, ch: Record<string, string>) => {
  const only = { ...cat, keys: cat.keys.filter((k) => Object.hasOwn(ch, k.key) || (k.tied_to ?? []).some((p) => Object.hasOwn(ch, p))) };
  return globalConflicts(only, ch).length > 0;
};

/** The selections [from, to) of the vectors where `judge` and the vectors disagree. */
export function mismatchesIn(c: Catalogue, v: Vec, from: number, to: number, judge = (cat: Catalogue, ch: Record<string, string>) => globalConflicts(cat, ch).length > 0): number {
  let n = 0;
  for (let i = from; i < Math.min(to, v.count); i++) if (judge(c, selection(v, i)) !== (v.refused[i] === "1")) n++;
  return n;
}
/** The partial choices of the vectors where `judge` and the vectors disagree. */
export function partialMismatches(c: Catalogue, v: Vec, judge = (cat: Catalogue, ch: Record<string, string>) => globalConflicts(cat, ch).length > 0): number {
  let n = 0;
  for (const [ch, rows] of v.partial) if (judge(c, ch) !== rows.length > 0) n++;
  return n;
}

/** reading.test.ts "the web's global check equals the whole reading", the selections [from, to) of one rāwī: the
 *  global check and the vectors agree on each. Throws a `vectors:` failure on a disagreement. */
export function checkVectorsFull(r: string, c: Catalogue, v: Vec, from: number, to: number): { n: number; refused: number } {
  try {
    assert.equal(v.refused.length, v.count);
    assert.equal(mismatchesIn(c, v, from, to), 0, `${r} selections ${from}-${to}: the global check and the vectors differ`);
  } catch (e) {
    throw new SectionsFailed([`vectors: ${e instanceof Error ? e.message : e}`]);
  }
  return { n: Math.min(to, v.count) - from, refused: v.refused.slice(from, to).split("").filter((x) => x === "1").length };
}
/** The rest of the same test for one rāwī: the partial choices, and the rows named at some selections. */
export function checkVectorsRows(r: string, c: Catalogue, v: Vec): { partial: number; rows: number } {
  try {
    assert.equal(partialMismatches(c, v), 0, `${r}: a partial choice the global check and the vectors judge differently`);
    for (const [n, rows] of Object.entries(v.rows)) assert.deepEqual(ids(c, selection(v, +n)), rows, `${r} #${n}`);
    for (const [ch, rows] of v.partial) assert.deepEqual(ids(c, ch), rows, `${r} ${JSON.stringify(ch)}`);
  } catch (e) {
    throw new SectionsFailed([`vectors: ${e instanceof Error ? e.message : e}`]);
  }
  return { partial: v.partial.length, rows: Object.keys(v.rows).length };
}
