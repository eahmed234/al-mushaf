/** The app's store (src/store.ts, docs/packs.md "Syncing"): against an in-memory storage and a fake site. Each test
 *  feeds the store an input that must not get through (a wrong file, a cut connection, a retired schema, a changed
 *  index) and checks what it does. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { DATA_SCHEMA, dataPath, indexFiles, type DataIndex } from "../src/readings.ts";
import { baseOf, LAYOUTS } from "../scripts/site_files.ts";
import { CapacitorStorage, dropOld, MemoryStorage, ReadingsStore, StorageError, syncAsks, syncLine, type CapFilesystem, type FileStorage, type Progress, type Seed } from "../src/store.ts";
import { namedIn } from "../src/sw.ts";

const enc = new TextEncoder(), dec = new TextDecoder();
const ORIGIN = "https://site.test";
const BASE = `${ORIGIN}/${dataPath()}`;
const sha256 = (b: Uint8Array) => createHash("sha256").update(b).digest("hex");

/** What a deploy publishes, by each file's name without its hash: two parts, two layouts of two ruwāt, the verses and the search. */
type Content = Record<string, string>;
const CONTENT: Content = {
  "text/00": '{"t":0}', "stop/00": '{"s":0}', "text/01": '{"t":1}', "stop/01": '{"s":1}',
  "pages/madinah15/001": '{"p":1}', "options/madinah15/a": '{"o":"a"}', "options/madinah15/b": '{"o":"b"}',
  "pages/indopak13/001": '{"p":13}', "options/indopak13/a": '{"o":"a13"}', "options/indopak13/b": '{"o":"b13"}',
  "more/shawahid": '{"v":1}', "more/search": '{"q":1}',
};
const ALL = Object.keys(CONTENT).length;
/** The files of `content` and the index that names them. */
function published(content: Content): { files: Map<string, Uint8Array>; index: DataIndex } {
  const files = new Map<string, Uint8Array>();
  const put = (what: string) => {
    const bytes = enc.encode(content[what]), sha = sha256(bytes), file = `${what}.${sha.slice(0, 16)}.json`;
    files.set(file, bytes);
    return { file, sha256: sha, bytes: bytes.length };
  };
  const layout = (id: string) => ({ pages: [{ ...put(`pages/${id}/001`), pages: [1, 8] as [number, number] }], options: { a: put(`options/${id}/a`), b: put(`options/${id}/b`) } });
  const index: DataIndex = {
    schema: DATA_SCHEMA, font: { file: "hb-madina.otf" }, ruku: {}, alifs: {}, ruwat: { a: { ayah_count: "kufi", signs: null }, b: { ayah_count: "kufi", signs: null } },
    parts: ["00", "01"].map((n) => ({ words: 9, text: put(`text/${n}`), stop: put(`stop/${n}`) })),
    layouts: { madinah15: layout("madinah15"), indopak13: layout("indopak13") },
    more: { shawahid: put("more/shawahid"), search: put("more/search") },
  };
  return { files, index };
}
/** The name an index has for a file. */
const nameIn = (index: DataIndex, what: string) => indexFiles(index).find((e) => e.file.startsWith(`${what}.`))!.file;

/** A fake deploy of the site. */
class Site {
  files: Map<string, Uint8Array>;
  idx: DataIndex;
  /** What the site serves for a name instead of its file (a wrong body under the right name). */
  override = new Map<string, Uint8Array>();
  offline = false;
  indexStatus = 200;
  /** After this many file fetches every fetch fails like a dropped connection. */
  cutAfter: number | null = null;
  fileFetches: string[] = [];
  indexFetches: RequestInit[] = [];

