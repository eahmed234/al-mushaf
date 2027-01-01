/** The whole choice (src/options.ts `globalConflicts`) against the pages: for every rāwī with enforced constraints, every
 *  pair of wujūh of each constraint's keys (and random many-key choices) is refused by the global check exactly when
 *  some built page refuses it (pack.ts `resolve` on the page's part of the whole choice). A row over a farsh word is the
 *  whole reading's alone, so no page refuses for it (`wholeOnly`). The two loops run over the corpus in test/corpus.ts
 *  (unit `global`: a few pairs or random choices of a rāwī to an item; `checkPairs`, `checkRandom` in
 *  test/pack_checks.ts). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { globalConflicts, globalFixes, offered, wholeChoice, type Catalogue } from "../src/options.ts";
import { indices, pageChoice, resolve, Refused } from "../src/pack.ts";
import { allPacks, cat, refusedByPageRows, refusedOn, ruwatWithConstraints, wholeOnly } from "./pack_checks.ts";
import { noFailures, total, usable } from "./corpus.ts";
import { pageTest } from "./page_test.ts";

const ruwat = ruwatWithConstraints();

pageTest("global check = refused on some page: every pair of each constraint's wujūh, every rāwī with constraints", async () => {
  const r = await usable("global");
  noFailures(r, "pairs");
  const pairs = total(r, (c) => c.pairs), refused = total(r, (c) => c.refused), unbound = total(r, (c) => c.unbound);
  const report = Object.values(r.contrib).flatMap((c) => c.report as string[]);
  console.log(`  ${ruwat.join(", ")}: ${pairs} pairs, ${refused} refused, equal on every built page; ${unbound} constraint(s) bind nowhere:\n    ${report.join("\n    ")}`);
  assert.ok(pairs > 30 && refused > 0 && refused < pairs);
});

pageTest("global check = refused on some page: random choices over every offered rāwī-wide key", async () => {
  const r = await usable("global");
  noFailures(r, "random");
  assert.ok(total(r, (c) => c.random) > 0 && total(r, (c) => c.randomRefused) > 0);
});

test("Warsh: badal qaṣr with imala_ya taqlīl is refused everywhere, also on a page without dhawāt al-yāʾ; its fixes pass", () => {
  const c = cat("warsh"), packs = allPacks("warsh");
  const choice = { badal: "qasr", imala_ya: "taqlil" };
  const gc = globalConflicts(c, choice);
  assert.deepEqual([...new Set(gc.map((x) => x.constraint.id))], ["warsh_badal_dhawat_ya"]);
  // a page that has badal and no dhawāt al-yāʾ at all takes it on its own: the page-level check did not refuse it
  const quiet = packs.find((p) => p.keys.some((k) => k[0] === "badal") && !p.keys.some((k) => k[0] === "imala_ya" || k[0] === "imala_alif_tanith"));
  assert.ok(quiet, "a page with badal and no imala_ya");
  resolve(quiet!, pageChoice(quiet!, wholeChoice(c, choice)).choice);
  const fx = globalFixes(c, choice, "imala_ya");
  assert.ok(fx.length > 0);
  for (const f of fx) assert.ok(!Object.hasOwn(f.set, "imala_ya"), "a fix keeps the user's last switch when it can");
});

test("Qālūn: silah_mim_hamza is tied to silah_mim (one choice, data/relations/equalities.yaml); Warsh keeps the two keys", () => {
  const c = cat("qalun");
  const key = (cc: Catalogue, k: string) => cc.keys.find((x) => x.key === k)!;
  assert.deepEqual(c.tied.silah_mim_hamza, ["silah_mim"]);
  assert.equal(offered(key(c, "silah_mim_hamza")), false);
  assert.equal(offered(key(c, "silah_mim")), true);
  assert.equal(wholeChoice(c, { silah_mim: "silah" }).silah_mim_hamza, "silah");
  const packs = allPacks("qalun");
  assert.deepEqual(refusedOn(packs, c, { silah_mim: "silah" }), []);
  // a page with both keys: the hamzah's key takes silah_mim's wajh (the page's own tie)
  const both = packs.find((p) => p.tied.silah_mim_hamza === "silah_mim")!;
  const pos = (k: string) => both.keys.findIndex((x) => x[0] === k);
  const ix = indices(both, pageChoice(both, wholeChoice(c, { silah_mim: "silah" })).choice);
  assert.equal(both.keys[pos("silah_mim_hamza")][1][ix[pos("silah_mim_hamza")]], "silah");
  // broken input: the catalogue without the tie (as before it: switchable, no tied_to) offers the key and leaves it
  const broken = structuredClone(c);
  delete key(broken, "silah_mim_hamza").tied_to;
  key(broken, "silah_mim_hamza").switchable = true;
  delete broken.tied.silah_mim_hamza;
  assert.equal(offered(key(broken, "silah_mim_hamza")), true);
  assert.notEqual(wholeChoice(broken, { silah_mim: "silah" }).silah_mim_hamza, "silah");
  const w = cat("warsh");
  assert.ok(!Object.hasOwn(w.tied, "silah_mim_hamza"), JSON.stringify(w.tied));
  assert.ok(key(w, "silah_mim_hamza") && key(w, "silah_mim"));
});

test("Warsh: imala_ya reaches imala_alif_tanith on pages without imala_ya (tied: the whole choice)", () => {
  const c = cat("warsh");
  // every key the catalogue ties to imala_ya takes its wajh: imala_alif_tanith, and since the packs of 294-604
  // imala_ras_ay_ha too (pp584, 595: the engine's wujūh there are imala_ya's, api.tied)
  const tiedToYa = Object.keys(c.tied).filter((k) => c.tied[k].includes("imala_ya")).sort();
  assert.ok(tiedToYa.includes("imala_alif_tanith"), JSON.stringify(c.tied));
  assert.deepEqual(wholeChoice(c, { imala_ya: "taqlil" }), { imala_ya: "taqlil", ...Object.fromEntries(tiedToYa.map((k) => [k, "taqlil"])) });
  assert.deepEqual(wholeChoice(c, { imala_ya: "taqlil", imala_alif_tanith: "fath" }),
    { imala_ya: "taqlil", ...Object.fromEntries(tiedToYa.map((k) => [k, "taqlil"])), imala_alif_tanith: "fath" });
  // allowed with tawassuṭ of the badal (and of the ʿāriḍ, warsh_badal_arid): no page refuses it, including the 37 with the faʿlā words alone
  assert.deepEqual(globalConflicts(c, { badal: "tawassut", imala_ya: "taqlil", madd_arid: "tawassut" }), []);
  assert.deepEqual(refusedOn(allPacks("warsh"), c, { badal: "tawassut", imala_ya: "taqlil", madd_arid: "tawassut" }), []);
});

/** The plain ṣād of 1:6:2, which goes with the sakt (data/relations/implications.yaml `khallad_sakt_al_sirat`). */
const plainSad = (c: Catalogue) => c.keys.find((k) => k.key === "farsh:1:6:2")!.wujuh.map((w) => w.wajh).find((w) => !w.includes(" +"))!;

