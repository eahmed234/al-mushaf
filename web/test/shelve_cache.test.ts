/** The publish's pass cache (scripts/shelve_cache.ts): a job is taken from it only where its code and every byte it reads are
 *  those of a run that passed; a changed input, a changed module or a spoilt entry runs it again. On small stand-in files. */
import { after, test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { put } from "../scripts/data_tree.ts";
import { codeFiles, jobCache } from "../scripts/shelve_cache.ts";
import { built, inputsOf, type PagesJob, type PartJob } from "../scripts/shelve.ts";
import { REPO } from "../scripts/node.ts";

const top = mkdtempSync(join(tmpdir(), "shelve-cache-"));
after(() => rmSync(top, { recursive: true, force: true }));
const WEB = join(REPO, "web"), worker = join(WEB, "scripts/shelve.ts");
/** The publish's own code, as scripts/shelve_all.ts `publishCache` asks for it (once: the TypeScript compiler is slow to load). */
const files = codeFiles([worker, join(WEB, "scripts/shelve_all.ts")]);

test("a job is taken only where every byte it reads and runs is what passed", () => {
  const input = join(top, "input.json"), module = join(top, "module.ts"), dir = join(top, "cache");
  writeFileSync(input, "[1]");
  writeFileSync(module, "export const a = 1;");
  type Job = { out: string; pages: number };
  const inputs = () => new Map([["madinah15/packs/hafs/p001-008", input]]);
  const fresh = () => jobCache<Job>(dir, [module], inputs);
  const out = (n: string) => join(top, n), job = (n: string, pages = 8): Job => ({ out: out(n), pages });
  assert.equal(fresh().take(job("a")), undefined, "nothing yet");
  const answer = { words: 3, text: put(out("a"), "text/00", "one"), stop: put(out("a"), "stop/00", "two") };
  fresh().put(job("a"), answer);
  // the same job into another folder: the answer, and the files it wrote
  assert.deepEqual(fresh().take(job("b")), answer);
  assert.deepEqual([readFileSync(join(out("b"), answer.text.file), "utf8"), readFileSync(join(out("b"), answer.stop.file), "utf8")], ["one", "two"]);
  // broken inputs: another job, a byte of an input, a module, a file of the entry, its answer
  assert.equal(fresh().take(job("c", 9)), undefined, "another job");
  writeFileSync(input, "[2]");
  assert.equal(fresh().take(job("c")), undefined, "an input's byte");
  writeFileSync(input, "[1]");
  writeFileSync(module, "export const a = 2;");
  assert.equal(fresh().take(job("c")), undefined, "the code");
  writeFileSync(module, "export const a = 1;");
  writeFileSync(join(dir, answer.stop.sha256), "six");
  assert.equal(fresh().take(job("c")), undefined, "a file that is not its bytes");
  assert.ok(!existsSync(out("c")), "nothing of a miss is written");
  writeFileSync(join(dir, answer.stop.sha256), "two");
  const entry = join(dir, readdirSync(dir).find((f) => f.endsWith(".job"))!);
  writeFileSync(entry, readFileSync(entry, "utf8").replace('"words":3', '"words":4'));
  assert.equal(fresh().take(job("c")), undefined, "an answer altered");
});

test("a publish drops the entries it did not ask for, and no job with an input missing is kept", () => {
  const dir = join(top, "pruned"), there = join(top, "there.json");
  writeFileSync(there, "[]");
  type Job = { out: string; input: string };
  const cache = () => jobCache<Job>(dir, [], (j) => new Map([["x", j.input]]));
  const out = join(top, "d"), answer = put(out, "pages/x/001", "page"), first = cache();
  first.put({ out, input: there }, answer);
  writeFileSync(join(dir, "stale.job"), "");
  first.prune();
  assert.deepEqual(readdirSync(dir).filter((f) => f === "stale.job"), []);
  assert.deepEqual(cache().take({ out, input: there }), answer);
  const none = cache();
  none.put({ out, input: join(top, "gone.json") }, answer);
  assert.equal(none.tally.put, 0);
  none.prune();   // (it asked for nothing)
  assert.deepEqual(readdirSync(dir), []);
});

/** The repo's modules a fresh node runs when it loads `file`. */
function loads(file: string): string[] {
  const code = `const { registerHooks } = require("node:module"); const seen = [];
    registerHooks({ load(url, context, next) { if (url.startsWith("file:")) seen.push(require("node:url").fileURLToPath(url)); return next(url, context); } });
    import(${JSON.stringify(file)}).then(() => console.log(JSON.stringify(seen)));`;
  return JSON.parse(execFileSync(process.execPath, ["-e", code], { encoding: "utf8" }));
}

test("the code's key has every module the worker runs, and no module read for its types alone", () => {
  const run = loads(worker);
  const left = (key: readonly string[]) => run.filter((f) => !key.includes(f));
  assert.ok(run.length > 3, run.join(" "));
  assert.deepEqual(left(files), []);
  // (shelve.ts takes types from the stops, which import the page's layout: a change to the layout publishes no page again)
  const ofLayout = (key: readonly string[]) => key.filter((f) => f === join(WEB, "src/layout.ts") || f.startsWith(join(WEB, "src/layout/")));
  assert.deepEqual(ofLayout(files), []);
  assert.equal(ofLayout([...files, join(WEB, "src/layout/types.ts")]).length, 1);   // broken input: a module of it read
  // broken input: a key without one of them
  assert.deepEqual(left(files.filter((f) => !f.endsWith("publish.ts"))), [join(WEB, "src/publish.ts")]);
  writeFileSync(join(top, "package.ts"), 'import { x } from "harfbuzzjs"; x();');
  assert.throws(() => codeFiles([join(top, "package.ts")]), /no key for a package/);
});

test("a job's inputs are every bundle of its pages, of every rāwī, and a pages job's are its layout's alone", () => {
  mkdirSync(join(top, "b"), { recursive: true });
  const dirs = { madinah15: { packs: "/p", stops: "/s", madds: "/m" }, indopak13: { packs: "/p13", stops: "/s13", madds: "/m13" } };
  const part: PartJob = { out: top, dirs, ruwat: ["hafs", "warsh"], part: 0, pages: { madinah15: [8, 9], indopak13: [2, 3] } };
  const got = inputsOf(part);
  assert.equal(got.size, 2 * (2 + 1) * 3);
  assert.equal(got.get("madinah15/stops/warsh/p009-016"), join("/s", "warsh", "p009-016.json"));
  assert.equal(got.get("madinah15/packs/hafs/p001-008"), join("/p", "hafs", "p001-008.json"));
  assert.equal(got.get("indopak13/madds/hafs/p001-008"), join("/m13", "hafs", "p001-008.json"));
  const pages = { out: top, dirs, ruwat: ["hafs"], layout: "indopak13", pages: [2, 3], parts: [0, 0], index: {} } as unknown as PagesJob;
  assert.deepEqual([...inputsOf(pages).keys()], ["indopak13/packs/hafs/p001-008", "indopak13/stops/hafs/p001-008", "indopak13/madds/hafs/p001-008"]);
  // broken input: a job that reads a bundle of another page than its own is stopped, before the key could miss it
  assert.throws(() => built(pages, "indopak13", "hafs", 9), /indopak13\/packs\/hafs\/p009-016 is read, and is not among the job's inputs/);
});
