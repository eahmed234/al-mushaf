/** Which files are fetched ahead (src/prefetch.ts), and when not at all. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { prefetchAround, prefetchFiles, type PrefetchEnv } from "../src/prefetch.ts";
import { publishedIndex, publishedReadings } from "../scripts/node.ts";

/** Pages 1-24 whose words are in three files, page 9 with words of two: `n` names them apart from another test's. */
const readings = (n = "") => ({
  filesOf: async (p: number) => (p < 1 || p > 24 ? [] : p < 9 ? [`${n}a`] : p === 9 ? [`${n}a`, `${n}b`] : p < 17 ? [`${n}b`] : [`${n}c`]),
});

test("the words after and the words before", async () => {
  const r = readings();
  assert.deepEqual(await prefetchFiles(r, 12), ["c", "a"]);
  assert.deepEqual(await prefetchFiles(r, 1), ["b"], "nothing before the first");
  assert.deepEqual(await prefetchFiles(r, 24), ["b"], "nothing after the last");
  assert.deepEqual(await prefetchFiles(r, 9), ["c"], "a page of two files has both already");
  assert.deepEqual(await prefetchFiles(r, 40), [], "no such page");
});

test("the published pages: every page's neighbours' files are among its own and those fetched ahead", { skip: !publishedIndex() && "nothing published (npm run assets)" }, async () => {
  for (const layout of Object.keys(publishedIndex()!.layouts)) {
    const r = publishedReadings(layout), [first, last] = r.span;
    for (let p = first; p <= last; p++) {
      const here = await r.filesOf(p), ahead = await prefetchFiles(r, p), have = new Set([...here, ...ahead]);
      assert.ok(here.length >= 1 && here.length <= 2 && ahead.length <= 2, `${layout} page ${p}: ${here.length} and ${ahead.length} files`);
      if (p < last) for (const f of await r.filesOf(p + 1)) assert.ok(have.has(f), `${layout} page ${p}: the next page's ${f}`);
      if (p > first) for (const f of await r.filesOf(p - 1)) assert.ok(have.has(f), `${layout} page ${p}: the page before's ${f}`);
    }
  }
});

const settle = () => new Promise((ok) => setTimeout(ok, 5));
function env(saveData: boolean, status = 200) {
  const asked: string[] = [];
  const e: PrefetchEnv = { fetch: async (url) => { asked.push(url); return new Response("{}", { status }); }, saveData: () => saveData, idle: (f) => f() };
  return { e, asked };
}

test("fetched once each when idle; nothing on a save-data connection; asked again after a failure", async () => {
  const saving = env(true);
  prefetchAround(readings("s-"), 12, saving.e);
  await settle();
  assert.deepEqual(saving.asked, []);

  let later: (() => void) | null = null;
  const ok = env(false);
  prefetchAround(readings("a-"), 12, { ...ok.e, idle: (f) => { later = f; } });
  await settle();
  assert.deepEqual(ok.asked, [], "nothing before the browser is idle");
  later!();
  await settle();
  assert.deepEqual(ok.asked, ["/data/v6/a-c", "/data/v6/a-a"]);
  prefetchAround(readings("a-"), 12, ok.e);
  await settle();
  assert.equal(ok.asked.length, 2, "not twice");

  const failing = env(false, 404);
  for (const n of [1, 2]) {
    prefetchAround(readings("f-"), 1, failing.e);
    await settle();
    assert.equal(failing.asked.length, n);
  }
  // the pages' own file did not load: nothing is thrown, and nothing asked for
  const none = env(false);
  prefetchAround({ filesOf: async () => { throw new Error("offline"); } }, 12, none.e);
  await settle();
  assert.deepEqual(none.asked, []);
});
