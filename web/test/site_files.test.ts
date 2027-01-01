/** The site's own files (scripts/site_files.ts): the 404 page, the cache headers, the build stamp; and, once
 *  `npm run assets` has run, that the published tree carries them. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { MARK } from "../src/mark.ts";
import { appSiteProblems, assetHeaders, baseOf, buildStamp, juzProblems, layoutCredit, LAYOUTS, notFoundPage, securityHeaders, siteLayout, STAMP_INPUTS } from "../scripts/site_files.ts";
import { dataHeaders } from "../scripts/data_tree.ts";
import { publishedIndex } from "../scripts/node.ts";

const pub = (f: string) => fileURLToPath(new URL(`../public/${f}`, import.meta.url));
const built = publishedIndex() ? false : "web/public/ not built: npm run assets";

test("the 404 page is a plain page with no script, in both languages, with a way to the front page and to the muṣḥaf", () => {
  const html = notFoundPage();
  assert.match(html, /<h1>Not found<\/h1>/);
  assert.match(html, /<div lang="ar" dir="rtl">\s*<h2>/);
  assert.ok(!/<script/i.test(html), "no script");
  assert.ok(!html.includes("/src/") && !html.includes("/assets/"), "it does not load the app");
  assert.deepEqual([...html.matchAll(/<a [^>]*href="([^"]*)"/g)].map((m) => m[1]), ["/read/", "/?home", "/read/", "/ar/"]);
  assert.ok(html.includes(`d="${MARK}"`), "the mark");
  // the web build gives it the site's face, and nothing else of the build
  assert.deepEqual(notFoundPage("/assets/commissioner-0a1b.woff2").match(/\/assets\/[^"]+/g), ["/assets/commissioner-0a1b.woff2"]);
  // its colours are those of tokens.css, by day and by night
  const tokens = readFileSync(fileURLToPath(new URL("../src/tokens.css", import.meta.url)), "utf8");
  const block = (css: string, from: string) => Object.fromEntries([...css.slice(css.indexOf(from)).split("}")[0].matchAll(/--([\w-]+):\s*(#[0-9A-Fa-f]{6})/g)].map((m) => [m[1], m[2].toLowerCase()]));
  const day = block(tokens, ":root {"), night = { ...day, ...block(tokens, ":root[data-theme=night] {") };
  const off = (page: string) => [[block(page, ":root{"), day], [block(page.slice(page.indexOf("prefers-color-scheme:dark")), ":root{"), night]]
    .flatMap(([said, want]) => Object.entries(said).filter(([k, v]) => want[k] !== v).map(([k, v]) => `${k} ${v}`));
  assert.deepEqual(off(html), []);
  assert.deepEqual(Object.keys(block(html, ":root{")), ["ink", "mute", "line", "page", "on", "madder"]);
  assert.deepEqual(off(html.replace("--madder:#7d1128", "--madder:#7d1129")), ["madder #7d1129"], "broken input");
});

test("the headers keep what is named by its content for good: Vite's assets and the font", () => {
  const h = assetHeaders();
  assert.match(h, /^\/assets\/\*\n {2}Cache-Control: public, max-age=31536000, immutable\n/m);
  assert.match(h, /\/hb-madina\.otf\n {2}Cache-Control: public, max-age=31536000, immutable/);
  assert.match(h, /\/indopak\.otf\n {2}Cache-Control: public, max-age=31536000, immutable/);
  // a page, the index and site.json are in none of the rules: they stay revalidated
  for (const never of ["/index.html", "index.json", "site.json", "404.html"]) assert.ok(!h.includes(never), never);
  assert.ok(!/^\/\*$/m.test(h), "no rule for everything");
  // the landing page's pictures, by their two kinds: a rule over the folder would keep pictures.json for good too
  for (const kind of ["svg", "png"]) assert.match(h, new RegExp(`^/landing/\\*\\.${kind}\n {2}Cache-Control: public, max-age=31536000, immutable`, "m"));
  assert.ok(!/^\/landing\/\*$/m.test(h));
});

test("a layout's entry: its pages from the built index, its lines from its data file", () => {
  const lines = (n: number) => Array.from({ length: n }, () => ({}));
  const file = { layout: "indopak13", pages: [{ page: 2, lines: lines(8) }, { page: 3, lines: lines(13) }, { page: 4, lines: lines(13) }] };
  const bundles = { "hafs/p001-008": { pages: [2, 3] }, "warsh/p001-008": { pages: [2, 3, 4] } };
  assert.deepEqual(siteLayout("indopak13", bundles, file), { id: "indopak13", base: "/indopak13", first: 2, last: 4, rows: 13 });
  assert.equal(baseOf("madinah15"), "", "the first layout's files stay at the root");
  // broken inputs: another layout's data file; packs that lack a page of the file, at either end
  assert.throws(() => siteLayout("madinah15", bundles, file), /is the layout indopak13/);
  assert.throws(() => siteLayout("indopak13", { a: { pages: [2, 3] } }, file), /are pages 2-3, data\/layout\/indopak13\.json has 2-4/);
  assert.throws(() => siteLayout("indopak13", { a: { pages: [3, 4] } }, file), /are pages 3-4/);
  // the layouts' own data
  for (const id of LAYOUTS) {
    const data = JSON.parse(readFileSync(fileURLToPath(new URL(`../../data/layout/${id}.json`, import.meta.url)), "utf8"));
    assert.equal(data.layout, id);
  }
});

test("the 16 lines credit QUL's data, whose licence asks it; a draft that lacks a part of the credit is refused", () => {
  const file = (id: string) => JSON.parse(readFileSync(fileURLToPath(new URL(`../../data/layout/${id}.json`, import.meta.url)), "utf8"));
  const credit = layoutCredit(file("indopak16"))!;
  for (const x of ["Quranic Universal Library", "https://qul.tarteel.ai/", "CC BY 4.0", "creativecommons.org/licenses/by/4.0", "Changed: "]) assert.ok(credit.includes(x), x);
  assert.deepEqual([layoutCredit(file("madinah15")), layoutCredit(file("indopak13"))], [null, null]);
  for (const k of ["what", "by", "address", "licence", "changed"]) {
    const broken = file("indopak16");
    delete broken.source.first_draft[k];
    assert.throws(() => layoutCredit(broken), new RegExp(`the first draft has no ${k}`));
  }
});

test("the juzʾ per page: from the layout's first page to its last, 1 to 30, none before", () => {
  const juz = [null, ...Array.from({ length: 30 }, (_, i) => i + 1)];   // pages 2-31
  assert.deepEqual(juzProblems(juz, 2, 31), []);
  assert.deepEqual(juzProblems(juz.slice(1), 1, 30), []);
  const broken = (at: number, v: unknown) => { const j: unknown[] = [...juz]; j[at] = v; return juzProblems(j, 2, 31); };
  assert.notDeepEqual(broken(0, 1), [], "a page the layout has not");
  assert.notDeepEqual(broken(5, null), [], "a page with no juzʾ");
  assert.notDeepEqual(broken(5, 4), [], "a step back");
  assert.notDeepEqual(broken(5, 8), [], "a gap");
  assert.notDeepEqual(broken(30, 29), [], "not ending at 30");
  assert.notDeepEqual(juzProblems(juz.slice(0, 30), 2, 31), [], "a page short");
  assert.notDeepEqual(juzProblems([null, ...juz.slice(2)], 2, 30), [], "not beginning at 1");
  const hole = [...juz];
  delete hole[7];
  assert.notDeepEqual(juzProblems(hole, 2, 31), [], "a hole");
});

test("the app is built of a site.json for each layout, which names it and lists them all", () => {
  const layouts = LAYOUTS.map((id) => ({ id, base: baseOf(id), first: 1, last: 2, rows: 3 }));
  const [a, b, c] = LAYOUTS, whole = () => Object.fromEntries(LAYOUTS.map((id) => [id, { layout: id as string, layouts }]));
  assert.deepEqual(appSiteProblems(whole()), []);
  const wrong = (change: (s: Record<string, any>) => void) => { const s: Record<string, any> = whole(); change(s); return appSiteProblems(s).join("; "); };
  assert.match(wrong((s) => { s[b] = null; }), /indopak13\/site\.json is missing/);
  assert.match(wrong((s) => { s[b].layout = a; }), /is of the layout madinah15, not indopak13/);
  assert.match(wrong((s) => { s[a].layouts = [layouts[0]]; }), /\.\/site\.json lists madinah15@, not/);   // the app as it was, with no 13 lines
  assert.match(wrong((s) => { s[c] = null; }), /indopak16\/site\.json is missing/);
  assert.match(wrong((s) => { delete s[a].layouts; }), /lists no layout/);
});

test("the build stamp: the commit, the day, and a flag for uncommitted inputs", () => {
  const day = new Date("2026-12-17T23:59:59Z");
  const git = (dirty: string, ok = 0) => (a: string[]) => a[0] === "rev-parse" ? { status: ok, stdout: ok ? "" : "3b9d29f0aa\n" } : { status: 0, stdout: dirty };
  assert.deepEqual(buildStamp("/r", git(""), day), { commit: "3b9d29f0aa", date: "2026-12-17" });
  assert.deepEqual(buildStamp("/r", git(" M web/src/reader.ts\n"), day), { commit: "3b9d29f0aa", date: "2026-12-17", dirty: true });
  assert.equal(buildStamp("/r", git("", 128), day).commit, "unknown", "outside a git checkout");
  // only the inputs of the published reading count: a doc edit does not make the build dirty (the runner is asked about them alone)
  let asked: string[] = [];
  buildStamp("/r", (a) => { asked = a; return { status: 0, stdout: "" }; }, day);
  assert.deepEqual(asked.slice(asked.indexOf("--") + 1), STAMP_INPUTS);
  assert.ok(!STAMP_INPUTS.includes("docs") && STAMP_INPUTS.includes("data"));
  // both pages of the site
  assert.ok(STAMP_INPUTS.includes("web/index.html") && STAMP_INPUTS.includes("web/landing.html") && STAMP_INPUTS.includes("web/about.html") && STAMP_INPUTS.includes("web/privacy.html"));
});

test("published (npm run assets): the index carries its build, and the site has a 404.html and the headers", { skip: built }, () => {
  const idx = publishedIndex()!;
  assert.match(idx.build?.commit ?? "", /^([0-9a-f]{10}|unknown)$/, "the index of the readings names its commit");
  assert.match(idx.build?.date ?? "", /^\d{4}-\d{2}-\d{2}$/);
  assert.equal(readFileSync(pub("404.html"), "utf8"), notFoundPage());
  for (const h of [assetHeaders(), dataHeaders()]) assert.ok(readFileSync(pub("_headers"), "utf8").includes(h), h);
});

test("published (npm run assets): a site.json a layout, each listing all", { skip: built }, () => {
  const sites = LAYOUTS.map((id) => JSON.parse(readFileSync(pub(`${baseOf(id).slice(1)}/site.json`), "utf8")));
  assert.deepEqual(sites.map((s) => s.layout), [...LAYOUTS]);
  for (const s of sites) assert.deepEqual(s.layouts, sites[0].layouts, s.layout);
  assert.deepEqual(sites[0].layouts, [{ id: "madinah15", base: "", first: 1, last: 604, rows: 15 }, { id: "indopak13", base: "/indopak13", first: 2, last: 848, rows: 13 }, { id: "indopak16", base: "/indopak16", first: 2, last: 549, rows: 16 }, { id: "indopak15", base: "/indopak15", first: 2, last: 611, rows: 15 }]);
  for (const [i, s] of sites.entries()) {
    const { first, last, base } = sites[0].layouts[i];
    assert.equal(s.surahs.length, 114, s.layout);
    if (s.juz) assert.deepEqual(juzProblems(s.juz, first, last), [], s.layout);
    for (const a of Object.values(s.ayat) as { file: string }[]) assert.ok(existsSync(pub(`${base.slice(1)}/${a.file}`)), `${s.layout} ${a.file}`);
  }
  for (const f of ["indopak.otf", "indopak.otf.LICENSE.txt"]) assert.ok(existsSync(pub(f)), f);
});

/** What is wrong with who may read an answer from another site: `_headers` read as Cloudflare Pages reads it, rules in the
 *  order written, starting from its own `Access-Control-Allow-Origin: *`; `!` takes it away. */
