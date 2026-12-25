/** The madd data (src/madd_data.ts, scripts/madd_contract.ts, engine/src/madd_data.rs): the places of a page put on the pack
 *  page they were made against. Each test feeds an input that must not get through: data made against another build of
 *  the page, a missing page, a rāwī with no data, a failed download, a wrong schema or rāwī, a tampered file. Needs
 *  build/pack; the last test needs build/madd_data too (`./mushaf build`). The bundles the first tests
 *  serve are made here from the pack page's own view and a word of it, the rows being only what is carried. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { bundleOf, PACK_SCHEMA, resolve, type Bundle, type Pack } from "../src/pack.ts";
import { baseHash } from "../src/stops.ts";
import { useMaddBase, useMaddOrigin, useMaddSeed, MADD_SCHEMA, MaddData, sideOf, type MaddBundle, type MaddIndex } from "../src/madd_data.ts";
import { maddView } from "../src/madd.ts";
import { maddBaseProblems, maddHeaders, maddTree, maddTreeProblems } from "../scripts/madd_contract.ts";
import { REPO } from "../scripts/node.ts";
import { loadPack, PACK_ROOT } from "./packs.ts";

const have = existsSync(join(PACK_ROOT, "warsh")) && existsSync(join(PACK_ROOT, "hafs"));
const skip = !have && "no packs (build them: ./mushaf build)";
const packBundle = (rawi: string, page: number): Bundle => JSON.parse(readFileSync(join(PACK_ROOT, rawi, `${bundleOf(page)}.json`), "utf8"));

/** The madd bundle for a pack bundle: every page with its true base and the places of one word of it (a row carried, not
 *  placed: the transport is what is tested here). */
async function maddFor(pb: Bundle): Promise<MaddBundle> {
  const pages: MaddBundle["pages"] = {};
  for (const [p, pack] of Object.entries(pb.pages)) {
    const w = pack.view.lines.flatMap((l: any) => l.items ?? []).find((it: any) => it.t === "word" && it.text);
    pages[p] = { base: await baseHash(pack), places: { [w.slot]: { [w.text]: [{ i: 0, cat: "badal", wajh: "tawassut", cp: [0, 1] }] } } };
  }
  return { schema: MADD_SCHEMA, rawi: pb.rawi, layout: "madinah15", bundle: pb.bundle, pack: PACK_SCHEMA, alifs: { qasr: 1, tawassut: 2, tul: 3 }, pages };
}

/** A served site: the index and bundles of `bundles`, content-named as the publish does, by the fetch `MaddData` makes. */
function site(bundles: Record<string, MaddBundle>, hits: string[] = []) {
  const t = maddTree("madinah15", PACK_SCHEMA, Object.fromEntries(Object.entries(bundles).map(([k, b]) => [k, JSON.stringify(b)])));
  const get = async (path: string) => {
    hits.push(path);
    if (path === "madd/v1/index.json") return structuredClone(t.index);
    const f = t.files.get(path.replace("madd/v1/", ""));
    if (f === undefined) throw new Error(`${path}: HTTP 404`);
    return JSON.parse(f);
  };
  return { t, get };
}

const WP = 3;   // Warsh p3: a bundle p001-008

test("a page's side data is its places and the bundle's alifs, checked against the page it was made for", { skip }, async () => {
  const pack = loadPack("warsh", WP), mb = await maddFor(packBundle("warsh", WP));
  const { get } = site({ "warsh/p001-008": mb });
  const got = await new MaddData(get).side(pack);
  assert.equal(got.kind, "ok");
  if (got.kind !== "ok") return;
  assert.deepEqual(got.side, sideOf(mb, mb.pages[String(WP)]));
  assert.deepEqual(got.side.alifs, { qasr: 1, tawassut: 2, tul: 3 });
  assert.deepEqual(Object.keys(got.side.places), Object.keys(mb.pages[String(WP)].places));
});

test("the index and each bundle are fetched once, and a page of the same bundle reads the kept one", { skip }, async () => {
  const mb = await maddFor(packBundle("warsh", WP)), hits: string[] = [];
  const { get } = site({ "warsh/p001-008": mb }, hits);
  const d = new MaddData(get);
  for (const p of [1, 3, 8]) assert.equal((await d.side(loadPack("warsh", p))).kind, "ok");
  assert.equal(hits.length, 2, hits.join(" "));
});

