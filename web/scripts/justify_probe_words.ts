/** Probe: words with and without a feature, side by side (build/justify_probe_words.svg/png). Investigation only. */
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { execFileSync } from "node:child_process";
import { loadShaper, REPO } from "./node.ts";
const shaper = await loadShaper();
const words = process.argv.slice(2);
const feats = ["", "shrr", "shr1"];
const S = 0.06, rowH = 150, colW = 380;
let svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${colW * feats.length + 20}" height="${rowH * words.length + 40}"><rect width="100%" height="100%" fill="white"/>`;
feats.forEach((f, c) => svg += `<text x="${c * colW + 20}" y="24" font-size="18" font-family="sans-serif">${f || "plain"}</text>`);
words.forEach((w, r) => feats.forEach((f, c) => {
  const s = shaper.shapeWord(w, f ? [{ tag: f, value: 1 }] : undefined);
  const right = c * colW + colW - 20, base = 40 + r * rowH + 100;
  let x = right - s.advance * S;
  svg += `<line x1="${x}" x2="${right}" y1="${base + 30}" y2="${base + 30}" stroke="red"/>`;
  svg += `<text x="${c * colW + 20}" y="${base + 30}" font-size="12" font-family="sans-serif">${s.advance}</text>`;
  for (const g of s.glyphs) {
    svg += `<path transform="translate(${x + g.dx * S},${base - g.dy * S}) scale(${S},${-S})" d="${shaper.glyphPath(g.g)}"/>`;
    x += g.ax * S;
  }
}));
svg += "</svg>";
const out = join(REPO, "build/justify_probe_words.svg");
writeFileSync(out, svg);
execFileSync(join(REPO, "../mushaf/.venv/bin/python"), ["-I", "-c", "import sys,pymupdf; d=pymupdf.open(sys.argv[1]); d[0].get_pixmap().save(sys.argv[2])", out, out.replace(".svg", ".png")]);
console.log(out);
