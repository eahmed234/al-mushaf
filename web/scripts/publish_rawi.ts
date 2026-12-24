/**
 * One rāwī's files as published: a job of scripts/assets.mjs, which gives each worker thread (this file) one rāwī of one page
 * layout at a time. First `publish`: the bundles read from the build, held against each other, named by their content and
 * written; the thread that asked writes the indexes from what comes back. Then `check`: the files read again and held against
 * those indexes.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { isMainThread, parentPort } from "node:worker_threads";
import { defaultView, PACK_SCHEMA, type PackIndex } from "../src/pack.ts";
import type { PageView } from "../src/layout.ts";
import { MADD_SCHEMA } from "../src/madd_data.ts";
import { STOP_SCHEMA } from "../src/stops.ts";
import { packTree, packTreeProblems, publishBundle } from "./pack_contract.ts";
import { baseProblems, publishStops, stopTree, stopTreeProblems } from "./stop_contract.ts";
import { maddBaseProblems, maddTree, maddTreeProblems } from "./madd_contract.ts";

/** The three trees of a layout. */
export const TREES = {
  pack: { schema: PACK_SCHEMA, problems: packTreeProblems },
  stop: { schema: STOP_SCHEMA, problems: stopTreeProblems },
  madd: { schema: MADD_SCHEMA, problems: maddTreeProblems },
};
export type Tree = keyof typeof TREES;
/** A tree's folder under its layout's (`out`). */
export const treeDir = (out: string, tree: Tree): string => join(out, `${tree}/v${TREES[tree].schema}`);

/** The bundles of one rāwī (`rawi/pAAA-BBB`) under each folder of the build, and the folder their layout is published in. */
export interface PublishJob { layout: string; out: string; rawi: string; packs: string[]; stops: string[]; madds: string[]; dirs: { packs: string; stops: string; madds: string } }
/** The trees of the layout published in `out`: the rāwī's files are what the indexes say. */
export interface CheckJob { check: Tree[]; out: string; rawi: string }
export interface PublishedRawi {
  rawi: string;
  /** Each tree's index entries for the files written. */
  entries: Record<Tree, PackIndex["bundles"]>;
  /** name → its first and last page */
  ranges: [number, number][];
  /** The default view's text lines, cut to what the āyah index reads, and the āyah counts the views name. */
  lines: [page: number, view: { lines: unknown[] }][];
  counts: string[];
  /** What is wrong with a bundle, a line each: bundles of another schema, stops or madd data of another build. Nothing is
   *  written where there is any. */
  problems: string[];
}

/** A view's text lines as the āyah index reads them (src/nav.ts `ayahStarts`). */
export const slimLines = (v: PageView) => v.lines.filter((l) => l.type === "text")
  .map((l) => ({ type: "text" as const, items: l.items.map((it) => ({ t: it.t, slot: it.slot, n: "n" in it ? it.n : undefined })) }));

export function publishRawi({ layout, out: to, rawi, packs, stops, madds, dirs }: PublishJob): PublishedRawi {
  const out: PublishedRawi = { rawi, entries: { pack: {}, stop: {}, madd: {} }, ranges: [], lines: [], counts: [], problems: [] };
  const texts: Record<Tree, Record<string, string>> = { pack: {}, stop: {}, madd: {} };
  const objects = new Map<string, any>();   // each text's object
  const keep = (text: string, x: any): string => { objects.set(text, x); return text; };
  const read = (dir: string, name: string) => readFileSync(join(dir, `${name}.json`), "utf8");
  const counts = new Set<string>(), other = new Set([...stops, ...madds].filter((n) => !packs.includes(n)));
  for (const name of packs) {
    const built = JSON.parse(read(dirs.packs, name));
    const text = (texts.pack[name] = publishBundle(built, `pack ${name}`)), published = JSON.parse(text);   // (as a reader reads it)
    keep(text, published);
    if (built.schema !== PACK_SCHEMA) out.problems.push(`pack ${name} is schema ${built.schema}; the resolver (src/pack.ts PACK_SCHEMA) reads ${PACK_SCHEMA}`);
    const pages = Object.keys(built.pages).map(Number);
    out.ranges.push([Math.min(...pages), Math.max(...pages)]);
    for (const p of pages) {
      const v = defaultView(built.pages[p]);
      out.lines.push([p, { lines: slimLines(v) }]);
      counts.add(v.ayah_count!);
    }
    if (stops.includes(name)) {
      const s = JSON.parse(read(dirs.stops, name));
      out.problems.push(...baseProblems(s, published, `stop ${name}`));
      texts.stop[name] = keep(publishStops(s, `stop ${name}`), s);
    }
    if (madds.includes(name)) {
      const text = read(dirs.madds, name).trim(), m = JSON.parse(text);
      texts.madd[name] = keep(text, m);
      out.problems.push(...maddBaseProblems(m, published, `madd ${name}`));
    } else if (madds.length) out.problems.push(`madd ${name}: no madd data for this pack bundle`);
  }
  for (const name of other) out.problems.push(`${stops.includes(name) ? "stop" : "madd"} ${name}: no pack bundle for it`);
  out.counts = [...counts];
  if (out.problems.length) return out;
  const parse = (text: string) => objects.get(text);
  const trees = { pack: packTree(PACK_SCHEMA, layout, texts.pack, {}, parse), stop: stopTree(layout, PACK_SCHEMA, texts.stop, parse), madd: maddTree(layout, PACK_SCHEMA, texts.madd, parse) };
  for (const [tree, { index, files }] of Object.entries(trees) as [Tree, typeof trees[Tree]][]) {
    out.entries[tree] = index.bundles;
    for (const [file, text] of files) {
      const f = join(treeDir(to, tree), file);
      mkdirSync(dirname(f), { recursive: true });
      writeFileSync(f, text);
    }
  }
  return out;
}

/** What is wrong with the rāwī's published files, a line each with its tree. */
export const checkRawi = ({ check, out, rawi }: CheckJob): string[] =>
  check.flatMap((tree) => TREES[tree].problems(treeDir(out, tree), rawi).map((p) => `${tree}: ${p}`));

if (!isMainThread) parentPort!.on("message", (job: PublishJob | CheckJob) => parentPort!.postMessage("check" in job ? checkRawi(job) : publishRawi(job)));
