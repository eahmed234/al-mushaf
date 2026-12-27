/** The stops and signs an installed app takes from the site (src/side_store.ts): a fake site with packs, stops and signs, and a
 *  device whose storage outlives the app. Each test plants what must not get through (a bundle of another page, a bad file, a lost
 *  connection, an older copy) and looks at what a page is given. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { PACK_SCHEMA, type PackIndex } from "../src/pack.ts";
import { MemoryStorage, PackStore, sha256Hex, syncAsks, syncLine, weightiest } from "../src/store.ts";
import { bringInHand, SideStore, updateLayout, VersesStore, type SideBundle, type SideIndex, type SideKind } from "../src/side_store.ts";

const enc = new TextEncoder(), ORIGIN = "https://site.test";
const KINDS: readonly SideKind[] = ["stop", "madd"];

/** One build of the data: of each bundle its pages' views, by a word for each page, and what the stops and signs say of them. */
type Build = Record<string, { views: [string, string]; stop: string; madd: string }>;
const ONE: Build = {
  "hafs/p001-008": { views: ["a", "b"], stop: "three lengths", madd: "m" }, "hafs/p009-016": { views: ["c", "d"], stop: "s", madd: "m" },
  "warsh/p001-008": { views: ["e", "f"], stop: "s", madd: "m" }, "warsh/p009-016": { views: ["g", "h"], stop: "s", madd: "m" },
};
const but = (b: Build, key: string, x: Partial<Build[string]>): Build => ({ ...b, [key]: { ...b[key], ...x } });
const pagesOf = (key: string): [number, number] => (key.endsWith("p001-008") ? [1, 2] : [9, 10]);

interface Published { files: Map<string, Uint8Array>; pack: PackIndex; stop: SideIndex; madd: SideIndex }
/** A build as the site or the app has it: every file by its path, named by its content. */
async function publish(b: Build): Promise<Published> {
  const files = new Map<string, Uint8Array>();
  const put = async (folder: string, name: string, x: unknown) => {
    const bytes = enc.encode(JSON.stringify(x)), sha256 = await sha256Hex(bytes), file = `${name}.${sha256.slice(0, 16)}.json`;
    files.set(`${folder}/${file}`, bytes);
    return { file, sha256, bytes: bytes.length };
  };
  const pack: PackIndex = { schema: PACK_SCHEMA, layout: "madinah15", bundles: {}, options: {} };
  const sides = { stop: { schema: 1, bundles: {} } as SideIndex, madd: { schema: 1, bundles: {} } as SideIndex };
  for (const [key, x] of Object.entries(b)) {
    const pages = pagesOf(key);
    pack.bundles[key] = { ...await put(`pack/v${PACK_SCHEMA}`, `madinah15/${key}`, { key, views: x.views }), pages };
    pack.options[key.split("/")[0]] ??= await put(`pack/v${PACK_SCHEMA}`, `options/${key.split("/")[0]}`, { of: key.split("/")[0] });
    for (const k of KINDS)
      sides[k].bundles[key] = { ...await put(`${k}/v1`, `madinah15/${key}`, { key, says: x[k], pages: { [pages[0]]: { base: x.views[0] }, [pages[1]]: { base: x.views[1] } } }), pages };
  }
  files.set(`pack/v${PACK_SCHEMA}/index.json`, enc.encode(JSON.stringify(pack)));
  for (const k of KINDS) files.set(`${k}/v1/index.json`, enc.encode(JSON.stringify(sides[k])));
  return { files, pack, ...sides };
}

