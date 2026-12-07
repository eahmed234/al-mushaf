/** The pack contract (docs/packs.md, scripts/pack_contract.ts): packs published under pack/v{schema}/, every file named
 *  by its content, an index an app can sync from; a file's hash changes only with its content. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { PACK_SCHEMA, packIndexPath } from "../src/pack.ts";
import { cacheHeaders, packTree, packTreeProblems, publishBundle, sha256 } from "../scripts/pack_contract.ts";
import { PUBLISHED_PACKS, publishedIndex, REPO } from "../scripts/node.ts";

/** A built bundle as render/pack.py writes it: `hash` is the build's input hash, the same for every bundle. */
const built = (inputHash: string, word = "ٱلۡحَمۡدُ") => ({
  schema: PACK_SCHEMA, rawi: "hafs", layout: "madinah15", bundle: "p001-008", hash: inputHash,
  pages: Object.fromEntries([1, 2, 3].map((p) => [String(p), {
    page: p, rawi: "hafs", keys: [], tied: {}, as_base: {}, var: {},
    constraints: [{ id: "c", cats: [], allowed: [], cite: "010#26 wafi 257: بحذف الألف" }],
    view: { lines: [{ n: 1, type: "text", items: [{ t: "word", slot: "1:2:1", text: word }] }] },
  }])),
});
const catalogue = JSON.stringify({ schema: PACK_SCHEMA, rawi: "hafs", pages: [1, 3], keys: [] });

test("the path is the schema's: an app built for schema 5 reads pack/v5/, whatever schema the site is on later", () => {
  assert.equal(packIndexPath(), `pack/v${PACK_SCHEMA}/index.json`);
  assert.notEqual(packIndexPath(PACK_SCHEMA + 1), packIndexPath());
  const py = /^PACK_SCHEMA = (\d+)/m.exec(readFileSync(join(REPO, "render/pack.py"), "utf8"));
  assert.equal(Number(py?.[1]), PACK_SCHEMA, "render/pack.py PACK_SCHEMA is the resolver's (src/pack.ts)");
  assert.throws(() => packTree(PACK_SCHEMA + 1, "madinah15", { "hafs/p001-008": publishBundle(built("a"), "t") }, {}), /schema 5, publishing 6/);
});

test("a rebuild that leaves a bundle's content the same leaves its hash and URL the same", () => {
  // two builds whose input hashes differ (an edit elsewhere in data/), this bundle's pages identical
  const a = packTree(PACK_SCHEMA, "madinah15", { "hafs/p001-008": publishBundle(built("1111"), "a") }, { hafs: catalogue });
  const b = packTree(PACK_SCHEMA, "madinah15", { "hafs/p001-008": publishBundle(built("2222"), "b") }, { hafs: catalogue });
  assert.deepEqual(a.index, b.index);
  const e = a.index.bundles["hafs/p001-008"];
  assert.deepEqual(e.pages, [1, 3]);
  assert.match(e.file, new RegExp(`^madinah15/hafs/p001-008\\.${e.sha256.slice(0, 16)}\\.json$`));
  assert.equal(e.bytes, Buffer.byteLength(a.files.get(e.file)!, "utf8"));
  assert.ok(!a.files.get(e.file)!.includes("wafi 257:"), "cites reduced");
  // broken input: publishing the build's file as it is (its input hash kept) makes every bundle look changed
  assert.notEqual(sha256(JSON.stringify(built("1111"))), sha256(JSON.stringify(built("2222"))));
  // and a change of content is a new hash and a new name
  const c = packTree(PACK_SCHEMA, "madinah15", { "hafs/p001-008": publishBundle(built("1111", "ٱلۡحَمۡدِ"), "c") }, {});
  assert.notEqual(c.index.bundles["hafs/p001-008"].sha256, e.sha256);
  assert.notEqual(c.index.bundles["hafs/p001-008"].file, e.file);
});

test("the tree check catches a tree that is not its index", () => {
  const root = mkdtempSync(join(tmpdir(), "packs-"));
  const write = (dir: string) => {
    const t = packTree(PACK_SCHEMA, "madinah15", { "hafs/p001-008": publishBundle(built("1"), "t") }, { hafs: catalogue });
    rmSync(dir, { recursive: true, force: true });
    for (const [f, text] of t.files) { mkdirSync(dirname(join(dir, f)), { recursive: true }); writeFileSync(join(dir, f), text); }
    writeFileSync(join(dir, "index.json"), JSON.stringify(t.index));
    return t.index;
  };
  try {
    const dir = join(root, `v${PACK_SCHEMA}`);
    let idx = write(dir);
    assert.deepEqual(packTreeProblems(dir), []);
    const f = join(dir, idx.bundles["hafs/p001-008"].file);
    // broken inputs, one at a time
    writeFileSync(f, readFileSync(f, "utf8").replace("1:2:1", "1:2:2"));
    assert.match(packTreeProblems(dir).join("\n"), /sha256 is not the index's/);
    idx = write(dir);
    writeFileSync(join(dir, "options/old.json"), "{}");
    assert.match(packTreeProblems(dir).join("\n"), /options\/old\.json: not in the index/);
    idx = write(dir);
    rmSync(join(dir, idx.options.hafs.file));
    assert.match(packTreeProblems(dir).join("\n"), /options hafs: .* missing/);
    idx = write(dir);
    idx.bundles["hafs/p001-008"].pages = [1, 8];
    writeFileSync(join(dir, "index.json"), JSON.stringify(idx));
    assert.match(packTreeProblems(dir).join("\n"), /pages 1-3 \(3\), the index says 1-8/);
    const v6 = join(root, `v${PACK_SCHEMA + 1}`);
    write(v6);
    assert.match(packTreeProblems(v6).join("\n"), /index\.json: schema 5 in v6/);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test("cache headers: content-named files cached for good, the index not", () => {
  const h = cacheHeaders(PACK_SCHEMA, "madinah15");
  assert.match(h, /^\/pack\/v5\/madinah15\/\*\n {2}Cache-Control: public, max-age=31536000, immutable$/m);
  assert.ok(!/index\.json|\/pack\/v5\/\*/.test(h), "no rule reaches the index");
});

const published = publishedIndex();
test("the published tree (web/public) is its index, and holds every built bundle", { skip: !published && "no published packs (npm run assets)" }, () => {
  assert.deepEqual(packTreeProblems(PUBLISHED_PACKS), []);
  assert.equal(published!.schema, PACK_SCHEMA);
  const builtIndex = join(REPO, "build/pack/madinah15/index.json");
  if (existsSync(builtIndex)) {
    const b = JSON.parse(readFileSync(builtIndex, "utf8"));
    assert.deepEqual(Object.keys(published!.bundles).sort(), Object.keys(b.bundles).sort());
  }
  assert.deepEqual(Object.keys(published!.options).sort(), [...new Set(Object.keys(published!.bundles).map((k) => k.split("/")[0]))].sort());
});
