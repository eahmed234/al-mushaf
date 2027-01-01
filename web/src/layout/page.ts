/** A page's draw list (`layoutPage`): its lines, headers and legend, and the word under a point. */
import { fitMadina } from "../justify.ts";
import type { RuleLabeller } from "../labels.ts";
import { lightLamAt } from "../madd.ts";
import { outlineDist, drawnPolys } from "../outline.ts";
import { type Shaper, SIGN_GLYPH } from "../shape.ts";
import { type Style, ruleColour } from "../style.ts";
import { joinColours, letterIndex, MARK } from "./chars.ts";
import { exitEnd, TOOTH, FINAL_YA, yaHeadEnd } from "./glyphs.ts";
import { type FitLine, withoutEndSigns, lineRuns, naturalWidth, tailRoom, it0Of, placePause, sinLeft, PAUSE_SIGN, rowOver } from "./lines.ts";
import { tulShape, MADD_OVER_SUKUN, SMALL_CENTRED, smallUnder, tulMove, maddahNear, TUL_UNDER_PAUSE, LINE_CLEARED, clearOfLine, TUL_CLEAR, MADD_CLEARED, liftDot } from "./maddah.ts";
import { besideRuku, quarterAt, rukuMarks, quarterMarks } from "./margin_marks.ts";
import { letterSpans, TANWIN_DAMM, placeSquare, placeOver, placeDamma } from "./over.ts";
import { SAKT } from "./sakt.ts";
import { sharedLines, type RuleMark } from "./shared.ts";
import { withSignForms, overFont, overSigns } from "./signs.ts";
import { type Geometry, type PauseMode, type PageView, type DrawList, type ViewRule, type LegendEntry, type DrawGlyph, type Decoration, type DrawLine, type WordBox, type Item, type Piece, SCHEMA, lineTop, marginSide, type ViewLine } from "./types.ts";
import { pieces } from "./word.ts";

export interface LayoutOptions {
  style: Style;
  geometry: Geometry;
  /** Draw rule colours, bars and the legend (default true). */
  marks?: boolean;
  fitLine?: FitLine;
  /** Draw the legend under the page (default true); false: `DrawList.legend` still lists it (the demo writes it as HTML). */
  legend?: boolean;
  /** The words for a rule (src/labels.ts `catalogueLabeller`): the legend's entries and a bar's `name`; none: the
   *  legend lists no rules and bars have no name. */
  label?: RuleLabeller;
  /** Draw the view's rukūʿ marks (default false): the small ع in the text, and the margin stack when the geometry has
   *  an `outer` margin. */
  ruku?: boolean;
  /** Words written sideways in the margin's `Geometry.quarterCol`, by the slot of the word whose line each stands beside (the word
   *  before a quarter of the juzʾ: src/juzquarters.ts `marginWords`). */
  quarterWords?: ReadonlyMap<string, string>;
  /** Where the pause signs go (default: the fit's `pause`, else "gap"). */
  pause?: PauseMode;
  /** The madd signs (src/madd.ts, src/madd_reader.ts; none unless asked): a word's `maddB` maddahs are drawn as the ṭūl
   *  sign (`tulShape`), and a maddah on a letter with a sukūn is set clear of it. */
  maddSign?: boolean;
  /** Draw the squares under the letters a word's `thick` and `thin` name (default false). */
  squares?: boolean;
  /** Rules of these categories get no bar (the madd signs show the madd kinds' lengths). */
  noBars?: ReadonlySet<string>;
}

