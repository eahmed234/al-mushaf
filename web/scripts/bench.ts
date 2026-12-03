/** Node timings: cold start (WASM init + font), first and warm layout + SVG paint of one page, heap. */
import { performance } from "node:perf_hooks";
import { readFileSync } from "node:fs";
import { FONT, loadView } from "./node.ts";

const t0 = performance.now();
const { Shaper, MADINA, harfbuzz } = await import("../src/shape.ts");
await harfbuzz();
const t1 = performance.now();
const shaper = await Shaper.load(readFileSync(FONT), MADINA);
const t2 = performance.now();
const { layoutPage, sliceGeometry } = await import("../src/layout.ts");
const { toSVG } = await import("../src/paint.ts");
const { SLICE_STYLE } = await import("../src/style.ts");
const geom = sliceGeometry(0.05247, shaper.upem);
const run = (rawi: string, page: number) => {
  const v = loadView(rawi, page);
  const a = performance.now();
  const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom });
  const b = performance.now();
  const svg = toSVG(dl, shaper);
  const c = performance.now();
  return { layout: b - a, paint: c - b, bytes: svg.length };
};
const first = run("warsh", 19);
const warm = Array.from({ length: 20 }, () => run("warsh", 19));
const otherFirst = run("susi", 19); // new page view, most words already shaped and outlines cached
const med = (xs: number[]) => xs.sort((a, b) => a - b)[xs.length >> 1];
const mem = process.memoryUsage();
console.log(JSON.stringify({
  wasmInitMs: +(t1 - t0).toFixed(1), fontLoadMs: +(t2 - t1).toFixed(1),
  firstPage: { layoutMs: +first.layout.toFixed(1), svgMs: +first.paint.toFixed(1), svgBytes: first.bytes },
  warmMedian: { layoutMs: +med(warm.map((w) => w.layout)).toFixed(2), svgMs: +med(warm.map((w) => w.paint)).toFixed(2) },
  secondRawiFirst: { layoutMs: +otherFirst.layout.toFixed(1), svgMs: +otherFirst.paint.toFixed(1) },
  rssMB: +(mem.rss / 2 ** 20).toFixed(1), heapUsedMB: +(mem.heapUsed / 2 ** 20).toFixed(1),
}, null, 1));
