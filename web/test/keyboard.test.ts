/** The reader by keys and by a screen reader: the page's words as elements that can be gone to and pressed, one Tab stop
 *  for them and for each row of toggles, and, in the markup and the wiring, what keeps the focus and the names right.
 *  The markup and source checks are each shown the thing taken away, so that none passes on nothing. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { textLayer, textLayerHtml, wordMove } from "../src/a11y.ts";
import { restAt, rove, stepTo } from "../src/roving.ts";
import { loadView } from "../scripts/node.ts";
import { readerSource } from "./reader_sources.ts";

const read = (f: string) => readFileSync(new URL(`../${f}`, import.meta.url), "utf8");

test("each word of the page is an element of its own, by slot; one with choices is described, the others are not", () => {
  const parts = textLayer(loadView("warsh", 3));
  const slots = parts.flatMap((p) => (p.kind === "ayah" ? p.slots : []));
  const html = textLayerHtml(parts, { choices: new Set([slots[1]]), hint: "h1" });
  assert.deepEqual([...html.matchAll(/<span data-word="([^"]+)" tabindex="-1"/g)].map((m) => m[1]), slots);
  assert.deepEqual([...html.matchAll(/data-word="([^"]+)" tabindex="-1" aria-describedby="h1"/g)].map((m) => m[1]), [slots[1]]);
  // no role: the page read through is its words and nothing between them
  assert.ok(!html.includes("role="));
  // the text is the same as the plain layer's, which has no element for a word
  const plain = textLayerHtml(parts);
  assert.ok(!plain.includes("<span"));
  assert.equal(html.replace(/<\/?span[^>]*>/g, ""), plain);
});

// two lines of three words, the second line's set a little to the right
const WORDS = [{ line: 1, mid: 90 }, { line: 1, mid: 60 }, { line: 1, mid: 30 }, { line: 2, mid: 95 }, { line: 2, mid: 65 }, { line: 2, mid: 35 }];

test("the arrows go right to left among the words, and up and down to the nearest of the next line", () => {
  assert.equal(wordMove(WORDS, 0, "ArrowLeft"), 1);   // ← is the next word
  assert.equal(wordMove(WORDS, 1, "ArrowRight"), 0);
  assert.equal(wordMove(WORDS, 2, "ArrowLeft"), 3);   // on to the next line
  assert.equal(wordMove(WORDS, 1, "ArrowDown"), 4);
  assert.equal(wordMove(WORDS, 5, "ArrowUp"), 2);
  assert.equal(wordMove(WORDS, 4, "Home"), 3);
  assert.equal(wordMove(WORDS, 4, "End"), 5);
});

test("past the page's edges an arrow says so; at its first or last line up and down stay; other keys are not the words'", () => {
  assert.equal(wordMove(WORDS, 5, "ArrowLeft"), "on");
  assert.equal(wordMove(WORDS, 0, "ArrowRight"), "back");
  assert.equal(wordMove(WORDS, 1, "ArrowUp"), 1);
  assert.equal(wordMove(WORDS, 4, "ArrowDown"), 4);
  assert.equal(wordMove(WORDS, 4, "a"), null);
  assert.equal(wordMove(WORDS, 4, "Tab"), null);
});

const item = (pressed: boolean, more: { hidden?: boolean; disabled?: boolean } = {}) =>
  ({ hidden: false, disabled: false, ...more, tabIndex: 0, getAttribute: (n: string) => (n === "aria-pressed" ? String(pressed) : null) });

test("a row of toggles is one Tab stop, on the one pressed", () => {
  const row = [item(false), item(false), item(true)];
  rove(row);
  assert.deepEqual(row.map((b) => b.tabIndex), [-1, -1, 0]);
  // none pressed (or the pressed one hidden): the first that can be
  assert.equal(restAt([item(false, { hidden: true }), item(false), item(false)]), 1);
  assert.equal(restAt([item(true, { disabled: true }), item(false)]), 1);
});

test("the arrows go round the row by its direction, past what is hidden", () => {
  const row = [item(true), item(false, { hidden: true }), item(false), item(false)];
  assert.equal(stepTo(row, 0, "ArrowRight", false), 2);
  assert.equal(stepTo(row, 0, "ArrowRight", true), 3);
  assert.equal(stepTo(row, 3, "ArrowDown", false), 0);
  assert.equal(stepTo(row, 2, "Home", false), 0);
  assert.equal(stepTo(row, 0, "End", false), 3);
  assert.equal(stepTo(row, 0, "Enter", false), null);
});

/** What is wrong with the reader's markup for the keys and a screen reader; empty when all of it holds. */
function markup(html: string): string[] {
  const out: string[] = [], body = html.slice(html.indexOf("<body>"));
  if (!/^<body>\s*<a id="skip" class="skip" href="#pages">/.test(body)) out.push("the first thing is not the skip link");
  if (!/<header class="sr-only"><h1 id="page-h">/.test(body)) out.push("no heading for the page");
  if (/<label[^>]*for="rawi"/.test(body)) out.push("a label is read before the page");
  if (!/<div id="card" role="dialog" aria-label="Word" aria-describedby="card-words" tabindex="-1"/.test(body)) out.push("the card cannot take the focus, or says no word");
  for (const m of body.matchAll(/<div[^>]*class="(?:zfit )?pick[^"]*"[^>]*>/g)) if (!m[0].includes('role="toolbar"')) out.push(`not one Tab stop: ${m[0]}`);
  for (const m of body.matchAll(/<div id="(?:cmp-switch)"[^>]*>/g)) if (!m[0].includes('role="toolbar"')) out.push(`not one Tab stop: ${m[0]}`);
  // (an output is labelable: without `for` the label would name it, and the slider would have no name)
  for (const m of body.matchAll(/<label class="row slide"([^>]*)>.*?<input type="range" id="([\w-]+)">/g)) if (!m[1].includes(`for="${m[2]}"`)) out.push(`unnamed slider ${m[2]}`);
  if (/class="appnote" role="status"|id="edition-msg" role="status"/.test(body)) out.push("a note is said twice");
  if (!/<div id="note-live"[^>]*role="status"/.test(body)) out.push("a note that comes up is not said");
  return out;
}

test("the reader's markup: a skip link, a heading, names, one Tab stop a row, notes said once; each fault is found", () => {
  const html = read("index.html");
  assert.deepEqual(markup(html), []);
  const broken: [string, string][] = [
    [`<a id="skip" class="skip" href="#pages">Skip to the page</a>`, ""],
    [`<header class="sr-only"><h1 id="page-h">Wujūh</h1></header>`, ""],
    [`<select id="rawi"`, `<label for="rawi">Rāwī</label><select id="rawi"`],
    [` aria-describedby="card-words" tabindex="-1"`, ""],
    [`<div id="cmp-switch" role="toolbar"`, `<div id="cmp-switch" role="group"`],
    [`<div class="pick four" role="toolbar"`, `<div class="pick four" role="group"`],
    [`<label class="row slide" for="free-spacing">`, `<label class="row slide">`],
    [`<div id="linknote" class="appnote" hidden>`, `<div id="linknote" class="appnote" role="status" hidden>`],
    [`<div id="note-live"`, `<div id="note-dead"`],
  ];
  for (const [from, to] of broken) {
    assert.ok(html.includes(from), from);
    assert.notDeepEqual(markup(html.replace(from, to)), [], `not caught: ${from}`);
  }
});

/** What the reader (src/reader.ts, src/reader/) must keep wired, each by the line that does it. */
const WIRED: [string, RegExp][] = [
  ["the foot line and the page bar are inert under a sheet", /\$\("mhead"\)\.inert = \$\("rest"\)\.inert = !column\(\) && now !== null;/],
  ["a screen reader's press on a word is not a tap on the drawing", /if \(e\.button !== 0 \|\| state\.tour \|\| \(e\.target as Element\)\.closest\("\.text-layer"\)\) return;/],
  ["a word pressed opens its card", /main\.addEventListener\("click", \(e\) => \{ const w = .*if \(w\) openWord\(w\); \}\);/],
  ["a word's arrows turn no page", /e\.stopPropagation\(\);   \/\/ \(the word's own arrows/],
  ["a card asked for takes the focus", /cardBack = back;\n +card\.focus\(\{ preventScroll: true \}\);/],
  ["closing it gives the focus back", /if \(state\.selected\) \{ state\.selected = null; paint\(\); \}\n +if \(had\) fromCard\(had\);/],
  ["a card drawn again keeps the focus", /if \(had && !card\.contains\(document\.activeElement\)\)/],
  ["a compared word's card comes back to its button", /cardFrom\(\(\) => panelBody\.querySelector<HTMLElement>\(`\[data-diff=/],
  ["a bookmark removed leaves the focus on its neighbour", /focusAt\(\$\("gp-marks"\), "#marks-list \[data-bm-x\]", i, "#mark-page"\);/],
  ["a set removed leaves the focus on its neighbour", /focusAt\(panelBody, "\[data-set-x\]", i, "\[data-set-new\]"\);/],
  ["a redrawn panel keeps the focus in it", /if \(had && !panelBody\.contains\(document\.activeElement\)\)/],
  ["a choice's radios are one Tab stop", /tabindex="\$\{w === sel \|\| \(!wuj\.includes\(sel\) && i === 0\) \? 0 : -1\}"/],
  ["a word drawn as a picture is said in Arabic", /role="img" lang="ar" aria-label="\$\{esc\(text\)\}"/],
  ["a note that comes up is said", /if \(now !== was\) noteLive\.textContent = now;/],
  ["a notice that stands is not written again", /if \(html !== noticesShown\) notices\.innerHTML = noticesShown = html;/],
  ["\"/\" opens Go to on its search", /e\.preventDefault\(\);\n +openSearch\(\);/],
  ["the list of sūrahs is one Tab stop", /for \(const b of rows\) b\.tabIndex = b === at \? 0 : -1;/],
  ["the differences are one Tab stop", /tabindex="\$\{slot === at \? 0 : -1\}"/],
  ["\"Key\" in a card opens it unfolded", /card\.querySelector\("\[data-key-link\]"\)!\.addEventListener\("click", openKey\);/],
  ["\"Key\" at the foot of the choices opens it", /if \(b\.dataset\.keyLink !== undefined\) openKey\(\);/],
  ["the key is unfolded when asked for", /key\.open = true;/],
  ["\"Read on\" takes the place of \"Stop here\" at the card's foot", /return \{ button: `<button class="stopbtn" data-readon>/],
  ["a choice marks the words it changed", /choices\[rawi\] = next;\n +holdFlash\(\);/],
];

test("the reader keeps the focus, the words and the announcements wired", () => {
  const src = readerSource();
  for (const [what, line] of WIRED) {
    assert.match(src, line, what);
    assert.doesNotMatch(src.replace(line, ""), line, `${what}: found even with it taken out`);
  }
});

test("a row of Go to is named by what it shows: no label of its own over it", () => {
  const labelled = /<button data-surah="\$\{s\.n\}"[^`]*aria-label=/;
  const src = readerSource();
  assert.doesNotMatch(src, labelled);
  assert.match(src.replace(`<button data-surah="\${s.n}"`, `<button data-surah="\${s.n}" aria-label="x"`), labelled);
});
