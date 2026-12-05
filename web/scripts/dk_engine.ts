/** TRIAL (build/print_sheets/justify/dk_engine/): DigitalKhatt's own MetaPost justification engine, run headless.
 *
 *    node scripts/dk_engine.ts --pages 30 35 69 90 145 579 --out ../build/print_sheets/justify/dk_engine/tmp
 *      → dk_pNNN.svg (the page as the engine sets it, in render.ts's page geometry: 1040 px, text 1000 px, our line
 *        boxes) and dk_pNNN.json (the line text and every line's glyphs: glyph id, left/right tatweel, advance,
 *        offsets; the line's xscale and font size)
 *    --font-scale F: the engine's font scale (its desired line width is 16,200 / F font units). Default 16200/16500:
 *        the line holds as many font units as ours (justify.ts DEFAULT_TEXT_WIDTH); 1 is the engine's own page.
 *    --tag NAME (file prefix, default dk); --no-force skips the engine's "optimize marks" pass (its site's default is
 *    on); --tajweed colours.
 *
 * The engine is untrusted code downloaded for this trial only (sources/digitalkhatt/engine-be4e771/, tools/sources.tsv
 * rows digitalkhatt-engine-*). It is an Emscripten build for web pages and workers (no Node branch: it cannot read
 * files or the network by itself in Node); this script hands it the wasm bytes, writes its MetaPost and feature files
 * into its own in-memory file system, and replaces fetch and XMLHttpRequest with functions that throw before it
 * loads, so any attempt to reach the network fails loudly. Nothing here is used by the app or by the tests.
 *
 * The text and the line breaks are DigitalKhatt's quran_text_madina.ts at be4e771, read as data (never executed):
 * data/layout/madinah15.json was built from the same file, so these are our lines. The engine is called exactly as
 * its site does (apps/site-angular/src/app/services/wasm_masahif/: shapeMushafPage(page, fontScale 1, tajweed,
 * applyForce, lines, widthRatios, lineTypes), then displayGlyph per glyph; QuranTextService.adjustText and its
 * line types, width ratios and sura/basmalah patterns are copied from qurantext.service.ts).
 */
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { REPO } from "./node.ts";

const DK = join(REPO, "sources/digitalkhatt/engine-be4e771/packages/wasm/assets");
const TEXT = join(REPO, "sources/digitalkhatt/digitalkhatt-js-be4e771/quran_text_madina.ts");

/** quran_text_madina.ts is `let quranText = [[ '...', ... ], ...]`: the array literal read as JSON (strings only). */
export function readDkText(path = TEXT): string[][] {
  const src = readFileSync(path, "utf8");
  const a = src.indexOf("["), b = src.lastIndexOf("]");
  const json = src.slice(a, b + 1)
    .replace(/'((?:[^'\\]|\\.)*)'/g, (_m, s: string) => JSON.stringify(s.replace(/\\'/g, "'")))
    .replace(/,(\s*[\]])/g, "$1");
  return JSON.parse(json);
}

// qurantext.service.ts (be4e771) QuranTextService: adjustText, the sura / basmalah pattern, the width ratios.
function adjustText(t: string): string {
  return t.replaceAll("آ", "ا͏ٓ").replaceAll("أ", "ا͏ٔ͏")
    .replaceAll("ؤ", "و͏ٔ͏").replaceAll("ئ", "ي͏ٔ͏");
}
const SURA_WORD = "سُورَةُ";
const BISM = ["بِسْمِ ٱللَّهِ ٱلرَّحْمَٰنِ ٱلرَّحِيمِ", "بِّسْمِ ٱللَّهِ ٱلرَّحْمَٰنِ ٱلرَّحِيمِ"];
const WIDTHS = new Map<number, number>([[255 * 15 + 2, 0.74], [528 * 15 + 9, 0.6], [534 * 15 + 6, 0.7], [545 * 15 + 6, 0.75],
  [586 * 15 + 1, 0.81], [593 * 15 + 2, 0.81], [594 * 15 + 5, 0.63], [600 * 15 + 10, 0.75], [602 * 15 + 5, 0.63],
  [602 * 15 + 11, 0.9], [602 * 15 + 15, 0.53], [603 * 15 + 10, 0.66], [603 * 15 + 15, 0.60], [604 * 15 + 4, 0.55],
  [604 * 15 + 9, 0.55], [604 * 15 + 14, 0.675], [604 * 15 + 15, 0.5]]);
