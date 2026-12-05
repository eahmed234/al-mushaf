/**
 * Lay out page views given as files and write, per view, an SVG, a PNG (rsvg-convert) and its line geometry: each
 * line's box top and baseline, and its āyah ends' ink centres as a fraction of the text block from its right edge.
 * Used by tools/line_samples.py (DigitalKhatt's lines against KFGQPC's).
 *
 *   node scripts/line_samples.ts --out DIR TAG:VIEW.json [TAG:VIEW.json ...]   → DIR/{TAG}_pNNN.{svg,png,json}
 *
 * The default fit (fitMadina), marks off (Ḥafṣ's own page has nothing to mark).
 */
import { mkdirSync, writeFileSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { execFileSync } from "node:child_process";
import { parseArgs } from "node:util";
import { layoutPage, type PageView } from "../src/layout.ts";
import { fitMadina, madinaGeometry } from "../src/justify.ts";
import { toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper } from "./node.ts";

const { values: a, positionals } = parseArgs({ options: { out: { type: "string" } }, allowPositionals: true });
mkdirSync(a.out!, { recursive: true });
const shaper = await loadShaper();
for (const arg of positionals) {
  const i = arg.indexOf(":");
  const tag = arg.slice(0, i), file = arg.slice(i + 1);
  const view: PageView = JSON.parse(readFileSync(file, "utf8"));
  const G = madinaGeometry(1040, shaper.upem);
  const dl = layoutPage(shaper, view, { style: SLICE_STYLE, geometry: G, marks: false, fitLine: fitMadina });
  const name = `${tag}_p${String(view.page).padStart(3, "0")}`;
  const svg = join(a.out!, `${name}.svg`);
  writeFileSync(svg, toSVG(dl, shaper, {}));
  execFileSync("rsvg-convert", ["-z", "1.5", "-b", "white", "-o", join(a.out!, `${name}.png`), svg]);
  const right = G.width - G.marginRight, left = G.marginLeft;
  const lines = view.lines.map((ln, li) => {
    const top = G.top + li * G.lineHeight;
    // the āyah ends' glyphs on this line (slot null, not an edition mark), grouped by their ink
    const boxes = dl.glyphs
      .filter((g) => g.slot === null && !g.mark && g.y > top && g.y <= top + G.lineHeight)
      .map((g) => {
        const b = shaper.inkBounds(g.g), k = g.scale * (g.sx ?? 1);
        return [g.x + b[0] * k, g.x + b[2] * k] as [number, number];
      })
      .filter(([x0, x1]) => x1 > x0)
      .sort((p, q) => p[0] - q[0]);
    const groups: [number, number][] = [];
    for (const b of boxes) {
      const last = groups[groups.length - 1];
      if (last && b[0] <= last[1] + 2) last[1] = Math.max(last[1], b[1]);
      else groups.push([...b]);
    }
    // an āyah end is wider than 15 px at this size; its digits sit inside it
    const ayah = groups.filter(([x0, x1]) => x1 - x0 > 15).map(([x0, x1]) => (right - (x0 + x1) / 2) / (right - left));
    return { n: ln.n, type: ln.type, top, baseline: top + G.baseline * G.lineHeight, ayah };
  });
  writeFileSync(join(a.out!, `${name}.json`), JSON.stringify({ page: view.page, height: dl.height, width: dl.width,
    lineHeight: G.lineHeight, lines }));
  console.log(name);
}
