/** The margin's own rules (src/margin.ts). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { arrowsTurn, AT_REST, bring, close, COLUMN, cut, escape, followFields, holdsBack, openCard, openTab, pressTab, room, seek, SHORT, showing, tabAfter, tap, TABS, typedPage, unbring, whole, type Margin, notesIn } from "../src/margin.ts";
import { PHONE } from "../src/screen.ts";

const up = (tab: Margin["tab"]): Margin => ({ tab, open: true, card: false });

test("under the page: the foot line, then a tab, and the same tab again shuts it", () => {
  assert.equal(showing(AT_REST, false), null);
  const m = pressTab(AT_REST, "goto", false);
  assert.equal(showing(m, false), "goto");
  assert.equal(showing(pressTab(m, "settings", false), false), "settings");
  assert.equal(showing(pressTab(m, "goto", false), false), null);
  // broken input: opening is not pressing, and never shuts
  assert.equal(showing(openTab(m, "goto", false), false), "goto");
});

test("a column is always open, and a press there shuts nothing", () => {
  assert.equal(showing(AT_REST, true), "choices");
  assert.equal(showing(pressTab(AT_REST, "choices", true), true), "choices");
  assert.equal(showing(close(openCard(AT_REST)), true), "choices");
  assert.equal(holdsBack(openCard(up("goto")), true), false);
});

test("the card takes the tabs' place; Escape shuts it first, then the margin; Back shuts all", () => {
  const m = openCard(up("settings"));
  assert.equal(showing(m, false), "card");
  assert.equal(showing(escape(m, false)!, false), "settings");
  assert.equal(showing(escape(escape(m, false)!, false)!, false), null);
  assert.equal(escape(AT_REST, false), null);
  assert.equal(escape(up("settings"), true), null, "a column has nothing to shut");
  assert.equal(showing(escape(openCard(AT_REST), false)!, false), null, "a card from the foot line goes back to it");
  assert.ok(holdsBack(m, false) && holdsBack(openCard(AT_REST), false));
  assert.ok(!holdsBack(close(m), false));
  // a pressed tab while a card is up shows the tab, not the foot line
  assert.equal(showing(pressTab(m, "settings", false), false), "settings");
});

test("the reader and Go to take the whole height, under the page alone", () => {
  assert.deepEqual(TABS.filter((t) => whole(up(t), false)), ["reader", "goto"]);
  assert.ok(!whole(openCard(up("goto")), false));
  assert.ok(!whole(up("goto"), true));
  // a screen too low to share: every tab, never the card, never the column, never the foot line alone
  assert.deepEqual(TABS.filter((t) => whole(up(t), false, true)), [...TABS]);
  assert.ok(!whole(openCard(up("settings")), false, true) && !whole(up("settings"), true, true) && !whole(AT_REST, false, true));
});

test("the arrows move along the tabs", () => {
  assert.equal(tabAfter("settings", "ArrowRight"), "reader");
  assert.equal(tabAfter("reader", "ArrowLeft"), "settings");
  assert.equal(tabAfter("goto", "Home"), "reader");
  assert.equal(tabAfter("goto", "End"), "settings");
  assert.equal(tabAfter("goto", "a"), null);
});

test("a tap: a word opens its card wherever it is; off the words it shuts what is open; it never turns the page", () => {
  assert.equal(tap({ word: true, open: false }), "card");
  assert.equal(tap({ word: true, open: true }), "card");
  assert.equal(tap({ word: false, open: true }), "close");
  assert.equal(tap({ word: false, open: false }), "nothing");
  // neither does the reader ask where across the page the tap fell, nor turn on one
  const keys = readFileSync(new URL("../src/reader/keys.ts", import.meta.url), "utf8");
  const turnsOnTap = (src: string) => /mg\.tap\([^;]*\bat:|act === "(next|previous)"/.test(src);
  assert.ok(!turnsOnTap(keys));
  // broken input: the rule as it was, an unmarked word in the outer 15% turned the page
  assert.ok(turnsOnTap(`const act = mg.tap({ word: !!hit, marked: false, at: 0.1 }); if (act === "next") turnBy(1);`));
});

/** Fifteen lines of 50 px under a head of 30 px, in an area of 800. */
const ends = Array.from({ length: 15 }, (_, i) => 80 + 50 * i), total = 800;
/** What a view gets wrong. */
function wrong(v: { top: number; height: number }, left: number, line: number | null): string[] {
  const out: string[] = [], bottom = v.top + v.height;
  if (v.height > left) out.push("taller than what is left");
  if (v.top !== 0 && !ends.includes(v.top)) out.push("begins within a line");
  if (bottom !== total && !ends.includes(bottom)) out.push("ends within a line");
  if (line !== null && (v.top > (line ? ends[line - 1] : 0) || bottom < ends[line])) out.push("the word is out of view");
  return out;
}