/** The site, as it answers now. */
class Site {
  up = true;
  /** Paths (a part of them) that never answer, that lose the connection, or that come with a byte changed. */
  hang = ""; cut = ""; bad = "";
  asked: string[] = [];
  now: Published;
  constructor(now: Published) { this.now = now; }
  fetch: typeof fetch = async (input, init) => {
    const path = String(input).slice(ORIGIN.length + 1);
    if (!this.up) throw new TypeError("Failed to fetch");
    this.asked.push(path);
    if (this.hang && path.includes(this.hang)) return new Promise((_, no) => init?.signal?.addEventListener("abort", () => no(init.signal!.reason)));
    if (this.cut && path.includes(this.cut)) throw new TypeError("connection reset");
    const b = this.now.files.get(path)?.slice();
    if (!b) return new Response("", { status: 404 });
    if (this.bad && path.includes(this.bad)) b[b.length >> 1] ^= 1;
    return new Response(b);
  };
  /** The bundles asked for, not the indexes. */
  files() { return this.asked.filter((p) => !p.endsWith("index.json")); }
}

/** A device: what is kept on it, and the app installed (its own copy), opened anew by each `open`. */
class Phone {
  kept = { pack: new MemoryStorage(), stop: new MemoryStorage(), madd: new MemoryStorage() };
  app: Published;
  site: Site;
  constructor(app: Published, site: Site) { this.app = app; this.site = site; }
  async open(o: { waitMs?: number } = {}) {
    const { app, site } = this, seed = (folder: string) => async (f: string) => app.files.get(`${folder}/${f}`) ?? null;
    const net = { origin: ORIGIN, fetch: site.fetch, retryMs: 0 };
    const store = new PackStore(this.kept.pack, { ...net, fileTries: 2, rounds: 2, fileHeadersMs: 300, seed: { index: app.pack, read: seed(`pack/v${PACK_SCHEMA}`) } });
    await store.open();
    const [stop, madd] = KINDS.map((kind) => new SideStore(this.kept[kind], { ...net, kind, schema: 1, headersMs: 300, waitMs: 100, ...o, seed: { index: app[kind], read: seed(`${kind}/v1`) } }));
    await stop.open(); await madd.open();
    const index = store.index!;   // (the page reads the packs it started with)
    /** What the stops (or the signs) say on a page as the packs of this launch have it. */
    const says = async (rawi: string, page: number, side = stop) => {
      const [key, e] = Object.entries(index.bundles).find(([k, x]) => k.startsWith(rawi) && page >= x.pages[0] && page <= x.pages[1])!;
      const views = (await store.json<{ views: string[] }>(e.file)).views, base = views[page - pagesOf(key)[0]];
      const got = await side.page<SideBundle & { says: string }>(rawi, page, base);
      if (got.kind !== "ok") return got.kind;
      assert.equal(got.page.base, base, "what is given is of the page shown");
      return got.bundle.says;
    };
    const sync = async () => { const r = await updateLayout(store, [stop, madd], true); return { status: r.status, came: await bringInHand([stop, madd]) }; };
    return { store, stop, madd, says, sync };
  }
}
/** The files on the device, by their bundle. */
const names = (s: MemoryStorage) => [...s.files.keys()].filter((n) => !n.startsWith("state")).map((n) => n.replace(/^madinah15\/|\.[0-9a-f]{16}\.json$/g, "")).sort();
const settle = () => new Promise((ok) => setTimeout(ok, 20));

const FIXED = but(ONE, "hafs/p001-008", { stop: "no lengths" });

test("a stop bundle that changed alone reaches the app with no page of the packs changed, and stays offline", async () => {
  const app = await publish(ONE), site = new Site(await publish(FIXED)), phone = new Phone(app, site);
  let a = await phone.open();
  assert.equal(await a.says("hafs", 1), "three lengths", "at once, from the app's own copy");
  const r = await a.sync();
  assert.deepEqual(r, { status: "current", came: 1 });
  assert.equal(await a.says("hafs", 2), "no lengths", "the next page opened has it");
  assert.equal(await a.says("hafs", 1), "three lengths", "a page already given stays with its bundle until the app is closed");
  assert.deepEqual(site.files(), [`stop/v1/${site.now.stop.bundles["hafs/p001-008"].file}`], "one file fetched");
  site.up = false;
  a = await phone.open();
  assert.equal(await a.says("hafs", 1), "no lengths", "offline after it");
  assert.equal(await a.says("warsh", 1), "s");
  // broken input: a device that kept nothing has the old one
  phone.kept.stop = new MemoryStorage();
  assert.equal(await (await phone.open()).says("hafs", 1), "three lengths");
});

