/** The resolver (src/pack.ts) against every test vector of the build (build/pack/vectors/*.json): full views
 *  deep-equal, hashed ones by sha256 of the canonical JSON, refusals refused for the same reason. No tolerance. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { canonicalJSON, changedSlots, digest, resolve, Refused } from "../src/pack.ts";
import { BESIDE } from "../src/ruwat.ts";
import { need, REPO } from "../scripts/node.ts";
import { loadPack, PACK_HOW as HOW } from "./packs.ts";

const PACK = join(REPO, "build/pack");
interface Case { kind: string; page: number; choice: Record<string, string>; expect: { sha256?: string; view?: unknown; disallowed?: string[]; error?: string } }
// one file per rāwī; vectors/validity.json (engine/src/validity.rs, read by reading.test.ts) is not one of them
const vecFiles = readdirSync(need(join(PACK, "vectors"), HOW)).filter((f) => f.endsWith(".json") && f !== "validity.json").sort();

test("every vector of every rāwī", async () => {
  const tally = { ruwat: 0, cases: 0, full: 0, hashed: 0, disallowed: 0, error: 0 };
  for (const f of vecFiles) {
    const vec = JSON.parse(readFileSync(join(PACK, "vectors", f), "utf8")) as { rawi: string; cases: Case[] };
    tally.ruwat++;
    for (const c of vec.cases) {
      const where = `${vec.rawi} p${c.page} ${JSON.stringify(c.choice)}`;
      const pack = loadPack(vec.rawi, c.page);
      tally.cases++;
      if (c.expect.disallowed) {
        assert.throws(() => resolve(pack, c.choice), (e: unknown) => e instanceof Refused && e.refusal.kind === "disallowed" &&
          JSON.stringify(e.refusal.ids) === JSON.stringify(c.expect.disallowed), where);
        tally.disallowed++;
        continue;
      }
      if (c.expect.error) {
        assert.throws(() => resolve(pack, c.choice), (e: unknown) => e instanceof Refused && e.refusal.kind === "no_wajh", where);
        tally.error++;
        continue;
      }
      const v = resolve(pack, c.choice);
      assert.deepEqual(v.choice, Object.fromEntries(Object.entries(c.choice).sort()), where);
      if (c.expect.view) {
        assert.deepEqual(JSON.parse(JSON.stringify(v)), c.expect.view, where);
        assert.equal(canonicalJSON(v), canonicalJSON(c.expect.view), where);
        tally.full++;
      }
      assert.equal(await digest(v), c.expect.sha256, where);
      tally.hashed++;
    }
  }
  console.log(`vectors: ${tally.ruwat} ruwāt, ${tally.cases} cases: ${tally.hashed} views equal by sha256 (${tally.full} also deep-equal in full), ` +
    `${tally.disallowed} refused by the same constraints, ${tally.error} refused for a missing wajh`);
  assert.equal(tally.ruwat, 20 + BESIDE.length);   // (the twenty and the readings beside them)
});

test("changed words: a vector's single switches against the default view", () => {
  const vec = JSON.parse(readFileSync(join(PACK, "vectors", "warsh.json"), "utf8")) as { cases: Case[] };
  const singles = vec.cases.filter((x) => x.kind === "single" && x.expect.sha256);
  let some = 0;   // (others change no word: the way between two sūrahs, a length at a stop)
  for (const c of singles) {
    const pack = loadPack("warsh", c.page);
    const def = resolve(pack, {}), changed = changedSlots(def, resolve(pack, c.choice));
    // the changed words are exactly those whose variant table has an entry for this choice's indices
    const [key] = Object.keys(c.choice);
    const ki = pack.keys.findIndex((k) => k[0] === key), wi = pack.keys[ki][1].indexOf(c.choice[key]);
    const expect = Object.entries(pack.var).filter(([, [deps, table]]) =>
      deps.includes(ki) && Object.hasOwn(table, deps.map((d) => (d === ki ? wi : 0)).join("."))).map(([s]) => s).sort();
    assert.deepEqual([...changed].sort(), expect, `p${c.page} ${JSON.stringify(c.choice)}`);
    if (changed.size) some++;
    assert.equal(changedSlots(def, def).size, 0);
  }
  assert.ok(some > 0, `none of ${singles.length} changes a word`);
  console.log(`  ${singles.length} switches, ${some} change a word`);
});

test("badal on Warsh p19: alone it is refused; with its partners it changes words", () => {
  const pack = loadPack("warsh", 19);
  const def = resolve(pack, {});
  assert.throws(() => resolve(pack, { badal: "tawassut" }), (e: unknown) => e instanceof Refused && e.refusal.kind === "disallowed");
  const a = changedSlots(def, resolve(pack, { badal: "tawassut", imala_ya: "taqlil", madd_arid: "tawassut" }));
  const b = changedSlots(def, resolve(pack, { badal: "tul", madd_arid: "ishba" }));
  assert.ok(a.size > 0 && b.size > 0);
});
