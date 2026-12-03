/**
 * Line widths for the justification work (measure only): every text line's natural width (plain shaping, one space
 * between runs, as layout.ts `naturalWidth`) over the exported page views, written to build/lines_report.md.
 *
 *   npm run measure -- [--ruwat hafs,warsh,susi] [--out ../build/lines_report.md]
 *
 * - Ḥafṣ: each full-width text line relative to its page's widest full-width line; the absolute widths and how many
 *   exceed the median by more than 5%. Lines with a `width` (pages 1-2, short last lines) are counted apart.
 * - Each other rāwī on Ḥafṣ's breaks: per line, rāwī width / Ḥafṣ width, and the 20 widest ratios with their slots.
 */
import { writeFileSync } from "node:fs";
import { resolve, join } from "node:path";
import { parseArgs } from "node:util";
import { lineRuns, naturalWidth, type PageView, type ViewLine } from "../src/layout.ts";
import { loadShaper, loadView, REPO, viewFiles } from "./node.ts";

const { values: a } = parseArgs({
  options: { ruwat: { type: "string", default: "hafs,warsh,susi" }, out: { type: "string" } },
});
const ruwat = a.ruwat!.split(",");
const shaper = await loadShaper();
const space = shaper.shapeWord(" ").advance;
const have = new Map<string, Set<number>>();
for (const { rawi, page } of viewFiles()) (have.get(rawi) ?? have.set(rawi, new Set()).get(rawi)!).add(page);
const pages = [...(have.get("hafs") ?? [])].filter((p) => ruwat.every((r) => have.get(r)?.has(p))).sort((x, y) => x - y);

type Text = Extract<ViewLine, { type: "text" }>;
interface Row { page: number; n: number; first: string; last: string; width?: number; w: Record<string, number> }
const rows: Row[] = [];
const t0 = performance.now();
for (const p of pages) {
  const vs: Record<string, PageView> = Object.fromEntries(ruwat.map((r) => [r, loadView(r, p)]));
  vs.hafs.lines.forEach((l, k) => {
    if (l.type !== "text") return;
    const ws = (l as Text).items.filter((i) => i.t !== "ayah");
    const row: Row = { page: p, n: l.n, first: ws[0].slot, last: ws[ws.length - 1].slot, w: {} };
    if (l.width !== undefined) row.width = l.width;
    for (const r of ruwat) {
      const lr = vs[r].lines[k];
      if (lr.type !== "text" || lr.n !== l.n) throw new Error(`${r} p${p} line ${l.n}: not Ḥafṣ's line`);
      row.w[r] = naturalWidth(lineRuns(shaper, lr), space);
    }
    rows.push(row);
  });
}
const secs = (performance.now() - t0) / 1000;

const q = (xs: number[], f: number) => { const s = [...xs].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(f * (s.length - 1) + 0.5))]; };
const dist = (xs: number[]) => ({ n: xs.length, min: q(xs, 0), p5: q(xs, 0.05), median: q(xs, 0.5), p95: q(xs, 0.95), max: q(xs, 1) });
const f3 = (x: number) => x.toFixed(3);
const fu = (x: number) => Math.round(x).toLocaleString("en");
const out: string[] = [];
out.push("# Line widths on the Madinah 15-line breaks (measure only)", "");
out.push(`Made by \`npm run measure\` (web/scripts/measure.ts) from build/page/madinah15/: ${pages.length} pages with ${ruwat.join(", ")}; ` +
  `natural width = the line's runs (words, āyah ends) shaped plainly in hb-madina.otf (no features) + one space (${space} units) between runs, ` +
  `as web/src/layout.ts naturalWidth. Units: font units (upem ${shaper.upem}). ${rows.length} text lines, ${secs.toFixed(1)} s.`, "");