export function layoutPage(shaper: Shaper, view0: PageView, opt: LayoutOptions): DrawList {
  const view = withSignForms(withoutEndSigns(view0));   // each imālah sign's form from its rule's value (SIGN_FORMS)
  const { style } = opt;
  // a page with fewer lines than `rows` (1 and 2): the free height, half of it above its lines
  const spare = Math.max(0, (opt.geometry.rows ?? 0) - view.lines.length) * opt.geometry.lineHeight / 2;
  const G: Geometry = spare ? { ...opt.geometry, top: opt.geometry.top + spare } : opt.geometry;
  const marks = opt.marks ?? true;
  const fit = opt.fitLine ?? fitMadina;
  const pauseMode: PauseMode = opt.pause ?? fit.pause ?? "gap";
  const s = G.fontSize / shaper.upem;
  const space = shaper.shapeWord(" ").advance;
  const target = (G.width - G.marginLeft - G.marginRight) / s;
  const rules = new Map(view.rules.map((r) => [r.id, r]));
  const bySlot = new Map<string, ViewRule[]>(), overG = overFont(shaper), sinG = overG.sin;
  for (const r of view.rules) bySlot.set(r.slot, [...(bySlot.get(r.slot) ?? []), r]);
  const legend = new Map<string, LegendEntry>();
  const labelOf = (r: ViewRule) => opt.label?.(r) ?? null;
  const maddahG = opt.maddSign ? shaper.glyphOf(0x0653) : undefined, sukunG = opt.maddSign ? shaper.glyphOf(0x06e1) : undefined;
  const sign = maddahG !== undefined ? tulShape(shaper, maddahG) : null;

  const glyphs: DrawGlyph[] = [];
  const decorations: Decoration[] = [];
  const lines: DrawLine[] = [];
  const words: WordBox[] = [];
  const warnings: string[] = [];
  // the runs as placed, for the rukūʿ marks (only when they are drawn)
  const placed: { li: number; n: number; y: number; it: Item; xl: number; xr: number; pieces: Piece[]; s: number }[] = [];
  const rukuOn = !!opt.ruku && !!view.ruku;
  const quartersOn = !!opt.quarterWords?.size;
  const ruleMarks: RuleMark[] = [];   // every differing rule's mark as set, for the lines under shared letters (shared.ts)
  if (view.schema !== SCHEMA) warnings.push(`page view schema ${view.schema}, renderer schema ${SCHEMA}`);
  if (shaper.config.sha256 && view.font && view.font.sha256 !== shaper.config.sha256) {
    warnings.push(`font: the view is for ${view.font.file} ${view.font.sha256.slice(0, 12)}…, the shaper has ${shaper.config.sha256.slice(0, 12)}…`);
  }
  view.lines.forEach((line, li) => {
    const y = lineTop(G, li) + G.baseline * G.lineHeight;
    const right = G.width - G.marginRight;
    if (line.type === "surah_header") {
      const g0 = glyphs.length;
      const h = header(shaper, line, li, y, s, G, style, glyphs, decorations);
      h.glyphs = [g0, glyphs.length];
      lines.push(h);
      return;
    }
    const g0 = glyphs.length;
    const runs0 = lineRuns(shaper, line, pauseMode);
    const nat = naturalWidth(runs0, space);
    const lineTarget = target * (line.width ?? 1);
    const centred = line.width !== undefined || line.type === "basmalah";
    const fitted = (room: number) => fit(runs0, { shaper, space, target: lineTarget - room, naturalWidth: nat, centred, type: line.type, page: view.page, line });
    let tail = tailRoom(shaper, runs0, view.rules), f = fitted(tail);
    // (the app's own sign: the room by the word as fitted, which a fit with the room may set a little anew; a line
    // stretched sideways stretches the sign too)
    const end = f.runs[f.runs.length - 1]?.item, own = end?.t === "word" && !!end.pause && !end.pause.set;
    for (let k = 0; own && k < 3; k++) {
      const xs = f.xScale ?? 1, need = tailRoom(shaper, f.runs, view.rules, xs) * Math.max(1, xs);
      if (need <= tail + 0.5) break;
      f = fitted((tail = need));
    }
    const xs = f.xScale ?? 1;
    // a `width` line's box is centred in the full line
    const inset = line.type === "text" && line.side === "start" ? 0 : (target - lineTarget) / 2;
    let x = right - (inset + f.start) * s;
    const x1 = x;
    if (style.lineNumbers) {
      const ln = style.lineNumbers;
      decorations.push({ kind: "label", x: ln.x, y: Math.round(y), text: String(line.n), size: ln.size, colour: ln.colour, anchor: "start", font: style.bar.labelFont, role: "line" });
    }
    let over: [number, number] | null = null;   // the sajdah line being drawn: [right, left] px
    let followed = null as DrawGlyph | null;   // the app's own pause sign after the line's last word
    const squares: { g: number; base: DrawGlyph; slot: string }[] = [];   // the line's squares, set once its ink is
    const madds: { dg: DrawGlyph; word: [number, number]; upOnly: boolean }[] = [];   // the madd signs, held to the line's ink once it is all drawn
    const signsOver: { sign: DrawGlyph; own: DrawGlyph[]; low?: boolean }[] = [];   // the signs over its letters, the same (`overSigns`); `low`: the small ḍammah of a tanwīn, under its letter or over it
    const endOver = () => {
      if (!over) return;
      decorations.push({ kind: "rule", x1: over[1], x2: over[0], y: y - style.overline.y * s, width: style.overline.width * s, colour: style.ink });
      over = null;
    };
    f.runs.forEach((run, i) => {
      const xr = x;
      x -= run.advance * s * xs;
      const it = run.item;
      if ((rukuOn || quartersOn) && line.type === "text") placed.push({ li, n: line.n, y, it: run.source ?? it, xl: x, xr, pieces: run.pieces, s: s * xs });
      if (it.t === "word" && it.overline) {
        // the line stops at the sajdah sign: not over it (it is the run's own glyph, after the word)
        let left = x;
        const it0 = it0Of(run);
        if (it0?.sajdah !== undefined) {
          const q = it0.sajdah + (pauseMode === "word" && it0.pause && it0.pause.at <= it0.sajdah ? 1 : 0);
          for (const p of run.pieces) if (p.ch === q) left = Math.max(left, x + (p.x + shaper.inkBounds(p.g)[2]) * s * xs);
        }
        over = over ? [over[0], left] : [xr, left];
      }
      else if (it.t === "word") endOver();
      const slot = it.t === "word" ? it.slot : null;
      // colour per code point
      const colourAt: (string | undefined)[] = [], ruleAt: (number | undefined)[] = [];
      let base = style.ink;
      if (it.t === "word") {
        if (it.text == null) base = style.missing;
        if (marks && it.text != null) {
          if (it.farsh && it.diff?.length) {
            for (const [a, b] of it.diff) for (let k = a; k < b; k++) colourAt[k] = style.farsh;
            legend.set(`${style.farsh} farsh letter`, { colour: style.farsh, label: "farsh", how: "letter" });
          }
          for (const m of it.marks ?? []) {
            const r = rules.get(m.rule);
            if (!r?.differs) continue;
            const c = ruleColour(style, r.cat, r.wajh);
            for (const [a, b] of m.cp) for (let k = a; k < b; k++) { colourAt[k] = c; ruleAt[k] = r.id; }
            const l = labelOf(r);
            if (l) legend.set(`${c} ${l.legend} letter`, { colour: c, label: l.legend, how: "letter" });
            ruleMarks.push({ rule: r.id, cp: m.cp, colour: c, name: l?.legend ?? null, slot: it.slot, run, x, y, s, xs });
          }
        }
      }
      // in black and white: the letters in ink, a line under each that would have a colour
      const lined = style.letterLine && it.t === "word" && colourAt.length ? letterSpans(shaper, run, colourAt.map((c) => c !== undefined)) : [];
      if (style.letterLine) colourAt.length = 0;
      const cps = Array.from(run.text), joins = colourAt.length ? joinColours(cps, colourAt) : null;
      const signs = it.t === "word" && it.text != null ? overSigns(overG, run.text, it.marks ?? [], bySlot.get(it.slot) ?? []) : [];
      const letters = signs.length ? letterIndex(cps) : [], own = signs.map((): DrawGlyph[] => []);
      const tops: [number, number, number][] = [];   // the ṭūl signs over the word: left, right, top, in px
      const word: [number, number] = [glyphs.length, glyphs.length + run.pieces.length];
      for (const p of run.pieces) {
        if (p.g === 0) warnings.push(`.notdef in ${slot ?? "āyah end"} ${JSON.stringify(run.text)}`);
        const dg: DrawGlyph = { g: p.g, x: x + p.x * s * xs, y: y - p.y * s, scale: s * p.scale, colour: colourAt[p.ch] ?? base, slot };
        if (ruleAt[p.ch] !== undefined) dg.rule = ruleAt[p.ch];
        if (xs !== 1) dg.sx = xs;
        const jc = p.over ? undefined : joins?.get(p.ch);   // (the letter's dots are no stroke: they keep its colour)
        if (jc !== undefined && jc !== dg.colour) {
          const next = cps.slice(p.ch + 1).find((c) => !MARK.test(c)) ?? "";
          const e = exitEnd(shaper, p.g) || (TOOTH.test(cps[p.ch]) && FINAL_YA.test(next) ? yaHeadEnd(shaper, p.g) : 0);
          if (e > 0) dg.join = { colour: jc, x: dg.x + e * dg.scale * xs };
        }
        const second = opt.maddSign && p.g === maddahG && it.t === "word" && it.maddB?.some(([a, b]) => p.ch >= a && p.ch < b);
        const under = opt.maddSign && p.g === maddahG ? run.pieces.find((q) => q.g === sukunG && q.letter === p.letter) : undefined;
        if (under) {
          // a līn letter: the Madinah font sets the maddah and the sukūn at one height, one over the other
          const mark = (q: Piece): DrawGlyph => ({ g: q.g, x: q.x * s, y: -q.y * s, scale: s * q.scale, colour: "", slot });
          const top = y - (under.y + shaper.inkBounds(under.g)[3] * under.scale) * s;
          if (outlineDist(drawnPolys(shaper, mark(p)), drawnPolys(shaper, mark(under)), 10 * dg.scale) < 10 * dg.scale) dg.y = top - (MADD_OVER_SUKUN - (second ? sign!.box[1] : shaper.inkBounds(p.g)[1])) * dg.scale;
        }
        // (an ordinary maddah is not held to the font's maddah where a ṭūl sign is drawn: that one is placed after it, by it)
        const others = () => run.pieces.filter((q) => q !== p && (second || !(opt.maddSign && q.g === maddahG && it.t === "word" && it.maddB?.some(([a, b]) => q.ch >= a && q.ch < b)))).map((q): DrawGlyph => ({ g: q.g, x: x + q.x * s * xs, y: y - q.y * s, scale: s * q.scale, colour: "", slot, ...(xs !== 1 ? { sx: xs } : {}) }));
        const small = SMALL_CENTRED.on && opt.maddSign && p.g === maddahG ? smallUnder(shaper, run.pieces, p, cps) : undefined;
        /** The sign, its ink from `x0` to `x1` in its glyph's frame, over the middle of the small letter's ink. */
        const centre = ([x0, , x1]: readonly number[]) => {
          if (!small) return;
          const [a, , b] = shaper.inkBounds(small.g);
          dg.x = x + (small.x + ((a + b) / 2) * small.scale) * s * xs - ((x0 + x1) / 2) * dg.scale * xs;
        };
        if (opt.maddSign && p.g === maddahG && !second) {
          centre(shaper.inkBounds(p.g));
          const [mx, up] = tulMove(shaper, dg, others(), maddahNear(), !!small);
          dg.x += mx * dg.scale; dg.y -= up * dg.scale;
        }
        if (second) {
          const [x0, , x1] = shaper.inkBounds(p.g);
          const sh = sign!;
          dg.path = sh.d;
          dg.maddB = true;
          dg.x -= (sh.cx - (x0 + x1) / 2) * dg.scale * xs;  // centred on the maddah
          // (the texts write the two in either order; not before a hamzah on a wāw, whose vowel stands over the place and
          // whose small alif is not under the sign: بَلَٰٓؤٞاْ 44:33:6)
          if ((cps[p.ch - 1] === "\u0670" || cps[p.ch + 1] === "\u0670")
            && cps.slice(p.ch + 1).find((c) => !MARK.test(c)) !== "\u0624") dg.y -= sh.overDagger * dg.scale;
          if (cps.slice(p.ch - 3, p.ch).join("") === "\u0645\u064f\u06e5") dg.y -= sh.overMim * dg.scale;
          centre(sh.box);
          const [mx, up] = tulMove(shaper, dg, others(), undefined, !!small);
          dg.x += mx * dg.scale; dg.y -= up * dg.scale;
          tops.push([dg.x + sh.box[0] * dg.scale * xs, dg.x + sh.box[2] * dg.scale * xs, dg.y - sh.box[3] * dg.scale]);
        }
        glyphs.push(dg);
        if (opt.maddSign && p.g === maddahG) madds.push({ dg, word, upOnly: SMALL_CENTRED.on && !!smallUnder(shaper, run.pieces, p, cps) });
        signs.forEach((q, k) => { if (q.tanwin ? p.ch === q.at : p.letter === letters[q.at]) own[k].push(dg); });
        if (it.t === "word" && !p.over) {
          // (the range's first code point is the letter: a small alif after it is a glyph with room of its own). al-lāt's
          // light lām has its square with or without the madd data's (src/madd.ts `lightLamAt`)
          const at = (rs?: [number, number][]) => opt.squares === true && rs?.some(([a]) => p.ch === a);
          const g = at(it.thick) ? SIGN_GLYPH.squareFull : at(it.thin) || p.ch === lightLamAt(it.slot, it.text ?? "") ? SIGN_GLYPH.square : null;
          if (g !== null) squares.push({ g, base: dg, slot: it.slot });
        }
      }
      signs.forEach((q, k) => {
        const r = rules.get(q.rule)!, c = marks && r.differs && q.g !== sinG ? ruleColour(style, r.cat, r.wajh) : base;   // (the sīn in ink, as the squares)
        const sign: DrawGlyph = { g: q.g, x: 0, y: 0, scale: s * (q.tanwin ? TANWIN_DAMM.scale : q.g === sinG ? SAKT.scale : 1), colour: c, slot, mark: "over", ...(marks && r.differs ? { rule: r.id } : {}) };
        if (own[k].length) signsOver.push({ sign, own: own[k], ...(q.tanwin ? { low: cps[q.at] === "\u064d" } : {}) });
        const l = c !== base ? labelOf(r) : null;
        if (l) legend.set(`${c} ${l.legend} letter`, { colour: c, label: l.legend, how: "letter" });
      });
      if (it.t === "word" && it.pause) {
        // the pause sign, in the gap after the word (PAUSE_SIGN), in the word's ink (black; grey for a word drawn
        // from Ḥafṣ's text)
        const next = f.runs[i + 1] ?? null;
        const ends = !next && !it.pause.set;
        const pp = placePause(shaper, run, next, next ? f.gaps[i] : 0, it.pause, ends ? sinLeft(shaper, run, view.rules, xs) : null);
        const dg: DrawGlyph = { g: pp.g, x: x + pp.x * s * xs, y: y - pp.y * s, scale: s * PAUSE_SIGN.scale, colour: base, slot, mark: "pause" };
        if (xs !== 1) dg.sx = xs;
        // an Indo-Pak column's place is by the font's maddah: where the taller ṭūl sign reaches into it, it goes over that
        // (the app's own sign, beside the word, never meets one)
        const [px0, py0, px1] = shaper.inkBounds(pp.g);
        if (it.pause.set) for (const [l, r, top] of tops) if (l < dg.x + px1 * dg.scale * xs && r > dg.x + px0 * dg.scale * xs)
          dg.y = Math.min(dg.y, top - TUL_UNDER_PAUSE * s + py0 * dg.scale);
        glyphs.push(dg);
        if (ends) followed = dg;
      }
      const row = rowOver(shaper, run);
      if (row) {
        const b = shaper.inkBounds(row.g), mid = (x + xr) / 2 + besideRuku(shaper, view, style, rukuOn, it, row.w).signs * s;
        const dg: DrawGlyph = { g: row.g, x: mid - ((b[0] + b[2]) / 2) * s * xs, y: y - (row.y0 - b[1]) * s, scale: s, colour: style.ink, slot: null, mark: "pause" };
        if (xs !== 1) dg.sx = xs;
        glyphs.push(dg);
      }
      if (it.t === "word" && line.type === "text") {
        words.push({ slot: it.slot, line: line.n, x0: x, x1: x + run.advance * s * xs, y0: lineTop(G, li), y1: lineTop(G, li) + G.lineHeight });
      }
      if (it.t === "word" && marks && line.type === "text") {
        const bs: { colour: string; label: string; text: string | null; legend: string | null; dash: boolean; rule?: number }[] = [];
        for (const id of it.bars ?? []) {
          const r = rules.get(id);
          if (!r) { warnings.push(`${it.slot}: bar for unknown rule ${id}`); continue; }
          if (opt.noBars?.has(r.cat) || signs.some((q) => q.rule === id)) continue;   // (its sign says it)
          const l = labelOf(r);
          bs.push({ colour: ruleColour(style, r.cat, r.wajh), label: `${r.cat}:${r.wajh}`, text: l?.bar ?? null, legend: l?.legend ?? null, dash: false, rule: r.id });
        }
        if (it.farsh && !it.diff?.length) {
          const t = "farsh" + (it.text == null ? " ?" : "");
          bs.push({ colour: style.farsh, label: t, text: t, legend: "farsh", dash: true });
        }
        // no text on the page under a word (the prints key their colours apart, on the pages after 604): the colour
        // carries it, the legend and the word card name it. Each bar is inset from its word's ends so neighbouring
        // words' bars stand apart; a further bar on the same word is `step` px lower.
        const w = run.advance * s * xs, inset = Math.min(style.bar.inset, w * 0.2);
        // under the word's own ink where a letter reaches lower than the bars' level (a deep descender)
        const low = Math.min(...run.pieces.map((p) => { const b = shaper.inkBounds(p.g); return b[0] === b[2] ? 0 : p.y + b[1] * p.scale; }));
        const y0 = y + Math.max(style.bar.offset * s, -low * s + style.bar.width + 2, ...lined.map((q) => q.y * s + style.bar.step));
        for (const q of lined) decorations.push({ kind: "bar", x1: x + q.x0 * s * xs, x2: x + q.x1 * s * xs, y: y + q.y * s, colour: style.ink, width: style.bar.width, dash: null,
          label: "letter", slot: it.slot, ...(ruleAt[q.cp] !== undefined ? { rule: ruleAt[q.cp] } : {}) });
        bs.forEach((b, k) => {
          const by = y0 + k * style.bar.step;
          decorations.push({
            kind: "bar", x1: x + inset, x2: x + w - inset, y: by, colour: b.colour, width: style.bar.width,
            dash: b.dash ? style.bar.dash : null, label: b.label, slot: it.slot, ...(b.rule ? { rule: b.rule } : {}),
            ...(b.legend ? { name: b.legend } : {}),
          });
          if (b.dash) legend.set(`${b.colour} farsh (word)`, { colour: b.colour, label: "farsh (word)", how: "word bar" });
          else if (b.legend) legend.set(`${b.colour} ${b.legend} bar`, { colour: b.colour, label: b.legend, how: "word bar" });
        });
      }
      if (i < f.gaps.length) x -= f.gaps[i] * s * xs;
    });
    endOver();
    if (LINE_CLEARED.on) for (const m of madds) {
      clearOfLine(shaper, m.dg, glyphs.slice(g0), [m.word[0] - g0, m.word[1] - g0],
        (g) => (g.path ? sign!.box : shaper.inkBounds(g.g)), m.dg.maddB ? TUL_CLEAR[0] : maddahNear(), m.upOnly);
      if (MADD_CLEARED.on) liftDot(shaper, m.dg, glyphs.slice(m.word[0], m.word[1]), m.dg.maddB ? TUL_CLEAR[0] : maddahNear(), m.upOnly);
    }
    if (squares.length) {
      const ink = glyphs.slice(g0).map((g) => ({ g: g.g, x: g.x / s, y: (y - g.y) / s, scale: g.scale / s }));
      for (const q of squares) {
        const [bx0, , bx1] = shaper.inkBounds(q.base.g), k = q.base.scale / s;
        const c = placeSquare(shaper, q.base.x / s + ((bx0 + bx1) / 2) * k * xs, ink);
        if (!c) { warnings.push(`${q.slot}: no clear place for the square under its letter`); continue; }
        const [sx0, sy0, sx1, sy1] = shaper.inkBounds(q.g);
        glyphs.push({ g: q.g, x: (c.x - (sx0 + sx1) / 2) * s, y: y - (c.y - (sy0 + sy1) / 2) * s, scale: s, colour: style.ink, slot: q.slot, mark: "sound" });
      }
    }
    for (const q of signsOver) {
      const ink = glyphs.slice(g0);
      // (a sakt's sīn does not come back towards the pause sign after its word at a line's end)
      const sign = q.sign.g === sinG && followed?.slot === q.sign.slot ? followed : null;
      const from = sign ? sign.x + shaper.inkBounds(sign.g)[2] * sign.scale * (sign.sx ?? 1) + PAUSE_SIGN.clear * s * xs : undefined;
      const clear = q.low === undefined ? placeOver(shaper, q.sign, q.own, ink, from) : placeDamma(shaper, q.sign, q.own[0], q.low, ink, s);
      if (!clear) warnings.push(`${q.sign.slot}: no clear place for the sign over its letter`);
      glyphs.push(q.sign);
    }
    const width = (f.runs.reduce((a, r) => a + r.advance, 0) + f.gaps.reduce((a, g) => a + g, 0)) * xs;
    const dline: DrawLine = { n: line.n, type: line.type, y, x0: x, x1, naturalWidth: nat, target: lineTarget, width, xScale: xs, gaps: f.gaps, glyphs: [g0, 0] };
    if (tail) dline.tail = tail;
    if (f.just) dline.just = f.just;
    dline.glyphs[1] = glyphs.length;
    lines.push(dline);
  });

  sharedLines(shaper, ruleMarks, glyphs, decorations, style);
  const stackInk: DrawGlyph[] = [];
  // the lines a quarter's word stands beside, whose rukūʿ stacks are set for it
  const worded = new Set(quartersOn ? [...opt.quarterWords!.keys()].map((slot) => quarterAt(placed, slot)?.li) : []);
  const ruku = rukuOn ? rukuMarks(shaper, view, G, style, s, placed, glyphs, stackInk, worded, warnings) : [];
  const quarters = quartersOn ? quarterMarks(shaper, view, G, style, opt.quarterWords!, placed, stackInk, glyphs, warnings) : [];
  const outer = G.outer ?? 0;
  const x0 = outer > 0 && marginSide(G, view.page) === "left" ? -outer : 0;

  const leg = [...legend.values()].sort((a, b) => (a.label < b.label ? -1 : a.label > b.label ? 1 : 0));
  const bottom = G.top + view.lines.length * G.lineHeight + spare;
  // the legend under the page (drawn unless `legend: false`: the demo writes `dl.legend` as HTML, where the browser
  // wraps it): each entry its own cell, as wide as its text measures (`legendCells`), cells flowing in rows
  const ly0 = bottom + G.legendGap;
  const cells = opt.legend === false ? [] : legendCells(leg, G.marginLeft, G.width - G.marginRight, ly0);
  cells.forEach(({ e, x: lx, y: ly }) => {
    decorations.push({ kind: "rect", x: lx, y: ly - LEGEND.size + 2, w: LEGEND.size, h: LEGEND.size, colour: e.colour });
    decorations.push({ kind: "label", x: lx + LEGEND.swatch, y: ly, text: legendText(e), size: LEGEND.size, colour: "#000000", anchor: "start", font: style.bar.labelFont, role: "legend" });
  });
  // one legend row is reserved even when the legend is empty
  const rows = cells.length ? Math.round((cells[cells.length - 1].y - ly0) / LEGEND.row) + 1 : 1;
  const height = opt.legend === false && G.bottom !== undefined ? bottom + G.bottom : ly0 + rows * LEGEND.row + 20;
  return { x0, width: G.width + outer, height, scale: s, words, glyphs, decorations, lines, legend: leg, ruku, quarters, warnings };
}

