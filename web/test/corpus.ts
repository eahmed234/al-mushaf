/**
 * The corpus runner of the web tests: the per-page and per-rāwī checks over the whole build (test/corpus_units.ts),
 * run on worker threads, with a pass cache.
 *
 * - `npm test` (scripts/test.ts) runs every unit once, on at most 7 workers, then `node --test`, whose test files
 *   read the totals from that run (env WEB_CORPUS_RESULTS). A test file run alone runs the units it needs itself.
 * - The pass cache (build/cache/web/{unit}.json, gitignored): an item whose key (the sha256 of the bytes its check
 *   reads, corpus_units.ts) is the one it passed under is not checked again, and its contribution to the unit's totals
 *   is the cached one. The cache is valid for one code key: a hash of every module a worker runs (`importsOf`), the fonts,
 *   the unit's own files, harfbuzzjs, the node version. An edit to a module no check imports (the word card, a test file)
 *   checks nothing again; corpus.test.ts holds the list to what node loads and reads. A failure is never cached, and a
 *   unit's cache is rewritten from the items that passed in this run, so a changed item that fails is checked again next time.
 *   WEB_NO_CACHE=1 reads and writes no cache. WEB_JOBS=n sets the workers (default: the cores, at most 7; 0 runs the
 *   items on the main thread).
 */
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, relative } from "node:path";
import { FONT, FONT_INDOPAK, REPO } from "../scripts/node.ts";
import { onWorkers, workerCount } from "../scripts/pool.ts";
import { uncharged } from "./budget.ts";
import { runJob, UNITS, type ItemResult, type Job, type Unit } from "./corpus_units.ts";

const WEB = join(REPO, "web");
export const cacheDir = () => process.env.WEB_CACHE_DIR ?? join(REPO, "build/cache/web");

export interface UnitResult {
  items: number;
  /** items whose cached pass stood, items checked now */
  hits: number;
  ran: number;
  /** the failed items: id and failed sections (`tag: message`) */
  failures: { id: string; fails: string[] }[];
  /** each passing item's contribution, by id */
  contrib: Record<string, any>;
  /** the unit could not be run (a folder or file missing: how to build it) */
  error?: string;
}

// --- the code key -----------------------------------------------------------------------------------------------------------

const fileHashes = new Map<string, string>();
const hashFile = (f: string): string => {
  let h = fileHashes.get(f);
  if (h === undefined) fileHashes.set(f, (h = existsSync(f) ? createHash("sha256").update(readFileSync(f)).digest("hex") : "absent"));
  return h;
};

/** The modules and JSON files that `entries` import by a relative path, and those import in turn, the entries with them. An
 *  import of types alone is followed too; one of a module that is not there throws. */
export function importsOf(entries: string[]): string[] {
  const ts = createRequire(import.meta.url)("typescript") as typeof import("typescript");   // (only where units are run: it is slow to load)
  const seen = new Set<string>(), todo = [...entries];
  for (let f = todo.pop(); f !== undefined; f = todo.pop()) {
    if (seen.has(f)) continue;
    seen.add(f);
    if (!f.endsWith(".ts")) continue;
    for (const { fileName } of ts.preProcessFile(readFileSync(f, "utf8"), true, true).importedFiles) if (fileName.startsWith(".")) todo.push(join(dirname(f), fileName));
  }
  return [...seen].sort();
}
/** What runs the checks: a worker, and this file, which starts it and keeps what it answers. */
const ENTRIES = ["corpus_worker.ts", "corpus.ts"].map((f) => join(import.meta.dirname, f));
let modules: string[] | undefined;

/** Every file whose bytes decide a unit's verdicts, but for its items' own. */
export const codeFiles = (unit: Unit): string[] => [...new Set([...(modules ??= importsOf(ENTRIES)), ...unit.files, FONT, FONT_INDOPAK,
  join(WEB, "package.json"), join(WEB, "package-lock.json"), join(WEB, "node_modules/harfbuzzjs/package.json"), ...filesOrNone(join(WEB, "node_modules/harfbuzzjs/dist"))])].sort();