  constructor(content: Content) { ({ files: this.files, index: this.idx } = published(content)); }
  name(what: string) { return nameIn(this.idx, what); }
  fetch: typeof fetch = async (input, init) => {
    const url = String(input);
    if (this.offline) throw new TypeError("Failed to fetch");
    if (url === `${BASE}index.json`) {
      this.indexFetches.push(init ?? {});
      if (this.indexStatus !== 200) return new Response("", { status: this.indexStatus });
      return new Response(JSON.stringify(this.idx));
    }
    assert.ok(url.startsWith(BASE), url);
    const name = url.slice(BASE.length);
    if (this.cutAfter !== null && this.fileFetches.length >= this.cutAfter) throw new TypeError("connection reset");
    this.fileFetches.push(name);
    const body = this.override.get(name) ?? this.files.get(name);
    return body ? new Response(body.slice()) : new Response("", { status: 404 });
  };
  /** A new deploy, whose files are the only ones there from now on. */
  redeploy(content: Content) { ({ files: this.files, index: this.idx } = published(content)); this.fileFetches = []; }
}

const seedOf = (content: Content, reads: string[] = []): Seed => {
  const { files, index } = published(content);
  return { index, read: async (n) => { reads.push(n); return files.get(n) ?? null; } };
};
/** An app built from readings of which the site has every file otherwise by now: a sync fetches them all. */
const OLD: Content = Object.fromEntries(Object.entries(CONTENT).map(([k, v]) => [k, v.replace("}", ',"old":1}')]));
const store = (site: Site, storage: FileStorage = new MemoryStorage(), seed = seedOf(OLD)) =>
  new ReadingsStore(storage, seed, { origin: ORIGIN, fetch: site.fetch, concurrency: 1, fileTries: 2, rounds: 2, retryMs: 0, fileHeadersMs: 200, fileStallMs: 200 });
/** The same, opened, as the app has it. */
const opened = async (...a: Parameters<typeof store>) => { const s = store(...a); await s.open(); return s; };
/** Which build's readings a store serves: the old one's, or the site's. */
const serves = (s: ReadingsStore, site: Site) => (JSON.stringify(s.index) === JSON.stringify(site.idx) ? "the site's" : JSON.stringify(s.index) === JSON.stringify(seedOf(OLD).index) ? "the app's own" : "neither");

test("every file an index names is one the store keeps: every layout, the stops, the options, the verses and the search", () => {
  const { index, files } = published(CONTENT), kept = indexFiles(index).map((e) => e.file);
  assert.deepEqual([...kept].sort(), [...files.keys()].sort());
  // (the worker finds them by walking the index whatever its shape: a file added to the index and left out of `indexFiles` shows)
  assert.deepEqual([...namedIn(index, `/${dataPath()}`).values()].map((f) => f.slice(dataPath().length + 1)).sort(), [...kept].sort());
  assert.equal(indexFiles({ ...index, more: { shawahid: index.more.shawahid } }).length, ALL - 1, "a build without the search");
});

test("a file whose bytes do not match the index is never stored, and nothing is switched to", async () => {
  const site = new Site(CONTENT), bad = site.name("text/01");
  site.override.set(bad, enc.encode('{"t":999}'));            // same name, other bytes
  const st = new MemoryStorage(), s = await opened(site, st);
  const r = await s.update();
  assert.equal(r.status, "failed");
  assert.match(r.message, /sha256/);
  assert.equal(await st.get(bad), null, "the wrong file is not stored");
  assert.equal(serves(s, site), "the app's own");
  assert.equal(await st.get("state.json"), null, "no state: nothing switched");
  assert.equal(site.fileFetches.filter((n) => n === bad).length, 2 * 2, "tried twice a round, in both rounds, then gave up");
  // and the length is checked as well as the hash
  site.override.set(bad, site.files.get(bad)!.slice(0, 3));
  assert.equal((await (await opened(site)).update()).status, "failed");
});

test("a file that is wrong once and right on the retry is stored", async () => {
  const site = new Site(CONTENT), f = site.name("text/00"), real = site.fetch;
  let n = 0;
  site.fetch = async (u, i) => (String(u).endsWith(f) && n++ === 0 ? new Response("garbage") : real(u, i));
  const s = await opened(site);
  assert.equal((await s.update()).status, "ok");
  assert.equal(serves(s, site), "the site's");
});

