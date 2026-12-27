/**
 * The reader's choice against the rāwī's taḥrīr. What the reader SET (the explicit choice, what the link and
 * localStorage hold) is apart from what is only a default: where a default breaks a constraint with what was set, the
 * default gives way (`settle`), so the reading on screen is always a valid one and a wajh that cannot stand with the
 * set ones is shown disabled (`open`, `offer`). Pure, and knows no qirāʾāt rule: keys, wujūh, ties and constraints are
 * the catalogue's. Validity is options.ts `globalConflicts`, compiled here into small clauses so that the panel can ask
 * about every wajh at once; web/test/settle.test.ts holds the two equal.
 */
import { judged, offered } from "./options.ts";
import type { SlimCatalogue } from "./publish.ts";

type Choice = Readonly<Record<string, string>>;

/** A supplier of a binding's category (options.ts `bindingPack`): the key read (`source`: the key it is tied to on
 *  those pages), and the wujūh of both there. */
interface Term { source: string; wujuh: string[]; sourceWujuh: string[] }
/** One thing that must hold: a tuple of a relation's row (`reading`: each position's key, on the whole reading), or a
 *  constraint as some pages bind it (`pack`). */
type Clause =
  | { id: string; kind: "reading"; names: string[]; allowed: Set<string> }
  | { id: string; kind: "pack"; terms: Term[]; allowed: string[][] };

interface Model {
  clauses: Clause[];
  /** The keys a repair may move: untied keys of `defaults` with two or more wujūh → their wujūh, the default first. */
  free: Map<string, string[]>;
  /** Every key a row can read (options.ts `judged`) → its default wajh. */
  defaults: Map<string, string>;
  tied: Record<string, string[]>;
  order: Map<string, number>;
  /** The keys whose wajh some clause reads (directly or through a tie): no other key can be blocked or moved. */
  bound: Set<string>;
}

const models = new WeakMap<SlimCatalogue, Model>();
const join = (ws: readonly string[]) => ws.join("\u0001");

function product<T>(lists: T[][]): T[][] {
  return lists.reduce<T[][]>((acc, l) => acc.flatMap((a) => l.map((x) => [...a, x])), [[]]);
}

function compile(cat: SlimCatalogue): Model {
  const clauses: Clause[] = [];
  for (const row of cat.relations?.rows ?? []) {
    const allowed = new Set(row.allowed.map(join));
    for (const names of product(row.over.map((p) => [p.key, ...(p.also ?? [])]))) clauses.push({ id: row.id, kind: "reading", names, allowed });
  }
  for (const c of cat.constraints.enforced) {
    for (const b of c.binds ?? []) {
      if (cat.relations && !b.at_stop) continue;   // (the relation judges the rest: options.ts `globalConflicts`)
      const own = b.at_stop ? { ...c, ...b.at_stop } : c;
      const wujuh = new Map(b.keys);
      const terms: Term[] = [];
      for (const name of own.cats) {
        const at = wujuh.has(name) ? name : b.keys.find(([k]) => b.as_base[k] === name)?.[0];
        if (at === undefined) break;
        const source = b.tied[at] ?? at;
        terms.push({ source, wujuh: wujuh.get(at)!, sourceWujuh: wujuh.get(source)! });
      }
      if (terms.length === own.cats.length) clauses.push({ id: c.id, kind: "pack", terms, allowed: own.allowed });
    }
  }
  const free = new Map<string, string[]>(), defaults = new Map<string, string>(), order = new Map<string, number>();
  const reads = judged(cat);
  cat.keys.forEach((k, i) => {
    order.set(k.key, i);
    if (!reads(k)) return;
    defaults.set(k.key, k.wujuh[0].wajh);
    if (!k.tied_to && !Object.hasOwn(cat.tied, k.key) && k.wujuh.length > 1) free.set(k.key, k.wujuh.map((w) => w.wajh));
  });
  const bound = new Set<string>();
  for (const c of clauses) {
    for (const n of c.kind === "reading" ? c.names : c.terms.map((t) => t.source)) {
      bound.add(n);
      for (const p of cat.tied[n] ?? []) bound.add(p);
    }
  }
  return { clauses, free, defaults, tied: cat.tied, order, bound };
}

function model(cat: SlimCatalogue): Model {
  let m = models.get(cat);
  if (!m) models.set(cat, m = compile(cat));
  return m;
}

/** The key's wajh in the whole choice `set` (options.ts `wholeChoice`): its own, else its parent's where tied. */
function whole(m: Model, set: Choice, name: string): string | undefined {
  if (Object.hasOwn(set, name)) return set[name];
  const p = m.tied[name]?.find((x) => Object.hasOwn(set, x));
  return p === undefined ? undefined : set[p];
}

