/** The reader's choice (src/settle.ts) against options.ts `globalConflicts` and against brute force: what is set is
 *  kept and only unset keys move, the fewest and the earliest; a wajh is dimmed exactly when no completion has it; no
 *  allowed row is out of reach; a clashing link is cut down; the pages take what is settled. Every check is run again
 *  on a broken input it has to catch. The catalogues and packs are the built ones (build/pack). */
import { test } from "node:test";
import assert from "node:assert/strict";
import { globalConflicts, judged, wholeChoice, type Catalogue } from "../src/options.ts";
import { pageChoice, resolve, Refused } from "../src/pack.ts";
import { admit, constrained, offer, open, press, settle } from "../src/settle.ts";
import { loadPack } from "./packs.ts";
import { allPacks, cat, ruwatWithConstraints, wujuhOf } from "./pack_checks.ts";

type Choice = Record<string, string>;

const ruwat = ruwatWithConstraints();
const valid = (c: Catalogue, ch: Choice) => globalConflicts(c, ch).length === 0;
const def = (c: Catalogue, key: string) => c.keys.find((k) => k.key === key)!.wujuh[0].wajh;
const isFree = (c: Catalogue, key: string) => judged(c)(c.keys.find((k) => k.key === key)!) && !Object.hasOwn(c.tied, key);
/** The keys a choice can clash on: the panel's, and the tied ones an old link may name. */
const clashKeys = (c: Catalogue) => [...constrained(c), ...Object.keys(c.tied).filter((k) => constrained(c).some((p) => c.tied[k].includes(p)))];

let seed = 7;
const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31);
/** `n` random explicit choices over `keys`, each key set with probability `p`. */
function choices(c: Catalogue, keys: string[], n: number, p: number): Choice[] {
  return Array.from({ length: n }, () => {
    const out: Choice = {};
    for (const k of keys) if (rnd() < p) { const ws = wujuhOf(c, k); out[k] = ws[Math.floor(rnd() * ws.length)]; }
    return out;
  });
}
/** Every choice of one or two entries. */
function pairs(c: Catalogue, keys: string[]): Choice[] {
  const one = keys.flatMap((k) => wujuhOf(c, k).map((w) => ({ [k]: w })));
  return [...one, ...one.flatMap((a, i) => one.slice(i + 1).filter((b) => Object.keys(b)[0] !== Object.keys(a)[0]).map((b) => ({ ...a, ...b })))];
}

// --- validity ------------------------------------------------------------------------------------------------

/** `run` on each choice: null, or a choice that keeps every explicit wajh, adds only free keys and breaks nothing. */
function unsound(c: Catalogue, run: (explicit: Choice) => ReturnType<typeof settle>, list: Choice[]): string[] {
  const bad: string[] = [];
  for (const explicit of list) {
    const s = run(explicit);
    if (!s) continue;
    const moved = Object.keys(s.choice).filter((k) => !Object.hasOwn(explicit, k));
    if (!valid(c, s.choice)) bad.push(`${JSON.stringify(explicit)}: the settled choice breaks a constraint`);
    else if (Object.entries(explicit).some(([k, w]) => s.choice[k] !== w)) bad.push(`${JSON.stringify(explicit)}: a set wajh was changed`);
    else if (moved.some((k) => !isFree(c, k) || s.choice[k] === def(c, k))) bad.push(`${JSON.stringify(explicit)}: moved ${moved}`);
    else if (moved.some((k) => !s.followed[k]?.length || s.followed[k].some((e) => !Object.hasOwn(explicit, e)))) bad.push(`${JSON.stringify(explicit)}: ${moved} follows nothing set`);
  }
  return bad;
}

/** The rāwī's catalogue with the constraint `id` gone. */
function dropped(c: Catalogue, id: string): Catalogue {
  const out = structuredClone(c);
  out.constraints.enforced = out.constraints.enforced.filter((x) => x.id !== id);
  if (out.relations) out.relations.rows = out.relations.rows.filter((x) => x.id !== id);
  return out;
}