test("a retry of a wrong file goes past the HTTP cache (a cached wrong answer would come back for ever)", async () => {
  const site = new Site(CONTENT), f = site.name("text/00"), real = site.fetch;
  // like a web view's cache holding wrong bytes for an immutable file: only a fetch that reloads gets the real ones
  site.fetch = async (u, i) => (String(u).endsWith(f) && i?.cache !== "reload" ? new Response("garbage") : real(u, i));
  const s = await opened(site);
  assert.equal((await s.update()).status, "ok");
  assert.equal(serves(s, site), "the site's");
});

test("a download cut off after N files resumes and fetches only the files still missing", async () => {
  const site = new Site(CONTENT), st = new MemoryStorage();
  site.cutAfter = 5;
  const r1 = await (await opened(site, st)).update();
  assert.equal(r1.status, "offline");
  assert.equal(site.fileFetches.length, 5);
  assert.equal(st.files.size, 5, "the five that came are stored, and no state");
  const s2 = await opened(site, st);
  assert.equal(serves(s2, site), "the app's own", "half of the readings is none of them");
  // one of the stored files was cut short on disk: it is fetched again, not trusted
  const [damaged] = [...st.files.keys()];
  st.files.set(damaged, st.files.get(damaged)!.slice(0, 2));
  const stored = [...st.files.keys()].filter((n) => n !== damaged);
  site.cutAfter = null; site.fileFetches = [];
  const seen: Progress[] = [];
  const r2 = await s2.update((p) => seen.push(p));
  assert.equal(r2.status, "ok");
  assert.equal(site.fileFetches.length, ALL - stored.length, "only what was missing or damaged");
  for (const n of stored) assert.ok(!site.fileFetches.includes(n), `${n} was not fetched again`);
  assert.deepEqual(seen[0].files, stored.length, "progress starts from what is already in");
  assert.equal(seen.at(-1)!.files, ALL);
  assert.equal(seen.at(-1)!.bytes, seen.at(-1)!.totalBytes);
  assert.equal(serves(s2, site), "the site's");
  assert.deepEqual(await s2.json(site.name("text/00")), { t: 0 });
});

test("with no network, what is stored keeps serving", async () => {
  const site = new Site(CONTENT), st = new MemoryStorage();
  assert.equal((await (await opened(site, st)).update()).status, "ok");
  site.offline = true;
  const s = await opened(site, st);                            // the app starts again, offline
  assert.equal(serves(s, site), "the site's");
  assert.deepEqual(await s.json(nameIn(s.index, "text/01")), { t: 1 });
  assert.equal((await s.update()).status, "offline");
  assert.equal(serves(s, site), "the site's", "an update that could not run changed nothing");
  assert.deepEqual(await s.json(nameIn(s.index, "options/indopak13/a")), { o: "a13" });
});

test("with no network and nothing stored, the failure is a value for the UI, not an exception, and every file reads from the app's own", async () => {
  const site = new Site(CONTENT), st = new MemoryStorage(), seed = seedOf(OLD), s = await opened(site, st, seed);
  site.offline = true;
  const r = await s.update();
  assert.equal(r.status, "offline");
  assert.match(r.message, /no connection/);
  for (const e of indexFiles(s.index)) assert.deepEqual(await s.json(e.file), JSON.parse(dec.decode((await seed.read(e.file))!)), e.file);
  assert.equal(st.files.size, 0, "nothing was copied into the store");
  await assert.rejects(s.json("text/99.json"), /not stored/);
});

test("an index that answers 404 means the schema is retired: the stored files are kept", async () => {
  const site = new Site(CONTENT), st = new MemoryStorage();
  assert.equal((await (await opened(site, st)).update()).status, "ok");
  const s = await opened(site, st), before = [...st.files.keys()].sort();
  site.indexStatus = 404;
  const r = await s.update();
  assert.equal(r.status, "retired");
  assert.match(r.message, /needs updating/);
  assert.deepEqual([...st.files.keys()].sort(), before, "nothing deleted");
  assert.equal(serves(s, site), "the site's");
});