test("data made against another build of the page is stale, not drawn", { skip }, async () => {
  const pack = loadPack("warsh", WP), mb = await maddFor(packBundle("warsh", WP));
  mb.pages[String(WP)].base = "0000000000000000";
  assert.deepEqual(await new MaddData(site({ "warsh/p001-008": mb }).get).side(pack), { kind: "stale" });
  // the other way: the pack page changed under the data (a word of its default view)
  const mb2 = await maddFor(packBundle("warsh", WP));
  const moved: Pack = structuredClone(pack);
  (moved.view.lines.flatMap((l: any) => l.items ?? []).find((it: any) => it.t === "word" && it.text) as any).text += "x";
  assert.deepEqual(await new MaddData(site({ "warsh/p001-008": mb2 }).get).side(moved), { kind: "stale" });
  // and a page of the same bundle that is right is still drawn
  assert.equal((await new MaddData(site({ "warsh/p001-008": mb2 }).get).side(loadPack("warsh", 4))).kind, "ok");
});

test("a page the bundle does not hold, and a rāwī with no data, are unbuilt, each with its reason", { skip }, async () => {
  const mb = await maddFor(packBundle("warsh", WP));
  delete mb.pages["5"];
  const d = new MaddData(site({ "warsh/p001-008": mb }).get);
  assert.deepEqual(await d.side(loadPack("warsh", 5)), { kind: "unbuilt", why: "page" });
  assert.deepEqual(await d.side(loadPack("warsh", 12)), { kind: "unbuilt", why: "page" });   // (p009-016 is not listed)
  assert.deepEqual(await d.side(loadPack("hafs", WP)), { kind: "unbuilt", why: "rawi" });
});

test("a failed download is reported, forgotten, and tried again", { skip }, async () => {
  const pack = loadPack("warsh", WP), mb = await maddFor(packBundle("warsh", WP));
  const s = site({ "warsh/p001-008": mb });
  let down = true;
  const d = new MaddData(async (path) => { if (down) throw new Error(`${path}: HTTP 503`); return s.get(path); });
  const a = await d.side(pack);
  assert.equal(a.kind, "failed");
  assert.match(a.kind === "failed" ? a.error : "", /HTTP 503/);
  down = false;
  assert.equal((await d.side(pack)).kind, "ok");
  // the index alone up and a bundle down: failed, and the bundle fetched again
  let bundleDown = true;
  const d2 = new MaddData(async (path) => { if (bundleDown && path.includes("/madinah15/")) throw new Error("HTTP 500"); return s.get(path); });
  assert.equal((await d2.side(pack)).kind, "failed");
  bundleDown = false;
  assert.equal((await d2.side(pack)).kind, "ok");
});

test("the app reads its own copy first, offline too, and the site's where its copy is not the page's or is missing", { skip }, async () => {
  const pack = loadPack("warsh", WP), mine = await maddFor(packBundle("warsh", WP)), theirs = structuredClone(mine), old = structuredClone(mine);
  theirs.alifs = { ...theirs.alifs, tul: 9 };   // (to tell the two copies apart)
  old.pages[String(WP)].base = "0000000000000000";   // the app's copy after a sync took a newer pack page
  const down = async (path: string) => { throw new Error(`${path}: HTTP 503`); }, live = site({ "warsh/p001-008": theirs }).get;
  const tul = async (d: MaddData) => { const r = await d.side(pack); return r.kind === "ok" ? r.side.alifs.tul : r.kind; };
  useMaddSeed();
  try {
    const hits: string[] = [];
    assert.equal(await tul(new MaddData(async (p) => { hits.push(p); return live(p); }, site({ "warsh/p001-008": mine }).get)), 3);
    assert.deepEqual(hits, [], "the site is not asked for what the app has");
    assert.equal(await tul(new MaddData(down, site({ "warsh/p001-008": mine }).get)), 3, "offline");
    assert.ok((await new MaddData(down, site({ "warsh/p001-008": mine }).get).index()).bundles["warsh/p001-008"]);
    assert.equal(await tul(new MaddData(live, site({ "warsh/p001-008": old }).get)), 9, "its copy stale: the site's");
    assert.equal(await tul(new MaddData(live, down)), 9, "no copy: the site's");
    assert.ok((await new MaddData(live, down).index()).bundles["warsh/p001-008"]);
    // broken input: a stale copy is never drawn
    assert.equal(await tul(new MaddData(down, site({ "warsh/p001-008": old }).get)), "failed");
    // each layout's copy is under its own folder: another never reads the default one's
    const real = globalThis.fetch, asked: string[] = [];
    globalThis.fetch = (async (u: string) => { asked.push(u); return new Response("", { status: 404 }); }) as typeof fetch;
    try {
      for (const b of ["", "/indopak13"]) { useMaddBase(b); await tul(new MaddData(down)); }
    } finally { globalThis.fetch = real; }
    assert.deepEqual(asked, ["/madd/v1/index.json", "/indopak13/madd/v1/index.json"]);
  } finally { useMaddBase(""); useMaddSeed(false); }
  assert.equal(await tul(new MaddData(live, site({ "warsh/p001-008": mine }).get)), 9, "the site itself has no copy apart");
});

