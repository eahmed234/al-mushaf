/** The ways of a reading (src/ways.ts) and what the panel does by them (src/settle.ts): the engine's own cases
 *  (build/pack/vectors/validity.json, `ways`), and brute force over small ways made here. Each check is run again on a
 *  broken input it has to catch. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { globalConflicts, judged, type Catalogue } from "../src/options.ts";
import { slimCatalogue } from "../src/publish.ts";
import { admit, constrained, offer, open, press, settle } from "../src/settle.ts";
import { apartLine } from "../src/beside.ts";
import { booksOf, conflict, involved, keysOf, pagesOf, standing, type Ways } from "../src/ways.ts";
import { cat, MODEL, OPT } from "./pack_checks.ts";

type Choice = Record<string, string>;
const getOf = (c: Choice) => (k: string) => (Object.hasOwn(c, k) ? c[k] : undefined);
let seed = 11;
const rnd = (n: number) => Math.floor(((seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31) * n);

// --- the engine's cases ----------------------------------------------------------------------------------------

const READING = "hafs-tayyibah";
const cases: [Choice, string[]][] = JSON.parse(readFileSync(join(MODEL(), "vectors/validity.json"), "utf8")).ruwat[READING].ways.cases;
const real = cat(READING);

/** How many of the engine's cases `c` judges otherwise: by the global check, or by the keys it names. */
const wrong = (c: Catalogue, of = cases): number => of.filter(([choice, keys]) => {
  const got = globalConflicts(c, choice);
  return got.length > 1 || (got[0]?.parts.map((p) => p.key) ?? []).join() !== keys.join();
}).length;
/** The catalogue with `edit` made to its ways. */
function edited(c: Catalogue, edit: (w: Ways) => void): Catalogue {
  const out = structuredClone(c);
  edit(out.relations!.ways!);
  return out;
}

test("the engine's cases: each choice judged the same, with the same keys", () => {
  assert.equal(cases.length, 2000);
  assert.ok(cases.some(([, k]) => !k.length) && cases.some(([, k]) => k.length > 2));
  assert.equal(wrong(real), 0);
  // broken inputs: some ways less, the option's second key not read, the options in another order
  const some = cases.slice(0, 200), caught = (edit: (w: Ways) => void) => wrong(edited(real, edit), some);
  assert.ok(caught((w) => { w.ways.splice(0, 5); }) > 0);
  assert.ok(caught((w) => { for (const o of w.over) delete o.also; }) > 0);
  assert.ok(caught((w) => { w.over.reverse(); for (const x of w.ways) x.gives.reverse(); }) > 0);
});

test("published: a reading's ways with pages alone, and nothing of ways in the twenty", () => {
  const built = JSON.parse(readFileSync(join(OPT, `${READING}.json`), "utf8"));
  const w = real.relations!.ways!, was = built.relations.ways;
  assert.deepEqual([w.id, w.over, w.silent, w.ways.map((x) => x.gives)], [was.id, was.over, was.silent, was.ways.map((x: { gives: unknown }) => x.gives)]);
  built.relations.ways.ways[0].cite = ["010#26 rawd 155: بحذف"];
  assert.deepEqual(slimCatalogue(built).relations!.ways!.ways[0].cite, ["rawd 155"]);
  assert.ok(!("ways" in cat("hafs").relations!) && !("ways" in cat("warsh").relations!));
});

// --- small ways made here ----------------------------------------------------------------------------------------

/** A catalogue of `n` options of two or three values (the third option has a second key) that `m` ways differ on, each
 *  giving the option's default, another value or some; the first way gives every default. With `row`: a row on two keys
 *  besides, one of them no option of the ways. */