const full = rows.filter((r) => r.width === undefined);
const short = rows.filter((r) => r.width !== undefined);
const widest = new Map<number, number>();
for (const r of full) widest.set(r.page, Math.max(widest.get(r.page) ?? 0, r.w.hafs));
const rel = full.map((r) => r.w.hafs / widest.get(r.page)!);
const abs = full.map((r) => r.w.hafs);
const dr = dist(rel), da = dist(abs);
const over = full.filter((r) => r.w.hafs > da.median * 1.05);
out.push("## Ḥafṣ", "");
out.push(`Full-width lines: ${full.length}. Lines with a \`width\` (centred, set narrower by the source): ${short.length}, not counted below.`, "");
out.push("| | n | min | 5th pct | median | 95th pct | max |", "|---|---|---|---|---|---|---|");
out.push(`| line / page's widest line | ${dr.n} | ${f3(dr.min)} | ${f3(dr.p5)} | ${f3(dr.median)} | ${f3(dr.p95)} | ${f3(dr.max)} |`);
out.push(`| natural width (units) | ${da.n} | ${fu(da.min)} | ${fu(da.p5)} | ${fu(da.median)} | ${fu(da.p95)} | ${fu(da.max)} |`, "");
out.push(`Lines wider than the median line by more than 5% (> ${fu(da.median * 1.05)} units; these need shrinking if the line is set at the median width): **${over.length}** (${(100 * over.length / full.length).toFixed(1)}%).`);
const under = full.filter((r) => r.w.hafs < da.median * 0.95).length;
out.push(`Lines narrower than the median by more than 5% (these need stretching): ${under} (${(100 * under / full.length).toFixed(1)}%).`, "");
const pageMax = [...widest.values()];
const dp = dist(pageMax);
out.push(`Per page, the widest line: min ${fu(dp.min)}, median ${fu(dp.median)}, max ${fu(dp.max)} units (so one font size per page fitting its widest line would vary by ${(100 * (dp.max / dp.min - 1)).toFixed(1)}% across the muṣḥaf).`, "");
const shortRel = short.map((r) => `p${r.page}:${r.n} ${f3(r.w.hafs / da.median)}×median (width ${r.width})`);
out.push(`Short lines (natural width / median full line, and the source's width): ${shortRel.join("; ")}.`, "");

for (const r of ruwat.filter((x) => x !== "hafs")) {
  const ratio = rows.map((x) => ({ x, v: x.w[r] / x.w.hafs }));
  const d = dist(ratio.map((y) => y.v));
  out.push(`## ${r} on Ḥafṣ's breaks`, "");
  out.push("Per text line, rāwī natural width / Ḥafṣ natural width (all lines, short ones included):", "");
  out.push("| n | min | 5th pct | median | 95th pct | max |", "|---|---|---|---|---|---|");
  out.push(`| ${d.n} | ${f3(d.min)} | ${f3(d.p5)} | ${f3(d.median)} | ${f3(d.p95)} | ${f3(d.max)} |`, "");
  const wider = ratio.filter((y) => y.v > 1.05).length, narrower = ratio.filter((y) => y.v < 0.95).length;
  out.push(`Lines more than 5% wider than Ḥafṣ's: ${wider}; more than 5% narrower: ${narrower}. ` +
    `Lines wider than Ḥafṣ's median full line by more than 5% (> ${fu(da.median * 1.05)} units): ${rows.filter((x) => x.width === undefined && x.w[r] > da.median * 1.05).length}.`, "");
  out.push("The 20 widest ratios:", "", "| page:line | slots | Ḥafṣ | rāwī | ratio |", "|---|---|---|---|---|");
  for (const { x, v } of ratio.sort((p1, p2) => p2.v - p1.v).slice(0, 20)) {
    out.push(`| ${x.page}:${x.n} | ${x.first} – ${x.last} | ${fu(x.w.hafs)} | ${fu(x.w[r])} | ${f3(v)} |`);
  }
  out.push("");
}
const file = resolve(a.out ?? join(REPO, "build/lines_report.md"));
writeFileSync(file, out.join("\n") + "\n");
console.log(`${file}: ${pages.length} pages, ${rows.length} lines, ${secs.toFixed(1)} s`);