test("the correction fetched by the open page before the sync came to it is still told", async () => {
  const site = new Site(await publish(FIXED)), a = await new Phone(await publish(ONE), site).open();
  await a.stop.refresh();
  assert.equal(await a.says("hafs", 1), "three lengths");   // (asks for the new bundle behind it)
  await settle();
  assert.equal(site.files().length, 1);
  assert.deepEqual(await a.sync(), { status: "current", came: 1 });
  assert.equal(site.files().length, 1, "and is not fetched twice");
  assert.deepEqual(await (await new Phone(site.now, site).open()).sync(), { status: "current", came: 0 }, "nothing came: nothing is told");
});

test("an engine change moves every bundle: those of the rāwī read are fetched, another's when a page of it is opened", async () => {
  const all = Object.fromEntries(Object.entries(ONE).map(([k, x]) => [k, { ...x, stop: "new" }]));
  const site = new Site(await publish(all)), phone = new Phone(await publish(ONE), site), a = await phone.open();
  await a.says("hafs", 1);
  assert.equal((await a.sync()).came, 2);
  assert.deepEqual(names(phone.kept.stop), ["hafs/p001-008", "hafs/p009-016"]);
  assert.equal(await a.says("warsh", 1), "s", "at once");
  await settle();
  assert.deepEqual(names(phone.kept.stop), ["hafs/p001-008", "hafs/p009-016", "warsh/p001-008"]);
  assert.equal(await a.says("warsh", 2), "new");
});

test("a page the packs' sync changes comes with its stops and signs, of any rāwī, and is whole offline", async () => {
  const site = new Site(await publish(but(ONE, "warsh/p009-016", { views: ["g", "H"], stop: "new", madd: "new" }))), phone = new Phone(await publish(ONE), site);
  let a = await phone.open();
  await a.says("hafs", 1);
  assert.equal((await a.sync()).status, "ok");
  assert.equal(await a.says("warsh", 10), "s", "until it is reopened the old page is shown, with the old stops");
  site.up = false;
  a = await phone.open();
  assert.deepEqual([await a.says("warsh", 10), await a.says("warsh", 10, a.madd), await a.says("hafs", 1)], ["new", "new", "three lengths"]);
  // broken input: without its stops here, the page is given none, not the old ones
  phone.kept.stop = new MemoryStorage();
  await assert.rejects((await phone.open()).says("warsh", 10), /no connection/);
});

test("the connection lost before a changed page's stops are in: the packs are not switched, and the next sync goes on", async () => {
  const site = new Site(await publish(but(ONE, "warsh/p009-016", { views: ["g", "H"], stop: "new" }))), phone = new Phone(await publish(ONE), site);
  site.cut = "stop/v1/madinah15";
  let a = await phone.open();
  assert.equal((await a.sync()).status, "offline");
  a = await phone.open();
  assert.equal(await a.says("warsh", 10), "s", "the old page still, with its stops");
  site.cut = ""; site.asked = [];
  assert.equal((await a.sync()).status, "ok");
  assert.ok(!site.files().some((f) => f.startsWith("pack/")), "the pack came the first time");
  assert.equal(await (await phone.open()).says("warsh", 10), "new");
});

test("the packs switched by an app that did not fetch the stops (one built before this): they are fetched at the next launch", async () => {
  const site = new Site(await publish(but(ONE, "warsh/p009-016", { views: ["g", "H"], stop: "new" }))), phone = new Phone(await publish(ONE), site);
  await (await phone.open()).store.update();
  const a = await phone.open();
  assert.equal((await a.sync()).status, "current");
  site.up = false;
  assert.equal(await (await phone.open()).says("warsh", 10), "new");
});

