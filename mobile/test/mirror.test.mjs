// scripts/mirror.mjs against a small fake site served locally (no network), laid out as docs/packs.md says: a good
// site mirrors; each broken input fails with a message naming the problem, and leaves the output folder as it was.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { mirror, MirrorError, packSchemaOf } from "../scripts/mirror.mjs";

const FONT = Buffer.concat([Buffer.from([0x4f, 0x54, 0x54, 0x4f]), Buffer.alloc(60, 7)]);
const WASM = Buffer.from([0x00, 0x61, 0x73, 0x6d, 1, 0, 0, 0]);
const sha = (b) => createHash("sha256").update(b).digest("hex");
const RUWAT = ["hafs", "warsh", "qalun"];
// the deployed demo's own form, minified (web/src/pack.ts PACK_SCHEMA, packIndexPath)
const PACK_JS = "const ta=5,fs=(t=ta)=>`pack/v${t}/index.json`;";

/**
 * The fake deployed site: path → [content type, body]. Unknown paths get index.html with 200, as Cloudflare Pages
 * does. `tweak(data)` changes the pack data before it is hashed into the index (the index stays true to the files);
 * `post(files, idx)` changes the files or the index after (the index and the files disagree).
 */
function fakeSite({ tweak, post, noIndex } = {}) {
  const html = `<!doctype html><html><head><script type="module" crossorigin src="/assets/index-AAAAAAAA.js"></script>` +
    `<link rel="modulepreload" crossorigin href="/assets/preload-helper-BBBBBBBB.js"></head><body></body></html>`;
  const data = { bundles: {}, options: {}, site: { schema: 2, views: { file: "page/madinah15/{rawi}_p{page3}.json", ruwat: {} }, surahs: [{ n: 1, name: "x", page: 1 }] } };
  for (const r of RUWAT) {
    for (const [b, a, z] of [["p001-008", 1, 8], ["p009-016", 9, 16]])
      data.bundles[`${r}/${b}`] = { schema: 5, rawi: r, layout: "madinah15", bundle: b, pages: Object.fromEntries(Array.from({ length: z - a + 1 }, (_, i) => [a + i, {}])) };
    data.options[r] = { schema: 5, rawi: r, keys: [] };
  }
  tweak?.(data);
  const f = {
    "/": ["text/html; charset=utf-8", html],
    "/assets/index-AAAAAAAA.js": ["application/javascript", `import("./dist-CCCCCCCC.js");const M={file:"hb-madina.otf",sha256:"${sha(FONT)}"};fetch("/site.json");${PACK_JS}const d=["assets/preload-helper-BBBBBBBB.js"];`],
    "/assets/preload-helper-BBBBBBBB.js": ["application/javascript", "export const p=1;"],
    "/assets/dist-CCCCCCCC.js": ["application/javascript", `new URL("/assets/harfbuzz-DDDDDDDD.wasm",import.meta.url)`],
    "/assets/harfbuzz-DDDDDDDD.wasm": ["application/wasm", WASM],
    "/hb-madina.otf": ["font/otf", FONT],
    "/hb-madina.otf.LICENSE.txt": ["text/plain", "SIL OPEN FONT LICENSE Version 1.1"],
    "/site.json": ["application/json", JSON.stringify(data.site)],
  };
  const idx = { schema: 5, layout: "madinah15", bundles: {}, options: {} };
  const publish = (rel, obj) => {
    const body = Buffer.from(JSON.stringify(obj)), h = sha(body);
    const file = rel.replace(/\.json$/, `.${h.slice(0, 16)}.json`);
    f[`/pack/v5/${file}`] = ["application/json", body];
    return { file, sha256: h, bytes: body.length };
  };
  for (const [key, b] of Object.entries(data.bundles)) {
    const [r, name] = key.split("/");
    const [a, z] = name.slice(1).split("-").map(Number);
    idx.bundles[key] = { ...publish(`madinah15/${r}/${name}.json`, b), pages: [a, z] };
  }
  for (const [r, c] of Object.entries(data.options)) idx.options[r] = publish(`options/${r}.json`, c);
  post?.(f, idx);
  if (!noIndex) f["/pack/v5/index.json"] = ["application/json", JSON.stringify(idx)];
  return f;
}
const bundlePath = (f, key) => Object.keys(f).find((p) => p.startsWith(`/pack/v5/madinah15/${key}.`));

async function serve(files) {
  const srv = createServer((req, res) => {
    const p = new URL(req.url, "http://x").pathname;
    const [type, body] = files[p] ?? files["/"];
    res.writeHead(200, { "content-type": type }).end(body);
  });
  await new Promise((r) => srv.listen(0, "127.0.0.1", r));
  return { url: `http://127.0.0.1:${srv.address().port}`, close: () => srv.close() };
}

