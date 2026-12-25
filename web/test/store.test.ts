/** The app's pack store (src/store.ts, docs/packs.md "Syncing"): against an in-memory storage and a fake site. Each test
 *  feeds the store an input that must not get through (a wrong file, a cut connection, a retired schema, a changed
 *  index) and checks what it does. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { PACK_SCHEMA, type PackIndex } from "../src/pack.ts";
import { baseOf, LAYOUTS } from "../scripts/site_files.ts";
import { CapacitorStorage, MemoryStorage, PackStore, sha256Hex, StorageError, syncAsks, syncLine, updateEach, weightiest, type CapFilesystem, type FileStorage, type Progress, type Seed } from "../src/store.ts";

const enc = new TextEncoder(), dec = new TextDecoder();
const ORIGIN = "https://site.test";
const BASE = `${ORIGIN}/pack/v${PACK_SCHEMA}/`;

/** A fake deploy of the site: files by index-relative name, and the index built from them. */
class Site {
  files = new Map<string, Uint8Array>();
  /** What the site serves for a name instead of its file (a wrong body under the right name). */
  override = new Map<string, Uint8Array>();
  offline = false;
  indexStatus = 200;
  /** After this many file fetches every fetch fails like a dropped connection. */
  cutAfter: number | null = null;
  fileFetches: string[] = [];
  indexFetches: RequestInit[] = [];

  constructor(content: Record<string, string>) { this.deploy(content); }
  /** A new deploy: the files are what `content` says (rawi/bundle → text), named by hash like the real ones. */
  deploy(content: Record<string, string>) {
    this.files.clear();
    this.pending = content;
  }
  private pending: Record<string, string> = {};
  async index(): Promise<PackIndex> {
    const bundles: PackIndex["bundles"] = {};
    const options: PackIndex["options"] = {};
    for (const [k, text] of Object.entries(this.pending)) {
      const bytes = enc.encode(text);
      const sha = await sha256Hex(bytes);
      const [rawi, name] = k.split("/");
      const file = name === "options" ? `options/${rawi}.${sha.slice(0, 16)}.json` : `madinah15/${rawi}/${name}.${sha.slice(0, 16)}.json`;
      this.files.set(file, bytes);
      if (name === "options") options[rawi] = { file, sha256: sha, bytes: bytes.length };
      else bundles[k] = { file, sha256: sha, bytes: bytes.length, pages: [1, 8] };
    }
    return { schema: PACK_SCHEMA, layout: "madinah15", bundles, options };
  }
  idx: PackIndex | null = null;
  fetch: typeof fetch = async (input, init) => {
    const url = String(input);
    if (this.offline) throw new TypeError("Failed to fetch");
    if (url === `${BASE}index.json`) {
      this.indexFetches.push(init ?? {});
      if (this.indexStatus !== 200) return new Response("", { status: this.indexStatus });
      this.idx ??= await this.index();
      return new Response(JSON.stringify(this.idx));
    }
    assert.ok(url.startsWith(BASE), url);
    const name = url.slice(BASE.length);
    if (this.cutAfter !== null && this.fileFetches.length >= this.cutAfter) throw new TypeError("connection reset");
    this.fileFetches.push(name);
    const body = this.override.get(name) ?? this.files.get(name);
    return body ? new Response(body.slice()) : new Response("", { status: 404 });
  };
  /** Publish a new deploy and use it from now on. */
  async redeploy(content: Record<string, string>) { this.deploy(content); this.idx = await this.index(); this.fileFetches = []; }
}

const CONTENT = { "a/p001-008": '{"a":1}', "a/p009-016": '{"a":2}', "a/p017-024": '{"a":3}', "a/options": '{"o":"a"}', "b/p001-008": '{"b":1}', "b/options": '{"o":"b"}' };
const store = (site: Site, storage = new MemoryStorage(), concurrency = 1) =>
  new PackStore(storage, { origin: ORIGIN, fetch: site.fetch, concurrency, fileTries: 2, rounds: 2, retryMs: 0, fileHeadersMs: 200, fileStallMs: 200 });

test("a file whose bytes do not match the index is never stored, and the rāwī is not available", async () => {
  const site = new Site(CONTENT);
  const idx = await site.index(); site.idx = idx;
  const bad = idx.bundles["a/p009-016"].file;
  site.override.set(bad, enc.encode('{"a":999}'));            // same name, other bytes
  const st = new MemoryStorage(), s = store(site, st);
  const r = await s.download("a");
  assert.equal(r.status, "failed");
  assert.match(r.message, /sha256/);
  assert.equal(await st.get(bad), null, "the wrong file is not stored");
  assert.equal(s.available("a"), false);
  assert.equal(await st.get("state.json"), null, "no state: nothing switched");
  assert.equal(site.fileFetches.filter((n) => n === bad).length, 2 * 2, "tried twice a round, in both rounds, then gave up");
  // and the length is checked as well as the hash
  site.override.set(bad, site.files.get(bad)!.slice(0, 3));
  assert.equal((await store(site, new MemoryStorage()).download("a")).status, "failed");
});