test("the index is revalidated by the browser's cache, not by a hand-set If-None-Match", async () => {
  const site = new Site(CONTENT);
  await (await opened(site)).update();
  assert.ok(site.indexFetches.length > 0);
  for (const init of site.indexFetches) {
    assert.equal(init.cache, "no-cache");
    assert.equal(new Headers(init.headers).has("If-None-Match"), false);
  }
});

test("a changed index: only the changed file is fetched, and the old one goes at the next open, once the new set is complete", async () => {
  const site = new Site(CONTENT), st = new MemoryStorage(), s = await opened(site, st);
  await s.update();
  const oldFile = site.name("stop/01"), oldIndex = site.idx;
  assert.equal((await s.update()).status, "current", "same index: nothing to do");
  site.redeploy({ ...CONTENT, "stop/01": '{"s":"changed"}' });
  const newFile = site.name("stop/01");
  assert.notEqual(newFile, oldFile);

  // the connection drops before the new file is in: the old set still stands
  site.cutAfter = 0;
  assert.equal((await s.update()).status, "offline");
  assert.ok(st.files.has(oldFile) && !st.files.has(newFile));
  assert.deepEqual(await s.json(oldFile), { s: 1 });
  assert.deepEqual(s.index, oldIndex, "the stored index is still the old one");

  site.cutAfter = null; site.fileFetches = [];
  assert.equal((await s.update()).status, "ok");
  assert.deepEqual(site.fileFetches, [newFile], "one file fetched: the others kept their names");
  assert.deepEqual(await s.json(newFile), { s: "changed" });
  assert.deepEqual(await s.json(oldFile), { s: 1 }, "still there for the running page");
  // the next launch: gone, and the others are not
  const again = await opened(site, st);
  assert.ok(!st.files.has(oldFile) && st.files.has(newFile));
  assert.equal(serves(again, site), "the site's");
  for (const e of indexFiles(again.index)) await again.json(e.file);
});

test("a file dropped by one sync and wanted again by the next is still there at the next open", async () => {
  const site = new Site(CONTENT), st = new MemoryStorage(), s = await opened(site, st);
  await s.update();
  const file = site.name("text/00");
  site.redeploy({ ...CONTENT, "text/00": '{"t":"wrong"}' });
  await s.update();
  site.redeploy(CONTENT);
  assert.equal((await s.update()).status, "ok");
  assert.equal(site.fileFetches.length, 0, "it had not gone");
  const again = await opened(site, st);
  assert.deepEqual(await again.json(file), { t: 0 });
});

test("the deploy changing under the download (a file is 404) starts again from the index", async () => {
  const site = new Site(CONTENT), st = new MemoryStorage(), real = site.fetch;
  site.files.delete(site.name("text/01"));                     // the index names a file the site no longer has
  let indexCalls = 0;
  site.fetch = async (u, i) => {
    if (String(u).endsWith("index.json") && ++indexCalls === 2) site.redeploy({ ...CONTENT, "text/01": '{"t":"fresh"}' });
    return real(u, i);
  };
  const s = await opened(site, st), r = await s.update();
  assert.equal(r.status, "ok");
  assert.equal(indexCalls, 2);
  assert.deepEqual(await s.json(site.name("text/01")), { t: "fresh" });
});

test("seed: the same live index is current and downloads nothing", async () => {
  const site = new Site(CONTENT), s = await opened(site, new MemoryStorage(), seedOf(CONTENT));
  assert.equal((await s.update()).status, "current");
  assert.equal(site.fileFetches.length, 0);
  // (nor where another build made the same files)
  site.idx = { ...site.idx, build: { commit: "abc1234567", date: "2026-12-18" } };
  assert.equal((await s.update()).status, "current");
});

