/**
 * The rukūʿ margin stacks of a page, before and after the numbers were made smaller (2026-12-05): each stack's box
 * (page px, the draw list's frame) and the tallest digit's height of its top / bottom numbers, its āyāt count and its
 * ع, in page px and in CSS px at a 375 px viewport (the demo draws the 1,096 px page 359 px wide there). For
 * tools/ruku_size_sheet.py.
 *
 *   node scripts/ruku_sizes.ts --rawi hafs --pages 7,604 [--before '{"digitScale":1.9}']
 */
import { parseArgs } from "node:util";
import { layoutPage } from "../src/layout.ts";
import { madinaGeometry } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper, loadView } from "./node.ts";

const { values: a } = parseArgs({ options: { rawi: { type: "string", default: "hafs" }, pages: { type: "string", default: "7,604" },
  before: { type: "string", default: '{"digitScale":1.9}' }, outer: { type: "string", default: "56" } } });
const shaper = await loadShaper();
const ain = shaper.shapeWord("ع").glyphs[0].g;
const [, ay0, , ay1] = shaper.inkBounds(ain);
const tb = shaper.inkBounds(shaper.shapeWord("٤").glyphs[0].g), tall = tb[3] - tb[1];
const AT375 = 359;
const styles = { before: { ...SLICE_STYLE, ruku: { ...SLICE_STYLE.ruku, ...JSON.parse(a.before!) } }, after: SLICE_STYLE };
const out: Record<string, unknown> = {};
for (const page of a.pages!.split(",").map(Number)) {
  const v = loadView(a.rawi!, page);
  out[page] = Object.fromEntries(Object.entries(styles).map(([name, style]) => {
    const dl = layoutPage(shaper, v, { style, geometry: { ...madinaGeometry(1040, shaper.upem), outer: +a.outer! }, ruku: true });
    const f = AT375 / dl.width;
    return [name, { x0: dl.x0, width: dl.width, height: dl.height, stacks: dl.ruku.map((r) => {
      const gs = dl.glyphs.filter((g) => g.mark === "ruku" && g.x >= r.box.x0 - 2 && g.x <= r.box.x1 + 2 && g.y >= r.box.y0 - 2 && g.y <= r.box.y1 + 40);
      const big = gs.find((g) => g.g === ain && g.scale > dl.scale * 0.5)!;
      const top = big.y - ay1 * big.scale, bot = big.y - ay0 * big.scale;
      const inkY = (g: (typeof gs)[number]) => { const b = shaper.inkBounds(g.g); return [g.y - b[3] * g.scale, g.y - b[1] * g.scale]; };
      const nums = gs.filter((g) => g !== big && (inkY(g)[1] <= top + 0.5 || inkY(g)[0] >= bot - 0.5));
      const ins = gs.filter((g) => g !== big && !nums.includes(g));
      const px = (gg: typeof gs) => Math.max(...gg.map((g) => tall * g.scale));
      return { slot: r.slot, line: r.line, box: r.box, ain: (ay1 - ay0) * big.scale, numbers: px(nums), inside: px(ins),
        at375: { ain: (ay1 - ay0) * big.scale * f, numbers: px(nums) * f, inside: px(ins) * f } };
    }) }];
  }));
}
console.log(JSON.stringify(out));
