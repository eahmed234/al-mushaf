/** The pages of the site and their addresses: the landing page at /, the app at /read/, about it at /about/, the first and the last in
 *  Arabic under /ar/ and, unlisted, where the books differ at /decisions/. What comes to / for the app
 *  (an old link, a reader's stored place, an installed app) is sent on by web/landing.html's first script, which is run
 *  here as it is written; the build and the servers put each page at its address (vite.config.ts). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import viteConfig, { siteAddress } from "../vite.config.ts";
import { REPO } from "../scripts/node.ts";
import { withLayout } from "../src/edition.ts";
import { encodeHash } from "../src/options.ts";
import { ayahLink } from "../src/share.ts";
import { LANG_STORE, readLang, SITE_PAGES } from "../src/lang.ts";
import { readerSource } from "./reader_sources.ts";

const read = (f: string) => readFileSync(join(REPO, "web", f), "utf8");
const page = read("landing.html");
const script = page.match(/<script>\n([\s\S]*?)<\/script>/)![1];
/** The key the app keeps the reader's place under (src/reader.ts, src/reader/). */
const READER = readerSource().match(/const READER = "([^"]+)";/)![1];

interface Visit { stored?: boolean; standalone?: boolean; ios?: boolean; back?: boolean; noStorage?: boolean; lang?: string; device?: string[] }

/** Where `code`, run on the landing page at `url`, sends the visitor; null: it stays. */
function arrive(code: string, url: string, v: Visit = {}): string | null {
  let went: string | null = null;
  const { search, hash } = new URL(url, "https://site.test");
  const location = { search, hash, replace: (to: string) => { went = to; }, assign: (to: string) => { went = `a new history entry for ${to}`; } };
  const localStorage = { getItem: (k: string) => { if (v.noStorage) throw new Error("SecurityError"); return k === LANG_STORE ? v.lang ?? null : v.stored && k === READER ? "{}" : null; } };
  const matchMedia = (q: string) => ({ matches: !!v.standalone && q === "(display-mode: standalone)" });
  const performance = { getEntriesByType: (t: string) => (t === "navigation" ? [{ type: v.back ? "back_forward" : "navigate" }] : []) };
  new Function("location", "localStorage", "navigator", "matchMedia", "performance", "document", code)(
    location, localStorage, { languages: v.device ?? ["en-US"], ...(v.ios ? { standalone: true } : {}) }, matchMedia, performance, { documentElement: {} });
  return went;
}

