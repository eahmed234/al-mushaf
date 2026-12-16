/**
 * `npm test`: the corpus checks first (test/corpus.ts: every page view, shaping dump and rāwī, on at most 7 workers,
 * with the pass cache in build/cache/web/), then `node --test test/`, whose test files read the totals from that run.
 * WEB_NO_CACHE=1 checks everything again and keeps no cache.
 */
import { spawnSync } from "node:child_process";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { cacheDir, runUnits, workerCount } from "../test/corpus.ts";
import { UNITS } from "../test/corpus_units.ts";

const t0 = Date.now();
console.log(`web corpus: ${Object.keys(UNITS).join(", ")} on ${workerCount()} workers${process.env.WEB_NO_CACHE ? " (WEB_NO_CACHE: no cache)" : ""}`);
const results = await runUnits(Object.keys(UNITS), { log: console.log });
const cpu = process.cpuUsage();
console.log(`web corpus: ${((Date.now() - t0) / 1000).toFixed(1)} s wall, ${((cpu.user + cpu.system) / 1e6).toFixed(0)} s cpu`);
mkdirSync(cacheDir(), { recursive: true });
const file = join(cacheDir(), `run-${process.pid}.json`);
writeFileSync(file, JSON.stringify(results));
const r = spawnSync(process.execPath, ["--test", "test/", ...process.argv.slice(2)], { stdio: "inherit", env: { ...process.env, WEB_CORPUS_RESULTS: file } });
rmSync(file, { force: true });
process.exit(r.status ?? 1);
