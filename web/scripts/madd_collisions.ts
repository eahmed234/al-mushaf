/**
 * The madd signs against other ink, over every page of a rāwī as the reader draws it (src/madd_reader.ts: the madd data of
 * build/madd_data, `maddView`, `layoutPage` with the ṭūl sign and the squares, the madd bars off), at the page's default reading. A sign is measured against every other glyph of its page, the line above included, by
 * outline (src/madd_check.ts `clearance`): "within" is under 40 font units, "touching" is 0. Three sets (`Signs`): every
 * ṭūl sign ("tul"), the sign on a līn letter in either length ("lin": it stands over the letter's sukūn), and the squares
 * under the lām and the rāʾ ("squares": on the reader's own page at the print's pitch, `layoutSpaced`, whose tight lines are
 * moved apart; "missing": a letter that should have one and has none, or a square too many). The ordinary maddahs of the text are the font's own and
 * are not measured.
 *
 *   node scripts/madd_collisions.ts [--rawi warsh] [--signs tul|lin|squares] [--script madinah|indopak] [--sample N] [--jobs J] [--worst K]
 *     --sample N   every Nth page only (N = 1: all 604)           --jobs J   worker threads (default: at most 7)
 *   → one line: pages, signs, within 40, touching, closest, and the K closest signs (page, slot, units) with --worst.
 *   About 0.12 s a page and thread: the 604 pages take about a minute and a quarter on one thread, 15 s on seven.
 *   Exit status 1 where a sign touches or is missing.
 *
 * test/madd_collisions.test.ts runs it over all pages, and over a few pages with the faults it must catch put in.
 */
import { availableParallelism } from "node:os";
import { parseArgs } from "node:util";
import { isMainThread, parentPort, Worker, workerData } from "node:worker_threads";
import { layoutPage, type DrawList } from "../src/layout.ts";
import { DEFAULT_TEXT_WIDTH, LINE_PITCH, madinaGeometry } from "../src/justify.ts";
import { layoutSpaced, readerGeometry } from "../src/setting.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { MaddData } from "../src/madd_data.ts";
import { clearance } from "../src/madd_check.ts";
import { indopakView } from "../src/indopak.ts";
import { SCRIPTS, type Script } from "../src/edition.ts";
import { loadIndopak, loadShaper } from "./node.ts";
import { readerPage, servedMadd } from "../test/madd_built.ts";

export interface Collisions {
  pages: number;
  signs: number;
  within: number;
  touching: number;
  /** Squares too few or too many, word by word, against the letters the view gives one ("squares" only, else 0). */
  missing: number;
  /** The closest sign to other ink, font units. */
  min: number;
  /** The closest signs (page, slot, units), nearest first. */
  worst: { page: number; slot: string | null; dist: number }[];
}
/** A change put in the page's draw list before it is measured: how a test makes the fault it must catch. */
export type Fault = (dl: DrawList, page: number) => DrawList;

/** Which signs are measured: the ṭūl sign wherever it stands, the sign of either length on a līn letter, or the squares. */
export type Signs = "tul" | "lin" | "squares";
/** What is measured: the signs, the reader's choice (option → reading; none: the default reading), and the script. */
export interface What { signs?: Signs; choice?: Record<string, string>; script?: Script }

/** The pages measured in this thread. */
export async function measure(rawi: string, pages: number[], fault?: Fault, { signs = "tul", choice = {}, script = "madinah" }: What = {}): Promise<Collisions> {
  const shaper = script === "indopak" ? await loadIndopak() : await loadShaper();
  const geometry = madinaGeometry(1040, shaper.upem);
  const data = new MaddData(servedMadd(rawi, pages).get), maddah = shaper.glyphOf(0x0653);
  const out: Collisions = { pages: pages.length, signs: 0, within: 0, touching: 0, missing: 0, min: Infinity, worst: [] };
  const spaced = readerGeometry(shaper.upem, DEFAULT_TEXT_WIDTH, LINE_PITCH);
  for (const page of pages) {
    const r = await readerPage(data, rawi, page, true, choice);
    if (r.madd.state !== "on") throw new Error(`${rawi} page ${page}: no madd signs (${r.madd.state})`);
    const view = script === "indopak" ? indopakView(r.madd.view, { lengths: true }) : r.madd.view;
    let dl = signs === "squares" ? layoutSpaced(shaper, view, { style: SLICE_STYLE, geometry: spaced, legend: false, ...r.madd.layout })
      : layoutPage(shaper, view, { style: SLICE_STYLE, geometry, legend: false, ...r.madd.layout });
    if (fault) dl = fault(dl, page);
    const lin = new Set(r.madd.placed.filter((p) => p.cat === "lin_hamz" && (p.form === "A" || p.form === "B")).map((p) => p.slot));
    if (signs === "squares") {
      const drawn = new Map<string, number>();
      for (const g of dl.glyphs) if (g.mark === "sound") drawn.set(g.slot!, (drawn.get(g.slot!) ?? 0) + 1);
      for (const l of r.madd.view.lines) if (l.type === "text") for (const i of l.items) if (i.t === "word") {
        out.missing += Math.abs((i.thick?.length ?? 0) + (i.thin?.length ?? 0) - (drawn.get(i.slot) ?? 0));
      }
    }
    const c = clearance(shaper, dl, signs === "squares" ? (g) => g.mark === "sound" : signs === "lin" ? (g) => g.g === maddah && g.slot !== null && lin.has(g.slot!) : (g) => g.maddB === true);
    out.signs += c.n; out.within += c.within; out.touching += c.touching; out.min = Math.min(out.min, c.min);
    for (const h of c.hits) out.worst.push({ page, slot: h.slot, dist: h.dist });
  }
  out.worst.sort((a, b) => a.dist - b.dist).splice(20);
  return out;
}