test("a file that is wrong once and right on the retry is stored", async () => {
  const site = new Site(CONTENT);
  const idx = (site.idx = await site.index());
  const f = idx.bundles["a/p001-008"].file;
  const real = site.fetch;
  let n = 0;
  site.fetch = async (u, i) => (String(u).endsWith(f) && n++ === 0 ? new Response("garbage") : real(u, i));
  const s = store(site);
  assert.equal((await s.download("a")).status, "ok");
  assert.ok(s.available("a"));
});

test("a retry of a wrong file goes past the HTTP cache (a cached wrong answer would come back for ever)", async () => {
  const site = new Site(CONTENT);
  const idx = (site.idx = await site.index());
  const f = idx.bundles["a/p001-008"].file;
  const real = site.fetch;
  // like a web view's cache holding wrong bytes for an immutable file: only a fetch that reloads gets the real ones
  site.fetch = async (u, i) => (String(u).endsWith(f) && i?.cache !== "reload" ? new Response("garbage") : real(u, i));
  const s = store(site);
  assert.equal((await s.download("a")).status, "ok");
  assert.ok(s.available("a"));
});

test("a download cut off after N files resumes and fetches only the files still missing", async () => {
  const site = new Site(CONTENT);
  const idx = (site.idx = await site.index());
  const total = 4;                                              // three bundles and the catalogue of "a"
  const st = new MemoryStorage();
  site.cutAfter = 2;
  const r1 = await store(site, st).download("a");
  assert.equal(r1.status, "offline");
  assert.equal(site.fileFetches.length, 2);
  assert.equal([...st.files.keys()].filter((n) => n !== "state.json").length, 2, "the two that came are stored");
  const s2 = store(site, st);
  await s2.open();
  assert.equal(s2.available("a"), false, "half a rāwī is not available");
  // one of the stored files was cut short on disk: it is fetched again, not trusted
  const [damaged] = [...st.files.keys()];
  st.files.set(damaged, st.files.get(damaged)!.slice(0, 2));
  const stored = [...st.files.keys()].filter((n) => n !== damaged);
  site.cutAfter = null; site.fileFetches = [];
  const seen: Progress[] = [];
  const r2 = await s2.download("a", (p) => seen.push(p));
  assert.equal(r2.status, "ok");
  assert.equal(site.fileFetches.length, total - stored.length, "only what was missing or damaged");
  for (const n of stored) assert.ok(!site.fileFetches.includes(n), `${n} was not fetched again`);
  assert.deepEqual(seen[0].files, stored.length, "progress starts from what is already in");
  assert.equal(seen.at(-1)!.files, total);
  assert.equal(seen.at(-1)!.bytes, seen.at(-1)!.totalBytes);
  assert.ok(s2.available("a"));
  assert.deepEqual(await s2.json(idx.bundles["a/p001-008"].file), { a: 1 });
});

test("with no network, what is stored keeps serving", async () => {
  const site = new Site(CONTENT);
  const st = new MemoryStorage();
  assert.equal((await store(site, st).download("a")).status, "ok");
  site.offline = true;
  const s = store(site, st);                                   // the app starts again, offline
  await s.open();
  assert.ok(s.available("a"));
  assert.deepEqual(await s.json(s.index!.bundles["a/p017-024"].file), { a: 3 });
  const u = await s.update();
  assert.equal(u.status, "offline");
  assert.ok(s.available("a"), "an update that could not run changed nothing");
  assert.deepEqual(await s.json(s.index!.options.a.file), { o: "a" });
  assert.equal((await s.download("b")).status, "offline", "a second rāwī cannot come either, and nothing is lost");
  assert.ok(s.available("a") && !s.available("b"));
});

test("with no network and nothing stored, the failure is a value for the UI, not an exception", async () => {
  const site = new Site(CONTENT);
  site.offline = true;
  const s = store(site);
  await s.open();
  const live = await s.fetchIndex();
  assert.equal(live.status, "offline");
  const r = await s.download("a");
  assert.equal(r.status, "offline");
  assert.match(r.message, /no connection/);
  assert.equal(s.available("a"), false);
  assert.equal(s.index, null);
});

