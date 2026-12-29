/** The published readings (docs/packs.md, scripts/data_tree.ts): every file named by its content under data/v{schema}/, an index an app
 *  can sync from, and a folder that is not its index refused; and what is cut from the build before it is published
 *  (scripts/built.ts). */
import { after, test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { PACK_SCHEMA, type Pack } from "../src/pack.ts";
import { DATA_SCHEMA, dataPath, indexFiles, waysPath, type DataIndex } from "../src/readings.ts";
import { baseProblems, cleanBundle, cleanStops, maddBaseProblems } from "../scripts/built.ts";
import { dataHeaders, dataTreeProblems, filesOf, named, sha256 } from "../scripts/data_tree.ts";
import { BUILT, schemaProblems } from "../scripts/shelve.ts";
import { BESIDE } from "../scripts/beside.ts";
import { PUBLISHED, publishedIndex, REPO } from "../scripts/node.ts";
import { LAYOUTS } from "../scripts/site_files.ts";
import { loadPack, loadStops } from "./packs.ts";
import { smallTree } from "./small_tree.ts";

const root = mkdtempSync(join(tmpdir(), "data-tree-"));
after(() => rmSync(root, { recursive: true, force: true }));

test("a file is named by its content: the same bytes the same name, others another", () => {
  const a = named("text/00", "{}");
  assert.deepEqual(a, { file: `text/00.${sha256("{}").slice(0, 16)}.json`, sha256: sha256("{}"), bytes: 2 });
  assert.equal(named("x", "\u0671").bytes, 2, "bytes, not letters");
  assert.notEqual(named("text/00", "[]").file, a.file);
});

test("the schemas read from the build are the engine's", () => {
  const schema = (f: string) => Number(/^(?:pub )?const SCHEMA: \w+ = (\d+);/m.exec(readFileSync(join(REPO, "engine/src", f), "utf8"))?.[1]);
  assert.deepEqual({ ...BUILT }, { pack: schema("pack.rs"), stop: schema("stops.rs"), madd: schema("madd_data.rs") });
  const b = (): Record<keyof typeof BUILT, any> => ({ pack: { schema: BUILT.pack, layout: "l" }, stop: { schema: BUILT.stop, layout: "l", pack: PACK_SCHEMA }, madd: { schema: BUILT.madd, layout: "l", pack: PACK_SCHEMA } });
  assert.deepEqual(schemaProblems(b(), "l", "w"), []);
  // broken inputs, each a line of its own
  const wrong = (change: (x: ReturnType<typeof b>) => void) => { const x = b(); change(x); return schemaProblems(x, "l", "w"); };
  assert.deepEqual(wrong((x) => { x.pack.schema = 9; }), [`pack w: schema 9, publishing ${PACK_SCHEMA}`]);
  assert.deepEqual(wrong((x) => { x.stop.layout = "m"; }), ["stop w: of m, publishing l"]);
  assert.deepEqual(wrong((x) => { x.madd.pack = 4; }), [`madd w: made against pack schema 4, publishing ${PACK_SCHEMA}`]);
});

test("a folder that is not its index is refused", () => {
  const ok = smallTree(root);
  assert.deepEqual(dataTreeProblems(ok.dir), []);
  assert.deepEqual(filesOf(ok.index).map(([, f]) => f.file).sort(), indexFiles(ok.index).map((f) => f.file).sort(), "the files the reader and the app read are those checked");
  const faults: [string, (dir: string, index: DataIndex) => DataIndex | void, RegExp][] = [
    ["a letter changed", (d, i) => writeFileSync(join(d, i.parts[1].stop.file), readFileSync(join(d, i.parts[1].stop.file), "utf8").replace("stop", "stpo")), /^stop\/01: .* sha256 is not the index's$/],
    ["a file cut short", (d, i) => writeFileSync(join(d, i.more.search!.file), "{"), /more\/search: .* is 1 bytes, the index says/],
    ["a file missing", (d, i) => rmSync(join(d, i.layouts.indopak13.options.r3.file)), /^options\/indopak13\/r3: .* missing$/],
    ["a file the index does not name", (d) => writeFileSync(join(d, "pages/old.json"), "{}"), /^pages\/old\.json: not in the index$/],
    ["a name that is another file's", (_, i) => { i.parts[0].text = i.parts[1].text; return i; }, /text\/00: .* is not named by its sha256/],
    ["pages left out between two files", (_, i) => { i.layouts.madinah15.pages[1].pages = [34, 40]; return i; }, /^madinah15: pages 34-40 after 1-32$/],
    ["a rāwī with no options", (d, i) => { rmSync(join(d, i.layouts.indopak16.options.r0.file)); delete i.layouts.indopak16.options.r0; return i; }, /^indopak16: options for 19 ruwāt, not the 20/],
    ["another schema", (_, i) => ({ ...i, schema: DATA_SCHEMA + 1 }), /^index\.json: schema 7 in v6\/$/],
    ["no index", (d) => rmSync(join(d, "index.json")), /index\.json: missing$/],
  ];
  for (const [name, spoil, says] of faults) {
    const { dir, index } = smallTree(root), now = spoil(dir, index);
    if (now) writeFileSync(join(dir, "index.json"), JSON.stringify(now));
    const got = dataTreeProblems(dir);
    assert.ok(got.some((x) => says.test(x)), `${name}: ${got.join("; ") || "nothing said"}`);
  }
  const { dir } = smallTree(root), other = join(root, "data/v5");
  renameSync(dir, other);
  assert.match(dataTreeProblems(other).join(), /schema 6 in v5/);
});

test("the tree of the readings beside the twenty: its index names them, and the twenty's holds none", () => {
  const ways = smallTree(root, true);
  assert.deepEqual(dataTreeProblems(ways.dir), []);
  const spoilt = (beside: boolean, spoil: (index: any) => void) => {
    const { dir, index } = smallTree(root, beside);
    spoil(index);
    writeFileSync(join(dir, "index.json"), JSON.stringify(index));
    return dataTreeProblems(dir).join("; ");
  };
  assert.match(spoilt(true, (i) => { delete i.readings; }), /`readings` names "", the ruwāt are "hafs-tayyibah"/);
  assert.match(spoilt(true, (i) => { i.readings[0].id = "hafs-other"; }), /`readings` names "hafs-other"/);
  assert.match(spoilt(false, (i) => { i.readings = []; }), /`readings` in the twenty's tree/);
  // a reading beside them put among the twenty
  assert.match(spoilt(false, (i) => { i.ruwat["hafs-tayyibah"] = i.ruwat.r0; }), /hafs-tayyibah is a reading beside the twenty, in their tree/);
});

/** The paths of `paths` a `_headers` text keeps for good. */
const kept = (headers: string, paths: string[]) => {
  const rules = [...headers.matchAll(/^(\/\S+)\n {2}Cache-Control: public, max-age=31536000, immutable$/gm)].map((m) => new RegExp(`^${m[1].split("*").map((x) => x.replace(/[.]/g, "\\.")).join(".*")}$`));
  return paths.filter((p) => rules.some((r) => r.test(p)));
};
test("cache headers: every file the index names is kept for good, the index not", () => {
  const { index } = smallTree(root), files = indexFiles(index).map((f) => `/${dataPath()}${f.file}`), at = `/${dataPath()}index.json`;
  assert.deepEqual(kept(dataHeaders(), [...files, at]), files);
  const beside = indexFiles(smallTree(root, true).index).map((f) => `/${waysPath()}${f.file}`);
  assert.deepEqual(kept(dataHeaders(), [...beside, `/${waysPath()}index.json`]), beside);
  // broken input: one rule over the folder
  assert.ok(kept(`/${dataPath()}*\n  Cache-Control: public, max-age=31536000, immutable\n`, [at]).length);
});

test("what is published of a pack bundle: the build's hash dropped, cites cut to book and page, book text refused", () => {
  const built = (cite: string) => ({ hash: "1", pages: { 1: { constraints: [{ id: "c", cite }] } } as any });
  assert.deepEqual(cleanBundle(built("010#26 wafi 257: بحذف الألف; budur 30"), "t"), { pages: { 1: { constraints: [{ id: "c", cite: "wafi 257; budur 30" }] } } });
  assert.throws(() => cleanBundle(built("بحذف الألف"), "t"), /book text/);
  assert.throws(() => cleanBundle({ pages: { 1: { constraints: [], view: { cites: ["بحذف"] } } } }, "t"), /t: a cite holds Arabic text/);
});

test("stops and madd places are held to the page they were made against", { skip: !loadStops("warsh", 3) && "no stop data (./mushaf build)" }, () => {
  const stops = () => structuredClone(loadStops("warsh", 3)!) as any, pages = Object.fromEntries([1, 2, 3, 4, 5, 6, 7, 8].map((p) => [p, loadPack("warsh", p)]));
  assert.deepEqual(baseProblems(stops(), { pages }, "w"), []);
  assert.doesNotThrow(() => cleanStops(stops(), "w"));
  const moved = structuredClone(pages) as Record<number, Pack>;
  (moved[3].view.lines.find((l) => l.items)!.items![0] as any).text += "x";
  assert.match(baseProblems(stops(), { pages: moved }, "w").join("\n"), /^w page 3: made against view [0-9a-f]{16}, the pack page's is [0-9a-f]{16}$/);
  const { 8: _, ...less } = pages;
  assert.deepEqual(baseProblems(stops(), { pages: less }, "w"), ["w page 8: not in the pack bundle"]);
  assert.deepEqual(baseProblems(stops(), null, "w"), ["w: no pack bundle for it"]);
  // (the madd data has the same `base` for the same page)
  const madd = stops();
  delete madd.pages[5];
  assert.deepEqual(maddBaseProblems(madd, { pages }, "w"), ["w page 5: in the pack bundle, not in the madd data"]);
});

const published = publishedIndex();
test("the published folder is its index, and holds every page layout and every rāwī", { skip: !published && "nothing published (npm run assets)" }, () => {
  assert.deepEqual(dataTreeProblems(PUBLISHED), []);
  assert.deepEqual(Object.keys(published!.layouts), [...LAYOUTS]);
  assert.equal(Object.keys(published!.ruwat).length, 20);
  assert.deepEqual(Object.values(published!.layouts).map((l) => [l.pages[0].pages[0], l.pages.at(-1)!.pages[1]]), [[1, 604], [2, 848], [2, 549], [2, 611]]);
  assert.deepEqual(readdirSync(join(PUBLISHED, "..")), [`v${DATA_SCHEMA}`, `v${DATA_SCHEMA}-ways`], "no other schema beside them");
  const ways = join(PUBLISHED, "..", `v${DATA_SCHEMA}-ways`), index = JSON.parse(readFileSync(join(ways, "index.json"), "utf8")) as DataIndex;
  assert.deepEqual(dataTreeProblems(ways), []);
  assert.deepEqual([Object.keys(index.ruwat), index.readings, Object.keys(index.layouts)], [["hafs-tayyibah"], [...BESIDE], [...LAYOUTS]]);
});