function holds(m: Model, c: Clause, set: Choice): boolean {
  if (c.kind === "reading") {
    const vals: string[] = [];
    for (const n of c.names) {
      const v = whole(m, set, n) ?? m.defaults.get(n);
      if (v === undefined) return true;   // a key the reading has not: the row does not bind on it
      vals.push(v);
    }
    return c.allowed.has(join(vals));
  }
  // as pack.ts `indices` + `violated`; a stop's form not chosen is whichever the constraint allows (`stopForm`)
  const per = c.terms.map((t) => {
    const v = whole(m, set, t.source);
    const i = v === undefined ? -1 : t.sourceWujuh.indexOf(v);
    if (i < 0 && t.source === "waqf") return t.wujuh;
    return [t.wujuh[Math.max(0, i)]];
  });
  return product(per).some((vals) => c.allowed.some((a) => a.length === vals.length && a.every((w, j) => w === vals[j])));
}

interface Solution {
  /** Key → the wajh it was moved to (never a default). */
  moved: Record<string, string>;
}

/**
 * The completion of `explicit` with the fewest keys moved from their default, among those the one with the earliest
 * wujūh in the catalogue's order (the default first), or null. `any`: the first completion found (is there one?).
 * `skip`: constraints left out (for naming which ones block). Branch and bound in catalogue order with forward
 * checking; where the defaults of all the keys not yet tried hold, that completion is the node's best.
 */
function solve(m: Model, explicit: Choice, any = false, skip?: ReadonlySet<string>): Solution | null {
  const set: Record<string, string> = { ...explicit };
  const clauses = skip ? m.clauses.filter((c) => !skip.has(c.id)) : m.clauses;
  const deps: string[][] = clauses.map((c) => {
    const out = new Set<string>();
    for (const n of c.kind === "reading" ? c.names : c.terms.map((t) => t.source)) {
      if (Object.hasOwn(explicit, n)) continue;
      for (const k of m.tied[n] ?? [n]) if (m.free.has(k) && !Object.hasOwn(explicit, k)) out.add(k);
    }
    return [...out];
  });
  const vars = [...new Set(deps.flat())].sort((a, b) => m.order.get(a)! - m.order.get(b)!);
  const at = new Map(vars.map((v, i) => [v, i]));
  const wujuh = vars.map((v) => m.free.get(v)!);
  const of: number[][] = vars.map(() => []);
  deps.forEach((ds, c) => ds.forEach((d) => of[at.get(d)!].push(c)));
  const pending = deps.map((d) => d.length);
  const done = vars.map(() => false);
  const put = (i: number, j: number) => { if (j > 0) set[vars[i]] = wujuh[i][j]; else delete set[vars[i]]; };

  /** Cuts the domain of the one open key of clause `c` to the wujūh it holds with. */
  const narrow = (dom: number[][], c: number): boolean => {
    const i = at.get(deps[c].find((d) => !done[at.get(d)!])!)!;
    dom[i] = dom[i].filter((j) => { put(i, j); const ok = holds(m, clauses[c], set); put(i, 0); return ok; });
    return dom[i].length > 0;
  };

  let dom = wujuh.map((ws) => ws.map((_, j) => j));
  for (let c = 0; c < clauses.length; c++) {
    if (pending[c] === 0 && !holds(m, clauses[c], set)) return null;
    if (pending[c] === 1 && !narrow(dom, c)) return null;
  }

  let best = Infinity, found: Record<string, string> | null = null;
  const walk = (cost: number, here: number[][]): boolean => {
    let lb = 0, first = -1;
    for (let i = 0; i < vars.length; i++) {
      if (done[i]) continue;
      if (first < 0) first = i;
      if (here[i][0] !== 0) lb++;
    }
    if (cost + lb >= best) return false;
    if (lb === 0 && clauses.every((c, n) => pending[n] === 0 || holds(m, c, set))) {
      best = cost;
      found = {};
      for (let i = 0; i < vars.length; i++) if (done[i] && Object.hasOwn(set, vars[i])) found[vars[i]] = set[vars[i]];
      return any;
    }
    const i = first;
    for (const j of here[i]) {
      done[i] = true;
      put(i, j);
      const next = here.slice();
      next[i] = [j];
      let ok = true;
      for (const c of of[i]) pending[c]--;
      for (const c of of[i]) {
        if (pending[c] === 0) ok = holds(m, clauses[c], set);
        else if (pending[c] === 1) ok = narrow(next, c);
        if (!ok) break;
      }
      const stop = ok && walk(cost + (j > 0 ? 1 : 0), next);
      for (const c of of[i]) pending[c]++;
      put(i, 0);
      done[i] = false;
      if (stop) return true;
    }
    return false;
  };
  walk(0, dom);
  return found ? { moved: found } : null;
}

export interface Settled {
  /** The explicit choice and the keys moved to follow it: what the page is read with. */
  choice: Record<string, string>;
  /** Each moved key → the explicit keys it follows. */
  followed: Record<string, string[]>;
}

const without = (c: Choice, keys: readonly string[]): Record<string, string> =>
  Object.fromEntries(Object.entries(c).filter(([k]) => !keys.includes(k)));
const pick = (c: Choice, keys: readonly string[]): Record<string, string> =>
  Object.fromEntries(Object.entries(c).filter(([k]) => keys.includes(k)));