test("the page is cut between two lines, with the word's in view", () => {
  for (const left of [140, 333, 500, 790]) for (let line = 0; line < 15; line++) {
    const v = cut(ends, total, left, line);
    assert.deepEqual(wrong(v, left, line), [], `left ${left}, line ${line}: ${JSON.stringify(v)}`);
    assert.ok(v.height > left - 100, `as much as fits: ${left}, ${line}`);
  }
  assert.deepEqual(cut(ends, total, 300, 0), { top: 0, height: 280 });
  assert.deepEqual(cut(ends, total, 300, 12), { top: 430, height: 300 }, "line 13, with the line after it");
  assert.deepEqual(cut(ends, total, 333, null), { top: 0, height: 330 });
  assert.deepEqual(cut(ends, total, 900, 14), { top: 0, height: total });
  assert.equal(cut(ends, total, 30, 3).height, 30, "less than a line left: what there is");
  // broken input: a cut that takes what is left as it comes
  assert.deepEqual(wrong({ top: 0, height: 333 }, 333, 12), ["ends within a line", "the word is out of view"]);
});

test("the margin leaves the word's line whole, however much it needs", () => {
  assert.equal(room(total, 60, 360, ends, null), 500);
  assert.equal(room(total, 60, 30, ends, null), total, "less than the foot line takes nothing more");
  assert.equal(room(total, 60, 850, ends, 5), 50);
  assert.equal(room(total, 60, 850, ends, 0), 80, "the first line, with what is over it");
  // broken input: the need taken as it comes
  assert.notEqual(total + 60 - 850, room(total, 60, 850, ends, 5));
});

test("after a choice the cut moves to the first changed word where it is not in view", () => {
  const view = cut(ends, total, 300, null);   // lines 0 to 4
  assert.equal(seek([9, 3], ends, view), null, "the first of them is in view");
  assert.equal(seek([], ends, view), null);
  assert.equal(seek([12, 9], ends, view), 9, "the first of them");
  assert.deepEqual(wrong(cut(ends, total, 300, 9), 300, 9), []);
  const low = cut(ends, total, 300, 12);
  assert.equal(seek([0], ends, low), 0, "one above the view");
  // broken input: one of the later words showing does not do for the first, above the view
  assert.equal(seek([12, 1], ends, low), 1);
  // broken input: a line cut through is not in view
  assert.equal(seek([4], ends, { top: 0, height: 279 }), 4);
});

test("the margin shut, a page that was scrolled for it is put back, unless the reader has scrolled it since", () => {
  assert.equal(unbring({ from: 0, to: 240 }, 240), 0);
  assert.equal(unbring({ from: 35, to: 240 }, 240.4), 35);
  assert.equal(unbring(null, 240), null);
  // broken input: putting back whatever was kept would undo the reader's own scrolling
  assert.equal(unbring({ from: 0, to: 240 }, 300), null);
});

test("the app's style asks for the column at the same width, and for a low screen at the same height", () => {
  const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
  assert.ok(css.includes(`@media ${COLUMN} {`), "and in no longer list");
  assert.ok(css.includes(`@media (max-width: 960px) and ${SHORT} {`));
});

