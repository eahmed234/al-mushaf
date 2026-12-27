/** The stop on a word (src/stops.ts, engine/src/stops.rs): the built stop data put on the page pack it was made against.
 *  Each test feeds an input that must not get through (a form refused, an option that changes the word, a failed or
 *  missing download, data made against another pack page) and checks what is drawn or said. Needs build/pack and
 *  build/stop (`./mushaf build`); the stop data of a rāwī not built is skipped. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, mkdirSync, mkdtempSync, writeFileSync, rmSync } from "node:fs";
import { join, dirname } from "node:path";
import { tmpdir } from "node:os";
import { bundleOf, changedSlots, defaultView, resolve, type Pack } from "../src/pack.ts";
import { useStopBase, useStopStore, baseHash, chosenValue, composed, merged, StopData, stopBlockers, stopForms, stopItems, stoppedView, stopSlots, stopStarts, stopValues, stopWays, waysAt, STOP_SCHEMA, type StopBundle, type StopIndex, type StopRow } from "../src/stops.ts";
import { baseProblems, publishStops, stopHeaders, stopTree, stopTreeProblems } from "../scripts/stop_contract.ts";
import { REPO } from "../scripts/node.ts";
import { MemoryStorage } from "../src/store.ts";
import { SideStore, type SideSeed } from "../src/side_store.ts";
import { loadPack } from "./packs.ts";

const STOP_ROOT = join(process.env.STOP_DIR ?? join(REPO, "build/stop"), "madinah15");
function loadStops(rawi: string, page: number): StopBundle | null {
  const f = join(STOP_ROOT, rawi, `${bundleOf(page)}.json`);
  return existsSync(f) ? JSON.parse(readFileSync(f, "utf8")) : null;
}
const built = (rawi: string, page: number) => loadStops(rawi, page)?.pages[String(page)] ? loadStops(rawi, page)! : null;
const word = (v: ReturnType<typeof resolve>, slot: string) =>
  v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((it) => it.t === "word" && it.slot === slot) as { text: string | null } | undefined;

// Khalaf ʿan Ḥamzah p3: 2:6:4 (four forms: a final hamzah after an alif), 2:11:1 (two forms, the first the default)
const K = { rawi: "khalaf_an_hamzah", page: 3 };

test("a stop redraws its words and nothing else; Read on is the page again", { skip: !built(K.rawi, K.page) && "no stop data for Khalaf p3" }, () => {
  const pack = loadPack(K.rawi, K.page), b = built(K.rawi, K.page)!;
  const plain = resolve(pack, {});
  let n = 0;
  for (const [slot, row] of Object.entries(b.pages[String(K.page)].stops)) {
    for (let i = 0; i < row.f.length; i++) {
      if (!row.f[i][2]) { assert.throws(() => stoppedView(pack, {}, b, row, i)); continue; }
      const v = stoppedView(pack, {}, b, row, i);
      const moved = changedSlots(plain, v);
      for (const s of moved) assert.ok(Object.hasOwn(row.f[i][2]!, s), `${slot} form ${i}: ${s} changed but is not the stop's`);
      for (const s of Object.keys(row.f[i][2]!)) assert.ok(moved.has(s), `${slot} form ${i}: ${s} listed but drawn the same`);
      assert.deepEqual(stopSlots(row, i, slot)[0], slot);
      n++;
    }
  }
  assert.ok(n > 50, `${n} stops drawn`);
  // the way back: the page without the stop is the page as it was
  assert.deepEqual(resolve(pack, {}), plain);
});

test("a word with one form says how its end is read, from the bundle's own words", { skip: !built(K.rawi, K.page) && "no stop data" }, () => {
  const b = built(K.rawi, K.page)!, st = b.pages[String(K.page)].stops;
  const ends = Object.values(st).filter((r) => r.e);
  assert.ok(ends.length > 50);
  for (const r of ends) assert.ok(b.ends?.[r.e!]?.en.startsWith("Written the same"), r.e);
  assert.ok(!st["2:6:4"].e, "a word with named forms has none");
  const bad = structuredClone(b);
  bad.ends!["tanwin"].cites = ["wafi 177: قال"];
  assert.ok(!publishStops(bad, "t").includes("قال"));
  bad.ends!["tanwin"].cites = ["قال 1"];
  assert.throws(() => publishStops(bad, "t"), /book text/);
});

/** A bundle of one word with two forms, the second alone with ways (no built data needed). */
const wayBundle = (): StopBundle => ({
  schema: STOP_SCHEMA, rawi: "hafs", layout: "madinah15", bundle: "p001-008", pack: 5, labels: {}, items: [], keys: [],
  ways: [[[["sukun", "qasr"], ["sukun", "ishba"]], [["ishmam", "qasr"], ["rawm", "qasr"]], "ha", ["wafi 178: قال", "budur 15"]]],
  way_labels: { ends: { sukun: { ar: "الإسكان", en: "bare sukūn" }, ishmam: { en: "ishmām" } }, lengths: { qasr: { en: "qaṣr" }, ishba: { en: "ṭūl" } } },
  why: { ha: "It ends in a pronoun's hāʾ." },
  pages: { "1": { base: "0", stops: { "1:1:1": { f: [["a", [], {}], ["b", [], {}]], w: [null, 0] }, "1:1:2": { f: [[null, [], {}]] } } } },
} as unknown as StopBundle);