function made(n: number, m: number, row = false): Catalogue {
  const values = Array.from({ length: n }, (_, i) => ["a", "b", "c"].slice(0, 2 + (i % 2)));
  const over = values.map((_, i) => ({ key: `k${i}`, ...(i === 2 ? { also: ["also"] } : {}) }));
  const ways = Array.from({ length: m }, (_, j) => ({ id: `w${j}`, name: `Book ${j >> 1}`, via: `chain ${j}`, cite: [`rawd ${j + 1}`],
    gives: values.map((vs) => { const some = vs.filter((_, v) => (j === 0 && v === 0) || rnd(3) === 0); return some.length ? some : [vs[rnd(vs.length)]]; }) }));
  const names: [string, string[]][] = [...over.flatMap((o, i) => keysOf(o).map((k): [string, string[]] => [k, values[i]])), ["free", ["a", "b"]]];
  return {
    schema: 5, rawi: "made", pages: [1, 1], tied: {}, constraints: { enforced: [] },
    keys: names.map(([key, vs]) => ({ key, kind: "usul" as const, scope: "rawi" as const, wujuh: vs.map((wajh) => ({ wajh, cites: [] })), switchable: true, pages: 1, visible_on: [1] })),
    relations: { scope: "reading", ways: { id: "ways:made", over, ways, silent: [] },
      rows: row ? [{ id: "row", over: [{ key: "free" }, { key: "k0" }], allowed: [["a", "a"], ["b", "b"]], cite: ["rawd 900"] }] : [] },
  };
}
const valuesOf = (c: Catalogue, k: string) => c.keys.find((x) => x.key === k)!.wujuh.map((w) => w.wajh);
/** A choice with each key set one time in `one`. */
const random = (c: Catalogue, one: number): Choice =>
  Object.fromEntries(c.keys.filter(() => rnd(one) === 0).map((k) => [k.key, k.wujuh[rnd(k.wujuh.length)].wajh]));
const small = () => Array.from({ length: 12 }, (_, i) => made(4 + (i % 2), 3 + (i % 4), i % 3 === 0));

/** `conflict` by trying every set of options, the smallest first and each size in the order that is asked for. */
function bruteConflict(w: Ways, choice: Choice): string[] | null {
  const set = w.over.map((o) => keysOf(o).filter((k) => Object.hasOwn(choice, k)));
  const stands = (of: number[]) => w.ways.some((x) => of.every((i) => set[i].every((k) => x.gives[i].includes(choice[k]))));
  const there = set.flatMap((s, i) => (s.length ? [i] : [])), moved = there.filter((i) => set[i].some((k) => choice[k] !== "a"));
  if (stands(there)) return null;
  const sets = (from: number[], k: number): number[][] => (!k ? [[]] : from.flatMap((i, n) => sets(from.slice(n + 1), k - 1).map((r) => [i, ...r])));
  for (const from of [moved, [...moved, ...there.filter((i) => !moved.includes(i))]])
    for (let k = 0; k <= from.length; k++) { const s = sets(from, k).find((x) => !stands(x)); if (s) return s.sort((a, b) => a - b).flatMap((i) => set[i]); }
  throw new Error("no set");
}

test("conflict and standing equal brute force on small ways", () => {
  let refused = 0, otherwise = 0;
  for (const c of small()) {
    const w = c.relations!.ways!, turned = { ...w, over: [...w.over].reverse(), ways: w.ways.map((x) => ({ ...x, gives: [...x.gives].reverse() })) };
    for (let i = 0; i < 80; i++) {
      const choice = random(c, 1 + (i % 2)), get = getOf(choice), want = bruteConflict(w, choice), isDefault = (_: string, v: string) => v === "a";
      const got = conflict(w, get, isDefault);
      assert.deepEqual(got, want, JSON.stringify([choice, w]));
      assert.equal(standing(w, get).length > 0, want === null);
      if (!got) continue;
      refused++;
      // the ways it is about: some, each with all of it but one option, and none that gives it all
      const about = involved(w, got, get);
      assert.ok(about.length > 0 || got.length === 1);
      // broken inputs: another order of the options, and no default known
      if (`${conflict(turned, get, isDefault)?.sort()}` !== `${[...want!].sort()}` || `${conflict(w, get, () => true)}` !== `${want}`) otherwise++;
    }
  }
  assert.ok(refused > 100 && otherwise > 0, `${refused} ${otherwise}`);
});