test("seed: after a sync that changed one file, that file is read from the store and the others from the seed", async () => {
  const reads: string[] = [], seed = seedOf(CONTENT, reads), site = new Site({ ...CONTENT, "options/madinah15/b": '{"o":"changed"}' });
  const st = new MemoryStorage(), s = await opened(site, st, seed), newFile = site.name("options/madinah15/b");
  const r = await s.update();
  assert.equal(r.status, "ok");
  assert.match(r.message, /updated: 1 files/);
  assert.deepEqual(site.fileFetches, [newFile], "only the changed file came; no seed file was downloaded");
  assert.deepEqual([...st.files.keys()].sort(), [newFile, "state.json"].sort(), "the store holds that one file and its state");
  reads.length = 0;
  assert.deepEqual(await s.json(newFile), { o: "changed" });
  assert.deepEqual(await s.json(site.name("text/00")), { t: 0 });
  assert.deepEqual(reads, [site.name("text/00")], "the unchanged file was read from the seed, the new one not");
  // the app starts again: the stored state still reads, offline
  site.offline = true;
  const again = await opened(site, st, seed);
  assert.equal(nameIn(again.index, "options/madinah15/b"), newFile);
  assert.deepEqual(await again.json(newFile), { o: "changed" });
});

test("seed: an app update that ships another seed starts again from it", async () => {
  const site = new Site({ ...CONTENT, "text/00": '{"t":"x"}' }), st = new MemoryStorage();
  assert.equal((await (await opened(site, st, seedOf(CONTENT))).update()).status, "ok");
  assert.ok(st.files.size > 1);
  // the new app's seed is the newer deploy; the stored state was made over the old seed and is dropped
  const s2 = await opened(site, st, seedOf({ ...CONTENT, "text/00": '{"t":"x"}' }));
  assert.equal(st.files.size, 0);
  assert.equal(serves(s2, site), "the site's");
});

test("seed: a seed index that differs only in its build stamp is the same seed (an app rebuild keeps the downloads)", async () => {
  const site = new Site({ ...CONTENT, "text/00": '{"t":"x"}' }), st = new MemoryStorage(), seed = seedOf(CONTENT);
  assert.equal((await (await opened(site, st, seed)).update()).status, "ok");
  const n = st.files.size;
  assert.ok(n > 1);
  await opened(site, st, { ...seed, index: { ...seed.index, build: { commit: "abc1234567", date: "2026-12-18" } } });
  assert.equal(st.files.size, n, "nothing dropped");
  // broken input: another seed (a changed file) does drop it
  await opened(site, st, seedOf({ ...CONTENT, "stop/00": '{"s":"y"}' }));
  assert.equal(st.files.size, 0);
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
  const site = new Site(CONTENT), f = site.name("text/01");
  site.fetch = stall(site.fetch, f);
  const st = new MemoryStorage(), s = await opened(site, st), t0 = Date.now(), r = await s.update();
  assert.equal(r.status, "offline", "a value for the page, not a hang");
  assert.match(r.message, /no response in 0\.2 s/, "the response never began: the headers' limit");
  assert.match(r.message, /after 2 tries/);
  assert.ok(r.message.includes(f));
  assert.ok(Date.now() - t0 < 5000);
  assert.equal(serves(s, site), "the app's own");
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
  const site = new Site({ ...CONTENT, "text/01": JSON.stringify({ pad: "x".repeat(400) }) }), f = site.name("text/01");
  // 40 chunks 30 ms apart: 1.2 s in all, six times the 200 ms stall limit, no silence longer than it
  const real = site.fetch;
  site.fetch = slowFile(real, f, 40, 30);
  assert.equal((await (await opened(site)).update()).status, "ok", "slow is not stalled");
  // silent after 10 chunks: the bytes that came are not enough, and the wait ran out
  site.fetch = slowFile(real, f, 40, 30, 10);
  const r = await (await opened(site)).update();
  assert.equal(r.status, "offline");
  assert.match(r.message, /no data for 0\.2 s/, "it says what it measured: silence");
  assert.ok(r.message.includes(f));
});