test("the ways of a stop's end: one entry an end, the first the default, the second madhhab's marked, per form", () => {
  const b = wayBundle(), st = b.pages["1"].stops;
  assert.equal(stopWays(b, st["1:1:1"], 0), null, "the form the data says nothing of");
  assert.equal(stopWays(b, st["1:1:2"], 0), null, "a row with no ways");
  const w = stopWays(b, st["1:1:1"], 1)!;
  assert.deepEqual(w.ways.map((x) => [x.end, x.lengths.map((l) => l.length), x.isDefault, x.second]),
    [["sukun", ["qasr", "ishba"], true, false], ["ishmam", ["qasr"], false, true], ["rawm", ["qasr"], false, true]]);
  assert.equal(w.ways[0].labels?.en, "bare sukūn");
  assert.equal(w.ways[2].labels, null, "an end with no label says its id, it is not dropped");
  assert.equal(w.why, "It ends in a pronoun's hāʾ.");
  // data of before the ways, or a broken index: nothing said, nothing thrown
  const old = wayBundle(); delete old.ways; delete old.way_labels; delete old.why;
  assert.equal(stopWays(old, st["1:1:1"], 1), null);
});

test("the ways of an end after a badal follow the length the reader chose for it", () => {
  const b = wayBundle(), row: StopRow = { f: [[null, [], {}]], w: [0], l: ["badal", [["qasr", 0], ["tul", 1]]] };
  b.ways!.push([[["sukun", "ishba"]], [], null, ["budur 22"]]);
  const lengths = (choice?: Record<string, string>) => stopWays(b, row, 0, choice)!.ways[0].lengths.map((l) => l.length);
  assert.deepEqual(lengths({ badal: "tul" }), ["ishba"]);
  assert.deepEqual(lengths({ badal: "qasr" }), ["qasr", "ishba"]);
  assert.deepEqual([lengths(), lengths({ badal: "none" }), lengths({ madd_arid: "tul" })], [["qasr", "ishba"], ["qasr", "ishba"], ["qasr", "ishba"]], "no choice of it: the default's");
  assert.equal(waysAt({ f: row.f }, 0, { badal: "tul" }), null);
});

test("2:14:16 for Warsh, as built: three lengths, two with tawassuṭ of the badal, one with its ṭūl (budur 22)", { skip: !built("warsh", 3) && "no stop data" }, () => {
  const b = built("warsh", 3)!, row = b.pages["3"].stops["2:14:16"];
  const lengths = (badal: string) => stopWays(b, row, 0, { badal })!.ways.map((x) => [x.end, ...x.lengths.map((l) => l.length)]);
  assert.deepEqual([lengths("qasr"), lengths("tawassut"), lengths("tul")],
    [[["sukun", "ishba", "tawassut", "qasr"]], [["sukun", "ishba", "tawassut"]], [["sukun", "ishba"]]]);
  assert.ok(row.k!.some((k) => b.keys[k][0] === "badal"), "the stop is not drawn with another length than the default");
});