test("an index that answers 404 means the schema is retired: the stored files are kept", async () => {
  const site = new Site(CONTENT);
  const st = new MemoryStorage();
  assert.equal((await store(site, st).download("a")).status, "ok");
  const before = [...st.files.keys()].sort();
  site.indexStatus = 404;
  const s = store(site, st);
  await s.open();
  const r = await s.update();
  assert.equal(r.status, "retired");
  assert.match(r.message, /needs updating/);
  assert.deepEqual([...st.files.keys()].sort(), before, "nothing deleted");
  assert.ok(s.available("a"));
  assert.equal((await s.download("b")).status, "retired");
  assert.ok(s.available("a"));
});

test("the index is revalidated by the browser's cache, not by a hand-set If-None-Match", async () => {
  const site = new Site(CONTENT);
  await store(site).download("a");
  assert.ok(site.indexFetches.length > 0);
  for (const init of site.indexFetches) {
    assert.equal(init.cache, "no-cache");
    assert.equal(new Headers(init.headers).has("If-None-Match"), false);
  }
});

test("a changed index: only the changed file is fetched, and the old one goes only when the new set is complete", async () => {
  const site = new Site(CONTENT);
  const st = new MemoryStorage();
  const s = store(site, st);
  await s.download("a");
  const oldIdx = s.index!;
  const oldFile = oldIdx.bundles["a/p009-016"].file;
  assert.equal((await s.update()).status, "current", "same index: nothing to do");
  await site.redeploy({ ...CONTENT, "a/p009-016": '{"a":"changed"}' });
  const newFile = site.idx!.bundles["a/p009-016"].file;
  assert.notEqual(newFile, oldFile);

  // the connection drops before the new file is in: the old set still stands
  site.cutAfter = 0;
  assert.equal((await s.update()).status, "offline");
  assert.ok(st.files.has(oldFile) && !st.files.has(newFile));
  assert.deepEqual(await s.json(oldFile), { a: 2 });
  assert.equal(s.index!.bundles["a/p009-016"].file, oldFile, "the stored index is still the old one");

  site.cutAfter = null; site.fileFetches = [];
  assert.equal((await s.update()).status, "ok");
  assert.deepEqual(site.fileFetches, [newFile], "one file fetched: the others kept their names");
  assert.ok(st.files.has(newFile));
  assert.ok(!st.files.has(oldFile), "the old file is removed once the new set is in");
  assert.equal(s.index!.bundles["a/p009-016"].file, newFile);
  assert.deepEqual(await s.json(newFile), { a: "changed" });
});

test("keepOld leaves the replaced files for a page still reading them and removes them at the next open", async () => {
  const site = new Site(CONTENT);
  const st = new MemoryStorage();
  const s = store(site, st);
  await s.download("a");
  const oldFile = s.index!.bundles["a/p001-008"].file;
  await site.redeploy({ ...CONTENT, "a/p001-008": '{"a":"new"}' });
  assert.equal((await s.update(undefined, { keepOld: true })).status, "ok");
  assert.ok(st.files.has(oldFile), "still there for the running page");
  const again = store(site, st);
  await again.open();
  assert.ok(!st.files.has(oldFile), "gone after the next launch");
  assert.ok(again.available("a"));
});

test("a rāwī the site does not have is a failure value", async () => {
  const site = new Site(CONTENT);
  const r = await store(site).download("zzz");
  assert.equal(r.status, "failed");
});

test("the deploy changing under the download (a file is 404) starts again from the index", async () => {
  const site = new Site(CONTENT);
  const st = new MemoryStorage();
  const first = (site.idx = await site.index());
  const stale = first.bundles["a/p017-024"].file;
  site.files.delete(stale);                                    // the index names a file the site no longer has
  const real = site.fetch;
  let indexCalls = 0;
  site.fetch = async (u, i) => {
    if (String(u).endsWith("index.json") && ++indexCalls === 2) { await site.redeploy({ ...CONTENT, "a/p017-024": '{"a":"fresh"}' }); }
    return real(u, i);
  };
  const s = store(site, st);
  const r = await s.download("a");
  assert.equal(r.status, "ok");
  assert.equal(indexCalls, 2);
  assert.deepEqual(await s.json(site.idx!.bundles["a/p017-024"].file), { a: "fresh" });
});

/** The app: the build's own copy of the packs (the seed) is deploy 1 of the fake site. */
async function seeded() {
  const site = new Site(CONTENT);
  site.idx = await site.index();
  const copy = new Map(site.files);
  const reads: string[] = [];
  const seed: Seed = { index: structuredClone(site.idx), read: async (n) => { reads.push(n); return copy.get(n) ?? null; } };
  const mk = (st = new MemoryStorage()) => new PackStore(st, { origin: ORIGIN, fetch: site.fetch, concurrency: 1, fileTries: 2, rounds: 2, seed });
  return { site, seed, reads, mk, names: new Set(copy.keys()) };
}