/** The legend's type and cells, px: text `size`, the text `swatch` px after the cell's start, `gap` between cells,
 *  `row` between rows. Text is measured as `TEXT_W` × size per character (test/marks_check.ts: an upper bound for the
 *  sans-serif face, so a cell is never narrower than its text). */
export const LEGEND = { size: 12, swatch: 16, gap: 18, row: 18 } as const;
export const TEXT_W = 0.6;
export const legendText = (e: LegendEntry) => `${e.label} (${e.how})`;
/** The legend's cells in reading order, from (x0, y) to the right, wrapping at x1: a cell longer than a whole row
 *  gets a row to itself (and runs past x1 only if its text alone is wider than the page). */
export function legendCells(leg: readonly LegendEntry[], x0: number, x1: number, y: number): { e: LegendEntry; x: number; y: number; w: number }[] {
  const out: { e: LegendEntry; x: number; y: number; w: number }[] = [];
  let x = x0;
  for (const e of leg) {
    const w = LEGEND.swatch + Array.from(legendText(e)).length * LEGEND.size * TEXT_W;
    if (x > x0 && x + w > x1) { x = x0; y += LEGEND.row; }
    out.push({ e, x, y, w });
    x += w + LEGEND.gap;
  }
  return out;
}

/** The slot of the word under page point (x, y), px: the word box that holds it, else the nearest box on the same
 *  line within `slack` px; null over a margin, a header, a basmalah or an āyah end. */
