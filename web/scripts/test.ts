/**
 * `npm test`: the corpus checks first (test/corpus.ts: every page view, HarfBuzz's words and rāwī, on at most 7 workers,
 * with the pass cache in build/cache/web/), then `node --test test/`, whose test files read the totals from that run.
 * WEB_NO_CACHE=1 checks everything again and keeps no cache.
 * A test file's tests are held to a processor time (test/budget.ts).
 * `npm test -- --part 2/4` runs one of four parts, which together are all of it (test/parts.ts): CI runs them at the same time.
 */
import { spawnSync } from "node:child_process";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { cacheDir, runUnits } from "../test/corpus.ts";
import { REPO } from "./node.ts";
import { workerCount } from "./pool.ts";
import { partOf } from "../test/parts.ts";

const args = process.argv.slice(2), at = args.indexOf("--part");
const [name] = at < 0 ? ["1/1"] : args.splice(at, 2).slice(1);
const { units, files } = partOf(name ?? "");
if (at >= 0) console.log(`web checks, part ${name}: ${units.length} corpus units, ${files.length} test files`);
const t0 = Date.now();
console.log(`web corpus: ${units.join(", ")} on ${workerCount()} workers${process.env.WEB_NO_CACHE ? " (WEB_NO_CACHE: no cache)" : ""}`);
const results = await runUnits(units, { log: console.log });
const cpu = process.cpuUsage();
console.log(`web corpus: ${((Date.now() - t0) / 1000).toFixed(1)} s wall, ${((cpu.user + cpu.system) / 1e6).toFixed(0)} s cpu`);
mkdirSync(cacheDir(), { recursive: true });
const file = join(cacheDir(), `run-${process.pid}.json`);
writeFileSync(file, JSON.stringify(results));
const cpuFile = join(REPO, "build/web_test_cpu.txt");   // what each test took (test/budget.ts, which holds them to a limit)
rmSync(cpuFile, { force: true });
const r = spawnSync(process.execPath, ["--import", "./test/budget_on.ts", "--test", `--test-concurrency=${Math.max(1, workerCount())}`, ...files.map((f) => `test/${f}`), ...args], { stdio: "inherit", env: { ...process.env, WEB_CORPUS_RESULTS: file, WEB_TEST_CPU: cpuFile } });
rmSync(file, { force: true });
process.exit(r.status ?? 1);
