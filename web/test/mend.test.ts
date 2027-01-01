/** A tab left without its code by a deploy (src/mend.ts): it reloads once, never twice for the same failure, not with no
 *  connection, and the phone app has none of it. The tab's storage and the network are stand-ins. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";
import { REPO } from "../scripts/node.ts";
import { mender, SPENT, type MendEnv } from "../src/mend.ts";

const src = (f: string) => join(REPO, "web/src", f);

/** One tab: its storage lasts over its pages; `page()` is the next load of it. */
function tab(net: { online?: boolean; ask?: () => Promise<{ ok: boolean }> } = {}) {
  const kept = new Map<string, string>(), said = { reloads: 0, asks: 0 };
  const env: MendEnv = {
    store: () => ({ getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => { kept.set(k, v); }, removeItem: (k) => { kept.delete(k); } }),
    online: () => net.online ?? true,
    ask: () => { said.asks++; return (net.ask ?? (async () => ({ ok: true })))(); },
    reload: () => { said.reloads++; },
  };
  return { env, kept, said, page: (make: typeof mender = mender) => make(env) };
}

async function mendFaults(make: typeof mender): Promise<string[]> {
  const out: string[] = [], want = (ok: boolean, what: string) => { if (!ok) out.push(what); };
  const t = tab();
  const first = t.page(make);
  first.goodStart();
  want(await first.loadFailed(), "a failed import online does not reload");
  // (the page goes on running until the browser leaves it: a second failure, then its start ending)
  await first.loadFailed();
  first.goodStart();
  want(t.said.reloads === 1, "two failures of one page reload twice");
  const second = t.page(make);
  want(!(await second.loadFailed()), "a second failure reloads again");
  second.goodStart();   // (a start that went on without the file)
  want(!(await t.page(make).loadFailed()), "a start with a failure in it bought another reload");
  t.page(make).goodStart();
  want(await t.page(make).loadFailed(), "a good start does not give the reload back");
  return out;
}

test("a failed import reloads the page once; a second does not, until a start with nothing failed", async () => {
  assert.deepEqual(await mendFaults(mender), []);
  // broken inputs: one that keeps no note; one whose every start clears it
  assert.deepEqual(await mendFaults((env) => mender({ ...env, store: () => ({ getItem: () => null, setItem: () => {}, removeItem: () => {} }) })),
    ["a second failure reloads again", "a start with a failure in it bought another reload"]);
  const clears = (env: MendEnv) => ({ ...mender(env), goodStart: () => env.store().removeItem(SPENT) });
  assert.ok((await mendFaults(clears)).includes("a start with a failure in it bought another reload"));
});

test("with no connection, no answer or no storage nothing is reloaded", async () => {
  const no: [string, ReturnType<typeof tab>, number][] = [
    ["offline", tab({ online: false }), 0],
    ["online by the browser's word, and nothing answers", tab({ ask: async () => { throw new TypeError("Failed to fetch"); } }), 1],
    ["the site answers an error", tab({ ask: async () => ({ ok: false }) }), 1],
  ];
  for (const [what, t, asks] of no) {
    assert.equal(await t.page().loadFailed(), false, what);
    assert.deepEqual([t.said.reloads, t.said.asks, t.kept.size], [0, asks, 0], what);
  }
  // a failure while offline does not use the reload up: the next, online, has it
  const net = { online: false }, t = tab(net), page = t.page();
  await page.loadFailed();
  net.online = true;
  assert.ok(await page.loadFailed());
  const shut = tab();
  assert.equal(await mender({ ...shut.env, store: () => { throw new Error("refused"); } }).loadFailed(), false);
  assert.equal(shut.said.reloads, 0, "a reload that cannot be remembered");
});

/** What is wrong with an entry's wiring. */
function wiringFaults(s: string): string[] {
  const heard = s.indexOf('addEventListener("vite:preloadError", () => void mend.loadFailed())'), loads = s.indexOf('import("./reader.ts")');
  return [
    ...(heard >= 0 && heard < loads ? [] : ["not heard before the reader's code is asked for"]),
    ...(/if \(document\.body\.dataset\.startup !== "failed"\) \{\s*mend\.goodStart\(\);/.test(s) && s.match(/goodStart\(/g)!.length === 1 ? [] : ["a good start is not told apart"]),
    ...(s.includes("preventDefault") ? ["the failure is swallowed, and the start reads as good"] : []),
  ];
}

/** The modules an entry reaches, by name. A plain reading of the import lines, types' too (so it errs toward reaching):
 *  corpus.ts `importsOf` loads TypeScript, which is more than a test may cost. */
function reached(entry: string): string[] {
  const seen = new Set<string>(), todo = [src(entry)];
  for (let f = todo.pop(); f !== undefined; f = todo.pop()) {
    if (seen.has(f)) continue;
    seen.add(f);
    for (const [, to] of readFileSync(f, "utf8").matchAll(/(?:\bfrom\s+|\bimport\s*\(\s*|^import\s+)"(\.[^"]+\.ts)"/gm)) todo.push(join(dirname(f), to));
  }
  return [...seen].map((f) => basename(f));
}

test("the site's entry wires it; the phone app never reaches it", () => {
  const web = readFileSync(src("web.ts"), "utf8");
  assert.deepEqual(wiringFaults(web), []);
  assert.deepEqual(wiringFaults(web.replace('"vite:preloadError"', '"error"')), ["not heard before the reader's code is asked for"]);
  assert.deepEqual(wiringFaults(`${web}mend.goodStart();\n`), ["a good start is not told apart"]);
  const app = reached("app.ts");
  assert.ok(app.includes("reader.ts"), "the walk follows the app into the reader");
  assert.ok(!app.includes("mend.ts"), "the app reaches mend.ts");
  // broken input: the site's entry, which does
  assert.ok(reached("web.ts").includes("mend.ts"));
  // (the front page's script imports nothing lazily; if it comes to, it needs this too)
  assert.ok(!/\bimport\(/.test(readFileSync(src("landing.ts"), "utf8")), "landing.ts imports lazily and has no mending");
});
