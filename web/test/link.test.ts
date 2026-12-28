/** F24: a link naming a rāwī the app does not have gets a plain notice naming the reading shown instead; a link naming
 *  one it has gets none. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { requestedRawi, unknownRawiNotice } from "../src/link.ts";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { buildRuwat, rawiOf, readingFor } from "../src/ruwat.ts";
import { decodeHash } from "../src/options.ts";
import { seal } from "../src/letters.ts";
import { REPO } from "../scripts/node.ts";

/** The twenty ids the app has (what `site.json ruwat` lists; from mushaf_core/ruwat.py and data/readers.yaml). */
const known = new Set(buildRuwat(readFileSync(join(REPO, "mushaf_core/ruwat.py"), "utf8"), readFileSync(join(REPO, "data/readers.yaml"), "utf8")).map((r) => r.id));
const has = (id: string) => known.has(id);

test("the rāwī a link asks for: the hash's r=, else ?rawi=, else none", () => {
  assert.equal(requestedRawi("#r=nonesuch&p=3", ""), "nonesuch");
  assert.equal(requestedRawi("", "?rawi=nonesuch"), "nonesuch");
  assert.equal(requestedRawi("#p=3&r=qalun", "?rawi=warsh"), "qalun", "the hash wins");
  assert.equal(requestedRawi("#p=3", ""), null);
  assert.equal(requestedRawi("", ""), null);
  assert.equal(requestedRawi("#r=&p=3", ""), null);
  assert.equal(requestedRawi("#r=%E0%A4%A", ""), "%E0%A4%A", "a bad percent sequence is kept as written");
});

test("an unknown rāwī gives a notice naming the reading shown; a known one gives none", () => {
  assert.ok(known.size === 20 && has("warsh") && has("hafs"), "the published ruwāt are the twenty");
  const n = unknownRawiNotice(requestedRawi("#r=nonesuch&p=3", ""), has, "Warsh ʿan Nāfiʿ");
  assert.ok(n && n.includes("nonesuch") && n.includes("Warsh ʿan Nāfiʿ"), String(n));
  assert.ok(unknownRawiNotice(requestedRawi("", "?rawi=nonesuch"), has, "Warsh ʿan Nāfiʿ"));
  // every rāwī the app has: no notice; no rāwī named: no notice
  for (const id of known) assert.equal(unknownRawiNotice(requestedRawi(`#r=${id}&p=3`, ""), has, "x"), null, id);
  assert.equal(unknownRawiNotice(requestedRawi("#p=3", ""), has, "x"), null);
  // a case or a spelling that is not the id is not the rāwī
  assert.ok(unknownRawiNotice("Warsh", has, "x"));
});

test("an id with ways this app does not have opens the rāwī's own reading, and only his", () => {
  for (const id of known) assert.ok(!id.includes("-") && rawiOf(id) === id && readingFor(`${id}-elsewhere`, has) === id, id);
  assert.equal(readingFor("hafs-tayyibah", (id) => has(id) || id === "hafs-tayyibah"), "hafs-tayyibah", "ways that are here are read");
  for (const id of ["nonesuch", "nonesuch-tayyibah", "-hafs", "hafs_tayyibah", ""]) assert.equal(readingFor(id, has), null, id);
  assert.equal(decodeHash("#r=hafs&cmp=hafs-tayyibah", () => undefined).cmp, "hafs-tayyibah");
  assert.equal(seal("hafs-tayyibah", true), seal("hafs", true));
  assert.ok(seal("hafs", true) && !seal("nonesuch-tayyibah", true));
});

test("the bad id is escaped and cut short in the notice", () => {
  const evil = `<img src=x onerror="alert(1)">&`;
  const n = unknownRawiNotice(requestedRawi("#r=" + encodeURIComponent(evil), ""), has, "Warsh <b>");
  assert.ok(n && !n.includes("<img") && !n.includes("<b>") && !n.includes(`"alert`), String(n));
  assert.ok(n.includes("&lt;img"), n);
  const long = unknownRawiNotice("x".repeat(500), has, "W")!;
  assert.ok(long.length < 200 && long.includes("…"), String(long.length));
});