test("settle: no set wajh changed, only unset keys moved, nothing broken, for every rāwī with constraints", () => {
  assert.ok(ruwat.includes("warsh") && ruwat.length >= 3, `${ruwat}`);
  const report: string[] = [];
  for (const rawi of ruwat) {
    const c = cat(rawi), keys = clashKeys(c);
    const list = [...pairs(c, keys), ...choices(c, keys, 300, 0.15), ...choices(c, keys, 100, 0.6)];
    assert.deepEqual(unsound(c, (e) => settle(c, e), list).slice(0, 5), [], rawi);
    report.push(`${rawi} ${list.length} (${list.filter((e) => !settle(c, e)).length} cannot stand)`);
  }
  console.log(`  ${report.join(", ")}`);
});

test("settle: the soundness check catches a settle that misses a constraint, and one that drops a set key", () => {
  const c = cat("warsh"), list = pairs(c, clashKeys(c));
  const broken = dropped(c, "warsh_badal_dhawat_ya");
  assert.ok(unsound(c, (e) => settle(broken, e), list).some((m) => m.includes("breaks a constraint")));
  const ignoring = (e: Choice) => settle(c, Object.fromEntries(Object.entries(e).filter(([k]) => k !== "imala_ya")));
  assert.ok(unsound(c, ignoring, list).some((m) => m.includes("a set wajh was changed")));
});

// --- against brute force -------------------------------------------------------------------------------------

/** Warsh cut to a few of his keys, one of each shape of row (and the rows among them): small enough to try every
 *  completion. */
function warshCut(): Catalogue {
  const c = structuredClone(cat("warsh"));
  const keep = new Set(["badal", "imala_ya", "imala_alif_tanith", "lin_hamz", "madd_arid", "badal@10:51:7", "hamzatayn_wasl@10:51:7",
    "lin_hamz@7:20:10", "tarqiq_ra@2:200:10"]);
  c.relations!.rows = c.relations!.rows.filter((r) => r.over.every((p) => keep.has(p.key)));
  const ids = new Set(c.relations!.rows.map((r) => r.id));
  c.constraints.enforced = c.constraints.enforced.filter((x) => ids.has(x.id));
  return c;
}
const smallCats = (): [string, Catalogue][] => [["warsh (cut)", warshCut()], ...ruwat.filter((r) => r !== "warsh").map((r): [string, Catalogue] => [r, cat(r)])];

/** Every valid completion over the free keys, for what a choice sets besides them (a tied key, the stop's form). */
function brute(c: Catalogue) {
  const keys = constrained(c).filter((k) => isFree(c, k));
  const all = keys.reduce<Choice[]>((acc, k) => acc.flatMap((a) => wujuhOf(c, k).map((w) => ({ ...a, [k]: w }))), [{}]);
  const moved = (a: Choice) => Object.fromEntries(Object.entries(a).filter(([k, w]) => w !== def(c, k)));
  const cache = new Map<string, Choice[]>();
  const last = new Map<string, Choice[]>();
  return (explicit: Choice): Choice[] => {
    const asked = JSON.stringify(explicit);
    if (last.has(asked)) return last.get(asked)!;
    const extra = Object.fromEntries(Object.entries(explicit).filter(([k]) => !keys.includes(k)));
    const sig = JSON.stringify(extra);
    if (!cache.has(sig)) cache.set(sig, all.filter((a) => valid(c, { ...moved(a), ...extra })));
    const set = Object.entries(explicit).filter(([k]) => keys.includes(k));
    const got = cache.get(sig)!.filter((a) => set.every(([k, w]) => a[k] === w));
    last.set(asked, got);
    return got;
  };
}

/** Where `run`'s answers differ from brute force: whether a choice stands, and which completion has the fewest moves,
 *  then the earliest wujūh in the catalogue's order. */
