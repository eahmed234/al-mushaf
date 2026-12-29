/** scripts/assets_from_site.mjs: the app's data taken from a built site (the iOS run) is all of what the app build copies in, and
 *  a site that lacks part of it, or whose files are not what its indexes say, is refused. Tried on a small made-up site. */
import { test, after } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { DATA_SCHEMA, dataPath, indexFiles, type DataIndex } from "../src/readings.ts";
import { baseOf, LAYOUTS } from "../scripts/site_files.ts";
import { smallTree } from "./small_tree.ts";

const web = fileURLToPath(new URL("../", import.meta.url)), work = mkdtempSync(join(tmpdir(), "assets-from-site-"));
after(() => rmSync(work, { recursive: true, force: true }));

/** Each layout's folder, as a path begins with it, and the second's. */
const BASES = LAYOUTS.map((id) => (baseOf(id) ? `${baseOf(id).slice(1)}/` : "")), OTHER = BASES[1];
const site = join(work, "site"), DATA = dataPath();
const put = (rel: string, body: string) => { mkdirSync(dirname(join(site, rel)), { recursive: true }); writeFileSync(join(site, rel), body); };
/** A whole site of every page layout, each time afresh; gives the index of its readings. */
function whole(): DataIndex {
  rmSync(site, { recursive: true, force: true });
  for (const f of ["hb-madina.otf", "hb-madina.otf.LICENSE.txt", "indopak.otf", "indopak.otf.LICENSE.txt"]) put(f, "x");
  for (const b of BASES) {
    put(`${b}site.json`, JSON.stringify({ layouts: LAYOUTS.map((id) => ({ id, base: baseOf(id) })), ayat: { a: { file: "ayat/a.json" } } }));
    put(`${b}ayat/a.json`, "[]");
  }
  return smallTree(site).index;
}
const take = (to: string) => spawnSync(process.execPath, ["scripts/assets_from_site.mjs", "--dir", site, "--to", join(work, to)], { cwd: web, encoding: "utf8" });

test("everything the app build copies into the app is taken from the site", () => {
  const index = whole(), r = take("public");
  assert.equal(r.status, 0, r.stderr);
  assert.match(readFileSync(join(web, "vite.config.ts"), "utf8"), /copySeed\(pub, /, "vite.config.ts appBuild copies the readings (site_files.ts `copySeed`)");
  for (const b of BASES) for (const f of ["site.json", "ayat/a.json"]) assert.ok(existsSync(join(work, "public", b, f)), b + f);
  for (const f of ["index.json", ...indexFiles(index).map((x) => x.file)]) assert.deepEqual(readFileSync(join(work, "public", DATA, f)), readFileSync(join(site, DATA, f)), f);
});

test("a site with no readings, or whose readings are not what the index says, is refused", () => {
  const spoilt = (change: (i: DataIndex) => void) => (i: DataIndex) => { change(i); put(`${DATA}index.json`, JSON.stringify(i)); };
  const faults: [string, (i: DataIndex) => void, RegExp][] = [
    ["no index", () => rmSync(join(site, "data"), { recursive: true }), /data\/v\d+\/index\.json: ENOENT/],
    ["a listed file is missing", (i) => rmSync(join(site, DATA, i.parts[1].stop.file)), /ENOENT/],
    ["a file's bytes changed", (i) => put(DATA + i.layouts.indopak13.pages[0].file, '{"a":2}'), /files differ from their index/],
    ["another schema", spoilt((i) => { i.schema++; }), new RegExp(`index is schema ${DATA_SCHEMA + 1}; this build reads ${DATA_SCHEMA}`)],
    ["a page layout listed and not there", () => rmSync(join(site, OTHER), { recursive: true }), /indopak13\/site\.json: ENOENT/],
    ["readings without a page layout of the site", spoilt((i) => { delete i.layouts.indopak16; }), /the index looks wrong: 20 ruwāt, the page layouts madinah15 indopak13 indopak15; site\.json lists madinah15 indopak13 indopak16 indopak15/],
    ["readings without a rāwī", spoilt((i) => { delete i.ruwat.r7; }), /the index looks wrong: 19 ruwāt/],
    ["pages left out", spoilt((i) => { i.layouts.madinah15.pages[1].pages = [35, 40]; }), /is not a whole one:\n {2}madinah15: pages 35-40 after 1-32/],
    ["a name that leads out of the folder", spoilt((i) => { i.more.shawahid.file = `../${i.more.shawahid.file}`; }), /names an odd file: \.\.\//],
    ["no page layouts listed", () => put("site.json", JSON.stringify({ ayat: { a: { file: "ayat/a.json" } } })), /odd page layouts/],
  ];
  for (const [name, spoil, says] of faults) {
    spoil(whole());
    const r = take("refused");
    assert.equal(r.status, 1, name);
    assert.match(r.stderr, says, name);
  }
});
