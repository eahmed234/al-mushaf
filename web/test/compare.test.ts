/** Two readers beside each other (src/compare.ts): the words they read differently, and by what. The page pass holds every
 *  rāwī's page beside Ḥafṣ's to the same (view_checks.ts `checkCompare`, section `compare`). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { compareReadings, NOTHING_DONE, ONLY_WHERE_DIFFERS, type Unlike } from "../src/compare.ts";
import type { PageView } from "../src/layout.ts";
import { changedSlots } from "../src/pack.ts";
import { loadView } from "../scripts/node.ts";
import { noFailures, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";
import { SectionsFailed } from "./sections.ts";
import { checkCompare } from "./view_checks.ts";

/** The function used before: what a choice changed in one reader's page, taken for what two readers read otherwise. */
const old = (a: PageView, b: PageView) => new Map<string, Unlike>([...changedSlots(a, b)].map((s) => [s, { written: false, rules: [] }]));
const said = (u: Unlike | undefined) => u?.rules.map(([x, y]) => `${(x ?? y)!.cat} ${x?.wajh ?? "—"}/${y?.wajh ?? "—"}`);

test("two readers: a word written the same by both is not listed for a line one of them has that says nothing is done", () => {
  const warsh = loadView("warsh", 3), hafs = loadView("hafs", 3);
  const now = compareReadings(warsh, hafs), before = changedSlots(warsh, hafs);
  // Ḥafṣ alone has a line, `naql_word=none`, on أَمۡ and إِنَّمَا
  for (const slot of ["2:6:7", "2:14:14"]) {
    assert.ok(!now.has(slot), slot);
    assert.ok(before.has(slot), `broken input: the old function lists ${slot}`);
  }
  // written the same, and told apart by two rules
  assert.deepEqual(said(now.get("2:13:12")), ["hamzatayn_kal_d3 ibdal_waw/tahqiq", "muttasil ishba/tawassut"]);
  assert.equal(now.get("2:13:12")!.written, false);
  // every listed word written the same has its rules, each with two values; and the check holds the old function to it
  for (const [slot, u] of now) assert.ok(u.written || (u.rules.length && u.rules.every(([x, y]) => x?.wajh !== y?.wajh)), slot);
  assert.equal(checkCompare(warsh, hafs).listed, now.size);
  assert.throws(() => checkCompare(warsh, hafs, old), (e) => e instanceof SectionsFailed && /compare: .*listed, written the same with the same values/.test(e.message));
});

test("two readers: where one has no line, the rule's `differs` or its own name says what tells them apart", () => {
  // Warsh's light rāʾ and heavy lām: a line only where Ḥafṣ reads otherwise, so he reads the other of the two
  assert.deepEqual(said(compareReadings(loadView("warsh", 4), loadView("hafs", 4)).get("2:17:17")), ["tarqiq_ra tarqiq/tafkhim"]);
  assert.deepEqual(said(compareReadings(loadView("warsh", 2), loadView("hafs", 2)).get("2:3:5")), ["taghliz_lam taghliz/tarqiq"]);
  assert.deepEqual(said(compareReadings(loadView("hafs", 4), loadView("warsh", 4)).get("2:17:17")), ["tarqiq_ra tafkhim/tarqiq"], "either way round");
  // a rule the view does not settle is listed, by name, with nothing for the other: ghunnah, and a farsh word's ishmām
  assert.deepEqual(said(compareReadings(loadView("warsh", 9), loadView("hafs", 9)).get("2:58:15")), ["idgham_ghunna ghunna/—"]);
  assert.deepEqual(said(compareReadings(loadView("khalaf_an_hamzah", 1), loadView("hafs", 1)).get("1:6:2")), ["farsh_feature ishmam/—"]);
  // a word written otherwise is listed whatever its rules say
  assert.ok([...compareReadings(loadView("warsh", 3), loadView("hafs", 3))].some(([, u]) => u.written && !u.rules.length));
});

test("two readers: the rules whose lines stand only where a reader differs are the data's", () => {
  const yaml = readFileSync(new URL("../../data/statements/keys.yaml", import.meta.url), "utf8");
  const only = (s: string) => s.split(/^(?=\w)/mu).filter((b) => /^ {2}only_where: differs$/mu.test(b)).map((b) => b.slice(0, b.indexOf(":")));
  assert.deepEqual([...ONLY_WHERE_DIFFERS].sort(), only(yaml).sort());
  assert.notDeepEqual([...ONLY_WHERE_DIFFERS].sort(), only(yaml.replace("  only_where: differs\n", "")).sort(), "broken input");
  // and none of them has a value that says nothing is done as its only one
  assert.ok(!NOTHING_DONE.has("tarqiq") && !NOTHING_DONE.has("taghliz"));
});

pageTest("every page of every rāwī beside Ḥafṣ: what is written otherwise is listed, and what is listed is told apart", async (t) => {
  const r = await usable("views");
  noFailures(r, "compare");
  const n = total(r, (c) => c.compare?.listed ?? 0);
  assert.ok(n > 100000, `${n} words`);
  t.diagnostic(`${n} words listed`);
});