function notFewest(c: Catalogue, completions: ReturnType<typeof brute>, run: (e: Choice) => ReturnType<typeof settle>, list: Choice[]): string[] {
  const bad: string[] = [];
  const keys = constrained(c).filter((k) => isFree(c, k));
  for (const explicit of list) {
    const got = run(explicit), can = completions(explicit);
    if (!got || !can.length) {
      if (!got !== !can.length) bad.push(`${JSON.stringify(explicit)}: settle ${got ? "gives one" : "gives none"}, brute force ${can.length}`);
      continue;
    }
    const rank = (a: Choice) => [keys.filter((k) => !Object.hasOwn(explicit, k) && a[k] !== def(c, k)).length, ...keys.map((k) => wujuhOf(c, k).indexOf(a[k]))];
    const less = (a: number[], b: number[]) => { const i = a.findIndex((x, j) => x !== b[j]); return i >= 0 && a[i] < b[i]; };
    const want = can.reduce((a, b) => (less(rank(b), rank(a)) ? b : a));
    const moved = Object.fromEntries(keys.filter((k) => !Object.hasOwn(explicit, k) && want[k] !== def(c, k)).map((k) => [k, want[k]]));
    const have = Object.fromEntries(Object.entries(got.choice).filter(([k]) => !Object.hasOwn(explicit, k)));
    if (JSON.stringify(Object.entries(have).sort()) !== JSON.stringify(Object.entries(moved).sort()))
      bad.push(`${JSON.stringify(explicit)}: moved ${JSON.stringify(have)}, the fewest is ${JSON.stringify(moved)}`);
  }
  return bad;
}

/** Where `is` differs from "some completion has this wajh with everything set". */
function wrongOpen(c: Catalogue, completions: ReturnType<typeof brute>, is: (e: Choice, k: string, w: string) => boolean, list: Choice[]): string[] {
  const bad: string[] = [];
  for (const explicit of list) {
    const can = completions(explicit);
    if (!can.length) continue;   // (never on screen: a clashing link is admitted first)
    for (const k of constrained(c)) for (const w of wujuhOf(c, k)) {
      // (a key not set is any of the completions' own; a set one, or the stop's form, is asked anew)
      const want = !Object.hasOwn(explicit, k) && isFree(c, k) ? can.some((a) => a[k] === w) : completions({ ...explicit, [k]: w }).length > 0;
      if (is(explicit, k, w) !== want) bad.push(`${JSON.stringify(explicit)} ${k}=${w}: ${want ? "has a completion" : "has none"}`);
    }
  }
  return bad;
}

test("settle and open equal brute force: fewest keys moved, then the earliest; dimmed exactly when nothing completes", () => {
  const report: string[] = [];
  for (const [name, c] of smallCats()) {
    const keys = clashKeys(c).filter((k) => c.keys.some((x) => x.key === k));
    const completions = brute(c);
    const list = [{}, ...pairs(c, keys), ...choices(c, keys, 200, 0.4)];
    assert.deepEqual(notFewest(c, completions, (e) => settle(c, e), list).slice(0, 5), [], name);
    const some = [{}, ...pairs(c, keys).filter((_, i) => i % 5 === 0), ...choices(c, keys, 60, 0.4)];
    assert.deepEqual(wrongOpen(c, completions, (e, k, w) => open(c, e, k, w), some).slice(0, 5), [], name);
    report.push(`${name}: ${list.length} choices over ${constrained(c).length} keys`);
  }
  console.log(`  ${report.join("; ")}`);
});

