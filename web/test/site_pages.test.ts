/** What the site says about itself and asks of a browser: the tags of /read/, the pages a search engine is told of, the
 *  headers, what stands on /read/ before the first page, the room left for a tablet's bar, high contrast, and what a bundle
 *  and the app's credits carry. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import viteConfig, { licenceFiles, listed } from "../vite.config.ts";
import { APP_FIELDS, copyHeaders, pickFields, preloads, robots, scriptHashes, securityHeaders, sitemap } from "../scripts/site_files.ts";
import { appPageHtml } from "../scripts/landing_html.ts";
import { ANALYTICS } from "../scripts/landing_ar.ts";
import { REPO } from "../scripts/node.ts";
import { creditsHtml } from "../src/credits.ts";
import { useLang } from "../src/i18n.ts";
import { CONTACT, SITE } from "../src/name.ts";
import { readerSource } from "./reader_sources.ts";

const read = (f: string) => readFileSync(join(REPO, "web", f), "utf8");
const index = read("index.html");
const config = (mode: string) => (viteConfig as unknown as (e: object) => { plugins: any[] })({ command: "build", mode });
const plugin = (mode: string, name: string) => config(mode).plugins.find((p) => p.name === name);
/** The pictures' list, as scripts/landing.ts writes it, with no picture drawn. */
const picture = { src: "/landing/x.0123456789abcdef.svg", w: 10, h: 10, same: "" };
const manifest = { og: { src: "/landing/og.0123456789abcdef.png", w: 1200, h: 630 }, fatihah: {}, word: { warsh: picture, hafs: picture }, pages: { p: picture } };

/** What is wrong with the tags of /read/. */
function tagFaults(page: string): string[] {
  const tag = (name: string) => page.match(new RegExp(`<meta (?:property|name)="${name}" content="([^"]*)"`))?.[1];
  return [
    ...["description", "og:title", "og:description", "og:image:alt", "twitter:card"].filter((n) => !tag(n)).map((n) => `no ${n}`),
    ...(tag("og:image") === `${SITE}${manifest.og.src}` && tag("og:image:width") === "1200" && tag("og:image:height") === "630" ? [] : ["no picture"]),
    ...(tag("og:url") === `${SITE}/read/` && page.includes(`<link rel="canonical" href="${SITE}/read/">`) ? [] : ["the address is not said"]),
    ...(page.match(/\{\{[^}]*\}\}/g) ?? []),
  ];
}

