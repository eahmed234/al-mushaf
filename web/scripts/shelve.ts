/**
 * The readings as published (src/readings.ts has the files' form, docs/packs.md the reasons): made of what `./mushaf build`
 * wrote, on worker threads (scripts/pool.ts), in two rounds.
 *
 *   part    the words and the stops of eight pages of the Madinah print, of every rāwī, in the form most page layouts read them
 *   pages   the pages of a file of one layout: put together by the client's own code (src/readings.ts), held against the pages
 *           built, and what differs written with the page. Then put together again and compared whole: a page that is not the
 *           page built, for any rāwī, fails the publish.
 *
 * A job whose code and inputs are those of a run that passed is not run again (scripts/shelve_cache.ts): it reads the build
 * only through `inputsOf`, and takes nothing that is not in the job itself.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { isMainThread, parentPort } from "node:worker_threads";
import { bundleOf, PACK_SCHEMA, type Bundle, type IndexFile, type Pack, type PackItem, type PackLine } from "../src/pack.ts";
import {
  assemble, assembleStops, DATA_SCHEMA, full, mapRow, slotsOf, type DataIndex, type PageFile, type PageOwn, type RawiPage, type StopFile, type TextFile,
} from "../src/readings.ts";
import type { StopBundle, StopPage } from "../src/stops.ts";
import { baseProblems, cleanBundle, cleanStops, maddBaseProblems } from "./built.ts";
import { put } from "./data_tree.ts";

type Json = Record<string, any>;
/** A layout's folders in the build. */
export interface Dirs { packs: string; stops: string; madds: string }
export interface Common { out: string; dirs: Record<string, Dirs>; ruwat: string[] }
/** `pages`: by layout, those with a word of the part. */
export interface PartJob extends Common { part: number; pages: Record<string, [number, number]> }
/** `parts`: the first and last with a word of the pages. */
export interface PagesJob extends Common { layout: string; pages: [number, number]; parts: [number, number]; index: DataIndex }
export interface PartMade { words: number; text: IndexFile; stop: IndexFile }
/** What Ḥafṣ's page says for the running heads: its reference, and the sūrahs that begin on it. */
export interface Head { page: number; ref: string; surahs: { n: number; name: string | null }[] }
/** `lines`: by rāwī, each page as `ayahLines` cuts it, for his āyah index. */
export type PagesMade = IndexFile & { pages: [number, number]; own: Record<string, number>; lines: Record<string, [page: number, view: { lines: PackLine[] }][]>; heads: Head[] };

/** The schemas of the build this reads (engine/src/pack.rs, stops.rs and madd_data.rs `SCHEMA`). */
export const BUILT = { pack: PACK_SCHEMA, stop: 1, madd: 1 } as const;

/** Two JSON values are the same, whatever the order of an object's fields (as `isDeepStrictEqual`, in less time). */
export function same(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (typeof a !== "object" || typeof b !== "object" || !a || !b || Array.isArray(a) !== Array.isArray(b)) return false;
  if (Array.isArray(a)) return a.length === (b as unknown[]).length && a.every((x, i) => same(x, (b as unknown[])[i]));
  const keys = Object.keys(a);
  return keys.length === Object.keys(b).length && keys.every((k) => Object.hasOwn(b, k) && same((a as Json)[k], (b as Json)[k]));
}

/** A list with each different thing once, and its number. */
class Table<T = unknown> {
  readonly list: T[] = [];
  private readonly at = new Map<string, number>();
  add(x: T): number {
    const k = JSON.stringify(x);
    let i = this.at.get(k);
    if (i === undefined) { this.at.set(k, (i = this.list.length)); this.list.push(x); }
    return i;
  }
}
const most = <T>(xs: readonly T[]): T => {
  const n = new Map<string, number>(), key = xs.map((x) => JSON.stringify(x));
  if (key.every((k) => k === key[0])) return xs[0];
  for (const k of key) n.set(k, (n.get(k) ?? 0) + 1);
  return xs[key.indexOf([...n].reduce((a, b) => (b[1] > a[1] ? b : a))[0])];
};

/** The files of the build a job reads, by what each is: the bundles of its pages (a part's, of every layout; a pages job's, of
 *  its own), of every rāwī. They are its inputs to the publish's cache, and `built` reads no other. */
