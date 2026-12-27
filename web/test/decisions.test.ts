/** The page /decisions/ (web/decisions.html, scripts/decisions_html.ts): it holds every entry and reads with JavaScript
 *  off, its words are the readings it is given, no page leads to it, no search engine is to list it, the app has it not,
 *  and finding a place works (src/decisions.ts). The words the tests give it are taken from the published packs. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { counted, fold, matches, type Sought } from "../src/decisions.ts";
import { route, shellOf } from "../src/sw.ts";
import { appLink, dataPath, fillDecisions, ordinal, printName, readData, readerNames, ruwat, type Data, type Entry } from "../scripts/decisions_html.ts";
import { unlistedHeaders } from "../scripts/site_files.ts";
import { contrast } from "../src/night.ts";
import { PUBLISHED_PACKS, publishedIndex, REPO } from "../scripts/node.ts";

const read = (f: string) => readFileSync(join(REPO, "web", f), "utf8");
const template = read("decisions.html");
const unbuilt = publishedIndex() ? false : "web/public/ not built: npm run assets";
const noData = unbuilt || (existsSync(dataPath()) ? false : "build/reconciled not built: python3 -m render.reconciled_data build");

test("no page of the site leads to it, and search engines are asked not to list it", () => {
  const src = readdirSync(join(REPO, "web/src")).filter((f) => f.endsWith(".ts") && !f.startsWith("decisions")).map((f) => `src/${f}`);
  const linking = (files: [string, string][]) => files.filter(([, text]) => /["'`(=]\/decisions\b/.test(text)).map(([f]) => f);
  const pages = ["index.html", "landing.html", ...src].map((f): [string, string] => [f, read(f)]);
  assert.deepEqual(linking(pages), []);
  assert.deepEqual(linking([["landing.html", `${read("landing.html")}<a href="/decisions/">x</a>`]]), ["landing.html"], "broken input");
  const unlisted = (html: string, headers: string, assets: string) => [
    ...(/<meta name="robots" content="noindex">/.test(html) ? [] : ["meta"]),
    ...(/^\/decisions\/\*\n {2}X-Robots-Tag: noindex$/m.test(headers) ? [] : ["header"]),
    ...(/writeFileSync\(join\(pub, "_headers"\).*\bunlistedHeaders\(\)/.test(assets) ? [] : ["not published"]),
  ];
  const assets = read("scripts/assets.mjs");
  assert.deepEqual(unlisted(template, unlistedHeaders(), assets), []);
  assert.deepEqual(unlisted(template.replace("noindex", "index"), "", assets.replace("unlistedHeaders() + ", "")), ["meta", "header", "not published"], "broken input");
});

test("the service worker leaves it to the network: never another page in its place with no connection", () => {
  const origin = "https://site.test";
  const answered = (how: typeof route) => ["/decisions/", "/decisions", "/decisions/index.html"]
    .filter((p) => how({ url: origin + p, method: "GET", mode: "navigate" }, origin) !== "pass");
  assert.deepEqual(answered(route), []);
  assert.deepEqual(answered(() => "page"), ["/decisions/", "/decisions", "/decisions/index.html"], "broken input: a worker that answers every page");
  const installed = shellOf(["index.html", "read/index.html", "decisions/index.html"], null);
  assert.deepEqual(installed, ["/", "/read/"], "it is no part of what is installed");
});

/** A word of Ḥafṣ's first page, as the packs have it. */
function fixture(): Data {
  const file = publishedIndex()!.bundles["hafs/p001-008"].file;
  const pack = JSON.parse(readFileSync(join(PUBLISHED_PACKS, file), "utf8")).pages["1"];
  const word = pack.view.lines.flatMap((l: any) => l.items ?? []).find((it: any) => it.t === "word" && it.slot === "1:1:2");
  const at = { slot: "1:1:2", surah: 1, ayah: 1, name: "Al-Fātiḥah" };
  const entry: Entry = {
    id: "one", group: "g", title: "A <title> & its words", readers: ["hafs"], places: [at, { ...at, slot: "1:1:3" }], question: "Which?",
    sources: [{ kind: "book", ref: "wafi", pages: "12-13", says: "Says." }, { kind: "print", ref: "kfgqpc", says: "Prints." }],
    reading: "This.", why: "Because.", ruled: "2026-12-05", words: [{ ...at, rawi: "hafs", stop: false, ways: [{ text: word.text }] }],
  };
  return {
    schema: 1, rules: [{ title: "A rule", text: "Its text." }], groups: [{ id: "g", title: "A group", lead: "A lead." }, { id: "empty", title: "No entries" }],
    entries: [entry, { ...entry, id: "two", readers: "all", places: [], words: [] }],
    books: [{ slug: "wafi", title: "al-Wāfī", author: "al-Qāḍī" }], others: [{ name: "al-Nashr", edition: "a printing" }],
  };
}

/** What a reader with JavaScript off is given: the page without its scripts. */
const plain = (html: string) => html.replace(/<script[\s\S]*?<\/script>/g, "");
/** What the filled page lacks of its data. */
function lacks(html: string, d: Data): string[] {
  const page = plain(html);
  return [
    ...d.entries.filter((e) => !page.includes(`<article class="entry" id="${e.id}"`)).map((e) => `entry ${e.id}`),
    ...d.entries.flatMap((e) => e.words).flatMap((w) => w.ways).filter((w) => !page.includes(`aria-label="${w.text}"`)).map((w) => `word ${w.text}`),
    ...d.books.filter((b) => !page.includes(b.title)).map((b) => `book ${b.slug}`),
    ...(/\{\{\w+\}\}/.test(page) ? ["a place left open"] : []),
  ];
}

