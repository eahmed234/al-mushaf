/**
 * The justification over every exported page view: build/justify_report.md and build/justify_report.json.
 *
 *   npm run justify-report -- [--out ../build/justify_report.md] [--dk | --space-floor 40 --silah-pad 60
 *                              --shrink-features shr1 | --fit '{"spaceFloor":75}'] [--text-width 16500] [--no-timing]
 *
 * Without fit options the default fit (justify.ts DEFAULT_JUSTIFY) runs; --dk runs DigitalKhatt's exactly; any of
 * --space-floor, --silah-pad, --shrink-features gives those alone (others off); --fit gives the default with the JSON's
 * options over it (a trial of one option at a time). --text-width sets the full line in
 * font units (default DEFAULT_TEXT_WIDTH, 16,500; with --dk DigitalKhatt's own MADINA_TEXT_WIDTH).
 *
 * Exits 1 if a text line misses its target by more than 0.5 font units, a glyph is .notdef, or ink leaves the text
 * box by more than its edge word's own overhang (see `ink` below).
 */
import { readFileSync, writeFileSync } from "node:fs";
import { resolve, join } from "node:path";
import { parseArgs } from "node:util";
import { drawnText, layoutPage, lineRuns, type DrawLine, type PageView, type Run, type ViewLine } from "../src/layout.ts";
import { DEFAULT_JUSTIFY, DK_JUSTIFY, fitJustified, fitWidth, madinaGeometry, MADINA_TEXT_WIDTH, passesFor, type JustifyOptions } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView, REPO, viewFiles } from "./node.ts";

const { values: a } = parseArgs({
  options: {
    out: { type: "string" }, dk: { type: "boolean", default: false }, "space-floor": { type: "string" }, "silah-pad": { type: "string" },
    "shrink-features": { type: "string" }, "text-width": { type: "string" }, "no-timing": { type: "boolean", default: false },
    fit: { type: "string" },
  },
});
const OUT = resolve(a.out ?? join(REPO, "build/justify_report.md"));
const shaper = await loadShaper();
const TW = a["text-width"] ? +a["text-width"] : fitWidth(a.dk!);
const custom = a["space-floor"] !== undefined || a["silah-pad"] !== undefined || a["shrink-features"] !== undefined;
const FIT: JustifyOptions = a.dk ? DK_JUSTIFY : a.fit ? { ...DEFAULT_JUSTIFY, ...JSON.parse(a.fit) } : custom ? {
  ...(a["space-floor"] !== undefined ? { spaceFloor: +a["space-floor"] } : {}),
  ...(a["silah-pad"] !== undefined ? { silahPad: +a["silah-pad"] } : {}),
  ...(a["shrink-features"] ? { shrinkFeatures: a["shrink-features"].split(",") } : {}),
} : DEFAULT_JUSTIFY;
const fitLine = fitJustified(FIT);
/** The fit's stretch passes (stoppedAt indexes these). */
const PASSES = passesFor(FIT);
const geom = madinaGeometry(1040, shaper.upem, TW);
const space = shaper.shapeWord(" ").advance;
const files = viewFiles().sort((x, y) => (x.rawi < y.rawi ? -1 : x.rawi > y.rawi ? 1 : x.page - y.page));
type Text = Extract<ViewLine, { type: "text" }>;

interface LineRow {
  rawi: string; page: number; n: number; width?: number; first: string; last: string;
  natural: number; target: number; set: number; mode: string; xScale: number; simple: number; aya: number; tightened: number; shrinkWords: number;
  overCap: boolean; noSpace: boolean; stoppedAt: number; features: Record<string, number>;
  /** skipOverflow only: steps skipped as they would overflow; steps kept by kind */
  skipped?: number; steps?: { kashida: number; alternate: number };
  /** effective gaps / natural space */
  gaps: number[];
  /** ink beyond the box, font units, right and left; allowed: the edge words' natural overhang */
  inkR: number; inkL: number; allowR: number; allowL: number;
}
const rows: LineRow[] = [];
const problems: string[] = [];
const census = new Map<string, { n: number; ex: string }>();

/** A run's ink beyond its own advance box at natural shaping, font units: [right, left]. */
function overhang(r: Run): [number, number] {
  let R = 0, L = 0;
  for (const p of r.pieces) {
    const b = shaper.inkBounds(p.g);
    if (b[0] === b[2]) continue;
    R = Math.max(R, p.x + b[2] * p.scale - r.advance);
    L = Math.max(L, -(p.x + b[0] * p.scale));
  }
  return [R, L];
}