/** Every wajh of `explicit` kept, and where a default breaks a constraint with them, only keys the reader did not set
 *  moved (fewest, then earliest in the catalogue). Null when the explicit wujūh cannot stand together. */
export function settle(cat: SlimCatalogue, explicit: Choice): Settled | null {
  const m = model(cat);
  const s = solve(m, explicit);
  if (!s) return null;
  const own = Object.keys(explicit).filter((k) => m.bound.has(k));
  const followed: Record<string, string[]> = {};
  for (const key of Object.keys(s.moved)) {
    const moves = (keys: string[]) => Object.hasOwn(solve(m, pick(explicit, keys))?.moved ?? {}, key);
    const alone = own.find((k) => moves([k]));
    let why = alone === undefined ? own : [alone];
    if (alone === undefined) for (const k of own) { const less = why.filter((x) => x !== k); if (moves(less)) why = less; }
    followed[key] = why;
  }
  return { choice: { ...explicit, ...s.moved }, followed };
}

/** May `key` be set to `wajh`, keeping everything else the reader set? */
export function open(cat: SlimCatalogue, explicit: Choice, key: string, wajh: string): boolean {
  const m = model(cat);
  return !m.bound.has(key) || solve(m, { ...explicit, [key]: wajh }, true) !== null;
}

/** The fewest of `explicit`'s keys (the later ones first) to clear so that the rest stands with `extra`; null when
 *  `extra` cannot stand even alone. */
function correction(m: Model, explicit: Choice, extra: Choice): string[] | null {
  const ok = (dropped: string[]) => solve(m, { ...without(explicit, dropped), ...extra }, true) !== null;
  if (ok([])) return [];
  const own = Object.keys(explicit).filter((k) => m.bound.has(k) && !Object.hasOwn(extra, k));
  if (!ok(own)) return null;
  const late = [...own].reverse();
  const choose = (n: number, from: number, taken: string[]): string[] | null => {
    if (!n) return ok(taken) ? taken : null;
    for (let i = from; i <= late.length - n; i++) {
      const got = choose(n - 1, i + 1, [...taken, late[i]]);
      if (got) return got;
    }
    return null;
  };
  for (let n = 1; n <= Math.min(3, own.length); n++) {
    const got = choose(n, 0, []);
    if (got) return got;
  }
  const left: string[] = [];   // (many at once: keep each, in the choice's order, that still stands)
  for (const [i, k] of own.entries()) if (!ok([...left, ...own.slice(i + 1)])) left.push(k);
  return left;
}

export interface Admitted {
  kept: Record<string, string>;
  left: [key: string, wajh: string][];
}

/** For a stored or linked choice whose wujūh clash: as many as can stand, the earlier ones first, and what was left out. */
export function admit(cat: SlimCatalogue, explicit: Choice): Admitted {
  const left = correction(model(cat), explicit, {}) ?? [];
  return { kept: without(explicit, left), left: Object.entries(explicit).filter(([k]) => left.includes(k)) };
}

export type Offer =
  | { open: true }
  /** `blockers`: the set keys to clear to have it (null: no choice of the reader's gives it). `cites`: of the
   *  constraints that keep it out. */
  | { open: false; blockers: string[] | null; cites: string[] };

/** `open`, and where it is not, what stands in the way. */
export function offer(cat: SlimCatalogue, explicit: Choice, key: string, wajh: string): Offer {
  if (open(cat, explicit, key, wajh)) return { open: true };
  const m = model(cat);
  const base = without(explicit, [key]), want = { [key]: wajh };
  // the constraints it takes to keep it out: each one the answer does not need is left out
  const all = [...new Set(m.clauses.map((c) => c.id))];
  const skip = new Set<string>();
  for (const id of all) if (!solve(m, { ...base, ...want }, true, new Set([...skip, id]))) skip.add(id);
  const cites = all.filter((id) => !skip.has(id)).flatMap((id) =>
    cat.constraints.enforced.find((c) => c.id === id)?.cite ?? cat.relations?.rows.find((r) => r.id === id)?.cite ?? []);
  return { open: false, blockers: correction(m, base, want), cites: [...new Set(cites)] };
}

/**
 * The explicit choice after the reader presses `wajh` of `key`: an entry, or none where it is the default (`def`: the
 * page's, or the catalogue's off the page) and nothing else would move it, so that pressing the default goes back to
 * the unset key.
 */
export function press(cat: SlimCatalogue, explicit: Choice, key: string, wajh: string, def: string): Record<string, string> {
  const base = without(explicit, [key]);
  if (wajh === def) {
    const s = settle(cat, base);
    if (s && (s.choice[key] ?? def) === wajh) return base;
  }
  return { ...base, [key]: wajh };
}

/** The keys with a row in the panel that another choice can dim or move (tests). */
export const constrained = (cat: SlimCatalogue): string[] => {
  const m = model(cat);
  return cat.keys.filter((k) => m.bound.has(k.key) && (offered(k) || k.kind === "waqf")).map((k) => k.key);
};
