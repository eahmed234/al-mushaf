/**
 * The per-page assertions of the layout tests (layout.test.ts, labels.test.ts, parity.test.ts), run by
 * test/corpus.ts: each view is laid out once per set of options, and every assertion of every test on those options
 * is made on that one layout. A failed assertion is reported with its section's tag (`words`, `bars`, ...), which
 * the test file filters on; what a page adds to the corpus-wide totals is returned (and cached with the page's pass).
 */
import assert from "node:assert/strict";
import { drawnItem, layoutPage as realLayout, lineRuns, verseOf, sliceGeometry, type DrawList, type FitContext, type FitLine, type Item, type PageView, type ViewLine } from "../src/layout.ts";
import { catalogueLabeller } from "../src/labels.ts";
import { fitMadina } from "../src/justify.ts";
import { MADINA, type Shaper } from "../src/shape.ts";
import { SLICE_STYLE } from "../src/style.ts";
import type { SlimCatalogue } from "../src/publish.ts";
import { sections, SectionsFailed } from "./sections.ts";

export const textLines = (v: PageView) => v.lines.filter((l): l is Extract<ViewLine, { type: "text" }> => l.type === "text");
export const items = (v: PageView): Item[] => textLines(v).flatMap((l) => l.items);

/** Each differing rule of a word whose mark colours no glyph with its rule: `under` names the later differing mark of
 *  the word that covers all its letters (layout.ts gives a letter the last mark's colour: one colour a letter), null
 *  when none does (a fault). Since stage 4 (the model's views) 10 words have two differing rules on one letter:
 *  al-Dūrī's and al-Sūsī's munfaṣil under the isqāṭ (2:31:12, 17:102:6, 34:40:7, 38:15:3), Warsh's naql under the
 *  hamzatayn (2:140:14, 58:13:1); how to show both is to be decided (docs/render.md, known limits). */
export function undrawn(v: PageView, dl: ReturnType<typeof realLayout>): { where: string; under: number | null }[] {
  const rules = new Map(v.rules.map((r) => [r.id, r]));
  const out: { where: string; under: number | null }[] = [];
  for (const it of items(v)) {
    if (it.t !== "word") continue;
    const ms = (drawnItem(it, "gap").marks ?? []).filter((m) => rules.get(m.rule)?.differs);
    ms.forEach((m, i) => {
      if (dl.glyphs.some((g) => g.slot === it.slot && g.rule === m.rule)) return;
      const later = ms.slice(i + 1).find((x) => x.rule !== m.rule && m.cp.every(([a, b]) => x.cp.some(([c, d]) => c <= a && b <= d)));
      out.push({ where: `${v.rawi} p${v.page} ${it.slot} rule ${m.rule} (${rules.get(m.rule)!.cat})`, under: later?.rule ?? null });
    });
  }
  return out;
}

export interface ViewCtx {
  shaper: Shaper;
  geom: ReturnType<typeof sliceGeometry>;
  /** sha256 of the font file */
  fontSha: string;
  /** the layout under test (a test of the checks passes a broken one); default `layoutPage` */
  layout?: typeof realLayout;
}

/** What one view adds to the corpus-wide totals. */
export interface ViewContribution {
  /** `words` section */
  words: number;
  ranges: number;
  shadowed: string[];
  /** `ayah` section: the view's lines by type */
  kinds: Record<string, number>;
  /** `signs` section */
  hizb: number;
  sajdah: number;
  rules: number;
  overWords: number;
}

const MAP = (shaper: Shaper) =>
  Object.fromEntries(Object.entries(shaper.config.map).map(([k, c]) =>
    [`U+${(+k).toString(16).toUpperCase().padStart(4, "0")}`, `U+${c.toString(16).toUpperCase().padStart(4, "0")}`]));

/** `fit` that fits a line once for the layouts of one view that share its text, its geometry and its fit (marks on,
 *  marks off, ...): the fit reads the line's text, never the marks, so the second layout of a line gets the first's
 *  fit. A line is the same when its object, target, centring, natural width and space are. */