test("a bad file is never kept nor read, and one cut short on the device is no file", async () => {
  const site = new Site(await publish(FIXED)), phone = new Phone(await publish(ONE), site);
  site.bad = "stop/v1/madinah15";
  let a = await phone.open();
  assert.equal(await a.says("hafs", 1), "three lengths");
  assert.deepEqual(await a.sync(), { status: "current", came: 0 });
  assert.equal(await a.says("hafs", 2), "three lengths");
  assert.deepEqual(names(phone.kept.stop), []);
  site.bad = "";
  a = await phone.open();
  await a.says("hafs", 1);
  assert.equal((await a.sync()).came, 1);
  const [name] = [...phone.kept.stop.files.keys()].filter((n) => n.includes("hafs"));
  phone.kept.stop.files.set(name, phone.kept.stop.files.get(name)!.slice(0, 30));
  site.up = false;
  assert.equal(await (await phone.open()).says("hafs", 1), "three lengths", "the app's own copy");
  phone.kept.stop.files.set(name, enc.encode(JSON.stringify({ says: "not the file of this name", pages: { 1: { base: "a" } } })));
  assert.equal(await (await phone.open()).says("hafs", 1), "three lengths");
});

test("a site ahead of the packs here, or behind them: a page is given only what was made for it", async () => {
  const two = but(ONE, "hafs/p001-008", { views: ["A", "b"], stop: "new" });
  // ahead: the stops' index is the new deploy's, the packs shown are the app's
  const ahead = new Phone(await publish(ONE), new Site(await publish(two))), a = await ahead.open();
  await a.stop.refresh();
  await a.stop.fetch(["hafs/p001-008"]);
  assert.equal(await a.says("hafs", 1), "three lengths");
  assert.equal(await a.says("hafs", 2), "new", "a page of the bundle that did not change has the new");
  // behind: the app was built with newer data than the site has
  const behind = new Phone(await publish(two), new Site(await publish(ONE))), b = await behind.open();
  await b.stop.refresh();
  await b.stop.fetch(["hafs/p001-008"]);
  assert.equal(await b.says("hafs", 1), "new");
});

test("an app of newer data is not led back to what was fetched over the one before it", async () => {
  const site = new Site(await publish(FIXED)), phone = new Phone(await publish(ONE), site), a = await phone.open();
  await a.says("hafs", 1);
  await a.sync();
  assert.equal(names(phone.kept.stop).length, 1);
  site.up = false;
  phone.app = await publish(but(ONE, "hafs/p001-008", { stop: "newer still" }));
  assert.equal(await (await phone.open()).says("hafs", 1), "newer still");
  assert.deepEqual([...phone.kept.stop.files.keys()], []);
});

test("the files replaced go once the packs here are the site's, and the last one kept serves until its successor is in", async () => {
  const site = new Site(await publish(FIXED)), phone = new Phone(await publish(ONE), site);
  const launch = async (next?: Build) => { if (next) site.now = await publish(next); const a = await phone.open(); const said = await a.says("hafs", 1); await a.sync(); return said; };
  await launch();
  const first = [...phone.kept.stop.files.keys()].find((n) => n.includes("hafs"))!;
  site.cut = "stop/v1/madinah15";
  assert.equal(await launch(but(ONE, "hafs/p001-008", { stop: "third" })), "no lengths");
  assert.ok(phone.kept.stop.files.has(first), "its successor could not be fetched");
  assert.equal(await launch(), "no lengths", "not the app's older copy");
  site.cut = "";
  await launch();
  await launch();
  assert.equal(await launch(), "third");
  assert.deepEqual(names(phone.kept.stop), ["hafs/p001-008"]);
  assert.ok(!phone.kept.stop.files.has(first));
  // the site gone back to what the app has: nothing need be kept
  await launch(ONE);
  assert.deepEqual(names(phone.kept.stop), []);
});

