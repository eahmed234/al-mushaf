/** What a test may cost (test/budget.ts): a test over it fails, by name, and the list of the slow ones names tests there are. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { LIMIT, readSlow, SLACK, SLOW_FILE, tooSlow } from "./budget.ts";

const DIR = import.meta.dirname;

test("a test over the limit fails, one that only waits does not; a listed one has its own limit", () => {
  assert.equal(tooSlow("a.test.ts: x", LIMIT - 0.1, new Map()), null);
  assert.match(tooSlow("a.test.ts: x", LIMIT + 0.1, new Map())!, /^TOO SLOW: 5\.1 s/);
  const slow = readSlow("# why\n8 a.test.ts: x: and y\n\n");
  assert.equal(tooSlow("a.test.ts: x: and y", 8 * SLACK - 1, slow), null);
  assert.ok(tooSlow("a.test.ts: x: and y", 8 * SLACK + 1, slow));
  const dir = mkdtempSync(join(tmpdir(), "budget-"));
  try {
    const file = join(dir, "planted.test.mjs");
    writeFileSync(file, `import { test } from "node:test";
      test("burns", () => { const t = process.cpuUsage(), used = () => { const u = process.cpuUsage(t); return u.user + u.system; }; while (used() < 150e3); });
      test("waits", () => new Promise((r) => setTimeout(r, 150)));
      import { uncharged } from ${JSON.stringify(join(DIR, "budget.ts"))};
      const burn = () => { const t = process.cpuUsage(); for (let u = process.cpuUsage(t); u.user + u.system < 150e3; u = process.cpuUsage(t)); };
      test("makes the pass over the pages", () => uncharged(async () => burn()));
      test("makes it and burns", async () => { await uncharged(async () => burn()); burn(); });`);
    const { NODE_TEST_CONTEXT: _, ...env } = process.env;   // (a run of its own, not a part of this one)
    const run = (limit: string) => spawnSync(process.execPath, ["--import", join(DIR, "budget_on.ts"), "--test", "--test-reporter=tap", file], { encoding: "utf8", env: { ...env, WEB_TEST_LIMIT: limit, WEB_TEST_CPU: "" } });
    const r = run("0.075");
    assert.equal(r.status, 1, r.stdout);
    assert.match(r.stdout, /^not ok 1 - burns$/m);
    assert.match(r.stdout, /TOO SLOW/);
    assert.match(r.stdout, /^ok 2 - waits$/m);
    // the pass over the pages made inside a test is not that test's; what it burns itself still is
    assert.match(r.stdout, /^ok 3 - makes the pass over the pages$/m);
    assert.match(r.stdout, /^not ok 4 - makes it and burns$/m);
    assert.equal(run("5").status, 0);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

test("test/slow.txt: every line is read, and names a test there is", () => {
  /** The names of a file's tests, as patterns: `${…}` in one is whatever it is filled with. */
  const names = (source: string) => [...source.matchAll(/\btest\((["'`])((?:\\.|(?!\1)[^\\])*)\1/gs)].map((m) =>
    new RegExp(`^${m[2].replaceAll(/\\(.)/g, "$1").split(/\$\{[^}]*\}/).map((x) => x.replace(/[\\^$.*+?()[\]{}|]/g, "\\$&")).join(".+")}$`, "u"));
  const gone = (ids: Iterable<string>) => [...ids].filter((id) => {
    const at = id.indexOf(": "), file = join(DIR, id.slice(0, at));
    return !existsSync(file) || !names(readFileSync(file, "utf8")).some((n) => n.test(id.slice(at + 2)));
  });
  assert.deepEqual(["one (a)", "one ()", "two \"b\"", "tw"].filter((x) => names('test(`one (${of})`, f); test("two \\"b\\"", f)').some((n) => n.test(x))), ["one (a)", 'two "b"']);
  assert.deepEqual(gone(readSlow(readFileSync(SLOW_FILE, "utf8")).keys()), []);
  assert.equal(gone(["budget.test.ts: no such test, " + "at all", "none.test.ts: x"]).length, 2);
  for (const bad of ["a.test.ts: x", "0 a.test.ts: x", "2 x", "2 a.test.ts: x\n3 a.test.ts: x"]) assert.throws(() => readSlow(bad), /slow\.txt/, bad);
});