const merge = (xs: Collisions[]): Collisions => ({
  pages: xs.reduce((a, x) => a + x.pages, 0), signs: xs.reduce((a, x) => a + x.signs, 0), within: xs.reduce((a, x) => a + x.within, 0),
  touching: xs.reduce((a, x) => a + x.touching, 0), missing: xs.reduce((a, x) => a + x.missing, 0), min: Math.min(...xs.map((x) => x.min)),
  worst: xs.flatMap((x) => x.worst).sort((a, b) => a.dist - b.dist).slice(0, 20),
});

/** The pages measured over `jobs` worker threads (0: in this thread). */
export async function measureAll(rawi: string, pages: number[], jobs = Math.min(7, availableParallelism()), what: What = {}): Promise<Collisions> {
  if (jobs <= 0 || pages.length < 2) return measure(rawi, pages, undefined, what);
  const n = Math.min(jobs, pages.length);
  // (every page goes to the worker by its place in the list, so each holds the bundles of a stride of pages)
  const parts = Array.from({ length: n }, (_, k) => pages.filter((_, i) => i % n === k));
  const done = await Promise.all(parts.map((ps) => new Promise<Collisions>((resolve, reject) => {
    const w = new Worker(new URL(import.meta.url), { workerData: { rawi, pages: ps, what } });
    w.on("message", resolve);
    w.on("error", reject);
    w.on("exit", (code) => { if (code !== 0) reject(new Error(`madd collisions worker exited with ${code}`)); });
  })));
  return merge(done);
}

if (!isMainThread) {
  const { rawi, pages, what } = workerData as { rawi: string; pages: number[]; what: What };
  parentPort!.postMessage(await measure(rawi, pages, undefined, what));
} else if (import.meta.main) {
  const { values: a } = parseArgs({ options: { rawi: { type: "string", default: "warsh" }, signs: { type: "string", default: "tul" }, script: { type: "string", default: "madinah" }, sample: { type: "string", default: "1" }, jobs: { type: "string" }, worst: { type: "string", default: "0" } } });
  if (a.signs !== "tul" && a.signs !== "lin" && a.signs !== "squares") throw new Error(`--signs ${a.signs}: tul, lin or squares`);
  if (!SCRIPTS.includes(a.script as Script)) throw new Error(`--script ${a.script}: ${SCRIPTS.join(" or ")}`);
  const step = Math.max(1, Math.floor(+a.sample!));
  const pages = Array.from({ length: 604 }, (_, i) => i + 1).filter((p) => (p - 1) % step === 0);
  const t0 = Date.now();
  const c = await measureAll(a.rawi!, pages, a.jobs === undefined ? undefined : +a.jobs, { signs: a.signs, script: a.script as Script });
  console.log(`${a.rawi}: ${c.pages} pages, ${c.signs} ${{ lin: "līn signs", tul: "ṭūl signs", squares: "squares" }[a.signs]}, ${c.within} within 40 units, ${c.touching} touching,${a.signs === "squares" ? ` ${c.missing} missing,` : ""} closest ${c.min.toFixed(0)} (${((Date.now() - t0) / 1000).toFixed(1)} s)`);
  for (const w of c.worst.slice(0, +a.worst!)) console.log(`  page ${w.page} ${w.slot}: ${w.dist.toFixed(1)}`);
  process.exit(c.touching || c.missing ? 1 : 0);
}
