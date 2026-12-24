/** Which bundles are fetched ahead (src/prefetch.ts), and when not at all. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { prefetchAround, prefetchFiles, type PrefetchEnv } from "../src/prefetch.ts";
import type { PackIndex } from "../src/pack.ts";

const index = (names: string) => ({
  bundles: Object.fromEntries([["hafs", 1, 8], ["hafs", 9, 16], ["hafs", 17, 24], ["warsh", 9, 16]]
    .reverse().map(([r, a, b]) => [`${r}/p${a}`, { file: `${names}${r}-${a}`, pages: [a, b], sha256: "", bytes: 0 }])),
}) as unknown as PackIndex;

test("the bundle after and the bundle before, the same rāwī", () => {
  const i = index("");
  assert.deepEqual(prefetchFiles(i, "hafs", 12), ["hafs-17", "hafs-1"]);
  assert.deepEqual(prefetchFiles(i, "hafs", 1), ["hafs-9"], "nothing before the first");
  assert.deepEqual(prefetchFiles(i, "hafs", 24), ["hafs-9"], "nothing after the last");
  assert.deepEqual(prefetchFiles(i, "warsh", 9), [], "never another rāwī's");
  assert.deepEqual(prefetchFiles(i, "hafs", 40), [], "a page with no pack");
  assert.deepEqual(prefetchFiles(i, "qalun", 12), []);
});

const settle = () => new Promise((ok) => setImmediate(ok));
function env(saveData: boolean, status = 200) {
  const asked: string[] = [];
  const e: PrefetchEnv = { fetch: async (url) => { asked.push(url); return new Response("{}", { status }); }, saveData: () => saveData, idle: (f) => f() };
  return { e, asked };
}

test("fetched once each when idle; nothing on a save-data connection; asked again after a failure", async () => {
  const saving = env(true);
  prefetchAround(index("s-"), "hafs", 12, saving.e);
  assert.deepEqual(saving.asked, []);

  let later: (() => void) | null = null;
  const ok = env(false);
  prefetchAround(index("a-"), "hafs", 12, { ...ok.e, idle: (f) => { later = f; } });
  assert.deepEqual(ok.asked, [], "nothing before the browser is idle");
  later!();
  assert.deepEqual(ok.asked, ["/pack/v5/a-hafs-17", "/pack/v5/a-hafs-1"]);
  await settle();
  prefetchAround(index("a-"), "hafs", 12, ok.e);
  assert.equal(ok.asked.length, 2, "not twice");

  const failing = env(false, 404);
  prefetchAround(index("f-"), "hafs", 1, failing.e);
  await settle(); await settle();
  prefetchAround(index("f-"), "hafs", 1, failing.e);
  assert.equal(failing.asked.length, 2);
});

test("a layout other than the default: its bundles are fetched under its base, and apart from the default's", () => {
  const e = env(false);
  prefetchAround(index("b-"), "hafs", 12, e.e, "/indopak13");
  prefetchAround(index("b-"), "hafs", 12, e.e);
  assert.deepEqual(e.asked, ["/indopak13/pack/v5/b-hafs-17", "/indopak13/pack/v5/b-hafs-1", "/pack/v5/b-hafs-17", "/pack/v5/b-hafs-1"]);
});
