/** The stop on a word (src/stops.ts, render/stops.py): the built stop data put on the page pack it was made against.
 *  Each test feeds an input that must not get through (a form refused, an option that changes the word, a failed or
 *  missing download, data made against another pack page) and checks what is drawn or said. Needs build/pack and
 *  build/stop (`python -m render.stops build`); the stop data of a rāwī not built is skipped. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { bundleOf, changedSlots, defaultView, resolve, type Pack } from "../src/pack.ts";
import { baseHash, merged, StopData, stopBlockers, stopForms, stoppedView, stopSlots, STOP_SCHEMA, type StopBundle, type StopIndex } from "../src/stops.ts";
import { baseProblems, publishStops, stopTree } from "../scripts/stop_contract.ts";
import { REPO } from "../scripts/node.ts";
import { loadPack } from "./packs.ts";

const STOP_ROOT = join(process.env.STOP_DIR ?? join(REPO, "build/stop"), "madinah15");
function loadStops(rawi: string, page: number): StopBundle | null {
  const f = join(STOP_ROOT, rawi, `${bundleOf(page)}.json`);
  return existsSync(f) ? JSON.parse(readFileSync(f, "utf8")) : null;
}
const built = (rawi: string, page: number) => loadStops(rawi, page)?.pages[String(page)] ? loadStops(rawi, page)! : null;
const word = (v: ReturnType<typeof resolve>, slot: string) =>
  v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((it) => it.t === "word" && it.slot === slot) as { text: string | null } | undefined;

// Khalaf ʿan Ḥamzah p3: 2:6:4 (four forms: a final hamzah after an alif), 2:11:1 (a default other than the first)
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

test("the forms: the default first, then the engine's order; labels from the bundle", { skip: !built(K.rawi, K.page) && "no stop data" }, () => {
  const b = built(K.rawi, K.page)!, st = b.pages[String(K.page)].stops;
  const four = stopForms(b, st["2:6:4"]);
  assert.equal(four.length, 4);
  assert.deepEqual(four.map((f) => f.i), [0, 1, 2, 3]);
  assert.ok(four.every((f) => f.labels?.en), "every form labelled");
  const d = st["2:11:1"].d ?? 0;
  assert.notEqual(d, 0);
  const f = stopForms(b, st["2:11:1"]);
  assert.equal(f[0].i, d);
  assert.ok(f[0].isDefault);
  // two forms drawn differently: the word's letters differ between them
  const pack = loadPack(K.rawi, K.page);
  const texts = new Set(four.map((x) => word(stoppedView(pack, {}, b, st["2:6:4"], x.i), "2:6:4")!.text));
  assert.ok(texts.size > 1);
});

test("an option that changes the stopped word, or a key of the stop itself, blocks the stop", { skip: !built(K.rawi, K.page) && "no stop data" }, () => {
  const pack = loadPack(K.rawi, K.page), b = built(K.rawi, K.page)!;
  const rows = Object.entries(b.pages[String(K.page)].stops);
  for (const [, row] of rows) assert.deepEqual(stopBlockers(pack, {}, b, row), []);
  // a stop key (the madd before the stopped letter) at another wajh than the default the forms were read at
  const withKey = rows.find(([, r]) => (r.k ?? []).length)!;
  const [key, wujuh] = b.keys[withKey[1].k![0]];
  assert.deepEqual(stopBlockers(pack, { [key]: wujuh[1] }, b, withKey[1]), [key]);
  assert.deepEqual(stopBlockers(pack, { [key]: wujuh[0] }, b, withKey[1]), []);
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
  if (got.kind === "ok") assert.equal(got.row!.f.length, 4);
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
