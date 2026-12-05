/**
 * Render a page view to SVG with no browser (and to PNG through rsvg-convert, else pymupdf, when --png is given).
 *
 *   npm run render -- --rawi warsh --page 19 --out ../build/web/warsh_p019.svg [--png] [--no-marks]
 *                     [--natural [--px-per-unit 0.0524] [--fit-ruwat hafs,warsh,susi]] [--inline]
 *                     [--dk | --fit '{"spaceFloor":25,"silahPad":60}'] [--text-width 16500] [--ruku [--outer 56]]
 *                     [--pause gap|word] [--ruku-style '{"digitScale":1.9}']
 *
 * Geometry is render/slice.py's (1040 px page). Justified (default): one font size for the whole muṣḥaf, a full
 * line is justify.ts DEFAULT_TEXT_WIDTH units (16,500), --dk DigitalKhatt's own MADINA_TEXT_WIDTH (15,437.65);
 * --text-width overrides either. --natural: no justification, and the font size is --px-per-unit, else
 * the widest line of --fit-ruwat (default: this rāwī) fits 1000 px, as the slice picks its scale. --pause: where the
 * pause signs go (default the fit's: "gap" for the default fit and --natural, "word" for --dk and a --fit without
 * "pauseGap": true); "word" draws them as before 2026-12-04, shaped into the word. --ruku-style: SLICE_STYLE.ruku with
 * the JSON's fields over it (e.g. the rukūʿ numbers' size before 2026-12-05: '{"digitScale":1.9}').
 */
import { mkdirSync, writeFileSync, existsSync, readFileSync } from "node:fs";
import { dirname, resolve, join } from "node:path";
import { execFileSync } from "node:child_process";
import { parseArgs } from "node:util";
import { fitNatural, layoutPage, sliceGeometry, widestLine } from "../src/layout.ts";
import { fitDigitalKhatt, fitJustified, fitMadina, fitWidth, madinaGeometry } from "../src/justify.ts";
import { toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { catalogueLabeller } from "../src/labels.ts";
import { loadShaper, loadView, REPO } from "./node.ts";

const { values: a } = parseArgs({
  options: {
    rawi: { type: "string", default: "hafs" },
    page: { type: "string", default: "19" },
    out: { type: "string" },
    png: { type: "boolean", default: false },
    "no-marks": { type: "boolean", default: false },
    "px-per-unit": { type: "string" },
    "fit-ruwat": { type: "string" },
    inline: { type: "boolean", default: false },
    natural: { type: "boolean", default: false },
    dk: { type: "boolean", default: false },
    fit: { type: "string" },
    "text-width": { type: "string" },
    ruku: { type: "boolean", default: false },
    outer: { type: "string", default: "56" },
    pause: { type: "string" },
    "ruku-style": { type: "string" },
  },
});
const page = +a.page!;
const t0 = performance.now();
const shaper = await loadShaper();
const t1 = performance.now();
const view = loadView(a.rawi!, page);
const fitViews = (a["fit-ruwat"]?.split(",") ?? [a.rawi!]).map((r) => (r === a.rawi ? view : loadView(r, page)));
const geometry = a.natural
  ? sliceGeometry(a["px-per-unit"] ? +a["px-per-unit"] : 1000 / widestLine(shaper, fitViews), shaper.upem)
  : madinaGeometry(1040, shaper.upem, a["text-width"] ? +a["text-width"] : fitWidth(a.dk!));
if (a.ruku) geometry.outer = +a.outer!;
const ppu = geometry.fontSize / shaper.upem;
const t2 = performance.now();
// the bar labels are the published catalogue's (npm run assets writes public/options/); none without it
const catFile = join(REPO, `web/public/options/${a.rawi}.json`);
const label = existsSync(catFile) ? catalogueLabeller(JSON.parse(readFileSync(catFile, "utf8"))) : undefined;
const style = a["ruku-style"] ? { ...SLICE_STYLE, ruku: { ...SLICE_STYLE.ruku, ...JSON.parse(a["ruku-style"]) } } : SLICE_STYLE;
const dl = layoutPage(shaper, view, { style, geometry, marks: !a["no-marks"], label, ruku: a.ruku, ...(a.pause ? { pause: a.pause as "gap" | "word" } : {}), fitLine: a.natural ? fitNatural : a.dk ? fitDigitalKhatt : a.fit ? fitJustified(JSON.parse(a.fit)) : fitMadina });
const t3 = performance.now();
const title = `<text x="${dl.width / 2}" y="30" font-family="sans-serif" font-size="20" text-anchor="middle">${view.rawi}: page ${page} (${view.ref}), Ḥafṣ's line breaks — web/${a.natural ? " (natural)" : ""}</text>`;
const svg = toSVG(dl, shaper, { extra: title, defs: !a.inline });
const t4 = performance.now();
const out = resolve(a.out ?? join(REPO, `build/web/${a.rawi}_p${String(page).padStart(3, "0")}.svg`));
mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, svg);
console.log(`${out} ${svg.length} bytes; px/unit ${ppu.toFixed(5)}; ${dl.glyphs.length} glyphs; warnings ${dl.warnings.length}`);
for (const w of dl.warnings) console.log("  warning:", w);
console.log(`font+wasm ${(t1 - t0).toFixed(1)} ms, layout ${(t3 - t2).toFixed(1)} ms, svg ${(t4 - t3).toFixed(1)} ms`);
if (a.png) {
  // rsvg-convert where it is installed: MuPDF ignores SVG clip paths, so a letter's join (DrawGlyph.join) would be drawn
  // over the whole glyph; pymupdf otherwise (the same 1.5x)
  const png = out.replace(/\.svg$/, "") + ".png";
  let rsvg = true;
  try { execFileSync("rsvg-convert", ["--version"], { stdio: "ignore" }); } catch { rsvg = false; }
  if (rsvg) execFileSync("rsvg-convert", ["-z", "1.5", "-b", "white", "-o", png, out]);
  else {
    const py = join(REPO, "../mushaf/.venv/bin/python");
    if (!existsSync(py)) throw new Error(`--png needs rsvg-convert, or pymupdf in ${py}`);
    if (dl.glyphs.some((g) => g.join)) console.log("  warning: no rsvg-convert; pymupdf draws each join over its whole glyph");
    execFileSync(py, ["-I", "-c",
      "import sys, pymupdf; d = pymupdf.open(sys.argv[1]); d[0].get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).save(sys.argv[2])", out, png]);
  }
  console.log(png);
}