export function memoFit(fit: FitLine = fitMadina): FitLine {
  const seen = new Map<unknown, { ctx: FitContext; fit: ReturnType<FitLine> }>();
  const f: FitLine = (runs, ctx) => {
    const hit = ctx.line ? seen.get(ctx.line) : undefined;
    if (hit && hit.ctx.target === ctx.target && hit.ctx.centred === ctx.centred && hit.ctx.naturalWidth === ctx.naturalWidth &&
      hit.ctx.space === ctx.space && hit.ctx.type === ctx.type && hit.ctx.shaper === ctx.shaper && hit.ctx.page === ctx.page) return hit.fit;
    const out = fit(runs, ctx);
    if (ctx.line) seen.set(ctx.line, { ctx, fit: out });
    return out;
  };
  f.pause = fit.pause;
  return f;
}

/** Every per-view assertion of layout.test.ts and parity.test.ts. Throws SectionsFailed; returns the contribution. */
export function checkView(ctx: ViewCtx, v: PageView, fitLine: FitLine = memoFit()): ViewContribution {
  const { shaper, geom } = ctx;
  const layoutPage = ctx.layout ?? realLayout;
  const S = sections();
  const out: ViewContribution = { words: 0, ranges: 0, shadowed: [], kinds: {}, hizb: 0, sajdah: 0, rules: 0, overWords: 0 };

  // the two layouts every test on these options shares: the default marks, and marks off
  const dl = S.run("layout", () => layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, fitLine }));
  const off = S.run("layout", () => layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, marks: false, fitLine }));

  // layout.test.ts "every word item yields glyphs; every cp mark range colours a glyph"
  if (dl) S.run("words", () => {
    assert.deepEqual(dl.warnings, [], `${v.rawi} p${v.page}`);
    const bySlot = new Map<string, number>();
    for (const g of dl.glyphs) if (g.slot) bySlot.set(g.slot, (bySlot.get(g.slot) ?? 0) + 1);
    for (const ln of textLines(v)) for (const it of ln.items) {
      if (it.t !== "word") continue;
      out.words++;
      assert.ok((bySlot.get(it.slot) ?? 0) > 0, `${v.rawi} p${v.page} ${it.slot} has no glyphs`);
      let run: ReturnType<typeof lineRuns>[number] | undefined;
      // the ranges as drawn (the sajdah sign back in the text; the pause sign drawn apart), the indices the pieces carry
      for (const m of drawnItem(it, "gap").marks ?? []) {
        for (const [a, b] of m.cp) {
          out.ranges++;
          // the glyphs of this word whose cluster is in [a, b)
          run ??= lineRuns(shaper, { ...ln, items: [it] })[0];
          assert.ok(run.pieces.some((p) => p.ch >= a && p.ch < b),
            `${v.rawi} p${v.page} ${it.slot} rule ${m.rule} [${a},${b}) colours no glyph`);
        }
      }
    }
    // every differing rule is drawn, or lies under a later differing rule's colour on the same letters
    for (const u of undrawn(v, dl)) {
      assert.ok(u.under !== null, `${u.where} not drawn`);
      out.shadowed.push(`${u.where} under rule ${u.under}`);
    }
  });

  // layout.test.ts "rules that differ and aren't placed get a bar; farsh words with no differing letter a dashed bar;
  // marks off draws neither"
  if (dl) S.run("bars", () => {
    const want = v.rules.filter((r) => r.differs && !r.placed && !r.off_page).length;
    const bars = dl.decorations.filter((d) => d.kind === "bar");
    assert.equal(bars.filter((b) => b.kind === "bar" && !b.dash).length, want, `${v.rawi} p${v.page} rule bars`);
    const farsh = items(v).filter((i) => i.t === "word" && i.farsh && !i.diff?.length).length;
    const fromView = items(v).reduce((a, i) => a + (i.t === "word" ? i.bars?.length ?? 0 : 0), 0);
    assert.equal(fromView, want, `${v.rawi} p${v.page}: the view's bars are its rules that differ and placed no letter`);
    assert.equal(bars.filter((b) => b.kind === "bar" && b.dash).length, farsh, `${v.rawi} p${v.page} farsh bars`);
  });
  if (dl && off) S.run("bars_off", () => {
    // with marks off only line numbers, sūrah headers (frames, ground, lozenges) and the print's sajdah lines remain
    const headerDeco = (d: (typeof off.decorations)[number]) => d.kind === "frame" || d.kind === "poly" || (d.kind === "rect" && d.colour === SLICE_STYLE.header.ground);
    assert.equal(off.decorations.filter((d) => !headerDeco(d) && d.kind !== "rule" && (d.kind !== "label" || d.size !== SLICE_STYLE.lineNumbers!.size)).length, 0);
    assert.ok(off.glyphs.every((g) => g.colour === SLICE_STYLE.ink && g.rule === undefined && g.join === undefined));
    assert.equal(off.glyphs.length, dl.glyphs.length);
  });

  // layout.test.ts "āyah ends are drawn from the view's text; every line type is laid out"
  if (off) S.run("ayah", () => {
    assert.equal(off.lines.length, v.lines.length);
    for (const ln of v.lines) out.kinds[ln.type] = (out.kinds[ln.type] ?? 0) + 1;
    for (const ln of textLines(v)) for (const it of ln.items) {
      if (it.t !== "ayah") continue;
      assert.match(it.text, /^۝[٠-٩]+$/u);
      assert.equal(it.text.slice(1), String(it.n).replace(/[0-9]/g, (d) => String.fromCharCode(0x0660 + +d)));
    }
    // a header: two frames (outer, inner), its ground and two lozenges
    const frames = off.decorations.filter((d) => d.kind === "frame").length;
    const nh = v.lines.filter((l) => l.type === "surah_header").length;
    assert.equal(frames, 2 * nh, `${v.rawi} p${v.page} header frames`);
    assert.equal(off.decorations.filter((d) => d.kind === "poly").length, 2 * nh, `${v.rawi} p${v.page} header lozenges`);
  });

  // layout.test.ts "schema 3 signs: a ḥizb run before its word, the sajdah sign drawn back, one sajdah line per run of
  // overline words"
  if (off) S.run("signs", () => signs(shaper, v, off, out));

  // layout.test.ts "schema 5, the font block matches the font the shaper has"
  S.run("schema5", () => {
    assert.equal(v.schema, 5, `${v.rawi} p${v.page}`);
    assert.equal(v.font.sha256, shaper.config.sha256, `${v.rawi} p${v.page} font`);
    assert.deepEqual(v.font.map, MAP(shaper), `${v.rawi} p${v.page} font map`);
  });

  // layout.test.ts "verseOf: ..."
  S.run("verseOf", () => {
    const ends = items(v).filter((i): i is Extract<Item, { t: "ayah" }> => i.t === "ayah");
    for (const e of ends) assert.equal(verseOf(v, e.slot), e.n, `${v.rawi} p${v.page} ${e.slot}`);
    if (v.ayah_count === "kufi") {
      // the Kūfī numbering is the spine's: a word's verse is its slot's (no Kūfī āyah crosses a page)
      for (const it of items(v)) if (it.t === "word" && !it.added) assert.equal(verseOf(v, it.slot), +it.slot.split(":")[1], `${v.rawi} p${v.page} ${it.slot}`);
    }
  });

  // parity.test.ts "every page view names the font the dumps were shaped with"
  S.run("fontblock", () => {
    assert.equal(v.font.sha256, ctx.fontSha, `${v.rawi} p${v.page}: the view's font block`);
    assert.equal(v.font.file, MADINA.file);
  });

  if (S.fails.length) throw new SectionsFailed(S.fails);
  return out;
}

