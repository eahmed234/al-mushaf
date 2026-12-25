/** The pages drawn ahead (src/prepared.ts): anything that changes the drawing is a different key, and the cache keeps the
 *  last few used. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { drawingKey, Recent, type Drawing } from "../src/prepared.ts";

const base: Drawing = {
  rawi: "warsh", page: 3, cmp: null, showCmp: false, choice: [{ a: "1", b: "2" }], stops: "joined", atStop: [undefined],
  marks: true, madd: true, ruku: false,
  highlight: false, fit: "justified", painter: "svg", theme: "day", pitch: 1800, size: [382, 836, "", 0, true],
};

test("every field of a drawing changes its key", () => {
  const other: Drawing = {
    rawi: "qalun", page: 4, cmp: "hafs", showCmp: true, choice: [{ a: "1", b: "3" }], stops: "ends", atStop: [{ c: "1" }],
    marks: false, madd: false, ruku: true,
    highlight: true, fit: "natural", painter: "canvas", theme: "night", pitch: 1820, size: [382, 836, "scale", 1.25, true],
  };
  assert.deepEqual(Object.keys(other).sort(), Object.keys(base).sort());
  for (const k of Object.keys(base) as (keyof Drawing)[])
    assert.notEqual(drawingKey({ ...base, [k]: other[k] }), drawingKey(base), k);
  assert.equal(drawingKey({ ...base }), drawingKey(base));
});

test("a choice set in another order is the same drawing", () => {
  assert.equal(drawingKey({ ...base, choice: [{ b: "2", a: "1" }] }), drawingKey(base));
});

test("the cache drops the entry used longest ago", () => {
  const c = new Recent<number>(3);
  c.set("a", 1); c.set("b", 2); c.set("c", 3);
  assert.equal(c.get("a"), 1);
  c.set("d", 4);
  assert.deepEqual(c.keys(), ["c", "a", "d"]);
  assert.equal(c.get("b"), undefined);
  c.delete("a");
  assert.deepEqual(c.keys(), ["c", "d"]);
});
