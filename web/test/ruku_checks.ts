/**
 * The rukūʿ marks drawn over a page view (test/ruku.test.ts): with the marks on (outer margin 56 px) and off (no
 * margin), the text's draw list is the same; the marks are where they should be and do not collide.
 *
 * Per view, on against off: the same lines, words, decorations, legend and height, and the off list's glyphs are the
 * first glyphs of the on list unchanged; every further glyph is a rukūʿ glyph (`mark: "ruku"`). Per mark: drawn once,
 * on the line of its word, the small ع over an āyah-end run where the view has an "ayah" item after the word (else
 * over the word's end); its margin stack inside the outer column and at its own line (its box and `style.ruku.height`'s
 * overlap); no two stacks of a page overlap.
 */
import { lineTop, layoutPage, outerSide, type PageView } from "../src/layout.ts";
import { madinaGeometry } from "../src/justify.ts";
import { SLICE_STYLE } from "../src/style.ts";
import { loadShaper } from "../scripts/node.ts";

export const OUTER = 56;

export interface ProofResult {
  views: number;
  marks: number;
  glyphs: number;
  overAyah: number;
  overEnd: string[];
  linesWithTwo: string[];
  minStackGap: number;
  failures: string[];
}

export function proveView(shaper: Awaited<ReturnType<typeof loadShaper>>, v: PageView, res: ProofResult): void {
  const g0 = madinaGeometry(1040, shaper.upem);
  const g1 = { ...madinaGeometry(1040, shaper.upem), outer: OUTER };
  const off = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: g0 });
  const on = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: g1, ruku: true });
  const id = `${v.rawi} p${v.page}`;
  const fail = (s: string) => res.failures.push(`${id}: ${s}`);
  res.views++;
  const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
  for (const k of ["lines", "words", "decorations", "legend", "height", "scale", "warnings"] as const) {
    if (!same(off[k], on[k])) fail(`${k} differ with the marks on`);
  }
  if (!same(off.glyphs, on.glyphs.slice(0, off.glyphs.length))) fail("text glyphs differ with the marks on");
  const extra = on.glyphs.slice(off.glyphs.length);
  if (extra.some((g) => g.mark !== "ruku")) fail("a glyph after the text's is not a rukūʿ glyph");
  if (off.glyphs.some((g) => g.mark === "ruku")) fail("a rukūʿ glyph with the marks off");
  res.glyphs += extra.length;
  if (off.x0 !== 0 || off.width !== 1040) fail(`off: x0 ${off.x0}, width ${off.width}`);
  const left = outerSide(v.page) === "left";
  if (on.x0 !== (left ? -OUTER : 0) || on.width !== 1040 + OUTER) fail(`on: x0 ${on.x0}, width ${on.width}`);
  const want = Object.keys(v.ruku?.marks ?? {});
  if (!same([...on.ruku.map((r) => r.slot)].sort(), [...want].sort())) fail(`marks drawn ${on.ruku.map((r) => r.slot)} != the view's ${want}`);
  const colX0 = left ? -OUTER : 1040, colX1 = colX0 + OUTER;
  const perLine = new Map<number, number>();
  for (const r of on.ruku) {
    res.marks++;
    const ln = v.lines.find((l) => l.type === "text" && l.items.some((it) => (it.t === "word" || it.t === "ayah") && it.slot === r.slot));
    if (!ln || ln.n !== r.line) fail(`${r.slot} drawn on line ${r.line}, its word on ${ln?.n}`);
    const hasAyah = v.lines.some((l) => l.type === "text" && l.items.some((it) => it.t === "ayah" && it.slot === r.slot));
    if ((r.over === "ayah") !== hasAyah) fail(`${r.slot}: over ${r.over}, the view ${hasAyah ? "has" : "has no"} āyah end there`);
    if (r.over === "ayah") res.overAyah++; else res.overEnd.push(`${id} ${r.slot}`);
    const li = v.lines.findIndex((l) => l.n === r.line);
    // a stack may be a little taller than its line box (style.ruku.height), centred on it
    const slack = Math.max(0, SLICE_STYLE.ruku.height - 1) / 2 * g1.lineHeight;
    const y0 = lineTop(g1, li) - slack, y1 = lineTop(g1, li) + g1.lineHeight + slack;
    const b = r.box;
    if (b.x0 < colX0 - 1e-6 || b.x1 > colX1 + 1e-6) fail(`${r.slot}: stack x ${b.x0.toFixed(1)}-${b.x1.toFixed(1)} outside the column ${colX0}-${colX1}`);
    if (b.y0 < y0 - 1e-6 || b.y1 > y1 + 1e-6) fail(`${r.slot}: stack y ${b.y0.toFixed(1)}-${b.y1.toFixed(1)} outside its line's place ${y0.toFixed(1)}-${y1.toFixed(1)}`);
    perLine.set(r.line, (perLine.get(r.line) ?? 0) + 1);
  }
  for (const [n, k] of perLine) if (k > 1) res.linesWithTwo.push(`${id} line ${n}: ${k}`);
  for (let i = 0; i < on.ruku.length; i++) for (let j = i + 1; j < on.ruku.length; j++) {
    const a = on.ruku[i].box, b = on.ruku[j].box;
    const gap = Math.max(b.x0 - a.x1, a.x0 - b.x1, b.y0 - a.y1, a.y0 - b.y1);
    res.minStackGap = Math.min(res.minStackGap, gap);
    if (gap <= 0) fail(`stacks of ${on.ruku[i].slot} and ${on.ruku[j].slot} overlap`);
  }
}

export function emptyResult(): ProofResult {
  return { views: 0, marks: 0, glyphs: 0, overAyah: 0, overEnd: [], linesWithTwo: [], minStackGap: Infinity, failures: [] };
}
