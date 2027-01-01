/** The words a choice changed, marked for a moment (src/flash.ts): which, and for how long. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { FLASH_MS, flashKey, flashed, type Flash } from "../src/flash.ts";
import type { PageView } from "../src/layout.ts";
import { loadView } from "../scripts/node.ts";

const before = loadView("warsh", 3);
/** The page with its first word written otherwise. */
const after: PageView = structuredClone(before);
const word = after.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((i) => i.t === "word")!;
if (word.t === "word") word.text = `${word.text}x`;

test("only the words read otherwise than before the press are marked, and only for its moment", () => {
  const key = flashKey("warsh", 3), flash: Flash = { was: new Map([[key, before]]), at: 1000 };
  assert.deepEqual([...flashed(flash, key, after, 1000).slots], [word.slot]);
  assert.deepEqual(flashed(flash, key, after, 1500).since, 500);
  assert.equal(flashed(flash, key, after, 1000 + FLASH_MS).slots.size, 0, "the moment is over");
  assert.equal(flashed(flash, flashKey("warsh", 4), after, 1000).slots.size, 0, "another page");
  assert.equal(flashed(null, key, after, 1000).slots.size, 0);
  assert.equal(flashed({ was: flash.was, at: null }, key, after, 5000).slots.size, 1, "not yet drawn: none of the moment has gone");
  // broken: a page held after the press has nothing to tell it by
  assert.equal(flashed({ was: new Map([[key, after]]), at: 1000 }, key, after, 1000).slots.size, 0);
});

test("a word gone to is marked on the page that has it, as it is read", () => {
  const flash: Flash = { was: new Map(), at: null, only: new Set([word.t === "word" ? word.slot : ""]) };
  assert.deepEqual([...flashed(flash, flashKey("warsh", 3), before, 0).slots], [...flash.only!]);
  assert.equal(flashed(flash, flashKey("warsh", 4), loadView("warsh", 4), 0).slots.size, 0, "a page without it starts no moment");
  assert.equal(flashed({ ...flash, at: 0 }, flashKey("warsh", 3), before, FLASH_MS).slots.size, 0);
  // broken: told as a choice's marks are, by what the page read before, nothing is marked on a page just gone to
  assert.equal(flashed({ was: flash.was, at: null }, flashKey("warsh", 3), before, 0).slots.size, 0);
});
