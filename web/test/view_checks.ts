/**
 * The per-page assertions of the layout tests (layout.test.ts, labels.test.ts, parity.test.ts), run by
 * test/corpus.ts: each view is laid out once per set of options, and every assertion of every test on those options
 * is made on that one layout. A failed assertion is reported with its section's tag (`words`, `bars`, ...), which
 * the test file filters on; what a page adds to the corpus-wide totals is returned (and cached with the page's pass).
 */
import assert from "node:assert/strict";
import { outlineDist } from "../src/outline.ts";
import { drawnItem, layoutPage as realLayout, letterIndex, lineRuns, overSigns, overFont, pastPause, PAUSE_SIGN, QUARTER, quarterColumnFor, RUKU_BESIDE, verseOf, type DrawList, type FitContext, type FitLine, type Item, type PageView, type Run, type ViewLine } from "../src/layout.ts";
import { compareReadings, NOTHING_DONE } from "../src/compare.ts";
import { catalogueLabeller } from "../src/labels.ts";
import { LINE_PITCH } from "../src/justify.ts";
import { LINE_CLEAR, lineNeeds, lineShifts } from "../src/setting.ts";
import { MADINA, SIGN_GLYPH, type Shaper } from "../src/shape.ts";
import { clearOf, drawnPolys, outlinePoints } from "../src/outline.ts";
import { SLICE_STYLE } from "../src/style.ts";
import type { SlimCatalogue } from "../src/publish.ts";
import type { Shapes } from "../scripts/node.ts";
import { memoFit, spacedFrom, type ViewCtx } from "./fits.ts";
import { sections, SectionsFailed } from "./sections.ts";
import { inkTouches, type InkTouch } from "./ink_checks.ts";

export const textLines = (v: PageView) => v.lines.filter((l): l is Extract<ViewLine, { type: "text" }> => l.type === "text");
/** The rules the word card lists and the page draws nothing for, not even a bar: `bar` in engine/src/keys.rs
 *  (engine/tests/page_keys.rs holds the two equal). */
export const NO_BAR = new Set(["kabir_damm", "kabir_kasr", "kabir_madd", "kabir_madd_damm", "kabir_madd_kasr", "kabir_sakin",
  "kabir_sakin_damm", "taghliz_lam", "tarqiq_ra"]);
/** Ḥamzah's sakt before a hamzah, read with it: drawn as the small sīn (layout/signs.ts `overSigns`). */
const isSakt = (r: Pick<PageView["rules"][number], "cat" | "wajh">): boolean => (r.cat === "sakt_al" || r.cat === "sakt_mafsul") && r.wajh === "sakt";
/** A tanwīn read with ḍammah before a sākin, in a word written with its tanwīn: drawn with the small ḍammah on it (`placeDamma`). */
const isDamm = (v: PageView) => {
  const strokes = new Set(items(v).flatMap((i) => (i.t === "word" && /[\u064b\u064d]/u.test(i.text ?? "") ? [i.slot] : [])));
  return (r: PageView["rules"][number]): boolean => r.cat === "iltiqa_sakinayn_tanwin" && r.wajh === "damm" && strokes.has(r.slot);
};
/** `on: false`: the `ink` section reads the lines at the even pitch, where one line's ink can meet the next's, which the reader
 *  never shows (the broken input of web/test/ink.test.ts). */
export const INK_AS_SET = { on: true };
/** Font units a sign over a letter keeps from other ink at the least (layout/over.ts `OVER_SIGN.clear`, less the outline's step). */
const OVER_CLEAR = 11;
export const items = (v: PageView): Item[] => textLines(v).flatMap((l) => l.items);

/** Each differing rule of a word whose mark colours no glyph with its rule: `under` names the later differing mark of
 *  the word that covers all its letters (layout/page.ts gives a letter the last mark's colour: one colour a letter), null
 *  when none does (a fault). */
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

/** The differing rules that nothing on the drawn page says: no letter or sign of its own, no bar, no line under a letter
 *  whose colour is another's (layout/shared.ts). A rule that marks no letter and has no bar because the card alone says it
 *  (`NO_BAR`) or the madd's sign does (`signed`) is not asked. */
