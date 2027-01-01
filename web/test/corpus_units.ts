/**
 * The corpus units: each is a list of items (a page view, a slice of HarfBuzz's words, a rāwī), and what to check on
 * one item. They are listed here and are in units/: a module for each family of checks, loaded when one of its units is
 * run and not before (`loadUnit`), so that an edit to what one unit checks with leaves the others' pages checked.
 * test/corpus.ts runs them over worker threads and keeps a pass cache; the tests read the totals (`tests`).
 *
 * `prepare(id)` reads what the check reads and returns its `key` (the sha256 of those bytes) and `run`: the cached
 * contribution of an item whose key is unchanged is used instead of running. Whatever else decides a verdict (the modules
 * the unit's module imports, the font, ...) is in the unit's code key (corpus.ts), not here.
 */
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { messageOf, SectionsFailed } from "./sections.ts";
import type { Unit } from "./units/unit.ts";

export interface UnitEntry {
  /** the test files that read this unit's totals: no other may (corpus.ts `corpus`), for they run with it (parts.ts) */
  tests: string[];
  /** the CPU time of a whole run of it on a CI machine, in seconds, about (`npm test` prints what each took): what the parts are balanced by */
  cost: number;
  /** its module in units/, which exports it by its id */
  module: string;
}
export const UNITS: Record<string, UnitEntry> = {
  views: { module: "views.ts", cost: 334, tests: ["layout.test.ts", "parity.test.ts", "labels.test.ts", "setting.test.ts", "compare.test.ts"] },
  indopak: { module: "indopak.ts", cost: 221, tests: ["indopak.test.ts"] },
  lines13: { module: "lines.ts", cost: 62, tests: ["lines.test.ts"] },
  lines13_indopak: { module: "lines_indopak.ts", cost: 56, tests: ["lines.test.ts"] },
  lines16: { module: "lines.ts", cost: 58, tests: ["lines.test.ts"] },
  lines16_indopak: { module: "lines_indopak.ts", cost: 54, tests: ["lines.test.ts"] },
  lines15: { module: "lines.ts", cost: 57, tests: ["lines.test.ts"] },
  lines15_indopak: { module: "lines_indopak.ts", cost: 50, tests: ["lines.test.ts"] },
  pauses: { module: "pauses.ts", cost: 114, tests: ["pause_signs.test.ts"] },
  pauses13_indopak: { module: "pauses_indopak.ts", cost: 103, tests: ["pause_lines.test.ts"] },
  pauses16_indopak: { module: "pauses_indopak.ts", cost: 95, tests: ["pause_lines.test.ts"] },
  pauses15_indopak: { module: "pauses_indopak.ts", cost: 89, tests: ["pause_lines.test.ts"] },
  madd: { module: "madd.ts", cost: 280, tests: ["madd_collisions.test.ts"] },
  madd_lengths: { module: "madd.ts", cost: 180, tests: ["madd_lengths.test.ts"] },
  sajdahs: { module: "sajdahs.ts", cost: 45, tests: ["sajdahs.test.ts"] },
  tanwin: { module: "tanwin.ts", cost: 15, tests: ["over_signs.test.ts"] },
  forms: { module: "forms.ts", cost: 46, tests: ["forms.test.ts"] },
  shapes: { module: "shapes.ts", cost: 4, tests: ["parity.test.ts"] },
  global: { module: "choices.ts", cost: 12, tests: ["global.test.ts"] },
  reading: { module: "choices.ts", cost: 59, tests: ["reading.test.ts"] },
};

/** The file of a unit's module. Its path is made, not written in an `import`: what follows the imports of this file
 *  (corpus.ts `importsOf`) does not come to the units by it, and `codeFiles` begins at the unit's own. */
export const unitFile = (id: string): string => join(import.meta.dirname, "units", UNITS[id].module);
/** A unit, its module loaded. */
export async function loadUnit(id: string): Promise<Unit> {
  if (!Object.hasOwn(UNITS, id)) throw new Error(`corpus: no unit ${id}`);
  const unit = ((await import(pathToFileURL(unitFile(id)).href)) as Record<string, Unit | undefined>)[id];
  if (unit?.id !== id) throw new Error(`corpus: ${unitFile(id)} has no unit ${id}`);
  return unit;
}

// --- one job: what a worker (or the main thread, inline) does ---------------------------------------------------------------

/** `cached`: the keys an item's parts passed under (corpus.ts's cache). `cachedOnly`: a part under another key is not run. */
export interface Job { unit: string; cachedOnly?: boolean; items: { id: string; cached?: Record<string, string> }[] }
export interface PartResult {
  key: string;
  /** the part's key is its cached one: the cached contribution stands */
  hit?: true;
  /** the part's key is not its cached one and the job is `cachedOnly`: it was not run */
  left?: true;
  c?: unknown;
}
export interface ItemResult {
  unit: string;
  id: string;
  /** how long it took, in ms */
  ms: number;
  parts?: Record<string, PartResult>;
  /** the failed sections (`tag: message`), tag first */
  fail?: string[];
}
export async function runJob(job: Job): Promise<ItemResult[]> {
  const unit = await loadUnit(job.unit);
  await unit.init?.();
  const out: ItemResult[] = [];
  for (const { id, cached } of job.items) {
    const parts: Record<string, PartResult> = {};
    const fail: string[] = [], t0 = performance.now();
    try {
      for (const part of unit.prepare(id).parts) {
        if (cached?.[part.name] === part.key) { parts[part.name] = { key: part.key, hit: true }; continue; }
        if (job.cachedOnly) { parts[part.name] = { key: part.key, left: true }; continue; }
        try {
          parts[part.name] = { key: part.key, c: await part.run() };
        } catch (e) {
          fail.push(...(e instanceof SectionsFailed ? e.fails : [`crash: ${messageOf(e)}`]));
        }
      }
    } catch (e) {
      fail.push(`crash: ${messageOf(e)}`);
    }
    out.push({ unit: job.unit, id, ms: performance.now() - t0, ...(fail.length ? { fail } : { parts }) });
  }
  return out;
}
