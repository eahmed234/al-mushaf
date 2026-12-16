/**
 * The corpus runner of the web tests: the per-page and per-rāwī checks over the whole build (test/corpus_units.ts),
 * run on worker threads, with a pass cache.
 *
 * - `npm test` (scripts/test.ts) runs every unit once, on at most 7 workers, then `node --test`, whose test files
 *   read the totals from that run (env WEB_CORPUS_RESULTS). A test file run alone runs the units it needs itself.
 * - The pass cache (build/cache/web/{unit}.json, gitignored): an item whose key (the sha256 of the bytes its check
 *   reads, corpus_units.ts) is the one it passed under is not checked again, and its contribution to the unit's totals
 *   is the cached one. The cache is valid for one code key: a hash of web/src, the checks and the test files that read
 *   the totals, the font, harfbuzzjs, the node version and HB_ENGINE. A failure is never cached, and a unit's cache is
 *   rewritten from the items that passed in this run, so a changed item that fails is checked again next time.
 *   WEB_NO_CACHE=1 reads and writes no cache. WEB_JOBS=n sets the workers (default: the cores, at most 7; 0 runs the
 *   items on the main thread).
 */
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { availableParallelism } from "node:os";
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join, relative } from "node:path";
import { Worker } from "node:worker_threads";
import { FONT, REPO } from "../scripts/node.ts";
import { runJob, UNITS, type ItemResult, type Job, type Unit } from "./corpus_units.ts";

const WEB = join(REPO, "web");
export const cacheDir = () => process.env.WEB_CACHE_DIR ?? join(REPO, "build/cache/web");

export interface UnitResult {
  unit: string;
  /** the code key the run was made under */
  code: string;
  items: number;
  /** items whose cached pass stood, items checked now */
  hits: number;
  ran: number;
  /** the failed items: id and failed sections (`tag: message`) */
  failures: { id: string; fails: string[] }[];
  /** each passing item's contribution, by id */
  contrib: Record<string, any>;
  /** the unit could not be run (a folder missing: how to build it) */
  error?: string;
  seconds: number;
}

// --- the code key -----------------------------------------------------------------------------------------------------------

const fileHashes = new Map<string, string>();
const hashFile = (f: string): string => {
  let h = fileHashes.get(f);
  if (h === undefined) fileHashes.set(f, (h = existsSync(f) ? createHash("sha256").update(readFileSync(f)).digest("hex") : "absent"));
  return h;
};
const tsFiles = (dir: string): string[] =>
  readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? tsFiles(join(dir, e.name)) : e.name.endsWith(".ts") ? [join(dir, e.name)] : []));

/** Everything but the items that decides a unit's verdicts. */
export function codeKey(unit: Unit): string {
  const h = createHash("sha256");
  const add = (label: string, v: string) => h.update(`${label}\u0000${v}\u0000`);
  add("node", process.version);
  add("HB_ENGINE", process.env.HB_ENGINE ?? "");
  for (const f of [...tsFiles(join(WEB, "src")).sort(), ...unit.files, join(WEB, "scripts/node.ts"), join(WEB, "package.json"), join(WEB, "package-lock.json"),
    join(import.meta.dirname, "corpus.ts"), join(import.meta.dirname, "corpus_units.ts"), join(import.meta.dirname, "sections.ts"), FONT,
    ...(process.env.HB_ENGINE === "dk" ? [join(REPO, "sources/digitalkhatt/hbwasm-be4e771/hb.wasm")] : []),
    join(WEB, "node_modules/harfbuzzjs/package.json"), ...tsFilesOrNone(join(WEB, "node_modules/harfbuzzjs/dist"))].sort()) {
    add(relative(REPO, f), hashFile(f));
  }
  return h.digest("hex");
}
const tsFilesOrNone = (dir: string): string[] => (existsSync(dir) ? readdirSync(dir).map((f) => join(dir, f)) : []);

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

export const workerCount = (): number => {
  const w = process.env.WEB_JOBS;
  return w !== undefined && w !== "" ? Math.max(0, Math.floor(+w)) : Math.min(7, availableParallelism());
};

async function execute(jobs: Job[], n: number): Promise<ItemResult[]> {
  if (!jobs.length) return [];
  if (n === 0) return (await Promise.all(jobs.map(runJob))).flat();   // jobs share the thread, one after another in effect
  const results: ItemResult[] = [];
  const workers = Array.from({ length: Math.min(n, jobs.length) }, () => new Worker(new URL("./corpus_worker.ts", import.meta.url)));
  let next = 0;
  try {
    await new Promise<void>((resolve, reject) => {
      let live = workers.length;
      const feed = (w: Worker) => {
        if (next < jobs.length) w.postMessage(jobs[next++]);
        else if (--live === 0) resolve();
      };
      for (const w of workers) {
        w.on("message", (r: ItemResult[]) => { results.push(...r); feed(w); });
        w.on("error", reject);
        w.on("exit", (code) => { if (code !== 0) reject(new Error(`corpus worker exited with ${code}`)); });
        feed(w);
      }
    });
  } finally {
    await Promise.all(workers.map((w) => w.terminate()));
  }
  return results;
}

const keysOf = (e: CacheFile["items"][string] | undefined): Record<string, string> | undefined =>
  e && Object.fromEntries(Object.entries(e).map(([name, [key]]) => [name, key]));

// --- running units ----------------------------------------------------------------------------------------------------------

/** Runs the units (ids of UNITS) over the build. A unit whose items cannot be listed comes back with `error`. */
export async function runUnits(ids: string[], opt: { jobs?: number; log?: (line: string) => void } = {}): Promise<Record<string, UnitResult>> {
  const t0 = Date.now();
  const plan: { unit: Unit; code: string; items: string[]; cache: CacheFile["items"]; out: UnitResult }[] = [];
  const out: Record<string, UnitResult> = {};
  for (const id of ids) {
    const unit = UNITS[id];
    if (!unit) throw new Error(`corpus: no unit ${id}`);
    const code = codeKey(unit);
    const res: UnitResult = { unit: id, code, items: 0, hits: 0, ran: 0, failures: [], contrib: {}, seconds: 0 };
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
    for (const id of p.items) {
      const r = got.get(id);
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
    p.out.seconds = (Date.now() - t0) / 1000;
    if (p.out.ran || Object.keys(next).length !== Object.keys(p.cache).length) writeCache(p.unit.id, p.code, next);
    opt.log?.(`  ${p.unit.id}: ${p.items.length} items, ${p.out.hits} cached, ${p.out.ran} checked, ${p.out.failures.length} failed`);
  }
  return out;
}

// --- what a test reads ------------------------------------------------------------------------------------------------------

let fromFile: Record<string, UnitResult> | undefined;
const own = new Map<string, Promise<UnitResult>>();

/** A unit's results: from the run that started this test process (env WEB_CORPUS_RESULTS), or run now. */
export function corpus(unit: string): Promise<UnitResult> {
  const f = process.env.WEB_CORPUS_RESULTS;
  if (f && existsSync(f)) {
    fromFile ??= JSON.parse(readFileSync(f, "utf8"));
    if (fromFile![unit]) return Promise.resolve(fromFile![unit]);
  }
  let p = own.get(unit);
  if (!p) own.set(unit, (p = runUnits([unit]).then((r) => r[unit])));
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

/** The sum of a number the items contribute. */
export const total = (r: UnitResult, f: (c: any) => number): number => Object.values(r.contrib).reduce((a: number, c) => a + f(c), 0);