test("a page never waits for a site that does not answer: the copy here at once; where none is of the page, not for long", async () => {
  const site = new Site(await publish(but(FIXED, "warsh/p009-016", { views: ["G", "h"] }))), phone = new Phone(await publish(ONE), site);
  site.hang = "/v1/";
  let a = await phone.open(), t = Date.now();
  void a.stop.refresh();
  assert.equal(await a.says("hafs", 1), "three lengths");
  assert.ok(Date.now() - t < 80, "at once");
  site.hang = "";
  await a.store.update();   // (an app of before this: the page changed without its stops)
  site.hang = "/v1/";
  a = await phone.open({ waitMs: 60 });
  t = Date.now();
  await assert.rejects(a.says("warsh", 9), /in time/);
  assert.ok(Date.now() - t < 250);
  site.hang = "";
  await new Promise((ok) => setTimeout(ok, 320));   // (the request that hung has ended)
  assert.equal(await a.says("warsh", 9), "s", "asked again, it is there");
});

test("the site deployed since its index was taken: the page asks by the new one", async () => {
  const site = new Site(await publish(but(ONE, "warsh/p009-016", { views: ["G", "h"], stop: "two" }))), phone = new Phone(await publish(ONE), site);
  await (await phone.open()).store.update();
  const a = await phone.open();
  await a.stop.refresh();
  site.now = await publish(but(ONE, "warsh/p009-016", { views: ["G", "h"], stop: "three" }));
  assert.equal(await a.says("warsh", 9), "three");
});

test("a site with no stops of this schema leaves the app's own, and the packs still come", async () => {
  const now = await publish(but(ONE, "hafs/p001-008", { views: ["A", "b"] })), site = new Site(now), phone = new Phone(await publish(ONE), site);
  for (const p of [...now.files.keys()]) if (!p.startsWith("pack/")) now.files.delete(p);
  assert.equal((await (await phone.open()).sync()).status, "ok");
  const a = await phone.open();
  assert.equal(await a.says("warsh", 1), "s");
  await assert.rejects(a.says("hafs", 1), /no connection/);
});

test("the verses of the rulings: the site's from the next launch on, offline too; a bad one, another schema's or one kept over an older app is not read", async () => {
  const named = async (x: unknown, v = 1) => { const b = enc.encode(JSON.stringify(x)); return { b, file: `shawahid/v${v}/shawahid.${(await sha256Hex(b)).slice(0, 16)}.json` }; };
  const own = await named("own"), next = await named("next"), other = await named("other", 2), kept = new MemoryStorage();
  let site: Record<string, Uint8Array> | null = null;
  const open = () => new VersesStore(kept, ORIGIN, async (u) => { if (!site) throw new TypeError("offline"); const b = site[String(u).slice(ORIGIN.length + 1)]; return b ? new Response(b.slice()) : new Response("", { status: 404 }); });
  const serve = (x: { b: Uint8Array; file: string }, b = x.b) => { site = { "site.json": enc.encode(JSON.stringify({ shawahid: x.file })), [x.file]: b }; };
  const launch = async (mine = own.file) => { const s = open(), got = await s.read(mine); await s.refresh(mine); return got; };
  assert.equal(await launch(), null, "offline: the app's own");
  serve(next, enc.encode('"nexX"'));
  assert.deepEqual([await launch(), await launch()], [null, null], "bytes that are not the name's");
  serve(other);
  assert.deepEqual([await launch(), await launch()], [null, null]);
  serve(next);
  assert.deepEqual([await launch(), await launch()], [null, "next"]);
  site = null;
  assert.equal(await launch(), "next");
  assert.equal(await launch((await named("a newer app's")).file), null);
  serve(own);
  assert.equal(await launch(), "next");
  assert.deepEqual([await launch(), kept.files.size], [null, 0], "the site's is the app's own: nothing kept");
});

test("what is said of it: a line at the foot of View, never a note over the page, and less than an update of the packs", () => {
  const r = { status: "beside", message: "" } as const;
  assert.match(syncLine(r), /^Stops and signs updated\./);
  assert.equal(syncAsks(r), false);
  const ok = { status: "ok", message: "" } as const;
  assert.deepEqual([weightiest([r, ok]), weightiest([ok, r])], [ok, ok]);
});