const filesOrNone = (dir: string): string[] => (existsSync(dir) ? readdirSync(dir).map((f) => join(dir, f)) : []);

/** Everything but the items that decides a unit's verdicts. */
export function codeKey(unit: Unit, files = codeFiles(unit)): string {
  const h = createHash("sha256");
  const add = (label: string, v: string) => h.update(`${label}\u0000${v}\u0000`);
  add("node", process.version);
  add("unit", unit.id);
  for (const f of files) add(relative(REPO, f), hashFile(f));
  return h.digest("hex");
}

// --- the cache --------------------------------------------------------------------------------------------------------------

/** The cache of a unit: per item, its parts' keys and contributions. */
interface CacheFile { code: string; items: Record<string, Record<string, [key: string, contribution: unknown]>> }
const cachePath = (unit: string) => join(cacheDir(), `${unit}.json`);
const cacheOn = () => !process.env.WEB_NO_CACHE;

function readCache(unit: string, code: string): CacheFile["items"] {
  if (!cacheOn() || !existsSync(cachePath(unit))) return {};
  try {
    const f = JSON.parse(readFileSync(cachePath(unit), "utf8")) as CacheFile;
    return f.code === code ? f.items : {};
  } catch {
    return {};
  }
}
function writeCache(unit: string, code: string, items: CacheFile["items"]): void {
  if (!cacheOn()) return;
  mkdirSync(cacheDir(), { recursive: true });
  const tmp = `${cachePath(unit)}.${process.pid}.tmp`;
  writeFileSync(tmp, JSON.stringify({ code, items } satisfies CacheFile));
  renameSync(tmp, cachePath(unit));
}

// --- the pool ---------------------------------------------------------------------------------------------------------------

async function execute(jobs: Job[], n: number): Promise<ItemResult[]> {
  if (n === 0) {
    const out: ItemResult[] = [];
    for (const j of jobs) out.push(...await runJob(j));
    return out;
  }
  return (await onWorkers<Job, ItemResult[]>(new URL("./corpus_worker.ts", import.meta.url), jobs, n)).flat();
}

const keysOf = (e: CacheFile["items"][string] | undefined): Record<string, string> | undefined =>
  e && Object.fromEntries(Object.entries(e).map(([name, [key]]) => [name, key]));

// --- running units ----------------------------------------------------------------------------------------------------------

/** Runs the units (ids of UNITS) over the build. A unit whose items cannot be listed comes back with `error`. */
export async function runUnits(ids: string[], opt: { jobs?: number; log?: (line: string) => void } = {}): Promise<Record<string, UnitResult>> {
  const plan: { unit: Unit; code: string; items: string[]; cache: CacheFile["items"]; out: UnitResult }[] = [];
  const out: Record<string, UnitResult> = {};
  for (const id of ids) {
    const unit = UNITS[id];
    if (!unit) throw new Error(`corpus: no unit ${id}`);
    const code = codeKey(unit);
    const res: UnitResult = { items: 0, hits: 0, ran: 0, failures: [], contrib: {} };
    out[id] = res;
    try {
      const items = unit.items();
      res.items = items.length;
      plan.push({ unit, code, items, cache: readCache(id, code), out: res });
    } catch (e) {
      res.error = e instanceof Error ? e.message : String(e);
    }
  }
  const jobs: { job: Job; weight: number }[] = [];
  for (const p of plan) {
    for (let i = 0; i < p.items.length; i += p.unit.chunk) {
      jobs.push({ weight: p.unit.weight, job: { unit: p.unit.id, items: p.items.slice(i, i + p.unit.chunk).map((id) => ({ id, cached: keysOf(p.cache[id]) })) } });
    }
  }
  jobs.sort((a, b) => b.weight - a.weight);   // stable: the heavy single-item units first, the chunks of the corpus after them
  const results = await execute(jobs.map((j) => j.job), opt.jobs ?? workerCount());
  const byUnit = new Map<string, Map<string, ItemResult>>();
  for (const r of results) {
    if (!byUnit.has(r.unit)) byUnit.set(r.unit, new Map());
    byUnit.get(r.unit)!.set(r.id, r);
  }
  for (const p of plan) {
    const got: Map<string, ItemResult> = byUnit.get(p.unit.id) ?? new Map();
    const next: CacheFile["items"] = {};
    let ms = 0;
    for (const id of p.items) {
      const r = got.get(id);
      ms += r?.ms ?? 0;
      if (!r) { p.out.failures.push({ id, fails: ["crash: no result"] }); continue; }
      if (r.fail || !r.parts) { p.out.failures.push({ id, fails: r.fail ?? ["crash: no parts"] }); continue; }
      const entry: CacheFile["items"][string] = {};
      const c: Record<string, unknown> = {};
      let ranAny = false;
      for (const [name, part] of Object.entries(r.parts)) {
        if (part.hit) { entry[name] = p.cache[id][name]; c[name] = p.cache[id][name][1]; }
        else { entry[name] = [part.key, part.c]; c[name] = part.c; ranAny = true; }
      }
      if (ranAny) p.out.ran++; else p.out.hits++;
      const only = Object.keys(r.parts);
      p.out.contrib[id] = only.length === 1 && only[0] === "" ? c[""] : c;
      next[id] = entry;
    }
    if (p.out.ran || Object.keys(next).length !== Object.keys(p.cache).length) writeCache(p.unit.id, p.code, next);
    opt.log?.(`  ${p.unit.id}: ${p.items.length} items, ${p.out.hits} cached, ${p.out.ran} checked, ${p.out.failures.length} failed, ${(ms / 1000).toFixed(0)} s`);
  }
  return out;
}