export function inputsOf(job: PartJob | PagesJob): ReadonlyMap<string, string> {
  let m = inputs.get(job);
  if (m) return m;
  inputs.set(job, (m = new Map()));
  const ranges: [string, [number, number]][] = "index" in job ? [[job.layout, job.pages]] : Object.entries(job.pages);
  for (const [layout, [from, to]] of ranges) {
    const bundles = new Set(Array.from({ length: to - from + 1 }, (_, i) => bundleOf(from + i)));
    for (const rawi of job.ruwat) for (const b of bundles) for (const kind of ["packs", "stops", "madds"] as const)
      m.set(`${layout}/${kind}/${rawi}/${b}`, join(job.dirs[layout][kind], rawi, `${b}.json`));
  }
  return m;
}
const inputs = new WeakMap<object, Map<string, string>>();

/** A bundle of the build, with its stops and its madd data, their cites cut to book and page and each held to the others. */
interface Built { pack: Bundle; stop: StopBundle; madd: Json }
const kept = new Map<string, Built>();
export function built(job: PartJob | PagesJob, layout: string, rawi: string, page: number): Built {
  const name = `${rawi}/${bundleOf(page)}`, id = `${layout}/${name}`;
  const got = kept.get(id);
  if (got) return got;
  const read = (kind: keyof Dirs) => {
    const f = inputsOf(job).get(`${layout}/${kind}/${name}`);
    if (!f) throw new Error(`${layout}/${kind}/${name} is read, and is not among the job's inputs`);
    return JSON.parse(readFileSync(f, "utf8"));
  };
  const pack = cleanBundle(read("packs"), id) as Bundle, stop = cleanStops(read("stops"), id), madd = read("madds");
  // (each once: every page has a word of some part, so the first round comes to the first page of every bundle)
  const first = Math.min(...Object.keys(pack.pages).map(Number)), wrong = "index" in job || first < job.pages[layout][0] ? [] : [...schemaProblems({ pack, stop, madd }, layout, id), ...baseProblems(stop, pack, `stop ${id}`), ...maddBaseProblems(madd, pack, `madd ${id}`)];
  if (wrong.length) throw new Error(`the build does not hold together (build it again: ./mushaf build):\n  ${wrong.slice(0, 20).join("\n  ")}`);
  if (kept.size >= 200) kept.delete(kept.keys().next().value!);
  const x = { pack, stop, madd };
  kept.set(id, x);
  return x;
}
/** What is wrong with the bundles of a layout by what they say of themselves: another schema, another layout, made for other packs. */
export function schemaProblems(b: Record<keyof typeof BUILT, any>, layout: string, where: string): string[] {
  return (Object.keys(BUILT) as (keyof typeof BUILT)[]).flatMap((k) => [
    ...(b[k].schema === BUILT[k] ? [] : [`${k} ${where}: schema ${b[k].schema}, publishing ${BUILT[k]}`]),
    ...(b[k].layout === layout ? [] : [`${k} ${where}: of ${b[k].layout}, publishing ${layout}`]),
    ...(k === "pack" || b[k].pack === BUILT.pack ? [] : [`${k} ${where}: made against pack schema ${b[k].pack}, publishing ${BUILT.pack}`]),
  ]);
}
const wordsOf = (p: Pack): PackItem[] => p.view.lines.flatMap((l) => (l.items ?? []).filter((x) => x.t === "word" || x.t === "empty"));

/** A page's text lines as the āyah index reads them (src/nav.ts `ayahStarts`): the āyah ends, and of the words between two only the
 *  first of each sūrah. */
export function ayahLines(p: Pack): PackLine[] {
  let was = "";
  return p.view.lines.filter((l) => l.type === "text").map((l) => ({ type: "text", items: l.items!.flatMap(({ t, slot, n }) => {
    if (t !== "word" && t !== "ayah") return [];
    const now = t === "word" ? slot!.split(":", 1)[0] : "";
    if (now && now === was) return [];
    was = now;
    return [{ t, slot, ...(n === undefined ? {} : { n }) }];
  }) }) as PackLine);
}

