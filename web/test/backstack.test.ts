/** Back closes a sheet (src/backstack.ts), against a history that keeps entries as a browser does: `back()` arrives later,
 *  a push drops what was ahead. Each test ends by pressing Back and looking at what the reader is left with. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { backStack, type HistoryLike } from "../src/backstack.ts";

function browser(start = "#p=1", state: unknown = null, under: [string, unknown][] = []) {
  const entries: { url: string; state: unknown }[] = [...under.map(([url, s]) => ({ url, state: s })), { url: start, state }];
  let at = entries.length - 1;
  const queue: number[] = [];
  const history: HistoryLike = {
    get state() { return entries[at].state; },
    pushState(s, _, url) { entries.splice(at + 1, Infinity, { url, state: s }); at++; },
    replaceState(s, _, url) { entries[at] = { url, state: s }; },
    back() { queue.push(-1); },
  };
  let reading = start, open = false, navigated = 0;
  const stack = backStack({ history, url: () => reading, close: () => { open = false; stack.set(false); } });
  /** Deliver the popstates on their way, as the reader hears them. */
  const settle = () => {
    for (let d = queue.shift(); d !== undefined; d = queue.shift()) {
      if (!entries[at + d]) continue;
      at += d;
      if (stack.pop(entries[at].state) === "navigate") { reading = entries[at].url; navigated++; }
    }
  };
  return {
    stack, settle,
    sheet(now: boolean) { open = now; stack.set(now); },
    /** saveState: the reading changed. */
    change(url: string, push = false) { reading = url; stack.write(push); },
    press(d = -1) { queue.push(d); settle(); },
    urls: () => entries.map((e) => e.url),
    at: () => at, open: () => open, reading: () => reading, navigated: () => navigated,
  };
}

test("Back closes the sheet and stays on the page", () => {
  const b = browser();
  b.sheet(true);
  assert.equal(b.urls().length, 2);
  b.press();
  assert.ok(!b.open());
  assert.equal(b.reading(), "#p=1");
  assert.equal(b.navigated(), 0);
  assert.equal(b.at(), 0, "the next Back leaves");
});

test("a sheet closed another way leaves no entry to press through", () => {
  const b = browser("#p=2", null, [["#p=1", null]]);
  b.sheet(true); b.sheet(false); b.settle();
  assert.equal(b.at(), 1);
  b.press();
  assert.equal(b.reading(), "#p=1", "one Back, one step");
});

test("an option set in the sheet survives closing it, by Back or by its button", () => {
  for (const how of ["back", "button"]) {
    const b = browser();
    b.sheet(true);
    b.change("#p=1&c=x.1");
    if (how === "back") b.press(); else { b.sheet(false); b.settle(); }
    assert.equal(b.reading(), "#p=1&c=x.1", how);
    assert.equal(b.urls()[b.at()], "#p=1&c=x.1", how);
    assert.equal(b.navigated(), 0, how);
  }
});

test("choosing in the picker leaves one entry for the change", () => {
  for (const order of ["close first", "write first"]) {
    const b = browser();
    b.sheet(true);
    if (order === "close first") { b.sheet(false); b.change("#p=9", true); } else { b.change("#p=9", true); b.sheet(false); }
    b.settle();
    assert.equal(b.reading(), "#p=9", order);
    b.press();
    assert.equal(b.reading(), "#p=1", order);
    assert.equal(b.at(), 0, order);
  }
});

test("a jump from a sheet that stays open: Back closes it, then returns", () => {
  const b = browser();
  b.sheet(true);
  b.change("#p=50", true);
  b.press();
  assert.ok(!b.open());
  assert.equal(b.reading(), "#p=50");
  b.press();
  assert.equal(b.reading(), "#p=1");
});

test("Forward after Back does nothing odd", () => {
  const b = browser();
  b.sheet(true); b.press(); b.press(1); b.settle();
  assert.ok(!b.open(), "the sheet does not come back");
  assert.equal(b.reading(), "#p=1");
  assert.equal(b.at(), 0);
});

test("one sheet after another in the same moment keeps one entry", () => {
  const b = browser();
  b.sheet(true); b.sheet(false); b.sheet(true); b.settle();
  assert.equal(b.urls().length, 2);
  b.press();
  assert.ok(!b.open());
});

test("a reload on a sheet's entry steps off it", () => {
  const b = browser("#p=4", { al: "sheet" }, [["#p=4", { al: "under" }]]);
  b.stack.start(); b.settle();
  assert.equal(b.at(), 0);
  assert.equal(b.reading(), "#p=4");
});

test("with nothing open the reading's entries are as before", () => {
  const b = browser();
  b.change("#p=2");
  assert.deepEqual(b.urls(), ["#p=2"]);
  b.change("#p=3", true);
  assert.deepEqual(b.urls(), ["#p=2", "#p=3"]);
  b.press();
  assert.equal(b.navigated(), 1);
  assert.equal(b.reading(), "#p=2");
});