const harness = mkdtempSync(join(tmpdir(), "spike-harness-"));
writeFileSync(join(harness, "probe.js"), "/* probe */");
writeFileSync(join(harness, "index.html"), "<!doctype html>");
const capJs = join(mkdtempSync(join(tmpdir(), "spike-cap-")), "capacitor.js");
writeFileSync(capJs, "/* @capacitor/core */");

async function attempt(site, opts = {}) {
  const s = await serve(fakeSite(site));
  const out = join(mkdtempSync(join(tmpdir(), "spike-out-")), "www");
  mkdirSync(out);
  writeFileSync(join(out, "marker"), "before");
  try {
    const m = await mirror({ site: s.url, out, harness, capacitorJs: capJs, log: () => {}, jobs: 2, ...opts });
    return { m, out };
  } catch (e) {
    return { e, out };
  } finally { s.close(); }
}
async function fails(site, pattern, opts) {
  const { e, out } = await attempt(site, opts);
  assert.ok(e instanceof MirrorError, `expected a MirrorError, got ${e?.stack ?? "success"}`);
  assert.match(e.message, pattern);
  assert.equal(readFileSync(join(out, "marker"), "utf8"), "before", "the output folder was changed by a failed run");
}

test("a good site mirrors: the chosen ruwāt's files, the probe, the index and site.json cut to them", async () => {
  const { m, out } = await attempt();
  assert.ok(m, "mirror failed");
  assert.deepEqual(m.ruwat, ["hafs", "warsh"]);
  assert.equal(m.packSchema, 5);
  assert.equal(m.packIndex, "/pack/v5/index.json");
  assert.equal(m.entry, "/assets/index-AAAAAAAA.js");
  assert.equal(m.wasm, "/assets/harfbuzz-DDDDDDDD.wasm");
  assert.equal(m.font.expected, sha(FONT));
  const full = JSON.parse(readFileSync(join(out, "spike/pack-index.full.json"), "utf8"));
  const cut = JSON.parse(readFileSync(join(out, "pack/v5/index.json"), "utf8"));
  assert.deepEqual(Object.keys(full.options), RUWAT);
  assert.deepEqual(Object.keys(cut.options), ["hafs", "warsh"]);
  assert.deepEqual(Object.keys(cut.bundles), ["hafs/p001-008", "hafs/p009-016", "warsh/p001-008", "warsh/p009-016"]);
  for (const e of [...Object.values(cut.bundles), ...Object.values(cut.options)]) {
    const b = readFileSync(join(out, "pack/v5", e.file));
    assert.equal(b.length, e.bytes);
    assert.equal(sha(b), e.sha256);
  }
  for (const p of ["index.html", "assets/dist-CCCCCCCC.js", "assets/preload-helper-BBBBBBBB.js", "hb-madina.otf.LICENSE.txt", "site.json",
    "spike/site.full.json", "spike/probe.js", "spike/capacitor.js", "spike/manifest.json"])
    assert.ok(existsSync(join(out, p)), `missing ${p}`);
  assert.ok(!existsSync(join(out, "pack/v5/madinah15/qalun")), "a rāwī not chosen is not stored");
  assert.ok(!existsSync(join(out, "marker")), "the old folder was not replaced");
  assert.match(readFileSync(join(out, "index.html"), "utf8"), /<script src="\/spike\/probe.js"><\/script>\s*<script type="module"/);
});

test("the pack schema is read from the JS: the minified default, a literal, or not at all", () => {
  assert.equal(packSchemaOf(PACK_JS).schema, 5);
  assert.equal(packSchemaOf('fetch("/pack/v7/index.json")').schema, 7);
  assert.equal(packSchemaOf("const x=1;"), null);
});

// the index and the files disagree
test("a pack file whose sha256 is not the index's fails", () =>
  fails({ post: (f) => { const p = bundlePath(f, "warsh/p009-016"); const b = Buffer.from(f[p][1]); b[b.length - 2] = 0x20; f[p][1] = b; } },
    /p009-016\.[0-9a-f]{16}\.json: sha256 [0-9a-f]{64}, the index says/));
test("a pack file whose byte count is not the index's fails", () =>
  fails({ post: (f, idx) => { idx.bundles["hafs/p001-008"].bytes += 1; } }, /p001-008\.[0-9a-f]{16}\.json: \d+ bytes, the index says \d+/));