for (const pn of [1, 2]) {
  const r = 0.95;
  WIDTHS.set(pn * 15 + 2, r * (pn === 1 ? 0.5 : 0.45)); WIDTHS.set(pn * 15 + 3, r * 0.7); WIDTHS.set(pn * 15 + 4, r * 0.9);
  WIDTHS.set(pn * 15 + 5, r); WIDTHS.set(pn * 15 + 6, r * 0.9); WIDTHS.set(pn * 15 + 7, r * 0.7); WIDTHS.set(pn * 15 + 8, r * 0.4);
}
export function lineInfo(pageIndex: number, lineIndex: number, line: string): { ratio: number; type: number } {
  const ratio = WIDTHS.get((pageIndex + 1) * 15 + lineIndex + 1) ?? 1;
  const type = line.startsWith(SURA_WORD + " ") ? 1 : BISM.map(adjustText).includes(line) ? 2 : 0;
  return { ratio, type };
}

/** A canvas context that records the engine's path calls (moveTo, bezierCurveTo, closePath, fill) as SVG path data. */
class PathRecorder {
  d: string[] = [];
  fills: string[] = [];
  fillStyle = "";
  beginPath() { this.d = []; }
  moveTo(x: number, y: number) { this.d.push(`M${r(x)} ${r(y)}`); }
  lineTo(x: number, y: number) { this.d.push(`L${r(x)} ${r(y)}`); }
  bezierCurveTo(a: number, b: number, c: number, d: number, e: number, f: number) {
    this.d.push(`C${r(a)} ${r(b)} ${r(c)} ${r(d)} ${r(e)} ${r(f)}`);
  }
  closePath() { this.d.push("Z"); }
  fill() { this.fills.push(this.d.join("")); this.d = []; }
  save() {} restore() {} scale() {} translate() {} transform() {}
}
const r = (v: number) => Math.round(v * 100) / 100;

export type DkGlyph = { codepoint: number; lefttatweel: number; righttatweel: number; x_advance: number;
  x_offset: number; y_offset: number; cluster: number; color: number };
export type DkLine = { type: number; ystartposition: number; xstartposition: number; xscale: number; fontSize: number;
  overfull: number; glyphs: DkGlyph[] };

export async function loadEngine(): Promise<{ module: any; layout: any }> {
  // The glue has no Node branch: as a web page (globalThis.window set) it loads the font's side module with fetch.
  // fetch here serves only the side module, from disk, under a made-up "local:" name; anything else throws, as does
  // XMLHttpRequest. So the glue cannot reach the network or any other file.
  const manifest = JSON.parse(readFileSync(join(DK, "runtime.json"), "utf8"));
  const font = manifest.fonts.madina;
  // The main module lists all three fonts' side modules as needed (its dylink.0 section), so all three are served;
  // only the Madinah font is ever constructed.
  const served = new Map(Object.values(manifest.fonts).map((f: any) => [`local:${f.module}`, join(DK, f.url)]));
  const realFetch = globalThis.fetch;
  (globalThis as any).fetch = async (url: unknown) => {
    const f = served.get(String(url));
    if (!f) throw new Error(`dk_engine: the engine tried to fetch ${String(url)}; refused`);
    return new Response(readFileSync(f));
  };
  (globalThis as any).XMLHttpRequest = function () { throw new Error("dk_engine: the engine tried XMLHttpRequest; refused"); };
  const hadWindow = "window" in globalThis;
  (globalThis as any).window ??= {};
  const { default: createModule } = await import(pathToFileURL(join(DK, "digitalkhattwasm.js")).href);
  const module = await createModule({
    // The build ignores wasmBinary; instantiateWasm is its hook for handing over the bytes.
    instantiateWasm: (imports: any, done: (i: WebAssembly.Instance, m: WebAssembly.Module) => void) => {
      WebAssembly.instantiate(readFileSync(join(DK, "digitalkhattwasm.wasm")), imports)
        .then((r) => done(r.instance, r.module));
      return {};
    },
    dynamicLibraries: Object.values(manifest.fonts).map((f: any) => f.module),
    noInitialRun: true,
    locateFile: (p: string) => `local:${p}`,
    print: (s: string) => process.stderr.write(`[dk] ${s}\n`),
    printErr: (s: string) => process.stderr.write(`[dk!] ${s}\n`),
  });
  if (!hadWindow) delete (globalThis as any).window;
  (globalThis as any).fetch = realFetch;
  for (const f of manifest.shared) module.FS.writeFile("/" + f, readFileSync(join(DK, f)));
  module.FS.mkdirTree("/fonts/madina");
  for (const f of font.files) module.FS.writeFile(`/fonts/madina/${f}`, readFileSync(join(DK, "fonts/madina", f)));
  let layout;
  try {
    layout = new module.OtLayoutMushaf(`fonts/madina/${font.project}`);
  } catch (e: any) {
    const msg = typeof e?.excPtr === "number" ? module.getExceptionMessage(e).join(": ") : String(e);
    throw new Error(`OtLayoutMushaf (${module.getInitializationStage()}): ${msg}`);
  }
  return { module, layout };
}