export function unshown(v: PageView, dl: ReturnType<typeof realLayout>, signed?: ReadonlySet<string>): string[] {
  const drawn = new Set<number | undefined>([...dl.glyphs.map((g) => g.rule), ...dl.decorations.map((d) => (d.kind === "bar" ? d.rule : undefined))]);
  const marked = new Set(items(v).flatMap((it) => (it.t === "word" ? (it.marks ?? []).map((m) => m.rule) : [])));
  return v.rules.filter((r) => r.differs && !drawn.has(r.id) && (marked.has(r.id) || !(NO_BAR.has(r.cat) || signed?.has(r.cat))))
    .map((r) => `${v.rawi} p${v.page} ${r.slot} rule ${r.id} (${r.cat}) is shown by nothing`);
}

/** What one view adds to the corpus-wide totals. */
export interface ViewContribution {
  /** `words` section */
  words: number;
  ranges: number;
  /** `ayah` section: the view's lines by type */
  kinds: Record<string, number>;
  /** `signs` section */
  hizb: number;
  /** `clear` section: pages whose lines leave the even pitch */
  shifted: number;
  sajdah: number;
  rules: number;
  overWords: number;
  /** `over` section: the signs over letters that the text does not write */
  over: number;
  /** `line_end` section: the lines whose last word has the app's own pause sign */
  atEnd: number;
  /** `ayah` section: the words with a pause sign of the text's that the rāwī's āyah ends on, which is not drawn */
  unsigned: number;
  /** `ink` section: the glyphs of different runs that touch (ink_checks.ts), held to ink_open.json by the unit's test */
  ink: InkTouch[];
}

const MAP = (shaper: Shaper) =>
  Object.fromEntries(Object.entries(shaper.config.map).map(([k, c]) =>
    [`U+${(+k).toString(16).toUpperCase().padStart(4, "0")}`, `U+${c.toString(16).toUpperCase().padStart(4, "0")}`]));

/** The layout a check draws with: the one under test, given what the page's drawing takes beside the check's own options. */
export const withOptions = ({ layout = realLayout, options }: Pick<ViewCtx, "layout" | "options">): typeof realLayout =>
  options ? (shaper, v, opt) => layout(shaper, v, { ...opt, ...options }) : layout;

/** The page with its marks off, at the even pitch. */
export const layoutUnmarked = (ctx: ViewCtx, v: PageView, fitLine: FitLine): DrawList =>
  withOptions(ctx)(ctx.shaper, v, { style: SLICE_STYLE, geometry: ctx.geom, marks: false, fitLine });

/** Every per-view assertion of layout.test.ts and parity.test.ts. Throws SectionsFailed; returns the contribution. `unmarked`:
 *  the page's `layoutUnmarked`, where another check of it has made it. */