test("a download that stalls once and then answers is retried and stored", async () => {
  const site = new Site(CONTENT);
  site.fetch = stall(site.fetch, site.name("text/01"), 1);
  assert.equal((await (await opened(site)).update()).status, "ok");
});

test("a lost connection mid-file is retried before the round is given up", async () => {
  const site = new Site(CONTENT), f = site.name("text/00"), real = site.fetch;
  let n = 0;
  site.fetch = async (u, i) => { if (String(u).endsWith(f) && n++ === 0) throw new TypeError("connection reset"); return real(u, i); };
  assert.equal((await (await opened(site)).update()).status, "ok");
  assert.equal(n, 2, "tried again once");
});

test("an index answered with a web page (200 and HTML) is told from a bad index and from a missing one", async () => {
  const site = new Site(CONTENT);
  site.fetch = async () => new Response("<!doctype html><title>Wujūh</title>", { status: 200, headers: { "content-type": "text/html; charset=utf-8" } });
  const r = await (await opened(site)).update();
  assert.equal(r.status, "failed");
  assert.match(r.message, /web page, not the index/);
  // and with the 404.html in place the same request is a 404: retired
  site.fetch = async () => new Response("<!doctype html>", { status: 404, headers: { "content-type": "text/html" } });
  assert.equal((await (await opened(site)).update()).status, "retired");
  // another schema's index, or JSON that is no index, is a bad one
  for (const bad of [{ ...site.idx, schema: DATA_SCHEMA + 1 }, { schema: DATA_SCHEMA, bundles: {} }]) {
    site.fetch = async () => new Response(JSON.stringify(bad));
    const got = await (await opened(site)).update();
    assert.deepEqual([got.status, /not a schema/.test(got.message)], ["failed", true]);
  }
});

test("a file answered with a web page is named so, not as a hash mismatch", async () => {
  const site = new Site(CONTENT), f = site.name("text/00"), real = site.fetch;
  site.fetch = async (u, i) => String(u).endsWith(f) ? new Response("<!doctype html>", { headers: { "content-type": "text/html" } }) : real(u, i);
  const r = await (await opened(site)).update();
  assert.equal(r.status, "failed");
  assert.match(r.message, /web page/);
});

test("storage that will not open is a StorageError that says so, not a bare rejection", async () => {
  const blocked: FileStorage = {
    get: async () => { throw new DOMException("The operation is insecure.", "SecurityError"); },
    put: async () => {}, delete: async () => {}, list: async () => [],
  };
  await assert.rejects(store(new Site(CONTENT), blocked).open(), (e: Error) => e instanceof StorageError && /storage/.test(e.message) && /insecure/.test(e.message));
});