export function shapePage(eng: { module: any; layout: any }, pageIndex: number, lines: string[],
  opts: { force: boolean; tajweed: boolean; fontScale?: number; ratios?: number[]; types?: number[] }): DkLine[] {
  const { module, layout } = eng;
  const vl = new module.VectorString(), vw = new module.VectorDouble(), vt = new module.VectorInt();
  lines.forEach((l, i) => {
    const info = lineInfo(pageIndex, i, l);
    vl.push_back(l); vw.push_back(opts.ratios?.[i] ?? info.ratio); vt.push_back(opts.types?.[i] ?? info.type);
  });
  const res = layout.shapeMushafPage(pageIndex, opts.fontScale ?? 1, opts.tajweed, opts.force, vl, vw, vt);
  vl.delete(); vw.delete(); vt.delete();
  const page = res.page, out: DkLine[] = [];
  for (let i = 0; i < page.size(); i++) {
    const line = page.get(i), gv = line.glyphs, glyphs: DkGlyph[] = [];
    for (let j = 0; j < gv.size(); j++) {
      const g = gv.get(j);
      glyphs.push({ codepoint: g.codepoint, lefttatweel: g.lefttatweel, righttatweel: g.righttatweel,
        x_advance: g.x_advance, x_offset: g.x_offset, y_offset: g.y_offset, cluster: g.cluster, color: g.color });
    }
    out.push({ type: line.type?.value, ystartposition: line.ystartposition, xstartposition: line.xstartposition,
      xscale: line.xscale, fontSize: line.fontSize, overfull: line.overfull, glyphs });
    gv.delete?.();
  }
  page.delete?.(); res.delete?.();
  return out;
}

/** The glyph's outline (MetaPost output, font units, y up) for its id and tatweel values. */
export function glyphPath(eng: { layout: any }, cache: Map<string, string>, g: DkGlyph): string {
  const key = `${g.codepoint}/${g.lefttatweel}/${g.righttatweel}`;
  let d = cache.get(key);
  if (d === undefined) {
    const rec = new PathRecorder();
    eng.layout.displayGlyph(g.codepoint, g.lefttatweel, g.righttatweel, rec);
    d = rec.fills.join("");
    cache.set(key, d);
  }
  return d;
}

/** Our sheet's page (render.ts with madinaGeometry(1040): text 1000 px from x = 20, first line box at y = 60, lines
 *  LINE_PX apart, baseline 0.75 down the box; tools/justify_trial_sheet.py reads the same numbers). */
const SHEET = { width: 1040, height: 2363, left: 20, text: 1000, top: 60, line: 148.98643499466544, baseline: 0.75 };
/** Our text block in font units (justify.ts DEFAULT_TEXT_WIDTH); the engine's is 16,200 (quranshaper.h pageWidth). */
const OUR_WIDTH = 16500;