test("a page taller than the area: the line is scrolled into it, and the view never leaves 0..total", () => {
  const ends = Array.from({ length: 15 }, (_, i) => 80 * (i + 1)), total = 600, left = 250;
  const inside = (v: { top: number; height: number }) => v.top >= 0 && v.height >= 0 && v.top + v.height <= total;
  for (let line = 0; line < ends.length; line++) {
    const by = bring(ends, total, line), moved = ends.map((y) => y - by);
    assert.ok((line ? moved[line - 1] : 0) >= 0 && moved[line] <= total, `line ${line + 1} lies in the area`);
    assert.equal(bring(moved, total, line), 0, "and there it stays");
    assert.ok(inside(cut(moved, total, left, line)), `line ${line + 1}`);
    // whatever it is given: a line still below the area
    assert.ok(inside(cut(ends, total, left, line)), `line ${line + 1}, not scrolled`);
  }
  assert.equal(bring(ends, total, 3), 0);
  assert.equal(bring(ends.map((y) => y - 400), total, 1), -320, "a line scrolled past comes back down");
  assert.equal(bring(ends, total, null), 0);
  // broken input: the view that lifts the page past what there is (line 15 of a page not scrolled)
  assert.ok(!inside({ top: ends[13], height: 80 }));
});

test("an arrow turns the page unless what has the focus takes it", () => {
  const on = (...is: string[]) => ({ closest: (selector: string) => (selector.split(", ").some((s) => is.includes(s)) ? {} : null) });
  assert.ok(arrowsTurn(null, false));
  assert.ok(arrowsTurn(on("button", "#drawer"), false), "a button left with the focus in the margin");
  for (const own of ["input:not([type=checkbox])", "select", "[role=tablist]", "[role=radiogroup]", "#rawi-body", "#goto-juz", "#goto-list", ".pairs"]) assert.ok(!arrowsTurn(on(own), false), own);
  // broken input: nothing turns under a pane of the whole height, whatever has the focus
  assert.ok(!arrowsTurn(on("button"), true));
});

test("Go to's fields follow the page, but not the one in hand", () => {
  const typed = { value: "12", max: "604" }, slider = { value: "3", max: "604" };
  followFields([typed, slider], typed, "4", 610);
  assert.deepEqual([typed, slider], [{ value: "12", max: "610" }, { value: "4", max: "610" }]);
  // broken input: with nothing in hand what was typed is replaced
  followFields([typed, slider], null, "4", 610);
  assert.equal(typed.value, "4");
});

test("the compare switch is shown where one page is shown at a time", () => {
  const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
  const only = (html: string) => {
    const phone = html.indexOf(`@media ${PHONE} {`), next = html.indexOf("@media", phone + 1);
    return /#cmp-switch \{ display: none;/.test(html) && phone > 0 && html.slice(phone, next).includes("#cmp-switch { display: flex; }");
  };
  assert.ok(only(css));
  // broken input: the switch shown at every width
  assert.ok(!only(css.replace("#cmp-switch { display: none;", "#cmp-switch { display: flex;")));
});

test("on a phone the page's notes are in the pane open over it, never over what is left of the page", () => {
  for (const tab of ["choices", "settings"] as const) assert.equal(notesIn(tab, true), tab);
  for (const up of ["reader", "goto", "card", null] as const) assert.equal(notesIn(up, true), null);
  assert.equal(notesIn("choices", false), null, "beside the page, or on a wider screen: at the page's head");
  const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
  const waits = (html: string) => html.includes("body[data-margin] .reader > #notices { display: none; }") && !/^ *#notices[^{]*\{ position: fixed/m.test(html);
  assert.ok(waits(css));
  // broken input: the notes left fixed at the top with the margin open
  assert.ok(!waits(css.replace(".reader > #notices, #pack-note {", "#notices, #pack-note {")));
});

test("the Settings tab opens on the settings: the key over them is folded to its one row", () => {
  const page = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  const first = (html: string) => {
    const pane = html.slice(html.indexOf('id="pane-settings"'), html.indexOf('id="device"'));
    return />Settings<\/button>/.test(html) && /<details id="key">\s*<summary>/.test(pane) && pane.indexOf("</details>") < pane.indexOf('id="settings"');
  };
  assert.ok(first(page));
  // broken inputs: the key unfolded over them, and the tab under its old name
  assert.ok(!first(page.replace('<details id="key">', '<details id="key" open>')));
  assert.ok(!first(page.replace(">Settings</button>", ">Page</button>")));
});

/** The settings' headings and controls in the order they come. */
const settingsOrder = (page: string): string[] => [...page.slice(page.indexOf('id="settings"'), page.indexOf('id="card"'))
  .matchAll(/data-(layout|flow|zoom|script|pauses|divisions|colour|stops|sajdahs|lang)=|id="(layout-h|marks-h|stops-h|device-h|copy|marks|highlight|stop-marks|ruku|copy-save|copy-open|credits|tour-again|about-link|version)"/g)]
  .map((m) => m[1] ?? m[2]).filter((k, i, all) => all.indexOf(k) === i);

