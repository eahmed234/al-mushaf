/** The site's own files (scripts/site_files.ts): the 404 page, the cache headers, the build stamp; and, once
 *  `npm run assets` has run, that the published tree carries them. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { assetHeaders, buildStamp, notFoundPage, STAMP_INPUTS } from "../scripts/site_files.ts";
import { cacheHeaders } from "../scripts/pack_contract.ts";
import { publishedIndex } from "../scripts/node.ts";

const pub = (f: string) => fileURLToPath(new URL(`../public/${f}`, import.meta.url));
const built = existsSync(pub("pack/v5/index.json")) ? false : "web/public/ not built: npm run assets";

test("the 404 page is a plain page with no script, so a missing path cannot start the app", () => {
  const html = notFoundPage();
  assert.match(html, /<h1>Not found<\/h1>/);
  assert.ok(!/<script/i.test(html), "no script");
  assert.ok(!html.includes("/src/") && !html.includes("/assets/"), "it does not load the app");
});

test("the headers keep what is named by its content for good: Vite's assets and the font", () => {
  const h = assetHeaders();
  assert.match(h, /^\/assets\/\*\n {2}Cache-Control: public, max-age=31536000, immutable\n/m);
  assert.match(h, /\/hb-madina\.otf\n {2}Cache-Control: public, max-age=31536000, immutable/);
  // a page, the index and site.json are in none of the rules: they stay revalidated
  for (const never of ["/index.html", "index.json", "site.json", "404.html"]) assert.ok(!h.includes(never), never);
  assert.ok(!/^\/\*$/m.test(h), "no rule for everything");
  assert.ok(cacheHeaders(5, "madinah15").includes("/pack/v5/madinah15/*"), "the pack rules are still its own");
});

test("the build stamp: the commit, the day, and a flag for uncommitted inputs", () => {
  const day = new Date("2026-12-17T23:59:59Z");
  const git = (dirty: string, ok = 0) => (a: string[]) => a[0] === "rev-parse" ? { status: ok, stdout: ok ? "" : "3b9d29f0aa\n" } : { status: 0, stdout: dirty };
  assert.deepEqual(buildStamp("/r", git(""), day), { commit: "3b9d29f0aa", date: "2026-12-17" });
  assert.deepEqual(buildStamp("/r", git(" M web/src/demo.ts\n"), day), { commit: "3b9d29f0aa", date: "2026-12-17", dirty: true });
  assert.equal(buildStamp("/r", git("", 128), day).commit, "unknown", "outside a git checkout");
  // only the inputs of the published reading count: a doc edit does not make the build dirty (the runner is asked about them alone)
  let asked: string[] = [];
  buildStamp("/r", (a) => { asked = a; return { status: 0, stdout: "" }; }, day);
  assert.deepEqual(asked.slice(asked.indexOf("--") + 1), STAMP_INPUTS);
  assert.ok(!STAMP_INPUTS.includes("docs") && STAMP_INPUTS.includes("data"));
});

test("published (npm run assets): the index carries its build, and the site has a 404.html and the asset headers", { skip: built }, () => {
  const idx = publishedIndex()!;
  assert.match(idx.build?.commit ?? "", /^([0-9a-f]{10}|unknown)$/, "the pack index names its commit");
  assert.match(idx.build?.date ?? "", /^\d{4}-\d{2}-\d{2}$/);
  assert.equal(readFileSync(pub("404.html"), "utf8"), notFoundPage());
  assert.ok(readFileSync(pub("_headers"), "utf8").includes(assetHeaders()));
});
