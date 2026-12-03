/**
 * Probe: how the font's own shrink features (shr1, shr2, shrr, sch1) and whole-line shaping change natural line
 * widths, and how many lines a space floor would save. Investigation only (build/justify_probe.md).
 *
 *   node scripts/justify_probe.ts [--rawi hafs]
 */
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { lineRuns, naturalWidth } from "../src/layout.ts";
import { MADINA_TEXT_WIDTH } from "../src/justify.ts";
import { loadShaper, loadView, REPO, viewFiles } from "./node.ts";

const { values: a } = parseArgs({ options: { rawi: { type: "string", default: "hafs" } } });
const shaper = await loadShaper();
const space = shaper.shapeWord(" ").advance;
const FEATS = ["shr1", "shr2", "shrr", "sch1", "jalt", "ss01"];
type Row = { page: number; n: number; target: number; nat: number; nsp: number; words: number; line: number; byF: Record<string, { w: number; l: number }> };
const rows: Row[] = [];
const changedWords: Record<string, Map<string, number>> = Object.fromEntries(FEATS.map((f) => [f, new Map()]));
for (const { rawi, page } of viewFiles().filter((v) => v.rawi === a.rawi)) {
  const v = loadView(rawi, page);
  for (const l of v.lines) {
    if (l.type !== "text" || l.width !== undefined) continue;
    const runs = lineRuns(shaper, l);
    if (!runs.length) continue;
    const nat = naturalWidth(runs, space);
    const words = runs.reduce((s, r) => s + r.advance, 0);
    const text = runs.map((r) => r.text).join(" ");
    const line = shaper.shapeWord(text).advance;
    const byF: Row["byF"] = {};
    for (const f of FEATS) {
      const fr = [{ tag: f, value: 1 }];
      let w = 0;
      for (const r of runs) {
        const x = shaper.shapeWord(r.text, fr).advance;
        if (x !== shaper.shapeWord(r.text).advance) changedWords[f].set(r.text, x - shaper.shapeWord(r.text).advance);
        w += x;
      }
      byF[f] = { w: w + space * (runs.length - 1), l: shaper.shapeWord(text, fr).advance };
    }
    rows.push({ page, n: l.n, target: MADINA_TEXT_WIDTH, nat, nsp: runs.length - 1, words, line, byF });
  }
}
const T = MADINA_TEXT_WIDTH;
const q = (xs: number[], f: number) => { const s = [...xs].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(f * (s.length - 1) + 0.5))]; };
const md: string[] = [`# Justify probe (${a.rawi}, ${rows.length} full lines)`, ""];
const over = (w: number[]) => `${(100 * w.filter((x) => x > T).length / w.length).toFixed(1)}% over, ratio target/natural min ${(T / Math.max(...w)).toFixed(3)} p5 ${(T / q(w, 0.95)).toFixed(3)}`;
md.push("| measure | lines over target | mean width change vs ours (units) |", "|---|---|---|");
md.push(`| ours (words + 100/space) | ${over(rows.map((r) => r.nat))} | 0 |`);
md.push(`| one buffer, no feature | ${over(rows.map((r) => r.line))} | ${(rows.reduce((s, r) => s + r.line - r.nat, 0) / rows.length).toFixed(1)} |`);
for (const f of FEATS) {
  md.push(`| words + ${f} | ${over(rows.map((r) => r.byF[f].w))} | ${(rows.reduce((s, r) => s + r.byF[f].w - r.nat, 0) / rows.length).toFixed(1)} |`);
  md.push(`| one buffer + ${f} | ${over(rows.map((r) => r.byF[f].l))} | ${(rows.reduce((s, r) => s + r.byF[f].l - r.nat, 0) / rows.length).toFixed(1)} |`);
}
md.push("", "Words a feature changes (word-by-word): " + FEATS.map((f) => `${f} ${changedWords[f].size} (sum Δ ${[...changedWords[f].values()].reduce((s, x) => s + x, 0)})`).join("; "), "");
for (const f of FEATS) md.push(`- ${f} examples: ` + [...changedWords[f]].slice(0, 8).map(([w, d]) => `${w} ${d}`).join(", "));
md.push("", "## Space floor (natural width with every space at the floor, words natural)", "", "| floor | lines over target | min target/natural | p5 | lines < 0.9 | < 0.8 |", "|---|---|---|---|---|---|");
for (const fl of [100, 75, 50, 40, 25, 0]) {
  const w = rows.map((r) => r.words + fl * r.nsp);
  const ratio = w.map((x) => Math.min(1, T / x));
  md.push(`| ${fl} | ${(100 * w.filter((x) => x > T).length / w.length).toFixed(1)}% | ${Math.min(...ratio).toFixed(3)} | ${q(ratio, 0.05).toFixed(3)} | ${ratio.filter((x) => x < 0.9).length} | ${ratio.filter((x) => x < 0.8).length} |`);
}
md.push("", "## Natural/target distribution (ours)", "", ["p5", "p25", "p50", "p75", "p95", "max"].map((p, i) => `${p} ${q(rows.map((r) => r.nat / T), [0.05, 0.25, 0.5, 0.75, 0.95, 1][i]).toFixed(3)}`).join(", "));
md.push("", "Words only (no spaces) / target: " + ["p50", "p95", "max"].map((p, i) => `${p} ${q(rows.map((r) => r.words / T), [0.5, 0.95, 1][i]).toFixed(3)}`).join(", "));
const out = join(REPO, `build/justify_probe_${a.rawi}.md`);
writeFileSync(out, md.join("\n") + "\n");
console.log(out);