test("brute force catches: a constraint missed, the wujūh in another order, one tied key left out", () => {
  const c = warshCut(), completions = brute(c);
  const keys = clashKeys(c).filter((k) => c.keys.some((x) => x.key === k));
  const list = pairs(c, keys);
  const broken = dropped(c, "warsh_badal_dhawat_ya");
  assert.ok(wrongOpen(c, completions, (e, k, w) => open(broken, e, k, w), [{ badal: "qasr" }]).length > 0, "a constraint missed");
  assert.ok(notFewest(c, completions, (e) => settle(broken, e), list).length > 0, "a constraint missed");
  // badal's ṭūl before his tawassuṭ (the default stays): as many keys move, but not the earliest
  const swapped = structuredClone(c);
  swapped.keys.find((k) => k.key === "badal")!.wujuh.splice(1, 2, ...[...c.keys.find((k) => k.key === "badal")!.wujuh.slice(1)].reverse());
  assert.ok(notFewest(c, completions, (e) => settle(swapped, e), list).some((m) => m.includes("the fewest is")), "the order");
  const untied = structuredClone(c);
  for (const r of untied.relations!.rows) for (const p of r.over) delete p.also;
  assert.ok(wrongOpen(c, completions, (e, k, w) => open(untied, e, k, w), [{ imala_alif_tanith: "taqlil" }, { badal: "qasr" }]).length > 0, "a tied key not read");
});

// --- every allowed row can be pressed ------------------------------------------------------------------------

/** The allowed rows of every constraint, as (key, wajh) lists. */
function rows(c: Catalogue): [string, string][][] {
  const own = c.constraints.enforced.flatMap((x) => {
    const at = x.binds.find((b) => b.at_stop)?.at_stop ?? x;
    return at.allowed.map((a) => a.map((w, i): [string, string] => [at.cats[i], w]));
  });
  return own.filter((r) => r.every(([k]) => c.keys.some((x) => x.key === k)));
}
const orders = <T,>(l: T[]): T[][] => (l.length < 2 ? [l] : l.flatMap((x, i) => orders([...l.slice(0, i), ...l.slice(i + 1)]).map((r) => [x, ...r])));

/** The rows (that can stand at all) that pressing their wujūh in some order, from nothing set, does not reach. */
function unreachable(c: Catalogue, is: (e: Choice, k: string, w: string) => boolean): { bad: string[]; tried: number; never: number } {
  const bad: string[] = [];
  let tried = 0, never = 0;
  for (const row of rows(c)) {
    if (!settle(c, Object.fromEntries(row))) { never++; continue; }
    for (const order of orders(row)) {
      let explicit: Choice = {};
      tried++;
      for (const [k, w] of order) {
        if (!is(explicit, k, w)) { bad.push(`${order.map((p) => p.join("=")).join(" then ")}: ${k}=${w} dimmed after ${JSON.stringify(explicit)}`); break; }
        explicit = press(c, explicit, k, w, def(c, k));
      }
      const s = settle(c, explicit);
      if (s && row.every(([k, w]) => is(explicit, k, w)) && row.some(([k, w]) => (s.choice[k] ?? (k === "waqf" ? w : def(c, k))) !== w))
        bad.push(`${order.map((p) => p.join("=")).join(" then ")}: ends as ${JSON.stringify(s.choice)}`);
    }
  }
  return { bad, tried, never };
}

test("every allowed row of every constraint is reached by pressing its wujūh, in any order", () => {
  const report: string[] = [];
  for (const rawi of ruwat) {
    const c = cat(rawi);
    const got = unreachable(c, (e, k, w) => open(c, e, k, w));
    assert.deepEqual(got.bad.slice(0, 5), [], rawi);
    report.push(`${rawi} ${got.tried} orders (${got.never} rows stand with no choice of the other keys)`);
  }
  console.log(`  ${report.join(", ")}`);
});

test("reachability catches plain disabling: from Warsh's defaults neither tawassuṭ nor taqlīl could be pressed", () => {
  const c = cat("warsh");
  const plain = (e: Choice, k: string, w: string) => valid(c, { ...e, [k]: w });
  assert.equal(plain({}, "badal", "tawassut"), false);
  assert.equal(plain({}, "imala_ya", "taqlil"), false);
  assert.ok(unreachable(c, plain).bad.some((m) => m.includes("badal=tawassut dimmed")));
});

// --- follows, offers, press, admit -----------------------------------------------------------------------------