test("an index of another schema, a file of another rāwī or schema, is failed, not read", { skip }, async () => {
  const pack = loadPack("warsh", WP), mb = await maddFor(packBundle("warsh", WP));
  const s = site({ "warsh/p001-008": mb });
  const oldIndex = new MaddData(async (p) => (p.endsWith("index.json") ? { ...(await s.get(p) as MaddIndex), schema: 2 } : s.get(p)));
  const r = await oldIndex.side(pack);
  assert.equal(r.kind, "failed");
  assert.match(r.kind === "failed" ? r.error : "", /schema 2/);
  const notIndex = new MaddData(async () => ({ pages: {} }));
  assert.equal((await notIndex.side(pack)).kind, "failed");
  const other = new MaddData(async (p) => { const x: any = await s.get(p); return p.endsWith("index.json") ? x : { ...x, rawi: "hafs" }; });
  assert.equal((await other.side(pack)).kind, "failed");
  const newer = new MaddData(async (p) => { const x: any = await s.get(p); return p.endsWith("index.json") ? x : { ...x, schema: 2 }; });
  assert.equal((await newer.side(pack)).kind, "failed");
});

test("publish: a base that is not the pack page's, and a page missing either way, are named", { skip }, async () => {
  const pb = packBundle("warsh", WP), mb = await maddFor(pb);
  assert.deepEqual(maddBaseProblems(mb, pb, "madd warsh"), []);
  const wrong = structuredClone(mb);
  wrong.pages["4"].base = "ffffffffffffffff";
  const p1 = maddBaseProblems(wrong, pb, "madd warsh");
  assert.equal(p1.length, 1);
  assert.match(p1[0], /page 4: made against view ffffffffffffffff/);
  const missing = structuredClone(mb);
  delete missing.pages["6"];
  assert.deepEqual(maddBaseProblems(missing, pb, "madd warsh"), ["madd warsh page 6: in the pack bundle, not in the madd data"]);
  const extra = structuredClone(mb);
  extra.pages["99"] = extra.pages["4"];
  assert.deepEqual(maddBaseProblems(extra, pb, "madd warsh"), ["madd warsh page 99: not in the pack bundle"]);
  assert.deepEqual(maddBaseProblems(mb, null, "madd warsh"), ["madd warsh: no pack bundle for it"]);
});

test("publish: the tree is named by content; a schema or pack schema that is not this build's is refused", { skip }, async () => {
  const mb = await maddFor(packBundle("warsh", WP));
  const t = maddTree("madinah15", PACK_SCHEMA, { "warsh/p001-008": JSON.stringify(mb) });
  const e = t.index.bundles["warsh/p001-008"];
  assert.deepEqual(e.pages, [1, 8]);
  assert.match(e.file, /^madinah15\/warsh\/p001-008\.[0-9a-f]{16}\.json$/);
  assert.ok(e.file.includes(e.sha256.slice(0, 16)));
  assert.throws(() => maddTree("madinah15", PACK_SCHEMA, { "warsh/p001-008": JSON.stringify({ ...mb, schema: 2 }) }), /schema 2, publishing 1/);
  assert.throws(() => maddTree("madinah15", PACK_SCHEMA, { "warsh/p001-008": JSON.stringify({ ...mb, pack: 4 }) }), /pack schema 4/);
  assert.match(maddHeaders("madinah15"), /^\/madd\/v1\/madinah15\/\*\n  Cache-Control: public, max-age=31536000, immutable\n$/);
  assert.match(maddHeaders("indopak13", "/indopak13"), /^\/indopak13\/madd\/v1\/indopak13\/\*\n/);
  assert.throws(() => maddTree("indopak13", PACK_SCHEMA, { "warsh/p001-008": JSON.stringify(mb) }), /of madinah15, publishing indopak13/);
});

