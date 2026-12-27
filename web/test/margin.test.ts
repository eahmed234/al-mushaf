/** The margin's own rules (src/margin.ts). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { AT_REST, close, COLUMN, cut, escape, holdsBack, openCard, openTab, pressTab, room, seek, SHORT, showing, tabAfter, tap, TABS, whole, type Margin, type Tap } from "../src/margin.ts";

const up = (tab: Margin["tab"]): Margin => ({ tab, open: true, card: false });

test("under the page: the foot line, then a tab, and the same tab again shuts it", () => {
  assert.equal(showing(AT_REST, false), null);
  const m = pressTab(AT_REST, "goto", false);
  assert.equal(showing(m, false), "goto");
  assert.equal(showing(pressTab(m, "page", false), false), "page");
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
  const m = openCard(up("page"));
  assert.equal(showing(m, false), "card");
  assert.equal(showing(escape(m, false)!, false), "page");
  assert.equal(showing(escape(escape(m, false)!, false)!, false), null);
  assert.equal(escape(AT_REST, false), null);
  assert.equal(escape(up("page"), true), null, "a column has nothing to shut");
  assert.equal(showing(escape(openCard(AT_REST), false)!, false), null, "a card from the foot line goes back to it");
  assert.ok(holdsBack(m, false) && holdsBack(openCard(AT_REST), false));
  assert.ok(!holdsBack(close(m), false));
  // a pressed tab while a card is up shows the tab, not the foot line
  assert.equal(showing(pressTab(m, "page", false), false), "page");
});

test("the reader and Go to take the whole height, under the page alone", () => {
  assert.deepEqual(TABS.filter((t) => whole(up(t), false)), ["reader", "goto"]);
  assert.ok(!whole(openCard(up("goto")), false));
  assert.ok(!whole(up("goto"), true));
  // a screen too low to share: every tab, never the card, never the column, never the foot line alone
  assert.deepEqual(TABS.filter((t) => whole(up(t), false, true)), [...TABS]);
  assert.ok(!whole(openCard(up("page")), false, true) && !whole(up("page"), true, true) && !whole(AT_REST, false, true));
});

test("the arrows move along the tabs", () => {
  assert.equal(tabAfter("page", "ArrowRight"), "reader");
  assert.equal(tabAfter("reader", "ArrowLeft"), "page");
  assert.equal(tabAfter("goto", "Home"), "reader");
  assert.equal(tabAfter("goto", "End"), "page");
  assert.equal(tabAfter("goto", "a"), null);
});

test("a tap: a word's card, but a phone's edges turn on an unmarked one; off the words it shuts first", () => {
  const at = (more: Partial<Tap>) => tap({ word: true, marked: false, at: 0.5, phone: true, turned: true, open: false, ...more });
  assert.equal(at({}), "card");
  assert.equal(at({ at: 0.1 }), "next");
  assert.equal(at({ at: 0.9 }), "previous");
  assert.equal(at({ at: 0.1, marked: true }), "card");
  assert.equal(at({ at: 0.1, open: true }), "next", "as with no margin up");
  assert.equal(at({ at: 0.1, phone: false }), "card");
  assert.equal(at({ at: 0.1, turned: false }), "card", "scrolled pages are not turned");
  assert.equal(at({ word: false }), "nothing");
  assert.equal(at({ word: false, at: 0.1 }), "next");
  assert.equal(at({ word: false, open: true }), "close");
  assert.equal(at({ word: false, at: 0.9, open: true }), "close");
  // broken input: inside the edge's 15% and just past it
  assert.notEqual(at({ at: 0.16 }), at({ at: 0.14 }));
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

test("after a choice the cut moves only where none of the changed words is in view", () => {
  const view = cut(ends, total, 300, null);   // lines 0 to 4
  assert.equal(seek([9, 3], ends, view), null, "one of them is in view");
  assert.equal(seek([], ends, view), null);
  assert.equal(seek([12, 9], ends, view), 9, "the first of them");
  assert.deepEqual(wrong(cut(ends, total, 300, 9), 300, 9), []);
  assert.equal(seek([0], ends, cut(ends, total, 300, 12)), 0, "one above the view");
  // broken input: a line cut through is not in view
  assert.equal(seek([4], ends, { top: 0, height: 279 }), 4);
});

test("index.html asks for the column at the same width, and for a low screen at the same height", () => {
  const css = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  assert.ok(css.includes(`@media ${COLUMN} {`), "and in no longer list");
  assert.ok(css.includes(`@media (max-width: 960px) and ${SHORT} {`));
});
