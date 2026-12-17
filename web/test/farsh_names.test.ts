/** Farsh choices named by their group key (`text +feature@at`, mushaf_core/farsh_features.py): two groups with the same
 *  letters (12:19:8's imālah and taqlīl, 2026-12-17) are two wujūh, and a choice saved as the bare text, before they were
 *  told apart, reads the first (`wajhIndex`, as mushaf_model/span.py `pick`). Keys from the packs, none typed here. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { farshFeature, farshText, resolve, wajhIndex, pageChoice } from "../src/pack.ts";
import { FEATURE_LABELS } from "../src/labels.ts";
import { loadPack } from "./packs.ts";

const p = loadPack("duri_abuamr", 237);
const key = p.keys.find((k) => k[0] === "farsh:12:19:8");

test("12:19:8: Abū ʿAmr's three wujūh, fatḥ first, then imālah, then taqlīl, each named for the reader", () => {
  assert.ok(key, "farsh:12:19:8 on duri_abuamr p237");
  const [, wujuh, kind] = key!;
  assert.equal(kind, "f");
  assert.deepEqual(wujuh.map(farshFeature), [undefined, "imala", "taqlil"]);
  assert.equal(farshText(wujuh[1]), farshText(wujuh[2]));
  for (const w of wujuh) { const f = farshFeature(w); if (f) assert.ok(Object.hasOwn(FEATURE_LABELS, f), f); }
  const at = (w: string) => resolve(p, { [key![0]]: w }).rules.filter((r) => r.slot === "12:19:8").map((r) => r.wajh);
  assert.deepEqual(wujuh.map(at), [[], ["imala"], ["taqlil"]]);
});

test("a bare text reads the first group with it; broken input: a text the key lacks, and a non-farsh key", () => {
  const [name, wujuh] = key!;
  const bare = farshText(wujuh[1]);
  assert.ok(!wujuh.includes(bare));
  assert.equal(wajhIndex(wujuh, "f", bare), 1);
  assert.equal(pageChoice(p, { [name]: bare }).choice[name], wujuh[1]);
  assert.equal(wajhIndex(wujuh, "f", bare + "َ"), -1);
  assert.equal(wajhIndex(wujuh, "u", bare), -1);
  assert.equal(pageChoice(p, { [name]: bare + "َ" }).dropped.length, 1);
});