function signs(shaper: Shaper, v: PageView, off: DrawList, out: ViewContribution): void {
  let want = 0;
  for (const ln of textLines(v)) {
    let inRun = false;
    ln.items.forEach((it, k) => {
      if (it.t === "hizb") {
        out.hizb++;
        const nx = ln.items[k + 1];
        assert.ok(nx && nx.slot.replace(/[a-h]$/u, "") === it.slot, `${v.rawi} p${v.page} ḥizb ${it.slot} before its word`);
      }
      if (it.t !== "word") return;
      if (it.sajdah !== undefined) {
        out.sajdah++;
        assert.ok(Array.from(drawnItem(it).text ?? drawnItem(it).hafs ?? "").includes("۩"), `${v.rawi} ${it.slot}`);
      }
      if (it.overline) { out.overWords++; if (!inRun) want++; }
      inRun = !!it.overline;
    });
  }
  const got = off.decorations.filter((d) => d.kind === "rule");
  out.rules += got.length;
  assert.equal(got.length, want, `${v.rawi} p${v.page} sajdah lines`);
  for (const d of got) if (d.kind === "rule") assert.ok(d.x2 > d.x1 && d.y > 0);
  const sign = shaper.glyphOf(0x06de);
  assert.ok(sign, "the font has a ḥizb sign glyph");
}