export function hitTest(dl: Pick<DrawList, "words">, x: number, y: number, slack = 4): string | null {
  let best: WordBox | null = null, bd = Infinity;
  for (const w of dl.words) {
    if (y < w.y0 || y >= w.y1) continue;
    if (x >= w.x0 && x <= w.x1) return w.slot;
    const d = x < w.x0 ? w.x0 - x : x - w.x1;
    if (d < bd) { bd = d; best = w; }
  }
  return best && bd <= slack ? best.slot : null;
}

/** A sūrah header, drawn across the line box: a double rule on a tinted ground, the name (shaped in the page's font) in a
 *  cartouche with pointed ends in the middle, an eight-pointed star in each side panel. With the basmalah in it (`text`), that
 *  stands in the middle, and each side panel has a small cartouche: the name in the right one, the star in the left. Plain
 *  geometry of our own, no ornament from any source: the font has none. */
function header(shaper: Shaper, line: Extract<ViewLine, { type: "surah_header" }>, li: number, y: number, s: number,
  G: Geometry, style: Style, glyphs: DrawGlyph[], decorations: Decoration[]): DrawLine {
  const H = style.header;
  const top = lineTop(G, li) + (1 - H.height) / 2 * G.lineHeight, h = H.height * G.lineHeight;
  const x0 = G.marginLeft, w = G.width - G.marginLeft - G.marginRight;
  const g = H.gap, cy = top + h / 2;
  decorations.push({ kind: "rect", x: x0, y: top, w, h, colour: H.ground, under: true });
  decorations.push({ kind: "frame", x: x0, y: top, w, h, colour: H.rule, width: H.outer });
  decorations.push({ kind: "frame", x: x0 + g, y: top + g, w: w - 2 * g, h: h - 2 * g, colour: H.rule, width: H.inner });
  // a cartouche: straight sides, each end drawn in to a point by two curves (concave, then convex: an ogee)
  const shared = line.text !== undefined;
  const cx = x0 + w / 2, b = h / 2 - 2 * g, r = b * (shared ? 0.5 : 0.62);
  const wide = w * (shared ? H.shared.cartouche : H.cartouche) / 2, named = line.name ? pieces(shaper, line.name).advance * H.nameScale * s / 2 : 0;
  // letters so large that the name is too long for it (the free layout, src/free.ts; on a printed page none is): the cartouche is made wider, and
  // where it would meet the stars it takes the band, with no star beside it, and the name is made smaller where it is still too long
  const fits = shared ? wide : Math.max(wide, named + b * 1.5), narrow = !shared && (fits + w / 2 - g) / 2 - r < fits;
  const half = narrow ? w / 2 - 3 * g : fits, tip = narrow ? Math.min(b * 1.5, half * 0.4) : b * 1.5;
  const cartouche = (cx: number, half: number, b: number, tip: number) => {
    const end: [number, number][] = Array.from({ length: 13 }, (_, k) => {
      const t = k / 12;
      return [half - tip + tip * t, b * (1 + Math.cos(Math.PI * t)) / 2 * (1 - 0.18 * Math.sin(2 * Math.PI * t))];
    });
    const side = (sx: 1 | -1, sy: 1 | -1) => end.map(([dx, dy]): [number, number] => [cx + sx * dx, cy + sy * dy]);
    decorations.push({
      kind: "poly", points: [...side(1, -1), ...side(1, 1).reverse().slice(1), ...side(-1, 1), ...side(-1, -1).reverse().slice(1)],
      fill: H.panel, stroke: H.rule, width: H.inner, under: true,
    });
  };
  cartouche(cx, half, b, tip);
  // the middle of what is left beside it
  const beside = (half + w / 2 - g) / 2;
  if (shared) for (const sx of [-1, 1]) cartouche(cx + sx * beside, w * H.shared.side / 2, b * 0.86, b * 0.86);
  // the stars
  for (const sx of shared ? [-1] : narrow ? [] : [-1, 1]) {
    const mx = cx + sx * beside;
    decorations.push({
      kind: "poly", points: Array.from({ length: 16 }, (_, k): [number, number] => {
        const q = k % 2 ? r * 0.7654 : r, t = k * Math.PI / 8;   // (0.7654: two squares, one turned by 45°)
        return [mx + q * Math.cos(t), cy + q * Math.sin(t)];
      }), fill: H.panel, stroke: H.rule, width: H.inner,
    });
  }
  // words in the middle of a cartouche by their ink, not by the line's baseline; their width, font units
  const set = (text: string, cx: number, k: number): number => {
    const { pieces: pcs, advance } = pieces(shaper, text);
    let lo = Infinity, hi = -Infinity;
    for (const p of pcs) { const [a, y0, c, y1] = shaper.inkBounds(p.g); if (a !== c) { lo = Math.min(lo, p.y + y0 * p.scale); hi = Math.max(hi, p.y + y1 * p.scale); } }
    const left = cx - advance * k / 2, by = lo < hi ? cy + (lo + hi) / 2 * k : y;
    for (const p of pcs) glyphs.push({ g: p.g, x: left + p.x * k, y: by - p.y * k, scale: k * p.scale, colour: style.ink, slot: null });
    return advance;
  };
  let nat = 0;
  if (line.name) nat = set(line.name, shared ? cx + beside : cx, (shared ? H.shared.nameScale : H.nameScale * (narrow ? Math.min(1, (half - tip * 0.6) / named) : 1)) * s);
  if (line.text !== undefined) nat = set(line.text, cx, H.shared.textScale * s);
  return { n: line.n, type: line.type, y, x0, x1: x0 + w, naturalWidth: nat, target: 0, width: nat, xScale: 1, gaps: [], glyphs: [0, 0] };
}
