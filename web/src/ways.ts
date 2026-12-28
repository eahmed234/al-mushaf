/**
 * The ways of a reading: the books and chains it comes through, and what each gives for the options they differ on (the
 * catalogue's `relations.ways`, docs/packs.md). A choice stands where one way gives all of it. It is held to the ways
 * themselves and never to a list of the combinations they allow: that list doubles with each option. The judge is the
 * engine's (engine/src/ways.rs `conflict`), with its order; web/test/ways.test.ts holds the two together. No DOM.
 */
/** `gives`: by place in `over`, the values the way has. */
export interface Way { id: string; name: string; via: string; cite: string[]; gives: string[][] }
/** `also`: keys whose values are the option's too. `silent`: (place in `over`, place in `ways`) where no page says what
 *  the way gives: its `gives` has the default there. */
export interface Ways { id: string; over: { key: string; also?: string[] }[]; ways: Way[]; silent: [number, number][] }

/** An option's value, undefined where it is not set. */
type Get = (key: string) => string | undefined;
export const keysOf = (o: Ways["over"][number]): string[] => [o.key, ...(o.also ?? [])];
/** By place in `over`: the values set for the option's keys (none: it binds nothing). */
const setOf = (w: Ways, get: Get): string[][] => w.over.map((o) => keysOf(o).map(get).filter((v) => v !== undefined));
const givesAt = (way: Way, i: number, values: readonly string[]) => values.every((v) => way.gives[i].includes(v));

/** The ways that give all that is set. */
export function standing(w: Ways, get: Get): Way[] {
  const set = setOf(w, get);
  return w.ways.filter((way) => set.every((vs, i) => givesAt(way, i, vs)));
}

/**
 * What cannot stand together, by keys; null where some way gives it all. A smallest set of the options not at their
 * default that no way gives; where each such set needs an option at its default too, a smallest set of all of them. Of
 * several as small, the first in this order: the options not at their default, then the others, each in the order of
 * `over`.
 */
export function conflict(w: Ways, get: Get, isDefault: (key: string, value: string) => boolean): string[] | null {
  const set = setOf(w, get);
  // by way, the options it lacks: what cannot stand has one of each. A way that lacks all that another lacks says nothing more
  let need: number[][] = [];
  for (const way of w.ways) {
    const lacks = set.flatMap((vs, i) => (givesAt(way, i, vs) ? [] : [i]));
    if (!lacks.length) return null;
    if (need.some((n) => n.every((i) => lacks.includes(i)))) continue;
    need = need.filter((n) => !lacks.every((i) => n.includes(i)));
    need.push(lacks);
  }
  const there = set.flatMap((vs, i) => (vs.length ? [i] : []));
  const moved = (i: number) => keysOf(w.over[i]).some((k) => { const v = get(k); return v !== undefined && !isDefault(k, v); });
  const own = there.filter(moved);
  const order = need.every((n) => n.some((i) => own.includes(i))) ? own : [...own, ...there.filter((i) => !moved(i))];
  let left = 0;
  while (left < order.length && !met(need, order, left)) left++;
  const out: number[] = [];
  order.forEach((i, n) => {
    const more = need.filter((m) => !m.includes(i));
    if (left > 0 && met(more, order.slice(n + 1), left - 1)) { need = more; left--; out.push(i); }
  });
  return out.sort((a, b) => a - b).flatMap((i) => keysOf(w.over[i]).filter((k) => get(k) !== undefined));
}

/** Whether at most `k` options of `from` meet every set of `need`. */
function met(need: number[][], from: readonly number[], k: number): boolean {
  if (!need.length) return true;
  const can = need.map((m) => m.filter((i) => from.includes(i)));
  const least = can.reduce((a, b) => (b.length < a.length ? b : a));
  const most = Math.max(0, ...from.map((i) => can.filter((m) => m.includes(i)).length));
  if (k === 0 || most * k < need.length) return false;
  let open = [...from];
  for (const i of least) {
    open = open.filter((x) => x !== i);
    if (met(can.filter((m) => !m.includes(i)), open, k - 1)) return true;
  }
  return false;
}

/** The ways a refusal of `keys` (of `conflict`) is about: each gives all of it but one option. */
export function involved(w: Ways, keys: readonly string[], get: Get): Way[] {
  const set = setOf(w, (k) => (keys.includes(k) ? get(k) : undefined));
  return w.ways.filter((way) => set.filter((vs, i) => !givesAt(way, i, vs)).length === 1);
}
/** The pages of some ways, each once. */
export const pagesOf = (ways: readonly Way[]): string[] => [...new Set(ways.flatMap((x) => x.cite))];

/** Ways by book, in their order: a book can come by several chains. */
export function booksOf(ways: readonly Way[]): { name: string; ways: Way[] }[] {
  const out = new Map<string, Way[]>();
  for (const x of ways) out.set(x.name, [...(out.get(x.name) ?? []), x]);
  return [...out].map(([name, of]) => ({ name, ways: of }));
}

/** How many books a line names (src/beside.ts `apartLine`). */
export const NAMED = 3;