test("a chain: a set wajh that needs badal tawassuṭ moves it, and that moves imālah; both follow the set key", () => {
  const c = cat("warsh");
  const s = settle(c, { "lin_hamz@7:20:10": "tawassut" })!;
  assert.deepEqual([s.choice.badal, s.choice.imala_ya], ["tawassut", "taqlil"]);
  assert.deepEqual(s.followed, { badal: ["lin_hamz@7:20:10"], imala_ya: ["lin_hamz@7:20:10"] });
  assert.deepEqual(settle(c, {}), { choice: {}, followed: {} });
  // broken input: without the dhawāt al-yāʾ row imālah stays where it is
  assert.equal(settle(dropped(c, "warsh_badal_dhawat_ya"), { "lin_hamz@7:20:10": "tawassut" })!.choice.imala_ya, undefined);
});

test("offer: what stands in the way, its cite, and clearing it gives the wajh", () => {
  const c = cat("warsh");
  const o = offer(c, { badal: "qasr" }, "imala_ya", "taqlil");
  assert.ok(!o.open);
  assert.deepEqual(o.blockers, ["badal"]);
  assert.deepEqual(o.cites, c.constraints.enforced.find((x) => x.id === "warsh_badal_dhawat_ya")!.cite);
  assert.deepEqual(offer(c, {}, "imala_ya", "taqlil"), { open: true });
  assert.ok(!open(c, { imala_ya: "taqlil" }, "badal", "qasr"));
  assert.ok(open(c, {}, "badal", "qasr"));
  // every dimmed wajh of a random choice: clearing its blockers opens it, and no fewer keys do
  for (const rawi of ruwat) {
    const cc = cat(rawi), keys = constrained(cc);
    for (const explicit of choices(cc, keys, 25, 0.3)) {
      if (!settle(cc, explicit)) continue;
      for (const k of keys) for (const w of wujuhOf(cc, k)) {
        const got = offer(cc, explicit, k, w);
        if (got.open || !got.blockers) continue;
        const without = (drop: string[]) => Object.fromEntries(Object.entries(explicit).filter(([x]) => x !== k && !drop.includes(x)));
        assert.ok(settle(cc, { ...without(got.blockers), [k]: w }), `${rawi} ${k}=${w} ${JSON.stringify(explicit)}`);
        assert.ok(got.cites.length > 0, `${rawi} ${k}=${w}: no cite`);
        if (got.blockers.length === 1) assert.equal(settle(cc, { ...without([]), [k]: w }), null);
      }
    }
  }
});

test("press: the default leaves no entry unless something else would move it", () => {
  const c = cat("warsh");
  assert.deepEqual(press(c, {}, "badal", "qasr", "qasr"), {});
  assert.deepEqual(press(c, { badal: "tul" }, "badal", "qasr", "qasr"), {});
  assert.deepEqual(press(c, {}, "badal", "tawassut", "qasr"), { badal: "tawassut" });
  // imālah follows tawassuṭ: pressing fatḥ has to be kept (and is only offered where it can be)
  const kept = press(c, { madd_arid: "tawassut", "lin_hamz@7:20:10": "tawassut" }, "imala_ya", "taqlil", "fath");
  assert.equal(kept.imala_ya, "taqlil");
  assert.deepEqual(press(c, { badal: "tul", imala_ya: "taqlil" }, "imala_ya", "fath", "fath"), { badal: "tul" });
  const follows = settle(c, { "lin_hamz@7:20:10": "tawassut" })!;
  assert.equal(follows.choice.imala_ya, "taqlil");
  // broken input: without the rows that move badal's default, the default would be all a press of it needs
  assert.deepEqual(press(c, { imala_ya: "taqlil" }, "badal", "qasr", "qasr"), { imala_ya: "taqlil", badal: "qasr" });
  assert.deepEqual(press(dropped(c, "warsh_badal_dhawat_ya"), { imala_ya: "taqlil" }, "badal", "qasr", "qasr"), { imala_ya: "taqlil" });
});