/** An item's short form (src/readings.ts `Short`): what `full` turns back. `at`: the place of every slot of the part. */
function short(x: Json, slot: string, at: ReadonlyMap<string, number>, rules: Table): Json {
  const { slot: _s, ...o } = x, here = at.get(slot)!;
  if (o.t === "word") delete o.t;
  const name = (r: string) => {
    const [s, k] = r.split("#"), w = at.get(s);
    return s === slot ? +k : w === undefined ? r : `${w - here}#${k}`;
  };
  if (o.rules) o.rules = o.rules.map((r: unknown) => rules.add(r));
  if (o.marks) o.marks = o.marks.map((m: Json) => ({ ...m, rule: name(m.rule) }));
  if (o.bars) o.bars = o.bars.map(name);
  if (o.notes) o.notes = o.notes.map((n: Json) => ({ ...n, rule: name(n.rule) }));
  return o;
}
/** What a word depends on, its options in one order whatever the page's. */
function vary(p: Pack, slot: string): [string[], Record<string, PackItem>] | 0 {
  const v = p.var[slot];
  if (!v) return 0;
  const names = v[0].map((k) => p.keys[k][0]), order = names.map((_, i) => i).sort((a, b) => (names[a] < names[b] ? -1 : 1));
  const table = Object.entries(v[1]).map(([k, x]) => { const xs = k.split("."); return [order.map((i) => xs[i]).join("."), x] as const; });
  return [order.map((i) => names[i]), Object.fromEntries(table.sort((a, b) => (a[0] < b[0] ? -1 : 1)))];
}
/** A row with the items themselves in place of their numbers. */
const open = (row: Json, items: readonly Json[]) => mapRow(row, (xs) => Object.fromEntries(Object.entries(xs as Record<string, number>).map(([s, i]) => [s, items[i]])));

const write = (out: string, stem: string, x: unknown): IndexFile => put(out, stem, JSON.stringify(x));