// --- what a test reads ------------------------------------------------------------------------------------------------------

let fromFile: { f: string; units: Record<string, UnitResult> } | undefined;
const own = new Map<string, Promise<UnitResult>>();

/** A unit's results: from the run that started this test process (env WEB_CORPUS_RESULTS), or run now. A unit that run left out
 *  belongs to another part of the checks (parts.ts), and this test file with it. */
export function corpus(unit: string): Promise<UnitResult> {
  const f = process.env.WEB_CORPUS_RESULTS;
  if (f && existsSync(f)) {
    if (fromFile?.f !== f) fromFile = { f, units: JSON.parse(readFileSync(f, "utf8")) };
    const r = fromFile.units[unit];
    return r ? Promise.resolve(r) : Promise.reject(new Error(`corpus: the unit ${unit} is not in this run: a test file that reads it is one of its \`tests\` (corpus_units.ts)`));
  }
  let p = own.get(unit);
  if (!p) own.set(unit, (p = uncharged(() => runUnits([unit])).then((r) => r[unit])));
  return p;
}

/** The unit's result, or its error thrown (a folder the build has not made). */
export async function usable(unit: string): Promise<UnitResult> {
  const r = await corpus(unit);
  if (r.error) throw new Error(r.error);
  return r;
}

/** Asserts that no item failed the section `tag` (or crashed, or failed to lay out): the message names the first. */
export function noFailures(r: UnitResult, ...tags: string[]): void {
  const want = new Set([...tags, "crash", "layout"]);
  const hit = r.failures.flatMap((f) => f.fails.filter((m) => want.has(m.slice(0, m.indexOf(":")))).map((m) => `${f.id}: ${m}`));
  assert.equal(hit.length, 0, `${hit.length} of ${r.items} fail ${tags.join(", ")}; first:\n${hit.slice(0, 3).join("\n")}`);
}

/** Every rule of the unit's pages that needs a sign over a letter has it, once, over its word and clear of the line's ink
 *  (view_checks.ts `over`): the number of them. */
export async function signsOver(unit: string): Promise<number> {
  const r = await usable(unit);
  noFailures(r, "over");
  const n = total(r, (c) => c.views.over);
  assert.ok(n > 1000, `${unit}: ${n} signs`);
  return n;
}

/** The sum of a number the items contribute. */
export const total = (r: UnitResult, f: (c: any) => number): number => Object.values(r.contrib).reduce((a: number, c) => a + f(c), 0);
