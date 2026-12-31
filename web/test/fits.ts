/**
 * What the checks of a page share between the times they draw it: the shaper and the page's measures (`ViewCtx`), and a line fitted
 * once for all of them (`memoFit`, `pageFits`), a page set apart from the layout already made of it (`spacedFrom`).
 */
import { layoutPage as realLayout, type DrawList, type Fit, type FitContext, type FitLine, type LayoutOptions, type PageView, type Run, type sliceGeometry } from "../src/layout.ts";
import { fitMadina } from "../src/justify.ts";
import { lineNeeds, lineShifts } from "../src/setting.ts";
import type { Shaper } from "../src/shape.ts";

export interface ViewCtx {
  shaper: Shaper;
  geom: ReturnType<typeof sliceGeometry>;
  /** sha256 of the font file */
  fontSha: string;
  /** the layout under test (a test of the checks passes a broken one); default `layoutPage` */
  layout?: typeof realLayout;
  /** what every drawing of the page takes beside a check's own options (src/dress.ts `layoutOptions`) */
  options?: Partial<LayoutOptions>;
}

/** `fit` that fits a line once for every layout that draws the same words in the same width: a view's layouts (marks on,
 *  marks off, with labels) and the other ruwāt's views of the page. A fit reads the words, never the marks: `read` is all
 *  it reads of a line (src/justify.ts `justify`; corpus.test.ts holds shared layouts equal to fresh ones). */
export function memoFit(fit: FitLine = fitMadina): FitLine {
  const seen = new Map<string, { runs: Run[]; fit: Fit }>();
  const read = (runs: Run[], c: FitContext) => JSON.stringify([c.type, c.page, c.line?.n, c.target, c.centred, c.naturalWidth, c.space,
    runs.map((r) => [r.text, r.kind, r.advance, r.gapMin, r.features, r.item.t === "word" && r.item.text != null ? [r.item.dot, r.item.taqlil] : null])]);
  const f: FitLine = (runs, ctx) => {
    const key = read(runs, ctx), hit = seen.get(key);
    if (!hit) {
      const out = fit(runs, ctx);
      seen.set(key, { runs, fit: out });
      return out;
    }
    // (this line's own items and marks, in the pieces of the fit)
    return { ...hit.fit, runs: hit.fit.runs.map((r, k) => (r === hit.runs[k] ? runs[k] : { ...runs[k], pieces: r.pieces, advance: r.advance, features: r.features })) };
  };
  f.pause = fit.pause;
  return f;
}

/** A `memoFit` for each page a run draws again and again (other choices, counts or rāwīs of it; its second layout where the
 *  lines move apart, setting.ts `layoutSpaced`), the last `keep` pages asked for. `key` names the page and whatever a fit
 *  does not read of it: the font. */
export function pageFits(keep = 128): (key: string) => FitLine {
  const kept = new Map<string, FitLine>();
  return (key) => {
    const hit = kept.get(key), f = hit ?? memoFit();
    kept.delete(key);
    if (!hit && kept.size >= keep) kept.delete(kept.keys().next().value!);
    kept.set(key, f);
    return f;
  };
}

/** The page with its tight lines moved apart, as the reader draws it (src/setting.ts `layoutSpaced`), from `dl`, its layout at the
 *  even pitch with the same options, which is given back where no line moves: corpus.test.ts holds the two equal. `needs`: what its
 *  lines need (`lineNeeds`), where that is known. */
export function spacedFrom(shaper: Shaper, v: PageView, opt: LayoutOptions, dl: DrawList, needs = lineNeeds(shaper, dl), layoutPage = realLayout): DrawList {
  const shift = lineShifts(needs, opt.geometry.lineHeight / dl.scale);
  return shift ? layoutPage(shaper, v, { ...opt, geometry: { ...opt.geometry, shift: shift.map((x) => x * dl.scale) } }) : dl;
}