test("/read/ has a description, its address and a link's preview; the app's page has none of them", () => {
  const page = appPageHtml(index, manifest as never);
  assert.deepEqual(tagFaults(page), []);
  assert.deepEqual(tagFaults(page.replace('rel="canonical"', 'rel="alternate"')), ["the address is not said"]);
  assert.throws(() => appPageHtml(index.replace("<!--preview-->", ""), manifest as never), /no <!--preview-->/);
  const app = plugin("app", "al-mushaf-app").transformIndexHtml.handler(index) as string;
  assert.doesNotMatch(app, /og:|twitter:|canonical|\{\{|<!--preview/);
  assert.match(app, /<title>Wujūh<\/title>/);
});

test("/read/ asks early for the font and the shaper, by the addresses the script asks them by", () => {
  const files = ["assets/reader-a1.js", "assets/harfbuzz-CO-dT_78.wasm", "index.html"];
  assert.deepEqual(preloads(files, "0123456789ab"), ["/hb-madina.otf?v=0123456789ab", "/assets/harfbuzz-CO-dT_78.wasm"]);
  assert.throws(() => preloads(["assets/reader-a1.js"], "0123456789ab"), /nothing to preload/);
  assert.throws(() => preloads(files, "none"), /nothing to preload/);
  assert.match(readerSource(), /fetchBytes\(`\/\$\{MADINA\.file\}\$\{typeof __FONT_V__ === "string" \? `\?v=\$\{__FONT_V__\}` : ""\}`/);
  // the web build's /read/ alone: not another page, and no plugin of the app build's adds them
  const hook = plugin("production", "al-mushaf-site").transformIndexHtml.handler;
  const bundle = Object.fromEntries(files.map((f) => [f, {}]));
  assert.equal(hook("", { filename: "/x/about.html", bundle }), undefined);
  assert.equal(plugin("app", "al-mushaf-site"), undefined);
});

test("the sitemap lists every public page in both languages, each by the address the page gives as its own", () => {
  const pages = listed();
  assert.deepEqual([...pages].sort(), ["/", "/about/", "/ar/", "/ar/about/", "/ar/privacy/", "/privacy/", "/read/"]);
  assert.deepEqual([...sitemap(pages).matchAll(/<loc>([^<]*)<\/loc>/g)].map((m) => m[1]), pages.map((p) => `${SITE}${p}`));
  assert.ok(!sitemap(pages).includes("decisions"));
  assert.match(robots(), new RegExp(`^Sitemap: ${SITE}/sitemap\\.xml$`, "m"));
  assert.doesNotMatch(robots(), /Disallow/);
});

/** The scripts written out in `page` that the policy of `headers` does not let run. */
const unhashed = (headers: string, page: string) => [...page.matchAll(/<script>([\s\S]*?)<\/script>/g)]
  .filter((m) => !headers.includes(`'sha256-${createHash("sha256").update(m[1]).digest("base64")}'`)).map((m) => m[1].trim().slice(0, 30));

test("every page's own script may run, and nothing else written into a page", () => {
  const pages = ["index.html", "landing.html", "decisions.html", "about.html", "privacy.html"].map(read);
  const headers = securityHeaders(pages.flatMap(scriptHashes));
  assert.equal(pages.flatMap(scriptHashes).length, 3, "the theme of /read/ and /decisions/, and / sending a reader on");
  for (const page of pages) assert.deepEqual(unhashed(headers, page), []);
  assert.deepEqual(unhashed(headers, "<script>alert(1)</script>"), ["alert(1)"], "broken input");
  const policy = headers.match(/Content-Security-Policy: (.*)/)![1];
  for (const d of ["default-src 'self'", "script-src 'self' 'wasm-unsafe-eval'", "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'none'"]) assert.ok(policy.includes(d), d);
  assert.doesNotMatch(policy, /script-src[^;]*'unsafe-(inline|eval)'/);
  assert.match(headers, /^\/\*\n/);
  for (const line of ["X-Frame-Options: DENY", "Cross-Origin-Opener-Policy: same-origin", "Permissions-Policy: "]) assert.ok(headers.includes(`\n  ${line}`), line);
  for (const used of ["screen-wake-lock=(self)", "clipboard-write=(self)", "camera=()", "geolocation=()"]) assert.ok(headers.includes(used), used);
  assert.doesNotMatch(headers, /web-share=\(\)/, "the share sheet stays the site's");
  assert.ok(headers.split("\n").every((l) => l.length < 2000), "Cloudflare takes lines under 2,000 characters");
  // a pattern in the pages that the policy would refuse: a handler written on an element
  const handlers = (page: string) => page.replace(/<script[\s\S]*?<\/script>/g, "").match(/<[^>]*\son[a-z]+="/g) ?? [];
  for (const page of pages) assert.deepEqual(handlers(page), []);
  assert.equal(handlers('<a onclick="x()">').length, 1, "broken input");
});

test("the copy at the project's own address is kept out of search by a header, the site is not", () => {
  const rules = copyHeaders("https://al-mushaf.pages.dev");
  assert.deepEqual(rules.match(/^https:.*$/gm), ["https://al-mushaf.pages.dev/*", "https://:version.al-mushaf.pages.dev/*"]);
  assert.equal(rules.match(/^ {2}X-Robots-Tag: noindex$/gm)!.length, 2);
  assert.ok(!rules.includes("wujuh.app"));
  assert.equal(rules, copyHeaders(), "the address the apps read from (src/store.ts)");
});

/** What is wrong with what stands on /read/ before the first page. */
function openingFaults(page: string): string[] {
  const main = page.match(/<main id="pages"[^>]*>([\s\S]*?)<\/main>/)?.[1] ?? "";
  return [
    ...(/<div id="opening" data-no-t>/.test(main) ? [] : ["nothing in the page's place"]),
    ...(/class="waw"/.test(main) && />Wujūh</.test(main) && />Opening…</.test(main) && /lang="ar" dir="rtl">/.test(main) ? [] : ["the mark, the name and the line in both languages"]),
    ...(/<noscript>[\s\S]*JavaScript[\s\S]*lang="ar"[\s\S]*<\/noscript>/.test(main) ? [] : ["without a script, in both languages"]),
    ...(page.includes("body[data-startup=failed] #opening { display: none; }") ? [] : ["it stays under the error"]),
    ...(/animation: opening [^;]* \.35s both;/.test(page) ? [] : ["it shows at once"]),
  ];
}

test("before the first page: the mark, the name and a line, unseen for the first moment", () => {
  assert.deepEqual(openingFaults(index), []);
  assert.deepEqual(openingFaults(index.replace('<div id="opening" data-no-t>', "<div>")), ["nothing in the page's place"]);
  assert.deepEqual(openingFaults(index.replace(".35s both", "both")), ["it shows at once"]);
  // the empty foot line waits for the reader's name, which is written before the first page is drawn
  assert.ok(index.includes("#foot:has(#foot-name:empty) { visibility: hidden; }"));
});

/** The rules of a stylesheet that apply at every width, and those inside each query. */
function byQuery(page: string): { all: string; query: (q: string) => string } {
  const css = page.slice(page.indexOf("<style>") + 7, page.indexOf("</style>")).replace(/\/\*[\s\S]*?\*\//g, "");
  const inside = new Map<string, string>();
  let all = "", i = 0;
  while (i < css.length) {
    const at = css.indexOf("@media", i);
    if (at < 0) { all += css.slice(i); break; }
    all += css.slice(i, at);
    let j = css.indexOf("{", at), depth = 1;
    const q = css.slice(at + 6, j).trim(), from = ++j;
    for (; depth; j++) depth += css[j] === "{" ? 1 : css[j] === "}" ? -1 : 0;
    inside.set(q, (inside.get(q) ?? "") + css.slice(from, j - 1));
    i = j;
  }
  return { all, query: (q) => inside.get(q) ?? "" };
}
const WIDE = "(min-width: 960.02px)";

/** Where a tablet's bar or cut corner would lie over the page or the column. */
function underBar(page: string): string[] {
  const { all, query } = byQuery(page), rule = (css: string, sel: string) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((m) => m[1].trim() === sel).map((m) => m[2]).join(" ");
  const column = rule(query(WIDE), "#margin");
  return [
    ...(/padding: env\(safe-area-inset-top\) env\(safe-area-inset-right\) 0 env\(safe-area-inset-left\)/.test(rule(all, ".reader")) ? [] : ["the page"]),
    ...(["top", "right", "bottom"].every((s) => column.includes(`safe-area-inset-${s}`)) ? [] : ["the column"]),
  ];
}

test("the page and the column keep clear of the bar at every width, not on a phone alone", () => {
  assert.deepEqual(underBar(index), []);
  assert.deepEqual(underBar(index.replace("padding: env(safe-area-inset-top) env(safe-area-inset-right) 0 env(safe-area-inset-left); }", "}")), ["the page"]);
  assert.deepEqual(underBar(index.replace(/#margin \{ width: calc[^}]*\}/, "")), ["the column"]);
});

/** A selector list with its `:is()` written out. */
function written(selectors: string): string[] {
  const parts: string[] = [];
  let depth = 0, from = 0;
  for (let i = 0; i <= selectors.length; i++) {
    const c = selectors[i];
    if (c === "(") depth++; else if (c === ")") depth--;
    else if ((c === "," && !depth) || c === undefined) { parts.push(selectors.slice(from, i).trim()); from = i + 1; }
  }
  return parts.flatMap((s) => {
    const m = /:is\(([^()]*)\)/.exec(s);
    return m ? m[1].split(",").flatMap((x) => written(s.slice(0, m.index) + x.trim() + s.slice(m.index + m[0].length))) : [s];
  });
}
/** What is chosen by its fill alone, and has no mark under forced colours, where the fill is taken away. */
function unmarked(css: string): string[] {
  const rules = (s: string) => [...s.matchAll(/([^{}]+)\{([^{}]*)\}/g)];
  const at = css.indexOf("@media (forced-colors: active)") >= 0 ? css.indexOf("@media (forced-colors: active)") : css.indexOf("@media (forced-colors:active)");
  if (at < 0) return ["no rule for forced colours"];
  const plain = css.replace(/\/\*[\s\S]*?\*\//g, ""), forced = css.slice(at).replace(/\/\*[\s\S]*?\*\//g, "").replace(/^[^{]*\{/, "");
  const marked = new Set(rules(forced).filter((m) => /(outline|border|text-decoration)/.test(m[2])).flatMap((m) => written(m[1])));
  return [...new Set(rules(plain.slice(plain.indexOf("<style>") + 1)).filter((m) => /background:\s*var\(--(ink|on-madder)\)/.test(m[2]))
    .flatMap((m) => written(m[1])).filter((s) => /\[aria-(checked|pressed|selected|current)=true\]/.test(s) && !/aria-disabled/.test(s)))]
    .filter((s) => !marked.has(s) && !marked.has(s.replace(/ \.t$/, "")));
}

test("under forced colours what is chosen is bordered, and the pages keep their paper", () => {
  const landing = read("src/landing.css");
  assert.deepEqual(unmarked(index), []);
  assert.deepEqual(unmarked(landing), []);
  assert.deepEqual(unmarked(index.replace(".tabs button[aria-selected=true], :is(.seg,", ":is(.seg,")), [".tabs button[aria-selected=true]"], "broken input");
  assert.deepEqual(unmarked(landing.replace(/@media \(forced-colors:active\)/, "@media print")), ["no rule for forced colours"]);
  // the letters' ink is kept, so their paper is too: on a phone and in free text nothing else draws it
  const paper = (css: string) => /\n {6}\.surface, body\.flow\.free \.surface \{ forced-color-adjust: none; background: var\(--page\); \}/.test(css);
  assert.ok(paper(index));
  assert.ok(!paper(index.replace("forced-color-adjust: none; background: var(--page);", "forced-color-adjust: none;")), "broken input");
  assert.ok(landing.includes(".paper,.ln,.app-p img,.sheet img,.wd img{forced-color-adjust:none"));
});

test("a bundle carries the fields of a layout's data that the app reads, not the notes of how it was made", () => {
  for (const [file, fields] of Object.entries(APP_FIELDS)) {
    const data = readFileSync(join(REPO, "data/layout", file), "utf8"), carried = pickFields(data, fields);
    assert.deepEqual(Object.keys(JSON.parse(carried)), [...fields], file);
    assert.doesNotMatch(carried, /github\.com|sha256|"about"/, file);
  }
  assert.match(readFileSync(join(REPO, "data/layout/pause_darussalam16.json"), "utf8"), /github\.com/, "broken input: the file as it is");
  assert.throws(() => pickFields("{}", ["words"]), /no words/);
  // what src/sajdahs.ts reads of its file
  assert.deepEqual([...new Set(read("src/sajdahs.ts").match(/\bdata\.\w+/g))].sort(), APP_FIELDS["sajdahs.json"].map((f) => `data.${f}`).sort());
  for (const mode of ["app", "production"]) {
    const hook = plugin(mode, "al-mushaf-fields").transform;
    assert.doesNotMatch(hook(readFileSync(join(REPO, "data/layout/pause_darussalam16.json"), "utf8"), "/r/data/layout/pause_darussalam16.json").code, /"source"/);
    assert.equal(hook("{}", "/r/data/readers.json"), null);
  }
});

test("the credits end with the privacy page and the address; the app's credit what only it carries", () => {
  const site = creditsHtml(false), app = creditsHtml(true);
  for (const html of [site, app]) assert.ok(html.includes(`href="mailto:${CONTACT}"`));
  assert.ok(site.includes('href="/privacy/"'));
  assert.ok(app.includes(`href="${SITE}/privacy/"`), "the app has no privacy page of its own");
  useLang("ar");
  try { assert.ok(creditsHtml(false).includes('href="/ar/privacy/"')); } finally { useLang("en"); }
  assert.ok(app.includes('data-licence="/licenses/android.txt"') && !site.includes("android.txt"));
  assert.ok(site.includes('data-licence="/indopak.otf.LICENSE.txt"'));
  assert.match(readFileSync(licenceFiles().get("licenses/android.txt")!, "utf8"), /Apache License[\s\S]*TERMS AND CONDITIONS/);
});

test("the address to write to is on the page about the muṣḥaf and the privacy page, kept from the host's rewriting", () => {
  for (const f of ["about.html", "privacy.html"]) assert.match(read(f), /<!--email_off--><a href="mailto:\{\{contact\}\}">\{\{contact\}\}<\/a><!--\/email_off-->/, f);
  // what is said of analytics and cookies is said in one place
  assert.match(read("privacy.html"), /<p>\{\{analytics\}\}<\/p>/);
  assert.match(ANALYTICS.en, /analytics[\s\S]*cookie/);
});

test("the manifest says what the app is", () => {
  const m = JSON.parse(read("icons/manifest.webmanifest")) as { description?: string };
  assert.ok((m.description?.length ?? 0) > 20);
});
