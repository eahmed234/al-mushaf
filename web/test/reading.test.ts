/** The whole reading: a catalogue with `relations` is judged by its rows on the whole
 *  choice (src/options.ts `readingConflicts`, the port of mushaf_model/relations.py `check`, scope "reading"), and its
 *  rows on the stop by their `binds`; a catalogue without the field by `binds`
 *  alone. Small catalogues made here for each rule, with the broken input each catches; then the validity
 *  vectors (engine/src/validity.rs) of a build, if one is there, against `globalConflicts`, with
 *  the same broken inputs run on the real rows. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { globalConflicts, globalFixes, readingChoice, type Catalogue } from "../src/options.ts";
import type { SlimKey } from "../src/publish.ts";
import { brokenCatalogue, ids, MODEL, partialMismatches, VECTORS_HOW, vectorData } from "./pack_checks.ts";
import { noFailures, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";

const key = (k: string, wujuh: string[], extra: Partial<SlimKey> = {}): SlimKey =>
  ({ key: k, kind: "usul", scope: "rawi", wujuh: wujuh.map((w) => ({ wajh: w, cites: [] })), switchable: wujuh.length > 1, pages: 1, visible_on: [], ...extra });

/** Two keys that never meet on a page (so no binding), one row over them, and a finer key standing for `a`. */
function small(): Catalogue {
  return {
    schema: 5, rawi: "r", pages: [1, 2],
    keys: [key("a", ["x", "y"]), key("b", ["p", "q"]), key("a2", ["x", "y"], { tied_to: ["a"], switchable: false })],
    tied: { a2: ["a"] },
    constraints: { enforced: [{ id: "row", cats: ["a", "b"], allowed: [["x", "p"], ["y", "q"]], cite: ["book 1"], binds: [] }] },
    relations: { scope: "reading", rows: [{ id: "row", over: [{ key: "a" }, { key: "b" }], allowed: [["x", "p"], ["y", "q"]], cite: ["book 1"] }] },
  };
}

test("a row binds on the whole reading though its keys never meet on a page; without `relations`, binds alone (no page: allowed)", () => {
  const c = small();
  assert.deepEqual(ids(c, { a: "y", b: "q" }), []);
  assert.deepEqual(ids(c, { a: "y", b: "p" }), ["row"]);
  const old = { ...c };
  delete old.relations;
  assert.deepEqual(ids(old, { a: "y", b: "p" }), [], "the field-less catalogue keeps today's path (no binding: nothing refused)");
});

test("an unset key reads at its default (a check that skipped unset keys would allow {a: y})", () => {
  const c = small();
  assert.equal(readingChoice(c, { a: "y" }).b, "p");
  assert.deepEqual(ids(c, { a: "y" }), ["row"]);
  assert.deepEqual(ids(c, {}), []);
});

test("a tied key follows the key it is tied to; `also` reads the finer key where the catalogue lacks the key itself", () => {
  const c = small();
  assert.equal(readingChoice(c, { a: "y" }).a2, "y");
  c.relations!.rows = [{ id: "row", over: [{ key: "zz", also: ["a2"] }, { key: "b" }], allowed: [["x", "p"], ["y", "q"]], cite: [] }];
  const g = globalConflicts(c, { a: "y" });
  assert.deepEqual(g.map((x) => x.parts.map((p) => [p.cat, p.key, p.wajh])), [[["zz", "a2", "y"], ["b", "b", "p"]]]);
  c.relations!.rows[0].over[0] = { key: "zz" };   // a position that reads nothing: the row does not bind
  assert.deepEqual(ids(c, { a: "y" }), []);
});

test("a row dropped, a tuple removed: each changes the verdict", () => {
  const c = small();
  assert.deepEqual(ids(c, { a: "x", b: "p" }), []);
  c.relations!.rows[0].allowed = [["y", "q"]];
  assert.deepEqual(ids(c, { a: "x", b: "p" }), ["row"]);
  c.relations!.rows = [];
  assert.deepEqual(ids(c, { a: "y", b: "p" }), []);
});

test("a fix of a whole-reading refusal sets a key of the row, and the fixed choice passes", () => {
  const c = small();
  const fx = globalFixes(c, { a: "y" }, "a");
  assert.ok(fx.length > 0);
  for (const f of fx) assert.deepEqual(ids(c, { a: "y", ...f.set }), []);
  assert.ok(fx.every((f) => !Object.hasOwn(f.set, "a")), "the user's last switch is kept");
});