const APP = fileURLToPath(new URL("../dist-app/", import.meta.url));
test("the app build: its one index lists only files the build holds, with the right sha256, for every layout (when built: npm run build:app)", { skip: !existsSync(join(APP, "index.html")) && "dist-app/ not built" }, () => {
  const top = readdirSync(APP), dir = join(APP, dataPath());
  assert.ok(top.includes("hb-madina.otf") && top.includes("index.html"));
  assert.match(readFileSync(join(APP, "index.html"), "utf8"), /<script type="module"[^>]*src="\/assets\//);
  const idx = JSON.parse(readFileSync(join(dir, "index.json"), "utf8")) as DataIndex;
  assert.equal(idx.schema, DATA_SCHEMA);
  assert.deepEqual(Object.keys(idx.layouts).sort(), [...LAYOUTS].sort());
  assert.equal(Object.keys(idx.ruwat).length, 20);
  for (const e of indexFiles(idx)) {
    const b = readFileSync(join(dir, e.file));
    assert.deepEqual([b.length, sha256(b)], [e.bytes, e.sha256], e.file);
  }
  for (const id of LAYOUTS) {
    const out = join(APP, baseOf(id)), site = JSON.parse(readFileSync(join(out, "site.json"), "utf8"));
    assert.ok(readdirSync(out).includes("ayat"), id);
    assert.deepEqual([site.layout, site.layouts.map((l: { id: string }) => l.id)], [id, [...LAYOUTS]]);
    assert.equal(Object.keys(idx.layouts[id].options).length, 20, id);
  }
});

// --- the shell's storage, and what older apps kept ------------------------------------------------------------------

/** The Filesystem plugin over a map of paths, as far as `CapacitorStorage` uses it. */
class FakeFilesystem implements CapFilesystem {
  readonly at = new Map<string, string>();
  async writeFile(o: { path: string; data: string }) { this.at.set(o.path, o.data); }
  async readFile(o: { path: string }) { const data = this.at.get(o.path); if (data === undefined) throw new Error("File does not exist."); return { data }; }
  async deleteFile(o: { path: string }) { if (!this.at.delete(o.path)) throw new Error("File does not exist."); }
  async rmdir(o: { path: string; recursive?: boolean }) {
    const under = [...this.at.keys()].filter((p) => p.startsWith(`${o.path}/`));
    if (!under.length || !o.recursive) throw new Error("Folder does not exist.");
    for (const p of under) this.at.delete(p);
  }
  async readdir(o: { path: string }) {
    const dir = o.path.endsWith("/") ? o.path : `${o.path}/`, seen = new Map<string, string>();
    for (const p of this.at.keys()) if (p.startsWith(dir)) { const [name, ...rest] = p.slice(dir.length).split("/"); seen.set(name, rest.length ? "directory" : "file"); }
    if (!seen.size) throw new Error("Folder does not exist.");
    return { files: [...seen].map(([name, type]) => ({ name, type })) };
  }
}

test("the shell's storage: a sync into its folder, read back at the next launch", async () => {
  const fs = new FakeFilesystem(), site = new Site(CONTENT);
  assert.equal((await (await opened(site, new CapacitorStorage(fs))).update()).status, "ok");
  assert.ok([...fs.at.keys()].every((p) => p.startsWith(`readings/v${DATA_SCHEMA}/`)));
  site.offline = true;
  const again = await opened(site, new CapacitorStorage(fs));
  assert.equal(serves(again, site), "the site's");
  assert.deepEqual(await again.json(site.name("pages/indopak13/001")), { p: 13 });
  // broken input: another schema's folder has none of it
  assert.equal(serves(await opened(site, new CapacitorStorage(fs, DATA_SCHEMA + 1)), site), "the app's own");
});

test("what the apps before this schema kept is removed, and nothing of this one's", async () => {
  const fs = new FakeFilesystem(), site = new Site(CONTENT);
  await (await opened(site, new CapacitorStorage(fs))).update();
  const ours = [...fs.at.keys()];
  for (const p of ["packs/v5/state.json", "packs/indopak13/v5/madinah15/hafs/p1.json", "stop/v1/a.json", "stop/indopak16/v1/a.json", "madd/v1/a.json", "shawahid/v1/a.json"]) fs.at.set(p, "");
  await dropOld(fs);
  assert.deepEqual([...fs.at.keys()], ours);
  await dropOld(fs);   // (with none there it does not reject)
  // a browser's: the databases by the names they had
  const gone: string[] = [];
  await dropOld(null, { deleteDatabase: (name: string) => { gone.push(name); return null as never; } });
  for (const n of ["al-mushaf-packs", "al-mushaf-packs-indopak13", "al-mushaf-stop-indopak16", "al-mushaf-madd", "al-mushaf-shawahid"]) assert.ok(gone.includes(n), n);
  assert.ok(!gone.some((n) => n.includes("readings")));
  await dropOld(null, { deleteDatabase: () => { throw new Error("blocked"); } });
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
  const site = new Site(CONTENT), first = new MemoryStorage(), was = site.idx;
  await (await opened(site, first)).update();
  site.redeploy({ ...CONTENT, "text/00": '{"t":"new"}' });
  /** An update and the next launch's tidying, closed at the write `at`; then what a new launch finds. */
  const run = async (from: Map<string, Uint8Array>, at: number, work: (s: ReadingsStore) => Promise<unknown>, spoil = false) => {
    let shut!: () => void;
    const closing = new Promise<"closed">((ok) => { shut = () => ok("closed"); });
    const st = new ClosedStorage(from, at, shut), end = await Promise.race([work(store(site, st)).then(() => "done"), closing]);
    const cut = end === "closed" ? st.writes.at(-1)! : null, next = new MemoryStorage();
    for (const [k, v] of st.files) if (!(spoil && k === "state.next.json")) next.files.set(k, v);
    const s = await opened(site, next);
    // whichever index is found, every file of it reads
    if (!s.stateProblem) for (const e of indexFiles(s.index)) await s.json(e.file);
    return { cut, problem: s.stateProblem, whole: [was, site.idx].some((i) => JSON.stringify(i) === JSON.stringify(s.index)), files: st.files };
  };
  const update = async (s: ReadingsStore) => { await s.open(); return s.update(); };
  const updated = (await run(first.files, Infinity, update)).files;
  for (const [from, work] of [[first.files, update], [updated, (s: ReadingsStore) => s.open()]] as const) {
    const cuts: string[] = [];
    for (let at = 0; ; at++) {
      const r = await run(from, at, work);
      assert.deepEqual([r.problem, r.whole], [null, true], `closed while writing ${r.cut}`);
      if (!r.cut) break;
      cuts.push(r.cut);
    }
    assert.deepEqual(cuts.slice(-2), ["state.next.json", "state.json"], "both writes of the state were tried");
    // broken input: without the copy beside it, a state cut short cannot be read
    assert.match((await run(from, cuts.length - 1, work, true)).problem ?? "", /the stored state is unreadable/);
  }
  assert.ok(!updated.has("state.next.json"), "the copy is gone once the state is written");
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
  const site = new Site(CONTENT), real = site.fetch, seed = seedOf(CONTENT);
  // 40 chunks 30 ms apart: 1.2 s in all, six times the 200 ms stall limit, and no gap longer than it
  site.fetch = slowIndex(real, 40, 30);
  assert.equal((await (await opened(site, new MemoryStorage(), seed)).update()).status, "current", "slow is not stalled");
  // silent after 10 chunks: half an index is not unreadable, it is unfinished, and the app shows "Offline or too slow"
  site.fetch = slowIndex(real, 40, 30, 10);
  const t0 = Date.now(), r = await (await opened(site)).update();
  assert.equal(r.status, "offline");
  assert.match(r.message, /no data for 0\.2 s/);
  assert.ok(Date.now() - t0 < 2000);
  // an index that does arrive whole but is not one is still a failure
  site.fetch = async () => new Response("{not json", { headers: { "content-type": "application/json" } });
  assert.equal((await (await opened(site)).update()).status, "failed");
});

test("an index request that never begins is offline within the headers limit", async () => {
  const site = new Site(CONTENT);
  site.fetch = stall(site.fetch, "index.json");
  const r = await (await opened(site)).update();
  assert.equal(r.status, "offline");
  assert.match(r.message, /no response in 0\.2 s/);
});

test("the status line: what each outcome says, and which of them are shown over the page", async () => {
  assert.ok(syncLine({ status: "offline", message: "x" }).startsWith("Offline or too slow: using the readings already in the app."), "the words the mobile checks look for");
  const over = (["ok", "current", "offline", "retired", "failed"] as const).filter((status) => syncAsks({ status, message: "x" }));
  assert.deepEqual(over, ["ok", "retired", "failed"], "up to date and offline are the Settings tab's line alone");
  // a device that fails in the middle ends in a line, and so does a sync that throws (app.ts), never in "Checking…" for good
  const site = new Site(CONTENT), st = new MemoryStorage();
  st.list = async () => { throw new Error("disk gone"); };
  assert.match(syncLine(await (await opened(site, st)).update()), /^Update failed: .*disk gone/);
  assert.match(syncLine({ error: new Error("disk gone") }), /^Update failed: .*disk gone/);
  assert.equal(syncAsks({ error: new Error("disk gone") }), true);
});
