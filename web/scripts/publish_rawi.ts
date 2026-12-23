/**
 * One rāwī's bundles as published, read from the build: a job of scripts/assets.mjs, which gives each worker thread
 * (this file) one rāwī at a time.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { isMainThread, parentPort } from "node:worker_threads";
import { defaultView, PACK_SCHEMA } from "../src/pack.ts";
import type { PageView } from "../src/layout.ts";
import { publishBundle } from "./pack_contract.ts";
import { baseProblems, publishStops } from "./stop_contract.ts";
import { maddBaseProblems } from "./madd_contract.ts";

/** The bundles of one rāwī (`rawi/pAAA-BBB`) under each folder of the build. */
export interface PublishJob { rawi: string; packs: string[]; stops: string[]; madds: string[]; dirs: { packs: string; stops: string; madds: string } }
export interface PublishedRawi {
  rawi: string;
  /** name → the published text */
  packs: Record<string, string>;
  stops: Record<string, string>;
  madds: Record<string, string>;
  /** name → its first and last page */
  ranges: [number, number][];
  /** The default view's text lines, cut to what the āyah index reads, and the āyah counts the views name. */
  lines: [page: number, view: { lines: unknown[] }][];
  counts: string[];
  /** What is wrong with a bundle, a line each: bundles of another schema, stops or madd data of another build. */
  problems: string[];
}

/** A view's text lines as the āyah index reads them (src/nav.ts `ayahStarts`). */
export const slimLines = (v: PageView) => v.lines.filter((l) => l.type === "text")
  .map((l) => ({ type: "text" as const, items: l.items.map((it) => ({ t: it.t, slot: it.slot, n: "n" in it ? it.n : undefined })) }));

export function publishRawi({ rawi, packs, stops, madds, dirs }: PublishJob): PublishedRawi {
  const out: PublishedRawi = { rawi, packs: {}, stops: {}, madds: {}, ranges: [], lines: [], counts: [], problems: [] };
  const read = (dir: string, name: string) => readFileSync(join(dir, `${name}.json`), "utf8");
  const counts = new Set<string>(), other = new Set([...stops, ...madds].filter((n) => !packs.includes(n)));
  for (const name of packs) {
    const built = JSON.parse(read(dirs.packs, name));
    const text = (out.packs[name] = publishBundle(built, `pack ${name}`));
    if (built.schema !== PACK_SCHEMA) out.problems.push(`pack ${name} is schema ${built.schema}; the resolver (src/pack.ts PACK_SCHEMA) reads ${PACK_SCHEMA}`);
    const pages = Object.keys(built.pages).map(Number);
    out.ranges.push([Math.min(...pages), Math.max(...pages)]);
    for (const p of pages) {
      const v = defaultView(built.pages[p]);
      out.lines.push([p, { lines: slimLines(v) }]);
      counts.add(v.ayah_count!);
    }
    const published = JSON.parse(text);   // (what the stops and the madd data must have been made against)
    if (stops.includes(name)) {
      const s = JSON.parse(read(dirs.stops, name));
      out.problems.push(...baseProblems(s, published, `stop ${name}`));
      out.stops[name] = publishStops(s, `stop ${name}`);
    }
    if (madds.includes(name)) {
      out.madds[name] = read(dirs.madds, name).trim();
      out.problems.push(...maddBaseProblems(JSON.parse(out.madds[name]), published, `madd ${name}`));
    } else if (madds.length) out.problems.push(`madd ${name}: no madd data for this pack bundle`);
  }
  for (const name of other) out.problems.push(`${stops.includes(name) ? "stop" : "madd"} ${name}: no pack bundle for it`);
  out.counts = [...counts];
  return out;
}

if (!isMainThread) parentPort!.on("message", (job: PublishJob) => parentPort!.postMessage(publishRawi(job)));