test("seed: with no network and an empty store every rāwī's files load from the seed", async () => {
  const { site, seed, mk } = await seeded();
  site.offline = true;
  const st = new MemoryStorage(), s = mk(st);
  await s.open();
  assert.deepEqual(s.ruwat, ["a", "b"]);
  for (const r of s.ruwat) assert.ok(s.available(r));
  for (const r of s.ruwat) for (const e of PackStore.filesOf(seed.index, r)) {
    assert.deepEqual(await s.json(e.file), JSON.parse(dec.decode(site.files.get(e.file)!)), e.file);
  }
  assert.equal(st.files.size, 0, "nothing was copied into the store");
  assert.equal((await s.update()).status, "offline");
  assert.deepEqual(s.ruwat, ["a", "b"], "and the failed update changed nothing");
  await assert.rejects(s.json("madinah15/a/nope.json"), /not stored/);
});

test("seed: the same live index is current and downloads nothing", async () => {
  const { site, mk } = await seeded();
  const r = await mk().update();
  assert.equal(r.status, "current");
  assert.equal(site.fileFetches.length, 0);
});

test("seed: after a sync that changed one bundle, that bundle is read from the store and the others from the seed", async () => {
  const { site, seed, reads, mk, names } = await seeded();
  const st = new MemoryStorage(), s = mk(st);
  await s.open();
  const oldFile = seed.index.bundles["b/p001-008"].file;
  await site.redeploy({ ...CONTENT, "b/p001-008": '{"b":"changed"}' });
  const newFile = site.idx!.bundles["b/p001-008"].file;
  const r = await s.update();
  assert.equal(r.status, "ok");
  assert.match(r.message, /updated: 1 files/);
  assert.deepEqual(site.fileFetches, [newFile], "only the changed file came; no seed file was downloaded");
  for (const n of site.fileFetches) assert.ok(!names.has(n), `${n} is in the seed`);
  assert.deepEqual([...st.files.keys()].sort(), [newFile, "state.json"].sort(), "the store holds that one file and its state");
  reads.length = 0;
  assert.deepEqual(await s.json(newFile), { b: "changed" });
  assert.deepEqual(await s.json(site.idx!.bundles["a/p001-008"].file), { a: 1 });
  assert.deepEqual(reads, [site.idx!.bundles["a/p001-008"].file], "the unchanged file was read from the seed, the new one not");
  assert.notEqual(newFile, oldFile);
  // the app starts again: the stored state still reads, offline
  site.offline = true;
  const again = mk(st);
  await again.open();
  assert.equal(again.index!.bundles["b/p001-008"].file, newFile);
  assert.deepEqual(await again.json(newFile), { b: "changed" });
});

test("seed: an interrupted sync leaves the seed serving, and resumes without refetching", async () => {
  const { site, seed, mk } = await seeded();
  await site.redeploy({ ...CONTENT, "a/p001-008": '{"a":"x"}', "a/p009-016": '{"a":"y"}' });
  const st = new MemoryStorage(), s = mk(st);
  site.cutAfter = 1;
  assert.equal((await s.update()).status, "offline");
  assert.equal(s.index!.bundles["a/p001-008"].file, seed.index.bundles["a/p001-008"].file, "still the seed's index");
  assert.deepEqual(await s.json(seed.index.bundles["a/p001-008"].file), { a: 1 });
  site.cutAfter = null; site.fileFetches = [];
  assert.equal((await s.update()).status, "ok");
  assert.equal(site.fileFetches.length, 1, "the second file only");
});

test("seed: an app update that ships another seed starts again from it", async () => {
  const one = await seeded();
  const st = new MemoryStorage();
  await one.site.redeploy({ ...CONTENT, "a/p001-008": '{"a":"x"}' });
  assert.equal((await one.mk(st).update()).status, "ok");
  assert.ok(st.files.size > 1);
  // the new app's seed is the newer deploy; the stored state was made over the old seed and is dropped
  const newer = await one.site.index();
  const seed2: Seed = { index: newer, read: async (n) => one.site.files.get(n) ?? null };
  const s2 = new PackStore(st, { origin: ORIGIN, fetch: one.site.fetch, seed: seed2 });
  await s2.open();
  assert.equal(st.files.size, 0);
  assert.deepEqual(s2.index, newer);
});

// --- failures a reader meets (audit 2026-12-17 §2) -------------------------------------------------------------------

/** A fetch that never answers a file until its signal aborts, like a connection that stalls. */
const stall = (real: typeof fetch, only: string, times = Infinity): typeof fetch => {
  let n = 0;
  return (u, i) => String(u).endsWith(only) && n++ < times
    ? new Promise<Response>((_, no) => { i?.signal?.addEventListener("abort", () => no(i.signal!.reason)); })
    : real(u, i);
};

