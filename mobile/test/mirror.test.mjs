// scripts/mirror.mjs against a small fake site served locally (no network): a good site mirrors; each broken input
// fails with a message naming the problem, and leaves the output folder as it was.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { mirror, MirrorError } from "../scripts/mirror.mjs";

const FONT = Buffer.concat([Buffer.from([0x4f, 0x54, 0x54, 0x4f]), Buffer.alloc(60, 7)]);
const WASM = Buffer.concat([Buffer.from([0x00, 0x61, 0x73, 0x6d, 1, 0, 0, 0])]);
const sha = (b) => createHash("sha256").update(b).digest("hex");

/** The fake deployed site: path → [content type, body]. Unknown paths get index.html with 200, as Cloudflare Pages does. */
function fakeSite() {
  const html = `<!doctype html><html><head><script type="module" crossorigin src="/assets/index-AAAAAAAA.js"></script>` +
    `<link rel="modulepreload" crossorigin href="/assets/preload-helper-BBBBBBBB.js"></head><body></body></html>`;
  const site = {
    schema: 1,
    packs: { file: "pack/madinah15/{rawi}/{bundle}.json", bundles: { hafs: [["p001-008", 1, 8]], warsh: [["p001-008", 1, 8]], qalun: [["p001-008", 1, 8]] } },
    options: "options/{rawi}.json",
    views: { file: "page/madinah15/{rawi}_p{page3}.json", ruwat: { hafs: [9], warsh: [9] } },
    surahs: [{ n: 1, name: "x", page: 1 }],
  };
  const bundle = (rawi) => JSON.stringify({ schema: 5, rawi, layout: "madinah15", bundle: "p001-008", pages: Object.fromEntries([1, 2, 3, 4, 5, 6, 7, 8].map((p) => [p, {}])) });
  const f = {
    "/": ["text/html; charset=utf-8", html],
    "/assets/index-AAAAAAAA.js": ["application/javascript", `import("./dist-CCCCCCCC.js");const M={file:"hb-madina.otf",sha256:"${sha(FONT)}"};fetch("/site.json");const d=["assets/preload-helper-BBBBBBBB.js"];`],
    "/assets/preload-helper-BBBBBBBB.js": ["application/javascript", "export const p=1;"],
    "/assets/dist-CCCCCCCC.js": ["application/javascript", `new URL("/assets/harfbuzz-DDDDDDDD.wasm",import.meta.url)`],
    "/assets/harfbuzz-DDDDDDDD.wasm": ["application/wasm", WASM],
    "/hb-madina.otf": ["font/otf", FONT],
    "/hb-madina.otf.LICENSE.txt": ["text/plain", "SIL OPEN FONT LICENSE Version 1.1"],
    "/site.json": ["application/json", JSON.stringify(site)],
  };
  for (const r of ["hafs", "warsh", "qalun"]) {
    f[`/options/${r}.json`] = ["application/json", JSON.stringify({ schema: 1, rawi: r, keys: [] })];
    f[`/pack/madinah15/${r}/p001-008.json`] = ["application/json", bundle(r)];
  }
  for (const r of ["hafs", "warsh"]) f[`/page/madinah15/${r}_p009.json`] = ["application/json", JSON.stringify({ rawi: r, page: 9, lines: [] })];
  return { files: f, site, html };
}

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

async function attempt(change) {
  const { files } = fakeSite();
  change?.(files);
  const s = await serve(files);
  const out = join(mkdtempSync(join(tmpdir(), "spike-out-")), "www");
  mkdirSync(out);
  writeFileSync(join(out, "marker"), "before");
  try {
    const m = await mirror({ site: s.url, out, harness, capacitorJs: capJs, log: () => {}, jobs: 2 });
    return { m, out };
  } catch (e) {
    return { e, out };
  } finally { s.close(); }
}
async function fails(change, pattern) {
  const { e, out } = await attempt(change);
  assert.ok(e instanceof MirrorError, `expected a MirrorError, got ${e?.stack ?? "success"}`);
  assert.match(e.message, pattern);
  assert.equal(readFileSync(join(out, "marker"), "utf8"), "before", "the output folder was changed by a failed run");
}