export function makePart(job: PartJob): PartMade {
  const { part, ruwat, out } = job, [home] = Object.keys(job.pages);
  const each = (layout: string, rawi: string, f: (b: Built, p: Pack) => void) => {
    for (let p = job.pages[layout][0]; p <= job.pages[layout][1]; p++) { const b = built(job, layout, rawi, p); f(b, b.pack.pages[p]); }
  };
  // the words of the part, by the first layout's pages: a word only some of them have goes after the one before it
  const slots: string[] = [];
  for (const r of ruwat) {
    let i = -1;
    each(home, r, (_, p) => { for (const w of wordsOf(p)) { const k = slots.indexOf(w.slot!, Math.max(i, 0)); if (k < 0) slots.splice(++i, 0, w.slot!); else i = k; } });
  }
  const at = new Map(slots.map((s, i) => [s, i])), runs: [string, number][] = [];
  for (const s of slots) {
    const last = runs[runs.length - 1], next = last && slotsOf({ slots: [[last[0], last[1] + 1]] })[last[1]];
    if (next === s) last[1]++; else runs.push([s, 1]);
  }
  const rules = new Table<Json>(), keys = new Table<string>(), madds = new Table<[string, string]>(), words = new Table<any>();
  const text: TextFile = { schema: DATA_SCHEMA, slots: runs, rules: rules.list, keys: keys.list, madds: madds.list, words: words.list, ruwat: {} };
  const sr = new Table<Json>(), si = new Table<Json>(), sk = new Table<any>(), sw = new Table<any>(), rows = new Table<Json>(), names: Json = {};
  const stop: StopFile = { schema: DATA_SCHEMA, names: names as StopFile["names"], keys: sk.list, ways: sw.list, rules: sr.list, items: si.list, rows: rows.list, ruwat: {} };
  for (const r of ruwat) {
    const read = slots.map(() => [[], [], [], []] as [any[], any[], any[], any[]]), ends: number[] = [], hizb: number[] = [];
    for (const layout of Object.keys(job.pages)) each(layout, r, (b, p) => {
      const places = b.madd.pages[p.page].places, stops = b.stop.pages[p.page].stops;
      for (const l of p.view.lines) for (const x of l.items ?? []) {
        const i = at.get(x.slot!);
        if (i === undefined) continue;
        if (x.t === "ayah") { if (layout === home) ends.push(i, x.n as number); }
        else if (x.t === "hizb") { if (layout === home) hizb.push(i); }
        else {
          const [item, v, m, s] = read[i];
          item.push(x);
          v.push(vary(p, x.slot!));
          m.push(places[x.slot!] ?? 0);
          const row: Json | undefined = stops[x.slot!];
          s.push(row ? { ...open(row, b.stop.items), ...(row.k ? { k: row.k.map((n: number) => b.stop.keys[n]) } : {}),
            ...(row.w ? { w: row.w.map((n: number | null) => (n === null ? null : b.stop.ways![n])) } : {}),
            ...(row.l ? { l: [row.l[0], row.l[1].map(([a, n]: [string, number]) => [a, b.stop.ways![n]])] } : {}) } : 0);
        }
      }
      for (const k of ["labels", "rule_names", "starts", "by_names", "ends", "way_labels", "why"] as const)
        for (const [name, x] of Object.entries((b.stop as unknown as Json)[k] ?? {})) {
          const all = (names[k] ??= {}), deep = k === "rule_names" || k === "by_names";
          if (deep) Object.assign((all[name] ??= {}), x);
          else if (all[name] !== undefined && !same(all[name], x)) throw new Error(`${layout} ${r}: ${k} ${name} has two names`);
          else all[name] = x;
        }
    });
    const w: number[] = [], s: number[] = [];
    slots.forEach((slot, i) => {
      const [item, v, m, row] = read[i];
      if (!item.length) { w.push(-1); s.push(-1); return; }
      const cut = (x: Json) => short(x, slot, at, rules), vv = most(v), mm = most(m);
      w.push(words.add([cut(most(item)), vv && [vv[0].map((k: string) => keys.add(k)), Object.fromEntries(Object.entries(vv[1]).map(([k, x]) => [k, cut(x as Json)]))],
        mm && Object.fromEntries(Object.entries(mm as Json).map(([t, xs]) => [t, xs.map((x: any) => [x.i, madds.add([x.cat, x.wajh]), ...(x.cp ?? [])])]))].slice(0, mm ? 3 : vv ? 2 : 1)));
      const rr = most(row);
      s.push(rr ? rows.add({ ...mapRow(rr, (xs) => Object.entries(xs as Record<string, Json>).flatMap(([t, x]) =>
        [at.has(t) ? at.get(t)! - i : t, si.add(short(x, at.has(t) ? t : slot, at, sr))])),
        ...(rr.k ? { k: rr.k.map((x: unknown) => sk.add(x)) } : {}), ...(rr.w ? { w: rr.w.map((x: unknown) => (x === null ? null : sw.add(x))) } : {}),
        ...(rr.l ? { l: [rr.l[0], rr.l[1].map(([a, x]: [string, unknown]) => [a, sw.add(x)])] } : {}) }) : -1);
    });
    text.ruwat[r] = { w, ends, hizb };
    stop.ruwat[r] = s;
  }
  const n = String(part).padStart(2, "0");
  return { words: slots.length, text: write(out, `text/${n}`, text), stop: write(out, `stop/${n}`, stop) };
}