const t0 = performance.now();
let pagesDone = 0;
const perPageMs: number[] = [];
for (const { rawi, page } of files) {
  const v: PageView = loadView(rawi, page);
  for (const l of v.lines) if (l.type === "text") for (const it of l.items) if (it.t === "word" && it.text) {
    for (const c of drawnText(it) ?? "") {
      const e = census.get(c) ?? { n: 0, ex: `${rawi} ${it.slot}` };
      e.n++;
      census.set(c, e);
    }
  }
  const tp = performance.now();
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, fitLine });
  perPageMs.push(performance.now() - tp);
  pagesDone++;
  for (const w of dl.warnings) problems.push(`${rawi} p${page}: ${w}`);
  const s = dl.scale;
  v.lines.forEach((l, k) => {
    if (l.type !== "text") return;
    const d: DrawLine = dl.lines[k];
    const j = d.just!;
    const words = (l as Text).items.filter((i) => i.t === "word");
    // the line's box, px
    const boxR = geom.width - geom.marginRight - (TW - d.target) / 2 * s;
    const boxL = boxR - d.target * s;
    let inkR = -Infinity, inkL = -Infinity;
    for (let g = d.glyphs[0]; g < d.glyphs[1]; g++) {
      const G = dl.glyphs[g];
      if (G.g === 0) problems.push(`${rawi} p${page}:${l.n} .notdef in ${G.slot}`);
      const b = shaper.inkBounds(G.g);
      if (b[0] === b[2]) continue;
      const sx = G.scale * (G.sx ?? 1);
      inkR = Math.max(inkR, (G.x + b[2] * sx - boxR) / s);
      inkL = Math.max(inkL, (boxL - (G.x + b[0] * sx)) / s);
    }
    const runs = lineRuns(shaper, l);
    const allowR = overhang(runs[0])[0], allowL = overhang(runs[runs.length - 1])[1];
    const row: LineRow = {
      rawi, page, n: l.n, first: words[0]?.t === "word" ? words[0].slot : "", last: words.at(-1)?.t === "word" ? (words.at(-1) as { slot: string }).slot : "",
      natural: d.naturalWidth, target: d.target, set: d.width, mode: j.mode, xScale: d.xScale, simple: j.simpleSpacing, aya: j.ayaSpacing, tightened: j.tightened, shrinkWords: j.shrinkWords,
      overCap: j.overCap, noSpace: j.noSpace, stoppedAt: j.stoppedAt, features: j.features, skipped: j.skipped, steps: j.steps,
      gaps: d.gaps.map((g) => (g * d.xScale) / space), inkR, inkL, allowR, allowL,
    };
    if (l.width !== undefined) row.width = l.width;
    rows.push(row);
    if (Math.abs(d.width - d.target) > 0.5) problems.push(`${rawi} p${page}:${l.n} set ${d.width.toFixed(2)} target ${d.target.toFixed(2)}`);
    if (inkR > allowR + 0.5 || inkL > allowL + 0.5) {
      problems.push(`${rawi} p${page}:${l.n} ink beyond the box: right ${inkR.toFixed(1)} (word's own ${allowR.toFixed(1)}), left ${inkL.toFixed(1)} (word's own ${allowL.toFixed(1)})`);
    }
  });
}
const totalMs = performance.now() - t0;

// --- timings: cold (fresh shaper, empty caches) and warm, per page --------------------------------
const timing: { rawi: string; page: number; coldMs: number; warmMs: number; naturalWarmMs: number }[] = [];
const { fitNatural } = await import("../src/layout.ts");
for (const [rawi, page] of a["no-timing"] ? [] : [["hafs", 3], ["hafs", 19], ["hafs", 50], ["hafs", 293], ["warsh", 19], ["warsh", 497], ["susi", 604]] as const) {
  const fresh = await loadShaper();
  const v = loadView(rawi, page);
  const c0 = performance.now();
  layoutPage(fresh, v, { style: SLICE_STYLE, geometry: geom, fitLine });
  const cold = performance.now() - c0;
  const ws: number[] = [], ns: number[] = [];
  for (let i = 0; i < 15; i++) {
    const w0 = performance.now();
    layoutPage(fresh, v, { style: SLICE_STYLE, geometry: geom, fitLine });
    ws.push(performance.now() - w0);
    const n0 = performance.now();
    layoutPage(fresh, v, { style: SLICE_STYLE, geometry: geom, fitLine: fitNatural });
    ns.push(performance.now() - n0);
  }
  timing.push({ rawi, page, coldMs: cold, warmMs: med(ws), naturalWarmMs: med(ns) });
}