export function checkView(ctx: ViewCtx, v: PageView, fitLine: FitLine = memoFit(), unmarked: () => DrawList = () => layoutUnmarked(ctx, v, fitLine)): ViewContribution {
  const { shaper, geom } = ctx;
  const layoutPage = withOptions(ctx);
  const S = sections();
  const out: ViewContribution = { words: 0, ranges: 0, kinds: {}, hizb: 0, shifted: 0, sajdah: 0, rules: 0, overWords: 0, over: 0, unsigned: 0, atEnd: 0, ink: [] };

  // each line's last run as it was fitted, and the line's horizontal scale (a sakt's letter is found in it)
  const ends = new Map<number, { run: Run; xs: number }>();
  const spied: FitLine = Object.assign((runs: Run[], c: FitContext) => {
    const f = fitLine(runs, c);
    if (c.line) ends.set(c.line.n, { run: f.runs[f.runs.length - 1], xs: f.xScale ?? 1 });
    return f;
  }, { pause: fitLine.pause });
  // the two layouts every test on these options shares: the default marks, and marks off
  const dl = S.run("layout", () => layoutPage(shaper, v, { style: SLICE_STYLE, geometry: geom, fitLine: spied }));
  const off = S.run("layout", unmarked);
  let needed: number[] | undefined;   // (what the lines of `dl` need, for `clear` and `ink`)
  const needsOf = (d: DrawList) => (needed ??= lineNeeds(shaper, d));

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
    // every differing rule of a word colours it, or lies under a later differing rule's colour on the same letters
    for (const u of undrawn(v, dl)) assert.ok(u.under !== null, `${u.where} not drawn`);
  });

  // every differing rule is said somewhere on the page (`unshown`)
  if (dl) S.run("shown", () => assert.deepEqual(unshown(v, dl, ctx.options?.noBars), []));

  // setting.test.ts "every page of every rāwī: ..."
  if (dl) S.run("clear", () => {
    const needs = needsOf(dl), shift = lineShifts(needs, LINE_PITCH) ?? needs.map(() => 0).concat(0);
    if (shift.some((x) => x)) out.shifted++;
    needs.forEach((x, i) => assert.ok(!x || LINE_PITCH + shift[i + 1] - shift[i] >= x + LINE_CLEAR - 1e-6,
      `${v.rawi} p${v.page}: line ${v.lines[i].n} needs ${x.toFixed(0)} to the next, has ${(LINE_PITCH + shift[i + 1] - shift[i]).toFixed(0)}`));
  });

  // layout.test.ts "rules that differ and aren't placed get a bar; farsh words with no differing letter a dashed bar;
  // marks off draws neither"
  if (dl) S.run("bars", () => {
    const barred = v.rules.filter((r) => r.differs && !r.placed && !r.off_page && !NO_BAR.has(r.cat)), want = barred.length;
    // (the words' bars: a line under a letter, black and white's or a shared letter's, is `shown`'s)
    const bars = dl.decorations.filter((d) => d.kind === "bar" && d.label !== "letter");
    // (a sakt has its sīn instead of the bar, a tanwīn's ḍammah the small ḍammah: `over`; a kind the drawing has a sign for,
    // as the madd's where the page has its madd signs, has none)
    const damm = isDamm(v), signed = ctx.options?.noBars;
    assert.equal(bars.filter((b) => b.kind === "bar" && !b.dash).length, barred.filter((r) => !isSakt(r) && !damm(r) && !signed?.has(r.cat)).length, `${v.rawi} p${v.page} rule bars`);
    const farsh = items(v).filter((i) => i.t === "word" && i.farsh && !i.diff?.length).length;
    const fromView = items(v).reduce((a, i) => a + (i.t === "word" ? i.bars?.length ?? 0 : 0), 0);
    assert.equal(fromView, want, `${v.rawi} p${v.page}: the view's bars are its rules that differ and placed no letter`);
    assert.equal(bars.filter((b) => b.kind === "bar" && b.dash).length, farsh, `${v.rawi} p${v.page} farsh bars`);
  });
  // over_signs.test.ts: every sakt before a hamzah has the small sīn, every ishmām and ikhtilās the empty diamond, every
  // ḍammah of a tanwīn the small ḍammah, once, over its own word, its middle inside the text and not past the word's pause
  // sign, and clear of all ink of its line; no other word has one. On a line's last word with a pause sign, a sakt's sīn is
  // over its letter still (where the sign is: `line_end`)
  if (dl) S.run("over", () => {
    const words = new Set(items(v).flatMap((i) => (i.t === "word" && i.text != null ? [i.slot] : []))), at = `${v.rawi} p${v.page}`, damm = isDamm(v);
    const want = v.rules.filter((r) => words.has(r.slot) && !r.off_page && (isSakt(r) || damm(r) || (r.cat === "farsh_feature" && /^(ishmam|ikhtilas)$/.test(r.wajh) && r.slot !== "12:11:6")));
    const got = dl.glyphs.filter((g) => g.mark === "over"), sin = shaper.glyphOf(0x06dc);
    assert.deepEqual(got.map((g) => `${g.slot} ${g.g}`).sort(), want.map((r) => `${r.slot} ${isSakt(r) ? sin : damm(r) ? shaper.glyphOf(0x064f) : SIGN_GLYPH.diamondOpen}`).sort(), `${at}: the signs over letters`);
    for (const l of dl.lines) for (let k = l.glyphs[0]; k < l.glyphs[1]; k++) {
      const g = dl.glyphs[k];
      if (g.mark !== "over") continue;
      out.over++;
      const [a, , c] = shaper.inkBounds(g.g), x = g.x + ((a + c) / 2) * g.scale, w = dl.words.find((q) => q.slot === g.slot && x > q.x0 - 200 * dl.scale && x < q.x1 + 200 * dl.scale);
      assert.ok(w, `${at} ${g.slot}: its sign is not over its word`);
      assert.ok(x >= geom.marginLeft && x <= geom.width - geom.marginRight, `${at} ${g.slot}: its sign is out at the page's edge`);
      const pause = dl.glyphs.slice(...l.glyphs).find((o) => o.mark === "pause" && o.slot === g.slot);
      assert.ok(!pause || !pastPause(shaper, g, pause), `${at} ${g.slot}: its sign is past the pause sign`);
      const end = ends.get(l.n);
      if (pause && g.g === sin && end?.run.item.t === "word" && end.run.item.slot === g.slot)
        assert.ok(onSinLetter(shaper, v.rules, end.run, dl.words.find((q) => q.slot === g.slot && q.line === l.n)!.x0, dl.scale, end.xs, x), `${at} ${g.slot}: its sīn is not over its letter`);
      const others = dl.glyphs.slice(...l.glyphs).filter((o) => o !== g).flatMap((o) => drawnPolys(shaper, o));
      assert.ok(clearOf(drawnPolys(shaper, g).flatMap((p) => outlinePoints([p], 10 * dl.scale)), others, OVER_CLEAR * dl.scale, [[0, 0]]), `${at} ${g.slot}: its sign touches other ink`);
    }
  });
  // layout.test.ts "at a line's end a pause sign follows its word": at every line whose last word has the app's own sign,
  // it stands at its usual height, after the word: `PAUSE_SIGN.clear` left of all the word's ink at that height and of a
  // sakt's sīn, and inside the text's edge
  if (dl) S.run("line_end", () => {
    const sin = shaper.glyphOf(0x06dc);
    for (const l of dl.lines) {
      const end = ends.get(l.n), it = end?.run.item;
      if (it?.t !== "word" || !it.pause || it.pause.set) continue;
      out.atEnd++;
      const at = `${v.rawi} p${v.page} ${it.slot}`, ink = dl.glyphs.slice(...l.glyphs).filter((o) => o.slot === it.slot);
      const box = (o: (typeof ink)[number]) => { const [a, b, c, d] = shaper.inkBounds(o.g), k = o.scale * (o.sx ?? 1); return { l: o.x + a * k, r: o.x + c * k, top: o.y - d * o.scale, foot: o.y - b * o.scale }; };
      const sign = ink.find((o) => o.mark === "pause");
      assert.ok(sign, `${at}: no pause sign`);
      const s = box(sign), clear = PAUSE_SIGN.clear * dl.scale * end!.xs - 0.5;
      assert.ok(Math.abs((l.y - s.foot) / dl.scale - PAUSE_SIGN.foot) < 1, `${at}: the pause sign is not at its height`);
      assert.ok(s.l >= geom.marginLeft - 0.5, `${at}: the pause sign is past the text's edge`);
      for (const o of ink) {
        const q = box(o);
        if (o.mark === "over" && o.g === sin) assert.ok(q.l - s.r >= clear, `${at}: the pause sign is not clear of the sīn`);
        else if (!o.mark && q.foot > s.top && q.top < s.foot) assert.ok(q.l - s.r >= clear, `${at}: the pause sign is not after its word`);
      }
    }
  });
  // the page as the reader sets it (setting.ts `layoutSpaced`; fits.ts `spacedFrom`): a line whose ink would come too near the next's is moved
  // away, so two lines' ink is held against each other where it stands on the screen
  if (dl) S.run("ink", () => {
    out.ink = inkTouches(shaper, INK_AS_SET.on ? spacedFrom(shaper, v, { style: SLICE_STYLE, geometry: geom, fitLine }, dl, needsOf(dl), layoutPage) : dl);
  });
  if (dl && off) S.run("bars_off", () => {
    // with marks off only line numbers, sūrah headers (frames, ground, cartouche, stars) and the print's sajdah lines remain
    const headerDeco = (d: (typeof off.decorations)[number]) => d.kind === "frame" || d.kind === "poly" || (d.kind === "rect" && d.colour === SLICE_STYLE.header.ground);
    assert.equal(off.decorations.filter((d) => !headerDeco(d) && d.kind !== "rule" && (d.kind !== "label" || d.size !== SLICE_STYLE.lineNumbers!.size)).length, 0);
    assert.ok(off.glyphs.every((g) => g.colour === SLICE_STYLE.ink && g.rule === undefined && g.join === undefined));
    assert.equal(off.glyphs.length, dl.glyphs.length);
  });

  // layout.test.ts "āyah ends are drawn from the view's text; every line type is laid out; no pause sign before one"
  if (off) S.run("ayah", () => {
    // no pause sign on a word the rāwī's āyah ends on, and no room kept for one in the gap before the circle
    const row = textLines(v).flatMap((l) => l.items.map((it) => ({ it, l }))).filter(({ it }) => it.t !== "empty" && !(it.t === "word" && (it.text ?? it.hafs) == null));
    for (let k = 0; k + 1 < row.length; k++) {
      const { it, l } = row[k];
      if (it.t !== "word" || !it.pause || row[k + 1].it.t !== "ayah") continue;
      out.unsigned++;
      assert.ok(!off.glyphs.some((g) => g.mark === "pause" && g.slot === it.slot), `${v.rawi} p${v.page} ${it.slot}: a pause sign before the āyah end`);
      // (an Indo-Pak row over the circle may widen the gap for itself)
      if (!(row[k + 1].it as Extract<Item, { t: "ayah" }>).pause) assert.equal(lineRuns(shaper, l).find((r) => r.item.t === "word" && r.item.slot === it.slot)!.gapMin, undefined, `${v.rawi} p${v.page} ${it.slot}: the gap before the āyah end`);
    }
    assert.equal(off.lines.length, v.lines.length);
    for (const ln of v.lines) out.kinds[ln.type] = (out.kinds[ln.type] ?? 0) + 1;
    for (const ln of textLines(v)) for (const it of ln.items) {
      if (it.t !== "ayah") continue;
      assert.match(it.text, /^۝[٠-٩]+$/u);
      assert.equal(it.text.slice(1), String(it.n).replace(/[0-9]/g, (d) => String.fromCharCode(0x0660 + +d)));
    }
    // a header: two frames (outer, inner), its ground, the name's cartouche and two stars; with the basmalah in it, three
    // cartouches and a star
    const frames = off.decorations.filter((d) => d.kind === "frame").length;
    const nh = v.lines.filter((l) => l.type === "surah_header").length, shared = v.lines.filter((l) => l.type === "surah_header" && l.text !== undefined).length;
    assert.equal(frames, 2 * nh, `${v.rawi} p${v.page} header frames`);
    assert.equal(off.decorations.filter((d) => d.kind === "poly").length, 3 * nh + shared, `${v.rawi} p${v.page} header cartouche and stars`);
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

  // parity.test.ts "every page view names the font HarfBuzz shaped with"
  S.run("fontblock", () => {
    assert.equal(v.font.sha256, ctx.fontSha, `${v.rawi} p${v.page}: the view's font block`);
    assert.equal(v.font.file, shaper.config.file);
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

/** How near a page's quarter words come to its rukūʿ marks, px, outline to outline: 0 where one is over another. */
export function wordClearance(shaper: ViewCtx["shaper"], d: DrawList): number {
  const of = (mark: string) => d.glyphs.filter((g) => g.mark === mark).flatMap((g) => drawnPolys(shaper, g));
  return outlineDist(of("quarter"), of("ruku"), 50);
}

/** The quarters of the juzʾ (the Indo-Pak divisions, src/juzquarters.ts): on a page that has the word before a quarter (`words`,
 *  by its slot), the quarter's word is drawn once, on that word's line, in the margin, and nothing is warned. The number drawn. */
export function checkQuarters(ctx: ViewCtx, v: PageView, words: ReadonlyMap<string, string>, fitLine: FitLine = memoFit()): { n: number } {
  const base = (slot: string) => slot.replace(/[a-h]$/u, "");
  // (the last line that has the word or the āyah end after it: an āyah end may open the next line)
  const line = new Map<string, number>();
  for (const l of textLines(v)) for (const it of l.items) if ((it.t === "word" || it.t === "ayah") && words.has(base(it.slot))) line.set(base(it.slot), l.n);
  if (!line.size) return { n: 0 };
  const col = quarterColumnFor(ctx.geom.fontSize, ctx.geom.marginRight);
  const S = sections(), geom = { ...ctx.geom, outer: col, quarterCol: col };
  const dl = S.run("layout", () => (ctx.layout ?? realLayout)(ctx.shaper, v, { style: SLICE_STYLE, geometry: geom, quarterWords: words, fitLine }));
  if (dl) S.run("quarters", () => {
    const at = `${v.rawi} p${v.page}`;
    assert.deepEqual(dl.warnings, [], at);
    assert.deepEqual(dl.quarters.map((q) => [q.slot, q.line, q.word]).sort(), [...line].map(([slot, n]) => [slot, n, words.get(slot)]).sort(), at);
    assert.equal(dl.glyphs.filter((g) => g.mark === "quarter").length, line.size, at);
    // (the print's side: the right of an even page, the left of an odd one)
    const right = v.page! % 2 === 0;
    assert.equal(dl.x0, right ? 0 : -col, `${at}: the margin's side`);
    for (const q of dl.quarters) {
      const out = right ? [q.box.x0 - geom.width, q.box.x1 - geom.width] : [-q.box.x1, -q.box.x0];
      assert.ok(out[0] >= -geom.marginRight / 2 && out[1] <= col, `${at} ${q.slot} outside the margin`);
    }
    // with the rukūʿ marks on: their stacks in the same margin, a word beside a stack set into its shape, clear of its ink
    // and at the same size, in a margin RUKU_BESIDE wider and no more
    const wide = col + RUKU_BESIDE;
    const both = (ctx.layout ?? realLayout)(ctx.shaper, v, { style: SLICE_STYLE, geometry: { ...geom, outer: wide }, quarterWords: words, ruku: true, fitLine });
    const size = (d: DrawList) => d.glyphs.filter((g) => g.mark === "quarter").map((g) => g.scale);
    assert.deepEqual([both.warnings, both.x0, size(both)], [[], right ? 0 : -wide, size(dl)], `${at}: with the rukūʿ marks`);
    for (const r of both.ruku) assert.ok(right ? r.box.x0 >= geom.width - geom.marginRight / 2 : r.box.x1 <= geom.marginLeft / 2, `${at} ${r.slot} on the other side`);
    for (const q of both.quarters) assert.ok(right ? q.box.x1 <= geom.width + wide : q.box.x0 >= -wide, `${at} ${q.slot} off the page`);
    const clear = wordClearance(ctx.shaper, both);
    assert.ok(clear >= geom.lineHeight * QUARTER.apart, `${at}: a word ${clear.toFixed(1)} px from a rukūʿ mark`);
  });
  if (S.fails.length) throw new SectionsFailed(S.fails);
  return { n: line.size };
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
      if (d.kind !== "bar" || d.dash || d.label === "letter") continue;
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

/** parity.test.ts "HarfBuzz's file holds every text of the views": every run the view draws is one HarfBuzz shaped
 *  (`shaped`), so the file was made over this view. Throws SectionsFailed (tag `shaped`); returns the runs. */
export function checkShaped(shaped: Set<string>, v: PageView): number {
  const runs = v.lines.flatMap((l): string[] => {
    if (l.type === "basmalah") return l.text.split(" ");
    if (l.type !== "text") return [];
    return l.items.flatMap((it) => {
      if (it.t === "empty") return [];
      if (it.t !== "word") return [it.text];
      const d = drawnItem(it);
      return d.text ?? d.hafs ?? [];
    });
  });
  const missing = runs.filter((t) => !shaped.has(t));
  if (missing.length) {
    throw new SectionsFailed([`shaped: ${v.rawi} p${v.page}: ${missing.length} texts not in HarfBuzz's shapes ` +
      `(python -m render.shapes), first ${JSON.stringify(missing[0])}`]);
  }
  return runs.length;
}

/** parity.test.ts "every word shapes as HarfBuzz shaped it", for some words of HarfBuzz's file (render/shapes.py): its
 *  font and font map are the shaper's, and every word shapes as there, glyph for glyph and in total advance. No
 *  tolerance. Throws SectionsFailed (tags `font`, `font_map`, `words`); returns the counts. */
export function checkDump(ctx: ViewCtx, d: Pick<Shapes, "font" | "font_map" | "words">): { words: number; glyphs: number } {
  const { shaper } = ctx;
  const S = sections();
  let words = 0, glyphs = 0;
  S.run("font", () => assert.equal(d.font.sha256, ctx.fontSha, "the font HarfBuzz shaped with"));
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
      const want = w.glyphs.map((g) => [g.g, g.cl, g.ax, g.dx, g.dy]);
      try {
        assert.deepEqual(got, want);
        assert.equal(s.advance, w.advance);
      } catch {
        bad.push(`${w.at} ${JSON.stringify(w.text)}: got ${JSON.stringify(got)} advance ${s.advance}, ` +
          `HarfBuzz ${JSON.stringify(want)} advance ${w.advance}`);
      }
    }
    assert.deepEqual(bad.slice(0, 20), [], `${bad.length} words differ`);
  });
  if (S.fails.length) throw new SectionsFailed(S.fails);
  return { words, glyphs };
}

/** Whether page `x` is within the ink of a letter that a sakt's sīn stands on, in the run of a word as fitted: the run's left
 *  edge at `x0` px, `scale` px per font unit, the line's horizontal scale `xs`. */
export function onSinLetter(shaper: Shaper, rules: PageView["rules"], run: Run, x0: number, scale: number, xs: number, x: number): boolean {
  const it = run.item as Extract<Item, { t: "word" }>, font = overFont(shaper), letters = letterIndex(Array.from(run.text));
  return overSigns(font, run.text, it.marks ?? [], rules.filter((r) => r.slot === it.slot)).some((q) => {
    const ink = run.pieces.filter((p) => p.letter === letters[q.at]).flatMap((p) => {
      const [a, , c] = shaper.inkBounds(p.g);
      return c > a ? [x0 + (p.x + a * p.scale) * scale * xs, x0 + (p.x + c * p.scale) * scale * xs] : [];
    });
    return q.g === font.sin && x >= Math.min(...ink) - 0.5 && x <= Math.max(...ink) + 0.5;
  });
}

/** What a view says of each word: how it is written, and by rule the values its lines give, those that say nothing is
 *  done left out (a reader with no line does nothing either). */
function readBy(v: PageView): Map<string, { text: string | null; rules: Map<string, string> }> {
  const rules = new Map<string, Map<string, Set<string>>>();
  for (const r of v.rules) if (!NOTHING_DONE.has(r.wajh)) {
    const at = rules.get(r.slot) ?? new Map<string, Set<string>>();
    rules.set(r.slot, at.set(r.cat, (at.get(r.cat) ?? new Set()).add(r.wajh)));
  }
  return new Map(items(v).flatMap((i) => (i.t === "word" && i.slot ? [[i.slot, { text: i.text, rules: new Map([...(rules.get(i.slot) ?? [])].map(([c, w]) => [c, [...w].sort().join(" ")])) }] as const] : [])));
}

/** Compare (src/compare.ts), a rāwī's page beside Ḥafṣ's: every word written otherwise is listed; a listed word is written
 *  otherwise or has a rule that gives the two different values, and then each of its rows sets one value against another;
 *  a rule both have with different values lists its word. Throws SectionsFailed (tag `compare`); returns the words listed.
 *  `compare`: the function under test. */
export function checkCompare(v: PageView, hafs: PageView, compare = compareReadings): { listed: number } {
  const S = sections();
  let listed = 0;
  S.run("compare", () => {
    const a = readBy(v), b = readBy(hafs), out = compare(v, hafs);
    listed = out.size;
    const bad: string[] = [];
    for (const slot of new Set([...a.keys(), ...b.keys(), ...out.keys()])) {
      const x = a.get(slot), y = b.get(slot), u = out.get(slot), at = `${v.rawi} p${v.page} ${slot}`;
      const written = !x || !y || x.text !== y.text || x.text === null;
      const cats = new Set([...(x?.rules.keys() ?? []), ...(y?.rules.keys() ?? [])]);
      const values = [...cats].some((c) => x?.rules.get(c) !== y?.rules.get(c));
      const both = [...cats].some((c) => x?.rules.has(c) && y?.rules.has(c) && x.rules.get(c) !== y.rules.get(c));
      if (!u) {
        if (written) bad.push(`${at}: written otherwise, not listed`);
        else if (both) bad.push(`${at}: a rule gives the two different values, not listed`);
      } else if (!written) {
        if (!values) bad.push(`${at}: listed, written the same with the same values`);
        else if (!u.rules.length || u.rules.some(([p, q]) => p?.wajh === q?.wajh)) bad.push(`${at}: listed with nothing to tell the two apart`);
      }
    }
    assert.equal(bad.length, 0, `${bad.length} words; ${bad.slice(0, 5).join("; ")}`);
  });
  if (S.fails.length) throw new SectionsFailed(S.fails);
  return { listed };
}