test("a download that stalls ends in a message, after its tries, not in 'Downloading' for good", async () => {
  const site = new Site(CONTENT);
  const idx = (site.idx = await site.index());
  const f = idx.bundles["a/p009-016"].file;
  site.fetch = stall(site.fetch, f);
  const st = new MemoryStorage(), s = store(site, st);
  const t0 = Date.now();
  const r = await s.download("a");
  assert.equal(r.status, "offline", "a value for the page, not a hang");
  assert.match(r.message, /no response in 0\.2 s/, "the response never began: the headers' limit");
  assert.match(r.message, /after 2 tries/);
  assert.ok(r.message.includes(f));
  assert.ok(Date.now() - t0 < 5000);
  assert.equal(s.available("a"), false);
  assert.equal(await st.get("state.json"), null, "nothing switched");
});

/** The file's body as a slow trickle: `n` chunks, one every `gapMs`; silent after `stopAfter` chunks if given. */
const slowFile = (real: typeof fetch, only: string, n: number, gapMs: number, stopAfter?: number): typeof fetch => async (u, i) => {
  const r = await real(u, i);
  if (!String(u).endsWith(only)) return r;
  const bytes = new Uint8Array(await r.arrayBuffer());
  const size = Math.ceil(bytes.length / n);
  let k = 0;
  return new Response(new ReadableStream<Uint8Array>({
    async pull(c) {
      if (stopAfter !== undefined && k >= stopAfter) return new Promise<void>(() => {});
      if (k * size >= bytes.length) return c.close();
      await new Promise((ok) => setTimeout(ok, gapMs));
      c.enqueue(bytes.slice(k * size, ++k * size));
    },
  }));
};

test("a slow download that keeps moving is stored; one that goes silent half way ends in a message that is true", async () => {
  const content = { ...CONTENT, "a/p009-016": JSON.stringify({ pad: "x".repeat(400) }) };
  const site = new Site(content);
  const idx = (site.idx = await site.index());
  const f = idx.bundles["a/p009-016"].file;
  // 40 chunks 30 ms apart: 1.2 s in all, six times the 200 ms stall limit, no silence longer than it
  const real = site.fetch;
  site.fetch = slowFile(real, f, 40, 30);
  const s = store(site);
  assert.equal((await s.download("a")).status, "ok", "slow is not stalled");
  assert.ok(s.available("a"));
  // silent after 10 chunks: the bytes that came are not enough, and the wait ran out
  site.fetch = slowFile(real, f, 40, 30, 10);
  const r = await store(site).download("a");
  assert.equal(r.status, "offline");
  assert.match(r.message, /no data for 0\.2 s/, "it says what it measured: silence");
  assert.ok(r.message.includes(f));
});

test("a download that stalls once and then answers is retried and stored", async () => {
  const site = new Site(CONTENT);
  const idx = (site.idx = await site.index());
  const f = idx.bundles["a/p009-016"].file;
  site.fetch = stall(site.fetch, f, 1);
  const s = store(site);
  assert.equal((await s.download("a")).status, "ok");
  assert.ok(s.available("a"));
});

test("a lost connection mid-file is retried before the round is given up", async () => {
  const site = new Site(CONTENT);
  const idx = (site.idx = await site.index());
  const f = idx.bundles["a/p001-008"].file;
  const real = site.fetch;
  let n = 0;
  site.fetch = async (u, i) => { if (String(u).endsWith(f) && n++ === 0) throw new TypeError("connection reset"); return real(u, i); };
  assert.equal((await store(site).download("a")).status, "ok");
  assert.equal(n, 2, "tried again once");
});

test("an index answered with a web page (200 and HTML) is told from a bad index and from a missing one", async () => {
  const site = new Site(CONTENT);
  site.fetch = async () => new Response("<!doctype html><title>al-Mushaf</title>", { status: 200, headers: { "content-type": "text/html; charset=utf-8" } });
  const r = await store(site).download("a");
  assert.equal(r.status, "failed");
  assert.match(r.message, /web page, not the index/);
  // and with the 404.html in place the same request is a 404: retired
  site.fetch = async () => new Response("<!doctype html>", { status: 404, headers: { "content-type": "text/html" } });
  assert.equal((await store(site).download("a")).status, "retired");
});

test("a pack file answered with a web page is named so, not as a hash mismatch", async () => {
  const site = new Site(CONTENT);
  const idx = (site.idx = await site.index());
  const f = idx.bundles["a/p001-008"].file;
  const real = site.fetch;
  site.fetch = async (u, i) => String(u).endsWith(f) ? new Response("<!doctype html>", { headers: { "content-type": "text/html" } }) : real(u, i);
  const r = await store(site).download("a");
  assert.equal(r.status, "failed");
  assert.match(r.message, /web page/);
});