// --- aggregate ---------------------------------------------------------------------------------
function med(xs: number[]) { return q(xs, 0.5); }
function q(xs: number[], f: number) {
  if (!xs.length) return NaN;
  const s = [...xs].sort((x, y) => x - y);
  return s[Math.min(s.length - 1, Math.floor(f * (s.length - 1) + 0.5))];
}
const f2 = (x: number) => (Number.isFinite(x) ? x.toFixed(2) : "–");
const f3 = (x: number) => (Number.isFinite(x) ? x.toFixed(3) : "–");
const pct = (n: number, d: number) => (d ? `${((100 * n) / d).toFixed(1)}%` : "–");
const ruwat = [...new Set(rows.map((r) => r.rawi))].sort((x, y) => (x === "hafs" ? -1 : y === "hafs" ? 1 : x.localeCompare(y)));
const H49 = "hafs (pp. 1–49)";
const tableRows = [...rows, ...rows.filter((x) => x.rawi === "hafs" && x.page <= 49).map((x) => ({ ...x, rawi: H49 }))];
const tableRuwat = ["hafs", H49, ...ruwat.filter((r) => r !== "hafs")];
const pagesOf = (r: string) => new Set(tableRows.filter((x) => x.rawi === r).map((x) => x.page)).size;
const status = (r: LineRow) => (r.xScale < 1 ? "scaled" : r.overCap ? "over cap" : "fits");