const stored = { stored: true };
/** [what comes, the address, the visitor, where it goes] */
const VISITS: [string, string, Visit, string | null][] = [
  ["a first visit", "/", {}, null],
  ["a link with a rāwī and a page", "/#r=warsh&p=3", {}, "/read/#r=warsh&p=3"],
  ["a link with a page alone", "/#p=19", {}, "/read/#p=19"],
  ["a link with a layout", "/#r=hafs&p=4&l=indopak13", {}, "/read/#r=hafs&p=4&l=indopak13"],
  ["a shared āyah", "/#r=warsh&at=2:255:1&ay=1", {}, "/read/#r=warsh&at=2:255:1&ay=1"],
  ["a link with choices", "/#c=badal.tul", {}, "/read/#c=badal.tul"],
  ["the older ?rawi=", "/?rawi=hafs", {}, "/read/?rawi=hafs"],
  ["the older ?rawi= with its page", "/?rawi=hafs&page=5", {}, "/read/?rawi=hafs&page=5"],
  ["the older ?page=", "/?page=5", {}, "/read/?page=5"],
  ["?dev", "/?dev", {}, "/read/?dev"],
  ["?sw=1", "/?sw=1", {}, "/read/?sw=1"],
  ["query and hash together", "/?dev#r=warsh", {}, "/read/?dev#r=warsh"],
  ["the old /index.html", "/index.html#r=warsh&p=3", {}, "/read/#r=warsh&p=3"],
  ["a reader with a stored place", "/", stored, "/read/"],
  ["a reader with a stored place and a stranger's query", "/?utm_source=x", stored, "/read/?utm_source=x"],
  ["a stranger's query", "/?utm_source=x", {}, null],
  ["an installed app", "/", { standalone: true }, "/read/"],
  ["an installed app on an iPhone", "/", { ios: true }, "/read/"],
  ["?home with a stored place", "/?home", stored, null],
  ["?home in the installed app", "/?home", { standalone: true }, null],
  ["?home with a place in the link", "/?home#r=warsh&p=3", stored, null],
  ["a Back to the landing page", "/", { stored: true, back: true }, null],
  ["a Back to an old link's entry", "/#r=warsh&p=3", { back: true }, "/read/#r=warsh&p=3"],
  ["no storage", "/", { noStorage: true }, null],
  ["no storage, a link with a place", "/#r=warsh", { noStorage: true }, "/read/#r=warsh"],
  ["a device in Arabic", "/", { device: ["ar-EG", "en"] }, "/ar/"],
  ["a device in Arabic and a stranger's query", "/?utm_source=x", { device: ["ar"] }, "/ar/?utm_source=x"],
  ["Arabic second to a language the site has not", "/", { device: ["fr-FR", "ar"] }, "/ar/"],
  ["Arabic second to English", "/", { device: ["en-GB", "ar"] }, null],
  ["Arabic chosen on a device in English", "/", { lang: "ar" }, "/ar/"],
  ["English chosen on a device in Arabic", "/", { lang: "en", device: ["ar"] }, null],
  ["?home on a device in Arabic", "/?home", { device: ["ar"] }, null],
  ["a Back to it on a device in Arabic", "/", { device: ["ar"], back: true }, null],
  ["a reader with a stored place, in Arabic", "/", { stored: true, lang: "ar" }, "/read/"],
  ["a link with a place, in Arabic", "/#r=warsh&p=3", { device: ["ar"] }, "/read/#r=warsh&p=3"],
  ["no storage, in Arabic", "/", { noStorage: true, device: ["ar"] }, "/ar/"],
];
const faults = (code: string) => VISITS.flatMap(([what, url, v, to]) => {
  const got = arrive(code, url, v);
  return got === to ? [] : [`${what}: ${got}, not ${to}`];
});

test("every kind of old link, a stored place and an installed app go to /read/; the rest stay", () => {
  assert.deepEqual(faults(script), []);
  // broken: each part of the decision taken out or got wrong is caught
  const broken: [string, string][] = [
    ['query.has("home")', 'query.has("hme")'],
    ['address.hash.indexOf("=") >= 0', "false"],
    ['"rawi", ', ""], ['"page", ', ""], ['"dev", ', ""], [', "sw"', ""],
    ["al-mushaf:reader:v1", "al-mushaf:reader:v2"],
    ["navigator.standalone === true || ", ""],
    ["(display-mode: standalone)", "(display-mode: browser)"],
    ["wentBack || ", ""],
    ["address.hash.length > 1 || ", ""],
    ["location.replace(to)", "location.assign(to)"],
    ['"/read/" + address.search', '"/read/"'], ['"/ar/" + address.search', '"/ar/"'],
    ["address.search + address.hash;\n}\n/*", "address.search;\n}\n/*"],
    ["arabic && !wentBack", "arabic"], ["arabic && !wentBack", "!wentBack"], ["al-mushaf:lang:v1", "al-mushaf:lang:v2"],
    ['kept === "en" || ', ""], ["i < device.length", "i < 1 && i < device.length"], ["if (lang) return", 'if (lang && lang[1] === "ar") return'],
  ];
  for (const [from, to] of broken) {
    const worse = script.replace(from, to);
    assert.notEqual(worse, script, `nothing to break at ${from}`);
    // (an anchor of the page's own is the other list's: the next test)
    assert.ok(faults(worse).length || anchorFaults(worse).length, `not caught: ${from} → ${to}`);
  }
});

test("the first script and the app choose the language alike", () => {
  const chosen = (code: string) => new Function(`${code.slice(code.indexOf("function inArabic"), code.indexOf("(function () {"))} return inArabic;`)() as (kept: unknown, device: string[]) => boolean;
  const cases = [null, "en", "ar", "de"].flatMap((kept) => [[], ["en-US"], ["ar"], ["AR-eg"], ["arn", "en"], ["fr", "ar", "en"], ["ur", "en", "ar"], ["fr"]].map((d) => [kept, d] as const));
  const apart = (code: string) => cases.filter(([kept, d]) => chosen(code)(kept, [...d]) !== (readLang(kept, d) === "ar")).length;
  assert.equal(apart(script), 0);
  assert.ok(apart(script.replace("(en|ar)\\b", "(en|ar)")) > 0, "broken: arn taken for Arabic");
});

