/**
 * What `./mushaf build` wrote, made fit to publish: the cites of a pack or stop bundle cut to book and page, with no book text
 * and no working note left, and a page's stops and madd places held to the page they were made against. scripts/shelve.ts
 * reads the build through these.
 */
import { createHash } from "node:crypto";
import { canonicalJSON } from "../src/pack.ts";
import { ARABIC, assertNoBookText, assertPublic, reduceCite, reduceCites } from "../src/publish.ts";

/** A pack bundle (build/pack/{layout}/{rawi}/{bundle}.json) as published: the build's `hash` dropped, constraint cites reduced to
 *  book and page (the resolver reads no cite). `x`, the bundle as read, is changed. Fails on book text. */
export function cleanBundle<T>(x: T & { hash?: unknown; pages: any }, where: string): T {
  delete x.hash;
  for (const p of Object.values(x.pages) as any[])
    for (const c of p.constraints) if (c.cite) c.cite = String(c.cite).split(/;\s*/).map(reduceCite).join("; ");
  assertNoBookText(x, where);
  return x;
}

/** A stop bundle (build/stop/{layout}/{rawi}/{bundle}.json) as published: the cites of its forms, starts, ends and ways reduced to
 *  book and page. `x`, the bundle as read, is changed. Fails on book text left in a cite, or a prose field or working note in
 *  the labels (`assertPublic`). */
export function cleanStops(x: any, where: string): any {
  for (const pg of Object.values(x.pages) as any[])
    // (and the word before the page, `b`)
    for (const row of [...Object.values(pg.stops), ...(pg.b ? [pg.b[1]] : [])] as any[])
      // (a form's cites, a start's and those of a value of the word's own option are their second field; those of a new
      // start's place their third)
      for (const [f, i] of [...[...row.f, ...(row.n ?? []), ...(row.o?.[1] ?? [])].map((f: any) => [f, 1]), ...(row.r ?? []).filter(Boolean).map((r: any) => [r, 2])]) {
        f[i] = reduceCites(f[i]);
        for (const c of f[i]) if (ARABIC.test(c)) throw new Error(`${where}: a cite holds book text: ${JSON.stringify(c)}`);
      }
  for (const e of Object.values(x.ends ?? {}) as { cites: string[] }[]) {
    e.cites = reduceCites(e.cites);
    for (const c of e.cites) if (ARABIC.test(c)) throw new Error(`${where}: a cite holds book text: ${JSON.stringify(c)}`);
  }
  for (const w of (x.ways ?? []) as [unknown, unknown, unknown, string[]][]) {
    w[3] = reduceCites(w[3]);
    for (const c of w[3]) if (ARABIC.test(c)) throw new Error(`${where}: a cite holds book text: ${JSON.stringify(c)}`);
  }
  assertPublic([x.labels, x.rule_names ?? {}, x.starts ?? {}, x.by_names ?? {}, x.ends ?? {}, x.way_labels ?? {}, x.why ?? {}], where);   // (the labels are the only free text; the items are page items, as in the packs)
  return x;
}

const bases = new WeakMap<object, string>();   // (a page's stops and its madd data are both held to it)
const baseOf = (view: object): string => {
  let h = bases.get(view);
  if (!h) bases.set(view, (h = createHash("sha256").update(canonicalJSON(view)).digest("hex").slice(0, 16)));
  return h;
};
/** What is wrong between a stop bundle and the pack bundle of the same rāwī and pages: a page with no pack page, or
 *  whose `base` is not the pack page view's hash (the stops were made against another build). */
export function baseProblems(stops: any, pack: any, where: string): string[] {
  const out: string[] = [];
  if (!pack) return [`${where}: no pack bundle for it`];
  for (const [p, pg] of Object.entries(stops.pages) as [string, any][]) {
    const pk = pack.pages[p];
    if (!pk) { out.push(`${where} page ${p}: not in the pack bundle`); continue; }
    const h = baseOf(pk.view);
    if (h !== pg.base) out.push(`${where} page ${p}: made against view ${pg.base}, the pack page's is ${h}`);
  }
  return out;
}

/** What is wrong between a madd bundle and the pack bundle of the same rāwī and pages: a page with no pack page, a
 *  pack page with no madd page, or a `base` that is not the pack page view's hash (made against another build). */
export function maddBaseProblems(madd: any, pack: any, where: string): string[] {
  const out = baseProblems(madd, pack, where);
  if (pack) for (const p of Object.keys(pack.pages)) if (!madd.pages[p]) out.push(`${where} page ${p}: in the pack bundle, not in the madd data`);
  return out;
}
