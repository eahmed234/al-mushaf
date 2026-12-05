/**
 * Our rendering of single words, zoomed: for the sakt sheet (tools/sakt_sheet.py). Each word is laid out on its page as
 * the site draws it (justified, fitMadina), then cut out of the page's SVG with a margin and rasterised large.
 *
 *   node scripts/sakt_crop.ts --out DIR RAWI:PAGE:SLOT ...   → DIR/RAWI_PAGE_SLOT.png, and a JSON line per word on stdout:
 *     {rawi, page, slot, png, line, frac: [f0, f1] (the crop's ends, of the line's ink from its right end) (from 1.3 line heights above
 *     the baseline to 0.35 below), fault (saktFault on the word as its line's fit shaped it, null: clear), xScale}
 *   --tight UNITS: justify every line to this many units narrower than the default text width (a tight line check)
 *   RAWI:PAGE:SLOT=TEXT draws the word as TEXT instead of the view's text (another wajh of it, for a picture only; its
 *   standalone-dot ranges are dropped), and appends _alt to the file name.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { execFileSync } from "node:child_process";
import { parseArgs } from "node:util";
import { layoutPage, lineRuns, naturalWidth, saktFault } from "../src/layout.ts";
import { fitMadina, fitWidth, madinaGeometry } from "../src/justify.ts";
import { toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView } from "./node.ts";

const { values: a, positionals } = parseArgs({
  allowPositionals: true,
  options: { out: { type: "string" }, zoom: { type: "string", default: "6" }, margin: { type: "string", default: "45" },
    tight: { type: "string", default: "0" } },
});
const out = resolve(a.out!);
mkdirSync(out, { recursive: true });
const shaper = await loadShaper();
for (let spec of positionals) {
  const eq = spec.indexOf("="), alt = eq >= 0 ? spec.slice(eq + 1) : null;
  if (eq >= 0) spec = spec.slice(0, eq);
  const [rawi, pg, slot] = spec.split(":").length === 5 ? [spec.split(":")[0], spec.split(":")[1], spec.split(":").slice(2).join(":")]
    : (() => { throw new Error(`RAWI:PAGE:SLOT, got ${spec}`); })();
  const view = loadView(rawi, +pg);
  if (alt !== null) {
    const it = view.lines.flatMap((l) => (l.type === "text" ? l.items : [])).find((x) => x.t === "word" && x.slot === slot);
    if (!it || it.t !== "word") throw new Error(`${slot} not on ${rawi} p${pg}`);
    it.text = alt;
    delete it.dot;
  }
  const geometry = madinaGeometry(1040, shaper.upem, fitWidth(false) - +a.tight!);
  const dl = layoutPage(shaper, view, { style: SLICE_STYLE, geometry, marks: true, fitLine: fitMadina });
  const w = dl.words.find((b) => b.slot === slot);
  if (!w) throw new Error(`${slot} not on ${rawi} p${pg}`);
  // the word's ink (its sīns can rise above the line box and past the text block), with a margin of half a line
  const ink = dl.glyphs.filter((g) => g.slot === slot).map((g) => {
    const [a0, b0, a1, b1] = shaper.inkBounds(g.g);
    return [g.x + a0 * g.scale * (g.sx ?? 1), g.y - b1 * g.scale, g.x + a1 * g.scale * (g.sx ?? 1), g.y - b0 * g.scale];
  });
  const lh = w.y1 - w.y0, m = lh * +a.margin! / 100;
  const x0 = Math.min(...ink.map((b) => b[0])) - m, x1 = Math.max(...ink.map((b) => b[2])) + m;
  const base = w.y0 + 0.75 * lh;  // the baseline (Geometry.baseline)
  const y0 = base - 1.3 * lh, y1 = base + 0.35 * lh;
  let svg = toSVG(dl, shaper, {});
  svg = svg.replace(/viewBox="[^"]*"/, "").replace(/<svg([^>]*?)width="[^"]*"/, "<svg$1").replace(/<svg([^>]*?)height="[^"]*"/, "<svg$1")
    .replace("<svg", `<svg viewBox="${x0} ${y0} ${x1 - x0} ${y1 - y0}" width="${(x1 - x0) * +a.zoom!}" height="${(y1 - y0) * +a.zoom!}"`);
  const name = `${rawi}_p${pg.padStart(3, "0")}_${slot.replaceAll(":", "-")}${+a.tight! ? "_tight" : ""}${alt !== null ? "_alt" : ""}`;
  writeFileSync(join(out, name + ".svg"), svg);
  execFileSync("rsvg-convert", ["-b", "white", "-o", join(out, name + ".png"), join(out, name + ".svg")]);
  // the word as its line's fit shaped it (justification re-shapes: kashidas, alternates), checked (saktFault), and the
  // line's horizontal scale (below 1, every gap drawn narrower)
  const vline = view.lines.find((l) => l.type === "text" && l.items.some((it) => it.t === "word" && it.slot === slot));
  let fault: string | null = "line not found", xScale = 1;
  if (vline && vline.type === "text") {
    const s = geometry.fontSize / shaper.upem, space = shaper.shapeWord(" ").advance;
    const target = (geometry.width - geometry.marginLeft - geometry.marginRight) / s * (vline.width ?? 1);
    const runs0 = lineRuns(shaper, vline);
    const f = fitMadina(runs0, { shaper, space, target, naturalWidth: naturalWidth(runs0, space), centred: vline.width !== undefined,
      type: vline.type, page: view.page, line: vline });
    const run = f.runs.find((r) => r.item.t === "word" && r.item.slot === slot)!;
    fault = saktFault(shaper, run.text, run.pieces);
    xScale = f.xScale ?? 1;
  }
  // where the crop sits in its line, as fractions of the line's ink from its right end (to cut the same out of the print)
  const ln = dl.lines.find((l) => l.n === w.line)!;
  const fr = (v: number) => (ln.x1 - v) / (ln.x1 - ln.x0);
  console.log(JSON.stringify({ rawi, page: +pg, slot, png: join(out, name + ".png"), line: w.line,
    frac: [fr(x1), fr(x0)], lineInk: [ln.x0, ln.x1], fault, xScale }));
}