async function main() {
  const argv = process.argv.slice(2);
  const pages: number[] = [];
  let out = "", force = true, tajweed = false, fontScale = NaN, tag = "dk";
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--pages") while (argv[i + 1] && /^\d+$/.test(argv[i + 1])) pages.push(+argv[++i]);
    else if (argv[i] === "--out") out = resolve(argv[++i]);
    else if (argv[i] === "--no-force") force = false;
    else if (argv[i] === "--tajweed") tajweed = true;
    else if (argv[i] === "--font-scale") fontScale = +argv[++i];
    else if (argv[i] === "--tag") tag = argv[++i];
    else throw new Error(`unknown argument ${argv[i]}`);
  }
  if (!out || !pages.length) throw new Error("usage: --pages N... --out DIR [--font-scale F] [--tag NAME] [--no-force] [--tajweed]");
  mkdirSync(out, { recursive: true });
  const text = readDkText().map((p) => p.map(adjustText));
  const t0 = performance.now();
  const eng = await loadEngine();
  process.stderr.write(`engine loaded in ${Math.round(performance.now() - t0)} ms\n`);
  const SCALEBY = eng.layout.scaleBy(), pageWidth = eng.layout.mushafPageWidth(), margin = 400 << SCALEBY;
  // Default: the engine's line holds as many letter units as ours (16,500): its desired width is pageWidth / fontScale.
  if (Number.isNaN(fontScale)) fontScale = pageWidth / OUR_WIDTH;
  const k = SHEET.text / pageWidth; // px per engine page unit
  const cache = new Map<string, string>();
  for (const p of pages) {
    const t1 = performance.now();
    const lines = shapePage(eng, p - 1, text[p - 1], { force, tajweed, fontScale });
    const ms = Math.round(performance.now() - t1);
    // printPage (wasm-mushaf.service.ts): x from the right edge, each glyph's advance leftwards, y up from the line's
    // ystartposition (its baseline). Here: the engine's text block (margin .. margin + pageWidth) on ours.
    const parts: string[] = [], lineMeta = [];
    for (const [li, line] of lines.entries()) {
      const ox = pageWidth + margin - line.xstartposition;
      const by = SHEET.top + (li + SHEET.baseline) * SHEET.line;
      let x = 0;
      const ink: string[] = [];
      for (const g of line.glyphs) {
        x -= g.x_advance;
        const X = ox + line.xscale * (x + g.x_offset);
        const d = glyphPath(eng, cache, g);
        if (!d) continue;
        const fill = g.color ? ` fill="rgb(${(g.color >>> 24) & 255},${(g.color >>> 16) & 255},${(g.color >>> 8) & 255})"` : "";
        const sx = line.xscale * line.fontSize * k, sy = line.fontSize * k;
        ink.push(`<path transform="translate(${r(SHEET.left + (X - margin) * k)} ${r(by - g.y_offset * line.fontSize * k)}) scale(${sx.toFixed(6)} ${(-sy).toFixed(6)})"${fill} d="${d}"/>`);
      }
      parts.push(`<g data-line="${li + 1}">${ink.join("")}</g>`);
      lineMeta.push({ n: li + 1, xstartposition: line.xstartposition, width: -x * line.xscale, xscale: line.xscale,
        fontSize: line.fontSize, overfull: line.overfull, type: line.type });
    }
    const stem = `${tag}_p${String(p).padStart(3, "0")}`;
    writeFileSync(join(out, `${stem}.svg`), `<svg xmlns="http://www.w3.org/2000/svg" width="${SHEET.width}" height="${SHEET.height}" viewBox="0 0 ${SHEET.width} ${SHEET.height}"><rect width="100%" height="100%" fill="white"/>${parts.join("")}</svg>\n`);
    writeFileSync(join(out, `${stem}.json`), JSON.stringify({ page: p, scaleBy: SCALEBY, pageWidth, margin, fontScale, force, ms,
      text: text[p - 1], lines: lineMeta.map((m, i) => ({ ...m, glyphs: lines[i].glyphs })) }));
    process.stderr.write(`p${p}: ${lines.length} lines, ${ms} ms\n`);
  }
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) await main();