test("the settings are four groups under their headings: the page, the marks, the stops, this device", () => {
  const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  const want = ["layout-h", "layout", "flow", "zoom", "script", "pauses", "divisions", "colour", "copy",
    "marks-h", "marks", "highlight", "stops-h", "stops", "stop-marks", "sajdahs", "ruku",
    "device-h", "lang", "copy-save", "copy-open", "credits", "tour-again", "about-link", "version"];
  assert.deepEqual(settingsOrder(html), want);
  assert.notDeepEqual(settingsOrder(html.replace('id="marks"', 'id="m"').replace('data-colour="paper"', 'id="marks" data-colour="paper"')), want, "broken input: the marks' switch among the page's");
  // a control that a heading names has no label of its own: it is named by the heading for assistive technology
  const named = (page: string) => /id="marks" aria-labelledby="marks-h"/.test(page) && /id="layout-pick" role="radiogroup" aria-labelledby="layout-h"/.test(page)
    && /role="radiogroup" aria-labelledby="stops-h"/.test(page);
  assert.ok(named(html));
  assert.ok(!named(html.replace(' aria-labelledby="marks-h"', "")), "broken input: the switch with no name");
});

test("no tab is positioned (a positioned one is a layer of its own over the pane, drawn squashed on one phone)", () => {
  const placed = (html: string) => [...html.matchAll(/^ *(#mtabs button[^{]*)\{([^}]*)\}/gm)].filter((m) => /position:|will-change|::(before|after)/.test(m[1] + m[2])).map((m) => m[1].trim());
  const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
  assert.deepEqual(placed(css), []);
  assert.deepEqual(placed(css.replace("color: var(--mute); white-space: nowrap; }\n#mtabs", "color: var(--mute); position: relative; white-space: nowrap; }\n#mtabs")), ["#mtabs button"], "broken input");
});

test("the label of each field in Go to is positioned (a focused field over the list was drawn squashed on one phone)", () => {
  const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  const pane = html.slice(html.indexOf('id="goto"'), html.indexOf('id="pane-settings"'));
  const fields = [...pane.matchAll(/<input id="([\w-]+)" type="(?:text|search|number)"/g)];
  const unplaced = (css: string) => fields.filter((m) => {
    const before = pane.slice(0, m.index), label = before.slice(before.lastIndexOf("<label"));
    const classes = label.includes("</label>") ? [] : (/^<label class="([^"]*)"/.exec(label)?.[1].split(" ") ?? []);
    return !classes.some((c) => new RegExp(`^\\.${c} \\{[^}]*position: relative`, "m").test(css));
  }).map((m) => m[1]);
  assert.deepEqual(fields.map((m) => m[1]), ["goto-q", "goto-ayah", "goto-page"]);
  const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
  assert.deepEqual(unplaced(css), []);
  assert.deepEqual(unplaced(css.replace(".f { position: relative; ", ".f { ")), ["goto-q", "goto-ayah", "goto-page"], "broken input: the rule taken out");
});

test("the web view draws no highlight of its own over what is touched (it flickered the whole page on one phone)", () => {
  const set = (css: string) => [...css.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([^{}]+)\{[^{}]*-webkit-tap-highlight-color:\s*([^;}]+)/g)].map((m) => `${m[1].trim()} ${m[2].trim()}`);
  const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
  assert.deepEqual(set(css), [":root transparent"]);
  assert.deepEqual(set(css.replace(":root { -webkit-tap-highlight-color: transparent; }", "")), [], "broken input: the rule taken out");
});

test("a page field emptied and left keeps its page", () => {
  assert.equal(typedPage("12"), 12);
  for (const none of ["", "  ", "abc"]) assert.equal(typedPage(none), null, JSON.stringify(none));
  // broken: the field's number as it stands is 0 for an empty field, and a jump to it opens the first page
  const asIs = (value: string): number | null => +value;
  assert.notEqual(asIs(""), typedPage(""));
  assert.match(readFileSync(new URL("../src/reader.ts", import.meta.url), "utf8"), /if \(page === null\) pageIn\.value = String\(pageShown\); else jump\(page\);/);
});
