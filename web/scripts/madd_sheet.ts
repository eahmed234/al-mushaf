/**
 * The madd signs' renders for the candidate shapes, from the old build/madd/{rawi}.json (src/madd.ts; ruled 2026-12-04; the
 * reader's own path, with the data of build/madd_data, is src/madd_reader.ts and scripts/madd_collisions.ts): a pack page with a choice, the madd kinds' bars off,
 * each madd place's length drawn by the sign (qaṣr none, tawassuṭ the maddah, ṭūl the second form). One process for
 * many renders; tools/madd_sheet.py composes them beside the print.
 *
 *   node scripts/madd_sheet.ts --spec spec.json --out ../build/print_sheets/madd/raw
 *     spec: [{ "name": "warsh_p003_long", "rawi": "warsh", "page": 3, "hash": "#…&c=badal.tawassut,…",
 *              "form": "crest" | "curl" | "tick" | "head" | "tall" | "double" | null (no madd layer: the page as live),
 *              "width"?: 375 }]
 *   → {name}.svg, {name}.png (1.5×; a `width` render at 2× that CSS width) and report.json: per render the places
 *     and their forms (MaddPlaced), each line's band (px of the PNG) and the second forms' clearances
 *     (src/madd_check.ts), with the ordinary maddahs' as the baseline.
 *   node scripts/madd_sheet.ts --corpus warsh --hash "#…&c=…" [--forms echo,half] [--out dir] → the clearances over
 *     every pack page of the rāwī, per form (all of MADD_FORMS, or those named), and the same count for the font's
 *     own maddah standing in the same places ("ordinary there"): what a form adds is the difference.
 *   node scripts/madd_sheet.ts --shapes --out dir [--forms …] → shape_{id}.png: the font's maddah ("font"), the nib
 *     model's ("plain3"), "double" and each shape, large, in one frame (1 font unit = 0.75 px).
 */
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { execFileSync } from "node:child_process";
import { parseArgs } from "node:util";
import { layoutPage, MADD_B, shapesOf, type DrawGlyph, type PageView } from "../src/layout.ts";
import { GEN_PLAIN3 } from "../src/madd_shapes.ts";
import { madinaGeometry } from "../src/justify.ts";
import { toSVG } from "../src/paint.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { catalogueLabeller } from "../src/labels.ts";
import { slimCatalogue } from "../src/publish.ts";
import { bundleOf, pageChoice, resolve, type Bundle } from "../src/pack.ts";
import { decodeHash, wholeChoice } from "../src/options.ts";
import { MADD_CATS, MADD_FORMS, maddView, type MaddForm, type MaddSide } from "../src/madd.ts";
import { clearance } from "../src/madd_check.ts";
import { loadShaper, REPO } from "./node.ts";

const { values: a } = parseArgs({ options: { spec: { type: "string" }, out: { type: "string" }, corpus: { type: "string" }, hash: { type: "string" },
  forms: { type: "string" }, shapes: { type: "boolean" } } });
const forms: readonly MaddForm[] = a.forms ? (a.forms.split(",") as MaddForm[]) : MADD_FORMS;
for (const f of forms) if (!MADD_FORMS.includes(f)) throw new Error(`no form ${f} (${MADD_FORMS.join(", ")})`);
type Spec = { name: string; rawi: string; page: number; hash?: string; form: MaddForm | null; width?: number };
const corpus = a.corpus
  ? (readdirSync(join(REPO, "build/pack/madinah15", a.corpus)).flatMap((f) => Object.keys(JSON.parse(readFileSync(join(REPO, "build/pack/madinah15", a.corpus!, f), "utf8")).pages)).map(Number))
  : [];
const specs: Spec[] = a.corpus
  ? forms.flatMap((form) => corpus.map((page) => ({ name: `${form}_p${page}`, rawi: a.corpus!, page, hash: a.hash, form })))
  : a.shapes ? [] : JSON.parse(readFileSync(a.spec!, "utf8"));
const out = a.out ?? join(REPO, "build/madd/corpus");
mkdirSync(out, { recursive: true });
const shaper = await loadShaper();
const geometry = madinaGeometry(1040, shaper.upem);
const report: Record<string, unknown> = {};
const tot: Record<string, { signs: number; within: number; touching: number; min: number; plainSigns: number; plainWithin: number; plainMin: number;
  thereWithin: number; thereTouching: number; hits: unknown[] }> = {};

const maddahG = shaper.glyphOf(0x0653);

if (a.shapes) {
  const fd = shaper.glyphPath(maddahG!) ?? "", [, y0, , y1] = shaper.inkBounds(maddahG!);
  const sh = shapesOf(shaper, maddahG!);
  const cells: Record<string, string> = { font: fd, plain3: GEN_PLAIN3 };
  for (const f of forms) cells[f] = f === "double" ? `<g transform="translate(0 ${y1 - y0 + MADD_B.gap})">${fd}</g>` + fd : sh[f].d;
  const K = 0.75, X0 = -90, X1 = 600, Y0 = -80, Y1 = 400;
  for (const [id, d] of Object.entries(cells)) {
    const body = d.replace(/(^|>)([^<]+)/g, (_, p, q) => `${p}<path d="${q}"/>`);
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${(X1 - X0) * K}" height="${(Y1 - Y0) * K}" viewBox="${X0} ${-Y1} ${X1 - X0} ${Y1 - Y0}">`
      + `<g transform="scale(1 -1)" fill="#000">${body}</g></svg>`;
    writeFileSync(join(out, `shape_${id}.svg`), svg);
    execFileSync("rsvg-convert", ["-b", "white", "-o", join(out, `shape_${id}.png`), join(out, `shape_${id}.svg`)]);
  }
  console.log(Object.keys(cells).join(" "));
  process.exit(0);
}