test("the page holds every entry and reads whole with JavaScript off", { skip: unbuilt }, async () => {
  const d = fixture(), html = await fillDecisions(template, d);
  assert.deepEqual(lacks(html, d), []);
  const page = plain(html);
  assert.ok(page.includes("A &lt;title&gt; &amp; its words") && !page.includes("A <title>"), "the data's text is escaped");
  assert.ok(page.includes(`href="${appLink("hafs", "1:1:2").replace(/&/g, "&amp;")}"`), "a way into the app");
  assert.ok(page.includes('<a href="#one">') && page.includes('data-id="one" hidden'), "its own address; the button waits for the script");
  assert.ok(page.includes('class="find js-only"'), "the filters wait for the script");
  assert.ok(!page.includes("No entries"), "a group with nothing in it is not listed");
  assert.ok(page.includes("King Fahd") && page.includes("Decided 5 December 2026") && page.includes("a printing"));
  assert.deepEqual(lacks(html.replace('id="two"', 'id="too"'), d), ["entry two"], "broken input");
  await assert.rejects(fillDecisions(`${template}{{nothing}}`, d), /nothing fills/);
  await assert.rejects(fillDecisions(template, { ...d, books: [] }), /no book `wafi`/);
});

test("a word that is not drawn as its reading fails the build", { skip: unbuilt }, async () => {
  const d = fixture();
  d.entries[0].words[0].ways = [{ text: d.entries[0].words[0].ways[0].text.slice(0, -2) }];
  await assert.rejects(fillDecisions(template, d), /the words are not the readings[\s\S]*hafs at 1:1:2/);
});

test("the whole of data/reconciled.yaml makes a light page", { skip: noData }, async () => {
  const d = readData(), html = await fillDecisions(template, d);
  assert.deepEqual(lacks(html, d), []);
  const light = (s: string) => Buffer.byteLength(s) < 1_500_000;
  assert.ok(light(html), `${Buffer.byteLength(html)} bytes`);
  assert.ok(!light(html + " ".repeat(1_500_000)), "broken input");
});

test("data of another shape is not read", () => {
  assert.throws(() => readData(join(REPO, "web/package.json")), /schema/);
  assert.throws(() => readData(join(REPO, "web/no such file")), /render\.reconciled_data build/);
});

test("finding a place: by reader, by sūrah, by words", () => {
  const e = { readers: "warsh qalun", surahs: "2 24", find: fold("Two hamzahs Al-Baqarah 2:31 Nāfiʿ Warsh Qālūn ورش") };
  const found = (s: Partial<Sought>, kept = e) => matches(kept, { reader: "", surah: "", text: "", ...s });
  for (const s of [{}, { reader: "warsh" }, { surah: "24" }, { text: "baqarah nafi" }, { text: "Al-Baqarah 2:31" }, { text: "قالو" }, { text: "وَرْش" }])
    assert.equal(found(s), !("text" in s && s.text === "قالو"), JSON.stringify(s));
  for (const s of [{ reader: "hafs" }, { surah: "4" }, { text: "baqarah hafs" }]) assert.equal(found(s), false, JSON.stringify(s));
  assert.equal(found({ reader: "hafs" }, { ...e, readers: "all" }), true, "an entry of every reader is each one's");
  assert.equal(fold("قَالُون"), "قالون", "the letters stay, the vowels go");
  assert.deepEqual([counted(86, 86), counted(3, 86), counted(0, 86)], ["86 places", "3 of 86 places", "0 of 86 places"]);
});

test("names: a qāriʾ for both his rāwīs, a print, an ordinal", () => {
  const of = ruwat();
  assert.deepEqual(readerNames(["khalaf_an_hamzah", "khallad", "hisham"], of), [of.get("khallad")!.qariEn, of.get("hisham")!.label]);
  assert.deepEqual(readerNames(["khalaf_an_hamzah"], of), [of.get("khalaf_an_hamzah")!.full], "Khalaf of Ḥamzah is told from the tenth");
  assert.deepEqual(readerNames("all", of), ["All readers"]);
  assert.throws(() => readerNames(["nobody"], of), /nobody/);
  assert.throws(() => printName("nobody"), /nobody/);
  assert.deepEqual([ordinal(0), ordinal(11), ordinal(12)], ["First", "Twelfth", "13th"]);
});

/** The colours a style names by itself; the page's come from tokens.css. */
const ownColours = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, "").match(/#[0-9a-f]{3,8}\b(?![\w-])(?=[^{}]*[;}])|\b(?:rgba?|hsla?)\(|:\s*(?:white|black|red|gr[ae]y)\b/gi) ?? [];
test("its colours are tokens.css's alone", () => {
  const css = read("src/decisions.css");
  assert.deepEqual(ownColours(css), []);
  assert.deepEqual(ownColours(`${css}\n.x { color: #7d1128; background: white }`), ["#7d1128", ": white"], "broken input");
});

test("the readers' names can be read by night: 4.5:1 on the page", () => {
  const css = read("src/decisions.css"), night = /:root\[data-theme=night\] \{([\s\S]*?)\}/.exec(read("src/tokens.css"))![1];
  const token = (name: string) => new RegExp(`--${name}: (#[0-9a-f]{6})`).exec(night)![1];
  const names = (sheet: string) => /:root\[data-theme=night\] \.who \{ color: var\(--(\w+)\)/.exec(sheet)?.[1] ?? /\.who \{ color: var\(--(\w+)\)/.exec(sheet)![1];
  assert.ok(contrast(token(names(css)), token("page")) >= 4.5);
  assert.ok(contrast(token(names(css.replace(/^:root\[data-theme=night\] \.who.*$/m, ""))), token("page")) < 4.5, "broken input");
});
