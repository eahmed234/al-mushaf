/** The whole reading (docs/history-usul-model.md, "Stage 3"): a catalogue with `relations` is judged by its rows on the whole
 *  choice (src/options.ts `readingConflicts`, the port of mushaf_model/relations.py `check`, scope "reading"), and its
 *  rows on the stop by their `binds`; a catalogue without the field (pack/v5 as the old engine builds it) by `binds`
 *  alone, as before. Small catalogues made here for each rule, with the broken input each catches; then the validity
 *  vectors (`render.pack --engine model validity`) of a model build, if one is there, against `globalConflicts`, with
 *  the same broken inputs run on the real rows. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { globalConflicts, globalFixes, readingChoice, type Catalogue } from "../src/options.ts";
import { slimCatalogue, type SlimKey } from "../src/publish.ts";
import { REPO } from "../scripts/node.ts";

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
const ids = (c: Catalogue, ch: Record<string, string>) => [...new Set(globalConflicts(c, ch).map((g) => g.constraint.id))].sort();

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

const MODEL = process.env.MODEL_PACK ?? join(REPO, "build/pack");
const HOW = "build the model packs and their vectors: python3 -m render.pack --engine model --out DIR build (or " +
  "catalogue, over built packs) && python3 -m render.pack --engine model --out DIR validity; then MODEL_PACK=DIR npm test";
interface Vec { keys: [string, string[]][]; waqf: string[] | null; count: number; refused: string; rows: Record<string, string[]>; partial: [Record<string, string>, string[]][] }

function vectorData(): { cats: Map<string, Catalogue>; vec: Record<string, Vec> } | null {
  const f = join(MODEL, "vectors/validity.json");
  if (!existsSync(f)) return null;
  const vec = JSON.parse(readFileSync(f, "utf8")).ruwat as Record<string, Vec>;
  const cats = new Map<string, Catalogue>();
  for (const r of Object.keys(vec)) {
    const c = slimCatalogue(JSON.parse(readFileSync(join(MODEL, `options/${r}.json`), "utf8")));
    if (!c.relations) return null;
    cats.set(r, c);
  }
  return { cats, vec };
}

/** Selection n of the vectors: the keys' wujūh, the last key fastest, the stop label (unset first) fastest of all. */
function selection(v: Vec, n: number): Record<string, string> {
  const out: Record<string, string> = {};
  if (v.waqf) {
    const j = n % (v.waqf.length + 1);
    n = Math.floor(n / (v.waqf.length + 1));
    if (j) out.waqf = v.waqf[j - 1];
  }
  for (let i = v.keys.length - 1; i >= 0; i--) {
    const [k, ws] = v.keys[i];
    out[k] = ws[n % ws.length];
    n = Math.floor(n / ws.length);
  }
  return out;
}

/** Selections where `judge` and the vectors disagree: [full, partial]. */
function mismatches(c: Catalogue, v: Vec, judge = (cat: Catalogue, ch: Record<string, string>) => globalConflicts(cat, ch).length > 0): [number, number] {
  let full = 0, part = 0;
  for (let n = 0; n < v.count; n++) if (judge(c, selection(v, n)) !== (v.refused[n] === "1")) full++;
  for (const [ch, rows] of v.partial) if (judge(c, ch) !== rows.length > 0) part++;
  return [full, part];
}

test("the web's global check equals the whole reading on every selection of the vectors", (t) => {
  const d = vectorData();
  if (!d) { t.skip(`no model build with \`relations\` and vectors at ${MODEL}: ${HOW}`); return; }
  const report: string[] = [];
  for (const [r, v] of Object.entries(d.vec)) {
    const c: Catalogue = d.cats.get(r)!;
    assert.equal(v.refused.length, v.count);
    assert.deepEqual(mismatches(c, v), [0, 0], r);
    for (const [n, rows] of Object.entries(v.rows)) assert.deepEqual(ids(c, selection(v, +n)), rows, `${r} #${n}`);
    for (const [ch, rows] of v.partial) assert.deepEqual(ids(c, ch), rows, `${r} ${JSON.stringify(ch)}`);
    report.push(`${r}: ${v.count} selections (${v.refused.split("").filter((x) => x === "1").length} refused), ${v.partial.length} partial, rows of ${Object.keys(v.rows).length}`);
  }
  console.log(`  ${report.join("; ")}`);
});

test("the vectors catch: binds alone, unset keys skipped, a row dropped, a tuple removed", (t) => {
  const d = vectorData();
  if (!d || !d.vec.warsh) { t.skip(`no model build of Warsh with \`relations\` and vectors at ${MODEL}: ${HOW}`); return; }
  const c = d.cats.get("warsh")!, v = d.vec.warsh;
  const bindsOnly = { ...c };
  delete bindsOnly.relations;
  const [b] = mismatches(bindsOnly, v);
  assert.ok(b > 0, "today's check over binds alone");
  // a made-whole that skips the keys the choice leaves unset: only the set keys (and their ties) on the rows
  const skip = (cat: Catalogue, ch: Record<string, string>) => {
    const only = { ...cat, keys: cat.keys.filter((k) => Object.hasOwn(ch, k.key) || (k.tied_to ?? []).some((p) => Object.hasOwn(ch, p))) };
    return globalConflicts(only, ch).length > 0;
  };
  assert.ok(mismatches(c, v, skip)[1] > 0, "unset keys skipped");
  const drop = structuredClone(c);
  drop.relations!.rows = drop.relations!.rows.filter((x) => x.id !== "warsh_alan_lin_10_91_1");
  assert.ok(mismatches(drop, v)[0] > 0, "a row dropped");
  const cut = structuredClone(c);
  const row = cut.relations!.rows.find((x) => x.id === "warsh_badal_lin")!;
  row.allowed = row.allowed.slice(1);
  assert.ok(mismatches(cut, v)[0] > 0, "a tuple removed");
  console.log(`  binds alone: ${b} of ${v.count} selections differ`);
});