test("the ways are published with their pages only; book text or a working note in them fails", () => {
  const x = JSON.parse(publishStops(wayBundle(), "t"));
  assert.deepEqual(x.ways[0][3], ["wafi 178", "budur 15"]);
  const cite = wayBundle(); cite.ways![0][3] = ["قال 1"];
  assert.throws(() => publishStops(cite, "t"), /book text/);
  const note = wayBundle(); note.why!.ha = "ruled 2026-12-05";
  assert.throws(() => publishStops(note, "t"), /working note/);
});

test("the word before a page is published with its pages only; book text in it fails", () => {
  const b = wayBundle(), first = (cites: string[]) => { b.pages["1"].b = ["1:0:9", { f: [[null, ["wafi 9"], {}]], n: [["a", cites, {}]] }] as never; return b; };
  assert.deepEqual(JSON.parse(publishStops(first(["wafi 178: قال"]), "t")).pages["1"].b[1].n[0][1], ["wafi 178"]);
  assert.throws(() => publishStops(first(["قال 1"]), "t"), /book text/);
});

test("a default other than the first listed is put first (no stop of the data has one since 2026-12-23)", () => {
  const b = wayBundle(), row = b.pages["1"].stops["1:1:1"];
  assert.deepEqual(stopForms(b, row).map((f) => [f.i, f.isDefault]), [[0, true], [1, false]]);
  assert.deepEqual(stopForms(b, { ...row, d: 1 }).map((f) => [f.i, f.isDefault]), [[1, true], [0, false]]);
});

test("the forms: the default first, then the engine's order; labels from the bundle", { skip: !built(K.rawi, K.page) && "no stop data" }, () => {
  const b = built(K.rawi, K.page)!, st = b.pages[String(K.page)].stops;
  const five = stopForms(b, st["2:6:4"]);   // (the ibdāl with madd, tawassuṭ and qaṣr, and the rawm with two: wafi 115, 117)
  assert.equal(five.length, 5);
  assert.deepEqual(five.map((f) => f.i), [0, 1, 2, 3, 4]);
  assert.ok(five.every((f) => f.labels?.en), "every form labelled");
  const f = stopForms(b, st["2:11:1"]);
  assert.ok(f.length > 1);
  assert.deepEqual(f.map((x) => [x.i, x.isDefault]), f.map((_, i) => [i, i === 0]), "the first of the list is the default");
  // two forms drawn differently: the word's letters differ between them
  const pack = loadPack(K.rawi, K.page);
  const texts = new Set(five.map((x) => word(stoppedView(pack, {}, b, st["2:6:4"], x.i), "2:6:4")!.text));
  assert.ok(texts.size > 1);
});

test("an option that changes the stopped word, or a key of the stop itself, blocks the stop", { skip: !built(K.rawi, K.page) && "no stop data" }, () => {
  const pack = loadPack(K.rawi, K.page), b = built(K.rawi, K.page)!;
  const rows = Object.entries(b.pages[String(K.page)].stops);
  for (const [, row] of rows) assert.deepEqual(stopBlockers(pack, {}, b, row), []);
  // a stop key at another wajh than the default the forms were read at, but the length of the madd before the stopped
  // letter, which a stop only names (below)
  const keyOf = (r: StopRow, said: boolean) => (r.k ?? []).find((k) => (b.keys[k][0] === "madd_arid") === said);
  const withKey = rows.find(([, r]) => keyOf(r, false) !== undefined)![1], withLength = rows.find(([, r]) => keyOf(r, true) !== undefined)![1];
  const [key, wujuh] = b.keys[keyOf(withKey, false)!];
  assert.deepEqual(stopBlockers(pack, { [key]: wujuh[1] }, b, withKey), [key]);
  assert.deepEqual(stopBlockers(pack, { [key]: wujuh[0] }, b, withKey), []);
  assert.deepEqual(stopBlockers(pack, { madd_arid: "qasr" }, b, withLength), []);
  // a key of the page pack that a redrawn word depends on (its `var`)
  for (const [, row] of rows) {
    const slots = Object.keys(row.f[row.d ?? 0][2] ?? {}).filter((s) => pack.var[s]);
    const dep = slots.flatMap((s) => pack.var[s][0]).find((d) => pack.keys[d][2] === "u" && pack.keys[d][1].length > 1);
    if (dep === undefined) continue;
    const [name, w] = pack.keys[dep];
    assert.ok(stopBlockers(pack, { [name]: w[1] }, b, row).includes(name));
    return;
  }
  assert.fail("no redrawn word on the page depends on a switchable key");
});