function originProblems(headers: string): string[] {
  const rules = headers.split(/\n(?=\S)/).map((block) => block.split("\n"));
  const allowed = (path: string) => rules.reduce((got, [pattern, ...lines]) => {
    if (!new RegExp(`^${pattern.replace(/\./g, "\\.").replace(/\*/g, ".*")}$`).test(path)) return got;
    return lines.reduce((g, l) => (l.trim() === "! Access-Control-Allow-Origin" ? false : /^\s+Access-Control-Allow-Origin: \*$/.test(l) ? true : g), got);
  }, true);
  const apps = ["/data/v6/index.json", "/data/v6/text/00.0123456789abcdef.json", "/data/v6-ways/index.json"];
  return [...apps.filter((p) => !allowed(p)).map((p) => `an app cannot read ${p}`),
    ...["/", "/read/", "/ar/about/", "/decisions/", "/site.json", "/pack/v5/index.json"].filter(allowed).map((p) => `any site can read ${p}`)];
}

test("only where the apps fetch may another site read an answer", () => {
  const headers = securityHeaders([]);
  assert.deepEqual(originProblems(headers), []);
  const from = headers.indexOf("/data/*"), apps = headers.slice(from), all = headers.slice(0, from);
  assert.equal(originProblems(all).length, 3, "without the rules for the apps");
  assert.equal(originProblems(apps + all).length, 3, "the rules before what takes the header away");
  assert.equal(originProblems(headers.replace("  ! Access-Control-Allow-Origin\n", "")).length, 6, "nothing taken away");
  assert.deepEqual(originProblems(`${headers}/pack/*\n  Access-Control-Allow-Origin: *\n`), ["any site can read /pack/v5/index.json"], "a path no app asks for");
});