test("storage that will not open is a StorageError that says so, not a bare rejection", async () => {
  const blocked: FileStorage = {
    get: async () => { throw new DOMException("The operation is insecure.", "SecurityError"); },
    put: async () => {}, delete: async () => {}, list: async () => [],
  };
  const s = new PackStore(blocked, { origin: ORIGIN });
  await assert.rejects(s.open(), (e: Error) => e instanceof StorageError && /storage/.test(e.message) && /insecure/.test(e.message));
});

test("seed: a seed index that differs only in its build stamp is the same seed (an app rebuild keeps the downloads)", async () => {
  const { site, seed, mk } = await seeded();
  const st = new MemoryStorage();
  await site.redeploy({ ...CONTENT, "a/p001-008": '{"a":"x"}' });
  const s1 = mk(st);
  await s1.open();   // the seed's id is made here: a sync without an open writes a state with none
  assert.equal((await s1.update()).status, "ok");
  const n = st.files.size;
  assert.ok(n > 1);
  const stamped: Seed = { ...seed, index: { ...seed.index, build: { commit: "abc1234567", date: "2026-12-18" } } };
  const s2 = new PackStore(st, { origin: ORIGIN, fetch: site.fetch, seed: stamped });
  await s2.open();
  assert.equal(st.files.size, n, "nothing dropped");
  // broken input: another seed (a changed file) does drop it
  const other: Seed = { index: await site.index(), read: async () => null };
  other.index.bundles["a/p001-008"] = { ...other.index.bundles["a/p001-008"], sha256: "0".repeat(64) };
  await new PackStore(st, { origin: ORIGIN, fetch: site.fetch, seed: other }).open();
  assert.equal(st.files.size, 0);
});

