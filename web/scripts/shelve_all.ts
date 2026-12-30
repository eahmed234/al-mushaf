/** Both rounds of scripts/shelve.ts over the whole muṣḥaf, for a set of readings: a tree under `out` (`data/v{schema}/` for
 *  the twenty, `data/v{schema}-ways/` for those beside them: scripts/beside.ts) and its index. */
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { bundleOf, type Bundle } from "../src/pack.ts";
import { DATA_SCHEMA, type DataIndex, type LayoutEntry } from "../src/readings.ts";
import { onWorkers, workerCount } from "./pool.ts";
import { inputsOf, type Common, type Dirs, type Head, type PagesJob, type PagesMade, type PartJob, type PartMade } from "./shelve.ts";
import { codeFiles, jobCache, type JobCache } from "./shelve_cache.ts";

/** Pages of a layout in a file. */
const PAGES = 32;
const HOW = "build them with: ./mushaf build (from the repo root)";

/** What was published of a layout, for its site.json and āyah indexes. */
export interface Shelved { lines: PagesMade["lines"]; heads: Head[] }

export interface Plan {
  ruwat: string[];
  parts: PartJob[];
  /** The index of the parts made, with no page file in it yet. */
  index(parts: PartMade[], options: Record<string, LayoutEntry["options"]>, more: DataIndex["more"]): DataIndex;
  pages(index: DataIndex): PagesJob[];
}
/** The jobs of both rounds, for the readings `ids`. The words are put in order, and the font, the rukūʿ marks and the
 *  lengths taken, from Ḥafṣ's pages, or from the first reading's where the set has no Ḥafṣ. */
export function plan(out: string, dirs: Record<string, Dirs>, ids: readonly string[]): Plan {
  const layouts = Object.keys(dirs), [home] = layouts;
  const ruwat = [...ids].sort(), lead = ruwat.includes("hafs") ? "hafs" : ruwat[0];
  const pack = (layout: string, rawi: string, name: string): Bundle => {
    const f = join(dirs[layout].packs, rawi, `${name}.json`);
    if (!existsSync(f)) throw new Error(`${f}: missing\n  ${HOW}`);
    return JSON.parse(readFileSync(f, "utf8"));
  };
  // each page's first word in the order of the muṣḥaf, by the lead's pages
  const order = new Map<string, number>(), first: Record<string, Map<number, string>> = {};
  for (const l of layouts) {
    first[l] = new Map();
    for (const f of readdirSync(join(dirs[l].packs, lead)).sort()) for (const [p, x] of Object.entries(pack(l, lead, f.slice(0, -5)).pages))
      for (const line of x.view.lines) for (const it of line.items ?? []) if (it.t === "word") {
        if (!first[l].has(+p)) first[l].set(+p, it.slot!);
        if (l === home && !order.has(it.slot!)) order.set(it.slot!, order.size);
      }
  }
  const pagesOf = (l: string) => [...first[l].keys()].sort((a, b) => a - b), place = (l: string, p: number) => order.get(first[l].get(p)!)!;
  const cuts = [...new Set(pagesOf(home).map((p) => bundleOf(p)))].map((b) => pagesOf(home).filter((p) => bundleOf(p) === b));
  const common: Common = { out, dirs, ruwat };
  const starts = cuts.map((ps) => place(home, ps[0]));
  const partJobs: PartJob[] = cuts.map((ps, part) => {
    const from = place(home, ps[0]), to = part + 1 < cuts.length ? place(home, cuts[part + 1][0]) : order.size;
    const pages = Object.fromEntries(layouts.map((l) => {
      const all = pagesOf(l), on = all.filter((p, i) => place(l, p) < to && (i + 1 < all.length ? place(l, all[i + 1]) : order.size) > from);
      return [l, [on[0], on[on.length - 1]] as [number, number]];
    }));
    return { ...common, part, pages };
  });
  const one = pack(home, lead, bundleOf(pagesOf(home)[0])).pages[pagesOf(home)[0]].view as any, { marks: _, ...ruku } = one.ruku;
  const index: Plan["index"] = (parts, options, more) => ({
    schema: DATA_SCHEMA, font: one.font, ruku,
    alifs: JSON.parse(readFileSync(join(dirs[home].madds, lead, `${bundleOf(pagesOf(home)[0])}.json`), "utf8")).alifs,
    ruwat: Object.fromEntries(ruwat.map((r) => { const v = Object.values(pack(home, r, bundleOf(pagesOf(home)[0])).pages)[0].view as any; return [r, { ayah_count: v.ayah_count, signs: v.signs }]; })),
    parts, layouts: Object.fromEntries(layouts.map((l) => [l, { pages: [], options: options[l] }])), more,
  });
  const pages: Plan["pages"] = (index) => layouts.flatMap((layout) => {
    const all = pagesOf(layout), from = [...new Set(all.map((p) => Math.floor((p - 1) / PAGES)))];
    return from.map((k) => { const on = all.filter((p) => Math.floor((p - 1) / PAGES) === k); const last = on[on.length - 1], next = all[all.indexOf(last) + 1];
      const of = (i: number) => starts.findLastIndex((x) => x <= i);
      const held: [number, number] = [of(place(layout, on[0])), of(next === undefined ? order.size - 1 : place(layout, next) - 1)];
      // the index a job is given names its own parts alone (to read another is an error): so a changed part makes again the
      // pages that are put together from it, and no others (scripts/shelve_cache.ts)
      const mine = { ...index, parts: index.parts.map((e, i) => (i >= held[0] && i <= held[1] ? e : null!)) };
      return { ...common, layout, index: mine, pages: [on[0], last] as [number, number], parts: held }; });
  });
  return { ruwat, parts: partJobs, index, pages };
}

