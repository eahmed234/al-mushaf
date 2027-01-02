/** The reader by keys and by a screen reader: the page's words as elements that can be gone to and pressed, one Tab stop
 *  for them and for each row of toggles, and, in the markup and the wiring, what keeps the focus and the names right.
 *  The markup and source checks are each shown the thing taken away, so that none passes on nothing. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { aloneClicks, textLayer, textLayerHtml, wordMove } from "../src/a11y.ts";
import { restAt, rove, stepTo } from "../src/roving.ts";
import { readerStep } from "../src/tour_view.ts";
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
  ({ hidden: false, disabled: false, ...more, tabIndex: 0, getAttribute: (n: string) => (n === "aria-checked" ? String(pressed) : null) });

/** What is wrong with the states a piece of markup gives its controls: a button is a toggle (`aria-pressed`) or a radio
 *  (`aria-checked`), never both, and each of a row of one choice is a radio in a radio group. */
function choiceFaults(html: string): string[] {
  const out: string[] = [];
  for (const b of html.matchAll(/<button[^>]*>/g)) if (b[0].includes("aria-pressed=") && /role="radio"|aria-checked=/.test(b[0])) out.push(`two states: ${b[0]}`);
  for (const g of html.matchAll(/<div[^>]*(?:class="(?:zfit )?pick[^"]*"|id="cmp-switch")[^>]*>([\s\S]*?)<\/div>/g)) {
    if (!g[0].includes('role="radiogroup"')) out.push("a row that is no radio group");
    for (const b of g[1].matchAll(/<button[^>]*>/g)) if (!b[0].includes('role="radio"') || !b[0].includes("aria-checked=")) out.push(`not said which is on: ${b[0]}`);
  }
  // a button whose name changes with its state has no pressed state beside it
  if (/<button[^>]*id="mark-page"[^>]*aria-pressed/.test(html)) out.push("the bookmark says its state twice");
  // the āyah field is described by what is wrong with it alone: the count's line is read where it stands
  if (html.includes('id="goto-ayah"') && !/id="goto-ayah"[^>]*aria-describedby="goto-msg"/.test(html)) out.push("the count is read twice");
  return out;
}

/** What of the code that sets a row's state after the markup gives it the other state too. */
function stateFaults(src: string): string[] {
  const row = /\b(layoutButtons|flowButtons|scriptButtons|pauseButtons|divisionButtons|sajdahButtons|stopButtons|cmpA|cmpB)\b|dataset\.(lang|colour|zoom|whose)\b/;
  return src.split("\n").filter((l) => l.includes('setAttribute("aria-pressed"') && row.test(l));
}

test("of several choices the one on is a checked radio, and no button is a toggle and a radio", () => {
  const html = read("index.html"), src = readerSource();
  assert.equal([...html.matchAll(/role="radiogroup"/g)].length >= 12, true);
  for (const page of [html, readerStep("", "W", "H")]) assert.deepEqual(choiceFaults(page), []);
  assert.deepEqual(stateFaults(src), []);
  for (const [from, to] of [
    [`role="radio" data-flow="pages" aria-checked="true"`, `role="radio" data-flow="pages" aria-checked="true" aria-pressed="true"`],
    [`role="radio" data-flow="pages"`, `data-flow="pages"`],
    [`id="cmp-switch" role="radiogroup"`, `id="cmp-switch" role="toolbar"`],
    [`id="mark-page"`, `id="mark-page" aria-pressed="false"`],
    [`aria-describedby="goto-msg">`, `aria-describedby="goto-msg goto-count">`],
  ]) {
    assert.ok(html.includes(from), from);
    assert.notDeepEqual(choiceFaults(html.replace(from, to)), [], `not caught: ${from}`);
  }
  const set = `b.setAttribute("aria-checked", String(b.dataset.zoom === mode))`;
  assert.ok(src.includes(set));
  assert.equal(stateFaults(src.replace(set, set.replace("aria-checked", "aria-pressed"))).length, 1);
});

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
  for (const m of body.matchAll(/<div[^>]*class="(?:zfit )?pick[^"]*"[^>]*>/g)) if (!m[0].includes('role="radiogroup"')) out.push(`not one Tab stop: ${m[0]}`);
  for (const m of body.matchAll(/<div id="(?:cmp-switch)"[^>]*>/g)) if (!m[0].includes('role="radiogroup"')) out.push(`not one Tab stop: ${m[0]}`);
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
    [`<div id="cmp-switch" role="radiogroup"`, `<div id="cmp-switch" role="group"`],
    [`<div class="pick four" role="radiogroup"`, `<div class="pick four" role="group"`],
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
  // the words lie over the drawing: a press on one is the page's tap, answered once, and leaves no focus on the word
  ["the text layer goes on after the page is painted", /else requestAnimationFrame\(\(\) => setTimeout\(\(\) => \{ if \(x\.el\.isConnected\) keepWords\(\(\) => layText\(x\)\); \}\)\);/],
  ["and at once where it is needed", /if \(now\) layText\(x\);/],
  ["which is asked before the page is taken down", /const held = wordsHeld\(\);\n +main\.replaceChildren\(\);/],
  ["where the focus is on a word, or a card is up that goes back to one", /state\.cardBack !== null \|\| !!document\.activeElement\?\.closest\("\.text-layer"\)/],
  ["a press on the drawing takes no focus out of the card", /if \(!\(e\.target as Element\)\.closest\("\.surface"\)\) return;\n +e\.preventDefault\(\);/],
  ["the text layer lies in the page's surface", /el\.querySelector\("\.surface"\)!\.append\(layer\);/],
  ["the drawing alone is hidden from a screen reader, not the surface the words lie in", /surface\.innerHTML = toSVG\(.*\n.*\n +surface\.firstElementChild!\.setAttribute\("aria-hidden", "true"\);/],
  ["a screen reader's press is the word's whose element it fell on", /const hit = hitAt\(e, g\.word\);\n +\/\/ a touch on the page/],
  ["a tap by touch takes the focus into the card", /if \(touch\) cardFrom\(\(\) => wordEl\(hit\.r\.rawi, hit\.slot\), hit\);/],
  ["a press on a word does not leave the focus on it", /e\.preventDefault\(\);\n +if \(!card\.contains\(document\.activeElement\)\) main\.focus/],
  ["the page a swipe turns to takes the focus at its heading", /if \(!card\.contains\(document\.activeElement\)\) head\.focus/],
  ["a swipe is what asks for it", /land = pageIn\.value;\n +turner\.end/],
  ["under the page the page buttons are the header's to a screen reader", /head\.setAttribute\("aria-owns", "mhead"\);/],
  ["a finger's press is marked, so that the focus the reader then moves shows nothing", /addEventListener\("pointerdown", \(e\) => document\.documentElement\.toggleAttribute\("data-touch", e\.pointerType !== "mouse"\), true\);/],
  ["and a key takes the mark off", /addEventListener\("keydown", \(\) => document\.documentElement\.removeAttribute\("data-touch"\), true\);/],
  ["no focus is shown after a finger's press", /!document\.documentElement\.hasAttribute\("data-touch"\) && el\.matches\(":focus-visible"\)/],
  ["no frame is drawn round a word after one", /if \(!w \|\| !seen\(w\)\) return;/],
  ["what lies behind the card is hidden from a screen reader", /if \(!column\(\)\) behindCard\(true\);/],
  ["and heard again when the card is shut", /if \(now !== "card" \|\| column\(\)\) behindCard\(false\);/],
  ["a card by touch gives the focus to its words, not to the whole of it", /else \{ card\.removeAttribute\("tabindex"\); card\.removeAttribute\("aria-describedby"\); \}/],
  ["what a stop did is said once the page is drawn", /void draw\(\)\.then\(\(\) => \{ live\.textContent = said; \}\);/],
  ["Back from a card gives back the pane under it", /else if \(state\.margin\.card\) setTimeout\(closeCard\); else shut\(\);/],
  ["the link copied is said", /live\.textContent = copyBtn\.textContent = await copyText\(link\)/],
  ["a compared word is named with whose it is", /`\$\{mine\}: \$\{a\.text \?\? ""\}`, `\$\{his\}: \$\{b\.text \?\? ""\}`/],
  ["a row written differently names its rules", /const heard = u\?\.written \? apartBy\(r, beside, a, b\)/],
  ["the key's list of differences names whose word is which", /b \? `\$\{m\}: \$\{a\?\.text \?\? ""\}\$\{t\(", "\)\}\$\{h\}: \$\{b\.text \?\? ""\}` : ""/],
  ["a touch reader is not told of keys", /matchMedia\("\(pointer: coarse\)"\)\.matches \? t\("The page’s words"\)/],
  ["the page field's name says the page", /pageIn\.setAttribute\("aria-label", t\("page \{0\}", num\(page\)\)\);/],
  ["the page's heading says its juzʾ", /<span class="sr-only">\$\{t\(", "\)\}\$\{t\("Juzʾ \{0\}", num\(juz\)\)\}<\/span>/],
  ["\"Change\" says what it changes", /aria-label="\$\{esc\(t\("Change \{0\}", what\)\)\}"/],
  ["a comparison begun starts on its shortcut", /\(first \?\? \$\("rawi-body"\)\.querySelector<HTMLElement>\(`\.rw\[tabindex="0"\]`\)\)\?\.focus\(\);/],
  ["what a search found is said", /renderSurahList\(\); gList\.scrollTop = 0; saySearch\(\);/],
  ["the page slider says a page", /gRange\.setAttribute\("aria-valuetext", t\("page \{0\}", num\(gRange\.value\)\)\)/],
  ["the bookmark button says its state by its name alone", /button\.toggleAttribute\("data-on", on\);/],
  ["a word pressed opens its card: by a screen reader's click, no pointer's before it", /const spentClick = aloneClicks\(main, \(e\) => \{ const w = .*if \(w\) openWord\(w\); \}\);/],
  ["a word's arrows turn no page", /e\.stopPropagation\(\);   \/\/ \(the word's own arrows/],
  ["a card asked for takes the focus", /state\.cardBack = back;\n +holdCard\(keys\);/],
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

/** The presses on the page a pointer makes, as their events come; of each, whether its click opened a word too. */
const PRESSES = { tap: ["pointerdown", "pointerup", "click"], longPress: ["pointerdown", "pointerup", "click"], drag: ["pointerdown", "pointermove", "pointerup", "click"], cancelled: ["pointerdown", "pointercancel", "click"] };
function opened(deaf: string[] = []): string[] {
  const page = new EventTarget(), got: string[] = [];
  const hears = { addEventListener: (type: string, f: EventListener, capture?: boolean) => { if (!deaf.includes(type)) page.addEventListener(type, f, capture); } };
  let press = "";
  aloneClicks(hears as Pick<EventTarget, "addEventListener">, () => got.push(press));
  for (const [name, events] of Object.entries(PRESSES)) { press = name; for (const e of events) page.dispatchEvent(new Event(e)); }
  press = "screen reader";
  page.dispatchEvent(new Event("click"));
  page.dispatchEvent(new Event("click"));
  return got;
}

test("a click after a pointer's press is that press's, however it ended; a screen reader's click alone opens", () => {
  assert.deepEqual(opened(), ["screen reader", "screen reader"]);
  // broken input: the end of a press not marked, as when only the tap marked it: a drag's click opens the word under it
  assert.ok(opened(["pointerup", "pointercancel"]).includes("drag"));
});

test("the surface the words lie in is not hidden with its drawing", () => {
  const hidden = /\bsurface\.setAttribute\("aria-hidden"/, src = readerSource();
  assert.doesNotMatch(src, hidden);
  assert.match(src.replace(`surface.className = "surface";`, `$& surface.setAttribute("aria-hidden", "true");`), hidden);
});

test("a row of Go to is named by what it shows: no label of its own over it", () => {
  const labelled = /<button data-surah="\$\{s\.n\}"[^`]*aria-label=/;
  const src = readerSource();
  assert.doesNotMatch(src, labelled);
  assert.match(src.replace(`<button data-surah="\${s.n}"`, `<button data-surah="\${s.n}" aria-label="x"`), labelled);
});