test("a catalogue whose sha256 is not the index's fails", () =>
  fails({ post: (f, idx) => { const e = idx.options.warsh; f[`/pack/v5/${e.file}`][1] = Buffer.from(JSON.stringify({ schema: 5, rawi: "warsh", keys: [1] }).slice(0, e.bytes).padEnd(e.bytes)); } },
    /options\/warsh\.[0-9a-f]{16}\.json: sha256/));
test("a pack file missing on the site (the site answers with its index.html) fails", () =>
  fails({ post: (f) => { delete f[bundlePath(f, "hafs/p009-016")]; } }, /hafs\/p009-016\.[0-9a-f]{16}\.json: missing on the site/));
test("a missing pack index fails", () =>
  fails({ noIndex: true }, /\/pack\/v5\/index\.json: missing on the site/));
test("an index of another schema fails", () =>
  fails({ post: (f, idx) => { idx.schema = 6; } }, /\/pack\/v5\/index\.json: an index of schema 6, expected 5/));
test("an index entry with an unsafe file name fails", () =>
  fails({ post: (f, idx) => { idx.bundles["hafs/p001-008"].file = "../../index.html"; } }, /unsafe file name/));
test("an index entry whose file is not named by its sha256 fails", () =>
  fails({ post: (f, idx) => { const e = idx.bundles["warsh/p001-008"]; e.file = e.file.replace(/\.[0-9a-f]{16}\./, ".0000000000000000."); } }, /not named by its sha256/));

// the files are what the index says, but not what it claims they hold
test("a bundle whose pages differ from its index entry fails", () =>
  fails({ tweak: (d) => { delete d.bundles["hafs/p001-008"].pages[8]; } }, /pages 1,2,3,4,5,6,7, the index says 1-8/));
test("a bundle of another rāwī under this rāwī's key fails", () =>
  fails({ tweak: (d) => { d.bundles["warsh/p001-008"].rawi = "qalun"; } }, /holds qalun\/p001-008, expected warsh\/p001-008/));
test("a catalogue of another rāwī fails", () =>
  fails({ tweak: (d) => { d.options.hafs.rawi = "warsh"; } }, /catalogue of "warsh", expected "hafs"/));
test("a page view site.json lists but the site lacks fails", () =>
  fails({ tweak: (d) => { d.site.views.ruwat.hafs = [605]; } }, /hafs_p605\.json: missing on the site/));

// the app itself
test("JS that names no pack schema fails, unless --pack-schema is given", async () => {
  const noSchema = { post: (f) => { f["/assets/index-AAAAAAAA.js"][1] = f["/assets/index-AAAAAAAA.js"][1].replace(PACK_JS, ""); } };
  await fails(noSchema, /could not find the pack schema in the deployed JS/);
  const { m } = await attempt(noSchema, { packSchema: 5 });
  assert.equal(m?.packSchemaFrom, "--pack-schema");
});
test("--pack-schema for a schema the site does not publish fails", () =>
  fails({}, /\/pack\/v6\/index\.json: missing on the site/, { packSchema: 6 }));
test("a wasm file without the WebAssembly magic fails", () =>
  fails({ post: (f) => { f["/assets/harfbuzz-DDDDDDDD.wasm"][1] = Buffer.from("not wasm"); } }, /not a WebAssembly module/));
test("a JS chunk the entry imports that is missing fails", () =>
  fails({ post: (f) => { delete f["/assets/dist-CCCCCCCC.js"]; } }, /dist-CCCCCCCC\.js: missing/));
test("a font whose sha256 differs from the one the JS expects fails", () =>
  fails({ post: (f) => { f["/hb-madina.otf"][1] = Buffer.concat([FONT, Buffer.from([1])]); } }, /hb-madina\.otf: sha256 .* the JS expects/));
test("a font without its licence fails", () =>
  fails({ post: (f) => { delete f["/hb-madina.otf.LICENSE.txt"]; } }, /LICENSE\.txt: missing/));
test("site.json with a view placeholder this script does not know fails", () =>
  fails({ tweak: (d) => { d.site.views.file = "page/{layout}/{rawi}_p{page3}.json"; d.site.views.ruwat.hafs = [605]; } }, /placeholder \{layout\}/));
test("site.json without the fields the script reads fails", () =>
  fails({ tweak: (d) => { delete d.site.views; } }, /changed shape/));
test("an unknown rāwī fails", () => fails({}, /unknown rāwī nobody/, { ruwat: ["nobody"] }));
test("a site whose / is not the app fails", () =>
  fails({ post: (f) => { f["/"] = ["text/html", "<!doctype html><p>maintenance</p>"]; } }, /no <script type=module>/));

test.after(() => rmSync(harness, { recursive: true, force: true }));