export function makePages(job: PagesJob): PagesMade {
  const { layout, index, ruwat, out } = job, [from, to] = job.pages;
  const parts = new Map<number, any>(), where = new Map<string, [number, number]>();
  const need = (i: number) => {
    if (!parts.has(i)) {
      const e = index.parts[i], file = JSON.parse(readFileSync(join(out, e.text.file), "utf8")), slots = slotsOf(file);
      parts.set(i, { file, slots, stop: JSON.parse(readFileSync(join(out, e.stop.file), "utf8")), ends: new Map(), hizb: new Map() });
      slots.forEach((s, w) => where.set(s, [i, w]));
    }
    return parts.get(i);
  };
  for (let i = job.parts[0]; i <= job.parts[1]; i++) need(i);
  const after = ([p, w]: [number, number]): [number, number] => (w + 1 < index.parts[p].words ? [p, w + 1] : [p + 1, 0]);
  const cmp = (a: [number, number], b: [number, number]) => a[0] - b[0] || a[1] - b[1];
  const keys = new Table<any>(), judged = new Table<any>(), pages: PageFile["pages"] = {}, tally: Record<string, number> = {};
  const todo: (() => void)[] = [], ayat: PagesMade["lines"] = Object.fromEntries(ruwat.map((r) => [r, []])), heads: Head[] = [];
  let again: PageFile | null = null;
  const file: PageFile = { schema: DATA_SCHEMA, layout, keys: keys.list, judged: judged.list, pages };
  for (let page = from; page <= to; page++) {
    const his = ruwat.map((r) => { const b = built(job, layout, r, page); return { r, b, p: b.pack.pages[page] }; });
    for (const { r, p } of his) {
      ayat[r].push([page, { lines: ayahLines(p) }]);
      if (r === "hafs") heads.push({ page, ref: p.view.ref as string, surahs: p.view.lines.filter((l) => l.type === "surah_header").map((l) => ({ n: l.surah as number, name: (l.name as string | undefined) ?? null })) });
    }
    // the lines: each ends with the last word any of them has on it
    const firsts = his.map((x) => where.get(wordsOf(x.p)[0].slot!)!).sort(cmp), at: [number, number][] = [], lines: Json[] = [];
    let next = firsts[0];
    his[0].p.view.lines.forEach((l, i) => {
      const { items, ...line } = l;
      if (!items) { lines.push(line); return; }
      const end = his.map((x) => where.get(x.p.view.lines[i].items!.filter((y) => y.t !== "ayah" && y.t !== "hizb").at(-1)!.slot!)!).sort(cmp).at(-1)!, n = at.length;
      for (; cmp(next, end) <= 0; next = after(next)) at.push(next);
      lines.push({ ...line, items: at.length - n });
    });
    const pg = (pages[page] = { at: at[0], words: at.length, lines, ruku: (his[0].p.view.ruku as Json).marks, ruwat: {} as Record<string, RawiPage> });
    const own = new Map([...new Set(at.map((x) => x[0]))].map((i) => [i, need(i)]));
    for (const { r, b, p } of his) {
      const j = judged.add({ tied: p.tied, as_base: p.as_base, constraints: p.constraints }), k = p.keys.map((x) => keys.add(x));
      pg.ruwat[r] = [k, j];
      const mine: PageOwn = {}, note = (what: string) => { tally[what] = (tally[what] ?? 0) + 1; };
      const side = b.madd.pages[page].places;
      const got = assemble(index, file, page, r, at, own), theirs = new Map(wordsOf(got.pack).map((x) => [x.slot, x]));
      for (const x of wordsOf(p)) {
        const s = x.slot!, a = !same(theirs.get(s), x), v = !same(got.pack.var[s], p.var[s]), m = !same(got.side.places[s], side[s]);
        if (a || v || m) { (mine.fix ??= {})[s] = [a ? x : null, v ? vary(p, s) : null, m ? side[s] ?? 0 : null]; note(`words${a ? " item" : ""}${v ? " vary" : ""}${m ? " madd" : ""}`); }
      }
      for (const w of ["before", "after"] as const) if (got.pack[w] !== p[w]) { mine[w] = p[w] ?? null; note(w); }
      // the stops, by their items and not by their numbers
      const sb = b.stop, sp = sb.pages[page], plain = (row: Json | undefined, of: StopBundle) => row && opened(row, of), made = assembleStops(undefined, p, at, own);
      const st: NonNullable<PageOwn["stops"]> = {};
      for (const s of new Set([...Object.keys(sp.stops), ...Object.keys(made.page.stops)])) {
        const x = plain(sp.stops[s], sb);
        if (!same(plain(made.page.stops[s], made.bundle), x)) { (st.rows ??= {})[s] = x ? numbered(x, own.get(at[0][0]).stop) : null; note("stops row"); }
      }
      const bb = sp.b && [sp.b[0], plain(sp.b[1], sb)], mb = made.page.b && [made.page.b[0], plain(made.page.b[1], made.bundle)];
      if (!same(bb, mb)) { st.b = bb ? [bb[0] as string, numbered(bb[1] as Json, own.get(at[0][0]).stop)] : null; note("stops b"); }
      if (sp.m) { st.m = sp.m.map(([x, y, xs]) => [x, y, Object.fromEntries(Object.entries(xs).map(([s, i]) => [s, sb.items[i]]))]); note("stops m"); }
      if (Object.keys(st).length) mine.stops = st;
      if (Object.keys(mine).length) pg.ruwat[r] = [k, j, mine];
      todo.push(() => {
        const wrong = pageProblems(index, again!, page, r, at, own, p, side, sb);
        if (wrong) throw new Error(`${layout} ${r} page ${page}: ${wrong}`);
      });
    }
  }
  // the proof: every page again from the file as written, as a reader gets it
  const entry = write(out, `pages/${layout}/${String(from).padStart(3, "0")}`, file);
  again = JSON.parse(readFileSync(join(out, entry.file), "utf8"));
  for (const f of todo) f();
  return { ...entry, pages: [from, to], own: tally, lines: ayat, heads };
}

