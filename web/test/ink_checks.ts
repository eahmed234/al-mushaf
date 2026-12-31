/**
 * The inks of a drawn page against one another (view_checks.ts `ink`, so in every unit that checks page views, in its own
 * layout and script, its lines set apart as the reader sets them): no two glyphs of different runs touch. A run here is the glyphs of one slot on one line, apart from
 * those that are a sign or an edition mark of their own (a pause sign, a square, a sign over a letter, a ruku mark, a maddah
 * in its second form). What the touches within a word are, forms.test.ts holds.
 *
 * A touch is returned, not thrown: ink_open.json has those that are known (registers.ts).
 */
import { type DrawGlyph, type DrawList } from "../src/layout.ts";
import { drawnPolys, outlineDist, pathCommands, type Pt } from "../src/outline.ts";
import { outlineBounds, type Bounds, type Shaper } from "../src/shape.ts";

export interface InkTouch {
  /** The two slots; a glyph with none (an āyah end, a sign over its circle) goes by the slot drawn before it. */
  a: string;
  b: string;
  /** Their kinds: `text`, `ayah`, `header`, or the glyph's mark. */
  kinds: string;
  /** One slot's own glyphs, two glyphs of one line, or of two lines. */
  rel: "own" | "line" | "lines";
}

const paths = new Map<string, Bounds>();
/** The ink box of an outline a glyph has of its own (font units). */
function pathBounds(d: string): Bounds {
  let b = paths.get(d);
  if (!b) paths.set(d, (b = outlineBounds(pathCommands(d) as Parameters<typeof outlineBounds>[0])));
  return b;
}

/** The touches of a page's glyphs, each once. */
export function inkTouches(shaper: Shaper, dl: DrawList): InkTouch[] {
  const lineOf = new Int32Array(dl.glyphs.length).fill(-1), header = new Set<number>();
  dl.lines.forEach((l, k) => {
    if (l.type === "surah_header") header.add(k);
    for (let i = l.glyphs[0]; i < l.glyphs[1]; i++) lineOf[i] = k;
  });
  let before = "top";
  const all = dl.glyphs.map((g, i) => {
    before = g.slot ?? before;
    const kind = g.mark ?? (g.maddB ? "maddB" : g.slot !== null ? "text" : header.has(lineOf[i]) ? "header" : "ayah");
    const [a, b, c, d] = g.path ? pathBounds(g.path) : shaper.inkBounds(g.g), sx = g.scale * (g.sx ?? 1);
    return { g, i, kind, name: before, line: lineOf[i], x0: g.x + a * sx, x1: g.x + c * sx, y0: g.y - d * g.scale, y1: g.y - b * g.scale, ink: c > a };
  });
  const polys: (Pt[][] | undefined)[] = [];
  const of = (x: { g: DrawGlyph; i: number }) => (polys[x.i] ??= drawnPolys(shaper, x.g));
  // left to right by their ink boxes: each against those that begin before it ends
  const row = all.filter((x) => x.ink).sort((p, q) => p.x0 - q.x0);
  const out = new Map<string, InkTouch>();
  for (let m = 0; m < row.length; m++) {
    const p = row[m];
    for (let n = m + 1; n < row.length && row[n].x0 <= p.x1; n++) {
      const q = row[n];
      if (q.y0 > p.y1 || p.y0 > q.y1) continue;
      // (of one run: a word's own letters and marks, a circle and its number)
      if (p.kind === q.kind && (p.kind === "text" || p.kind === "ayah" || p.kind === "header") && p.g.slot === q.g.slot && p.line === q.line) continue;
      if (outlineDist(of(p), of(q), 1e-9) !== 0) continue;
      const [a, b] = `${p.name} ${p.kind}` < `${q.name} ${q.kind}` ? [p, q] : [q, p];
      const t: InkTouch = { a: a.name, b: b.name, kinds: `${a.kind}~${b.kind}`, rel: p.g.slot !== null && p.g.slot === q.g.slot ? "own" : p.line === q.line ? "line" : "lines" };
      out.set(`${t.a}/${t.b} ${t.kinds}`, t);
    }
  }
  return [...out.values()].sort((x, y) => (`${x.a}/${x.b} ${x.kinds}` < `${y.a}/${y.b} ${y.kinds}` ? -1 : 1));
}