const md: string[] = [];
md.push("# Justification report (web/src/justify.ts)", "");
md.push(`Generated by \`npm run justify-report\` (web/scripts/justify_report.ts). ${files.length} page views, ${rows.length} text lines, ${(totalMs / 1000).toFixed(1)} s.`, "");
md.push(`Geometry: one font size for the whole muṣḥaf; a full line is ${TW.toFixed(2)} font units${TW === MADINA_TEXT_WIDTH ? " (DigitalKhatt: 16.2 em page × 16200/17000)" : ` (DigitalKhatt's is ${MADINA_TEXT_WIDTH.toFixed(2)}: the letters ${(100 * (1 - MADINA_TEXT_WIDTH / TW)).toFixed(1)}% smaller on the same page)`}. Space = ${space} units; space caps: plain +${Math.min(100, space)}, āyah +${Math.min(200, 2 * space)}. \`width\` lines are justified to their share.`, "");
md.push(`Fit: ${a.dk ? "DigitalKhatt's exactly (DK_JUSTIFY)" : a.fit ? "the default with --fit over it" : custom ? "custom" : "the default (DEFAULT_JUSTIFY)"}: ${JSON.stringify(FIT)}.`, "");
md.push("## Deviations from DigitalKhatt (web/src/justify.ts, each marked DEVIATION there)", "");
const src = readFileSync(new URL("../src/justify.ts", import.meta.url), "utf8");
for (const m of src.matchAll(/DEVIATION(?: \(([^)]+)\))?:?\s*([\s\S]*?)(?:\*\/|\n\s*\n|\n\s*(?:const|let|export|function|if|for)\b)/g)) {
  const text = m[2].replace(/\n\s*(\*|\/\/)\s?/g, " ").replace(/\s+/g, " ").trim();
  md.push(`- **${m[1] ?? "other"}**: ${text}`);
}
md.push("", "The shrink, ṣilah and stretch deviations are options (`JustifyOptions`): off in DK_JUSTIFY, the demo's \"Lines: DigitalKhatt\".", "");
md.push(`## Invariants`, "");
md.push(`- Text lines off target by more than 0.5 units, .notdef glyphs, ink beyond the box by more than the edge word's own natural overhang: **${problems.length}**${problems.length ? "" : " (none)"}.`);
for (const p of problems.slice(0, 200)) md.push(`  - ${p}`);
const maxOff = Math.max(...rows.map((r) => Math.abs(r.set - r.target)));
md.push(`- Largest |set − target| over all text lines: ${maxOff.toExponential(2)} units.`);
const inkR = rows.map((r) => r.inkR), inkL = rows.map((r) => r.inkL);
md.push(`- Ink beyond the line's box (font units; negative = inside): right edge median ${f2(med(inkR))}, max ${f2(Math.max(...inkR))}; left edge median ${f2(med(inkL))}, max ${f2(Math.max(...inkL))}. The bound: each line's ink may pass its box only by as much as its first word's ink passes that word's advance on the right (its last word's on the left) when shaped naturally — a mark's or a swash's overhang — plus 0.5 units.`);
const noSpace = rows.filter((r) => r.noSpace);
md.push(`- Lines with no space to take the remainder: ${noSpace.length}${noSpace.length ? ": " + noSpace.map((r) => `${r.rawi} p${r.page}:${r.n}`).join(", ") : ""}.`, "");

md.push("## Per reading", "");
md.push("Full-width lines only (lines with a `width` are counted apart in the last column). Stretched = natural width below the target; scaled = above it, set by a horizontal scale (DigitalKhatt's only way to shrink). Over cap = spaces had to take more than their cap after every feature pass.", "");
md.push("| rāwī | pages | full lines | stretched | of which features | of which over cap | scaled | xScale min / p5 / median of scaled | `width` lines (scaled) |");
md.push("|---|---|---|---|---|---|---|---|---|");
for (const r of tableRuwat) {
  const all = tableRows.filter((x) => x.rawi === r);
  const full = all.filter((x) => x.width === undefined), wl = all.filter((x) => x.width !== undefined);
  const st = full.filter((x) => x.mode === "stretch"), sc = full.filter((x) => x.xScale < 1);
  const xs = sc.map((x) => x.xScale);
  md.push(`| ${r} | ${pagesOf(r)} | ${full.length} | ${pct(st.length, full.length)} | ${pct(st.filter((x) => Object.keys(x.features).length).length, full.length)} | ${pct(st.filter((x) => x.overCap).length, full.length)} | ${pct(sc.length, full.length)} | ${f3(Math.min(...xs))} / ${f3(q(xs, 0.05))} / ${f3(med(xs))} | ${wl.length} (${wl.filter((x) => x.xScale < 1).length}) |`);
}
md.push("");
md.push("### Inter-word space after justification (× the natural space, after the horizontal scale)", "");
md.push("| rāwī | all gaps: min | median | p95 | max | plain gaps: median / max | āyah gaps: median / max |");
md.push("|---|---|---|---|---|---|---|");
const summary: Record<string, unknown> = {};
for (const r of tableRuwat) {
  const full = tableRows.filter((x) => x.rawi === r && x.width === undefined);
  const gs = full.flatMap((x) => x.gaps);
  const plain = full.flatMap((x) => (x.simple * x.xScale) / space), aya = full.filter((x) => x.gaps.length).map((x) => (x.aya * x.xScale) / space);
  md.push(`| ${r} | ${f2(Math.min(...gs))} | ${f2(med(gs))} | ${f2(q(gs, 0.95))} | ${f2(Math.max(...gs))} | ${f2(med(plain))} / ${f2(Math.max(...plain))} | ${f2(med(aya))} / ${f2(Math.max(...aya))} |`);
}
md.push("", "Āyah-gap figures are the āyah spacing of every line (whether or not it has an āyah space).", "");

md.push("### Features (lines that used each, highest value on a line, and how many lines reached that value)", "");
const tags = [...new Set(rows.flatMap((x) => Object.keys(x.features)))].sort();
md.push(`| rāwī | ${tags.join(" | ")} |`);
md.push(`|---|${tags.map(() => "---").join("|")}|`);
for (const r of tableRuwat) {
  const full = tableRows.filter((x) => x.rawi === r);
  md.push(`| ${r} | ${tags.map((t) => {
    const ls = full.filter((x) => x.features[t] !== undefined);
    if (!ls.length) return "–";
    const mx = Math.max(...ls.map((x) => x.features[t]));
    return `${ls.length} (max ${mx}: ${ls.filter((x) => x.features[t] === mx).length})`;
  }).join(" | ")} |`);
}
md.push("", "All rows include `width` lines. cv01 on a fatḥah (raised with its letter's alternate) counts as cv01.", "");
md.push("### Where the feature passes stopped (overflow), stretched lines that reached them", "");
md.push("| rāwī | spaces alone sufficed | " + PASSES.map((p, k) => `${k + 1}`).join(" | ") + " | all passes ran |");
md.push("|---|---|" + PASSES.map(() => "---").join("|") + "|---|");
for (const r of tableRuwat) {
  const st = tableRows.filter((x) => x.rawi === r && x.mode === "stretch");
  md.push(`| ${r} | ${st.filter((x) => x.stoppedAt === -1).length} | ${PASSES.map((_, k) => st.filter((x) => x.stoppedAt === k).length).join(" | ")} | ${st.filter((x) => x.stoppedAt === PASSES.length).length} |`);
}
md.push("", "Passes: " + PASSES.map((p, k) => `${k + 1} ${p[0]} ${p[0] === "kashida" ? p[1] : [...p[1]].map((c) => "U+" + c.codePointAt(0)!.toString(16).toUpperCase()).join(" ")} ×${p[2]}`).join("; ") + ".", "");

md.push("## Spaces over the cap", "");
md.push("Full-width stretched lines whose spaces took more than their cap (plain +" + Math.min(100, space) + ", āyah +" + Math.min(200, 2 * space) + " units) after the feature passes. Excess = units each space got beyond its cap (the same for plain and āyah spaces); plain space = the line's plain space × the natural space. Stopped = the feature passes ended at the first step that would overflow the line (DigitalKhatt's rule: later passes never run, the rest goes to the spaces); all passes = every pass ran and the line was still short.", "");
md.push("With `skipOverflow` (the default) a step that would overflow is skipped and the passes go on, so every pass runs; \"skipped a step\" counts the over-cap lines where at least one step was skipped.", "");
md.push("| rāwī | full lines | over cap | excess units: median / p95 / max | plain space ×: median / p95 / max | > 25 / 50 / 100 units past | used features | stopped by overflow | all passes ran | skipped a step |");
md.push("|---|---|---|---|---|---|---|---|---|---|");
const capS = Math.min(100, space);
const overOf = (r: string) => tableRows.filter((x) => x.rawi === r && x.width === undefined && x.overCap);
const exc = (x: LineRow) => x.simple - space - capS;
for (const r of tableRuwat) {
  const full = tableRows.filter((x) => x.rawi === r && x.width === undefined), oc = overOf(r);
  const e = oc.map(exc), m = oc.map((x) => x.simple / space);
  md.push(`| ${r} | ${full.length} | ${oc.length} (${pct(oc.length, full.length)}) | ${f2(med(e))} / ${f2(q(e, 0.95))} / ${f2(Math.max(...e))} | ${f2(med(m))} / ${f2(q(m, 0.95))} / ${f2(Math.max(...m))} | ${e.filter((x) => x > 25).length} / ${e.filter((x) => x > 50).length} / ${e.filter((x) => x > 100).length} | ${oc.filter((x) => Object.keys(x.features).length).length} | ${oc.filter((x) => x.stoppedAt >= 0 && x.stoppedAt < PASSES.length).length} | ${oc.filter((x) => x.stoppedAt === PASSES.length).length} | ${oc.filter((x) => (x.skipped ?? 0) > 0).length} |`);
}
md.push("");
const allOver = rows.filter((x) => x.width === undefined && x.overCap);
md.push("Over-cap lines by the pass that stopped the stretch (all readings): " + PASSES.map((p, k) => `${k + 1} ${p[0]} ${p[1]}: ${allOver.filter((x) => x.stoppedAt === k).length}`).filter((t) => !t.endsWith(": 0")).join("; ") + `; all passes ran: ${allOver.filter((x) => x.stoppedAt === PASSES.length).length}.`, "");
md.push("### The widest spaces (all readings, full lines)", "");
md.push("| rāwī | page:line | slots | plain space × | excess units | words | natural / target | features | stopped at pass | steps kept (kashida / alternate), skipped |");
md.push("|---|---|---|---|---|---|---|---|---|---|");
const widest = [...allOver].sort((x, y) => y.simple - x.simple || (x.rawi < y.rawi ? -1 : x.rawi > y.rawi ? 1 : x.page - y.page || x.n - y.n));
for (const x of widest.slice(0, 30)) {
  md.push(`| ${x.rawi} | ${x.page}:${x.n} | ${x.first}–${x.last} | ${(x.simple / space).toFixed(2)} | ${exc(x).toFixed(1)} | ${x.gaps.length + 1} | ${(x.natural / x.target).toFixed(3)} | ${Object.entries(x.features).map(([k, v]) => `${k}=${v}`).join(" ") || "none"} | ${x.stoppedAt === PASSES.length ? "all ran" : x.stoppedAt + 1} | ${x.steps ? `${x.steps.kashida} / ${x.steps.alternate}, ${x.skipped}` : "–"} |`);
}
md.push("");

if (rows.some((x) => x.steps)) {
  md.push("### The most kashida steps (all readings, full lines)", "");
  md.push("Steps kept: one kashida step is one level of cv02 (or cv03 on kāf) on a letter pair; levels add up on a pair.", "");
  md.push("| rāwī | page:line | slots | kashida / alternate steps | features | plain space × | natural / target |");
  md.push("|---|---|---|---|---|---|---|");
  const most = rows.filter((x) => x.width === undefined && x.steps).sort((x, y) => y.steps!.kashida - x.steps!.kashida || (x.rawi < y.rawi ? -1 : x.rawi > y.rawi ? 1 : x.page - y.page || x.n - y.n));
  for (const x of most.slice(0, 30)) md.push(`| ${x.rawi} | ${x.page}:${x.n} | ${x.first}–${x.last} | ${x.steps!.kashida} / ${x.steps!.alternate} | ${Object.entries(x.features).map(([k, v]) => `${k}=${v}`).join(" ") || "none"} | ${(x.simple / space).toFixed(2)} | ${(x.natural / x.target).toFixed(3)} |`);
  md.push("");
}
md.push("## Horizontal scale: the 20 strongest per reading", "");
for (const r of ruwat) {
  const sc = rows.filter((x) => x.rawi === r && x.xScale < 1).sort((x, y) => x.xScale - y.xScale).slice(0, 20);
  md.push(`- **${r}**: ` + sc.map((x) => `p${x.page}:${x.n} ${x.xScale.toFixed(3)} (${x.first}–${x.last})`).join("; "));
  summary[r] = sc;
}
md.push("");

// --- the lines Ḥafṣ's breaks cannot hold -------------------------------------------------------
const hafs = new Map(rows.filter((x) => x.rawi === "hafs").map((x) => [`${x.page}:${x.n}`, x]));
/** How far past the caps: 1 − xScale for a scaled line; for an over-cap line, the plain space beyond its cap, as a
 *  fraction of the line (spaces × excess / target). */
const excess = (x: LineRow) => (x.xScale < 1 ? 1 - x.xScale : Math.max(0, (x.simple - space - Math.min(100, space)) * (x.gaps.length) / x.target));
const cannot = rows.filter((x) => {
  if (x.rawi === "hafs") return false;
  const h = hafs.get(`${x.page}:${x.n}`);
  return h && status(h) === "fits" && status(x) !== "fits";
}).sort((x, y) => excess(y) - excess(x) || (x.rawi < y.rawi ? -1 : x.rawi > y.rawi ? 1 : x.page - y.page || x.n - y.n));
md.push("## Lines Ḥafṣ's breaks cannot hold", "");
md.push(`A line where the reading needed the horizontal scale or spaces beyond their cap while Ḥafṣ's same line fitted within the caps (spaces and features). ${cannot.length} lines, most marginal; by how far past the caps (1 − xScale, or the over-cap space as a share of the line): ` +
  [[0.05, 1], [0.02, 0.05], [0.01, 0.02], [0, 0.01]].map(([lo, hi]) => `${(lo * 100).toFixed(0)}–${(hi * 100).toFixed(0)}%: ${cannot.filter((x) => excess(x) > lo && excess(x) <= hi).length}`).join(", ") +
  `. Sorted by that, worst first:`, "");
md.push("| rāwī | page:line | slots | reading: status, xScale or plain space | past the caps | Ḥafṣ: plain space, natural/target | reading natural/target |");
md.push("|---|---|---|---|---|---|---|");
for (const x of cannot) {
  const h = hafs.get(`${x.page}:${x.n}`)!;
  md.push(`| ${x.rawi} | ${x.page}:${x.n} | ${x.first}–${x.last} | ${status(x)} ${x.xScale < 1 ? x.xScale.toFixed(3) : (x.simple / space).toFixed(2) + "×"} | ${(100 * excess(x)).toFixed(1)}% | ${(h.simple / space).toFixed(2)}×, ${(h.natural / h.target).toFixed(3)} | ${(x.natural / x.target).toFixed(3)} |`);
}
md.push("");
const byR = Object.fromEntries(ruwat.filter((r) => r !== "hafs").map((r) => [r, cannot.filter((x) => x.rawi === r).length]));
md.push(`Per reading: ${Object.entries(byR).map(([r, n]) => `${r} ${n}`).join(", ")}.`, "");

// --- census ---------------------------------------------------------------------------------------
md.push("## Character classes: code points in the exported words", "");
md.push("The rules match on base letters (just.service.ts `bases`: its dual-joining and right-joining letters); everything else in a word is skipped by the matcher. Code points of our words that are not in `bases`, with counts over every exported view:", "");
const BASES = new Set("بتثجحخسشصضطظعغفقكلمنهيئىآاٱأإدذرزوؤءة");
const NORMED = new Set(["أ", "إ", "ؤ", "ئ"]);
md.push("| code point | class | count | example | in `bases` | decision |");
md.push("|---|---|---|---|---|---|");
const cat = (c: string) => (/\p{Mn}/u.test(c) ? "Mn" : /\p{Lm}/u.test(c) ? "Lm" : /\p{L}/u.test(c) ? "Lo" : /\p{So}/u.test(c) ? "So" : "other");
const decide: Record<string, string> = {
  "ـ": "not a base, as in DigitalKhatt's text (811 tatweels there); a tas-hīl dot letter's tatweel also ends the sub-word",
  "ۥ": "not a base (small wāw: DigitalKhatt's text has it, unmatched); ṣilah and Warsh's small wāw stay out",
  "ۦ": "not a base (small yāʾ), as DigitalKhatt",
  "۩": "not a base (sajdah sign), as DigitalKhatt",
};
for (const [c, e] of [...census].sort((x, y) => x[0].codePointAt(0)! - y[0].codePointAt(0)!)) {
  const k = cat(c);
  const inB = BASES.has(c);
  if (inB && !NORMED.has(c)) continue;
  const d = NORMED.has(c) ? "in `bases`, but DigitalKhatt's text never has it (it writes the hamza decomposed): matched as " + ({ "أ": "U+0627", "إ": "U+0627", "ؤ": "U+0648", "ئ": "U+064A" } as Record<string, string>)[c] + ", and no fatḥah feature after it (DigitalKhatt has a CGJ there)"
    : decide[c] ?? (k === "Mn" ? "mark: skipped by the matcher, as in DigitalKhatt" : "not a base");
  md.push(`| U+${c.codePointAt(0)!.toString(16).toUpperCase().padStart(4, "0")} | ${k} | ${e.n} | ${e.ex} | ${inB ? "yes" : "no"} | ${d} |`);
}
const lettersOutside = [...census.keys()].filter((c) => /\p{L}/u.test(c) && !BASES.has(c));
md.push("", `Letters (\\p{L}) outside \`bases\`: ${lettersOutside.map((c) => "U+" + c.codePointAt(0)!.toString(16).toUpperCase()).join(", ") || "none"}. The fatḥah test reads U+064E and U+0651 (same code points in both texts); āyah spaces read U+06DD and U+0660–U+0669 (our āyah ends are exactly U+06DD + Arabic-Indic digits, layout.test.ts).`, "");

// --- timings ---------------------------------------------------------------------------------------
md.push("## Timings (node)", "");
md.push(`Whole corpus: ${files.length} pages in ${(totalMs / 1000).toFixed(1)} s including view loading; layout + justification per page median ${f2(med(perPageMs))} ms, p95 ${f2(q(perPageMs, 0.95))} ms, max ${f2(Math.max(...perPageMs))} ms (one shaper, caches warming as it goes).`, "");
md.push("| page | cold (fresh shaper, empty caches) ms | warm median ms | natural warm median ms |");
md.push("|---|---|---|---|");
for (const t of timing) md.push(`| ${t.rawi} p${t.page} | ${f2(t.coldMs)} | ${f2(t.warmMs)} | ${f2(t.naturalWarmMs)} |`);
md.push("");

// --- one-line summary (for comparing fits) ---------------------------------------------------------
const H = rows.filter((x) => x.rawi === "hafs" && x.width === undefined);
const hsc = H.filter((x) => x.xScale < 1).map((x) => x.xScale);
const hgaps = H.flatMap((x) => x.gaps);
const stretchedGaps = H.filter((x) => x.mode === "stretch").flatMap((x) => x.gaps);
const others = rows.filter((x) => x.rawi !== "hafs" && x.width === undefined);
const ALL = rows.filter((x) => x.width === undefined);
const allGaps = ALL.flatMap((x) => x.gaps);
/** a line's narrowest gap (× the natural space, after the scale): how close its words come */
const narrowest = ALL.filter((x) => x.gaps.length).map((x) => Math.min(...x.gaps));
const SUMMARY = {
  fit: FIT, dk: a.dk, textWidth: TW, hafsFullLines: H.length,
  scaledShare: hsc.length / H.length, xMin: Math.min(...hsc), xP5: q(hsc, 0.05), xMedian: med(hsc),
  below09: hsc.filter((x) => x < 0.9).length, below08: hsc.filter((x) => x < 0.8).length,
  tightenedShare: H.filter((x) => x.tightened > 0).length / H.length,
  gapMin: Math.min(...hgaps), gapP5: q(hgaps, 0.05), gapMedian: med(hgaps), gapP95: q(hgaps, 0.95), gapMax: Math.max(...hgaps),
  stretchGapP95: q(stretchedGaps, 0.95), stretchGapMax: Math.max(...stretchedGaps),
  overCapShare: H.filter((x) => x.overCap).length / H.length,
  overCapLines: H.filter((x) => x.overCap).length,
  overCapExcessMedian: med(H.filter((x) => x.overCap).map(exc)), overCapExcessP95: q(H.filter((x) => x.overCap).map(exc), 0.95),
  overCapExcessMax: Math.max(...H.filter((x) => x.overCap).map(exc)),
  overCapStoppedByOverflow: H.filter((x) => x.overCap && x.stoppedAt >= 0 && x.stoppedAt < PASSES.length).length,
  overCapAllPasses: H.filter((x) => x.overCap && x.stoppedAt === PASSES.length).length,
  overCap25: H.filter((x) => x.overCap && exc(x) > 25).length, overCap50: H.filter((x) => x.overCap && exc(x) > 50).length,
  overCap100: H.filter((x) => x.overCap && exc(x) > 100).length,
  allOverCap25: allOver.filter((x) => exc(x) > 25).length, allOverCap50: allOver.filter((x) => exc(x) > 50).length,
  allOverCap100: allOver.filter((x) => exc(x) > 100).length,
  widestSpace: Math.max(...H.map((x) => (x.mode === "stretch" ? x.simple / space : 0))),
  allWidestSpace: Math.max(...rows.filter((x) => x.width === undefined).map((x) => (x.mode === "stretch" ? x.simple / space : 0))),
  allOverCapShare: allOver.length / rows.filter((x) => x.width === undefined).length,
  allBelow08: rows.filter((x) => x.width === undefined && x.xScale < 0.8).length,
  allBelow09: rows.filter((x) => x.width === undefined && x.xScale < 0.9).length,
  featureShare: H.filter((x) => x.mode === "stretch" && Object.keys(x.features).length).length / H.length,
  allScaledShare: rows.filter((x) => x.width === undefined && x.xScale < 1).length / rows.filter((x) => x.width === undefined).length,
  othersBelow09: others.filter((x) => x.xScale < 0.9).length,
  cannotHold: cannot.length, cannotHoldBelow09: cannot.filter((x) => x.xScale < 0.9).length,
  cannotHoldWorst: cannot.filter((x) => x.xScale < 1).sort((x, y) => x.xScale - y.xScale).slice(0, 10).map((x) => `${x.rawi} ${x.page}:${x.n} ${x.xScale.toFixed(3)}`),
  problems: problems.length,
  allFullLines: ALL.length, allViews: files.length,
  allScaledLines: ALL.filter((x) => x.xScale < 1).length, allOverCapLines: allOver.length,
  allGapMean: allGaps.reduce((s, g) => s + g, 0) / allGaps.length, allGapMedian: med(allGaps),
  allGapMin: allGaps.reduce((m, g) => Math.min(m, g), Infinity), allGapP5: q(allGaps, 0.05), allGapP95: q(allGaps, 0.95),
  allGapMax: allGaps.reduce((m, g) => Math.max(m, g), -Infinity),
  allTightenedLines: ALL.filter((x) => x.tightened > 0).length,
  allLinesNarrowestBelow05: narrowest.filter((g) => g < 0.5).length, allLinesNarrowestBelow03: narrowest.filter((g) => g < 0.3).length,
};
md.splice(md.indexOf("## Invariants"), 0, "## Summary (Ḥafṣ, 604 pages, full lines)", "", "```json", JSON.stringify(SUMMARY, null, 1), "```", "");
writeFileSync(OUT.replace(/\.md$/, ".summary.json"), JSON.stringify(SUMMARY));
writeFileSync(OUT, md.join("\n") + "\n");

writeFileSync(OUT.replace(/\.md$/, ".json"), JSON.stringify({
  textWidth: TW, space, problems, cannotHold: cannot.map((x) => ({ ...x, hafs: hafs.get(`${x.page}:${x.n}`) })),
  worstScaled: summary, timing, perPageMs: { median: med(perPageMs), p95: q(perPageMs, 0.95), max: Math.max(...perPageMs) },
  census: Object.fromEntries([...census].map(([c, e]) => [`U+${c.codePointAt(0)!.toString(16).toUpperCase().padStart(4, "0")}`, e])),
  lines: rows.map((x) => ({ ...x, gaps: undefined, natural: +x.natural.toFixed(2), set: +x.set.toFixed(3), xScale: +x.xScale.toFixed(5), simple: +x.simple.toFixed(2), aya: +x.aya.toFixed(2) })),
}));
console.log(`${OUT}: ${rows.length} lines, ${problems.length} problems, ${cannot.length} lines Ḥafṣ's breaks cannot hold; ${(totalMs / 1000).toFixed(1)} s`);
process.exit(problems.length ? 1 : 0);