/** Every choice of all the keys that breaks nothing. */
function whole(c: Catalogue): Choice[] {
  return c.keys.reduce<Choice[]>((acc, k) => acc.flatMap((a) => valuesOf(c, k.key).map((w) => ({ ...a, [k.key]: w }))), [{}]).filter((a) => !globalConflicts(c, a).length);
}
/** Where the panel of `c` differs from brute force over `all`, the choices that stand. */
function wrongPanel(c: Catalogue, all: Choice[], explicit: Choice): string[] {
  const bad: string[] = [], say = JSON.stringify(explicit);
  const having = (e: Choice) => all.filter((a) => Object.entries(e).every(([k, w]) => a[k] === w));
  const option = new Map(c.relations!.ways!.over.flatMap((o) => keysOf(o).map((k) => [k, o.key])));
  const can = having(explicit), got = settle(c, explicit);
  if (!got || !can.length) return !got === !can.length ? [] : [`${say}: settle ${JSON.stringify(got)}, ${can.length} stand`];
  // the fewest options moved, then the earliest values
  const rank = (a: Choice) => {
    const moved = c.keys.filter((k) => !Object.hasOwn(explicit, k.key) && a[k.key] !== "a").map((k) => option.get(k.key) ?? k.key);
    return [new Set(moved).size, ...c.keys.map((k) => valuesOf(c, k.key).indexOf(a[k.key]))].join();
  };
  const best = can.map(rank).sort()[0], full = Object.fromEntries(c.keys.map((k) => [k.key, got.choice[k.key] ?? "a"]));
  if (rank(full) !== best) bad.push(`${say}: settled ${rank(full)}, the fewest is ${best}`);
  for (const [k, why] of Object.entries(got.followed)) if (!why.length || !why.every((x) => Object.hasOwn(explicit, x))) bad.push(`${say}: ${k} follows ${why}`);
  for (const k of c.keys.map((x) => x.key)) for (const v of valuesOf(c, k)) {
    const { [k]: _, ...rest } = explicit, stands = having({ ...rest, [k]: v }).length > 0, o = offer(c, explicit, k, v);
    if (open(c, explicit, k, v) !== stands || o.open !== stands) bad.push(`${say} ${k}=${v}: ${stands ? "stands" : "does not stand"}`);
    if (o.open) continue;
    if (!o.blockers) { if (having({ [k]: v }).length) bad.push(`${say} ${k}=${v}: no way to have it`); continue; }
    if (!having({ ...Object.fromEntries(Object.entries(rest).filter(([x]) => !o.blockers!.includes(x))), [k]: v }).length) bad.push(`${say} ${k}=${v}: cleared, and not there`);
    if (!o.apart) continue;
    const w = c.relations!.ways!;
    if (standing(w, getOf({ ...Object.fromEntries(o.apart.with.map((x) => [x, explicit[x]])), [k]: v })).length) bad.push(`${say} ${k}=${v}: a book has it with ${o.apart.with}`);
    if (!o.apart.ways.length || o.apart.ways.some((x) => !x.gives[w.over.findIndex((y) => keysOf(y).includes(k))].includes(v))) bad.push(`${say} ${k}=${v}: the books named do not give it`);
    if (pagesOf(o.apart.ways).some((p) => !o.cites.includes(p))) bad.push(`${say} ${k}=${v}: its pages`);
  }
  return bad;
}

test("the panel equals brute force on small ways, with a row beside them too", () => {
  let broken = 0;
  for (const c of small().slice(0, 7)) {
    const all = whole(c), other = edited(c, (w) => { w.ways.pop(); });
    for (let i = 0; i < 12; i++) {
      const explicit = admit(c, random(c, 3)).kept;
      assert.deepEqual(wrongPanel(c, all, explicit), []);
      broken += wrongPanel(other, all, explicit).length;
    }
  }
  assert.ok(broken > 0, "a way less is caught");
});