/** What is wrong with what `run` admits. */
function badAdmit(c: Catalogue, run: (e: Choice) => ReturnType<typeof admit>, list: Choice[]): string[] {
  return list.flatMap((explicit) => {
    const a = run(explicit), say = JSON.stringify(explicit);
    if (!settle(c, a.kept)) return [`${say}: what is kept cannot stand`];
    if (Object.keys(a.kept).length + a.left.length !== Object.keys(explicit).length) return [`${say}: a key neither kept nor named`];
    if (a.left.some(([k, w]) => explicit[k] !== w)) return [`${say}: named what was not there`];
    if (settle(c, explicit) && a.left.length) return [`${say}: nothing to leave out`];
    if (a.left.some(([k, w]) => settle(c, { ...a.kept, [k]: w }))) return [`${say}: left out what could stand`];
    return [];
  });
}

test("admit: a clashing link keeps what can stand, the earlier first, and names the rest", () => {
  const c = cat("warsh");
  assert.deepEqual(admit(c, { badal: "qasr", imala_ya: "taqlil" }), { kept: { badal: "qasr" }, left: [["imala_ya", "taqlil"]] });
  assert.deepEqual(admit(c, { imala_ya: "taqlil", badal: "qasr" }), { kept: { imala_ya: "taqlil" }, left: [["badal", "qasr"]] });
  // one wajh against two: the one is left out, though it came first
  assert.deepEqual(admit(c, { badal: "qasr", imala_ya: "taqlil", "lin_hamz@7:20:10": "tawassut" }).left, [["badal", "qasr"]]);
  assert.deepEqual(admit(c, { badal: "nonesuch", lin_hamz: "tul" }).left, [["badal", "nonesuch"]]);
  for (const rawi of ruwat) {
    const cc = cat(rawi), keys = clashKeys(cc);
    assert.deepEqual(badAdmit(cc, (e) => admit(cc, e), [...choices(cc, keys, 60, 0.2), ...choices(cc, keys, 10, 0.8)]).slice(0, 5), [], rawi);
  }
  const clash = [{ badal: "qasr", imala_ya: "taqlil" }];
  assert.ok(badAdmit(c, (e) => ({ kept: e, left: [] }), clash).some((m) => m.includes("cannot stand")));
  assert.ok(badAdmit(c, () => ({ kept: {}, left: [["badal", "qasr"], ["imala_ya", "taqlil"]] }), clash).some((m) => m.includes("could stand")));
});

// --- a farsh word tied to a key ------------------------------------------------------------------------------

test("Khallād's sakt and the ṣād of 1:6:2: each moves the other where it is not set, the excluded pair is dimmed", () => {
  const c = cat("khallad"), row = "khallad_sakt_al_sirat", word = "farsh:1:6:2";
  const [ishmam, plain] = [true, false].map((f) => wujuhOf(c, word).find((w) => w.includes(" +") === f)!);
  assert.deepEqual([def(c, "sakt_al"), def(c, word)], ["none", ishmam]);
  assert.deepEqual(settle(c, {}), { choice: {}, followed: {} });
  assert.deepEqual(settle(c, { sakt_al: "sakt" }), { choice: { sakt_al: "sakt", [word]: plain }, followed: { [word]: ["sakt_al"] } });
  assert.deepEqual(settle(c, { [word]: plain }), { choice: { [word]: plain, sakt_al: "sakt" }, followed: { sakt_al: [word] } });
  // both set: the pair cannot stand, and the other wajh of each is dimmed, with what clears it and the row's cite
  assert.equal(settle(c, { sakt_al: "sakt", [word]: ishmam }), null);
  const o = offer(c, { sakt_al: "sakt" }, word, ishmam);
  assert.ok(!o.open);
  assert.deepEqual(o.blockers, ["sakt_al"]);
  assert.deepEqual(o.cites, c.constraints.enforced.find((x) => x.id === row)!.cite);
  assert.ok(!open(c, { [word]: plain }, "sakt_al", "none"));
  assert.ok(open(c, {}, word, plain) && open(c, {}, "sakt_al", "sakt"));
  assert.ok(constrained(c).includes(word));
  // a farsh word no row names is not let in
  const other = c.keys.find((k) => k.kind === "farsh" && k.key !== word)!;
  assert.ok(!judged(c)(other) && !constrained(c).includes(other.key));
  // broken input: without the row nothing follows the sakt, and the word is not judged at all
  const without = dropped(c, row);
  assert.deepEqual(settle(without, { sakt_al: "sakt" }), { choice: { sakt_al: "sakt" }, followed: {} });
  assert.ok(!judged(without)(without.keys.find((k) => k.key === word)!));
});