for (const sp of specs) {
  const cat = slimCatalogue(JSON.parse(readFileSync(join(REPO, "build/pack/options", `${sp.rawi}.json`), "utf8")));
  const want = decodeHash(sp.hash ?? "", (key) => cat.keys.find((k) => k.key === key)?.wujuh.map((w) => w.wajh)).choice;
  const b: Bundle = JSON.parse(readFileSync(join(REPO, "build/pack/madinah15", sp.rawi, `${bundleOf(sp.page)}.json`), "utf8"));
  const pack = b.pages[String(sp.page)];
  const choice = pageChoice(pack, wholeChoice(cat, want)).choice;
  let view: PageView = resolve(pack, choice);
  let placed: unknown[] = [];
  if (sp.form) {
    const side: MaddSide = JSON.parse(readFileSync(join(REPO, "build/madd", `${sp.rawi}.json`), "utf8"));
    ({ view, placed } = maddView(view, side));
  }
  const dl = layoutPage(shaper, view, {
    style: SLICE_STYLE, geometry, label: catalogueLabeller(cat), legend: false,
    ...(sp.form ? { maddForm: sp.form, noBars: MADD_CATS } : {}),
  });
  // the second forms against every other glyph (the line above and their own words' marks), and the ordinary
  // maddahs as the font sets them (the baseline)
  const isB = (g: DrawGlyph) => g.maddB === true;
  const plain = (g: DrawGlyph) => g.g === maddahG && !g.maddB && !g.path;
  if (a.corpus) {
    const t = (tot[sp.form!] ??= { signs: 0, within: 0, touching: 0, min: Infinity, plainSigns: 0, plainWithin: 0, plainMin: Infinity,
      thereWithin: 0, thereTouching: 0, hits: [] as unknown[] });
    const cB = clearance(shaper, dl, isB), cP = clearance(shaper, dl, plain);
    // the font's own maddah in the same places (a shape form: the same glyphs, their own outline and place)
    if (sp.form !== "double") {
      const base = layoutPage(shaper, view, { style: SLICE_STYLE, geometry, label: catalogueLabeller(cat), legend: false, noBars: MADD_CATS });
      const at = new Set(dl.glyphs.flatMap((g, i) => (isB(g) ? [i] : [])));
      if (base.glyphs.length !== dl.glyphs.length) throw new Error(`${sp.name}: the plain layout has other glyphs`);
      const there = new Set(base.glyphs.filter((_, i) => at.has(i)));
      const cT = clearance(shaper, base, (g) => there.has(g));
      t.thereWithin += cT.within; t.thereTouching += cT.touching;
    }
    t.signs += cB.n; t.within += cB.within; t.touching += cB.touching; t.min = Math.min(t.min, cB.min);
    t.plainSigns += cP.n; t.plainWithin += cP.within; t.plainMin = Math.min(t.plainMin, cP.min);
    for (const h of cB.hits) t.hits.push({ page: sp.page, ...h });
    continue;
  }
  const W = sp.width ?? dl.width;
  const zoom = sp.width ? (2 * sp.width) / dl.width : 1.5;
  const svg = toSVG(dl, shaper);
  const f = join(out, sp.name);
  writeFileSync(`${f}.svg`, svg);
  execFileSync("rsvg-convert", ["-z", String(zoom), "-b", "white", "-o", `${f}.png`, `${f}.svg`]);
  report[sp.name] = {
    ...sp, choice, width: W, zoom, warnings: dl.warnings,
    lines: dl.lines.map((l) => ({ n: l.n, y: l.y * zoom, x0: l.x0 * zoom, x1: l.x1 * zoom })),
    lineHeight: geometry.lineHeight * zoom,
    placed,
    clear: { formB: clearance(shaper, dl, isB), plain: clearance(shaper, dl, plain) },
  };
  console.log(`${f}.png`);
}
if (a.corpus) {
  for (const [f, t] of Object.entries(tot)) console.log(`${f}: ${t.signs} B signs, ${t.within} within 40 units (${t.touching} touching), closest ${t.min.toFixed(0)}; ordinary there ${t.thereWithin} (${t.thereTouching}); ordinary maddahs ${t.plainSigns}, ${t.plainWithin} within 40, closest ${t.plainMin.toFixed(0)}`);
  writeFileSync(join(out, `clearance_${a.corpus}.json`), JSON.stringify(tot, null, 1));
} else writeFileSync(join(out, "report.json"), JSON.stringify(report, null, 1));