/** What one view adds to labels.test.ts's totals. */
export interface LabelContribution {
  bars: number;
  labelled: number;
  /** `cat:wajh` of a rule bar no label names, with its count */
  unlabelled: [string, number][];
  /** the view has a word with bars (the test draws the first such view again, with and without a labeller) */
  hasBars: boolean;
}

/** labels.test.ts "bar and legend text is the catalogue's labels; no id is drawn", for one view and its rāwī's
 *  published catalogue. Throws SectionsFailed (tag `labels`). */
export function checkLabels(ctx: ViewCtx, v: PageView, cat: SlimCatalogue, fitLine: FitLine = memoFit()): LabelContribution {
  const { shaper, geom } = ctx;
  const layoutPage = ctx.layout ?? realLayout;
  const S = sections();
  const out: LabelContribution = { bars: 0, labelled: 0, unlabelled: [], hasBars: false };
  S.run("labels", () => {
    const label = catalogueLabeller(cat);
    // every drawn word is a label the catalogue gives (bar, or legend entry), or the farsh bar's or letters' own
    const allowed = new Set<string>(["farsh", "farsh ?", "farsh (word) (word bar)", "farsh (letter)"]);
    for (const r of v.rules) {
      const l = label(r);
      if (l) for (const x of [l.bar, `${l.legend} (letter)`, `${l.legend} (word bar)`]) allowed.add(x);
    }
    const dl = layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, label, fitLine });
    for (const d of dl.decorations) {
      if (d.kind === "label" && d.size !== SLICE_STYLE.lineNumbers!.size) assert.ok(allowed.has(d.text), `${v.rawi} p${v.page}: drawn text not a label: ${JSON.stringify(d.text)}`);
    }
    const un = new Map<string, number>();
    for (const d of dl.decorations) {
      if (d.kind !== "bar" || d.dash) continue;
      out.bars++;
      const r = v.rules.find((x) => x.id === d.rule)!;
      if (label(r)) out.labelled++;
      else un.set(`${r.cat}:${r.wajh}`, (un.get(`${r.cat}:${r.wajh}`) ?? 0) + 1);
    }
    out.unlabelled = [...un];
    out.hasBars = v.lines.some((l) => l.type === "text" && l.items.some((i) => i.t === "word" && !!i.bars?.length));
  });
  if (S.fails.length) throw new SectionsFailed(S.fails);
  return out;
}

/** parity.test.ts "every word shapes as in the dump", for one dump file (the words of some pages): the dump's font
 *  and font map are the shaper's, and every word shapes as in the dump, glyph for glyph and in total advance. No
 *  tolerance. Throws SectionsFailed (tags `font`, `font_map`, `words`); returns the counts. */
export function checkDump(ctx: ViewCtx, d: any): { words: number; glyphs: number } {
  const { shaper } = ctx;
  const S = sections();
  let words = 0, glyphs = 0;
  S.run("font", () => assert.equal(d.font.sha256, ctx.fontSha, "the dump's font sha256"));
  S.run("font_map", () => {
    const cfg = Object.fromEntries(Object.entries(MADINA.map).map(([k, v]) =>
      [`U+${(+k).toString(16).toUpperCase().padStart(4, "0")}`, `U+${v.toString(16).toUpperCase().padStart(4, "0")}`]));
    assert.deepEqual(cfg, d.font_map);
  });
  S.run("words", () => {
    const bad: string[] = [];
    for (const w of d.words) {
      words++;
      const s = shaper.shapeWord(w.text);
      glyphs += s.glyphs.length;
      const got = s.glyphs.map((g) => [g.g, g.cl, g.ax, g.dx, g.dy]);
      const want = w.glyphs.map((g: any) => [g.g, g.cl, g.ax, g.dx, g.dy]);
      try {
        assert.deepEqual(got, want);
        assert.equal(s.advance, w.advance);
      } catch {
        bad.push(`${w.slots.join(",")} ${JSON.stringify(w.text)}: got ${JSON.stringify(got)} advance ${s.advance}, ` +
          `dump ${JSON.stringify(want)} advance ${w.advance}`);
      }
    }
    assert.deepEqual(bad.slice(0, 20), [], `${bad.length} words differ`);
  });
  if (S.fails.length) throw new SectionsFailed(S.fails);
  return { words, glyphs };
}
