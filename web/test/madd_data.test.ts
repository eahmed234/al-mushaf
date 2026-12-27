/** The built madd data (engine/src/madd_data.rs) beside the pack pages it was made for: what the publish refuses
 *  (scripts/built.ts), and that `maddView` finds a row for every madd rule. Needs build/pack and build/madd_data
 *  (`./mushaf build`). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { bundleOf, resolve, type Bundle } from "../src/pack.ts";
import { maddView, type MaddSide } from "../src/madd.ts";
import { maddBaseProblems } from "../scripts/built.ts";
import { REPO } from "../scripts/node.ts";
import { PACK_ROOT } from "./packs.ts";

interface Built { alifs: MaddSide["alifs"]; pages: Record<string, { base: string; places: MaddSide["places"] }> }
const BUILT = join(REPO, "build/madd_data/madinah15/warsh");
const skip = !(existsSync(join(PACK_ROOT, "warsh")) && existsSync(BUILT)) && "no packs or no build/madd_data (./mushaf build)";
const read = (dir: string, page: number) => JSON.parse(readFileSync(join(dir, `${bundleOf(page)}.json`), "utf8"));
const packs = (page: number): Bundle => read(join(PACK_ROOT, "warsh"), page);
const madds = (page: number): Built => read(BUILT, page);

test("a base that is not the pack page's, and a page missing either way, are named", { skip }, () => {
  const pb = packs(3), mb = madds(3);
  assert.deepEqual(maddBaseProblems(mb, pb, "madd warsh"), []);
  const wrong = structuredClone(mb);
  wrong.pages["4"].base = "ffffffffffffffff";
  const p1 = maddBaseProblems(wrong, pb, "madd warsh");
  assert.equal(p1.length, 1);
  assert.match(p1[0], /page 4: made against view ffffffffffffffff/);
  const missing = structuredClone(mb);
  delete missing.pages["6"];
  assert.deepEqual(maddBaseProblems(missing, pb, "madd warsh"), ["madd warsh page 6: in the pack bundle, not in the madd data"]);
  const extra = structuredClone(mb);
  extra.pages["99"] = extra.pages["4"];
  assert.deepEqual(maddBaseProblems(extra, pb, "madd warsh"), ["madd warsh page 99: not in the pack bundle"]);
  assert.deepEqual(maddBaseProblems(mb, null, "madd warsh"), ["madd warsh: no pack bundle for it"]);
});

test("built for Warsh: every page of the 76 bundles is the pack page's, and maddView finds a row for every madd rule", { skip }, () => {
  let pages = 0, rules = 0;
  const forms: Record<string, number> = {};
  for (let a = 1; a <= 604; a += 8) {
    const pb = packs(a), mb = madds(a);
    assert.deepEqual(maddBaseProblems(mb, pb, bundleOf(a)), []);
    for (const [p, pack] of Object.entries(pb.pages)) {
      const { placed } = maddView(resolve(pack, {}), { alifs: mb.alifs, places: mb.pages[p].places });
      pages++;
      for (const x of placed) { rules++; forms[x.form] = (forms[x.form] ?? 0) + 1; }
    }
  }
  assert.equal(pages, 604);
  assert.ok(rules > 8000, `${rules} madd rules`);
  assert.equal(forms["no side row"] ?? 0, 0, "a madd rule of a default page with no row");
});