const WORKER = new URL("./shelve.ts", import.meta.url);
/** The publish's pass cache (scripts/shelve_cache.ts), or null with WEB_NO_CACHE, or on CI, which keeps none. */
export function publishCache(): JobCache<PartJob | PagesJob> | null {
  if (process.env.WEB_NO_CACHE || process.env.CI) return null;
  const dir = join(process.env.WEB_CACHE_DIR ?? fileURLToPath(new URL("../../build/cache/web", import.meta.url)), "assets");
  return jobCache(dir, codeFiles([fileURLToPath(WORKER), fileURLToPath(import.meta.url)]), inputsOf);
}

/** The answers to the jobs, in their order: from the cache where it has a job, else from `n` workers, whose answers it keeps. */
async function answered<J extends PartJob | PagesJob, A>(jobs: J[], n: number, cache: JobCache<PartJob | PagesJob> | null): Promise<A[]> {
  const got = jobs.map((j) => cache?.take<A>(j)), todo = jobs.filter((_, i) => got[i] === undefined);
  const made = await onWorkers<J, A>(WORKER, todo, n);
  made.forEach((a, i) => cache?.put(todo[i], a));
  let next = 0;
  return got.map((x) => x ?? made[next++]);
}

/** `options`: by layout, each rāwī's catalogue as published. Gives the index, which the caller stamps and writes, what each
 *  layout's pages say (`pages`), and how many places of each kind are written with a page and not with its part (`own`). */
export async function shelve(out: string, dirs: Record<string, Dirs>, ids: readonly string[], options: Record<string, LayoutEntry["options"]>, more: DataIndex["more"], cache: JobCache<PartJob | PagesJob> | null = null):
  Promise<{ index: DataIndex; pages: Record<string, Shelved>; own: Record<string, number> }> {
  const n = Math.max(1, workerCount()), { ruwat, ...jobs } = plan(out, dirs, ids);
  const index = jobs.index(await answered<PartJob, PartMade>(jobs.parts, n, cache), options, more);
  // (the pages are put together from the parts: what else the index says is no part of a page's job)
  const pageJobs = jobs.pages({ ...index, layouts: {}, more: {} as DataIndex["more"] });
  const made = await answered<PagesJob, PagesMade>(pageJobs, n, cache), own: Record<string, number> = {};
  const pages: Record<string, Shelved> = Object.fromEntries(Object.keys(dirs).map((l) => [l, { lines: Object.fromEntries(ruwat.map((r) => [r, []])), heads: [] }]));
  made.forEach(({ own: o, lines, heads, ...e }, i) => {
    index.layouts[pageJobs[i].layout].pages.push(e);
    const of = pages[pageJobs[i].layout];
    of.heads.push(...heads);
    for (const r of ruwat) of.lines[r].push(...lines[r]);
    for (const [k, v] of Object.entries(o)) own[`${pageJobs[i].layout} ${k}`] = (own[`${pageJobs[i].layout} ${k}`] ?? 0) + v;
  });
  return { index, pages, own };
}
