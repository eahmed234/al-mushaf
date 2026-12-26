/** scripts/assets_from_site.mjs: the app's data taken from a built site (the iOS run) is all of what the app build copies in, and
 *  a site that lacks part of it, or whose files are not what its indexes say, is refused. Tried on a small made-up site. */
import { test, after } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { MADD_SCHEMA } from "../src/madd_data.ts";
import { PACK_SCHEMA } from "../src/pack.ts";
import { STOP_SCHEMA } from "../src/stops.ts";
import { baseOf, LAYOUTS } from "../scripts/site_files.ts";

const web = fileURLToPath(new URL("../", import.meta.url)), work = mkdtempSync(join(tmpdir(), "assets-from-site-"));
after(() => rmSync(work, { recursive: true, force: true }));

/** Each layout's folder, as a path begins with it, and the second's. */
const BASES = LAYOUTS.map((id) => (baseOf(id) ? `${baseOf(id).slice(1)}/` : "")), OTHER = BASES[1];
const site = join(work, "site"), FILE = "l/r/p1.json", BODY = '{"a":1}';
const put = (rel: string, body: string) => { mkdirSync(dirname(join(site, rel)), { recursive: true }); writeFileSync(join(site, rel), body); };
const entry = { file: FILE, sha256: createHash("sha256").update(BODY).digest("hex"), bytes: BODY.length };
const many = (n: number) => Object.fromEntries(Array.from({ length: n }, (_, i) => [`r/${i}`, entry]));
const packs = { schema: PACK_SCHEMA, bundles: many(1000), options: many(20) }, madd = { schema: MADD_SCHEMA, pack: PACK_SCHEMA, bundles: many(1000) }, stop = { ...madd, schema: STOP_SCHEMA };
const SEARCH = `search/v1/search.${entry.sha256.slice(0, 16)}.json`;
/** A whole site of every page layout, each time afresh. */
function whole() {
  rmSync(site, { recursive: true, force: true });
  for (const f of ["hb-madina.otf", "hb-madina.otf.LICENSE.txt", "indopak.otf", "indopak.otf.LICENSE.txt"]) put(f, "x");
  for (const b of BASES) {
    put(`${b}site.json`, JSON.stringify({ layouts: LAYOUTS.map((id) => ({ id, base: baseOf(id) })), ayat: { a: { file: "ayat/a.json" } }, search: SEARCH }));
    put(`${b}ayat/a.json`, "[]");
    for (const [d, index] of [[`pack/v${PACK_SCHEMA}`, packs], [`madd/v${MADD_SCHEMA}`, madd], [`stop/v${STOP_SCHEMA}`, stop]] as const) { put(`${b}${d}/index.json`, JSON.stringify(index)); put(`${b}${d}/${FILE}`, BODY); }
  }
  put(SEARCH, BODY);
}
const take = (to: string) => spawnSync(process.execPath, ["scripts/assets_from_site.mjs", "--dir", site, "--to", join(work, to)], { cwd: web, encoding: "utf8" });

test("everything the app build copies into the app is taken from the site", () => {
  whole();
  const r = take("public");
  assert.equal(r.status, 0, r.stderr);
  const copied = /for \(const d of (\[[^\]]+\])\) \{\n[^\n]*\n\s*cpSync\(join\(from, d\)/.exec(readFileSync(join(web, "vite.config.ts"), "utf8"))?.[1];
  assert.ok(copied, "vite.config.ts appBuild names the folders it copies");
  for (const b of BASES) for (const d of JSON.parse(copied) as string[]) assert.ok(existsSync(join(work, "public", b, d)), `${b}${d}/ is copied into the app and is not taken from the site`);
  for (const b of BASES) for (const f of ["site.json", "ayat/a.json", `madd/v${MADD_SCHEMA}/index.json`, `madd/v${MADD_SCHEMA}/${FILE}`, `stop/v${STOP_SCHEMA}/${FILE}`, `pack/v${PACK_SCHEMA}/${FILE}`]) assert.ok(existsSync(join(work, "public", b, f)), b + f);
  assert.ok(existsSync(join(work, "public", SEARCH)), "the text to search");
});

test("a site with no madd or stop data, or whose data is not what its index says, is refused", () => {
  const faults: [string, () => void, RegExp][] = [
    ["no madd index", () => rmSync(join(site, "madd"), { recursive: true }), /madd\/v\d+\/index\.json: ENOENT/],
    ["a listed file is missing", () => rmSync(join(site, `madd/v${MADD_SCHEMA}/${FILE}`)), /ENOENT/],
    ["a file's bytes changed", () => put(`madd/v${MADD_SCHEMA}/${FILE}`, '{"a":2}'), /files differ from their index/],
    ["another schema", () => put(`madd/v${MADD_SCHEMA}/index.json`, JSON.stringify({ ...madd, schema: MADD_SCHEMA + 1 })), /madd index is schema/],
    ["made for other packs", () => put(`madd/v${MADD_SCHEMA}/index.json`, JSON.stringify({ ...madd, pack: PACK_SCHEMA - 1 })), /madd index is schema/],
    ["a page layout listed and not there", () => rmSync(join(site, OTHER), { recursive: true }), /indopak13\/site\.json: ENOENT/],
    ["the second layout's packs not what its index says", () => put(`${OTHER}pack/v${PACK_SCHEMA}/${FILE}`, '{"a":2}'), /files differ from their index/],
    ["no page layouts listed", () => put("site.json", JSON.stringify({ ayat: { a: { file: "ayat/a.json" } } })), /odd page layouts/],
    ["the text to search is not what its name says", () => put(SEARCH, '{"a":2}'), /search\.[0-9a-f]+\.json is not what its name says/],
    ["no stop index", () => rmSync(join(site, "stop"), { recursive: true }), /stop\/v\d+\/index\.json: ENOENT/],
    ["stops made for other packs", () => put(`stop/v${STOP_SCHEMA}/index.json`, JSON.stringify({ ...stop, pack: PACK_SCHEMA - 1 })), /stop index is schema/],
    ["fewer bundles than the packs", () => put(`madd/v${MADD_SCHEMA}/index.json`, JSON.stringify({ ...madd, bundles: many(9) })), /madd index has 9 bundles/],
  ];
  for (const [name, spoil, says] of faults) {
    whole(); spoil();
    const r = take("refused");
    assert.equal(r.status, 1, name);
    assert.match(r.stderr, says, name);
  }
});