/** What a page, stylesheet or script names that the policy above would refuse: a data: URL, or a file of another origin
 *  taken as a style, a font, a picture or a script (a link a person follows is not fetched by the page). */
function refusedSources(text: string): string[] {
  const other = `["']?(?:https?:)?//`;
  const forms = [
    /\bdata:(?:[a-z]+\/[\w.+-]+)?[;,][^"')\s]{0,30}/giu,
    new RegExp(`(?:url\\(|@import)\\s*${other}[^"')\\s]*`, "giu"),
    new RegExp(`<(?:script|img|source|iframe|video|audio)\\b[^>]*\\ssrc=${other}[^"'\\s>]*`, "giu"),
    new RegExp(`<link\\b(?=[^>]*\\brel=["'](?:stylesheet|preload|modulepreload|icon|apple-touch-icon|manifest)["'])[^>]*\\bhref=${other}[^"'\\s>]*`, "giu"),
  ];
  return forms.flatMap((f) => text.match(f) ?? []);
}

test("no page, style or script names a source the site's policy refuses", () => {
  assert.match(securityHeaders([]), /Content-Security-Policy: default-src 'self'; script-src/);
  assert.ok(!/img-src|font-src/.test(securityHeaders([])), "pictures and fonts go by default-src");
  const web = fileURLToPath(new URL("..", import.meta.url));
  const files = [...readdirSync(web).filter((f) => f.endsWith(".html")), ...readdirSync(`${web}src`, { recursive: true, encoding: "utf8" }).filter((f) => /\.(css|ts|html)$/.test(f)).map((f) => `src/${f}`)];
  assert.ok(files.includes("index.html") && files.includes("src/app.css") && files.length > 50, String(files.length));
  assert.deepEqual(files.flatMap((f) => refusedSources(readFileSync(web + f, "utf8")).map((m) => `${f}: ${m}`)), []);
  // broken inputs: the search field's cross as it was, and what else the policy refuses
  assert.equal(refusedSources(`mask: url("data:image/svg+xml,%3Csvg xmlns='x'%3E") center;`).length, 1);
  for (const bad of [`@import "https://fonts.example/x.css";`, `src: url(//fonts.example/a.woff2)`, `<img alt="" src="https://example.com/a.png">`, `<link rel="stylesheet" href="https://example.com/a.css">`])
    assert.equal(refusedSources(bad).length, 1, bad);
  for (const fine of [`<a href="https://archive.org/x">`, `<link rel="canonical" href="https://wujuh.app/">`, `writeFile({ data: text })`, `url("./fonts/amiri.woff2")`])
    assert.deepEqual(refusedSources(fine), [], fine);
});