test("the length of the madd before a stop is the reader's own in the rule, with the bar of a rule that is not Ḥafṣ's", { skip: !built(K.rawi, K.page) && "no stop data" }, () => {
  const pack = loadPack(K.rawi, K.page), b = built(K.rawi, K.page)!;
  const rule = (v: ReturnType<typeof resolve>, slot: string) => v.rules.find((r) => r.slot === slot && r.cat === "madd_arid")!;
  let n = 0;
  for (const [slot, row] of Object.entries(b.pages[String(K.page)].stops)) {
    const at = (choice: Record<string, string>) => stoppedView(pack, choice, b, row, row.d ?? 0);
    const plain = at({}), short = at({ madd_arid: "qasr" }), it = (v: typeof plain) => word(v, slot) as unknown as { text: string; bars?: number[] };
    if (!rule(plain, slot)) continue;
    assert.deepEqual([rule(plain, slot).wajh, rule(short, slot).wajh, rule(short, slot).differs], ["ishba", "qasr", true], slot);
    assert.equal(it(short).text, it(plain).text, slot);
    assert.ok(it(short).bars!.includes(rule(short, slot).id) && !it(plain).bars?.includes(rule(plain, slot).id), slot);
    // (a value the stops do not have is not written in)
    assert.deepEqual(at({ madd_arid: "none" }).rules, plain.rules);
    n++;
  }
  assert.ok(n > 20, `${n} stops with the length`);
});

test("Python's base hash is the pack page view's (canonical JSON in both)", { skip: !built(K.rawi, K.page) && "no stop data" }, async () => {
  for (const [rawi, page] of [[K.rawi, K.page], ["hisham", 300], ["khallad", 120], ["khalaf_an_hamzah", 604]] as const) {
    const b = built(rawi, page);
    if (!b) continue;
    assert.equal(await baseHash(loadPack(rawi, page)), b.pages[String(page)].base, `${rawi} p${page}`);
  }
});

test("merged puts a delta on the page's item: fields replaced, a null field taken out", () => {
  const base = { t: "word", slot: "1:1:1", text: "a", marks: [{ rule: "1:1:1#0", cp: [[0, 1]] }] };
  assert.deepEqual(merged(base, { text: "b", marks: null }), { t: "word", slot: "1:1:1", text: "b" });
  assert.deepEqual(merged(base, {}), base);
});

/** A fake site for StopData: the index and bundles of Khalaf p1-8 as published. */
function site(b: StopBundle) {
  const text = publishStops(b, "test");
  const tree = stopTree("madinah15", 5, { [`${b.rawi}/${b.bundle}`]: text });
  const files: Record<string, unknown> = { [`stop/v${STOP_SCHEMA}/index.json`]: tree.index };
  for (const [f, t] of tree.files) files[`stop/v${STOP_SCHEMA}/${f}`] = JSON.parse(t);
  return { index: tree.index as StopIndex, files };
}