test("the app build: each layout's pack/v5/index.json lists only files the build holds, with the right sha256 (when built: npm run build:app)", { skip: !existsSync(fileURLToPath(new URL("../dist-app/index.html", import.meta.url))) && "dist-app/ not built" }, async () => {
  const root = fileURLToPath(new URL("../dist-app/", import.meta.url)), top = readdirSync(root);
  assert.ok(top.includes("hb-madina.otf") && top.includes("index.html"));
  assert.match(readFileSync(join(root, "index.html"), "utf8"), /<script type="module"[^>]*src="\/assets\//);
  for (const id of LAYOUTS) {
    const out = join(root, baseOf(id)), names = readdirSync(out);
    assert.ok(!names.includes("page"), `${id}: no page/ (every page is in a pack)`);
    for (const f of ["site.json", "pack", "madd", "ayat"]) assert.ok(names.includes(f), `${id}: ${f}`);
    const site = JSON.parse(readFileSync(join(out, "site.json"), "utf8"));
    assert.deepEqual(site.views.ruwat, {});
    assert.deepEqual([site.layout, site.layouts.map((l: { id: string }) => l.id)], [id, [...LAYOUTS]]);
    const dir = join(out, `pack/v${PACK_SCHEMA}`);
    const idx = JSON.parse(readFileSync(join(dir, "index.json"), "utf8")) as PackIndex;
    assert.equal(idx.layout, id);
    const ruwat = PackStore.ruwatOf(idx);
    assert.equal(ruwat.length, 20);
    let n = 0;
    for (const r of ruwat) for (const e of PackStore.filesOf(idx, r)) {
      const b = readFileSync(join(dir, e.file));
      assert.equal(b.length, e.bytes, e.file);
      assert.equal(await sha256Hex(new Uint8Array(b)), e.sha256, e.file);
      n++;
    }
    assert.equal(n, Object.keys(idx.bundles).length + Object.keys(idx.options).length);
  }
});

// --- the two page layouts in the app (src/app.ts) ---------------------------------------------------------------------

/** The Filesystem plugin over a map of paths, as far as `CapacitorStorage` uses it. */
class FakeFilesystem implements CapFilesystem {
  readonly at = new Map<string, string>();
  async writeFile(o: { path: string; data: string }) { this.at.set(o.path, o.data); }
  async readFile(o: { path: string }) { const data = this.at.get(o.path); if (data === undefined) throw new Error("File does not exist."); return { data }; }
  async deleteFile(o: { path: string }) { if (!this.at.delete(o.path)) throw new Error("File does not exist."); }
  async readdir(o: { path: string }) {
    const dir = o.path.endsWith("/") ? o.path : `${o.path}/`, seen = new Map<string, string>();
    for (const p of this.at.keys()) if (p.startsWith(dir)) { const [name, ...rest] = p.slice(dir.length).split("/"); seen.set(name, rest.length ? "directory" : "file"); }
    if (!seen.size) throw new Error("Folder does not exist.");
    return { files: [...seen].map(([name, type]) => ({ name, type })) };
  }
}

test("each page layout has its own store: what one syncs, drops and starts again leaves the other's files", async () => {
  const other = Object.fromEntries(Object.entries(CONTENT).map(([k, v]) => [k, v.replace("}", ',"rows":13}')]));
  /** Both layouts synced on one device, then the default's site changed and synced again: the files each has at the end. */
  const run = async (folder: string) => {
    const fs = new FakeFilesystem(), site = new Site(CONTENT), site13 = new Site(other);
    const at = (base: string) => new CapacitorStorage(fs, PACK_SCHEMA, "D", base);
    await store(site13, at(folder) as unknown as MemoryStorage).download("a");
    await store(site, at("") as unknown as MemoryStorage).download("a");
    await site.redeploy({ ...CONTENT, "a/p001-008": '{"a":"new"}' });
    const s = store(site, at("") as unknown as MemoryStorage);
    await s.open();
    assert.equal((await s.update()).status, "ok");
    const again = store(site13, at(folder) as unknown as MemoryStorage);
    await again.open();
    const files = site13.idx!.bundles["a/p001-008"].file;
    return { paths: [...fs.at.keys()], page: await again.json(files).catch(() => null) };
  };
  const apart = await run("/indopak13");
  assert.deepEqual(apart.page, { a: 1, rows: 13 });
  assert.ok(apart.paths.includes(`packs/v${PACK_SCHEMA}/state.json`) && apart.paths.includes(`packs/indopak13/v${PACK_SCHEMA}/state.json`), "the default's folder is the one it always was");
  // broken input: one folder for both, and the second layout's files are gone
  assert.equal((await run("")).page, null);
});

test("what is said of both layouts' syncs: what asks most, and up to date only where both are", () => {
  const r = (status: "ok" | "current" | "offline" | "retired" | "failed") => ({ status, message: status }), threw = { error: new Error("x") };
  const of = (...got: Parameters<typeof weightiest>[0][number][]) => { const w = weightiest(got); return "error" in w ? "threw" : w.status; };
  assert.equal(of(r("current"), r("current")), "current");
  for (const [a, b] of [["ok", "current"], ["offline", "current"], ["ok", "offline"], ["retired", "ok"], ["failed", "retired"]] as const)
    assert.deepEqual([of(r(a), r(b)), of(r(b), r(a))], [a, a], `${a}, ${b}`);
  assert.equal(of(r("failed"), threw), "threw");
});

/** A device whose app is closed in the middle of its `at`-th write: that file is cut short, and nothing after it happens. */
class ClosedStorage extends MemoryStorage {
  writes: string[] = [];
  private readonly at: number;
  private readonly closed: () => void;
  constructor(files: Map<string, Uint8Array>, at: number, closed: () => void) { super(); this.at = at; this.closed = closed; for (const [k, v] of files) this.files.set(k, v); }
  async put(name: string, bytes: Uint8Array) {
    if (this.writes.length > this.at) return new Promise<void>(() => {});
    this.writes.push(name);
    if (this.writes.length <= this.at) return super.put(name, bytes);
    await super.put(name, bytes.slice(0, name.includes("state") ? 0 : 5));
    this.closed();
    return new Promise<void>(() => {});
  }
}

test("the app closed in the middle of any write: the stored state still opens, as it was or as it was to be", async () => {
  const site = new Site(CONTENT), first = new MemoryStorage();
  await store(site, first).download("a");
  await site.redeploy({ ...CONTENT, "a/p001-008": '{"a":"new"}' });
  /** An update and the next launch's tidying, closed at the write `at`; then what a new launch finds. */
  const run = async (from: Map<string, Uint8Array>, at: number, work: (s: PackStore) => Promise<unknown>, spoil = false) => {
    let shut!: () => void;
    const closing = new Promise<"closed">((ok) => { shut = () => ok("closed"); });
    const st = new ClosedStorage(from, at, shut), end = await Promise.race([work(store(site, st)).then(() => "done"), closing]);
    const cut = end === "closed" ? st.writes.at(-1)! : null, next = new MemoryStorage();
    for (const [k, v] of st.files) if (!(spoil && k === "state.next.json")) next.files.set(k, v);
    const s = store(site, next);
    await s.open();
    return { cut, problem: s.stateProblem, ruwat: s.ruwat, files: st.files };
  };
  const update = async (s: PackStore) => { await s.open(); return s.update(undefined, { keepOld: true }); };
  const updated = (await run(first.files, Infinity, update)).files;
  for (const [from, work] of [[first.files, update], [updated, (s: PackStore) => s.open()]] as const) {
    const cuts: string[] = [];
    for (let at = 0; ; at++) {
      const r = await run(from, at, work);
      assert.deepEqual([r.problem, r.ruwat], [null, ["a"]], `closed while writing ${r.cut}`);
      if (!r.cut) break;
      cuts.push(r.cut);
    }
    assert.deepEqual(cuts.slice(-2), ["state.next.json", "state.json"], "both writes of the state were tried");
    // broken input: without the copy beside it, a state cut short cannot be read
    assert.match((await run(from, cuts.length - 1, work, true)).problem ?? "", /the stored state is unreadable/);
  }
  assert.ok(!updated.has("state.next.json"), "the copy is gone once the state is written");
});

test("a sync that throws still ends in a line for the reader, and the other layout is still brought up to date", async () => {
  const tried: string[] = [];
  const run = (by: Record<string, () => Promise<{ status: "ok" | "current" | "offline"; message: string }>>) => {
    tried.length = 0;
    return updateEach(Object.keys(by), (base) => { tried.push(base); return by[base](); });
  };
  const says = (status: "ok" | "current" | "offline") => async () => ({ status, message: status });
  const boom = async () => { throw new Error("the device would not open its storage"); };
  for (const by of [{ "": boom, "/b": says("current") }, { "": says("current"), "/b": boom }]) {
    const r = await run(by);
    assert.ok("error" in r, "the failure is what is said, whichever layout it was");
    assert.match(syncLine(r), /the device would not open its storage/);
    assert.equal(syncAsks(r), true, "it is shown over the page, not in the View sheet only");
    assert.deepEqual(tried, ["", "/b"]);
  }
  const off = await run({ "": says("offline"), "/b": says("ok") });
  assert.deepEqual(["status" in off && off.status, tried], ["offline", [""]], "offline: the second would wait for the same site");
});

// --- the index is read with limits on silence, like the files (audit 2026-12-18) ------------------------------------

/** The live index as a body that trickles: `n` chunks `gapMs` apart; silent after `stopAfter` chunks if given. */
const slowIndex = (real: typeof fetch, n: number, gapMs: number, stopAfter?: number): typeof fetch => async (u, i) => {
  const r = await real(u, i);
  if (!String(u).endsWith("index.json")) return r;
  const bytes = new Uint8Array(await r.arrayBuffer());
  const size = Math.ceil(bytes.length / n);
  let k = 0;
  return new Response(new ReadableStream<Uint8Array>({
    async pull(c) {
      if (stopAfter !== undefined && k >= stopAfter) return new Promise<void>(() => {});
      if (k * size >= bytes.length) return c.close();
      await new Promise((ok) => setTimeout(ok, gapMs));
      c.enqueue(bytes.slice(k * size, ++k * size));
    },
  }), { headers: { "content-type": "application/json" } });
};

test("an index that arrives slowly but keeps moving is read; one that goes silent is offline, not a bad index", async () => {
  const site = new Site(CONTENT);
  site.idx = await site.index();
  const real = site.fetch;
  // 40 chunks 30 ms apart: 1.2 s in all, six times the 200 ms stall limit, and no gap longer than it
  site.fetch = slowIndex(real, 40, 30);
  assert.equal((await store(site).fetchIndex()).status, "ok", "slow is not stalled");
  // silent after 10 chunks: half an index is not unreadable, it is unfinished
  site.fetch = slowIndex(real, 40, 30, 10);
  const t0 = Date.now();
  const live = await store(site).fetchIndex();
  assert.equal(live.status, "offline");
  if (live.status === "offline") assert.match(live.message, /no data for 0\.2 s/);
  assert.ok(Date.now() - t0 < 2000);
  // and the sync says the same, so the app shows "Offline or too slow"
  assert.equal((await store(site).download("a")).status, "offline");
  // an index that does arrive whole but is not one is still a failure
  site.fetch = async (u, i) => String(u).endsWith("index.json") ? new Response("{not json", { headers: { "content-type": "application/json" } }) : real(u, i);
  assert.equal((await store(site).fetchIndex()).status, "failed");
});

test("an index request that never begins is offline within the headers limit", async () => {
  const site = new Site(CONTENT);
  site.fetch = stall(site.fetch, "index.json");
  const live = await store(site).fetchIndex();
  assert.equal(live.status, "offline");
  if (live.status === "offline") assert.match(live.message, /no response in 0\.2 s/);
});

test("the status line: a finished update, and an update that throws instead of resolving", async () => {
  assert.ok(syncLine({ status: "offline", message: "x" }).startsWith("Offline or too slow: using the readings built into the app."), "the words the mobile checks look for");
  const site = new Site(CONTENT);
  site.idx = await site.index();
  const st = new MemoryStorage();
  st.list = async () => { throw new Error("disk gone"); };
  const s = store(site, st);
  // the way app.ts chains it: a rejection must still end in a line, not leave "Checking…"
  let line = "Checking for updated readings…";
  await s.download("a").then((r) => { line = syncLine(r); }, (error) => { line = syncLine({ error }); });
  assert.match(line, /^Update failed: .*disk gone/);
});
