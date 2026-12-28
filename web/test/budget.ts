/**
 * What a web test may cost (docs/checks.md, "What a new test may cost"). `npm test` loads this before each test file: a test that
 * takes more processor time than LIMIT, or than its line in test/slow.txt allows, fails, and says by how much. The time is the
 * processor's and not the clock's: waiting costs nothing, and a busy machine changes it less. A program that a test starts is not counted. The work of every page (corpus.ts) is no test's: it is
 * done before them. `WEB_TEST_CPU`: a file that gets a line for each test, "seconds file: name".
 */
import { afterEach, beforeEach, type TestContext } from "node:test";
import { appendFileSync, readFileSync } from "node:fs";
import { basename, join } from "node:path";

/** Processor seconds. A test is written to take under one; on a busy machine the same test takes up to three times as many. */
export const LIMIT = 5;
/** A listed test fails past this many times its line. */
export const SLACK = 2.5;

/** The lines of slow.txt, "seconds file: name", `#` before a comment: what each of those tests may take. */
export function readSlow(text: string): Map<string, number> {
  const out = new Map<string, number>();
  for (const line of text.split("\n").map((l) => l.trim()).filter((l) => l && !l.startsWith("#"))) {
    const [, seconds, id] = /^(\d+(?:\.\d+)?) ([\w.]+\.test\.ts: .+)$/.exec(line) ?? [];
    if (!id || !(+seconds > 0) || out.has(id)) throw new Error(`test/slow.txt: "${line}" is not "seconds file: name", or its test is listed twice`);
    out.set(id, +seconds * SLACK);
  }
  return out;
}
/** What is wrong with a test that took `seconds`; null where nothing is. */
export function tooSlow(id: string, seconds: number, slow: ReadonlyMap<string, number>, limit = LIMIT): string | null {
  const may = slow.get(id) ?? limit;
  return seconds > may ? `TOO SLOW: ${seconds.toFixed(1)} s of processor time, may take ${may.toFixed(1)} (docs/checks.md, "What a new test may cost")` : null;
}

export const SLOW_FILE = join(import.meta.dirname, "slow.txt");

/** The two hooks of a test file's process. */
export function hold(slow = readSlow(readFileSync(SLOW_FILE, "utf8")), limit = LIMIT, log = process.env.WEB_TEST_CPU) {
  const began: NodeJS.CpuUsage[] = [];   // (a subtest runs inside its test)
  beforeEach(() => { began.push(process.cpuUsage()); });
  afterEach((c) => {
    const t = c as TestContext, used = process.cpuUsage(began.pop()), seconds = (used.user + used.system) / 1e6;
    const id = `${basename(t.filePath ?? "")}: ${t.name}`;
    if (log && seconds >= 0.05) appendFileSync(log, `${seconds.toFixed(2)} ${id}\n`);
    const wrong = tooSlow(id, seconds, slow, limit);
    if (wrong) throw new Error(wrong);
  });
}