test("sixty ways and twenty-five options: the whole panel settles in under 50 ms", () => {
  const c = made(25, 60), keys = constrained(c);
  assert.ok(keys.length >= 25);
  const panel = (explicit: Choice) => { settle(c, explicit); for (const k of keys) for (const v of valuesOf(c, k)) open(c, explicit, k, v); };
  panel({});   // (compiled once)
  const way = c.relations!.ways!.ways[7], took: number[] = [];
  for (const n of [0, 1, 3, 8, 25]) {
    const explicit = Object.fromEntries(c.relations!.ways!.over.slice(0, n).map((o, i) => [o.key, way.gives[i].at(-1)!]));
    assert.ok(settle(c, explicit));
    took.push(Math.min(...[1, 2, 3].map(() => { const from = performance.now(); panel(explicit); return performance.now() - from; })));
  }
  console.log(`  the panel with 0, 1, 3, 8, 25 set: ${took.map((x) => x.toFixed(1)).join(", ")} ms`);
  assert.ok(Math.max(...took) < 50, `${took}`);
  // a kept choice that clashes everywhere is cut down as quickly as a person waits
  const from = performance.now(), a = admit(c, Object.fromEntries(keys.map((k) => [k, valuesOf(c, k).at(-1)!])));
  console.log(`  a clashing choice of ${keys.length}: ${(performance.now() - from).toFixed(1)} ms, ${a.left.length} left out`);
  assert.ok(settle(c, a.kept) && a.left.length > 0);
});

// --- the reading itself --------------------------------------------------------------------------------------------

test("the reading's panel: a value follows its books, one of no such book is dimmed with what keeps it out", () => {
  const w = real.relations!.ways!, first = new Map(real.keys.map((k) => [k.key, k.wujuh[0].wajh]));
  assert.ok(w.over.flatMap(keysOf).every((k) => judged(real)(real.keys.find((x) => x.key === k)!) && constrained(real).includes(k)));
  assert.deepEqual(settle(real, {}), { choice: {}, followed: {} });
  let dimmed = 0;
  for (const k of w.over.flatMap(keysOf)) for (const v of valuesOf(real, k)) {
    const explicit = press(real, {}, k, v, first.get(k)!), s = settle(real, explicit)!;
    assert.ok(s && standing(w, (x) => s.choice[x] ?? first.get(x)).length > 0, `${k}=${v}`);
    assert.deepEqual(globalConflicts(real, s.choice), []);
    for (const k2 of ["munfasil", "muttasil", "ghunna_lam_ra"]) for (const v2 of valuesOf(real, k2)) {
      const o = offer(real, explicit, k2, v2);
      if (o.open) continue;
      dimmed++;
      assert.deepEqual([o.blockers, o.apart!.with], [[k], [k]]);
      assert.ok(o.apart!.ways.length > 0 && o.apart!.ways.length < w.ways.length && o.cites.length > 0);
    }
  }
  assert.ok(dimmed > 0);
  // broken input: without the ways nothing follows and nothing is dimmed
  const without = structuredClone(real);
  delete without.relations!.ways;
  assert.deepEqual(constrained(without), []);
});

test("the line of a value kept out names the choices and the books that give it, a book of two chains once", () => {
  const c = made(4, 8), ways = c.relations!.ways!.ways, list = (x: string[]) => x.join(" and ");
  assert.deepEqual(booksOf(ways).map((b) => [b.name, b.ways.length]), [["Book 0", 2], ["Book 1", 2], ["Book 2", 2], ["Book 3", 2]]);
  assert.equal(apartLine("qaṣr", ways.slice(0, 3), list), "No one way has this with qaṣr. It is in Book 0 and Book 1.");
  assert.equal(apartLine("qaṣr", ways, list), "No one way has this with qaṣr. It is in Book 0, Book 1, Book 2 and 1 more.");
  assert.equal(apartLine("qaṣr", [], list), "No one way has this with qaṣr.");
});