test("a good site mirrors, with the probe, the cut site.json and the download test's hashes", async () => {
  const { m, out } = await attempt();
  assert.ok(m, "mirror failed");
  assert.deepEqual(m.ruwat, ["hafs", "warsh"]);
  assert.equal(m.entry, "/assets/index-AAAAAAAA.js");
  assert.equal(m.wasm, "/assets/harfbuzz-DDDDDDDD.wasm");
  assert.equal(m.font.expected, sha(FONT));
  for (const p of ["index.html", "assets/dist-CCCCCCCC.js", "assets/preload-helper-BBBBBBBB.js", "hb-madina.otf.LICENSE.txt",
    "pack/madinah15/warsh/p001-008.json", "page/madinah15/hafs_p009.json", "options/hafs.json", "spike/probe.js", "spike/capacitor.js", "spike/manifest.json"])
    assert.ok(existsSync(join(out, p)), `missing ${p}`);
  assert.ok(!existsSync(join(out, "pack/madinah15/qalun")), "the download-test rāwī is not stored");
  assert.ok(!existsSync(join(out, "marker")), "the old folder was not replaced");
  assert.match(readFileSync(join(out, "index.html"), "utf8"), /<script src="\/spike\/probe.js"><\/script>\s*<script type="module"/);
  const cut = JSON.parse(readFileSync(join(out, "site.json"), "utf8"));
  assert.deepEqual(Object.keys(cut.packs.bundles), ["hafs", "warsh"]);
  assert.equal(m.downloadTest.rawi, "qalun");
  assert.equal(m.downloadTest.files[0].sha256, sha(readFileSync(join(out, "pack/madinah15/hafs/p001-008.json")).toString().replace(/hafs/, "qalun")));
});

test("a missing pack bundle (the site answers with its index.html) fails", () =>
  fails((f) => { delete f["/pack/madinah15/warsh/p001-008.json"]; }, /pack\/madinah15\/warsh\/p001-008\.json: missing on the site/));
test("a corrupt pack bundle fails", () =>
  fails((f) => { f["/pack/madinah15/hafs/p001-008.json"][1] = '{"rawi": "hafs", "pages": {'; }, /p001-008\.json: not valid JSON/));
test("a bundle whose pages differ from site.json fails", () =>
  fails((f) => { const b = JSON.parse(f["/pack/madinah15/hafs/p001-008.json"][1]); delete b.pages[8]; f["/pack/madinah15/hafs/p001-008.json"][1] = JSON.stringify(b); }, /pages 1,2,3,4,5,6,7, site\.json says 1-8/));
test("a page view of another page fails", () =>
  fails((f) => { f["/page/madinah15/hafs_p009.json"][1] = JSON.stringify({ rawi: "hafs", page: 10, lines: [] }); }, /expected hafs page 9/));
test("a missing page view fails", () =>
  fails((f) => { delete f["/page/madinah15/warsh_p009.json"]; }, /warsh_p009\.json: missing/));
test("a wasm file without the WebAssembly magic fails", () =>
  fails((f) => { f["/assets/harfbuzz-DDDDDDDD.wasm"][1] = Buffer.from("not wasm"); }, /not a WebAssembly module/));
test("a JS chunk the entry imports that is missing fails", () =>
  fails((f) => { delete f["/assets/dist-CCCCCCCC.js"]; }, /dist-CCCCCCCC\.js: missing/));
test("a font whose sha256 differs from the one the JS expects fails", () =>
  fails((f) => { f["/hb-madina.otf"][1] = Buffer.concat([FONT, Buffer.from([1])]); }, /hb-madina\.otf: sha256 .* the JS expects/));
test("a font without its licence fails", () =>
  fails((f) => { delete f["/hb-madina.otf.LICENSE.txt"]; }, /LICENSE\.txt: missing/));
test("site.json with a placeholder this script does not know fails", () =>
  fails((f) => { const s = JSON.parse(f["/site.json"][1]); s.packs.file = "pack/v6/{layout}/{rawi}/{bundle}.json"; f["/site.json"][1] = JSON.stringify(s); }, /placeholder \{layout\}/));
test("site.json without the fields the script reads fails", () =>
  fails((f) => { const s = JSON.parse(f["/site.json"][1]); delete s.views; f["/site.json"][1] = JSON.stringify(s); }, /changed shape/));
test("an unknown rāwī fails", async () => {
  const { files } = fakeSite();
  const s = await serve(files);
  try {
    await assert.rejects(mirror({ site: s.url, ruwat: ["nobody"], out: join(mkdtempSync(join(tmpdir(), "spike-out-")), "www"), harness, capacitorJs: capJs, log: () => {} }), /unknown rāwī nobody/);
  } finally { s.close(); }
});
test("a site whose / is not the app fails", () =>
  fails((f) => { f["/"] = ["text/html", "<!doctype html><p>maintenance</p>"]; }, /no <script type=module>/));

test.after(() => rmSync(harness, { recursive: true, force: true }));