/** A row with its items, options and ways themselves in place of their numbers. */
export function opened(row: Json, b: StopBundle): Json {
  return { ...open(row, b.items), ...(row.k ? { k: row.k.map((n: number) => b.keys[n]) } : {}), ...(row.w ? { w: row.w.map((n: number | null) => (n === null ? null : b.ways![n])) } : {}),
    ...(row.l ? { l: [row.l[0], row.l[1].map(([a, n]: [string, number]) => [a, b.ways![n]])] } : {}) };
}
/** An opened row with its options and ways as numbers into a part's tables (they are of the part's page: it has them). */
function numbered(row: Json, stop: StopFile): Json {
  const find = (xs: unknown[], x: unknown) => { const i = xs.findIndex((y) => same(x, y)); if (i < 0) throw new Error(`a stop's option or way is not in its part: ${JSON.stringify(x)}`); return i; };
  return { ...row, ...(row.k ? { k: row.k.map((x: unknown) => find(stop.keys, x)) } : {}), ...(row.w ? { w: row.w.map((x: unknown) => (x === null ? null : find(stop.ways, x))) } : {}),
    ...(row.l ? { l: [row.l[0], row.l[1].map(([a, x]: [string, unknown]) => [a, find(stop.ways, x)])] } : {}) };
}

/** What is wrong with a page as the client puts it together, against the page as built; null where it is the same. */
export function pageProblems(index: DataIndex, file: PageFile, page: number, rawi: string, at: readonly [number, number][], parts: ReadonlyMap<number, any>,
  pack: Pack, places: Json, stop: StopBundle): string | null {
  const got = assemble(index, file, page, rawi, at, parts);
  for (const k of new Set([...Object.keys(pack), ...Object.keys(got.pack)]) as Set<keyof Pack>) if (!same(got.pack[k], pack[k])) return `its ${k} is not as built`;
  if (!same(got.side.places, places)) return "its madd places are not as built";
  const made = assembleStops(file.pages[page].ruwat[rawi][2], got.pack, at, parts), was = stop.pages[page];
  const plain = (p: StopPage, b: StopBundle) => ({
    stops: Object.fromEntries(Object.entries(p.stops).map(([s, r]) => [s, opened(r, b)])), b: p.b && [p.b[0], opened(p.b[1], b)],
    m: p.m?.map(([x, y, xs]) => [x, y, Object.fromEntries(Object.entries(xs).map(([s, i]) => [s, b.items[i]]))]),
  });
  if (!same(plain(made.page, made.bundle), plain(was, stop))) return "its stops are not as built";
  for (const k of ["labels", "rule_names", "starts", "by_names", "ends", "way_labels", "why"] as const)
    for (const [n, x] of Object.entries(stop[k] ?? {})) {
      const y = (made.bundle[k] as Json | undefined)?.[n];
      if (k === "rule_names" || k === "by_names" ? !Object.entries(x as Json).every(([w, z]) => same(y?.[w], z)) : !same(x, y)) return `its stops have no ${k} ${n}`;
    }
  return null;
}

if (!isMainThread) parentPort!.on("message", (job: PartJob | PagesJob) => {
  kept.clear();   // (the next job is of other bundles)
  parentPort!.postMessage("part" in job ? makePart(job) : makePages(job));
});
