/** The whole choice (src/options.ts `globalConflicts`) against the pages: for every rāwī with enforced constraints, every
 *  pair of wujūh of each constraint's keys (and random many-key choices) is refused by the global check exactly when
 *  some built page refuses it (pack.ts `resolve` on the page's part of the whole choice). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { globalConflicts, globalFixes, offered, wholeChoice, type Catalogue } from "../src/options.ts";
import { slimCatalogue } from "../src/publish.ts";
import { indices, pageChoice, resolve, Refused, type Bundle, type Choice, type Pack } from "../src/pack.ts";
import { need, REPO } from "../scripts/node.ts";
import { PACK_HOW } from "./packs.ts";

const OPT = join(REPO, "build/pack/options"), PACKS = join(REPO, "build/pack/madinah15");
const cat = (rawi: string): Catalogue => slimCatalogue(JSON.parse(readFileSync(join(OPT, `${rawi}.json`), "utf8")));
function allPacks(rawi: string): Pack[] {
  const dir = need(join(PACKS, rawi), PACK_HOW);
  return readdirSync(dir).filter((f) => f.endsWith(".json")).sort()
    .flatMap((f) => Object.values((JSON.parse(readFileSync(join(dir, f), "utf8")) as Bundle).pages));
}
/** The pages that refuse the whole choice (a refusal of any kind: a constraint, or a wajh the page lacks). */
function refusedOn(packs: Pack[], c: Catalogue, choice: Choice): number[] {
  const whole = wholeChoice(c, choice);
  const out: number[] = [];
  for (const p of packs) {
    try { resolve(p, pageChoice(p, whole).choice); } catch (e) { if (!(e instanceof Refused)) throw e; out.push(p.page); }
  }
  return out;
}
const wujuhOf = (c: Catalogue, key: string): string[] => {
  const k = c.keys.find((x) => x.key === key);
  if (!k) return [];
  const all = [...k.wujuh.map((w) => w.wajh)];
  for (const v of k.wujuh_vary ?? []) for (const w of v.wujuh) if (!all.includes(w)) all.push(w);
  return all;
};

const ruwat = readdirSync(OPT).filter((f) => f.endsWith(".json")).map((f) => f.slice(0, -5)).sort()
  .filter((r) => cat(r).constraints.enforced.length);

test("global check = refused on some page: every pair of each constraint's wujūh, every rāwī with constraints", () => {
  const report: string[] = [];
  let pairs = 0, refused = 0, unbound = 0;
  for (const rawi of ruwat) {
    const c = cat(rawi), packs = allPacks(rawi);
    for (const con of c.constraints.enforced) {
      if (!con.binds.length) { unbound++; report.push(`${rawi} ${con.id}: binds on no built page`); }
      const [a, b] = con.cats;
      for (const wa of wujuhOf(c, a)) for (const wb of wujuhOf(c, b)) {
        const choice = { [a]: wa, [b]: wb };
        const g = globalConflicts(c, choice).length > 0;
        const pages = refusedOn(packs, c, choice);
        pairs++;
        if (g) refused++;
        assert.equal(g, pages.length > 0, `${rawi} ${JSON.stringify(choice)}: global ${g ? "refuses" : "allows"}, pages refusing: ${pages.slice(0, 5)}`);
      }
    }
  }
  console.log(`  ${ruwat.join(", ")}: ${pairs} pairs, ${refused} refused, equal on every built page; ${unbound} constraint(s) bind nowhere:\n    ${report.join("\n    ")}`);
  assert.ok(pairs > 30 && refused > 0 && refused < pairs);
});

test("global check = refused on some page: random choices over every offered rāwī-wide key", () => {
  let seed = 11;
  const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31);
  let n = 0, refused = 0;
  for (const rawi of ruwat) {
    const c = cat(rawi), packs = allPacks(rawi);
    const keys = c.keys.filter((k) => offered(k) && k.kind === "usul");
    for (let i = 0; i < 40; i++) {
      const choice: Record<string, string> = {};
      for (const k of keys) if (rnd() < 0.5) { const ws = wujuhOf(c, k.key); choice[k.key] = ws[Math.floor(rnd() * ws.length)]; }
      const g = globalConflicts(c, choice).length > 0;
      const pages = refusedOn(packs, c, choice);
      n++;
      if (g) refused++;
      assert.equal(g, pages.length > 0, `${rawi} ${JSON.stringify(choice)}: global ${g}, pages ${pages.slice(0, 5)}`);
      if (g) {
        for (const f of globalFixes(c, choice, null)) assert.deepEqual(refusedOn(packs, c, { ...choice, ...f.set }), [], `fix ${JSON.stringify(f.set)}`);
      }
    }
  }
  assert.ok(n > 0 && refused > 0);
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

test("Khallād without sakt on al- stops on an al- word with naql only (wafi 106, budur 25): taken by itself, taḥqīq refused", () => {
  const c = cat("khallad"), packs = allPacks("khallad");
  const binds = c.constraints.enforced.find((x) => x.id === "khallad_sakt_al_waqf")?.binds ?? [];
  assert.ok(binds.length > 0 && binds.every((b) => b.at_stop?.cats.includes("waqf")), "the constraint binds on no stop");
  // no stop form chosen: naql by itself (ruled 2026-12-05), nowhere refused
  assert.deepEqual(refusedOn(packs, c, { sakt_al: "none" }), []);
  assert.deepEqual(globalConflicts(c, { sakt_al: "none" }), []);
  assert.deepEqual(globalConflicts(c, {}), []);   // the default (sakt) passes
  const pages = binds.flatMap((b) => b.pages);
  const p = packs.find((x) => x.page === pages[0])!;
  const w = p.keys.findIndex((k) => k[2] === "w");
  const first = p.keys[w][1][0];
  assert.notEqual(first, "naql");
  assert.equal(p.keys[w][1][indices(p, { sakt_al: "none" })[w]], "naql");
  // the stop's hamzah kept without the sakt, chosen: refused on those pages, and the global check says the same
  const refused = refusedOn(packs, c, { sakt_al: "none", waqf: first });
  assert.ok(refused.includes(pages[0]));
  const gc = globalConflicts(c, { sakt_al: "none", waqf: first });
  assert.deepEqual(gc.flatMap((g) => g.pages).sort((a, b) => a - b), refused);
  assert.ok(gc.every((g) => g.constraint.id === "khallad_sakt_al_waqf" && g.constraint.cats.includes("waqf")));
  assert.throws(() => resolve(p, { sakt_al: "none", waqf: first }), Refused);
  resolve(p, { sakt_al: "none", waqf: "naql" });
});