test("publish: a published folder that is not its index is caught: a tampered file, a missing one, a stray one, a wrong name", { skip }, async () => {
  const mb = await maddFor(packBundle("warsh", WP));
  const root = mkdtempSync(join(tmpdir(), "madd-"));
  try {
    const dir = join(root, "madd", "v1");
    const t = maddTree("madinah15", PACK_SCHEMA, { "warsh/p001-008": JSON.stringify(mb) });
    const write = () => {
      rmSync(dir, { recursive: true, force: true });
      for (const [f, text] of t.files) { mkdirSync(dirname(join(dir, f)), { recursive: true }); writeFileSync(join(dir, f), text); }
      writeFileSync(join(dir, "index.json"), JSON.stringify(t.index));
    };
    write();
    assert.deepEqual(maddTreeProblems(dir), []);
    const file = join(dir, t.index.bundles["warsh/p001-008"].file);
    // one letter of a row changed, the length kept: the sha256 does not match
    const text = readFileSync(file, "utf8");
    writeFileSync(file, text.replace('"cp":[0,1]', '"cp":[0,2]'));
    const a = maddTreeProblems(dir);
    assert.equal(a.length, 1);
    assert.match(a[0], /sha256 is not the index's/);
    // a byte added: the length too
    writeFileSync(file, text + " ");
    assert.ok(maddTreeProblems(dir).some((x) => /bytes, the index says/.test(x)));
    // a page cut out of the file (and the file re-hashed into the index): the index's pages are not the file's
    write();
    const cut = JSON.parse(text);
    delete cut.pages["8"];
    const cutText = JSON.stringify(cut);
    writeFileSync(file, cutText);
    const e = t.index.bundles["warsh/p001-008"];
    writeFileSync(join(dir, "index.json"), JSON.stringify({ ...t.index, bundles: { "warsh/p001-008": { ...maddTree("madinah15", PACK_SCHEMA, { "warsh/p001-008": cutText }).index.bundles["warsh/p001-008"], file: e.file, pages: e.pages } } }));
    assert.ok(maddTreeProblems(dir).some((x) => /the index says pages 1-8, the file has 1-7/.test(x)), maddTreeProblems(dir).join("; "));
    // a file the index does not list
    write();
    writeFileSync(join(dir, "madinah15", "warsh", "p009-016.0000000000000000.json"), "{}");
    assert.ok(maddTreeProblems(dir).some((x) => /not in the index/.test(x)));
    // a listed file missing
    write();
    rmSync(file);
    assert.ok(maddTreeProblems(dir).some((x) => /missing/.test(x)));
    // an index of another schema, and a folder that is not a schema's
    write();
    writeFileSync(join(dir, "index.json"), JSON.stringify({ ...t.index, schema: 2 }));
    assert.ok(maddTreeProblems(dir).some((x) => /schema 2 in v1/.test(x)));
    assert.deepEqual(maddTreeProblems(join(root, "madd")), [`${join(root, "madd")}: not a madd/v{schema} folder`]);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

const BUILT = join(REPO, "build/madd_data/madinah15/warsh");
test("built for Warsh: every page of the 76 bundles is the pack page's, and maddView finds a row for every madd rule", { skip: (!have || !existsSync(BUILT)) && "no build/madd_data (./mushaf build)" }, async () => {
  let pages = 0, rules = 0;
  const forms: Record<string, number> = {};
  for (let a = 1; a <= 604; a += 8) {
    const name = bundleOf(a), pb = packBundle("warsh", a);
    const mb: MaddBundle = JSON.parse(readFileSync(join(BUILT, `${name}.json`), "utf8"));
    assert.deepEqual(Object.keys(mb.pages), Object.keys(pb.pages), name);
    for (const [p, pack] of Object.entries(pb.pages)) {
      assert.equal(mb.pages[p].base, await baseHash(pack), `${name} page ${p}`);
      const { placed } = maddView(resolve(pack, {}) as any, sideOf(mb, mb.pages[p]));
      pages++;
      for (const x of placed) { rules++; forms[x.form] = (forms[x.form] ?? 0) + 1; }
    }
  }
  assert.equal(pages, 604);
  assert.ok(rules > 8000, `${rules} madd rules`);
  assert.equal(forms["no side row"] ?? 0, 0, "a madd rule of a default page with no row");
});

test("another layout's madd data is fetched under its base, on the origin the app names", async () => {
  const asked: string[] = [], real = globalThis.fetch;
  globalThis.fetch = (async (url: string) => { asked.push(url); return new Response("", { status: 404 }); }) as typeof fetch;
  try {
    for (const [o, b] of [["", ""], ["", "/indopak13"], ["https://site.example/", "/indopak13"]]) {
      useMaddOrigin(o);
      useMaddBase(b);
      await assert.rejects(new MaddData().index(), /404/);
    }
  } finally { globalThis.fetch = real; useMaddOrigin(""); useMaddBase(""); }
  assert.deepEqual(asked, ["/madd/v1/index.json", "/indopak13/madd/v1/index.json", "https://site.example/indopak13/madd/v1/index.json"]);
});
