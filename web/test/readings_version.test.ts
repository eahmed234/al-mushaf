/** The version the deploy gives the published readings (scripts/readings_version.ts). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { nextVersion, stamp } from "../scripts/readings_version.ts";
import type { DataIndex } from "../src/readings.ts";

const f = (file: string) => ({ file, sha256: file, bytes: 1 });
const index = (edit: (i: DataIndex) => void = () => {}, version?: string, schema = 6): DataIndex => {
  const i: DataIndex = {
    schema, build: { commit: "a", date: "2026-12-28", ...(version ? { version } : {}) }, font: {}, ruku: {}, alifs: {}, ruwat: {},
    parts: [{ words: 1, text: f("t0"), stop: f("s0") }, { words: 1, text: f("t1"), stop: f("s1") }],
    layouts: { madinah15: { pages: [{ ...f("p0"), pages: [1, 32] }], options: { warsh: f("o0") } }, indopak16: { pages: [{ ...f("q0"), pages: [1, 32] }], options: { warsh: f("o1") } } },
    more: { shawahid: f("m0"), search: f("m1") },
  };
  edit(i);
  return i;
};
const DATES = ["data-v6-2026-12-28", "data-v6-2026-12-28.3", "pack-v5-2026-12-27", "app-2026-12-27"];

test("the version of the readings: what changed says which number goes up", () => {
  const next = (edit: (i: DataIndex) => void) => nextVersion(index(edit), index(undefined, "6.2.3"), ["data-v6.2.3"]);
  assert.deepEqual(next(() => {}), { version: "6.2.3", tag: null }, "the same files, whatever commit built them");
  assert.deepEqual(next((i) => { i.build!.commit = "b"; }), { version: "6.2.3", tag: null });
  for (const [what, edit] of Object.entries<(i: DataIndex) => void>({
    "a word": (i) => { i.parts[1].text = f("t9"); }, "a stop": (i) => { i.parts[1].stop = f("s9"); },
    "an option of one layout": (i) => { i.layouts.indopak16.options.warsh = f("o9"); }, "a new reader": (i) => { i.layouts.madinah15.options.hafs = f("o8"); },
    "a stop and a page": (i) => { i.parts[0].stop = f("s9"); i.layouts.madinah15.pages[0].file = "p9"; },
  })) assert.deepEqual(next(edit), { version: "6.3.0", tag: "data-v6.3.0" }, what);
  for (const [what, edit] of Object.entries<(i: DataIndex) => void>({
    "a page": (i) => { i.layouts.indopak16.pages[0].file = "q9"; }, "the verses": (i) => { i.more.shawahid = f("m9"); }, "the font": (i) => { i.font = { file: "x" }; },
  })) assert.deepEqual(next(edit), { version: "6.2.4", tag: "data-v6.2.4" }, what);
});

test("the version of the readings: the first, a new schema, and what is not known", () => {
  assert.deepEqual(nextVersion(index(), index(), DATES), { version: "6.0.0", tag: "data-v6.0.0" }, "tags by date are of no number");
  assert.deepEqual(nextVersion(index(undefined, undefined, 7), null, ["data-v6.4.0"]), { version: "7.0.0", tag: "data-v7.0.0" });
  assert.equal(nextVersion(index(), null, ["data-v6.9.1", "data-v6.10.0", "data-v6.2.0"]).version, "6.11.0", "no live index: taken for a change of the readings, after the highest number, not the last word");
  // published, but the run ended before its tag: the tag is made then
  assert.deepEqual(nextVersion(index(), index(undefined, "6.1.0"), ["data-v6.0.0"]), { version: "6.1.0", tag: "data-v6.1.0" });
  // the site put back to an earlier publish: a number given to other files is not given again
  assert.equal(nextVersion(index((i) => { i.parts[0].text = f("t9"); }), index(undefined, "6.1.0"), ["data-v6.1.0", "data-v6.3.0"]).version, "6.4.0");
  assert.equal(nextVersion(index(), index(undefined, "6.1"), ["data-v6.0.0"]).version, "6.0.1", "broken input: a live version of another form counts for nothing");
});

test("the version is written into the index, and nothing else of it moves", () => {
  const dir = mkdtempSync(join(tmpdir(), "version-")), at = join(dir, "index.json"), live = join(dir, "live.json");
  try {
    writeFileSync(at, JSON.stringify(index()));
    writeFileSync(live, "<!doctype html>");
    assert.equal(stamp(at, live, ["data-v6.1.4"]).version, "6.2.0");
    assert.equal(readFileSync(at, "utf8"), JSON.stringify(index(undefined, "6.2.0")));
    writeFileSync(at, JSON.stringify({ ...index(), build: undefined }));
    assert.throws(() => stamp(at, live, []), /no stamped index/, "broken input");
  } finally { rmSync(dir, { recursive: true }); }
});