test("a stop bundle of another layout is neither published into a tree nor passed in one", () => {
  const text = JSON.stringify({ schema: STOP_SCHEMA, pack: 5, layout: "madinah15", rawi: "hafs", bundle: "p001-008", pages: { "1": {} } });
  const bundles = { "hafs/p001-008": text };
  assert.throws(() => stopTree("indopak13", 5, bundles), /of madinah15, publishing indopak13/);
  assert.match(stopHeaders("indopak13", "/indopak13"), /^\/indopak13\/stop\/v1\/indopak13\/\*\n/);
  const root = mkdtempSync(join(tmpdir(), "stops-"));
  try {
    const dir = join(root, `v${STOP_SCHEMA}`), t = stopTree("madinah15", 5, bundles);
    for (const [f, x] of t.files) { mkdirSync(dirname(join(dir, f)), { recursive: true }); writeFileSync(join(dir, f), x); }
    writeFileSync(join(dir, "index.json"), JSON.stringify(t.index));
    assert.deepEqual(stopTreeProblems(dir), []);
    writeFileSync(join(dir, "index.json"), JSON.stringify({ ...t.index, layout: "indopak13" }));
    assert.deepEqual(stopTreeProblems(dir), ["hafs/p001-008: the file is of madinah15, the index of indopak13"]);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test("StopData: a failed download says so and is tried again; a missing rāwī or page is 'unbuilt'; another build 'stale'", { skip: !built(K.rawi, K.page) && "no stop data" }, async () => {
  const b = built(K.rawi, K.page)!, pack = loadPack(K.rawi, K.page);
  const { files } = site(b);
  let down = true, asked = 0;
  const data = new StopData(async (path) => {
    asked++;
    if (down) throw new Error("offline");
    if (!Object.hasOwn(files, path)) throw new Error(`${path}: HTTP 404`);
    return structuredClone(files[path]);
  });
  assert.equal(data.covers(K.rawi, K.page), null, "nothing known before the index is in");
  await assert.rejects(data.lookup(pack, "2:6:4"), /offline/);
  assert.equal(data.covers(K.rawi, K.page), null, "a failed index: the control stays, a press says it failed");
  down = false;
  const got = await data.lookup(pack, "2:6:4");
  assert.equal(got.kind, "ok");
  assert.ok(asked >= 3, "the index fetched again after the failure");
  if (got.kind === "ok") assert.equal(got.row!.f.length, 5);
  // a word drawn the same at a stop: ok with no row
  const same = Object.keys(defaultView(pack).lines.flatMap((l) => (l.type === "text" ? l.items : [])).reduce((o, it) => (it.t === "word" ? { ...o, [it.slot]: 1 } : o), {} as Record<string, number>))
    .find((s) => !b.pages[String(K.page)].stops[s]);
  if (same) { const g = await data.lookup(pack, same); assert.equal(g.kind, "ok"); if (g.kind === "ok") assert.equal(g.row, null); }
  assert.equal((await data.lookup(loadPack("warsh", 3), "2:6:4")).kind, "unbuilt");
  // the card offers no stop where the index has no data for the rāwī's page
  assert.equal(data.covers(K.rawi, K.page), true);
  assert.equal(data.covers("warsh", 3), false);
  assert.equal(data.covers(K.rawi, 9), false);
  const other: Pack = { ...pack, view: { ...pack.view, lines: pack.view.lines.slice(1) } };
  assert.equal((await data.lookup(other, "2:6:4")).kind, "stale");
  // a bundle file that went missing (a deploy between the index and the file): the lookup fails, the next one tries again
  const fresh = new StopData(async (path) => { if (path.endsWith(".json") && !path.endsWith("index.json")) throw new Error(`${path}: HTTP 404`); return structuredClone(files[path]); });
  await assert.rejects(fresh.lookup(pack, "2:6:4"), /HTTP 404/);
});

test("the publish refuses stops made against another pack page, and book text in a cite", { skip: !built(K.rawi, K.page) && "no stop data" }, () => {
  const b = built(K.rawi, K.page)!;
  const pk = JSON.parse(readFileSync(join(REPO, "build/pack/madinah15", K.rawi, `${b.bundle}.json`), "utf8"));
  assert.deepEqual(baseProblems(b, pk, "t").filter((x) => x.includes(`page ${K.page}:`)), []);
  const changed = structuredClone(pk);
  changed.pages[String(K.page)].view.lines[1].items[0].text += "ٰ";
  assert.equal(baseProblems(b, changed, "t").filter((x) => x.includes(`page ${K.page}:`)).length, 1);
  assert.equal(baseProblems(b, null, "t").length, 1);
  const bad = structuredClone(b);
  const row = Object.values(bad.pages[String(K.page)].stops).find((r) => r.f[0][1].length)!;
  row.f[0][1] = ["wafi 114: قال"];   // a quotation after the page: reduced away
  assert.ok(!/قال/.test(publishStops(bad, "t")));
  row.f[0][1] = ["قال 114"];
  assert.throws(() => publishStops(bad, "t"), /book text/);
});

// a small stop bundle made by hand: x's stop, then two ways to start on y
const mini = () => {
  const w = (slot: string, text: string) => ({ t: "word", slot, text });
  const pack = {
    rawi: "x", page: 1, keys: [["badal", ["qasr", "tul"], "u"]], var: { y: [[0], {}] }, tied: {}, constraints: [], as_base: {},
    view: { lines: [{ type: "text", items: [w("x", "X"), w("y", "Y"), w("z", "Z")] }] },
  } as unknown as Pack;
  const row: StopRow = {
    f: [[null, [], { x: 0, y: 1 }]],
    n: [["asl", ["wafi 107-109"], {}], ["lam", ["wafi 108"], { y: 2 }]],
  };
  const b = {
    labels: {}, starts: { asl: { en: "on the original form" }, lam: { en: "from the lām" } }, keys: [],
    items: [{ text: "X." }, { text: "Y1" }, { text: "Y2" }], pages: { 1: { base: "", stops: { x: row } } },
  } as unknown as StopBundle;
  return { pack, row, b };
};

test("the ways to start on the next word: the default is the form's own, another's items go over them", () => {
  const { pack, row, b } = mini();
  assert.deepEqual(stopStarts(b, row).map((f) => [f.label, f.labels?.en, f.isDefault]), [["asl", "on the original form", true], ["lam", "from the lām", false]]);
  assert.deepEqual(stopStarts(b, { f: row.f }), []);
  const plain = { ...pack, var: {} } as Pack;
  const at = (start: number) => ["x", "y", "z"].map((s) => word(stoppedView(plain, {}, b, row, 0, start), s)!.text);
  assert.deepEqual(at(0), ["X.", "Y1", "Z"]);
  assert.deepEqual(at(1), ["X.", "Y2", "Z"]);
  assert.deepEqual(stopSlots({ f: [[null, [], {}]], n: row.n }, 0, "x", 1), ["x", "y"]);
  // an option on the next word blocks the way that redraws it, where the stop itself does not
  const alone: StopRow = { ...row, f: [[null, [], { x: 0 }]] };
  assert.deepEqual(stopBlockers(pack, { badal: "tul" }, b, alone, 0), []);
  assert.deepEqual(stopBlockers(pack, { badal: "tul" }, b, alone, 1), ["badal"]);
});

test("the cites of a start and of a new start's place are published as book and page, and book text is refused", () => {
  const { row, b } = mini();
  row.r = [["x", "Y", ["wafi 182: قال"]]];
  const out = JSON.parse(publishStops(b, "t")).pages["1"].stops.x;
  assert.deepEqual([out.r[0], out.n[1][1]], [["x", "Y", ["wafi 182"]], ["wafi 108"]]);
  row.n![1][1] = ["قال 1"];
  assert.throws(() => publishStops(b, "t"), /book text/);
});

test("the word's own option at a stop: the default is the form's own, another value's items go over them", () => {
  const { pack, row, b } = mini();
  row.o = ["m", [["fath", ["wafi 160"], {}], ["imala", ["wafi 160"], { x: 3 }]]];
  b.items.push({ text: "X~" });
  b.by_names = { m: { fath: { en: "first" }, imala: { en: "second" } } };
  assert.deepEqual(stopValues(b, row).map((v) => [v.label, v.labels?.en, v.isDefault]), [["fath", "first", true], ["imala", "second", false]]);
  assert.deepEqual(stopValues(b, { f: row.f }), []);
  const plain = { ...pack, var: {} } as Pack;
  const at = (start: number, value: number) => ["x", "y", "z"].map((s) => word(stoppedView(plain, {}, b, row, 0, start, value), s)!.text);
  assert.deepEqual([at(0, 0), at(0, 1), at(1, 1)], [["X.", "Y1", "Z"], ["X~", "Y1", "Z"], ["X~", "Y2", "Z"]]);
  assert.equal(stopItems({ ...row, f: [["r", [], null]] }, 0, 0, 1), null, "a refused form stays refused");
  // what was chosen on another word holds here; a value or key this word does not have leaves the default
  assert.deepEqual(([{ m: "imala" }, { m: "fath" }, { m: "none" }, { other: "imala" }, undefined] as (Record<string, string> | undefined)[]).map((c) => chosenValue(row, c)), [1, 0, 0, 0, 0]);
  assert.deepEqual([chosenValue({ f: row.f }, { m: "imala" }), chosenValue(null, { m: "imala" })], [0, 0]);
});

test("the cites and names of the word's own option are published as the rest, and book text is refused", () => {
  const of = () => { const { row, b } = mini(); row.o = ["m", [["fath", ["wafi 160: قال"], {}]]]; b.by_names = { m: { fath: { en: "first" } } }; return { row, b }; };
  const good = of();
  assert.deepEqual(JSON.parse(publishStops(good.b, "t")).pages["1"].stops.x.o, ["m", [["fath", ["wafi 160"], {}]]]);
  const cite = of();
  cite.row.o![1][0][1] = ["قال 1"];
  assert.throws(() => publishStops(cite.b, "t"), /book text/);
  const name = of();
  (name.b.by_names!.m.fath as Record<string, string>).note = "x";
  assert.throws(() => publishStops(name.b, "t"));
});

// al-Qāriʿah: 101:1:1 ends in a letter only the second madhhab tilts, 101:7:4 in one both do (wafi 158-160)
const Q = { rawi: "abul_harith", page: 600 };

test("al-Kisāʾī's two madhhabs at a stop: the page joined has no sign, the stop draws the one chosen", { skip: !built(Q.rawi, Q.page) && "no stop data for Abū al-Ḥārith p600" }, () => {
  const IMALA = "\u065c", tilted = (v: ReturnType<typeof resolve>, s: string) => word(v, s)!.text!.includes(IMALA);
  const pack = loadPack(Q.rawi, Q.page), b = built(Q.rawi, Q.page)!, st = b.pages[String(Q.page)].stops;
  const joined = resolve(pack, {});
  const draw = (s: string, chosen: Record<string, string>) => stoppedView(pack, {}, b, st[s], 0, 0, chosenValue(st[s], chosen));
  const [key] = st["101:1:1"].o!;
  assert.ok(!tilted(joined, "101:1:1") && !tilted(joined, "101:7:4"));
  assert.deepEqual([{}, { [key]: "imala" }].map((c) => tilted(draw("101:1:1", c), "101:1:1")), [false, true]);
  assert.deepEqual([{}, { [key]: "imala" }].map((c) => tilted(draw("101:7:4", c), "101:7:4")), [true, true]);
  for (const s of ["101:1:1", "101:7:4"]) assert.ok(stopValues(b, st[s]).every((v) => v.labels?.en && v.labels.ar && v.cites.length), s);
  assert.deepEqual(stopBlockers(pack, {}, b, st["101:1:1"]), []);
});

test("Warsh's araʾayta: with the ibdāl chosen for joining the stop has the tas-hīl, by the card or by the setting (budur 194, 227, 345)", { skip: !built("warsh", 301) && "no stop data for Warsh p301" }, () => {
  for (const [page, slot] of [[301, "18:63:2"], [311, "19:77:1"], [597, "96:9:1"], [597, "96:11:1"], [598, "96:13:1"], [602, "107:1:1"]] as const) {
    const pack = loadPack("warsh", page), b = built("warsh", page)!, pg = b.pages[String(page)], row = pg.stops[slot], key = `farsh:${slot}`;
    const [tashil, ibdal] = pack.keys.find((k) => k[0] === key)![1];
    const text = (choice: Record<string, string>, r: StopRow) => {
      const c = composed(pack, choice, b, pg, [{ slot, row: r, form: 0, start: 0, value: 0 }], slot);
      assert.deepEqual([stopBlockers(pack, choice, b, r, 0, slot), c.on.length, c.left.size], [[], 1, 0]);
      return word(c.view, slot)!.text ?? "";
    };
    assert.ok(tashil.includes("\u06ec") && !ibdal.includes("\u06ec") && row.j, slot);
    assert.ok(!(word(resolve(pack, { [key]: ibdal }), slot)!.text ?? "").includes("\u06ec"), "joined, the ibdāl he chose");
    assert.equal(text({ [key]: ibdal }, row), text({}, row));
    assert.ok(text({ [key]: ibdal }, row).includes("\u06ec"), "the tas-hīl's dot");
    // broken input: a row that does not say it, and the stop would stand on the ibdāl
    assert.ok(!text({ [key]: ibdal }, { ...row, j: undefined }).includes("\u06ec"));
  }
});

test("a word whose two readings are both read at a stop is stopped on by the one chosen (Qālūn's 2:271:4, wafi 227)", { skip: !built("qalun", 46) && "no stop data for Qālūn p46" }, () => {
  const slot = "2:271:4", key = `farsh:${slot}`, pack = loadPack("qalun", 46), b = built("qalun", 46)!, pg = b.pages["46"], row = pg.stops[slot];
  const [first, second] = pack.keys.find((k) => k[0] === key)![1];
  const at = (r: StopRow, v: string) => composed(pack, { [key]: v }, b, pg, [{ slot, row: r, form: 0, start: 0, value: 0 }]);
  const text = (v: string) => word(resolve(pack, { [key]: v }), slot)!.text;
  assert.deepEqual([row.j, at(row, second).on.length, stopBlockers(pack, { [key]: second }, b, row, 0, slot)], [undefined, 1, []]);
  assert.equal(word(at(row, second).view, slot)!.text, text(second));
  // broken input: a row that says it is read joined only, and the stop would leave the reading he chose
  assert.notEqual(text(first), text(second));
  assert.equal(word(at({ ...row, j: true }, second).view, slot)!.text, text(first));
});

test("another layout's stop data is fetched under its base", async () => {
  const asked: string[] = [], real = globalThis.fetch;
  globalThis.fetch = (async (url: string) => { asked.push(url); return new Response("", { status: 404 }); }) as typeof fetch;
  try {
    for (const b of ["", "/indopak13"]) {
      useStopBase(b);
      await assert.rejects(new StopData().index(), /404/);
    }
  } finally { globalThis.fetch = real; useStopBase(""); }
  assert.deepEqual(asked, ["/stop/v1/index.json", "/indopak13/stop/v1/index.json"]);
});

test("in the app the stops are read from its store of the layout, by the page as it is shown", { skip: !built(K.rawi, K.page) && "no stop data" }, async () => {
  const b = built(K.rawi, K.page)!, pack = loadPack(K.rawi, K.page), { files } = site(b);
  const index = files["stop/v1/index.json"] as StopIndex, bases: string[] = [];
  const seed: SideSeed = { index, read: async (f) => new TextEncoder().encode(JSON.stringify(files[`stop/v1/${f}`])) };
  const side = new SideStore(new MemoryStorage(), { kind: "stop", schema: STOP_SCHEMA, origin: "https://site.test", seed, fetch: async () => { throw new TypeError("offline"); }, tries: 1 });
  await side.open();
  const data = new StopData(async () => { throw new Error("the site's own way is not taken in the app"); });
  assert.equal(data.covers(K.rawi, K.page), null);
  await assert.rejects(data.lookup(pack, "2:6:4"), /own way/, "not the app");
  useStopStore(async (base) => { bases.push(base); return side; });
  useStopBase("/indopak13");
  try {
    const got = await data.lookup(pack, "2:6:4");
    assert.ok(got.kind === "ok" && got.row);
    assert.ok((await data.index()).bundles[`${K.rawi}/${bundleOf(K.page)}`]);
    assert.equal(data.covers(K.rawi, K.page), true);
    // broken input: a page a sync changed, whose stops are not here: they are not drawn from the other build's
    const newer: Pack = { ...pack, view: { ...pack.view, lines: pack.view.lines.slice(1) } };
    await assert.rejects(data.lookup(newer, "2:6:4"), /no connection/);
    assert.deepEqual([...new Set(bases)], ["/indopak13"]);
  } finally { useStopStore(null); useStopBase(""); }
});
