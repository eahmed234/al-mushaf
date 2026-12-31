/** The units that draw nothing: `global` and `reading`, a rāwī's choices held to his packs and to the model's vectors. */
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Catalogue } from "../../src/options.ts";
import type { Pack } from "../../src/pack.ts";
import { allPacks, brokenCatalogue, cat, checkPairs, checkRandom, checkVectorsFull, checkVectorsRows, constraintPairs, mismatchesIn, modelCatalogue, MODEL, OPT, partialMismatches, randomChoices, readVectors, ruwatWithConstraints, skipUnset, unboundOf, vectorData, type Vec } from "../pack_checks.ts";
import { one, sha256, type Unit } from "./unit.ts";

// --- global: global.test.ts, a rāwī's pairs and random choices in small items ----------------------------------------------

const PAIRS = 6, RANDOMS = 4;
interface PackSet { packs: Pack[]; hash: string; catHash: string; pairs: Record<string, string>[]; unbound: string[] }
const packSets = new Map<string, PackSet>();
function packSet(rawi: string): PackSet {
  let s = packSets.get(rawi);
  if (!s) {
    const packs = allPacks(rawi);
    // the key is what refuses a choice (pack_checks.ts refusalOf): a page whose words alone changed refuses the same ones
    const h = createHash("sha256");
    for (const p of packs) h.update(JSON.stringify(p));
    const c = cat(rawi);
    s = { packs, hash: h.digest("hex"), catHash: sha256(readFileSync(join(OPT, `${rawi}.json`))), pairs: constraintPairs(c), unbound: unboundOf(rawi, c) };
    packSets.set(rawi, s);
  }
  return s;
}
let choicesAll: ReturnType<typeof randomChoices> | undefined;
export const global: Unit = {
  id: "global",
  files: [],
  items() {
    const out: string[] = [];
    for (const rawi of ruwatWithConstraints()) {
      const c = cat(rawi);
      out.push(`${rawi}|unbound`);
      for (let i = 0; i * PAIRS < constraintPairs(c).length; i++) out.push(`${rawi}|pairs|${i}`);
      for (let i = 0; i * RANDOMS < 40; i++) out.push(`${rawi}|random|${i}`);
    }
    return out;
  },
  chunk: 16,
  weight: 9,
  group: (id) => id.split("|")[0],   // (a rāwī's packs are read once for the items of a job)
  prepare(id) {
    const [rawi, kind, n] = id.split("|");
    const s = packSet(rawi);
    if (kind === "unbound") return one(sha256(s.catHash, JSON.stringify(s.unbound)), () => ({ ...EMPTY_GLOBAL, unbound: s.unbound.length, report: s.unbound }));
    if (kind === "pairs") {
      const pairs = s.pairs.slice(+n * PAIRS, (+n + 1) * PAIRS);
      return one(sha256(s.catHash, s.hash, JSON.stringify(pairs)), () => checkPairs(rawi, s.packs, pairs));
    }
    choicesAll ??= randomChoices(ruwatWithConstraints());
    const choices = choicesAll[rawi].slice(+n * RANDOMS, (+n + 1) * RANDOMS);
    return one(sha256(s.catHash, s.hash, JSON.stringify(choices)), () => checkRandom(rawi, s.packs, choices));
  },
};
const EMPTY_GLOBAL = { pairs: 0, refused: 0, unbound: 0, report: [] as string[], random: 0, randomRefused: 0 };

// --- reading: reading.test.ts, the vectors of the model build in ranges of selections ---------------------------------------

const SELECTIONS = 3000;
const CATCH_ON = "warsh";   // the rāwī the broken-input scans of "the vectors catch" run on
const CATCH = ["binds", "drop", "cut"];
let vectors: Record<string, Vec> | undefined;
const vecHashes = new Map<string, string>();
const catalogueOf = new Map<string, Catalogue>();
const broken = new Map<string, Catalogue>();
export const reading: Unit = {
  id: "reading",
  files: [],
  items() {
    const d = vectorData();
    if (!d) return [];
    const out: string[] = [];
    for (const r of Object.keys(d.vec).sort()) {
      out.push(`${r}|rows`);
      for (let from = 0; from < d.vec[r].count; from += SELECTIONS) out.push(`${r}|full|${from}`);
      if (r === CATCH_ON) {
        for (const v of CATCH) for (let from = 0; from < d.vec[r].count; from += SELECTIONS) out.push(`${r}|${v}|${from}`);
        out.push(`${r}|skip|0`);
      }
    }
    return out;
  },
  chunk: 1,
  weight: 10,
  prepare(id) {
    const [r, kind, from] = id.split("|");
    vectors ??= readVectors()!;
    const v = vectors[r];
    if (!vecHashes.has(r)) vecHashes.set(r, sha256(readFileSync(join(MODEL(), `options/${r}.json`)), JSON.stringify(v)));
    if (!catalogueOf.has(r)) catalogueOf.set(r, modelCatalogue(r));
    const c = catalogueOf.get(r)!;
    const key = sha256(vecHashes.get(r)!, kind, from ?? "");
    const lo = +from, hi = lo + SELECTIONS;
    if (kind === "rows") return one(key, () => checkVectorsRows(r, c, v));
    if (kind === "full") return one(key, () => checkVectorsFull(r, c, v, lo, hi));
    if (kind === "skip") return one(key, () => partialMismatches(c, v, skipUnset));
    return one(key, () => {
      if (!broken.has(kind)) broken.set(kind, brokenCatalogue(kind, c));
      return mismatchesIn(broken.get(kind)!, v, lo, hi);
    });
  },
};
