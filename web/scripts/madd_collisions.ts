/**
 * The ṭūl sign against other ink, over every page of a rāwī as the reader draws it (src/madd_reader.ts: the madd data of
 * build/madd_data, `maddView`, `layoutPage` with the boat and the madd bars off), at the page's default reading. No file
 * of the old build/madd/ is read. A sign is measured against every other glyph of its page, the line above included, by
 * outline (src/madd_check.ts `clearance`): "within" is under 40 font units, "touching" is 0.
 *
 *   node scripts/madd_collisions.ts [--rawi warsh] [--sample N] [--jobs J] [--worst K]
 *     --sample N   every Nth page only (N = 1: all 604)           --jobs J   worker threads (default: at most 7)
 *   → one line: pages, signs, within 40, touching, closest, and the K closest signs (page, slot, units) with --worst.
 *   About 0.12 s a page and thread: the 604 pages take about a minute and a quarter on one thread, 15 s on seven.
 *   Exit status 1 where a sign touches.
 *
 * test/madd_collisions.test.ts runs it over all pages, and over a few pages with the faults it must catch put in.
 */
import { availableParallelism } from "node:os";
import { parseArgs } from "node:util";
import { isMainThread, parentPort, Worker, workerData } from "node:worker_threads";
import { layoutPage, type DrawList } from "../src/layout.ts";
import { madinaGeometry } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { MaddData } from "../src/madd_data.ts";
import { clearance } from "../src/madd_check.ts";
import { loadShaper } from "./node.ts";
import { readerPage, servedMadd } from "../test/madd_built.ts";

export interface Collisions {
  pages: number;
  signs: number;
  within: number;
  touching: number;
  /** The closest sign to other ink, font units. */
  min: number;
  /** The closest signs (page, slot, units), nearest first. */
  worst: { page: number; slot: string | null; dist: number }[];
}
/** A change put in the page's draw list before it is measured: how a test makes the fault it must catch. */
export type Fault = (dl: DrawList, page: number) => DrawList;

/** The pages measured in this thread. */
export async function measure(rawi: string, pages: number[], fault?: Fault): Promise<Collisions> {
  const shaper = await loadShaper();
  const geometry = madinaGeometry(1040, shaper.upem);
  const data = new MaddData(servedMadd(rawi, pages).get);
  const out: Collisions = { pages: pages.length, signs: 0, within: 0, touching: 0, min: Infinity, worst: [] };
  for (const page of pages) {
    const r = await readerPage(data, rawi, page);
    if (r.madd.state !== "on") throw new Error(`${rawi} page ${page}: no madd signs (${r.madd.state})`);
    let dl = layoutPage(shaper, r.madd.view, { style: SLICE_STYLE, geometry, legend: false, ...r.madd.layout });
    if (fault) dl = fault(dl, page);
    const c = clearance(shaper, dl, (g) => g.maddB === true);
    out.signs += c.n; out.within += c.within; out.touching += c.touching; out.min = Math.min(out.min, c.min);
    for (const h of c.hits) out.worst.push({ page, slot: h.slot, dist: h.dist });
  }
  out.worst.sort((a, b) => a.dist - b.dist).splice(20);
  return out;
}

const merge = (xs: Collisions[]): Collisions => ({
  pages: xs.reduce((a, x) => a + x.pages, 0), signs: xs.reduce((a, x) => a + x.signs, 0), within: xs.reduce((a, x) => a + x.within, 0),
  touching: xs.reduce((a, x) => a + x.touching, 0), min: Math.min(...xs.map((x) => x.min)),
  worst: xs.flatMap((x) => x.worst).sort((a, b) => a.dist - b.dist).slice(0, 20),
});

/** The pages measured over `jobs` worker threads (0: in this thread). */
export async function measureAll(rawi: string, pages: number[], jobs = Math.min(7, availableParallelism())): Promise<Collisions> {
  if (jobs <= 0 || pages.length < 2) return measure(rawi, pages);
  const n = Math.min(jobs, pages.length);
  // (every page goes to the worker by its place in the list, so each holds the bundles of a stride of pages)
  const parts = Array.from({ length: n }, (_, k) => pages.filter((_, i) => i % n === k));
  const done = await Promise.all(parts.map((ps) => new Promise<Collisions>((resolve, reject) => {
    const w = new Worker(new URL(import.meta.url), { workerData: { rawi, pages: ps } });
    w.on("message", resolve);
    w.on("error", reject);
    w.on("exit", (code) => { if (code !== 0) reject(new Error(`madd collisions worker exited with ${code}`)); });
  })));
  return merge(done);
}

if (!isMainThread) {
  const { rawi, pages } = workerData as { rawi: string; pages: number[] };
  parentPort!.postMessage(await measure(rawi, pages));
} else if (import.meta.main) {
  const { values: a } = parseArgs({ options: { rawi: { type: "string", default: "warsh" }, sample: { type: "string", default: "1" }, jobs: { type: "string" }, worst: { type: "string", default: "0" } } });
  const step = Math.max(1, Math.floor(+a.sample!));
  const pages = Array.from({ length: 604 }, (_, i) => i + 1).filter((p) => (p - 1) % step === 0);
  const t0 = Date.now();
  const c = await measureAll(a.rawi!, pages, a.jobs === undefined ? undefined : +a.jobs);
  console.log(`${a.rawi}: ${c.pages} pages, ${c.signs} ṭūl signs, ${c.within} within 40 units, ${c.touching} touching, closest ${c.min.toFixed(0)} (${((Date.now() - t0) / 1000).toFixed(1)} s)`);
  for (const w of c.worst.slice(0, +a.worst!)) console.log(`  page ${w.page} ${w.slot}: ${w.dist.toFixed(1)}`);
  process.exit(c.touching ? 1 : 0);
}