/** The landing page's own anchors are its own, for any visitor. */
const anchors = [...new Set([...page.matchAll(/ (?:href="#|id=")([\w-]+)"/g)].map((m) => m[1]))];
const anchorFaults = (code: string) => anchors.flatMap((a) => [{}, stored, { standalone: true }].flatMap((v) => {
  const got = arrive(code, `/#${a}`, v);
  return got === null ? [] : [`#${a} goes to ${got}`];
}));

test("the landing page's own anchors stay on it", () => {
  assert.ok(["top", "readers", "layouts"].every((a) => anchors.includes(a)), anchors.join(" "));
  assert.deepEqual(anchorFaults(script), []);
  assert.notDeepEqual(anchorFaults(script.replace('address.hash.indexOf("=") >= 0', "address.hash.length > 1")), []);
});

/** The reader's ways to the front page (web/index.html, src/web.ts): where one would not arrive for a reader with a stored
 *  place, and what the app, which has no such page, would show of them. */
function wayFaults(html: string, web: string, pages = SITE_PAGES): string[] {
  // (/ar/ has no first script: whoever is there stays; test/landing.test.ts)
  const stays = (to: string) => to === "/ar/" || new URL(to, "https://site.test").pathname === "/" && arrive(script, to, { stored: true, lang: "ar" }) === null;
  const ways = [...html.matchAll(/<a id="(goto-home)" href="([^"]+)"( hidden)?>/g)].map((m) => ({ id: m[1], to: m[2], hidden: !!m[3] }));
  const given = /\{ home, about \} = SITE_PAGES/.test(web) && web.includes("mark.href = home;");
  return [
    ...(ways.length === 1 && given && html.includes('<a id="home"><svg class="waw"') ? [] : ["not both are there"]),
    ...[...ways, ...(["en", "ar"] as const).map((l) => ({ id: "home", to: pages[l].home, hidden: true }))].flatMap((w) => [
      ...(stays(w.to) ? [] : [`${w.id} does not stay on the front page`]),
      ...(w.hidden ? [] : [`${w.id} shows in the app`]),
      ...(w.id === "home" || web.includes(`"${w.id}"`) ? [] : [`${w.id} is never shown`])]),
  ];
}
test("the reader's ways to the front page reach it, whoever has read before; the app has none", () => {
  const html = read("index.html"), web = read("src/web.ts");
  assert.deepEqual(wayFaults(html, web), []);
  assert.deepEqual(wayFaults(html, web, { ...SITE_PAGES, en: { ...SITE_PAGES.en, home: "/" } }), ["home does not stay on the front page"]);
  assert.deepEqual(wayFaults(html, web.replace("mark.href = home;", "")), ["not both are there"]);
  assert.deepEqual(wayFaults(html.replace('id="goto-home" href="/?home" hidden', 'id="goto-home" href="/"'), web), ["goto-home does not stay on the front page", "goto-home shows in the app"]);
  assert.deepEqual(wayFaults(html, web.replace('"goto-home", ', "")), ["goto-home is never shown"]);
});

test("every hash the app writes is taken to /read/", () => {
  const full = encodeHash({ rawi: "warsh", page: 3, choice: { badal: "tul" }, highlight: true, marks: false, fit: "natural", cmp: "qalun", ruku: true }, () => undefined);
  const hashes = [full, withLayout(full, "indopak16"), encodeHash({ choice: {}, cmp: "hafs" }, () => undefined), new URL(ayahLink("https://site.test", "warsh", "2:2:1")).hash];
  for (const h of hashes) assert.equal(arrive(script, `/${h}`), `/read/${h}`, h);
});

/** The redirect is before anything that is painted or waited for. */
const early = (html: string) => {
  const head = html.slice(0, html.indexOf("</head>")), at = head.indexOf("<script>\n");
  return at >= 0 && ["<link", '<script type="module"', "<style"].every((x) => !head.includes(x) || head.indexOf(x) > at);
};

test("the script is the first thing of the head: nothing is painted before it", () => {
  assert.ok(early(page));
  assert.ok(!early(page.replace("<script>\n", '<link rel="stylesheet" href="/src/landing.css">\n<script>\n')));
  assert.ok(!early(page.replace("<script>\n", "<script defer>\n")));
});

test("dev and preview answer /read as /read/; dev answers / with landing.html and /read/ with index.html", () => {
  const dev = (u: string) => siteAddress(u, true), preview = (u: string) => siteAddress(u, false);
  for (const at of [dev, preview]) {
    assert.deepEqual(at("/read"), { to: "/read/" });
    assert.deepEqual(at("/read?rawi=hafs"), { to: "/read/?rawi=hafs" });
    for (const u of ["/reader", "/read.html", "/assets/a.js", "/site.json"]) assert.equal(at(u), null, u);
  }
  assert.deepEqual(dev("/"), { as: "/landing.html" });
  assert.deepEqual(dev("/?home"), { as: "/landing.html?home" });
  assert.deepEqual(dev("/index.html"), { as: "/landing.html" });
  assert.deepEqual(dev("/read/?dev"), { as: "/index.html?dev" });
  assert.equal(dev("/index.html?html-proxy&index=0.css"), null, "Vite's own request for what index.html holds inline");
  for (const [p, source] of [["decisions", "decisions"], ["about", "about"], ["ar", "landing.ar"], ["ar/about", "about.ar"]]) {
    for (const at of [dev, preview]) assert.deepEqual(at(`/${p}`), { to: `/${p}/` });
    assert.deepEqual(dev(`/${p}/`), { as: `/${source}.html` });
  }
  // the built files are where they are asked for
  for (const u of ["/", "/read/", "/index.html", "/about/", "/ar/", "/ar/about/", "/decisions/"]) assert.equal(preview(u), null, u);
});

type Plugin = { name: string; generateBundle?: { handler(this: unknown, o: unknown, bundle: Record<string, { fileName: string }>): void } };
const config = (mode: string) => (viteConfig as (e: object) => { build: { rollupOptions?: { input: object } }; plugins: Plugin[] })({ command: "build", mode });

test("the site build writes each page to its address", () => {
  const plugin = config("production").plugins.find((p) => p.name === "al-mushaf-pages")!;
  const run = (bundle: Record<string, { fileName: string }>) => {
    plugin.generateBundle!.handler.call({ error: (m: string) => { throw new Error(m); } }, {}, bundle);
    return Object.fromEntries(Object.entries(bundle).map(([k, v]) => [k, v.fileName]));
  };
  const sources = () => ({ "index.html": { fileName: "index.html" }, "landing.html": { fileName: "landing.html" },
    "about.html": { fileName: "about.html" }, "landing.ar.html": { fileName: "landing.ar.html" }, "about.ar.html": { fileName: "about.ar.html" }, "privacy.html": { fileName: "privacy.html" },
    "privacy.ar.html": { fileName: "privacy.ar.html" }, "decisions.html": { fileName: "decisions.html" } });
  assert.deepEqual(run(sources()), { "index.html": "read/index.html", "landing.html": "index.html", "about.html": "about/index.html", "landing.ar.html": "ar/index.html", "about.ar.html": "ar/about/index.html", "privacy.html": "privacy/index.html", "privacy.ar.html": "ar/privacy/index.html", "decisions.html": "decisions/index.html" });
  const { "about.html": _, ...less } = sources();
  assert.throws(() => run(less), /not all its pages/);
});

test("the app build is the one page at its root, with nothing of the landing page", () => {
  const landing = (mode: string) => [...Object.keys(config(mode).build.rollupOptions?.input ?? {}).filter((k) => k !== "index"),
    ...config(mode).plugins.map((p) => p.name).filter((n) => ["al-mushaf-pages", "al-mushaf-landing", "al-mushaf-decisions", "al-mushaf-site"].includes(n))];
  assert.deepEqual(landing("app"), []);
  assert.deepEqual(landing("production"), ["landing", "about", "landing.ar", "about.ar", "privacy", "privacy.ar", "decisions", "al-mushaf-pages", "al-mushaf-landing", "al-mushaf-decisions", "al-mushaf-site"]);
});