test("Khallād without sakt on al- stops on an al- word with naql only (wafi 106, budur 25): taken by itself, taḥqīq refused", () => {
  const c = cat("khallad"), packs = allPacks("khallad");
  const binds = c.constraints.enforced.find((x) => x.id === "khallad_sakt_al_waqf")?.binds ?? [];
  assert.ok(binds.length > 0 && binds.every((b) => b.at_stop?.cats.includes("waqf")), "the constraint binds on no stop");
  // no stop form chosen: naql by itself (ruled 2026-12-05), nowhere refused
  assert.deepEqual(refusedOn(packs, c, { sakt_al: "none" }), []);
  assert.deepEqual(globalConflicts(c, { sakt_al: "none" }), []);
  assert.deepEqual(globalConflicts(c, {}), []);   // the default (no sakt) passes
  const sakt = { sakt_al: "sakt", "farsh:1:6:2": plainSad(c) };   // and the sakt, with its ṣād, chosen
  assert.deepEqual(globalConflicts(c, sakt), []);
  assert.deepEqual(refusedOn(packs, c, sakt), []);
  const pages = binds.flatMap((b) => b.pages);
  const p = packs.find((x) => x.page === pages[0])!;
  const w = p.keys.findIndex((k) => k[2] === "w");
  const kept = p.keys[w][1][indices(p, { sakt_al: "sakt" })[w]];
  assert.notEqual(kept, "naql");
  assert.equal(p.keys[w][1][indices(p, { sakt_al: "none" })[w]], "naql");
  // the stop's hamzah kept without the sakt, chosen: refused on those pages, and the global check says the same
  const refused = refusedOn(packs, c, { sakt_al: "none", waqf: kept });
  assert.ok(refused.includes(pages[0]));
  const gc = globalConflicts(c, { sakt_al: "none", waqf: kept });
  assert.deepEqual(gc.flatMap((g) => g.pages).sort((a, b) => a - b), refused);
  assert.ok(gc.every((g) => g.constraint.id === "khallad_sakt_al_waqf" && g.constraint.cats.includes("waqf")));
  assert.throws(() => resolve(p, { sakt_al: "none", waqf: kept }), Refused);
  resolve(p, { sakt_al: "none", waqf: "naql" });
});

test("a row over a farsh word is the whole reading's alone: the global check refuses it, no page does", () => {
  const c = cat("khallad"), packs = allPacks("khallad");
  const only = [...wholeOnly(c)];
  assert.ok(only.includes("khallad_sakt_al_sirat"), `${only}`);
  for (const id of only) assert.deepEqual(c.constraints.enforced.find((x) => x.id === id)!.binds, [], `${id} binds on a page`);
  assert.ok(!only.includes("khallad_sakt_al_waqf"), "a row on the stop is the pages' too");
  // the sakt with the ṣād left at its default, the ishmām: the pair dabba 162 does not allow
  assert.deepEqual(globalConflicts(c, { sakt_al: "sakt" }).map((g) => g.constraint.id), ["khallad_sakt_al_sirat"]);
  assert.deepEqual(refusedOn(packs, c, { sakt_al: "sakt" }), []);
  assert.equal(refusedByPageRows(c, { sakt_al: "sakt" }), false);
  // broken input: a catalogue that does not call the word farsh names no such row, and the pages then disagree
  const broken = structuredClone(c);
  broken.keys.find((k) => k.key === "farsh:1:6:2")!.kind = "usul";
  assert.ok(!wholeOnly(broken).has("khallad_sakt_al_sirat"));
  assert.equal(refusedByPageRows(broken, { sakt_al: "sakt" }), true);
});