// --- the pages -----------------------------------------------------------------------------------------------

/** The pages (cut to what refuses a choice) that do not take what `run` settles. */
function refusedPages(c: Catalogue, packs: ReturnType<typeof allPacks>, run: (e: Choice) => Choice | null, list: Choice[]): string[] {
  const bad: string[] = [];
  for (const explicit of list) {
    const settled = run(explicit);
    if (!settled) continue;
    const whole = wholeChoice(c, settled);
    for (const p of packs) {
      try { resolve(p, pageChoice(p, whole).choice); } catch (e) {
        if (!(e instanceof Refused)) throw e;
        bad.push(`p${p.page} ${JSON.stringify(explicit)}: ${e.message}`);
        break;
      }
    }
  }
  return bad;
}

test("every page takes the settled choice", () => {
  for (const rawi of ruwat) {
    const c = cat(rawi), keys = clashKeys(c), packs = allPacks(rawi);
    const list = [...choices(c, keys, 60, 0.1), ...choices(c, keys, 40, 0.5)].map((e) => admit(c, e).kept);
    assert.deepEqual(refusedPages(c, packs, (e) => settle(c, e)?.choice ?? null, list).slice(0, 5), [], rawi);
  }
  const c = cat("warsh"), packs = allPacks("warsh");
  // broken input: the set choice read as it is, nothing following it
  assert.ok(refusedPages(c, packs, (e) => e, [{ badal: "tawassut" }]).length > 0);
});

test("a choice kept or linked before a ruling took it away: it is dropped, and its page is read", () => {
  /** The page as the reader's `read` (src/reader.ts) takes a kept choice: cut down where it cannot stand, then settled. */
  const page = (rawi: string, n: number, slot: string, kept: Choice) => {
    const c = cat(rawi), a = admit(c, kept), pack = loadPack(rawi, n);
    const now = settle(c, a.kept)!.choice, read = pageChoice(pack, wholeChoice(c, now));
    const word = (ch: Choice) => { const v = resolve(pack, ch); return JSON.stringify([v.rules.filter((r) => r.slot === slot).map((r) => [r.cat, r.wajh]), v.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((it) => it.t === "word" && it.slot === slot)]); };
    return { left: a.left.map(([k]) => k), now, is: word(read.choice), byDefault: word({}), said: read.dropped, whole: resolve(pack, read.choice) };
  };
  // Warsh, 2:233: the taghlīẓ of 2:233:36 is not read with the badal's qaṣr (budur 50)
  const lam = "taghliz_lam@2:233:36", both = page("warsh", 37, "2:233:36", { badal: "qasr", [lam]: "taghliz" });
  assert.deepEqual([both.left, both.is], [[lam], both.byDefault]);
  // the taghlīẓ kept alone, from when it was the default's and the badal unset: the badal follows it
  const alone = page("warsh", 37, "2:233:36", { [lam]: "taghliz" });
  assert.deepEqual([alone.left, ["tawassut", "tul"].includes(alone.now.badal)], [[], true]);
  assert.notEqual(alone.is, alone.byDefault);
  // Ibn Dhakwān's idghām at 22:36:16 is no option any more (wafi 132)
  const gone = page("ibn_dhakwan", 336, "22:36:16", { "idgham_saghir@22:36:16": "idgham" });
  assert.deepEqual([gone.is, gone.said], [gone.byDefault, []]);
  // broken input: the two of Warsh read as they were kept are refused by the page
  const c = cat("warsh");
  assert.ok(refusedPages(c, allPacks("warsh"), (e) => e, [{ badal: "qasr", [lam]: "taghliz" }]).length > 0);
});