test("rows on the stop still bind by their pages (`at_stop`) when the catalogue has `relations`", () => {
  const c = small();
  c.keys.push(key("s", ["sakt", "none"]), { ...key("waqf", ["t", "n"]), kind: "waqf" });
  c.constraints.enforced.push({ id: "stop", cats: ["s", "waqf.f"], allowed: [], cite: [], binds: [{
    keys: [["s", ["sakt", "none"]], ["waqf", ["t", "n"]]], tied: {}, as_base: {}, pages: [7],
    at_stop: { cats: ["s", "waqf"], allowed: [["sakt", "t"], ["sakt", "n"], ["none", "n"]] } }] });
  assert.deepEqual(ids(c, { s: "none" }), []);                      // no label chosen: the stop takes the form allowed
  assert.deepEqual(ids(c, { s: "none", waqf: "t" }), ["stop"]);
  const g = globalConflicts(c, { s: "none", waqf: "t" });
  assert.deepEqual(g.map((x) => x.pages), [[7]]);
  const noStop = small();
  noStop.constraints.enforced.push({ ...c.constraints.enforced[1], binds: [{ ...c.constraints.enforced[1].binds[0], at_stop: undefined }] });
  assert.deepEqual(ids(noStop, { a: "x", b: "p" }), [], "a binding not on the stop is the relation's, not read again");
});

// --- the validity vectors of a model build -------------------------------------------------------------------
// (the vectors' file, `selection` and the checks are in test/pack_checks.ts; they run over the vectors in
// test/corpus.ts, unit `reading`: ranges of selections of each rāwī, and for Warsh the four broken inputs below)

const HOW = VECTORS_HOW;

pageTest("the web's global check equals the whole reading on every selection of the vectors", async (t) => {
  const d = vectorData();
  if (!d) { t.skip(`no model build with \`relations\` and vectors at ${MODEL()}: ${HOW}`); return; }
  const r = await usable("reading");
  noFailures(r, "vectors");
  const report: string[] = [];
  for (const [rawi, v] of Object.entries(d.vec).sort(([a], [b]) => (a < b ? -1 : 1))) {
    const full = Object.entries(r.contrib).filter(([id]) => id.startsWith(`${rawi}|full|`)).map(([, c]) => c as { n: number; refused: number });
    assert.equal(full.reduce((a, c) => a + c.n, 0), v.count, `${rawi}: every selection was checked`);
    const rows = r.contrib[`${rawi}|rows`] as { partial: number; rows: number };
    report.push(`${rawi}: ${v.count} selections (${full.reduce((a, c) => a + c.refused, 0)} refused), ${rows.partial} partial, rows of ${rows.rows}`);
  }
  console.log(`  ${report.join("; ")}`);
});

pageTest("the vectors catch: binds alone, unset keys skipped, a row dropped, a tuple removed", async (t) => {
  const d = vectorData();
  if (!d || !d.vec.warsh) { t.skip(`no model build of Warsh with \`relations\` and vectors at ${MODEL()}: ${HOW}`); return; }
  const r = await usable("reading");
  noFailures(r, "vectors");
  const sum = (kind: string) => Object.entries(r.contrib).filter(([id]) => id.startsWith(`warsh|${kind}|`)).reduce((a, [, c]) => a + (c as number), 0);
  // (since 2026-12-23 no full selection of Warsh's tells the check over binds alone from the whole reading, three partial choices do)
  const binds = partialMismatches(brokenCatalogue("binds", d.cats.get("warsh")!), d.vec.warsh);
  assert.ok(sum("binds") + binds > 0, "today's check over binds alone");
  assert.ok(sum("skip") > 0, "unset keys skipped");
  assert.ok(sum("drop") > 0, "a row dropped");
  assert.ok(sum("cut") > 0, "a tuple removed");
  console.log(`  binds alone: ${sum("binds")} of ${d.vec.warsh.count} selections differ, ${binds} of ${d.vec.warsh.partial.length} partial choices`);
});

test("the vectors catch a dropped row of a key left out of the full run", (t) => {
  const d = vectorData();
  const v = d?.vec.warsh;
  if (!d || !v) { t.skip(`no model build of Warsh with \`relations\` and vectors at ${MODEL()}: ${HOW}`); return; }
  const c = d.cats.get("warsh")!;
  assert.ok(v.left.length > 0, "Warsh has keys left out");
  for (const [key] of v.left) {
    const broken = structuredClone(c);
    broken.relations!.rows = broken.relations!.rows.filter((r) => !r.over.some((p) => p.key === key));
    assert.ok(partialMismatches(broken, v) > 0, `${key}: its rows dropped`);
  }
});
